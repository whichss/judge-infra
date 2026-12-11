# 온라인 코딩 테스트 채점 서버 최종 보고서

## 1. 기획

### 서비스
온라인 코딩 테스트 채점 서버. 코드를 제출하면 격리된 샌드박스에서 컴파일·실행하고 판정(AC · WA · TLE · MLE · RE · CE)을 돌려준다.

### 고객
응시자(학생)와 출제자(교수·조교). 한 학과 단위 코딩 테스트.

### 우선순위
1. 성능·확장: 마감 직전 몰림에도 제출을 잃지 않고 정해진 시간 안에 채점한다.
2. 비용 효율: 안 쓸 때 자원을 돌려주고, 같은 vCPU로 더 많이 채점한다.

둘이 부딪히면 1순위를 택한다.

### 규모 가정
| 항목 | 값 | 근거 |
|---|---|---|
| 동시 응시자 | 100명 | 한 분반 또는 학과 시험 |
| 평균 제출량 | 0.5건/초 | 인당 3분에 1회, 90분 시험 |
| 피크 제출량 | 1.5건/초 | 마감 직전 10분, 평균의 3배 |
| 결과 조회 | 최대 100 RPS | 응시자당 1초에 1회 폴링 |
| 제출 1건 채점 비용 | 약 2 CPU초 (가정) → **실측 0.95 CPU초** | 가정: C++ 컴파일 + 테스트케이스 20개. 실측 문제는 테스트케이스 10개. 실측: 램프 테스트 피크 구간 go-judge CPU ÷ 판정 수(4장) |
| 필요한 채점 코어 | 3코어 (가정) → 실측 기준 약 1.4코어 | 1.5건/초 × 0.95 CPU초 |

### 수치 목표 (SLO)
| SLI | SLO | 측정 |
|---|---|---|
| 접수 가용성 (5xx 아닌 POST /submissions 비율) | 99.9% (30일 에러버짓 43.2분) | PromQL |
| 접수 API 지연 | p95 200ms 이하 | k6, 히스토그램 |
| 채점 완료 시간 | 평균 부하 p95 10초, 피크 p95 30초 | judge_e2e_seconds |
| 제출 유실 | 0건 (S1 중에도) | DB 제출 수 대조 |
| S1 중단 시간 | 60초 이내 | curl 루프 로그 |
| DB RPO · RTO | 5분 · 15분 | 백업·복원 실측 |

## 2. 설계

### 구성도 (3계층)

```mermaid
flowchart LR
  subgraph 표현
    U[응시자 / k6]
  end
  subgraph 애플리케이션
    API[judge-api ×2~6<br/>FastAPI · HPA]
    W[judge-worker ×1~6<br/>KEDA]
    GJ[go-judge 사이드카<br/>cgroup v2 샌드박스]
  end
  subgraph 데이터
    V[(Valkey<br/>Stream 큐 · 결과 캐시)]
    DB[(PostgreSQL 17<br/>CloudNativePG)]
    B[(백업 PVC<br/>5분 pg_dump)]
  end
  U -- NodePort 30080 --> API
  API -- 1 INSERT QUEUED --> DB
  API -- 2 XADD id --> V
  W -- XREADGROUP · XAUTOCLAIM --> V
  W -- 127.0.0.1:5050 --> GJ
  W -- 판정 UPDATE 후 XACK --> DB
  W -- 결과 캐시 SET --> V
  API -- 조회: 캐시 → DB --> V
  DB -. CronJob .-> B
  P[Prometheus · Grafana<br/>컨트롤 노드] -. 지표 .-> API & W & V & DB
```

### 제출 흐름

1. `POST /submissions` (클라이언트가 만든 UUID 포함 가능) → 입력 검사(언어 3종, 문제 id, 소스 64KB) → DB에 `QUEUED` 저장 → Valkey Stream에 id만 `XADD` → 202.
2. 같은 UUID로 다시 보내면 `ON CONFLICT DO NOTHING`으로 한 건만 남는다(멱등). 클라이언트는 실패 시 같은 id로 재시도한다.
3. 워커가 소비자 그룹으로 한 건씩 받는다 → DB 상태를 `JUDGING`으로 바꾸며 이미 끝난 제출이면 건너뜀(중복 배달 방어) → go-judge로 컴파일·실행 → 판정을 DB에 쓴 **뒤에** `XACK`.
4. 워커가 도중에 죽으면 메시지는 PEL에 남고, 30초 뒤 다른 워커가 `XAUTOCLAIM`으로 가져간다. Valkey가 접수 직후 죽어 큐에 못 들어간 제출은 sweeper가 DB에서 찾아 다시 넣는다.
5. 결과 조회는 Valkey 캐시(10분) → 없으면 DB.

