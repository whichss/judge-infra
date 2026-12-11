# 서드파티 고지

라이선스는 각 저장소의 LICENSE 파일로 확인한다. 버전은 실제로 고정해 쓴 태그다(2026-12-11 설치).

| 이름 | 버전 | 라이선스 | 용도 | 출처 | 수정 |
|---|---|---|---|---|---|
| 수업 lab1 `terraform/w11-k8s` | main | 표기 없음 (수업 자료) | 클러스터 Terraform 코드의 바탕 | github.com/dku-infra-course/lab1 | 이름·변수 기본값·설명 수정 |
| go-judge | v1.14.2 (이미지 `criyle/go-judge:v1.14.2`) | MIT | 채점 샌드박스 | github.com/criyle/go-judge | 수정 없음. 이미지에 gcc·g++·python3만 더함 (`app/go-judge/Dockerfile`) |
| Valkey | 9.0.1 (`valkey/valkey:9.0.1`) | BSD-3-Clause | 큐(Stream), 결과 캐시 | github.com/valkey-io/valkey | 없음 |
| redis_exporter | v1.80.1 | MIT | Valkey 지표 | github.com/oliver006/redis_exporter | 없음 |
| CloudNativePG | 차트 0.30.0, PostgreSQL 이미지 17.6 | Apache-2.0 (PostgreSQL: PostgreSQL License) | PostgreSQL 운영 | github.com/cloudnative-pg/cloudnative-pg | 없음 |
| KEDA | 차트 2.18.3 | Apache-2.0 | 큐 길이 기반 확장 | github.com/kedacore/keda | 없음 |
| kube-prometheus-stack | 차트 96.2.0 | Apache-2.0 | Prometheus, Operator, kube-state-metrics, node-exporter | github.com/prometheus-community/helm-charts | values만 조정 |
| Grafana | kube-prometheus-stack 포함 버전 | AGPL-3.0 | 대시보드 (수정·재배포 없음) | github.com/grafana/grafana | 없음 |
| metrics-server | 차트 3.14.0 | Apache-2.0 | HPA CPU 지표 | github.com/kubernetes-sigs/metrics-server | 없음 |
| local-path-provisioner | v0.0.38 | Apache-2.0 | 노드 디스크 PV | github.com/rancher/local-path-provisioner | 없음 |
| k6 | 1.4.2 (`grafana/k6:1.4.2`) | AGPL-3.0 | 부하 테스트 (수정·재배포 없음) | github.com/grafana/k6 | 없음 |
| k6-utils (jslib) | 1.4.0 | Apache-2.0 | k6에서 UUID 생성 | jslib.k6.io | 없음 |
| FastAPI | 0.115.14 | MIT | judge-api | github.com/fastapi/fastapi | 없음 |
| Uvicorn | 0.35.0 | BSD-3-Clause | ASGI 서버 | github.com/encode/uvicorn | 없음 |
| asyncpg | 0.30.0 | Apache-2.0 | PostgreSQL 드라이버(api) | github.com/MagicStack/asyncpg | 없음 |
| psycopg | 3.2.13 | LGPL-3.0 | PostgreSQL 드라이버(worker), 동적 링크·수정 없음 | github.com/psycopg/psycopg | 없음 |
| redis-py | 5.2.1 | MIT | Valkey 클라이언트 | github.com/redis/redis-py | 없음 |
| requests | 2.32.5 | Apache-2.0 | go-judge 호출 | github.com/psf/requests | 없음 |
| prometheus-client | 0.23.1 | Apache-2.0 | 앱 지표 | github.com/prometheus/client_python | 없음 |
| Terraform cloudstack provider | 0.5.0 | Apache-2.0 | CloudStack 자원 생성 | registry.terraform.io/providers/cloudstack/cloudstack | 없음 |
| VHS | 2.0.0 | MIT | 시연 영상의 터미널 녹화 (저장소에 포함 안 함) | github.com/charmbracelet/vhs | 없음 |
| Conftest / Open Policy Agent | 0.71.1 / OPA 1.21.1 | Apache-2.0 | Policy as Code 검사 (저장소에 포함 안 함) | github.com/open-policy-agent/conftest | 없음 |
| Trivy | 0.77.0 | Apache-2.0 | 설정 정적 분석 (저장소에 포함 안 함) | github.com/aquasecurity/trivy | 없음 |
| gitleaks | 설치 버전 | MIT | 시크릿 검사, pre-commit 훅 | github.com/gitleaks/gitleaks | 없음 |
| Pretendard | 1.3.x | SIL OFL 1.1 | 보고서 PDF·Word 글꼴 (글꼴 파일은 포함 안 함) | github.com/orioncactus/pretendard | 없음 |
| Playwright | 1.58.0 | Apache-2.0 | 보고서 PDF 인쇄, 그림·화면 캡처 (저장소에 포함 안 함) | github.com/microsoft/playwright | 없음 |
| docx (npm) | 9.x | MIT | 보고서 Word 판 생성 (저장소에 포함 안 함) | github.com/dolanmiu/docx | 없음 |
| Python-Markdown | 3.8 | BSD-3-Clause | 보고서 Markdown → HTML | github.com/Python-Markdown/markdown | 없음 |
| matplotlib | 설치 버전 | PSF 기반(Matplotlib License) | 측정 그래프(`scripts/prom-chart.py`) | github.com/matplotlib/matplotlib | 없음 |
