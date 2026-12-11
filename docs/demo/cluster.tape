# 장면 2·3: 인프라와 구성요소
Output out/02-cluster.mp4
Set Shell "bash"
Set FontSize 18
Set Width 1600
Set Height 900
Set TypingSpeed 35ms
Set Theme "Catppuccin Mocha"
Hide
Type "source ./env.sh && cd ../.. && clear" Enter
Sleep 500ms
Show
Type "# 클러스터는 Terraform으로만 만든다. 지금 코드와 실제 자원이 같은지 본다" Enter
Type "terraform -chdir=terraform/10-cluster plan -no-color | tail -3" Enter
Sleep 25s
Type "clear" Enter
Type "# control 1 + worker 3, Kubernetes 1.32" Enter
Type "kubectl get nodes" Enter
Sleep 4s
Type "# 앱·데이터 계층 (judge 네임스페이스)" Enter
Type "kubectl -n judge get pods -o wide | awk '{print $1,$2,$3,$7}' | column -t" Enter
Sleep 5s
Type "# 자동 확장: API는 HPA, 채점 워커는 KEDA(큐 길이)" Enter
Type "kubectl -n judge get hpa" Enter
Sleep 5s
Type "helm list -A | awk '{print $1,$2,$9,$10}' | column -t" Enter
Sleep 6s
