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
# git 저장소면 커밋 이력 전체, zip을 푼 폴더처럼 .git이 없으면 파일 전체를 검사한다.
if [ -d .git ]; then
  run gitleaks detect --source . --redact -v | tee evidence/static-analysis/gitleaks.txt
else
  run gitleaks dir . --redact -v | tee evidence/static-analysis/gitleaks.txt
fi
# Policy as Code (conftest/OPA): 우리 규칙(policy/). bad/ 예시는 일부러 어긴 것이라 실패해야 정상이다.
if command -v conftest >/dev/null; then
  {
    echo "== conftest terraform/10-cluster"; conftest test --no-color --policy policy/terraform --combine terraform/10-cluster/*.tf
    if command -v helm >/dev/null; then
      echo "== conftest Helm 차트 + 플랫폼"; helm template judge config/deploy/judge -n judge | conftest test --no-color --policy policy/k8s - config/platform/valkey.yaml config/platform/db-backup.yaml
    else
      echo "== conftest 플랫폼"; conftest test --no-color --policy policy/k8s config/platform/valkey.yaml config/platform/db-backup.yaml
    fi
    # 위반 예시는 실패해야 정상이므로 결과를 뒤집는다(CI와 같음). 하나라도 통과하면 이 스크립트가 실패한다.
    echo "== conftest 위반 예시(실패해야 정상)"
    ! conftest test --no-color --policy policy/k8s policy/bad/bad-deploy.yaml && \
    ! conftest test --no-color --policy policy/terraform --combine policy/bad/bad-cluster.tf
  } | tee evidence/static-analysis/conftest.txt
fi
