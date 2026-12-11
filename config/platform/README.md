# platform

`scripts/platform-install.sh`가 아래를 버전 고정으로 설치한다(컨트롤 노드에서 실행).

| 구성요소 | 버전 | 파일 | 위치 |
|---|---|---|---|
| local-path-provisioner | v0.0.38 | (공식 매니페스트) | CKS에 StorageClass가 없어 노드 디스크 사용 |
| metrics-server | 차트 3.14.0 | `values-metrics-server.yaml` | 컨트롤 노드 |
| kube-prometheus-stack | 차트 96.2.0 | `values-kube-prometheus-stack.yaml` | 컨트롤 노드. Alertmanager 끔, 보존 3일. Prometheus NodePort 30090, Grafana 30300 |
| KEDA | 차트 2.18.3 | `values-keda.yaml` | 컨트롤 노드. 2.21은 K8s 1.34 이상 지원이라 1.32를 지원하는 2.18을 씀 |
| CloudNativePG | 차트 0.30.0 (operator 1.27 계열) | `values-cnpg.yaml`, `postgres.yaml` | PostgreSQL 17.6, 인스턴스 1 |
| Valkey | 9.0.1 | `valkey.yaml` | AOF everysec, noeviction, redis_exporter v1.80.1 |
