Output out/02-cluster.mp4
Set Shell "bash"
Set FontSize 20
Set Width 1600
Set Height 900
Set TypingSpeed 30ms
Set Theme "Catppuccin Mocha"
Hide
Type "cd ../.." Enter
Type "source docs/demo/env.sh; clear" Enter
Sleep 500ms
Show
Type "# Infra is Terraform-only: plan shows no drift" Enter
Type "terraform -chdir=terraform/10-cluster plan -no-color | tail -2" Enter
Sleep 22s
Type "clear" Enter
Type "# control 1 + worker 3 (8 vCPU / 16 GiB = full quota), Kubernetes 1.32" Enter
Type "kubectl get nodes" Enter
Sleep 4s
Type "# app + data tier in namespace judge" Enter
Type "kubectl -n judge get pods -o custom-columns=NAME:.metadata.name,READY:.status.containerStatuses[*].ready,NODE:.spec.nodeName | grep -v backup" Enter
Sleep 6s
Type "clear" Enter
Type "# autoscaling: API by CPU (HPA), workers by queue lag (KEDA)" Enter
Type "kubectl -n judge get hpa,scaledobject" Enter
Sleep 6s
Type "helm list -A -o table | cut -c1-120" Enter
Sleep 7s
