"""Prometheus 시계열로 증거 그래프(PNG)를 그린다. 출력에 IP가 들어가지 않는다.
사용: PROM=http://<node-IP>:30090 python3 scripts/prom-chart.py <시작 UTC> <끝 UTC> <out.png> "<제목>" [표시할 시각=라벨 ...]
예:   ... 2026-12-11T12:17:00Z 2026-12-11T12:30:00Z evidence/load/ramp.png "램프 부하" 12:18:30=평균 12:22:00=피크 12:25:30=초과
"""
import datetime as dt
import json
import os
import sys
import urllib.parse
import urllib.request

import matplotlib
matplotlib.use("Agg")
import matplotlib.dates as mdates
import matplotlib.pyplot as plt

plt.rcParams["font.family"] = "Apple SD Gothic Neo"
plt.rcParams["axes.unicode_minus"] = False
PROM = os.environ["PROM"].rstrip("/")
start, end, out, title = sys.argv[1:5]
marks = [m.split("=", 1) for m in sys.argv[5:]]


def q(expr):
    url = f"{PROM}/api/v1/query_range?" + urllib.parse.urlencode({"query": expr, "start": start, "end": end, "step": "10s"})
    res = json.load(urllib.request.urlopen(url, timeout=30))["data"]["result"]
    out_ = []
    for r in res:
        xs = [dt.datetime.fromtimestamp(float(t), dt.timezone.utc) for t, _ in r["values"]]
        ys = [float(v) if v not in ("NaN", "+Inf") else float("nan") for _, v in r["values"]]
        # 수집이 끊긴 구간(노드 정지 등)은 선을 잇지 않는다
        gx, gy = [], []
        for i, (x, y) in enumerate(zip(xs, ys)):
            if i and (x - xs[i - 1]).total_seconds() > 30:
                gx.append(xs[i - 1] + dt.timedelta(seconds=10)); gy.append(float("nan"))
            gx.append(x); gy.append(y)
        out_.append((r["metric"], gx, gy))
    return out_


PANELS = [
    ("판정 완료 (건/초)", [("sum(rate(judge_verdicts_total[1m]))", "판정")], None),
    ("채점 완료 시간 (초)", [("histogram_quantile(0.95, sum by (le)(rate(judge_e2e_seconds_bucket[1m])))", "p95"),
                        ("histogram_quantile(0.5, sum by (le)(rate(judge_e2e_seconds_bucket[1m])))", "p50")], 10),
    ("큐 대기 (lag) · 처리 중 (pending)", [('max(redis_stream_group_lag{stream="judge:submissions"})', "lag"),
                                       ('max(redis_stream_group_messages_pending{stream="judge:submissions"})', "pending")], None),
    ("준비된 파드 수", [('kube_deployment_status_replicas_ready{namespace="judge",deployment="judge-worker"}', "judge-worker"),
                   ('kube_deployment_status_replicas_ready{namespace="judge",deployment="judge-api"}', "judge-api")], None),
    ("노드 CPU 사용률 (%)", [('100 * (1 - avg by (nodename) (rate(node_cpu_seconds_total{mode="idle"}[1m]) * on(instance) group_left(nodename) node_uname_info))', "{nodename}")], None),
    ("노드 Ready (1=정상)", [('kube_node_status_condition{condition="Ready",status="true"}', "{node}")], None),
]

fig, axes = plt.subplots(3, 2, figsize=(16, 11), sharex=True)
for ax, (ptitle, exprs, slo) in zip(axes.flat, PANELS):
    for expr, label in exprs:
        for metric, xs, ys in q(expr):
            name = label.format(**{k: v.replace("judge-32243778-", "") for k, v in metric.items()}) if "{" in label else label
            ax.plot(xs, ys, label=name, linewidth=1.6)
    if slo:
        ax.axhline(slo, color="red", linestyle="--", linewidth=1, label=f"SLO {slo}s")
    for t, lab in marks:
        x = dt.datetime.fromisoformat(f"{start[:10]}T{t}+00:00")
        ax.axvline(x, color="gray", linestyle=":", linewidth=1)
        ax.text(x, ax.get_ylim()[1], f" {lab}", fontsize=9, va="top", color="dimgray")
    ax.set_title(ptitle)
    ax.grid(alpha=0.3)
    ax.legend(fontsize=8, loc="upper left")
    ax.xaxis.set_major_formatter(mdates.DateFormatter("%H:%M", tz=dt.timezone.utc))
fig.suptitle(f"{title}  ({start} ~ {end}, UTC)", fontsize=14)
fig.tight_layout()
os.makedirs(os.path.dirname(out) or ".", exist_ok=True)
fig.savefig(out, dpi=110)
print(out)
