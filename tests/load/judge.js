// 채점 서버 부하 테스트. 제출은 도착률(건/분, k6 target은 정수)로 넣고, 제출마다 결과를 1초 간격으로 폴링한다(응시자 행동).
// PROFILE=ramp : 평균 0.5/s 3분 → 피크 1.5/s 3분 → 초과 3/s 2분 → 0
// PROFILE=spike: 0.5/s → 6/s 1분 → 0.5/s      PROFILE=smoke: 0.2/s 1분
import http from 'k6/http';
import { check, sleep } from 'k6';
import { Trend, Counter, Rate } from 'k6/metrics';
import { uuidv4 } from 'https://jslib.k6.io/k6-utils/1.4.0/index.js';

const API = __ENV.API || 'http://judge-api.judge.svc';
const PROFILE = __ENV.PROFILE || 'ramp';

const e2e = new Trend('judge_e2e_ms', true);
const lost = new Counter('judge_not_finished');
const verdictOk = new Rate('judge_expected_verdict');
const retries = new Counter('submit_retries');
const submitFailed = new Counter('submit_gave_up');

const PROFILES = {
  smoke: [{ target: 12, duration: '1m' }],
  ramp: [
    { target: 30, duration: '30s' }, { target: 30, duration: '3m' },
    { target: 90, duration: '30s' }, { target: 90, duration: '3m' },
    { target: 180, duration: '30s' }, { target: 180, duration: '2m' },
    { target: 0, duration: '30s' },
  ],
  spike: [
    { target: 30, duration: '1m' }, { target: 360, duration: '10s' }, { target: 360, duration: '1m' },
    { target: 30, duration: '10s' }, { target: 30, duration: '2m' },
  ],
  s1: [{ target: 60, duration: '30s' }, { target: 60, duration: '9m' }, { target: 0, duration: '30s' }],
};

export const options = {
  scenarios: {
    submit: {
      executor: 'ramping-arrival-rate', startRate: 0, timeUnit: '1m',
      preAllocatedVUs: 50, maxVUs: 400, stages: PROFILES[PROFILE],
    },
  },
  thresholds: {
    'http_req_duration{name:submit}': ['p(95)<200'],
    'http_req_failed{name:submit}': ['rate<0.001'],
    submit_gave_up: ['count==0'],
    judge_e2e_ms: ['p(95)<30000'],
    judge_not_finished: ['count==0'],
  },
  summaryTrendStats: ['avg', 'med', 'p(90)', 'p(95)', 'p(99)', 'max'],
};

const C_AC = `#include <bits/stdc++.h>
int main(){std::ios::sync_with_stdio(0);std::cin.tie(0);long long n,s=0,x;std::cin>>n;while(n--){std::cin>>x;s+=x;}std::cout<<s<<"\\n";}`;
const PRIME_C = `#include <stdio.h>
#include <stdlib.h>
int main(){int n;scanf("%d",&n);if(n<2){puts("0");return 0;}char*s=calloc(n+1,1);int c=0;for(long i=2;i<=n;i++){if(!s[i]){c++;for(long j=i*i;j<=n;j+=i)s[j]=1;}}printf("%d\\n",c);}`;
const PY_AC = 'a,b=map(int,input().split());print(a+b)';
const PY_WA = 'a,b=map(int,input().split());print(a*b)';
const PY_TLE = 'n=int(input());print(sum(all(i%j for j in range(2,i)) for i in range(2,n+1)))';

// 실제 시험 제출 분포를 흉내 낸 혼합(가정): 정답 위주, 오답·시간초과 일부
const MIX = [
  { w: 35, problem_id: '2', language: 'cpp', source: C_AC, expect: 'AC' },
  { w: 25, problem_id: '3', language: 'c', source: PRIME_C, expect: 'AC' },
  { w: 25, problem_id: '1', language: 'python', source: PY_AC, expect: 'AC' },
  { w: 10, problem_id: '1', language: 'python', source: PY_WA, expect: 'WA' },
  { w: 5, problem_id: '3', language: 'python', source: PY_TLE, expect: 'TLE' },
];
const TOTAL = MIX.reduce((a, m) => a + m.w, 0);
function pick() {
  let r = Math.random() * TOTAL;
  for (const m of MIX) { if ((r -= m.w) < 0) return m; }
  return MIX[0];
}

export default function () {
  const m = pick();
  const t0 = Date.now();
  // 브라우저 클라이언트처럼 id를 직접 만들고, 실패하면 같은 id로 다시 보낸다(멱등 재시도).
  // 대기 1·2·4·8·16·32초(지수 백오프): 노드 장애 감지(약 50초) 동안 버틴다. S1 개선 후 1차에서 5회·고정 1초로는 1건이 포기했다.
  const id = uuidv4();
  const body = JSON.stringify({ id, problem_id: m.problem_id, language: m.language, source: m.source });
  let res;
  const BACKOFF = [1, 2, 4, 8, 16, 32];
  for (let a = 0; a <= BACKOFF.length; a++) {
    res = http.post(`${API}/submissions`, body,
      { headers: { 'Content-Type': 'application/json' }, tags: { name: 'submit', attempt: String(a) }, timeout: '3s' });
    if (res.status === 202) break;
    if (a === BACKOFF.length) break;
    retries.add(1);
    sleep(BACKOFF[a]);
  }
  if (!check(res, { 'submit 202': (r) => r.status === 202 })) { submitFailed.add(1); return; }
  for (let i = 0; i < 180; i++) {          // 최대 3분 폴링
    sleep(1);
    const g = http.get(`${API}/submissions/${id}`, { tags: { name: 'poll' }, timeout: '3s' });
    if (g.status === 200 && g.json('status') === 'DONE') {
      e2e.add(Date.now() - t0);
      verdictOk.add(g.json('verdict') === m.expect);
      return;
    }
  }
  lost.add(1);
}

export function handleSummary(data) {
  return { stdout: '\n===K6_SUMMARY_JSON===\n' + JSON.stringify(data) + '\n===END===\n' };
}
