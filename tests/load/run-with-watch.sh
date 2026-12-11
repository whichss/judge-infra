#!/usr/bin/env bash
# 부하 테스트를 돌리면서 5초마다 워커·API 파드 수와 큐 lag를 기록한다.
cd "$(dirname "$0")"
P="${1:-ramp}"
( while true; do
    echo "$(date -u +%H:%M:%S),$(kubectl -n judge get deploy judge-worker -o jsonpath={.status.readyReplicas}),$(kubectl -n judge get deploy judge-api -o jsonpath={.status.readyReplicas}),$(kubectl -n judge exec valkey-0 -- valkey-cli XINFO GROUPS judge:submissions 2>/dev/null | awk "/^lag\$/{getline;print}")"
    sleep 5
  done ) > "../results/$P-replicas.csv" &
W=$!
./run.sh "$P"
kill $W
