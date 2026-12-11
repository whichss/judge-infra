#!/usr/bin/env bash
# 정적 분석 모음. 있는 도구만 돌리고 결과를 evidence/static-analysis/ 에 남긴다. 클라우드에 접속하지 않는다.
set -uo pipefail
cd "$(dirname "$0")/.."
mkdir -p evidence/static-analysis
run() { if command -v "$1" >/dev/null; then echo "== $*"; "$@"; else echo "== $1 없음, 건너뜀"; fi; }

for d in terraform/*/; do
  run terraform -chdir="$d" fmt -check -diff
  [ -d "$d/.terraform" ] && run terraform -chdir="$d" validate
  command -v tflint >/dev/null && (cd "$d" && tflint --config ../.tflint.hcl --init >/dev/null && tflint --config ../.tflint.hcl) | tee "evidence/static-analysis/tflint-$(basename "$d").txt"
done
run trivy config --quiet terraform/ | tee evidence/static-analysis/trivy-config.txt
# 앱 이미지(Dockerfile)·Helm 차트·플랫폼 매니페스트
{ run trivy config --quiet app/; run trivy config --quiet config/; } | tee evidence/static-analysis/trivy-app-config.txt
run gitleaks detect --source . --redact -v | tee evidence/static-analysis/gitleaks.txt
