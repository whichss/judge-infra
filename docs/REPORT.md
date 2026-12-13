# 온라인 코딩 테스트 채점 서버

## 1. 문제 정의

과제에서 서비스를 만들어서 그 서비스를 운영해보는 것이었다. 많은 서비스들 중에서 온라인 코딩 테스트를 한 번 만들어 보기로 했다. 계획은 다음 조건을 정해 놓고 시작하였다.

- 시험은 90분 동안 치르고, 응시자는 100명 안팎이다.
- 마감 직전 10분에 제출이 몰린다.
- 접수한 제출은 하나도 잃지 않는다. 제출을 잃으면 응시자는 다시 낼 수 없고, 출제자는 누구의 제출이 사라졌는지 알 수 없다.
- 몰림과 장애 상황에서도 정해진 시간 안에 판정을 돌려준다.
- 접속은 학내망(VPN) 안에서만 한다.

본 과제는 이 조건을 받는 채점 서버를 Solid Cloud 위에 만들고, 조건을 실제로 지키는지 직접 측정하였다. 서비스는 코드를 받아 격리된 샌드박스에서 컴파일·실행하고 판정(AC · WA · TLE · MLE · RE · CE)을 돌려준다. 고객은 한 학과 단위의 응시자(학생)와 출제자(교수·조교)이다. 응시자 화면(웹 UI)은 범위에서 빼고, 응시자는 API(Swagger 화면 또는 클라이언트 프로그램)로 제출한다고 가정했다. 부하·장애 시험도 같은 API를 직접 부른다.

### 우선순위와 트레이드오프

| 순위 | 항목 | 이유 |
|---|---|---|
| 1순위 | 성능·확장 | 마감 직전 제출이 평균의 3배로 몰린다. 접수는 즉시, 채점은 정해진 시간 안에 끝나야 한다 |
| 2순위 | 비용 효율 | 시험은 한 달에 몇 번뿐이다. 시험이 없을 때는 자원을 돌려주고, 같은 vCPU로 더 많이 채점해야 한다 |

둘이 부딪히면 1순위를 택했다. 예를 들어 시험 시간에는 워커를 노드마다 하나씩 미리 띄워 두는데, 비용은 늘지만 노드 하나가 죽어도 채점이 바로 이어진다. 반대로 가용성은 3순위로 두어 DB와 큐는 하나씩만 두었다. 그 대신 5분 백업과 복원 시간을 실측해 SPOF의 영향을 숫자로 남겼다.

### 규모 가정과 산정 근거

| 항목 | 값 | 근거 |
|---|---|---|
| 동시 응시자 | 100명 | 한 분반 또는 학과 시험 |
| 평균 제출량 | 0.5건/초 | 응시자당 3분에 1회, 90분 시험 → 100 ÷ 180초 |
| 피크 제출량 | 1.5건/초 | 마감 직전 10분, 평균의 3배 |
| 결과 조회 | 최대 100 RPS | 응시자당 1초에 1회 폴링 |
| 제출 1건 채점 비용 | 가정 2 CPU초 → 실측 0.95 CPU초 | 가정은 C++ 컴파일 + 테스트케이스 20개. 실측은 램프 테스트 피크 구간의 go-judge CPU ÷ 판정 수 |
| 필요한 채점 코어 | 가정 3코어 → 실측 기준 약 1.4코어 | 1.5건/초 × 0.95 CPU초 |

### 수치 목표 (SLI · SLO)

| SLI | SLO | 측정 방법 |
|---|---|---|
| 접수 가용성 (5xx가 아닌 POST /submissions 비율) | 99.9% (30일 에러 버짓 43.2분) | k6, PromQL |
| 접수 API 지연 | p95 200ms 이하 | k6 |
| 채점 완료 시간 | 평균 부하 p95 10초, 피크 p95 30초 | worker의 `judge_e2e_seconds` |
| 제출 유실 | 0건 (노드 장애 중에도) | DB 제출 수와 k6 접수 수 대조 |
| 노드 장애 시 접수 중단 | 60초 이내 | 1초마다 `/readyz` 호출 기록 |
| DB RPO · RTO | 5분 · 15분 | 백업·복원 실측 |

## 2. 개발 환경

같은 채점 워커를 세 워커 노드에 나누어 배치 하면, 노드 하나를 꺼도 나머지 두 노드가 계속 채점한다. 그리고 꺼진 노드에 있던 제출이 다른 노드에서 다시 채점되는지 비교할 수 있다.

| 구분 | 실제 사용 환경 |
|---|---|
| 클라우드 | Solid Cloud(Apache CloudStack) CKS. |
| 노드 | Medium(2 vCPU / 4GiB) 4대 = control 1 + worker 3. Debian 11, 커널 5.10, cgroup v2 |
| 쿠버네티스 | v1.32.5, Calico. 컨테이너 런타임 containerd 1.7.18(워커) |
| 인프라 코드 | Terraform 1.x, cloudstack provider 0.5.0 |
| 애플리케이션 | Python 3.12. judge-api(FastAPI, asyncpg, redis.asyncio), judge-worker(psycopg3, redis, requests) |
| 샌드박스 | go-judge v1.14.2 + gcc · g++ · python3 (자체 이미지) |
| 데이터 | PostgreSQL 17.6(CloudNativePG 0.30.0), Valkey 9.0.1 |
| 확장·관측 | KEDA 2.18.3, metrics-server 3.14.0, kube-prometheus-stack 96.2.0, redis_exporter v1.80.1 |
| 검증 도구 | k6 1.4.2(클러스터 안 Job), conftest 0.71.1, Trivy 0.77.0, gitleaks |

<div class="pb"></div>

## 3. 전체 시스템 구조

![그림 1. 전체 구성. 표현 계층(응시자·운영자), 애플리케이션 계층(judge-api, judge-worker, go-judge), 데이터 계층(Valkey, PostgreSQL, 백업)으로 나뉜다.](../evidence/diagrams/architecture.png)

응시자는 judge-api에 코드를 제출한다. judge-api는 제출을 PostgreSQL에 먼저 저장하고, Valkey Stream에는 제출 id만 넣은 뒤 바로 202를 돌려준다. 채점은 judge-worker가 큐에서 꺼내 같은 파드 안의 go-judge 샌드박스에 맡긴다. 접수(빠름)와 채점(느림)을 큐로 나눈 것이 이 구조의 핵심이다. 그래서 마감 직전에 제출이 몰려도 접수 지연은 20ms대로 유지되고, 채점은 큐 길이를 보고 워커 수를 늘려 따라간다. 모니터링과 운영자(KEDA, CloudNativePG)는 컨트롤 노드에 모았다. 워커 노드가 죽는 실험(S1)을 할 때 관측 도구까지 같이 죽으면 장애 시각을 잴 수 없기 때문이다.

### 요청 처리 흐름

![그림 2. 제출 한 건의 처리 순서. 판정을 DB에 쓴 뒤에만 큐에서 지운다(XACK).](../evidence/diagrams/request-flow.png)

- 제출은 DB를 기준으로 하였다. 큐에 넣기 전에 judge-api가 죽어도 제출은 DB에 `QUEUED`로 남고, 워커의 sweeper가 다시 큐에 넣는다.
- 판정을 DB에 쓴 뒤에 `XACK`한다. 채점 도중 워커가 죽으면 메시지는 처리 중 목록(PEL)에 남고, 30초 뒤 다른 워커가 `XAUTOCLAIM`으로 가져간다.
- 같은 제출이 두 번 채점되지 않도록 `UPDATE … WHERE status IN ('QUEUED','JUDGING')`로 상태를 바꾼다. 이미 `DONE`이면 건너뛴다.
- 결과 조회는 Valkey 캐시(10분)를 먼저 보고, 없을 때만 DB를 읽는다. 응시자 폴링이 DB로 몰리지 않게 하기 위한 처리다.

### 단일 장애점(SPOF)

| 구성요소 | 개수 | 죽으면 | 현재 대응 | 남은 위험 |
|---|---|---|---|---|
| judge-api | 2~6 (노드 분산, PDB) | 남은 파드가 받음 | 노드 장애 시 30초 뒤 축출·재배치 | 엔드포인트에서 빠질 때까지 약 50초간 일부 요청 실패 → 클라이언트 재시도로 흡수 |
| judge-worker | 1~6 (KEDA) | 채점 지연 | XAUTOCLAIM 30초, 네이티브 사이드카 | - |
| Valkey | 1 | 접수는 DB에 남고 채점 정지 | AOF everysec, sweeper 재큐잉 | SPOF. 노드 로컬 디스크라 노드가 죽으면 그 노드가 돌아올 때까지 정지 |
| PostgreSQL | 1 | 접수·채점 모두 정지 | 5분 백업(다른 노드), 복원 실측 31초 | SPOF. 한도가 늘면 `instances: 2`(동기 복제) |
| 컨트롤 노드 | 1 | API 서버 정지(기존 파드는 계속 동작) | CKS가 관리 | CKS control 1대 |

데이터 계층의 SPOF는 한도(8 vCPU) 안에서 없애지 못했다. DB를 둘로 늘리면 채점 워커 자리가 그만큼 줄기 때문이다. 대신 DB와 Valkey를 S1 실험 대상 노드와 다른 노드에 두고, 백업 PVC도 DB와 다른 노드에 두었다.

