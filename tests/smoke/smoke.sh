#!/usr/bin/env bash
# 판정 종류별 제출을 하나씩 넣고 결과를 표로 찍는다. 사용: API=http://<node-IP>:30080 ./smoke.sh
set -euo pipefail
API="${API:-http://127.0.0.1:30080}"
submit() { # 이름 문제 언어 소스
  local body; body=$(python3 -c 'import json,sys;print(json.dumps({"problem_id":sys.argv[1],"language":sys.argv[2],"source":sys.argv[3]}))' "$2" "$3" "$4")
  local id; id=$(curl -sf -X POST "$API/submissions" -H 'Content-Type: application/json' -d "$body" | python3 -c 'import json,sys;print(json.load(sys.stdin)["id"])')
  echo "$1 $id"
}
declare -a JOBS
JOBS+=("$(submit AC_c 1 c '#include <stdio.h>
int main(){long long a,b;scanf("%lld %lld",&a,&b);printf("%lld\n",a+b);}')")
JOBS+=("$(submit AC_cpp 2 cpp '#include <bits/stdc++.h>
int main(){std::ios::sync_with_stdio(0);std::cin.tie(0);long long n,s=0,x;std::cin>>n;while(n--){std::cin>>x;s+=x;}std::cout<<s<<"\n";}')")
JOBS+=("$(submit AC_py 1 python 'a,b=map(int,input().split());print(a+b)')")
JOBS+=("$(submit WA_c 1 c '#include <stdio.h>
int main(){int a,b;scanf("%d %d",&a,&b);printf("%d\n",a-b);}')")
JOBS+=("$(submit CE_c 1 c 'int main( { return 0; }')")
JOBS+=("$(submit TLE_py 3 python 'n=int(input());print(sum(all(i%j for j in range(2,i)) for i in range(2,n+1)))')")
JOBS+=("$(submit MLE_c 1 c '#include <stdlib.h>
#include <string.h>
int main(){for(;;){char*p=malloc(1<<20);memset(p,1,1<<20);}}')")
JOBS+=("$(submit RE_py 1 python 'raise SystemExit(3)')")
sleep "${WAIT:-20}"
printf "%-8s %-8s %-7s %-6s %s\n" CASE STATUS VERDICT ms detail
for j in "${JOBS[@]}"; do
  set -- $j
  curl -sf "$API/submissions/$2" | python3 -c 'import json,sys;d=json.load(sys.stdin);print("%-8s %-8s %-7s %-6s %s"%(sys.argv[1],d["status"],d.get("verdict"),d.get("time_ms"),json.dumps(d.get("detail"),ensure_ascii=False)[:60]))' "$1"
done
