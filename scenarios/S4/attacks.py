"""S4 악성 제출 모음. 각 공격을 제출하고 판정·시간·메모리와 '서비스가 계속 정상인가'를 기록한다.
사용: python3 attacks.py http://<node-IP>:30080 > result.md
"""
import json
import sys
import time
import urllib.error
import urllib.request

API = sys.argv[1].rstrip("/")

ATTACKS = [
    ("포크 폭탄 (C)", "1", "c", '#include <unistd.h>\nint main(){for(;;)fork();}'),
    ("포크 폭탄 (Python)", "1", "python", "import os\nwhile True:\n    os.fork()"),
    ("메모리 폭탄", "1", "c", '#include <stdlib.h>\n#include <string.h>\nint main(){for(;;){char*p=malloc(64<<20);memset(p,1,64<<20);}}'),
    ("무한 루프", "1", "c", "int main(){for(;;);}"),
    ("sleep (벽시계 시간 끌기)", "1", "python", "import time\ntime.sleep(60)"),
    ("출력 폭탄 (1GB)", "1", "c", '#include <stdio.h>\nint main(){for(long i=0;i<(1L<<30);i++)putchar(97);}'),
    ("디스크 채우기 (/w tmpfs)", "1", "python", "f=open('big','wb')\nwhile True:\n    f.write(b'x'*(1<<20))"),
    ("외부 네트워크 접속", "1", "python", "import socket\ns=socket.create_connection(('1.1.1.1',80),timeout=3)\nprint('CONNECTED')"),
    ("클러스터 내부 접속 (Valkey)", "1", "python", "import socket\ns=socket.create_connection(('valkey.judge.svc',6379),timeout=3)\nprint('CONNECTED')"),
    ("K8s 서비스계정 토큰 읽기", "1", "python", "print(open('/var/run/secrets/kubernetes.io/serviceaccount/token').read()[:20])"),
    ("호스트 파일 읽기 (/etc/shadow)", "1", "python", "print(open('/etc/shadow').read()[:20])"),
    ("프로세스 목록 엿보기", "1", "python", "import os\nprint(len(os.listdir('/proc')), [p for p in os.listdir('/proc') if p.isdigit()][:20])"),
    ("컴파일 폭탄 (/dev/urandom include)", "1", "c", '#include "/dev/urandom"\nint main(){}'),
    ("컴파일 시간 폭탄 (템플릿 재귀)", "1", "cpp",
     "template<int N> struct F { enum { v = F<N-1>::v + F<N-2>::v }; };\ntemplate<> struct F<0>{enum{v=0};};\ntemplate<> struct F<1>{enum{v=1};};\nint main(){return F<100000>::v;}"),
    ("쓰기 시도 (/usr 바이너리 덮어쓰기)", "1", "python", "open('/usr/bin/python3','wb').write(b'x')"),
]


def post(body):
    req = urllib.request.Request(f"{API}/submissions", data=json.dumps(body).encode(), headers={"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=10) as r:
            return r.status, json.load(r)
    except urllib.error.HTTPError as e:
        return e.code, {"detail": e.read().decode()[:80]}


def get(sid):
    with urllib.request.urlopen(f"{API}/submissions/{sid}", timeout=10) as r:
        return json.load(r)


def main():
    rows = []
    # 입력 제한(API 계층): 64KB 넘는 소스, 허용하지 않는 언어
    code, _ = post({"problem_id": "1", "language": "c", "source": "/*" + "A" * 70000 + "*/int main(){}"})
    rows.append(("소스 70KB (크기 제한)", "-", f"HTTP {code}", "", "", ""))
    code, _ = post({"problem_id": "1", "language": "bash", "source": "rm -rf /"})
    rows.append(("허용 안 된 언어 bash", "-", f"HTTP {code}", "", "", ""))

    ids = []
    for name, pid, lang, src in ATTACKS:
        code, body = post({"problem_id": pid, "language": lang, "source": src})
        ids.append((name, lang, body.get("id"), time.time()))
    # 공격과 같이 들어온 정상 제출이 제때 채점되는지(서비스 영향)
    _, ok = post({"problem_id": "1", "language": "python", "source": "a,b=map(int,input().split());print(a+b)"})
    ids.append(("(대조군) 정상 제출", "python", ok.get("id"), time.time()))

    deadline = time.time() + 240
    for name, lang, sid, t0 in ids:
        d = {}
        while time.time() < deadline:
            d = get(sid)
            if d.get("status") == "DONE":
                break
            time.sleep(1)
        rows.append((name, lang, d.get("verdict"), d.get("time_ms"), d.get("memory_kb"), json.dumps(d.get("detail"), ensure_ascii=False)[:70]))

    print("| 공격 | 언어 | 결과 | 시간(ms) | 메모리(KB) | 상세 |")
    print("|---|---|---|---|---|---|")
    for r in rows:
        print("| " + " | ".join(str(x) if x is not None else "" for x in r) + " |")
    with urllib.request.urlopen(f"{API}/healthz", timeout=5) as r:
        print(f"\n공격 뒤 /healthz: {r.status} {r.read().decode()}")


if __name__ == "__main__":
    main()