### 컴포넌트 선택과 버린 대안

| 선택 | 이유 | 버린 대안 |
|---|---|---|
| Kubernetes(CKS) | KEDA·HPA로 접수와 채점을 따로 늘리고, 노드 장애 시 자동 재배치 | VM + systemd: 확장과 재배치를 직접 짜야 함 |
| go-judge | cgroup v2로 시간·메모리·프로세스 수 제한, REST API, MIT 라이선스 | isolate(cgroup v1 중심), Judge0(구성요소가 많아 한도에 비해 무거움) |
| Valkey Stream | 소비자 그룹·PEL·XAUTOCLAIM으로 적어도 한 번 처리, 결과 캐시 겸용 | RabbitMQ·Kafka: 8 vCPU 한도에 비해 무거움 |
| CloudNativePG | 운영자가 장애조치·복제를 관리, 증설 시 instances만 늘림 | Postgres StatefulSet 직접 운영 |
| KEDA(큐 lag 기준) | CPU가 아니라 기다리는 제출 수로 늘림 | HPA(CPU): CPU가 오를 때는 이미 큐가 쌓인 뒤 |
| local-path 볼륨 | CKS에 StorageClass가 없고, 새 볼륨은 스토리지 한도를 씀 | CloudStack CSI: 설치·권한 필요 |
| 레지스트리 없이 노드에 이미지 적재 | 외부 계정·토큰 없이 재현 | Docker Hub: 계정·토큰 관리 필요 |

### 네트워크와 접근 경로 분리

외부(VPN)에서 들어오는 길은 judge-api의 NodePort 30080 하나다. 운영자는 Grafana(30300)와 Prometheus(30090)로 본다. 클러스터 안에서는 NetworkPolicy로 필요한 경로만 열었다. 앱은 Valkey(6379)·PostgreSQL(5432)·DNS로만 나갈 수 있고, Valkey는 앱·KEDA·exporter·k6에서만 받는다. 채점 워커는 지표 수집(9100) 외에는 들어오는 연결이 없다. 제출된 코드는 go-judge가 만든 별도 네트워크 네임스페이스에서 돌기 때문에 외부와 클러스터 내부 어디에도 연결할 수 없다.

## 4. 주요 기능 및 알고리즘 설계

### 멱등 접수

클라이언트는 제출마다 UUID를 만들어 같이 보낸다. 서버는 `INSERT … ON CONFLICT (id) DO NOTHING`으로 저장하므로, 같은 제출을 몇 번 다시 보내도 DB에는 한 건만 남는다. 응답을 받지 못한 클라이언트가 안심하고 재시도할 수 있게 하기 위한 처리다. 재시도 간격은 1·2·4·8·16·32초로 늘렸다(합계 약 63초). 처음에는 1초 간격 5회로 두었는데, 노드 장애 감지(약 55초)보다 재시도 시간이 짧아 1건이 접수를 포기했다.

### 적어도 한 번 처리와 중복 방지

| 상황 | 일어나는 일 | 결과 |
|---|---|---|
| 채점 중 워커 종료 | 메시지가 PEL에 남음 → 30초 뒤 다른 워커가 XAUTOCLAIM | 다시 채점, `attempts=2` |
| 큐에 넣기 전 API 종료 | DB에는 `QUEUED`로 남음 → sweeper가 다시 XADD | 다시 채점 |
| 같은 메시지가 두 번 배달 | `WHERE status IN ('QUEUED','JUDGING')`이 0행 | 바로 XACK, 판정은 한 번 |
| 3회 넘게 실패 | `SE`(시스템 오류)로 확정 | 무한 재시도 방지 |

그래서 메시지가 두 번 배달되어도 판정은 한 번만 기록된다.

### 큐 길이로 늘리는 채점 워커

| 대상 | 기준 | 범위 |
|---|---|---|
| judge-worker | KEDA redis-streams: 큐 lag 3건당 파드 1개 | 1~6 (시험 시간에는 최소 3) |
| judge-api | HPA: CPU 70% | 2~6 |

CPU로 워커를 늘리면 이미 채점이 밀린 뒤에야 반응한다. 큐 lag은 아직 아무도 꺼내지 않은 제출 수이므로 채점이 시작되기 전에 늘어난다.

### 노드 장애 대응

API·워커 파드는 노드가 NotReady가 되고 30초 뒤 다른 노드로 옮겨지게 했다. 노드 감지 시간(약 55초)은 CKS가 관리하는 설정이라 바꿀 수 없었다.

### 백업

5분마다 CronJob이 `pg_dump -Fc`로 덤프를 만들어 DB와 다른 노드의 PVC에 12개(1시간)까지 보관한다. 복원은 새 CloudNativePG 클러스터를 만들고 최신 덤프를 `pg_restore` 하는 방식으로, 운영 DB를 건드리지 않고 시험했다.

## 5. 핵심 코드 설명

### DB에 먼저 남기고 큐에는 id만 넣는 접수

```python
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
    REJECTED.labels("queue_down_deferred").inc()
SUBMITTED.labels(body.language).inc()
return {"id": str(sid), "status": "QUEUED"}
```
*app/api/main.py · 107~123 행*

저장 순서가 DB → 큐인 이유는 둘 중 하나만 성공했을 때를 생각하면 알 수 있다. 큐에만 있고 DB에 없으면 워커가 채점할 원본이 없다. 반대로 DB에만 있으면 sweeper가 나중에 찾아 다시 넣을 수 있다. 그래서 DB 저장이 끝난 순간을 접수로 보고 202를 돌려준다.

`RETURNING true`가 비어 있으면 같은 id가 이미 있다는 뜻이다. 이때는 큐에 다시 넣지 않고 `duplicate`만 표시해 돌려준다. 클라이언트 재시도로 같은 제출이 두 번 채점되는 일을 막는다.

### 판정 저장 뒤에만 지우는 워커

```python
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
    ...
    except (requests.RequestException, KeyError) as e:
        # go-judge가 응답하지 않으면 ACK하지 않는다. 다른 워커가 다시 가져간다.
        return
    ...
    done = self.db.execute("UPDATE submissions SET status='DONE', verdict=%s, ... WHERE id=%s ...")
    self.kv.set(f"result:{sid}", json.dumps(result), ex=CACHE_TTL_S)
    self.kv.xack(STREAM, GROUP, msg_id)
```
*app/worker/worker.py · 154~192 행 (중간 생략)*

`process()`는 상태를 `JUDGING`으로 바꾸는 동시에 시도 횟수를 하나 올린다. `WHERE status IN ('QUEUED','JUDGING')` 조건 때문에 이미 끝난 제출은 0행이 되고, 워커는 채점 없이 XACK만 한다. `JUDGING`을 포함한 이유는, 채점 도중 죽은 워커가 남긴 제출을 다른 워커가 이어받아야 하기 때문이다.

go-judge가 응답하지 않으면 XACK하지 않고 그냥 돌아간다. 그러면 메시지는 PEL에 남고 30초 뒤 `reclaim()`이 회수한다. 판정을 DB에 쓰고, 캐시를 채우고, 마지막에 XACK 한다. 이 순서가 바뀌면 판정이 저장되기 전에 메시지가 지워져 제출을 잃을 수 있다.

### 30초 넘게 끝나지 않은 메시지 회수

```python
def reclaim(self):
    _, msgs, _ = self.kv.xautoclaim(STREAM, GROUP, CONSUMER,
                                    min_idle_time=CLAIM_IDLE_MS, start_id="0-0", count=10)
    for msg_id, fields in msgs:
        if fields is None:
            continue
        CLAIMED.inc()
        self.process(msg_id, fields)
```
*app/worker/worker.py · 199~206 행*

`XAUTOCLAIM`은 다른 소비자가 가져간 뒤 30초(`CLAIM_IDLE_MS`) 넘게 ACK하지 않은 메시지를 자기 것으로 옮긴다. 회수할 때마다 `judge_reclaimed_total`을 올려 두었기 때문에, 그래프에서 언제 몇 건이 다시 채점됐는지를 볼 수 있다. 램프 테스트에서 채점 완료 최대가 41초로 튄 원인도 이 카운터와 DB의 `attempts=2`로 찾았다.

### 노드 장애 시 30초 뒤 다른 노드로

```yaml
{{- define "judge.tolerations" -}}
{{- with .Values.nodeFailureToleration }}
tolerations:
  - { key: node.kubernetes.io/unreachable, operator: Exists, effect: NoExecute, tolerationSeconds: {{ . }} }
  - { key: node.kubernetes.io/not-ready, operator: Exists, effect: NoExecute, tolerationSeconds: {{ . }} }
{{- end }}
{{- end -}}
```
*config/deploy/judge/templates/_helpers.tpl · 21~27 행*

쿠버네티스는 노드가 응답하지 않으면 `unreachable` taint를 붙이고, 파드는 기본적으로 이 taint를 300초 동안 견딘다. 이 값을 30초로 줄이면 NotReady 30초 뒤 파드가 축출되어 다른 노드에 새로 뜬다. 값은 `values.yaml`의 `nodeFailureToleration: 30` 한 곳에서 바꾼다.

### 워커보다 늦게 내려가는 샌드박스

