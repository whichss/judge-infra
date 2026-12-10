# judge-infra · 온라인 코딩 테스트 채점 서버

단국대학교 인프라 설계 및 구축 최종 과제. Solid Cloud(Apache CloudStack) 위에 Terraform으로 Kubernetes 클러스터(CKS)를 만들고, 코드 제출을 큐로 받아 go-judge 샌드박스에서 채점하는 서버를 올린다.

- 1순위: 성능·확장 (마감 직전 제출 몰림을 큐와 자동 확장으로 버틴다)
- 2순위: 비용 효율 (안 쓸 때 채점 파드를 줄이고, vCPU당 채점 수를 높인다)

## 구조

| 경로 | 내용 |
|---|---|
| `terraform/10-cluster/` | CKS 클러스터와 SSH 키페어. 수업 lab1 `terraform/w11-k8s` 기반 |
| `terraform/30-loadgen/` | k6 부하 테스트 VM. **한도 증설 후에만 apply** |
| `platform/` | metrics-server, kube-prometheus-stack, KEDA, CloudNativePG, Valkey 설정값 |
| `app/` | 접수 API(judge-api)와 채점 워커(judge-worker) |
| `deploy/` | 앱 Helm 차트, NetworkPolicy |
| `load/` | k6 스크립트 |
| `docs/` | 기획, 설계, 검증, 포스트모템, 실행 순서(runbook) |
| `evidence/`, `results/`, `reports/` | 시나리오 증거, 부하 결과, 정적 분석 결과 |
| `scripts/` | 점검 스크립트, git 훅 설치 |

## 자원 기준

지금은 학생 기본 한도(6 vCPU · 12GiB)에 맞춘 **A안**: Medium 3대(control 1 + worker 2). k6는 클러스터 안 Job으로 돌린다. 증설이 승인되면 `worker_size`, CloudNativePG `instances`, k6 VM 세 곳만 바꾼다.

## 시작하기

1. `scripts/install-hooks.sh` 로 커밋 전 시크릿 검사 훅을 건다.
2. `terraform/10-cluster/terraform.tfvars.example` 을 `terraform.tfvars` 로 복사해 값을 채운다. **이 파일은 커밋되지 않는다.**
3. VPN 연결 후 `terraform -chdir=terraform/10-cluster init && terraform -chdir=terraform/10-cluster apply`
4. 이후 순서는 `docs/runbook.md`.

## 규칙

- 클라우드 자원(VM, 클러스터, 볼륨)은 Terraform으로만 만들고 지운다. 콘솔은 확인용이다.
- `terraform.tfvars`, `*.tfstate`, kubeconfig, `.ovpn`, 개인키는 커밋하지 않는다(`.gitignore`).
- 이미지 태그는 커밋 해시로 고정한다. `latest`를 쓰지 않는다.