### SPOF 표

| 구성요소 | 개수 | 죽으면 | 대응 (현재) | 남은 위험 |
|---|---|---|---|---|
| judge-api | 2~6 (노드 분산, PDB) | 남은 파드가 받음 | 노드 장애 시 30초 뒤 축출·재배치(S1 개선) | 엔드포인트 제거까지 약 50초 간 일부 요청 실패 → 클라이언트 멱등 재시도로 흡수 |
| judge-worker | 1~6 (KEDA) | 채점 지연 | XAUTOCLAIM 30초, 네이티브 사이드카 | - |
| Valkey | 1 | 접수는 DB에 남고 채점 정지 | AOF everysec, sweeper 재큐잉 | **SPOF**. 노드 로컬 디스크라 노드가 죽으면 재시작 불가 |
| PostgreSQL | 1 | 접수·채점 모두 정지 | 5분 백업(다른 노드), 복원 실측 | **SPOF**. 증설 후 `instances: 2`(동기 복제)로 |
| 컨트롤 노드 | 1 | API 서버 정지(기존 파드는 계속 동작) | CKS 관리 | CKS control 1대 |
| 모니터링 | 1 | 관측 불가 | 컨트롤 노드에 두어 워커 장애와 분리 | - |

### 컴포넌트 선택과 버린 대안

| 선택 | 이유 | 버린 대안 |
|---|---|---|
| Kubernetes (CKS) | KEDA·HPA로 채점·접수를 따로 늘림, 노드 장애 시 재배치 | VM + systemd: 확장·재배치를 직접 짜야 함 |
| go-judge | cgroup v2 시간·메모리·프로세스 제한, REST API, MIT | isolate(cgroup v1 중심), Judge0(무겁고 구성요소 많음) |
| Valkey Stream | 소비자 그룹·PEL·XAUTOCLAIM으로 "적어도 한 번" 처리, 캐시 겸용 | RabbitMQ·Kafka: 한도(8 vCPU)에 비해 무거움 |
| CloudNativePG | 운영자가 장애조치·복제를 관리, 증설 시 instances만 늘림 | 단일 Postgres StatefulSet |
| KEDA (redis-streams lag) | CPU가 아니라 "기다리는 제출 수"로 늘림 | HPA(CPU): 채점 시작 전에 이미 늦음 |
| local-path | CKS에 StorageClass가 없고 새 볼륨은 한도를 씀 | CloudStack CSI: 설치·권한 필요 |
| 레지스트리 없이 노드 적재 | Docker Hub 로그인 없이 재현 | Docker Hub: 계정·토큰 필요 |

### 자원안

| 안 | 구성 | vCPU / 메모리 | 상태 |
|---|---|---|---|
| A안 | control 1 + worker 2 (Medium) | 6 / 12GiB | 처음 계획(학생 기본 한도) |
| **현재** | control 1 + worker 3 (Medium 2 vCPU / 4GiB) | **8 / 16GiB (한도 전부)** | 한도 증설 후 `worker_size = 3`으로 적용 |

배치: 모니터링·KEDA·CNPG 운영자·k6는 컨트롤 노드, 채점·API·데이터는 워커 3대. 볼륨은 새로 만들지 않고 노드 디스크(local-path)를 쓴다.

## 3. 구축

### 저장소와 순서

| 단계 | 도구 | 파일 |
|---|---|---|
| 클러스터 | Terraform (cloudstack 0.5.0) | `terraform/10-cluster` |
| 컨트롤 노드 도구 | kubectl 1.32.5, helm 3.22.0, docker-ce | `docs/runbook.md` 3단계 |
| 플랫폼 | helm·kubectl (버전 고정) | `scripts/platform-install.sh`, `config/platform/` |
| 이미지 | docker build → 워커 containerd 적재, 태그 = 커밋 해시 | `scripts/build-images.sh`, `app/` |
| 앱 | Helm 차트 | `config/deploy/judge` |
| 검증 | k6 Job, 스모크, S1·S4 스크립트 | `tests/`, `scenarios/` |

