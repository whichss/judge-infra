# deploy

`judge/`: 앱 Helm 차트.

- judge-api: Deployment 2개 + HPA(CPU 70%, 2~4) + PDB + NodePort 30080 + ServiceMonitor
- judge-worker: worker + go-judge 사이드카(privileged, 127.0.0.1만), KEDA ScaledObject(redis-streams lag, 1~6), PodMonitor
- NetworkPolicy: 앱 egress는 Valkey·DB·DNS만, 워커 ingress는 모니터링만, Valkey ingress는 앱·KEDA만

```bash
helm upgrade --install judge config/deploy/judge -n judge --set image.tag=<커밋 해시>
```
