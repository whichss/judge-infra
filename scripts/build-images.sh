#!/usr/bin/env bash
# 컨트롤 노드에서 이미지 3개를 빌드하고, 워커 노드 containerd로 바로 옮긴다(레지스트리 없이).
# 사용: CONTROL=<control-IP> WORKERS="<worker-IP> ..." ./scripts/build-images.sh [태그]
# 태그 기본값은 Helm 설정(config/deploy/judge/values.yaml)의 image.tag라서 배포 설정과 항상 맞는다.
# zip을 풀어 .git이 없어도 동작한다. 새 태그로 만들려면 인자로 넘기고 values.yaml도 같이 바꾼다. latest는 쓰지 않는다.
set -euo pipefail
cd "$(dirname "$0")/.."
TAG="${1:-$(awk '/^image:/{f=1} f && /^  tag:/{print $2; exit}' config/deploy/judge/values.yaml)}"
: "${TAG:?config/deploy/judge/values.yaml에서 image.tag를 찾지 못함}"
: "${CONTROL:?CONTROL=<control-IP> 필요}"; : "${WORKERS:?WORKERS=\"<worker-IP> ...\" 필요}"
SSH="ssh -i $HOME/.ssh/id_ed25519 -o StrictHostKeyChecking=accept-new"
$SSH "cloud@$CONTROL" 'mkdir -p ~/judge'
rsync -az --delete -e "$SSH" app/ "cloud@$CONTROL:judge/app/"
$SSH "cloud@$CONTROL" "cd ~/judge/app && \
  sudo docker build -q -t judge/go-judge:$TAG go-judge && \
  sudo docker build -q --build-arg APP_VERSION=$TAG -t judge/api:$TAG api && \
  sudo docker build -q --build-arg APP_VERSION=$TAG -t judge/worker:$TAG worker"
for w in $WORKERS; do
  echo "== 워커로 옮김"
  $SSH "cloud@$CONTROL" "sudo docker save judge/go-judge:$TAG judge/api:$TAG judge/worker:$TAG" \
    | $SSH "cloud@$w" 'sudo ctr -n k8s.io images import - >/dev/null && sudo ctr -n k8s.io images ls -q | grep judge/'
done
echo "TAG=$TAG"