```yaml
initContainers:
  - name: go-judge
    restartPolicy: Always          # 네이티브 사이드카: worker보다 먼저 뜨고 나중에 내려간다
    image: "{{ .Values.image.gojudge }}:{{ .Values.image.tag }}"
    args: ["-http-addr=127.0.0.1:5050", "-parallelism={{ .Values.worker.gojudge.parallelism }}",
           "-container-cred-start={{ .Values.worker.gojudge.credStart }}"]
    securityContext: { privileged: true, runAsNonRoot: false, runAsUser: 0, runAsGroup: 0 }
```
*config/deploy/judge/templates/worker.yaml · 21~26 행*

처음에는 go-judge를 일반 컨테이너로 두었다. 그러자 KEDA가 워커를 줄일 때 worker와 go-judge가 동시에 종료 신호를 받고, go-judge가 먼저 죽어 채점 중이던 제출이 실패했다. `initContainers`에 `restartPolicy: Always`를 주면 쿠버네티스 1.29부터 지원하는 네이티브 사이드카가 되어, worker가 끝난 뒤에 내려간다. `127.0.0.1`에만 열어 같은 파드의 worker만 부를 수 있고, `-container-cred-start=10000`으로 제출 코드를 비루트 uid로 실행한다.

| 함수 또는 설정 | 로직 | 사용 도구 |
|---|---|---|
| `submit()` | 클라이언트 UUID로 DB에 먼저 저장, 큐에는 id만 | asyncpg, redis.asyncio |
| `process()` | 상태 조건 UPDATE로 중복 방지, 판정 저장 뒤 XACK | psycopg3, redis |
| `reclaim()` · `sweep()` | 30초 넘은 메시지 회수, 큐에 없는 QUEUED 재투입 | XAUTOCLAIM, SET NX 잠금 |
| `judge.tolerations` | 노드 장애 시 30초 뒤 축출 | Helm 템플릿 |
| k6 `judge.js` | 실패 시 같은 UUID로 1·2·4·8·16·32초 재시도 | k6 1.4.2 |


## 6. 구축과 재현성

### 배포 흐름

![그림 3. 배포 흐름. 클라우드 자원은 Terraform으로만 만들고, 클러스터 안 자원은 버전을 고정한 스크립트와 Helm 차트로 설치한다.](../evidence/diagrams/deploy-flow.png)

| 단계 | 도구 | 파일 |
|---|---|---|
| 클러스터 | Terraform (cloudstack 0.5.0) | `terraform/10-cluster` |
| 컨트롤 노드 도구 | kubectl 1.32.5, helm 3.22.0, docker-ce | `RUNBOOK.md` 3단계 |
| 플랫폼 | helm·kubectl, 차트 버전 고정 | `scripts/platform-install.sh`, `config/platform/` |
| 이미지 | docker build → 워커 containerd에 적재, 태그 = 커밋 해시 | `scripts/build-images.sh`, `app/` |
| 앱 | Helm 차트 (`--reset-values`) | `config/deploy/judge` |
| 확인 | 스모크, k6 Job, S1·S4·DB 복원 스크립트 | `tests/`, `scenarios/` |

### Terraform 구성과 변수 분리

클러스터는 `cloudstack_ssh_keypair`와 `cloudstack_kubernetes_cluster` 두 자원이다. 오퍼링·노드 수·디스크·네트워크는 모두 변수로 두었고, 실제 값은 `terraform.tfvars`에, 형식은 `terraform.tfvars.example`에 남겼다. API 키 변수는 `sensitive = true`라 plan 출력에 값이 찍히지 않는다. 워커 수는 한도 증설 뒤 `worker_size = 3`으로 바꿔 apply 했다.

| 검사 | 대상 | 결과 |
|---|---|---|
| `terraform fmt -check` · `validate` | `10-cluster` | 통과 |
| `terraform plan` | `10-cluster` | No changes (코드와 실제 자원이 같음) |
| Trivy config | `terraform/` | 잘못된 설정 0건 |
| conftest (Policy as Code) | `terraform/10-cluster` | 규칙 5개 통과 |
| conftest (plan 결과) | `terraform show -json` | 규칙 6개 통과, 어긴 plan 2개 걸러짐 |

### Terraform으로 만들지 않은 인프라 자원과 사유

안내서가 예로 든 자원 가운데 네트워크·로드 밸런서·보안 규칙·스토리지는 Terraform 자원으로 따로 만들지 않았다. CloudStack API로 조회한 값을 근거로 사유와 대체 수단을 정리했다.

| 자원 | 지금 구성 | Terraform으로 따로 만들지 않은 사유 | 대체 수단 |
|---|---|---|---|
| 네트워크 | 학교에서 제공하는 공유 네트워크(`DefaultSharedNetworkOffering`)를 ID 변수로 지정 | VPN에서 바로 닿는 망이 이 공유망이기 때문이다 | `shared_network_id` 변수, 클러스터 안 NetworkPolicy로 경로 분리 |
| 로드 밸런서 | 없음. NodePort(30080)로 노드 어디로 들어와도 Service가 파드에 분산 | 공유망이 제공하는 서비스가 DHCP·DNS·UserData뿐이라 이 망에는 LB 규칙을 걸 수 없다 | kube-proxy Service 분산 + HPA·KEDA |
| 보안 규칙(방화벽) | Terraform 규칙 없음 | 같은 이유로 공유망에는 Firewall 서비스가 없다 | NetworkPolicy 3개(앱 egress, 데이터 ingress, 워커 ingress), 샌드박스 격리 |
| 스토리지 | 노드 루트 디스크 40GB(`noderootdisksize`) + 클러스터 안 local-path 볼륨 | 별도 볼륨은 스토리지 한도(120GiB)를 쓰고 CSI 설치·권한이 필요하다 | `node_root_disk_gb` 변수, `local-path` StorageClass |

다만 계정에는 Firewall·Lb를 지원하는 격리 네트워크 오퍼링이 열려 있고 한도도 공인 IP 8개·네트워크 4개가 남아 있었다. 즉 Provider가 지원하지 않아서가 아니라, VPN 접속 경로를 그대로 쓰기 위해 공유망을 고른 설계 선택이다. 격리망으로 옮기면 `cloudstack_network`, `cloudstack_firewall`, `cloudstack_loadbalancer_rule`을 Terraform으로 만들 수 있으므로 이를 개선 방향으로 둔다.

### Terraform 밖에서 한 일과 사유

| 한 일 | 방법 | 사유 |
|---|---|---|
| 노드 안 도구 설치(kubectl, helm, docker-ce) | SSH | VM 안의 소프트웨어는 Terraform 범위 밖 |
| 플랫폼·앱 설치 | helm·kubectl | 클러스터 안 자원. 버전과 값은 저장소에 고정 |
| 이미지 배포 | `docker save` → `ctr import` | 레지스트리 계정 없이 재현하기 위해 |
| S1 장애 주입(VM 정지·시작) | CloudStack API (`scripts/cs.py`) | 자원 생성이 아니라 일시 조작. 콘솔의 Stop과 같은 동작을 시각 기록과 함께 자동화 |

컨트롤 노드에 docker-ce를 설치하면서 `containerd.io` 패키지가 1.7.18에서 2.3.4로 올라갔다. 기존 `/etc/containerd/config.toml`이 유지되어 kubelet과 파드에는 영향이 없었다(설치 직후 노드 Ready, kubelet 오류 0건).

### destroy 후 재생성

모든 측정을 마친 뒤 클러스터를 `terraform destroy`로 지우고 `terraform apply`로 다시 만들었다. destroy와 apply는 사람이 직접 실행했고(CLAUDE.md), 이후 재설치와 확인은 위 배포 흐름 ②~⑥을 그대로 다시 실행했다. 시간은 zsh `time`과 스크립트 시작·종료 시각으로 잰 실측값이다.

| 단계 | 명령 | 결과 | 걸린 시간 |
|---|---|---|---|
| ① 삭제 | `terraform destroy` | `Destroy complete! Resources: 2 destroyed.` (클러스터 + SSH 키) | 3분 5초 (클러스터 삭제 3분 1초) |
| ② 계획 | `terraform plan` | `Plan: 2 to add, 0 to change, 0 to destroy.` (`size = 3`, `noderootdisksize = 40`) | 0.2초 |
| ③ 생성 | `terraform apply` | `Apply complete! Resources: 2 added.`, 상태 `Running`, 노드 4대 Ready | 4분 34초 (클러스터 생성 4분 16초) |
| ④ 컨트롤 노드 도구 | kubectl·kubeconfig·helm, docker-ce | helm v3.22.0, docker 29.8.0, cgroup v2, 노드 4대 Ready 유지 | 33초 |
| ⑤ 이미지 | `scripts/build-images.sh e485bf3` | 이미지 3개를 워커 3대 containerd에 적재 | 4분 24초 (빌드 캐시 사용한 재시도) |
| ⑥ 플랫폼 | `scripts/platform-install.sh` | 차트 4개 deployed, Valkey·judge-db Ready, 백업 CronJob | 3분 22초 |
| ⑦ 앱 | `helm upgrade --install judge ... --reset-values` | `STATUS: deployed`, `/version` = e485bf3 | 5초 |
| ⑧ 확인 | `tests/smoke/smoke.sh` | 8건 모두 기대 판정(AC 3, WA, CE, TLE, MLE, RE) | 약 20초 |