### Terraform 예외 표 (Terraform 밖에서 한 일과 사유)

| 한 일 | 방법 | 사유 |
|---|---|---|
| 노드 안 도구 설치(kubectl, helm, docker-ce) | SSH | VM 안의 소프트웨어는 Terraform 범위 밖(수업 W11·W12와 같음) |
| 플랫폼·앱 설치 | helm·kubectl | 클러스터 안 자원. 버전과 값은 저장소에 고정 |
| 이미지 배포 | `docker save` → `ctr import` | 레지스트리 계정 없이 재현하기 위해 |
| S1 장애 주입(VM 정지·시작) | CloudStack API (`scripts/cs.py`) | 장애 주입은 자원 생성이 아니라 일시 조작. 수업 W14의 콘솔 Stop과 같은 동작을 시각 기록과 함께 자동화 |
| 클러스터 크기 1 → 3 | Terraform (`worker_size = 3`) | 예외 아님(사람이 apply) |

컨트롤 노드에 docker-ce를 설치하면서 `containerd.io` 패키지가 1.7.18 → 2.3.4로 올라갔다. 기존 `/etc/containerd/config.toml`(CRI 활성)이 유지되어 kubelet·파드에 영향은 없었다(설치 직후 노드 Ready, kubelet 오류 0건 확인).

### 재현 명령 (컨트롤 노드)

```bash
./scripts/platform-install.sh
```
```bash
helm upgrade --install judge config/deploy/judge -n judge --reset-values
```
```bash
API=http://127.0.0.1:30080 ./tests/smoke/smoke.sh
```
```bash
./tests/load/run-with-watch.sh ramp
```

## 4. 검증

### SLO 판정표

| SLI | SLO | 실측 | 판정 | 근거 |
|---|---|---|---|---|
| 접수 가용성 | 99.9% | 램프 869건 중 실패 0건(100%). S1 중 1회 시도 실패 40/44건, 재시도 후 최종 실패 0건 | 통과 | `tests/results/`, `scenarios/S1/` |
| 접수 API 지연 p95 | 200ms 이하 | 24.4ms (램프), 19.9ms (S1 개선 전) | 통과 | k6 |
| 채점 완료 p95 | 평균 10초 · 피크 30초 | 평균 2.16s · 피크 3.66s · 초과(3건/초) 1.99s (서버 측) | 통과 | Prometheus `judge_e2e_seconds` |
| 제출 유실 | 0건 (S1 중에도) | 램프 0, S1 개선 전 0/569, 개선 후 0/569 (1차도 0/569) | 통과 | DB 대조 SQL |
| S1 중단 시간 | 60초 이내 | 접수 실패 구간: 개선 전 51초, 개선 후 52초 | 통과 | `curl.log` |
| DB RPO · RTO | 5분 · 15분 | RTO 31초, RPO 이번 시험 40초·24건 (설계상 최대 5분 3초) | 통과 | `scenarios/db-restore/` |

측정하지 않은 것: 결과 조회 100 RPS(응시자 폴링 최대치)는 따로 부하를 주지 않았다. 램프 테스트의 폴링은 초당 최대 약 9건이었다(제출 3건/초 × 채점 완료까지 평균 약 2~3회, 추정).

### 부하 테스트

`tests/results/README.md`에 원본 수치. 요약: 0.5 → 1.5 → 3건/초 램프, 869건, 접수 p95 24.4ms, 채점 완료 p95 4.07s(클라이언트 측, 폴링 1초 포함), 기대 판정 일치 869/869. KEDA가 큐 lag을 보고 워커를 1 → 4로 늘렸다. 그래프 `evidence/load/ramp.png`.

### 병목 개선 전후

| 병목 | 개선 전 | 조치 | 개선 후 |
|---|---|---|---|
| 워커 축소 때 채점 중 제출이 30초 뒤 재처리 | 2건이 33초·41초 (attempts=2) | go-judge를 네이티브 사이드카로 | S1 개선 후 측정 중 워커 축소(4→3)가 있었으나 회수 0건, 채점 완료 최대 18.1초 |
| 노드 장애 시 파드가 5분간 죽은 노드에 묶임 | 파드 복귀까지 5분 19초(VM 재시작 후에야 복귀) | `tolerationSeconds: 30` | 1분 32초 (VM이 꺼진 채 다른 노드에 재배치) |
| API 지표가 프로세스마다 갈라짐 | 0.5건/초가 0.87건/초로 보임 | 파드당 프로세스 1개 + HPA | S1 개선 후 구간 Prometheus 573.7건 · k6 569건 (차이 0.8%, `increase()` 외삽 오차) |

