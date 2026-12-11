#!/usr/bin/env bash
# S1: 채점 노드(worker VM) 급정지. 내 PC(VPN 연결)에서 실행한다.
# 사용: CONTROL=<control-IP> VICTIM_VM=<VM 이름> ./run-s1.sh <label(before|after)>
# 흐름: k6 s1(1건/초, 10분) 시작 → 2분 뒤 VM 강제 정지(주입) → 6분 뒤 VM 시작(복구) → 결과 수집
set -euo pipefail
cd "$(dirname "$0")"
LABEL="${1:-run}"; OUT="$LABEL"; mkdir -p "$OUT"
SSH="ssh -i $HOME/.ssh/id_ed25519 cloud@$CONTROL"
CS="python3 -I ../../scripts/cs.py ../../terraform/10-cluster"
now() { date -u +%Y-%m-%dT%H:%M:%SZ; }
mark() { echo "$1,$(now),$2" | tee -a "$OUT/timeline.csv"; }
VM_ID=$($CS listVirtualMachines listall=true name="$VICTIM_VM" | python3 -c 'import json,sys;print(json.load(sys.stdin)["listvirtualmachinesresponse"]["virtualmachine"][0]["id"])')
NODE=$($CS listVirtualMachines listall=true name="$VICTIM_VM" | python3 -c 'import json,sys;print(json.load(sys.stdin)["listvirtualmachinesresponse"]["virtualmachine"][0]["name"])')
echo "event,utc,note" > "$OUT/timeline.csv"

# 1) 관찰 루프(컨트롤 노드): 1초마다 접수 API 준비 상태, 5초마다 노드·파드 상태
$SSH "rm -f ~/s1-*.log ~/s1-*.pid
setsid nohup bash -c 'while true; do echo \"\$(date -u +%H:%M:%S) \$(curl -s -o /dev/null -m 2 -w %{http_code} http://127.0.0.1:30080/readyz)\"; sleep 1; done' > ~/s1-curl.log 2>&1 < /dev/null & echo \$! > ~/s1-curl.pid
setsid nohup bash -c 'while true; do echo \"== \$(date -u +%H:%M:%S)\"; kubectl get node $NODE --no-headers; kubectl -n judge get pods -o wide --no-headers | grep -E \"judge-(worker|api)\"; sleep 5; done' > ~/s1-kubectl.log 2>&1 < /dev/null & echo \$! > ~/s1-kubectl.pid"

# 2) 부하 시작
# k6는 클러스터 Job이라 원격 셸이 기다릴 필요가 없다. Job만 만들고 바로 돌아온다.
$SSH "cd ~/judge/tests/load && kubectl -n judge-load create configmap k6-script --from-file=judge.js --dry-run=client -o yaml | kubectl apply -f - >/dev/null && kubectl -n judge-load delete job k6-s1 --ignore-not-found >/dev/null && sed 's/\${PROFILE}/s1/g' job.yaml | kubectl apply -f - >/dev/null"
mark start "k6 s1 시작(1건/초)"
sleep 120

# 3) 주입: VM 강제 정지(전원 차단과 같음)
mark inject "stopVirtualMachine forced=true $NODE"
$CS stopVirtualMachine id="$VM_ID" forced=true >/dev/null
sleep 240

# 4) 복구: VM 다시 켜기
mark restore_start "startVirtualMachine $NODE"
$CS startVirtualMachine id="$VM_ID" >/dev/null
until $SSH "kubectl get node $NODE --no-headers" | grep -q ' Ready'; do sleep 5; done
mark node_ready "노드 Ready"

# 5) k6 끝날 때까지 기다리고 수집
until [ -n "$($SSH "kubectl -n judge-load get job k6-s1 -o jsonpath='{.status.completionTime}{.status.failed}'")" ]; do sleep 10; done
mark k6_end "k6 종료"
$SSH 'kill -- -$(cat ~/s1-curl.pid) -$(cat ~/s1-kubectl.pid) 2>/dev/null; kill $(cat ~/s1-curl.pid ~/s1-kubectl.pid) 2>/dev/null; true'
$SSH 'cat ~/s1-curl.log' > "$OUT/curl.log"
$SSH 'cat ~/s1-kubectl.log' > "$OUT/kubectl.log"
$SSH "kubectl -n judge-load logs job/k6-s1" | sed -n '/===K6_SUMMARY_JSON===/,/===END===/p' | sed '1d;$d' > "$OUT/k6-summary.json"
# 6) 유실 대조: 이 시간대에 접수된 제출 수와 판정 완료 수
START=$(sed -n 2p "$OUT/timeline.csv" | cut -d, -f2)
$SSH "kubectl -n judge exec judge-db-1 -c postgres -- psql -U postgres -d judge -At -F, -c \"SELECT count(*) AS accepted, count(*) FILTER (WHERE status='DONE') AS done, count(*) FILTER (WHERE status<>'DONE') AS not_done, count(*) FILTER (WHERE attempts>1) AS retried FROM submissions WHERE created_at >= '$START'\"" > "$OUT/loss-check.csv"
echo "accepted,done,not_done,retried"; cat "$OUT/loss-check.csv"