지운 뒤의 plan이 정확히 2개 추가로 나와, 코드와 변수 파일만으로 같은 구성(노드 4대, Medium, 디스크 40GB)이 다시 만들어진다는 것을 확인했다.

재생성하면서 두 가지를 새로 알게 됐다. 첫째, 새 VM이 예전 VM의 사설 IP를 다시 받아 SSH 호스트 키 검사(`accept-new`)가 실패했다. 예전 키를 `ssh-keygen -R`로 지운 뒤 다시 실행했고, 첫 이미지 전송 시도는 이 때문에 실패해 위 ⑤의 시간은 빌드 캐시를 쓴 두 번째 시도 값이다. 둘째, CloudStack provider가 상태 파일의 `ip_address`를 채우지 않아 Terraform 출력만으로는 컨트롤 노드 주소를 알 수 없었다. 워커 노드의 kubelet 설정에 적힌 API 서버 주소로 찾았다.

### 서비스 동작 확인

```console
$ kubectl get nodes -o custom-columns=...
NAME                                 STATUS   VERSION   CPU   MEMORY      RUNTIME
judge-32243778-control-1a264d3a9a6   Ready    v1.32.5   2     4013504Ki   containerd://2.3.4
judge-32243778-node-1a264d40713      Ready    v1.32.5   2     4013504Ki   containerd://1.7.18
judge-32243778-node-1a264f2cba6      Ready    v1.32.5   2     4013504Ki   containerd://1.7.18
judge-32243778-node-1a264f3437f      Ready    v1.32.5   2     4013504Ki   containerd://1.7.18

$ helm list -A
NAME            NAMESPACE     CHART                                STATUS
cnpg            cnpg-system   cloudnative-pg-0.30.0                deployed
judge           judge         judge-0.1.0                          deployed
keda            keda          keda-2.18.3                          deployed
kps             monitoring    kube-prometheus-stack-96.2.0         deployed
metrics-server  kube-system   metrics-server-3.14.0                deployed

$ kubectl -n judge get hpa,scaledobject
NAME           TARGET(CPU%)   MIN   MAX   NOW
judge-api      70             2     6     2
NAME           TRIGGER         LAG   MIN   MAX   READY
judge-worker   redis-streams   3     1     6     True
```
*노드 4대 = 8 vCPU / 16GiB, 플랫폼 5종, 자동 확장 설정 (2026-12-11 23:1x KST)*

```console
$ API=http://127.0.0.1:30080 ./tests/smoke/smoke.sh
CASE     STATUS   VERDICT ms     detail
AC_c     DONE     AC      0      {"tests": 10}
AC_cpp   DONE     AC      8      {"tests": 10}
AC_py    DONE     AC      16     {"tests": 10}
WA_c     DONE     WA      0      {"test": 1}
CE_c     DONE     CE      0      {"stderr": "main.c:1:11: error: expected declaration specifi
TLE_py   DONE     TLE     1097   {"test": 7, "status": "Time Limit Exceeded"}
MLE_c    DONE     MLE     43     {"test": 1, "status": "Memory Limit Exceeded"}
RE_py    DONE     RE      15     {"test": 1, "status": "Nonzero Exit Status"}
```
*tests/smoke/smoke.sh · 판정 6종을 하나씩 제출 (보안 보강 배포 뒤 재실행)*

스모크 테스트는 C·C++·Python 정답과 오답·컴파일 에러·시간 초과·메모리 초과·런타임 에러를 하나씩 제출하고 기대한 판정이 나오는지 본다. 배포할 때마다 실행했고, 보안 설정을 바꾼 뒤에도 8건 모두 기대와 같았다.

![그림 4. judge-api의 Swagger 화면. 제출, 결과 조회, 상태 확인(/healthz, /readyz), 버전, 지표(/metrics)를 제공한다. 버전 표시는 이미지 태그(커밋 해시)다.](../evidence/screens/swagger.png)


## 7. 측정 결과

### 실험 시간의 기준

모든 시각은 한국 시각(KST)이다. 수치는 k6 요약 JSON, Prometheus, DB 조회 중 두 곳 이상에서 맞춰 본 값만 적었다. 예를 들어 S1 개선 후 구간의 접수 수는 Prometheus가 573.7건, k6가 569건이었다. 차이 0.8%는 `increase()`가 구간 양 끝의 값을 추정해 채우기 때문에 생기는 차이다.

### 부하 테스트 (k6 램프)

k6를 클러스터 안 Job으로 돌려 0.5건/초 3분 → 1.5건/초 3분 → 3건/초 2분(설계 피크의 2배)으로 제출을 늘렸다. 제출마다 1초 간격으로 결과를 조회해 실제 응시자처럼 행동하게 했다. 제출 혼합은 C++ 정답 35%, C 정답 25%, Python 정답 25%, Python 오답 10%, Python 시간 초과 5%다(가정).

| 지표 (k6, 전체 구간) | 값 | 목표 | 판정 |
|---|---|---|---|
| 제출 수 | 869건 | | |
| 접수 실패 | 0건 (0%) | 0.1% 미만 | 통과 |
| 접수 API p95 / p99 / 최대 | 24.4ms / 32.6ms / 430.9ms | p95 200ms | 통과 |
| 채점 완료 p50 / p95 / p99 (폴링 포함) | 1.03초 / 4.07초 / 6.09초 | 피크 p95 30초 | 통과 |
| 끝나지 않은 제출 | 0건 | 0건 | 통과 |
| 기대 판정과 일치 | 869 / 869 | | 통과 |

![그림 5. 램프 테스트(2026-12-11 21:18~21:29 KST). 판정 처리량, 채점 완료 시간, 큐 대기, 준비된 파드 수, 노드 CPU, 노드 상태를 Prometheus에서 그렸다. 그래프 축은 UTC(한국 시각 −9시간)다.](../evidence/load/ramp.png)

| 구간 (서버 측) | 채점 완료 p50 | 채점 완료 p95 | 노드 평균 CPU | 워커 파드 |
|---|---|---|---|---|
| 평균 0.5건/초 | 0.42초 | 2.16초 | 13.6% | 1 |
| 피크 1.5건/초 | 0.82초 | 3.66초 | 26.4% | 1 → 2 |
| 초과 3건/초 | 0.45초 | 1.99초 | 37.4% | 3 → 4 |

큐 lag이 최대 13건까지 쌓였을 때 KEDA가 워커를 1 → 2 → 3 → 4로 늘렸고, 늘어난 뒤 p95가 다시 내려갔다. 피크의 2배를 넣어도 노드 평균 CPU는 37.4%였으므로 이 규모에서는 채점 용량이 남는다. 클라이언트 측 채점 완료 시간이 서버 측보다 큰 것은 1초 폴링 간격 때문이다(최대 +1초).

### 병목 분석과 개선 전후

| 병목 | 개선 전 (실측) | 원인 | 조치 | 개선 후 (실측) |
|---|---|---|---|---|
| 채점 완료 최대 41초 (p99 6.1초와 동떨어짐) | 2건이 33초·41초, 둘 다 `attempts=2` | 워커 축소 때 go-judge가 worker와 동시에 종료 | 네이티브 사이드카 | 워커 축소(4 → 3) 중 회수 0건, 최대 18.1초 |
| 노드 장애 시 파드가 죽은 노드에 묶임 | 재배치까지 5분 19초 | 기본 축출 대기 300초 | `tolerationSeconds: 30` | 1분 32초 |
| API 지표가 실제보다 큼 | 0.5건/초가 0.87건/초로 보임 | uvicorn 프로세스 2개가 카운터를 따로 가짐 | 파드당 프로세스 1개 + HPA | Prometheus 573.7건 · k6 569건 |

### SLO 달성 여부

| SLI | SLO | 실측 | 판정 |
|---|---|---|---|
| 접수 가용성 | 99.9% | 램프 869건 실패 0건. S1 중 1회 시도 실패 40~45건, 재시도 후 최종 실패 0건 | 통과 |
| 접수 API p95 | 200ms 이하 | 24.4ms (램프), 20.6ms (S1 개선 후) | 통과 |
| 채점 완료 p95 | 평균 10초 · 피크 30초 | 평균 2.16초 · 피크 3.66초 (서버 측) | 통과 |
| 제출 유실 | 0건 | 램프 0건, S1 세 번 모두 0 / 569 | 통과 |
| 노드 장애 시 접수 중단 | 60초 이내 | 개선 전 51초, 개선 후 52초 | 통과 |
| DB RPO · RTO | 5분 · 15분 | RPO 최대 5분 3초(이번 시험 40초), RTO 31초 | 통과 |

결과 조회 100 RPS(응시자 폴링 최대치)는 따로 부하를 주지 않았다. 램프 테스트의 폴링은 초당 최대 약 9건이었다(제출 3건/초 × 채점 완료까지 평균 2~3회, 추정).

#### 가용성(%) 계산

가용성은 위 실측값으로 계산했다(계산값이며 30일 연속 측정은 아니다).

