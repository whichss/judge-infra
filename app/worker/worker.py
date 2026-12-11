"""judge-worker: Valkey Stream에서 제출을 꺼내 go-judge 사이드카로 채점한다.

- 소비자 그룹(XREADGROUP)으로 여러 파드가 나눠 가진다.
- 판정을 DB에 쓴 뒤에만 XACK 한다. 도중에 파드가 죽으면 메시지는 대기(PEL)에 남고,
  30초 뒤 다른 워커가 XAUTOCLAIM으로 가져간다(S1 대비).
- sweeper: DB에는 있는데 큐에 없는 제출(접수 직후 Valkey 장애 등)을 다시 넣는다.
"""
import json
import logging
import os
import signal
import socket
import time

import psycopg
import redis
import requests
from prometheus_client import Counter, Gauge, Histogram, start_http_server

APP_VERSION = os.getenv("APP_VERSION", "dev")
DATABASE_URL = os.environ["DATABASE_URL"]
VALKEY_URL = os.getenv("VALKEY_URL", "redis://valkey:6379/0")
GOJUDGE_URL = os.getenv("GOJUDGE_URL", "http://127.0.0.1:5050")
STREAM = os.getenv("STREAM", "judge:submissions")
GROUP = os.getenv("GROUP", "judges")
CONSUMER = os.getenv("HOSTNAME", socket.gethostname())
CLAIM_IDLE_MS = int(os.getenv("CLAIM_IDLE_MS", "30000"))
SWEEP_AFTER_S = int(os.getenv("SWEEP_AFTER_S", "120"))
MAX_ATTEMPTS = int(os.getenv("MAX_ATTEMPTS", "3"))
CACHE_TTL_S = int(os.getenv("CACHE_TTL_S", "600"))
PROBLEM_DIR = os.getenv("PROBLEM_DIR", "/app/problems")

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
log = logging.getLogger("worker")

E2E = Histogram("judge_e2e_seconds", "접수부터 판정 저장까지", buckets=(0.5, 1, 2, 3, 5, 7.5, 10, 15, 20, 30, 45, 60, 120, 300))
RUN = Histogram("judge_run_seconds", "워커가 한 제출을 채점한 시간", buckets=(0.1, 0.25, 0.5, 1, 2, 3, 5, 10, 20, 30))
VERDICTS = Counter("judge_verdicts_total", "판정 수", ["verdict", "language"])
CLAIMED = Counter("judge_reclaimed_total", "XAUTOCLAIM으로 가져온 메시지 수")
SWEPT = Counter("judge_swept_total", "sweeper가 다시 넣은 제출 수")
BUSY = Gauge("judge_worker_busy", "채점 중이면 1")

LANG = {
    "c": {"src": "main.c", "compile": ["/usr/bin/gcc", "-O2", "-std=c17", "-o", "main", "main.c", "-lm"], "run": ["main"], "bin": "main"},
    "cpp": {"src": "main.cpp", "compile": ["/usr/bin/g++", "-O2", "-std=c++17", "-o", "main", "main.cpp"], "run": ["main"], "bin": "main"},
    "python": {"src": "main.py", "compile": None, "run": ["/usr/bin/python3", "main.py"], "bin": None},
}
ENV = ["PATH=/usr/bin:/bin", "HOME=/w"]
STATUS_MAP = {
    "Time Limit Exceeded": "TLE",
    "Memory Limit Exceeded": "MLE",
    "Output Limit Exceeded": "OLE",
    "Nonzero Exit Status": "RE",
    "Signalled": "RE",
    "File Error": "RE",
    "Internal Error": "SE",
}

stopping = False


def _stop(*_):
    global stopping
    stopping = True
    log.info("SIGTERM 받음: 지금 채점 중인 것만 끝내고 종료")


signal.signal(signal.SIGTERM, _stop)
signal.signal(signal.SIGINT, _stop)


