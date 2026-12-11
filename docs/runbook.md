# 실행 순서 (runbook)

자세한 설명과 막혔을 때 대처는 "채점 서버 구축 실행 안내서"를 본다. 여기에는 명령만 모은다.

## 0. 한 번만 준비 (내 PC)
- OpenVPN Client, Terraform 1.x, Git, gitleaks 설치
- SSH 키: `ls ~/.ssh/id_ed25519.pub || ssh-keygen -t ed25519 -N "" -f ~/.ssh/id_ed25519`
- 커밋 전 시크릿 검사: `./scripts/install-hooks.sh`

## 1. 콘솔에서 확인·발급 (만들지 않는다)
- 프로필 → Limit: vCPU · 메모리 · 인스턴스 · 볼륨 · Primary Storage 한도 메모
- Network → Guest Networks → Shared Network의 ID 복사
- 프로필 → 사용자 상세 → API 키 생성 (값은 tfvars에만 적는다)

## 2. 클러스터 만들기 (VPN 연결 상태)
```bash
cd terraform/10-cluster
cp terraform.tfvars.example terraform.tfvars
terraform init
terraform plan
terraform apply
```
- `terraform.tfvars`의 값은 모두 큰따옴표로 감싼다. 예: `shared_network_id = "<ID>"`. 이 파일은 커밋되지 않는다
- `plan` 마지막 줄이 `Plan: 2 to add`인지 보고, `apply`에서 `yes`를 입력한다(약 3~4분)
- 콘솔 Instances에 `judge-<학번>-control...`, `judge-<학번>-node...`가 Running이면 성공
- Storage → Volumes에서 노드 디스크 크기 확인

## 3. 컨트롤 노드 준비
```bash
ssh cloud@<control IP>
curl -LO https://dl.k8s.io/release/v1.32.5/bin/linux/amd64/kubectl && sudo install -m 0755 kubectl /usr/local/bin/kubectl
mkdir -p ~/.kube && sudo cp /etc/kubernetes/admin.conf ~/.kube/config && sudo chown $(id -u):$(id -g) ~/.kube/config && chmod 600 ~/.kube/config
kubectl get nodes -o wide
stat -fc %T /sys/fs/cgroup
```
- 출력이 `cgroup2fs`면 cgroup v2
- helm, docker-ce 설치 (W11·W12)

## 4. 부하 테스트·S1 때만 worker 2대
```bash
terraform -chdir=terraform/10-cluster apply -var worker_size=2
```
끝나면 `-var worker_size=1`로 되돌린다.

## 5. 정리
```bash
terraform -chdir=terraform/10-cluster destroy
```
콘솔 Instances · Volumes · Kubernetes가 비었는지 확인한다.