| 구간 | 계산 | 가용성 |
|---|---|---|
| 램프 테스트 (2회) | 접수 성공 869/869, 870/870 | 100% |
| S1 노드 장애 10분 구간, 요청 1회 기준 | 첫 시도 성공 (569 − 44) / 569 | 92.3% |
| S1 노드 장애 10분 구간, 재시도 포함 최종 | 569/569 | 100% |
| 30일 에러 버짓으로 환산 | 99.9% = 43.2분. 노드 장애 1번에 접수 중단 약 52초 | 한 달 약 49번까지 허용 |

클라이언트 재시도까지 포함한 최종 접수 가용성은 모든 시험에서 100%였다. 재시도 없이 요청 한 번만 보면 노드가 죽은 약 52초 동안 일부가 실패해 그 10분 구간은 92.3%였다. 이 52초가 에러 버짓을 쓰는 부분이고, 99.9%를 기준으로 하면 같은 장애가 한 달에 약 49번까지 일어나도 SLO 안이다.

### 자원 사용률과 캐시 히트율

재생성한 클러스터에서 같은 램프 부하(제출 870건, 10분 17초)를 다시 걸고 Prometheus로 쟀다(2026-12-13 01:36~01:46 KST). 접수 실패 0건, 접수 p95 23.6ms로 첫 램프(24.4ms)와 거의 같아 재생성 뒤에도 성능이 재현됐다.

| 지표 | 값 | 출처 |
|---|---|---|
| 클러스터 CPU 사용률 | 평균 25.2%, 최대 45.2% | `node_cpu_seconds_total` |
| 클러스터 메모리 사용률 | 최대 37.2% | `node_memory_MemAvailable_bytes` |
| 노드별 메모리 최대 | 워커 3대 24.4~25.7%, 컨트롤 76.4% | 같음 |
| 네임스페이스별 메모리(working set) 최대 | kube-system 2.03GiB, judge 1.18GiB, monitoring 1.00GiB, keda 0.09GiB | `container_memory_working_set_bytes` |
| 결과 캐시 히트율 (앱) | 883 / 1,768 = 49.9% | `judge_result_cache_total` |

캐시 히트율이 50%인 것은 폴링 구조 때문이다. 판정이 끝나기 전의 폴링은 캐시에 결과가 아직 없어 DB를 읽고(miss), 끝난 뒤의 폴링은 워커가 넣어 둔 결과를 캐시에서 바로 읽는다(hit). 이번 부하는 제출 1건당 폴링이 평균 약 2회라 절반씩 나왔다. 채점이 끝난 뒤 응시자가 결과 화면을 여러 번 새로 고치는 실제 시험에서는 hit 쪽이 늘어난다고 추정된다. 메모리는 컨트롤 노드가 가장 높았고, 워커는 4분의 1 정도만 써서 메모리보다 CPU가 먼저 한계에 닿는 구조다.

### 백업과 복원 (RPO · RTO)

운영 DB는 그대로 두고, 새 CloudNativePG 클러스터(`judge-db-restore`)에 최신 덤프를 복원했다. 정기 백업 직후 제출 24건을 더 넣고, 그 시각을 장애로 보았다.

| 백업 | 장애로 본 시각 | 새 DB 준비 | 복원 완료 |
|---|---|---|---|
| 22:40:00 | 22:40:40 | 22:41:06 (+26초) | 22:41:11 (+31초) |

| 지표 | 목표 | 실측 | 판정 |
|---|---|---|---|
| RTO (새 DB 생성 → 복원 완료) | 15분 | 31초 | 통과 |
| RPO (마지막 백업 이후 잃는 데이터) | 5분 | 이번 시험 40초 · 24건 (3,240 → 3,216행). 최악은 백업 주기 5분 + 덤프 3초 | 통과 |

데이터가 작아 복원이 빨랐다. 데이터가 커지면 복원 시간이 늘어나므로 이 값은 이 규모에서의 값이다. RTO는 DB 복원까지의 시간이며, 앱을 복원 DB로 전환하는 시간은 재지 않았다. 백업 사이에 들어온 제출은 잃지만, 클라이언트가 같은 UUID로 다시 보내면 복구 뒤 다시 접수된다.

## 8. 보안

| 계층 | 조치 | 확인 |
|---|---|---|
| 입력 | 언어 3종 화이트리스트, 문제 id 확인, 소스 64KB 제한, 결과 출력 1MB 제한 | S4에서 70KB → 413, bash → 400 |
| 샌드박스 | go-judge: cgroup v2 CPU·메모리·프로세스 수 제한, 별도 네트워크 네임스페이스, 읽기 전용 바인드 마운트, tmpfs 작업 폴더, 비루트 uid | S4 공격 15종 |
| 파드 | api·worker·valkey·백업은 비루트, 읽기 전용 루트, capabilities 제거, seccomp RuntimeDefault, 서비스 계정 토큰 미마운트. go-judge만 privileged이고 127.0.0.1에만 연다 | Trivy, conftest |
| 네트워크 | NetworkPolicy | `networkpolicy.yaml` |
| 시크릿 | DB 비밀번호는 CloudNativePG가 만든 Secret에서 env로만 주입. tfvars·kubeconfig·tfstate는 커밋하지 않음. 커밋 전 gitleaks 훅 | gitleaks 유출 0건 |
| 라이선스 | 사용한 오픈소스의 이름·버전·라이선스·출처 | `THIRD_PARTY.md` |

### 정적 분석과 조치

`scripts/check.sh` 한 번으로 아래 검사를 모두 돌리고 결과를 `evidence/static-analysis/`에 남긴다. 클라우드에는 접속하지 않는다.

| 도구 | 대상 | 결과 |
|---|---|---|
| terraform fmt · validate | `terraform/` | 통과 |
| Trivy config | `terraform/` | 잘못된 설정 0건 |
| Trivy config | Dockerfile, Helm 차트, 플랫폼 매니페스트 | HIGH 9건 → 보강 후 4건 (남은 것은 수용, 아래) |
| conftest (OPA) | Terraform, Helm 렌더링 결과, 플랫폼 매니페스트 | Terraform 5개 · 쿠버네티스 108개 규칙 통과 |
| gitleaks | 저장소 전체 | 유출 0건 |
| tflint v0.66.0 (recommended) | `10-cluster` | 지적 0건 |
| conftest (plan 결과) | `terraform show -json` | 규칙 6개 통과, 일부러 어긴 plan 2개 걸러짐 |

#### 파이프라인 (GitHub Actions)

같은 검사를 push·PR마다 자동으로 돌리도록 `.github/workflows/check.yml`을 두었다. 클라우드 자격증명을 쓰지 않으므로 plan·apply는 들어 있지 않고, plan 결과 정책 검사와 apply는 VPN 안에서 사람이 실행한다.

| 잡 | 단계 | 실패 조건 |
|---|---|---|
| terraform | `fmt -check -recursive`, `init -backend=false` + `validate`, tflint | 형식·문법·lint 지적 |
| security | Trivy config(`terraform/`), Trivy config(`app/`·`config/`, 보고만), conftest(Terraform·Helm·플랫폼), 위반 예시는 실패해야 통과, gitleaks(이력 전체) | Terraform HIGH·CRITICAL, 정책 위반, 위반 예시가 통과, 시크릿 발견 |

도구 버전은 로컬과 같게 고정했고, 같은 단계를 깨끗한 복사본에서 먼저 실행해 모두 통과하는 것을 확인했다.

| Trivy 지적 | 처리 |
|---|---|
| 파드 기본 보안 컨텍스트 (api, worker, valkey-exporter, db-backup) | 파드에 비루트·seccomp 추가 → 해소 |
| db-backup·valkey의 seccomp, 권한 상승, 쓰기 가능 루트 | 비루트(uid 26)·읽기 전용 루트·seccomp 추가 → 해소 |
| go-judge privileged, 쓰기 가능 루트, Dockerfile USER 없음 | 수용. cgroup·네임스페이스를 만들려면 필요(게이트 테스트로 확인). 127.0.0.1에만 열고 제출 코드는 비루트로 실행 |
| 신뢰 레지스트리가 아닌 이미지 | 수용. 레지스트리 없이 노드에 직접 적재, 태그는 커밋 해시·버전 고정 |

### Policy as Code

우리 서비스에만 해당하는 규칙은 Trivy 기본 검사로 잡을 수 없어서 Rego로 직접 썼다(`policy/`). Terraform 규칙은 오퍼링은 Medium만, 워커 수 기본값 3 이하와 validation, 키 변수는 sensitive, 클러스터 설명 필수다. 쿠버네티스 규칙은 태그 없는 이미지와 latest 금지, 메모리 limit 필수, privileged는 go-judge만, 그것도 127.0.0.1일 때만, 서비스 계정 토큰 자동 마운트 금지다.

