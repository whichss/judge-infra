# 온라인 코딩 테스트 채점 서버 (judge-infra)

단국대학교 인프라 설계 및 구축 최종 과제. Solid Cloud(Apache CloudStack) 위에 Terraform으로 Kubernetes 클러스터(CKS)를 만들고, 코드 제출을 큐로 받아 go-judge 샌드박스에서 채점한다.

- 공개 저장소: https://github.com/whichss/judge-infra
- 보고서: `docs/REPORT.md` (같은 내용의 PDF `docs/REPORT.pdf`는 제출 파일에 포함)
- 시연 영상: 제출 파일의 `docs/demo/out/demo.mp4` (약 3분 50초). 만드는 방법은 `docs/demo/README.md`

- 1순위: 성능·확장. 마감 직전 몰림에도 제출을 잃지 않고 정해진 시간 안에 채점한다.
- 2순위: 비용 효율. 안 쓸 때 채점 파드를 줄이고, 같은 vCPU로 더 많이 채점한다.

## 구성도

```mermaid
flowchart LR
  U[응시자 / k6] -- VPN · NodePort 30080 --> API[judge-api<br/>FastAPI · HPA]
  API -- 결과 캐시 조회 --> V[(Valkey<br/>Stream + 캐시)]
  API -- 제출 저장 QUEUED --> DB[(PostgreSQL<br/>CloudNativePG)]
  API -- 작업 넣기 --> V
  W[judge-worker<br/>KEDA로 확장] -- pull · XACK --> V
  W -- localhost:5050 --> GJ[go-judge 사이드카<br/>샌드박스]
  W -- 판정 저장 --> DB
  P[Prometheus · Grafana] -. 지표 수집 .-> API
  P -.-> W
```

자원: 증설된 한도(8 vCPU · 16GiB)를 모두 쓴다. Medium 4대(control 1 + worker 3). 모니터링·운영자는 컨트롤 노드, 워커 3대는 채점·API·데이터.

## 주요 수치

| 지표 | 목표 | 실측 | 근거 |
|---|---|---|---|
| 접수 가용성 | 99.9% | 램프 869건 실패 0건. S1 중 재시도 후 최종 실패 0건 | `tests/results/`, `scenarios/S1/` |
| 접수 API p95 | 200ms 이하 | 24.4ms (램프, 최대 3건/초) | `tests/results/` |
| 채점 완료 p95 | 평균 부하 10초 · 피크 30초 | 평균 2.16초 · 피크 3.66초 (서버 측) | `tests/results/` |
| 제출 유실 | 0건 (S1 중에도) | 0건 (램프 869건, S1 3회 각 569건) | `scenarios/S1/` |
| S1 중단 시간 | 60초 이내 | 접수 정상화 52초, 용량 복구 5분 19초 → 1분 32초 | `scenarios/S1/` |
| DB RPO · RTO | 5분 · 15분 | RPO 최대 5분 3초(이번 40초), RTO 31초 | `scenarios/db-restore/` |
| 제출 1건 채점 비용 | (가정 2 CPU초) | 0.95 CPU초 | `tests/results/` |
| 악성 제출 (S4) | 모두 차단 | 15종 모두 샌드박스 판정, 대조군 AC | `scenarios/S4/` |

수치는 실측값만 적는다.

## 실행 방법

준비: VPN 연결, Terraform 1.x, gitleaks, SSH 키(`~/.ssh/id_ed25519`).

1. 커밋 전 시크릿 검사 훅: `./scripts/install-hooks.sh`
2. 값 파일 만들기: `cd terraform/10-cluster && cp terraform.tfvars.example terraform.tfvars` 후 `여기에_...` 칸을 큰따옴표 안에 채운다(커밋되지 않는다).
3. 클러스터 생성(약 3~4분): `terraform init`, `terraform plan`(마지막 줄 `Plan: 2 to add`), `terraform apply`를 차례로 실행한다.
4. 컨트롤 노드 준비(kubectl·helm·docker-ce): `docs/runbook.md` 3단계
5. 플랫폼: 컨트롤 노드에서 `./scripts/platform-install.sh`
6. 이미지: 내 PC에서 `CONTROL=<control-IP> WORKERS="<worker-IP> ..." ./scripts/build-images.sh`
7. 앱: `helm upgrade --install judge config/deploy/judge -n judge --reset-values`
8. 확인: `API=http://127.0.0.1:30080 ./tests/smoke/smoke.sh`, 부하 `./tests/load/run-with-watch.sh ramp`
9. 장애·보안 시나리오: `scenarios/S1/run-s1.sh`, `scenarios/S4/attacks.py`, `scenarios/db-restore/restore-test.sh`

접속(VPN): API·Swagger `http://<노드 IP>:30080/docs`, Grafana `:30300`(대시보드 "Judge 채점 서버"), Prometheus `:30090`.

명령 블록에는 주석을 넣지 않는다. macOS 기본 셸(zsh)은 명령 뒤 `#`를 인자로 읽어 오류가 난다.

이후 순서(컨트롤 노드 접속, 플랫폼 설치, 앱 배포, 부하 테스트, 정리)는 `docs/runbook.md`.

## 저장소 구성

| 경로 | 내용 |
|---|---|
| `docs/` | `REPORT.md`(보고서), `runbook.md`(실행 순서), `report/`(PDF 서식·그림 원본), `demo/`(시연 영상 만들기) |
| `terraform/` | 인프라 코드: `10-cluster`(CKS 클러스터), `30-loadgen`(부하 VM, 이번에는 미사용) |
| `policy/` | Policy as Code(conftest/OPA): `terraform/`, `k8s/` 규칙과 일부러 어긴 예시 `bad/` |
| `app/` | 접수 API(judge-api), 채점 워커(judge-worker), 샌드박스 이미지(go-judge) |
| `config/` | `platform/`(모니터링·KEDA·CloudNativePG·Valkey·백업), `deploy/`(앱 Helm 차트, NetworkPolicy) |
| `tests/` | `smoke/`(판정 6종), `load/`(k6), `results/`(부하 테스트 결과) |
| `scenarios/` | `S1/`(노드 장애), `S4/`(악성 제출), `db-restore/`(백업·복원) 기록과 포스트모템 |
| `evidence/` | 캡처·그래프·그림(IP·키·계정 정보 없음), 정적 분석 결과 `static-analysis/` |
| `scripts/` | 설치·빌드·점검(`check.sh`)·보고서 빌드 스크립트, git 훅 설치 |
| `ai-log.md` | AI 활용 기록 (AI가 틀린 사례 11건) |
| `THIRD_PARTY.md` | 서드파티 이름·버전·라이선스·출처 |

## 규칙

- 클라우드 자원(VM, 클러스터, 볼륨)은 Terraform으로만 만들고 지운다. 콘솔은 확인용이다.
- `terraform.tfvars`, `*.tfstate`, kubeconfig, `.ovpn`, 개인키는 커밋하지 않는다(`.gitignore`).
- 캡처에서 IP, 키, 계정 정보는 보이지 않게 가린다.
- 이미지 태그는 커밋 해시로 고정한다. `latest`를 쓰지 않는다.
