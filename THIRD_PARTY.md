# 서드파티 고지

서비스와 인프라에 실제로 쓴 오픈소스다. 버전은 고정해 쓴 태그이고, 라이선스는 각 저장소의 LICENSE로 확인했다. 따로 표시한 것 외에는 수정하지 않았다.

| 이름 | 버전 | 라이선스 | 용도 | 출처 |
|---|---|---|---|---|
| lab1 `terraform/w11-k8s` | main | 표기 없음 | 클러스터 Terraform 코드의 바탕 (이름·변수 기본값·설명 수정) | github.com/dku-infra-course/lab1 |
| Terraform cloudstack provider | 0.5.0 | Apache-2.0 | CloudStack 자원 생성 | registry.terraform.io/providers/cloudstack/cloudstack |
| go-judge | v1.14.2 | MIT | 채점 샌드박스 (이미지에 gcc·g++·python3만 추가) | github.com/criyle/go-judge |
| Valkey | 9.0.1 | BSD-3-Clause | 큐(Stream), 결과 캐시 | github.com/valkey-io/valkey |
| redis_exporter | v1.80.1 | MIT | Valkey 지표 | github.com/oliver006/redis_exporter |
| CloudNativePG | 차트 0.30.0, PostgreSQL 17.6 | Apache-2.0, PostgreSQL License | PostgreSQL 운영 | github.com/cloudnative-pg/cloudnative-pg |
| KEDA | 2.18.3 | Apache-2.0 | 큐 길이 기반 확장 | github.com/kedacore/keda |
| kube-prometheus-stack | 96.2.0 | Apache-2.0 | Prometheus·Grafana (values만 조정) | github.com/prometheus-community/helm-charts |
| Grafana | 위 차트 포함 버전 | AGPL-3.0 | 대시보드 | github.com/grafana/grafana |
| metrics-server | 3.14.0 | Apache-2.0 | HPA CPU 지표 | github.com/kubernetes-sigs/metrics-server |
| local-path-provisioner | v0.0.38 | Apache-2.0 | 노드 디스크 볼륨 | github.com/rancher/local-path-provisioner |
| FastAPI · Uvicorn | 0.115.14 · 0.35.0 | MIT · BSD-3-Clause | judge-api | github.com/fastapi/fastapi |
| asyncpg · psycopg | 0.30.0 · 3.2.13 | Apache-2.0 · LGPL-3.0 | PostgreSQL 드라이버 (psycopg는 동적 링크) | github.com/MagicStack/asyncpg, github.com/psycopg/psycopg |
| redis-py · requests · prometheus-client | 5.2.1 · 2.32.5 · 0.23.1 | MIT · Apache-2.0 · Apache-2.0 | Valkey 클라이언트, go-judge 호출, 앱 지표 | github.com/redis/redis-py 외 |
| k6 · k6-utils | 1.4.2 · 1.4.0 | AGPL-3.0 · Apache-2.0 | 부하 테스트 | github.com/grafana/k6 |
| Conftest(OPA) · Trivy · gitleaks · tflint | 0.71.1 · 0.77.0 · 8.30.1 · 0.66.0 | Apache-2.0 · Apache-2.0 · MIT · MPL-2.0 | 정책·보안·시크릿·lint 검사 (저장소에 포함 안 함) | github.com/open-policy-agent/conftest 외 |
| matplotlib | 3.10.0 | Matplotlib License (PSF 기반) | 측정 그래프 그리기 (`scripts/prom-chart.py`) | github.com/matplotlib/matplotlib |

AGPL-3.0인 Grafana와 k6는 수정·재배포 없이 그대로 실행만 했다. 