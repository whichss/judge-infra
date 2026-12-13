# 온라인 코딩 테스트 채점 서버 (judge-infra)

서비스를 직접 만들어 보고 싶어서, 사람들이 실제로 이용하는 온라인 코딩 테스트의 채점 서버를 만들었다. 코드를 받아 격리된 샌드박스(go-judge)에서 컴파일·실행하고 판정(AC · WA · TLE · MLE · RE · CE)을 돌려준다. Solid Cloud(Apache CloudStack) 위에 Terraform으로 Kubernetes 클러스터(CKS)를 만들고, 그 위에서 조건을 실제로 지키는지 측정했다.

- 공개 저장소: https://github.com/whichss/judge-infra
- 보고서: `docs/REPORT.md` (PDF `docs/REPORT.pdf`는 제출 파일에 포함)
- 시연 영상: 제출 파일 맨 위의 `시연영상.mp4` (5분 8초)

조건: 90분 시험, 응시자 100명 안팎, 마감 직전 10분에 제출이 몰린다. 접수한 제출은 하나도 잃지 않고, 몰림과 장애 중에도 정해진 시간 안에 판정한다. 접속은 VPN 안에서만 한다.

- 1순위 성능·확장: 마감 몰림에도 제출을 잃지 않고 제때 채점한다.
- 2순위 비용 효율: 안 쓸 때 줄이고, 같은 vCPU로 더 많이 채점한다.

## 구성도

![전체 구성](evidence/diagrams/architecture.png)

- 접수(judge-api)와 채점(judge-worker + go-judge)을 Valkey Stream 큐로 나눴다. 접수는 빠르게 받고, 채점은 큐 길이만큼 KEDA가 늘린다.
- 판정을 DB에 쓴 뒤에만 큐에서 지운다(XACK). 워커가 죽으면 30초 뒤 다른 워커가 가져간다.
- 자원: 한도(8 vCPU · 16GiB)를 모두 쓴다. Medium 4대 = control 1 + worker 3. 모니터링·운영자는 컨트롤 노드에 둔다.

처리 순서·배포·S1 대응 그림은 `evidence/diagrams/`에 있다.

## 주요 수치

실측값만 적는다.

| 지표 | 목표 | 실측 | 근거 |
|---|---|---|---|
| 접수 가용성 · 유실 | 99.9% · 0건 | 램프 869건(재생성 후 870건) 실패 0, 유실 0 | `tests/results/` |
| 접수 API p95 | 200ms 이하 | 24.4ms (재생성 후 23.6ms) | `tests/results/` |
| 채점 완료 p95 | 평균 10초 · 피크 30초 | 평균 2.16초 · 피크 3.66초 | `tests/results/` |
| S1 노드 장애 | 유실 0, 60초 안 접수 정상화 | 유실 0/569, 접수 정상화 52초, 용량 복구 5분 19초 → 1분 32초 | `scenarios/S1/` |
| S4 악성 제출 | 모두 차단 | 15종 모두 샌드박스 판정, 대조군 AC, 파드 재시작 0 | `scenarios/S4/` |
| S4-2 시크릿 유출 (가짜 키) | 커밋 전 차단 | 훅 차단 0.48초, 이력 정리·재검사 0건까지 28초 | `scenarios/S4-secret/` |
| 비용 급감 (워커 3 → 2) | SLO 유지 | 실패 0, 접수 p95 28.8ms, 상시 비용 25% 절감, 백업 34분 공백 발견 | `scenarios/cost-cut/` |
| DB 복원 | RPO 5분 · RTO 15분 | RPO 최대 5분, RTO 31초 | `scenarios/db-restore/` |
| 재생성 (destroy → apply) | 코드만으로 다시 만들기 | apply 4분 34초, 설치 후 스모크 통과 | `evidence/recreate/` |
| 자원 · 캐시 | - | CPU 평균 25.2% · 최대 45.2%, 메모리 최대 37.2%, 캐시 히트율 49.9% | `docs/REPORT.md` |
| 정적 분석 | HIGH·시크릿 0 | Trivy(Terraform) HIGH 0, 앱 설정 HIGH 9 → 4(수용 근거 기록), gitleaks 0, tflint 0 | `evidence/static-analysis/` |

