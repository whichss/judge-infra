# deploy

`judge/`: 앱 Helm 차트.

- judge-api: Deployment 2개 + HPA(CPU 70%, 2~4) + PDB + NodePort 30080 + ServiceMonitor
- judge-worker: worker + go-judge 사이드카(privileged, 127.0.0.1만), KEDA ScaledObject(redis-streams lag, 1~6), PodMonitor
- NetworkPolicy: 앱 egress는 Valkey·DB·DNS만, 워커 ingress는 모니터링만, Valkey ingress는 앱·KEDA만

```bash
helm upgrade --install judge config/deploy/judge -n judge --reset-values
```

이미지 태그는 `values.yaml`의 `image.tag`(커밋 해시)로 바꾼다. `--reset-values`가 없으면 helm이 이전 배포의 `--set` 값을 다시 써서 새 태그가 반영되지 않는다.
