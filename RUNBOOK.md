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
```bash
curl -fsSL -o get_helm.sh https://raw.githubusercontent.com/helm/helm/main/scripts/get-helm-3
chmod 700 get_helm.sh && DESIRED_VERSION=v3.22.0 ./get_helm.sh
sudo apt-get update; sudo apt-get install -y --no-install-recommends docker-ce docker-ce-cli containerd.io docker-buildx-plugin
```
- docker-ce를 설치하면 containerd가 2.x로 올라간다. 설치 뒤 `kubectl get nodes`가 Ready인지 확인한다

## 3-1. 플랫폼 · 이미지 · 앱
컨트롤 노드에 저장소를 둔다(`~/judge`). 내 PC에서 이미지를 빌드해 워커로 옮긴다.
```bash
CONTROL=<control-IP> WORKERS="<worker-IP> <worker-IP> <worker-IP>" ./scripts/build-images.sh
```
컨트롤 노드에서:
```bash
./scripts/platform-install.sh
```
```bash
helm upgrade --install judge config/deploy/judge -n judge --reset-values
```
```bash
API=http://127.0.0.1:30080 ./tests/smoke/smoke.sh
```

## 3-2. 부하 테스트 · 시나리오
```bash
./tests/load/run-with-watch.sh ramp
```
- 시험 시간에는 워커를 노드마다 하나씩 띄워 둔다: `helm upgrade judge config/deploy/judge -n judge --reset-values --set worker.keda.min=3`
- S1(내 PC): `CONTROL=<control-IP> VICTIM_VM=<DB·Valkey가 없는 워커 VM 이름> ./scenarios/S1/run-s1.sh after`
- S4(컨트롤 노드): `python3 scenarios/S4/attacks.py http://127.0.0.1:30080`
- DB 복원(컨트롤 노드): `bash scenarios/db-restore/restore-test.sh`

## 4. 노드 수
현재 `worker_size = 3`(worker 3대, 한도 8 vCPU를 모두 씀). 시험이 없을 때 비용을 줄이려면 사람이 `worker_size`를 줄여 apply한다.

## 5. 정리
```bash
terraform -chdir=terraform/10-cluster destroy
```
콘솔 Instances · Volumes · Kubernetes가 비었는지 확인한다.