### 비용

Solid Cloud 요금표가 공개되어 있지 않아 vCPU·시간으로 비교한다.

| 항목 | 값 | 근거 |
|---|---|---|
| 상시 자원 | 8 vCPU (VM 4대) | Terraform |
| 제출 1건 채점 비용 | 0.95 CPU초 (실측) | 램프 피크 구간 go-judge CPU ÷ 판정 수 |
| 90분 시험 100명(평균 0.5건/초, 2,700건) 채점 CPU | 약 43 CPU분 = 0.71 vCPU·시간 (계산) | 2,700 × 0.95초 |
| 같은 시험의 클러스터 점유 | 8 vCPU × 1.5시간 = 12 vCPU·시간 | 시험 시간만 켤 때 |
| 채점 비용 비중 | 약 6% | 나머지는 플랫폼·여유분. 시험이 없을 때는 KEDA가 워커를 1개로 줄인다 |

비용 효율 조치: 큐 기반이라 평균 부하에 맞춰 두고 피크는 KEDA로 흡수, 시험 시간에만 `worker.keda.min=3`, 모니터링을 컨트롤 노드에 모아 워커 노드를 채점에 씀, 볼륨을 새로 만들지 않음. 다음 단계로 시험이 없을 때 `worker_size = 1`로 줄이는 Terraform 일정(사람 apply)을 둔다.

## 5. 보안

| 계층 | 조치 | 확인 |
|---|---|---|
| 샌드박스 | go-judge: cgroup v2 CPU·메모리·프로세스 수 제한, 별도 네트워크 네임스페이스(외부 NIC 없음), 읽기 전용 바인드 마운트, tmpfs 작업 폴더, seccomp | S4 결과표 |
| 파드 | worker·api는 비루트(10001), 읽기 전용 루트, capabilities 전부 제거, seccomp RuntimeDefault, 서비스 계정 토큰 미마운트. go-judge만 privileged이고 127.0.0.1에만 연다 | Helm 차트 |
| 네트워크 | NetworkPolicy: 앱 egress는 Valkey·DB·DNS만, 워커 ingress는 모니터링만, Valkey ingress는 앱·KEDA만 | `config/deploy/judge/templates/networkpolicy.yaml` |
| 입력 | 언어 화이트리스트, 문제 id 확인, 소스 64KB 제한, 결과 출력 1MB 제한 | S4 결과표 |
| 시크릿 | DB 비밀번호는 CNPG가 만든 Secret에서 env로만 주입. tfvars·kubeconfig·tfstate는 커밋 안 함, pre-commit gitleaks | `evidence/static-analysis/` |

정적 분석 결과는 `evidence/static-analysis/`(`scripts/check.sh`).

남은 위험: go-judge 컨테이너가 privileged라 샌드박스 탈출 취약점이 있으면 노드 권한까지 간다. 워커 노드를 채점 전용으로 두고(데이터 파드 분리), 다음 단계로 gVisor 같은 추가 격리를 검토한다.

## 6. 시나리오

### S1: 채점 노드(worker VM) 정지

워커 VM 1대(judge-api 1 + judge-worker 1, DB·Valkey 없음)를 시험 부하(제출 1건/초, 10분) 중 강제 정지했다. 원문 `scenarios/S1/postmortem.md`, 그래프 `evidence/S1/`.

| 지표 | 개선 전 | 개선 후 |
|---|---|---|
| 제출 유실 (접수됐는데 판정 안 됨) | 0 / 569 | 0 / 569 |
| 클라이언트가 접수 포기 | 0 | 0 (1차 1건 → 재시도 백오프로 0) |
| 감지 지연 | 3초 | 4초 |
| 접수 정상화(완화) | 51초 | 52초 |
| 용량 복구(파드 재배치) | 5분 19초, VM 재시작 후에야 | **1분 32초**, VM이 꺼진 채 다른 노드로 |
| 채점 완료 최대 (k6) | 35.4초 | 18.1초 |

