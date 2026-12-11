#!/usr/bin/env bash
# 컨트롤 노드에서 실행: ./run.sh ramp  → ../results/<profile>-<시각>.json, 요약 출력
set -euo pipefail
cd "$(dirname "$0")"
PROFILE="${1:-smoke}"; export PROFILE
TS=$(date -u +%Y%m%dT%H%M%SZ)
kubectl create namespace judge-load --dry-run=client -o yaml | kubectl apply -f - >/dev/null
kubectl -n judge-load create configmap k6-script --from-file=judge.js --dry-run=client -o yaml | kubectl apply -f - >/dev/null
kubectl -n judge-load delete job "k6-$PROFILE" --ignore-not-found >/dev/null
sed "s/\${PROFILE}/$PROFILE/g" job.yaml | kubectl apply -f - >/dev/null
echo "start $TS profile=$PROFILE"
until [ -n "$(kubectl -n judge-load get job "k6-$PROFILE" -o jsonpath='{.status.completionTime}{.status.failed}')" ]; do sleep 10; done
mkdir -p ../results
kubectl -n judge-load logs "job/k6-$PROFILE" | sed -n '/===K6_SUMMARY_JSON===/,/===END===/p' | sed '1d;$d' > "../results/$PROFILE-$TS.json"
echo "end $(date -u +%Y%m%dT%H%M%SZ) -> results/$PROFILE-$TS.json"