def load_problems():
    probs = {}
    for name in os.listdir(PROBLEM_DIR):
        if name.endswith(".json"):
            with open(os.path.join(PROBLEM_DIR, name)) as f:
                p = json.load(f)
            probs[str(p["id"])] = p
    return probs


PROBLEMS = load_problems()
http = requests.Session()


def gj_run(cmds):
    r = http.post(f"{GOJUDGE_URL}/run", json={"cmd": cmds}, timeout=120)
    r.raise_for_status()
    return r.json()


def gj_delete(file_id):
    try:
        http.delete(f"{GOJUDGE_URL}/file/{file_id}", timeout=5)
    except requests.RequestException:
        pass


def judge(problem, language, source):
    """판정, 상세, 최대 시간(ms), 최대 메모리(KB)를 돌려준다."""
    spec = LANG[language]
    files_io = lambda stdin: [{"content": stdin}, {"name": "stdout", "max": 1 << 20}, {"name": "stderr", "max": 4096}]
    bin_id = None
    try:
        if spec["compile"]:
            res = gj_run([{
                "args": spec["compile"], "env": ENV, "files": files_io(""),
                "cpuLimit": 10_000_000_000, "clockLimit": 15_000_000_000,
                "memoryLimit": 512 << 20, "procLimit": 50,
                "copyIn": {spec["src"]: {"content": source}},
                "copyOutCached": [spec["bin"]],
            }])[0]
            if res["status"] != "Accepted":
                return "CE", {"stderr": res["files"].get("stderr", "")[:2000]}, 0, 0
            bin_id = res["fileIds"][spec["bin"]]
            copy_in = {spec["bin"]: {"fileId": bin_id}}
        else:
            copy_in = {spec["src"]: {"content": source}}

        cpu_ns = int(problem["time_limit_ms"]) * 1_000_000
        mem = int(problem["memory_limit_mb"]) << 20
        cmds = [{
            "args": spec["run"], "env": ENV, "files": files_io(t["input"]),
            "cpuLimit": cpu_ns, "clockLimit": cpu_ns * 3, "memoryLimit": mem, "procLimit": 1 if language != "python" else 4,
            "copyIn": copy_in,
        } for t in problem["tests"]]
        results = gj_run(cmds)
        max_t = max((r.get("time", 0) for r in results), default=0) // 1_000_000
        max_m = max((r.get("memory", 0) for r in results), default=0) // 1024
        for i, (r, t) in enumerate(zip(results, problem["tests"])):
            st = r["status"]
            if st != "Accepted":
                return STATUS_MAP.get(st, "RE"), {"test": i + 1, "status": st}, max_t, max_m
            if r["files"]["stdout"].split() != t["output"].split():
                return "WA", {"test": i + 1}, max_t, max_m
        return "AC", {"tests": len(results)}, max_t, max_m
    finally:
        if bin_id:
            gj_delete(bin_id)