조치: `tolerationSeconds: 30`, 멱등 제출 + 지수 백오프 재시도, 네이티브 사이드카. 접수 정상화(약 50초)는 쿠버네티스의 노드 장애 감지(약 55초)에 묶여 줄지 않았고, CKS에서는 이 값을 바꿀 수 없어 클라이언트 재시도로 흡수했다.

### S4: 악성 제출

공격 15종(포크·메모리·출력·디스크 폭탄, 무한 루프, sleep, 외부·클러스터 네트워크, 서비스계정 토큰·`/etc/shadow` 읽기, `/usr` 덮어쓰기, 컴파일 폭탄 2종)과 입력 제한 2종, 대조군 1건을 동시에 넣었다. 원문 `scenarios/S4/postmortem.md`.

- 공격 15종 모두 TLE·MLE·RE·CE로 끝났고, 입력 제한은 413·400. 대조군은 AC, 파드 재시작 0, `/healthz` 정상.
- 발견: 제출 코드가 샌드박스 안에서 uid 0(바깥 root에 매핑, capability 0)으로 돌았다 → go-judge `container-cred-start=10000`으로 비루트(바깥 uid 10001) 실행. 재시험 결과 동일.

## 7. AI 활용

| 맡긴 일 | 사람이 한 일 |
|---|---|
| 앱·차트·스크립트 초안, 실행·측정 자동화, 결과 정리 | 설계 우선순위 결정, Terraform apply, 한도 증설 요청, 결과 검토 |

AI가 틀린 사례는 `ai-log.md`에 날짜·검증 방법과 함께 모두 남겼다. 대표 사례:

1. uvicorn 다중 프로세스 때문에 API 지표가 부풀려짐 → k6 요청 수와 PromQL을 대조해 발견.
2. go-judge를 일반 사이드카로 둬 축소 때 제출이 30초 늦게 재처리 → 그래프의 p95 급등을 DB `attempts`로 추적.
3. S1 스크립트가 부하가 끝난 뒤 장애를 주입 → timeline과 k6 시작 시각이 10분 차이 나는 것을 보고 발견, 결과 폐기 후 재실행.
4. KEDA 최신판이 클러스터 버전(1.32)을 지원하지 않음 → 설치 경고와 지원 표로 확인.

검증 원칙: AI가 낸 수치는 k6 요약 JSON, Prometheus, DB 조회 중 두 곳 이상과 맞춰 본 뒤에만 보고서에 쓴다.

## 8. 창의·상용화

- 큐 기반 채점: 접수(빠름)와 채점(느림)을 분리해 마감 몰림에도 접수 p95가 20ms대로 유지된다. 큐가 버퍼라 채점 자원은 평균 부하에 맞추고 피크는 늦게라도 처리한다.
- 멱등 제출: 클라이언트 UUID + `ON CONFLICT`로 재시도해도 한 건. 노드 장애 중에도 유실 0.
- 결과 캐시: 응시자 폴링(최대 100 RPS)을 DB가 아니라 Valkey가 받는다.
- 비용 모델: 제출 1건 0.95 CPU초 실측값으로 "응시자 수 × 제출 빈도 → 필요한 vCPU"를 계산할 수 있다. 예: 100명 시험 피크 1.5건/초 → 약 1.4 vCPU, 500명이면 약 7 vCPU(계산값).
- 상용화 시: 학교·학원 단위 SaaS. 시험 일정에 맞춰 Terraform으로 노드를 늘렸다 줄이는 "시험 모드"를 상품화.

## 9. 한계와 다음 단계

| 한계 | 다음 단계 |
|---|---|
| Valkey·PostgreSQL이 1개(SPOF), 노드 로컬 디스크 | 증설 후 CNPG `instances: 2`, Valkey 복제 + Sentinel, CSI 볼륨 |
| DB 백업이 논리 백업(5분)이라 PITR 불가 | 오브젝트 스토리지가 생기면 CNPG WAL 아카이브 |
| 문제·테스트케이스가 이미지에 들어 있음 | 문제 저장소(DB·오브젝트 스토리지)와 출제자 API |
| 노드 수는 고정(KEDA는 파드만 늘림) | CKS 자동 확장 또는 시험 일정 기반 Terraform |
| go-judge privileged | gVisor/Kata 등 추가 격리, 채점 전용 노드 풀 |
| 웹 화면 없음(API·Swagger만) | 응시자용 웹 프런트엔드 |
