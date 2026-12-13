# static-analysis

`scripts/check.sh`가 만든다(클라우드에 접속하지 않음). 2026-12-11 실행.

| 도구 | 대상 | 결과 | 파일 |
|---|---|---|---|
| terraform fmt · validate | `terraform/10-cluster` | 통과 | (콘솔 출력) |
| tflint v0.66.0 | Terraform | 지적 0건(2026-12-13, 공식 릴리스 바이너리) | `tflint.txt` |
| conftest (plan 결과, `policy/plan`) | `terraform show -json` | 실제 plan 6개 규칙 통과, 일부러 어긴 plan 2개 걸러짐 | `conftest-plan.txt` |
| Trivy config | `terraform/` | 잘못된 설정 0건 | `trivy-config.txt` |
| Trivy config | `app/`(Dockerfile), `config/`(Helm 차트·매니페스트) | 보강 전 HIGH 9건 → 보강 후 HIGH 4건, MEDIUM 7건(아래 수용 항목) | `trivy-app-config.txt` |
| conftest (OPA, `policy/`) | Terraform, Helm 렌더링 결과, 플랫폼 매니페스트 | Terraform 5개 · 쿠버네티스 108개 규칙 통과. 일부러 어긴 예시(`policy/bad/`)는 9건 모두 걸러짐. 처음 실행 때 Valkey 토큰 자동 마운트 1건 발견 → 수정 | `conftest.txt` |
| gitleaks | 저장소 전체(커밋 이력 포함) | 유출 0건 | `gitleaks.txt` |

## Trivy 지적과 처리

| 지적 | 처리 |
|---|---|
| KSV-0118 파드 기본 보안 컨텍스트 (api, worker, valkey-exporter, db-backup) | 파드 `securityContext`에 비루트·seccomp 추가 → 해소 |
| KSV-0001/0012/0014/0104 db-backup, valkey seccomp 등 | 비루트(uid 26)·읽기 전용 루트·seccomp 추가 → 해소 |
| KSV-0017·0014·0001 go-judge privileged, 쓰기 가능 루트 | 수용. cgroup·네임스페이스 생성에 필요(게이트 테스트). 127.0.0.1에만 열고, 제출 코드는 비루트 uid(10001)·capability 0으로 실행(S4) |
| DS-0002 go-judge Dockerfile USER 없음 | 수용. 위와 같은 이유 |
| KSV-0125 신뢰 레지스트리 아님 | 수용. 레지스트리 없이 노드에 직접 적재, 태그는 커밋 해시·버전 고정 |
| KSV-0011 CPU limit 없음 (LOW) | 수용. CPU limit은 스로틀링으로 지연을 늘린다. requests로 배치, go-judge만 limit 2 |