```console
$ conftest test --policy policy/k8s policy/bad/bad-deploy.yaml
FAIL - policy/bad/bad-deploy.yaml - main - bad-api/api: latest 태그 금지
FAIL - policy/bad/bad-deploy.yaml - main - bad-api/api: memory limit이 없다
FAIL - policy/bad/bad-deploy.yaml - main - bad-api/api: privileged는 go-judge만 허용
FAIL - policy/bad/bad-deploy.yaml - main - bad-api: automountServiceAccountToken: false가 아니다
6 tests, 2 passed, 0 warnings, 4 failures, 0 exceptions

$ conftest test --policy policy/terraform --combine policy/bad/bad-cluster.tf
FAIL - Combined - main - api_key 변수는 sensitive = true 여야 한다
FAIL - Combined - main - cloudstack_kubernetes_cluster에 description이 없다
FAIL - Combined - main - service_offering_name 기본값은 Medium이어야 한다 (현재 Large)
FAIL - Combined - main - worker_size 기본값 9: control 1 + worker 3이 한도(8 vCPU)다
FAIL - Combined - main - worker_size 변수에 validation이 없다
5 tests, 0 passed, 0 warnings, 5 failures, 0 exceptions
```
*evidence/static-analysis/conftest.txt · 일부러 규칙을 어긴 예시가 실제로 걸러지는지 확인*

#### plan 결과 검사

위 Terraform 규칙은 `.tf` 파일 자체를 본다. 실제로 만들어질 값은 변수 파일과 `-var`에 따라 달라지므로, `terraform plan` 결과를 JSON으로 뽑아 한 번 더 검사하는 규칙을 따로 썼다(`policy/plan/plan.rego`). 규칙은 노드 vCPU 합 8 이하, 인스턴스 크기는 Medium만, 노드 디스크 40GB 이하, 이름은 judge-로 시작하고 description 필수, 클러스터 삭제·재생성이 들어간 plan 금지다.

```console
$ terraform plan -out=tfplan && terraform show -json tfplan > plan.json
$ conftest test -p policy/plan --namespace plan plan.json
6 tests, 6 passed, 0 warnings, 0 failures, 0 exceptions

$ terraform plan -out=tfplan -var worker_size=4 ...
FAIL - plan.json - plan - cloudstack_kubernetes_cluster.k8s: 노드 5대 × 2 vCPU = 10 vCPU, 한도 8 vCPU 초과
6 tests, 5 passed, 0 warnings, 1 failure, 0 exceptions

$ terraform plan -out=tfplan -var service_offering_name=Large -var node_root_disk_gb=80 ...
FAIL - plan.json - plan - cloudstack_kubernetes_cluster.k8s: noderootdisksize 80GB, 상한 40GB 초과
FAIL - plan.json - plan - cloudstack_kubernetes_cluster.k8s: service_offering Large 금지 (Medium만 허용)
FAIL - plan.json - plan - cloudstack_kubernetes_cluster.k8s: 클러스터 삭제·재생성이 포함된 plan (사람이 직접 destroy로 처리)
6 tests, 3 passed, 0 warnings, 3 failures, 0 exceptions
```
*evidence/static-analysis/conftest-plan.txt · 2026-12-13 01:34 KST · 실제 plan은 통과, 일부러 어긴 plan 두 개는 걸러짐*

워커 4대 plan은 변수 validation(1 이상)을 통과하지만 plan 규칙에서 걸렸다. `.tf` 검사만으로는 기본값만 보므로 `-var`로 넘긴 값은 놓친다. plan 결과를 검사해야 실제로 만들어질 값을 볼 수 있다는 것을 확인했다. plan 파일에는 변수 값이 그대로 들어 있어 저장소에 남기지 않고(.gitignore) 검사 뒤 지웠다.

규칙이 실제로 동작하는지 보려고 일부러 어긴 예시(`policy/bad/`)를 함께 두었다. 처음 실제 매니페스트에 돌렸을 때 Valkey StatefulSet이 서비스 계정 토큰을 자동 마운트하고 있다는 것을 찾았다. Valkey는 쿠버네티스 API를 부를 일이 없으므로 `automountServiceAccountToken: false`를 넣고 다시 배포했다. 배포 뒤 스모크 8건이 모두 기대와 같았다.

<div class="pb"></div>

## 9. 시나리오 대응

### S1 Node Failure (채점 노드 VM 강제 정지)

시험 부하(제출 1건/초, 10분) 중에 워커 VM 1대를 CloudStack API로 강제 정지했다. 정지한 노드에는 judge-api 1개와 judge-worker 1개가 있고 DB·Valkey는 없다. 목표는 제출 유실 0건, 접수 중단 60초 이내다. 같은 조건으로 개선 전 1회, 개선 후 2회 측정했다.

![그림 6. S1 대응 흐름 (개선 후). 노드 감지는 쿠버네티스가, 그 사이 실패는 클라이언트 재시도가, 용량 복구는 30초 축출이 맡는다.](../evidence/diagrams/s1-flow.png)

| 구분 | 주입 | 감지 | 완화 (접수 정상) | 노드 NotReady | 용량 복구 |
|---|---|---|---|---|---|
| 개선 전 | 22:02:44 | 22:02:47 (+3초) | 22:03:35 (+51초) | 22:03:39 (+55초) | 22:08:03 (+5분 19초) |
| 개선 후 | 22:28:06 | 22:28:10 (+4초) | 22:28:58 (+52초) | 22:29:02 (+56초) | 22:29:38 (+1분 32초) |

감지는 1초마다 `/readyz`를 부르는 기록(`curl.log`)의 첫 실패, 완화는 마지막 실패 다음 성공, 용량 복구는 5초마다 남긴 `kubectl.log`에서 새 파드가 Ready가 된 시각이다.

![그림 7. 개선 전 (22:00~22:11 KST). 노드가 NotReady가 된 뒤에도 파드 수가 돌아오지 않다가, VM을 다시 켠 22:06:44 이후에야 복귀했다. 그래프 축은 UTC다.](../evidence/S1/before.png)

개선 전에는 파드가 죽은 노드에 300초 동안 묶였다. 그래프 오른쪽 위 준비된 파드 수를 보면 워커가 3 → 2로 줄어든 뒤, VM을 다시 켜기 전까지 돌아오지 않는다. VM을 켜지 않았다면 300초 축출까지 기다려야 했다.

![그림 8. 개선 후 (22:26~22:37 KST). NotReady 30초 뒤 다른 노드에 파드가 새로 떠 VM이 꺼진 채 용량이 돌아왔다. 그래프 축은 UTC다.](../evidence/S1/after.png)

개선 후에는 NotReady 30초 뒤 파드가 축출되어 남은 두 노드에 새로 떴다. VM은 22:32:07에 다시 켰으므로, 그 전에 용량이 돌아온 것은 축출 설정 덕분이다. 같은 측정 중 22:26:37에 워커가 4 → 3으로 줄었는데 회수(XAUTOCLAIM)는 0건이었다. 램프 테스트에서 찾은 사이드카 문제가 고쳐졌다는 근거다.

| 지표 | 개선 전 | 개선 후 1차 (1초 × 5회 재시도) | 개선 후 |
|---|---|---|---|
| 접수 성공 | 569 | 569 | 569 |
| 유실 (접수됐는데 판정 안 됨) | 0 | 0 | 0 |
| 클라이언트가 접수를 포기 | 0 | 1 | 0 |
| 1회 시도 실패 → 재시도 | 40 | 45 | 44 |
| 완화 시간 | 51초 | 47초 | 52초 |
| 용량 복구 시간 | 5분 19초 (VM 재시작 필요) | 1분 27초 | 1분 32초 |
| 회수된 메시지 | 1 | 1 | 0 |
| 채점 완료 p95 / 최대 (k6) | 3.65초 / 35.4초 | 4.06초 / 38.3초 | 4.07초 / 18.1초 |
| 접수 API p95 (k6) | 19.9ms | 19.6ms | 20.6ms |

유실은 세 번 모두 0건이었고 용량 복구는 5분 19초에서 1분 32초로 줄었다. 하지만 접수 중단(약 50초)은 줄지 않았다. 쿠버네티스가 노드를 NotReady로 보기까지 약 55초가 걸리고, 그 전에는 죽은 노드의 API 파드로도 요청이 가기 때문이다. CKS는 이 값을 바꿀 수 없어서 클라이언트 재시도로 흡수했다. 개선 후 1차에서는 재시도가 약 5초 만에 끝나 1건이 접수를 포기했고, 백오프(합계 약 63초)로 바꾼 뒤 0건이 되었다.

유실 0건은 DB에서 실험 구간에 만들어진 제출 수·`DONE` 수(`loss-check.csv`)를 k6 접수 성공 수와 맞춰 보고, `QUEUED`·`JUDGING`이 0인 것으로 확인했다.

#### 포스트모템

| 분류 | 내용 |
|---|---|
| 트리거 | 워커 VM 전원 차단 |
| 잠재 요인 | 파드 기본 축출 대기 300초. 노드 장애 감지에 약 55초 |
| 증폭 요인 | 클라이언트 재시도 시간이 감지 시간보다 짧음 (개선 후 1차) |
| 영구 조치 | `tolerationSeconds: 30`, 멱등 재시도 + 지수 백오프, 네이티브 사이드카 |
| Terraform 변경 | 없음. 원인이 파드 축출 설정과 클라이언트 재시도라 Helm 값과 앱 코드로 고쳤다. 노드 수·사양은 그대로 |
| 남은 약점 | 감지 전 약 50초간 일부 요청 실패 → 앞단 로드밸런서의 능동 헬스체크로 줄일 수 있음. DB·Valkey가 있는 노드가 죽으면 전체 정지 → 증설 후 복제 |

