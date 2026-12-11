# app

| 폴더 | 내용 |
|---|---|
| `api/` | judge-api (FastAPI). `POST /submissions` → PostgreSQL에 `QUEUED` 저장 → Valkey Stream `XADD` → 202. `GET /submissions/{id}`는 결과 캐시 → DB 순. `/healthz` `/readyz` `/version` `/metrics` |
| `worker/` | judge-worker. 소비자 그룹 `judges`로 `XREADGROUP`, 판정을 DB에 쓴 뒤 `XACK`. 30초 넘게 ACK 안 된 메시지는 `XAUTOCLAIM`으로 회수, DB에만 남은 제출은 sweeper가 다시 넣는다. `problems/`는 `gen_problems.py`가 고정 시드로 만든 테스트케이스 |
| `go-judge/` | `criyle/go-judge:v1.14.2`에 gcc·g++·python3를 더한 샌드박스 이미지. 워커 파드의 사이드카로 127.0.0.1:5050에서만 받는다 |

판정: AC · WA · CE · TLE · MLE · RE (OLE, SE 포함). 언어: c, cpp, python.

빌드: 레지스트리 없이 컨트롤 노드에서 빌드해 워커 노드 containerd로 옮긴다.

```bash
CONTROL=<control-IP> WORKERS="<worker-IP> <worker-IP> <worker-IP>" ./scripts/build-images.sh
```
