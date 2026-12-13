# 비용 급감: 워커 3대 → 2대 (2026-12-13)

평소 비용을 줄이려고 워커를 1대 줄였을 때 SLO와 데이터가 지켜지는지 확인했다. Terraform `worker_size` 한 값만 바꿔서 실행하였다.

| 파일 | 내용 |
|---|---|
| `tf-plan-scale2.txt`, `tf-apply-scale2.txt` | 3 → 2 plan·apply (IP·ID 가림) |
| `tf-plan-scale3.txt`, `tf-apply-scale3.txt` | 2 → 3 되돌리기 |
| `postmortem.md` | 타임라인, 전후 수치, 백업 공백 34분 포스트모템 |

Terraform 변경(tfvars, 커밋 제외 파일):

```diff
- worker_size = 3
+ worker_size = 2
```
plan: `~ size = 3 -> 2`, `Plan: 0 to add, 1 to change, 0 to destroy.`