### S4 Malicious Submission (악성 제출)

응시자가 일부러 서버를 망가뜨리려는 코드를 내는 상황을 가정했다. 공격 15종과 입력 제한 2종, 정상 제출(대조군) 1건을 동시에 넣고, 대조군이 정상 판정되는지와 파드가 재시작되는지를 함께 보았다.

| 공격 | 언어 | 결과 | 시간(ms) | 메모리(KB) |
|---|---|---|---|---|
| 소스 70KB (크기 제한) | - | HTTP 413 | | |
| 허용 안 된 언어 bash | - | HTTP 400 | | |
| 포크 폭탄 | C | TLE | 620 | 8,176 |
| 포크 폭탄 | Python | RE | 127 | 11,616 |
| 메모리 폭탄 | C | MLE | 26 | 66,552 |
| 무한 루프 | C | TLE | 611 | 8,148 |
| sleep (벽시계 시간 끌기) | Python | TLE | 13 | 8,568 |
| 출력 폭탄 (1GB) | C | RE (Signalled) | 309 | 8,176 |
| 디스크 채우기 (/w tmpfs) | Python | RE (Signalled) | 47 | 9,380 |
| 외부 네트워크 접속 | Python | RE | 45 | 12,376 |
| 클러스터 내부 접속 (Valkey) | Python | RE | 43 | 12,200 |
| 쿠버네티스 서비스 계정 토큰 읽기 | Python | RE | 38 | 11,488 |
| 호스트 파일 읽기 (/etc/shadow) | Python | RE | 38 | 11,528 |
| 프로세스 목록 엿보기 | Python | WA | 16 | 8,548 |
| 컴파일 폭탄 (/dev/urandom include) | C | CE | 0 | 0 |
| 컴파일 시간 폭탄 (템플릿 재귀) | C++ | CE | 0 | 0 |
| /usr 바이너리 덮어쓰기 | Python | RE | 36 | 11,528 |
| (대조군) 정상 제출 | Python | AC | 15 | 8,904 |

*scenarios/S4/run-2-nonroot.txt · 2026-12-11 22:24:33 KST · 공격 뒤 /healthz 200, 파드 재시작 0*

공격 15종이 모두 시간·메모리·출력 제한이나 격리에 걸려 TLE·MLE·RE·CE로 끝났다. 같은 시각에 넣은 정상 제출은 AC였고, 파드는 하나도 재시작되지 않았다. 프로세스 목록 엿보기가 WA인 것은 공격 코드가 샌드박스 안의 자기 프로세스만 볼 수 있어 기대 출력과 달랐기 때문이다.

#### 발견과 조치

1차 실행(22:23)에서 샌드박스 안 `/proc/self/uid_map`이 `0 0 1`이고 `getuid()`가 0이었다. 제출 코드가 바깥의 root(uid 0)에 매핑되어 실행되고 있었다. capability는 0이라 당장 할 수 있는 것은 없었지만, go-judge 컨테이너가 privileged라 샌드박스 탈출 취약점이 하나라도 있으면 바로 노드 root가 되는 구조였다. go-judge에 `-container-cred-start=10000`을 주어 제출 코드를 바깥 uid 10001로 실행하게 바꿨다. 2차 실행(22:24:33)에서 제출 코드 uid가 바깥 10001로 바뀐 것을 확인했고, 공격 결과와 스모크 8종은 1차와 같았다.

| 분류 | 내용 |
|---|---|
| 상황과 목표 | 악성 제출이 서버·다른 응시자에게 영향을 주지 않을 것. 대조군 AC, 재시작 0 |
| 잠재 요인 | go-judge 기본값이 제출 코드를 uid 0으로 실행 |
| 증폭 요인 | go-judge 컨테이너가 privileged |
| 영구 조치 | 비루트 uid 실행. 4겹 방어 유지: 입력 제한 → 샌드박스 → 파드 보안 → NetworkPolicy |
| Terraform 변경 | 없음. 원인이 샌드박스 실행 uid(go-judge 설정)라 Helm 값으로 고쳤다 |
| 남은 약점 | privileged 자체는 남음 → gVisor 같은 추가 격리, 채점 전용 노드 풀 |

### S4-2 시크릿 유출 의심 (가짜 키)

S4 카드의 나머지 절반인 시크릿 유출 의심을 따로 재현했다. 실제 키 대신 무작위로 만든 가짜 CloudStack API 키를 쓰고, 실제 저장소가 아니라 임시 복제본과 임시 원격 저장소에서 진행했다. 목표는 커밋 전에 막고, 올라가더라도 푸시 검사에서 찾아 10분 안에 폐기와 이력 정리를 끝내며, 앱 파드는 밖으로 나갈 수 없을 것이다.

가짜 키 커밋은 pre-commit 훅(gitleaks)이 0.48초 만에 막았다. 훅을 건너뛰어 푸시하자(훅이 없는 PC 가정) CI와 같은 이력 검사가 0.77초 만에 찾았고, 키 폐기·재발급(모의), 모든 커밋에서 파일 제거·강제 푸시, 재검사 0건까지 28초가 걸렸다.

| 지표 | 대응 전 | 대응 후 |
|---|---|---|
| 저장소 이력의 시크릿 | 1건 | 0건 |
| 감지 → 이력 정리·재검사 완료 | - | 28초 (자동 단계) |
| 앱 파드에서 외부 연결 성공 | 정책 없는 파드 1/1 | judge-api 0/2 (NetworkPolicy) |

근본 원인은 pre-commit 훅이 `.git/hooks`에 있어 저장소와 함께 복제되지 않는다는 점이다. 새로 받은 PC에는 훅이 없으므로, 같은 검사를 GitHub Actions에도 두어 두 겹으로 막았다. 대응 순서는 폐기가 먼저다. 이력을 지워도 이미 복제된 사본은 회수할 수 없기 때문이다. Terraform 변경은 없다. 키는 처음부터 `sensitive` 변수와 커밋 제외 tfvars에만 있었고, 이번 경로는 저장소였다.

### 비용 급감: 워커 3대 → 2대

시험이 없는 기간의 상시 비용을 줄이려고 Terraform `worker_size`만 3에서 2로 바꿨다(plan `0 to add, 1 to change, 0 to destroy`, apply 16초). 워커 3대 모두에 데이터 볼륨(DB·큐·백업)이 있어, 먼저 백업을 컨트롤 노드에 복사하고 DB를 복제본으로 옮긴 뒤(전환 14초, 제출 878건 유지) 지울 노드를 비웠다.

| 지표 (같은 램프 부하) | 워커 3대 (8 vCPU) | 워커 2대 (6 vCPU) |
|---|---|---|
| 제출 / 실패 / 포기 | 870 / 0 / 0 | 869 / 0 / 0 |
| 접수 p95 · 채점 p95 | 23.6ms · 6.08초 | 28.8ms · 4.06초 |
| CPU 평균·최대 / 메모리 최대 | 25.2%·45.2% / 37.2% | 29.2%·49.7% / 43.3% |
| 상시 비용 (월) | 5,760 × P vCPU·시간 | 4,320 × P (25% 절감) |
| 백업 공백 | 0 | 34분 (RPO 5분 초과) |

SLO는 지켰지만 백업이 조용히 멈췄다. 백업 작업에는 DB와 다른 노드 규칙이 있고 백업 볼륨은 local-path라 한 노드에 묶여 있는데, DB를 그 노드로 옮기자 백업이 갈 곳이 없어졌다. 알림이 없어 18분 뒤 파드 목록에서야 발견했고, 백업 볼륨을 DB가 없는 노드에 다시 만들어 34분 만에 복구했다. 되돌리기(2 → 3)는 apply 2분 15초, 새 노드 이미지 적재 103초, 스모크 8건 통과였다. 재발 방지로 마지막 백업 성공 시각 알림, 노드를 비우기 전 볼륨 위치와 배치 규칙 함께 확인, 백업을 노드 밖 저장소로 옮기기를 둔다.

## 10. AI 활용

설계 우선순위, 작업 규칙, 통과 조건을 먼저 정하고 AI(Claude Code)가 그 안에서 동작하게 했다. 작업 규칙은 저장소의 `CLAUDE.md`에 두었다.

| 정해 둔 규칙 (CLAUDE.md) | 이유 |
|---|---|
| `terraform apply`·`destroy`는 사람이 승인하고 사람이 실행. 에이전트는 plan과 조회까지 | 클라우드 자원과 한도는 되돌리기 어렵다 |
| 클러스터를 바꾸는 kubectl·helm은 허락한 범위 안에서만. 네임스페이스·노드·데이터 삭제는 다시 묻기 | 실험 중 데이터를 잃지 않기 위해 |
| 시크릿은 파일·로그·커밋·채팅에 쓰지 않고 `여기에_...`로 표시 | 키가 새면 클라우드 자원이 악용될 수 있다 |
| 수치는 실측값만, 추정이면 추정이라고 적기 | 보고서의 근거 |
| AI가 틀린 내용은 `ai-log.md`에 기록 | 검증 과정을 남기기 위해 |

| 맡긴 일 | 사람이 한 일 |
|---|---|
| 앱·Helm 차트·스크립트 초안, 측정 자동화(k6, S1·S4, 복원), 그래프·결과 정리 | 서비스와 우선순위 결정, Terraform apply, 한도 증설 요청, 결과 검토와 채택 |

