"""judge-api: 제출 접수와 결과 조회.

흐름: POST /submissions -> PostgreSQL에 QUEUED 저장 -> Valkey Stream에 XADD -> 202 응답.
조회: GET /submissions/{id} -> Valkey 결과 캐시 -> 없으면 PostgreSQL.
"""
import json
import os
import time
import uuid
from contextlib import asynccontextmanager

import asyncpg
import redis.asyncio as redis
from fastapi import FastAPI, HTTPException, Request, Response
from prometheus_client import CONTENT_TYPE_LATEST, Counter, Histogram, generate_latest
from pydantic import BaseModel, Field

APP_VERSION = os.getenv("APP_VERSION", "dev")
DATABASE_URL = os.environ["DATABASE_URL"]
VALKEY_URL = os.getenv("VALKEY_URL", "redis://valkey:6379/0")
STREAM = os.getenv("STREAM", "judge:submissions")
STREAM_MAXLEN = int(os.getenv("STREAM_MAXLEN", "100000"))
MAX_SOURCE_BYTES = int(os.getenv("MAX_SOURCE_BYTES", "65536"))
LANGUAGES = {"c", "cpp", "python"}
PROBLEMS = set(os.getenv("PROBLEMS", "1,2,3").split(","))

REQ_LATENCY = Histogram(
    "judge_api_request_seconds", "API 요청 처리 시간", ["method", "route", "status"],
    buckets=(0.005, 0.01, 0.025, 0.05, 0.1, 0.2, 0.3, 0.5, 1, 2, 5),
)
SUBMITTED = Counter("judge_submissions_total", "접수된 제출 수", ["language"])
REJECTED = Counter("judge_submissions_rejected_total", "거절된 제출 수", ["reason"])
CACHE = Counter("judge_result_cache_total", "결과 캐시 조회", ["result"])

SCHEMA = """
CREATE TABLE IF NOT EXISTS submissions (
  id          uuid PRIMARY KEY,
  problem_id  text NOT NULL,
  language    text NOT NULL,
  source      text NOT NULL,
  status      text NOT NULL DEFAULT 'QUEUED',
  verdict     text,
  detail      jsonb,
  time_ms     integer,
  memory_kb   integer,
  attempts    integer NOT NULL DEFAULT 0,
  created_at  timestamptz NOT NULL DEFAULT now(),
  started_at  timestamptz,
  finished_at timestamptz
);
CREATE INDEX IF NOT EXISTS submissions_status_created ON submissions (status, created_at);
"""


@asynccontextmanager
async def lifespan(app: FastAPI):
    app.state.db = await asyncpg.create_pool(DATABASE_URL, min_size=1, max_size=int(os.getenv("DB_POOL", "10")))
    async with app.state.db.acquire() as c:
        await c.execute("SELECT pg_advisory_lock(42)")
        try:
            await c.execute(SCHEMA)
        finally:
            await c.execute("SELECT pg_advisory_unlock(42)")
    app.state.kv = redis.from_url(VALKEY_URL, decode_responses=True)
    yield
    await app.state.db.close()
    await app.state.kv.aclose()


app = FastAPI(title="judge-api", version=APP_VERSION, lifespan=lifespan)


@app.middleware("http")
async def metrics_mw(request: Request, call_next):
    start = time.perf_counter()
    status = 500
    try:
        resp = await call_next(request)
        status = resp.status_code
        return resp
    finally:
        route = request.scope.get("route")
        path = route.path if route else "unmatched"
        if path != "/metrics":
            REQ_LATENCY.labels(request.method, path, str(status)).observe(time.perf_counter() - start)


class SubmissionIn(BaseModel):
    # 클라이언트가 id(UUID)를 만들어 보내면 재시도해도 한 건으로 처리한다(멱등).
    id: uuid.UUID | None = None
    problem_id: str = Field(max_length=16)
    language: str = Field(max_length=16)
    source: str


@app.post("/submissions", status_code=202)
async def submit(body: SubmissionIn):
    if body.language not in LANGUAGES:
        REJECTED.labels("language").inc()
        raise HTTPException(400, f"language must be one of {sorted(LANGUAGES)}")
    if body.problem_id not in PROBLEMS:
        REJECTED.labels("problem").inc()
        raise HTTPException(404, "unknown problem")
    if len(body.source.encode()) > MAX_SOURCE_BYTES:
        REJECTED.labels("too_large").inc()
        raise HTTPException(413, f"source larger than {MAX_SOURCE_BYTES} bytes")
    sid = body.id or uuid.uuid4()
    # 1) DB에 먼저 남긴다. 큐에 넣기 전에 죽어도 재큐잉 루프(worker의 sweeper)가 다시 넣는다.
    inserted = await app.state.db.fetchval(
        "INSERT INTO submissions (id, problem_id, language, source) VALUES ($1,$2,$3,$4) "
        "ON CONFLICT (id) DO NOTHING RETURNING true",
        sid, body.problem_id, body.language, body.source,
    )
    if not inserted:  # 같은 id 재시도: 이미 접수됨
        return {"id": str(sid), "status": "QUEUED", "duplicate": True}
    # 2) 큐에 넣는다. 본문은 DB에 있으므로 id만 싣는다.
    try:
        await app.state.kv.xadd(STREAM, {"id": str(sid)}, maxlen=STREAM_MAXLEN, approximate=True)
    except redis.RedisError:
        # 큐가 잠시 죽어도 제출은 DB에 QUEUED로 남아 sweeper가 다시 넣는다. 유실이 아니다.
        REJECTED.labels("queue_down_deferred").inc()
    SUBMITTED.labels(body.language).inc()
    return {"id": str(sid), "status": "QUEUED"}


@app.get("/submissions/{sid}")
async def get_submission(sid: uuid.UUID):
    cached = await _cache_get(str(sid))
    if cached:
        CACHE.labels("hit").inc()
        return json.loads(cached)
    CACHE.labels("miss").inc()
    row = await app.state.db.fetchrow(
        "SELECT id, problem_id, language, status, verdict, detail, time_ms, memory_kb, created_at, finished_at "
        "FROM submissions WHERE id=$1", sid,
    )
    if not row:
        raise HTTPException(404, "not found")
    out = dict(row)
    out["id"] = str(out["id"])
    out["detail"] = json.loads(out["detail"]) if out["detail"] else None
    for k in ("created_at", "finished_at"):
        out[k] = out[k].isoformat() if out[k] else None
    return out


async def _cache_get(sid: str):
    try:
        return await app.state.kv.get(f"result:{sid}")
    except redis.RedisError:
        return None


@app.get("/healthz")
async def healthz():
    return {"status": "ok", "version": APP_VERSION}


@app.get("/readyz")
async def readyz():
    try:
        await app.state.db.fetchval("SELECT 1")
        await app.state.kv.ping()
    except Exception as e:  # noqa: BLE001
        raise HTTPException(503, f"not ready: {type(e).__name__}")
    return {"status": "ready"}


@app.get("/version")
async def version():
    return {"version": APP_VERSION}


@app.get("/metrics")
async def metrics():
    return Response(generate_latest(), media_type=CONTENT_TYPE_LATEST)