class Worker:
    def __init__(self):
        self.kv = redis.from_url(VALKEY_URL, decode_responses=True, socket_timeout=10)
        self.db = psycopg.connect(DATABASE_URL, autocommit=True)
        try:
            self.kv.xgroup_create(STREAM, GROUP, id="0", mkstream=True)
        except redis.ResponseError as e:
            if "BUSYGROUP" not in str(e):
                raise
        self.last_claim = 0.0
        self.last_sweep = 0.0

    def process(self, msg_id, fields):
        sid = fields.get("id")
        row = self.db.execute(
            "UPDATE submissions SET status='JUDGING', started_at=now(), attempts=attempts+1 "
            "WHERE id=%s AND status IN ('QUEUED','JUDGING') "
            "RETURNING problem_id, language, source, attempts, extract(epoch from created_at)",
            (sid,),
        ).fetchone()
        if row is None:  # 이미 판정됨(중복 전달) 또는 없는 id
            self.kv.xack(STREAM, GROUP, msg_id)
            return
        problem_id, language, source, attempts, created = row
        BUSY.set(1)
        t0 = time.time()
        try:
            if attempts > MAX_ATTEMPTS:
                verdict, detail, tm, mem = "SE", {"reason": "max attempts"}, 0, 0
            else:
                verdict, detail, tm, mem = judge(PROBLEMS[problem_id], language, source)
        except (requests.RequestException, KeyError) as e:
            # go-judge가 응답하지 않으면 ACK하지 않는다. 다른 워커가 다시 가져간다.
            log.warning("채점 실패, 다시 시도 예정 id=%s err=%s", sid, type(e).__name__)
            BUSY.set(0)
            return
        if verdict == "SE" and attempts <= MAX_ATTEMPTS:
            BUSY.set(0)
            return
        done = self.db.execute(
            "UPDATE submissions SET status='DONE', verdict=%s, detail=%s, time_ms=%s, memory_kb=%s, finished_at=now() "
            "WHERE id=%s RETURNING extract(epoch from finished_at)",
            (verdict, json.dumps(detail), tm, mem, sid),
        ).fetchone()
        result = {"id": sid, "problem_id": problem_id, "language": language, "status": "DONE",
                  "verdict": verdict, "detail": detail, "time_ms": tm, "memory_kb": mem}
        try:
            self.kv.set(f"result:{sid}", json.dumps(result), ex=CACHE_TTL_S)
        except redis.RedisError:
            pass
        self.kv.xack(STREAM, GROUP, msg_id)
        RUN.observe(time.time() - t0)
        E2E.observe(float(done[0]) - float(created))
        VERDICTS.labels(verdict, language).inc()
        BUSY.set(0)
        log.info("판정 id=%s verdict=%s run=%.2fs", sid, verdict, time.time() - t0)

    def reclaim(self):
        _, msgs, _ = self.kv.xautoclaim(STREAM, GROUP, CONSUMER, min_idle_time=CLAIM_IDLE_MS, start_id="0-0", count=10)
        for msg_id, fields in msgs:
            if fields is None:
                continue
            CLAIMED.inc()
            log.info("XAUTOCLAIM으로 회수 msg=%s", msg_id)
            self.process(msg_id, fields)

    def sweep(self):
        # 한 번에 한 워커만 돈다.
        if not self.kv.set("lock:sweeper", CONSUMER, nx=True, ex=55):
            return
        rows = self.db.execute(
            "SELECT id FROM submissions WHERE status IN ('QUEUED','JUDGING') "
            "AND coalesce(started_at, created_at) < now() - make_interval(secs => %s) LIMIT 500",
            (SWEEP_AFTER_S,),
        ).fetchall()
        for (sid,) in rows:
            self.kv.xadd(STREAM, {"id": str(sid)})
            SWEPT.inc()
        if rows:
            log.info("sweeper가 %d건 다시 넣음", len(rows))

    def run(self):
        log.info("worker %s 시작 version=%s problems=%s", CONSUMER, APP_VERSION, sorted(PROBLEMS))
        while not stopping:
            now = time.time()
            if now - self.last_claim > 10:
                self.last_claim = now
                self.reclaim()
            if now - self.last_sweep > 60:
                self.last_sweep = now
                self.sweep()
            resp = self.kv.xreadgroup(GROUP, CONSUMER, {STREAM: ">"}, count=1, block=2000)
            for _, msgs in resp or []:
                for msg_id, fields in msgs:
                    self.process(msg_id, fields)
        log.info("정상 종료")


if __name__ == "__main__":
    start_http_server(int(os.getenv("METRICS_PORT", "9100")))
    while True:
        try:
            Worker().run()
            break
        except (redis.ConnectionError, psycopg.OperationalError) as e:
            if stopping:
                break
            log.warning("연결 실패, 3초 뒤 재시도: %s", type(e).__name__)
            time.sleep(3)