## 실행 방법

준비: VPN 연결, Terraform 1.x, gitleaks, SSH 키(`~/.ssh/id_ed25519`). `terraform apply`·`destroy`는 사람이 직접 실행한다.

1. 시크릿 검사 훅: `./scripts/install-hooks.sh`
2. 값 파일: `terraform/10-cluster`에서 `terraform.tfvars.example`을 `terraform.tfvars`로 복사하고 `여기에_...` 칸을 채운다(커밋되지 않는다).
3. 클러스터: `terraform init`, `terraform plan`(`Plan: 2 to add`), `terraform apply` (약 4~5분)
4. 컨트롤 노드 준비(kubectl·helm·docker): `RUNBOOK.md` 3단계
5. 플랫폼: 컨트롤 노드에서 `./scripts/platform-install.sh`
6. 이미지: `CONTROL=<control-IP> WORKERS="<worker-IP> ..." ./scripts/build-images.sh`
7. 앱: `helm upgrade --install judge config/deploy/judge -n judge --reset-values`
8. 확인: `API=http://127.0.0.1:30080 ./tests/smoke/smoke.sh`, 부하 `./tests/load/run-with-watch.sh ramp`
9. 시나리오: 각 `scenarios/*/README.md`

접속(VPN): API·Swagger `:30080/docs`, Grafana `:30300`, Prometheus `:30090`. 자세한 순서는 `RUNBOOK.md`.

명령 블록에는 주석을 넣지 않는다. zsh는 명령 뒤 `#`를 인자로 읽는다.

## 자동 검사

push·PR마다 `.github/workflows/check.yml`이 fmt·validate·tflint, Trivy, conftest(Terraform 코드·plan 결과·Helm·플랫폼), gitleaks(이력 전체)를 돌린다. 일부러 어긴 예시(`policy/bad/`)는 실패해야 통과한다. 자격증명을 쓰지 않고 apply도 하지 않는다.

## 저장소 구성

| 경로               | 내용                                                                                         |
| ---------------- | ------------------------------------------------------------------------------------------ |
| `docs/`          | `REPORT.md`(보고서), `REPORT.pdf`(같은 내용, 제출용)                                                     |
| `terraform/`     | `10-cluster`(CKS 클러스터)                                           |
| `policy/`        | conftest 규칙: `terraform/`(코드), `plan/`(plan 결과), `k8s/`, 일부러 어긴 예시 `bad/`                  |
| `app/`           | judge-api, judge-worker, go-judge 이미지                                                      |
| `config/`        | `platform/`(모니터링·KEDA·CloudNativePG·Valkey·백업), `deploy/`(앱 Helm 차트, NetworkPolicy)        |
| `tests/`         | `smoke/`(판정 종류별), `load/`(k6), `results/`(결과)                                              |
| `scenarios/`     | `S1/`(노드 장애), `S4/`(악성 제출), `S4-secret/`(시크릿 유출), `cost-cut/`(비용 급감), `db-restore/`(백업·복원) |
| `evidence/`      | 그림·그래프·캡처(IP·키·계정 없음), `static-analysis/`, `recreate/`                                     |
| `scripts/`       | 설치·빌드·점검 스크립트, git 훅 |
| `.github/`       | 자동 검사 워크플로                                                                                 |
| `ai-log.md`      | AI 활용 기록 (설계 방향, AI가 틀린 사례 9건)                                                             |
| `RUNBOOK.md`     | 실행 순서(명령만 모은 것)                                                                      |
| `THIRD_PARTY.md` | 서드파티 이름·버전·라이선스·출처                                                                         |
