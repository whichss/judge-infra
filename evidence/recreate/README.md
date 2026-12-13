# destroy 후 재생성 (2026-12-12 KST)

모든 측정 뒤 사람이 `terraform destroy` → `terraform apply`를 실행하고, 에이전트가 runbook 3단계대로 재설치·스모크를 실행했다. IP는 적지 않는다.

| 단계 | 결과 | 시간(실측) |
|---|---|---|
| terraform destroy | Destroy complete! Resources: 2 destroyed. | 3:04.67 (클러스터 3m1s) |
| terraform plan | Plan: 2 to add, 0 to change, 0 to destroy. | 0.17초 |
| terraform apply | Apply complete! Resources: 2 added. state = Running | 4:34.14 (클러스터 4m16s) |
| 컨트롤 노드 도구 | kubectl 1.32.5, helm v3.22.0, docker 29.8.0, cgroup2fs | 33초 |
| 이미지 빌드·적재 | judge/{api,worker,go-judge}:e485bf3 → 워커 3대 | 264초 (재시도, 빌드 캐시) |
| platform-install.sh | rc=0 | 202초 |
| helm judge | STATUS: deployed, REVISION 1 | 5초 |

## 재설치 뒤 상태

```
judge-32243778-control-1a265e35b9b Ready v1.32.5
judge-32243778-node-1a265e3b1c5    Ready v1.32.5
judge-32243778-node-1a265e42417    Ready v1.32.5
judge-32243778-node-1a265e48c15    Ready v1.32.5

cnpg           cnpg-system  deployed  cloudnative-pg-0.30.0
judge          judge        deployed  judge-0.1.0
keda           keda         deployed  keda-2.18.3
kps            monitoring   deployed  kube-prometheus-stack-96.2.0
metrics-server kube-system  deployed  metrics-server-3.14.0
```

## 스모크 테스트

```
CASE     STATUS   VERDICT ms     detail
AC_c     DONE     AC      0      {"tests": 10}
AC_cpp   DONE     AC      9      {"tests": 10}
AC_py    DONE     AC      15     {"tests": 10}
WA_c     DONE     WA      0      {"test": 1}
CE_c     DONE     CE      0      {"stderr": "main.c:1:11: error: expected declaration specifi
TLE_py   DONE     TLE     1040   {"test": 7, "status": "Time Limit Exceeded"}
MLE_c    DONE     MLE     45     {"test": 1, "status": "Memory Limit Exceeded"}
RE_py    DONE     RE      16     {"test": 1, "status": "Nonzero Exit Status"}
{"version":"e485bf3"}
```

## 알게 된 점
- 새 VM이 예전 사설 IP를 다시 받아 SSH 호스트 키 검사가 실패했다. `ssh-keygen -R`로 예전 키를 지우고 재실행.
- cloudstack provider가 `ip_address`를 상태에 채우지 않아, 워커 kubelet 설정의 API 서버 주소로 컨트롤 노드를 찾았다.
