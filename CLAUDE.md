# 이 저장소에서 AI 에이전트가 지킬 것

- 시크릿(API 키, 비밀번호, 토큰, kubeconfig, tfvars, tfstate)을 파일·로그·커밋·채팅에 쓰지 않는다. 값이 필요한 자리는 `여기에_...` 표시로 남긴다.
- `terraform apply`, `terraform destroy`, 클러스터를 바꾸는 `kubectl`/`helm` 명령은 사람이 승인하고 사람이 실행한다. 에이전트는 plan과 조회까지만 한다(W14 하네스).
- 클라우드 자원은 Terraform으로만 만든다. 콘솔에서 만들지 않는다.
- 수치는 실측값만 쓴다. 추정이면 추정이라고 적는다.
- AI가 틀린 내용은 `ai-log.md`에 기록한다.