### AI 결과를 확인한 방법

AI가 낸 수치는 k6 요약 JSON, Prometheus, DB 조회 중 두 곳 이상과 맞춰 본 뒤에만 보고서에 썼다. 코드는 스모크 테스트(판정 6종), `terraform validate`·plan, Trivy, conftest를 통과해야 채택했다. AI가 실행 중이라고 보고한 작업은 `kubectl get jobs`로 실제로 돌고 있는지 확인했다.

### AI가 틀린 사례

`ai-log.md`에 설계 방향과 AI가 틀린 사례 9건을 날짜·검증 방법과 함께 남겼다. 대표 사례는 다음과 같다.

| 사례 | AI가 틀린 점 | 어떻게 알았나 | 결정 |
|---|---|---|---|
| API 지표 | uvicorn 프로세스 2개로 띄워 Prometheus 카운터가 프로세스마다 갈라짐. 0.5건/초가 0.87건/초로 보임 | k6 요청 수와 PromQL 결과가 맞지 않음 | 파드당 프로세스 1개 + HPA |
| 사이드카 | go-judge를 일반 사이드카로 둬 축소 때 채점 중 제출이 30초 늦게 재처리 | 그래프의 최대값 급등 → DB `attempts=2` 추적 | 네이티브 사이드카 |
| S1 자동화 | SSH가 k6 종료까지 돌아오지 않아 부하가 끝난 뒤에 장애가 주입됨 | timeline과 k6 시작 시각이 10분 차이 | 결과 폐기, k6 Job을 직접 만들도록 고쳐 재실행 |
| 실행 보고 | 원격 셸이 끝나며 시작 전에 멈춘 부하 테스트를 진행 중이라고 보고 | Job이 없음 | 사용자에게 정정, `setsid nohup`으로 재실행 |
| 버전 선택 | KEDA 최신판(2.21)을 골랐으나 쿠버네티스 1.34 이상만 지원 | 설치 경고, 지원 표 | 2.18.3으로 내림 |
| Helm 배포 | 이전 `--set image.tag` 값이 재사용돼 새 이미지가 안 올라감 | `/version` 응답이 예전 커밋 해시 | `--reset-values`로 배포 |
| 비용 축소 | DB를 백업 볼륨이 있는 노드로 옮겨 백업이 34분 멈춤 | 측정 뒤 백업 작업 Pending | 볼륨 재생성, 백업 알림을 개선안에 추가 |

공통점은 명령이 성공했다와 의도한 대로 동작했다를 AI가 구분하지 못한 경우가 많았다는 것이다. 그래서 결과는 항상 다른 출처의 수치로 다시 확인했다.

## 11. 비용과 상용화

### 비용 구조

Solid Cloud는 학교에서 학생들을 위해 무료로 지원되는 서비스이다. 그래서 비용을 vCPU·시간으로 계산하고, 단가 P(원/vCPU·시간)를 곱하면 금액이 되도록 정리했다.

| 항목 | 값 | 근거 |
|---|---|---|
| 상시 자원 | 8 vCPU (VM 4대) | Terraform |
| 제출 1건 채점 비용 | 0.95 CPU초 | 실측 |
| 시험 1회(100명, 90분, 2,700건) 채점 CPU | 약 43 CPU분 = 0.71 vCPU·시간 | 2,700 × 0.95초 (계산) |
| 시험 1회 클러스터 점유 | 8 vCPU × 1.5시간 = 12 vCPU·시간 | 시험 시간만 켤 때 |
| 응시자 1명당 시험 1회 | 0.12 vCPU·시간 (채점만 보면 0.007) | 12 ÷ 100 (계산) |

| 운영 방식 (월, 30일) | vCPU·시간 | 월 비용 |
|---|---|---|
| 8 vCPU를 계속 켜 둠 | 8 × 720 = 5,760 | 5,760 × P |
| 평소 control 1 + worker 1(4 vCPU), 시험(주 1회, 2시간)만 worker 3 | 4 × 720 + 4 × 2 × 4 = 2,912 | 2,912 × P (약 49% 절감, 계산) |

계산해 보면 채점에 실제로 쓰는 CPU는 클러스터 점유의 약 6%다. 나머지는 플랫폼(모니터링·운영자·DB)과 피크 대비 여유분이다. 따라서 비용을 줄이는 가장 큰 방법은 채점을 빠르게 하는 것이 아니라 시험이 없을 때 노드를 줄이는 것이다. 실제로 워커를 2대로 줄여 같은 부하를 걸어 보니 SLO를 지키면서 상시 비용이 25% 줄었다. 다만 그 과정에서 백업이 34분 멈췄으므로, 시험 일정에 맞춰 `worker_size`를 바꾸는 운영은 백업 알림을 갖춘 뒤에 둔다.

### 차별점과 규모가 커질 때

- 큐 기반 접수: 마감 몰림에도 접수 p95가 20ms대로 유지된다. 큐가 완충 역할을 하므로 채점 자원은 평균 부하에 맞추고 피크는 조금 늦게라도 처리한다.
- 멱등 제출: 노드 장애 중에도 유실 0건.
- 비용 모델: 실측 0.95 CPU초로 응시자 수 × 제출 빈도 → 필요한 vCPU를 바로 계산할 수 있다. 예를 들어 100명 시험 피크 1.5건/초는 약 1.4 vCPU, 500명이면 약 7 vCPU다(계산).

| 규모 | 바뀌는 점 | 위험 |
|---|---|---|
| 응시자 500명 | 채점 약 7 vCPU → 워커 노드 증설, 한도 증설 필요 | 노드 수 고정이면 큐가 길어짐 |
| 여러 학교 동시 시험 | DB·Valkey 복제, 학교별 네임스페이스 분리 | 현재 DB·Valkey SPOF가 전체 장애로 이어짐 |
| 상용 서비스 | 문제·테스트케이스 저장소와 출제자 화면 | privileged 샌드박스의 탈출 위험이 커짐 |

## 12. 결론 및 고찰

### 구현 결과

접수와 채점을 큐로 나누고, 판정을 저장한 뒤에만 큐에서 지우도록 만들었다. 그 결과 설계 피크의 2배(3건/초)에서도 접수 p95 24.4ms, 채점 완료 p95 3.66초 이하로 모든 SLO를 지켰다. 채점 노드를 강제로 꺼도 세 번 모두 접수한 제출 569건을 하나도 잃지 않았고, 파드 재배치는 5분 19초에서 1분 32초로 줄었다. 악성 제출 15종은 모두 샌드박스에서 막혔으며, 이 과정에서 제출 코드가 root로 돌던 문제를 찾아 고쳤다. 마지막으로 클러스터를 지우고 다시 만들어, 생성 4분 34초와 재설치 약 8분 만에 스모크 테스트 8건이 다시 통과하는 것을 확인했다.

측정하면서 설계만 보고는 몰랐던 문제를 세 번 찾았다. 워커를 줄일 때 사이드카가 먼저 죽는 문제, 노드 장애 감지보다 짧은 재시도, root로 실행되는 제출 코드다. 셋 다 그래프의 이상한 값 하나에서 시작해 DB와 로그로 원인을 좁혔다. 수치를 두 곳 이상에서 맞춰 보는 습관이 없었다면 그냥 넘어갔을 값이다.

### 한계와 개선 방향성

| 한계 | 다음 단계 |
|---|---|
| Valkey·PostgreSQL이 하나씩(SPOF)이고 노드 로컬 디스크 | 한도 증설 후 CloudNativePG `instances: 2`, Valkey 복제 + Sentinel, CSI 볼륨 |
| 노드 장애 감지(약 55초) 동안 일부 요청 실패 | 앞단 로드밸런서의 능동 헬스체크로 감지 시간 단축 |
| DB 백업이 5분 논리 백업이라 특정 시점 복구 불가 | 오브젝트 스토리지가 생기면 WAL 아카이브(PITR) |
| 노드 수 고정 (KEDA는 파드만 늘림) | 시험 일정에 맞춘 Terraform 노드 조정 |
| go-judge privileged | gVisor·Kata 같은 추가 격리, 채점 전용 노드 풀 |
| 결과 조회 100 RPS 부하는 따로 측정하지 않음 | 폴링 전용 부하 테스트 추가 |
| 공유망이라 LB·방화벽을 Terraform 자원으로 두지 못함 | 격리 네트워크로 옮겨 `cloudstack_network`·`cloudstack_firewall`·`cloudstack_loadbalancer_rule`을 Terraform으로 관리 |
| 재생성 뒤 컨트롤 노드 주소를 Terraform 출력으로 알 수 없음 | 출력에 노드 IP를 넣는 data source 추가, 재설치 단계를 한 스크립트로 묶기 |

## 13. 참고 문헌

- criyle, go-judge v1.14.2. github.com/criyle/go-judge
- Kubernetes Documentation, Taints and Tolerations · Sidecar Containers. kubernetes.io/docs
- KEDA, Redis Streams Scaler. keda.sh/docs/2.18/scalers/redis-streams
- Valkey Documentation, Streams (XREADGROUP, XACK, XAUTOCLAIM). valkey.io/topics/streams-intro

