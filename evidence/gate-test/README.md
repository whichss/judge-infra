# go-judge 게이트 테스트 (2026-12-11)

설계상 첫날 위험: "go-judge 샌드박스가 CKS 워커 노드의 파드 안에서 동작하는가". 실측 결과 **통과**.

## 환경 (실측)

| 항목 | 값 |
|---|---|
| 클러스터 | CKS `judge-32243778`, control 1 + worker 1, Kubernetes v1.32.5 (Calico) |
| 노드 OS / 커널 | Debian 11, 5.10.0-30-amd64 |
| 런타임 | containerd 1.7.18 |
| cgroup | v2 (`stat -fc %T /sys/fs/cgroup` → `cgroup2fs`) |
| 컨트롤 노드 도구 | kubectl v1.32.5, helm v3.22.0 (W12 실습과 같은 버전) |
| go-judge | 이미지 `criyle/go-judge:latest` (Debian 13), privileged 파드, 워커 노드 고정, `/dev/shm` 256Mi emptyDir |

go-judge 로그: cgroup v2를 인식했고, systemd dbus가 없어 현재 파드 cgroup 아래에 중첩 cgroup(cpu, cpuset, memory, pids)을 만들어 동작했다. 이것은 오류가 아니라 정상 대체 경로다.

## 결과 (REST `/run`, `kubectl port-forward`로 호출)

| # | 제출 | 제한 | 결과 | 측정 |
|---|---|---|---|---|
| 1 | `/bin/echo "hello gate"` | CPU 1s, 256MiB | **Accepted**, stdout `hello gate` | time 0.83ms, mem 6.2MiB |
| 2 | 무한 루프 `while :; do :; done` | CPU 1s | **Time Limit Exceeded** (exit 9) | time 986ms |
| 3 | 셸이 약 200MB 문자열 보관 | 메모리 64MiB | **Memory Limit Exceeded** (exit 9) | mem 64.8MiB에서 종료 |
| 4 | `/proc/net/dev` 확인 | - | Accepted, 인터페이스 `lo`, `tunl0`만 보임 | 샌드박스 안에 외부 NIC 없음 (네트워크 격리) |
| 5 | `gcc`로 C 컴파일 | - | **Internal Error**: `/usr/bin/gcc: no such file` | 기본 이미지에 컴파일러 없음 |
| 6 | `python3` 실행 | - | Internal Error: `python3` 없음 | 위와 같음 |

## 결론과 다음 할 일

- 샌드박스 자체(cgroup v2 시간·메모리 제한, 네임스페이스 격리)는 CKS 워커에서 동작한다. 게이트 통과.
- 기본 이미지에는 gcc·python3가 없다. 채점용으로는 go-judge 바이너리를 넣고 gcc·python3를 설치한 이미지를 직접 만들어야 한다(go-judge README의 Dockerfile 예시 참고). 다음 작업으로 남긴다.
- 테스트한 `judge-gate` 네임스페이스는 삭제했다.

## 실행한 명령 (요약, IP는 가림)

```bash
ssh cloud@<control-IP>
# kubectl, kubeconfig (runbook 3단계)
curl -LO https://dl.k8s.io/release/v1.32.5/bin/linux/amd64/kubectl && sudo install -m 0755 kubectl /usr/local/bin/kubectl
mkdir -p ~/.kube && sudo cp /etc/kubernetes/admin.conf ~/.kube/config && sudo chown $(id -u):$(id -g) ~/.kube/config && chmod 600 ~/.kube/config
kubectl get nodes -o wide
stat -fc %T /sys/fs/cgroup
# helm (W12 실습)
curl -fsSL -o get_helm.sh https://raw.githubusercontent.com/helm/helm/main/scripts/get-helm-3
chmod 700 get_helm.sh && DESIRED_VERSION=v3.22.0 ./get_helm.sh

# 게이트 테스트
kubectl apply -f gate.yaml          # Namespace judge-gate + privileged Pod go-judge (nodeSelector: 워커)
kubectl -n judge-gate wait --for=condition=Ready pod/go-judge --timeout=180s
kubectl -n judge-gate port-forward pod/go-judge 5050:5050 &
curl -s localhost:5050/run -H 'Content-Type: application/json' -d '{"cmd":[{"args":["/bin/echo","hello gate"],"env":["PATH=/usr/bin:/bin"],"files":[{"content":""},{"name":"stdout","max":10240},{"name":"stderr","max":10240}],"cpuLimit":1000000000,"memoryLimit":268435456,"procLimit":50}]}'
kubectl delete namespace judge-gate
```

gate.yaml 핵심:

```yaml
spec:
  nodeSelector: { kubernetes.io/hostname: <worker-node-name> }
  containers:
  - name: go-judge
    image: criyle/go-judge:latest
    securityContext: { privileged: true }
    ports: [{ containerPort: 5050 }]
    volumeMounts: [{ name: shm, mountPath: /dev/shm }]
  volumes:
  - name: shm
    emptyDir: { medium: Memory, sizeLimit: 256Mi }
```
