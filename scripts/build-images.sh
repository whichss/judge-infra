#!/usr/bin/env bash
# 컨트롤 노드에서 이미지 3개를 빌드하고, 워커 노드 containerd로 바로 옮긴다(레지스트리 없이).
# 사용: CONTROL=<control-IP> WORKERS="<worker-IP> ..." ./scripts/build-images.sh [태그]
# 태그 기본값은 현재 커밋 해시. latest는 쓰지 않는다.
set -euo pipefail
cd "$(dirname "$0")/.."
TAG="${1:-$(git rev-parse --short HEAD)}"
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
