# 시연 영상 대본 (약 6분)

녹화 원칙: 화면에 IP·키·계정 정보가 나오지 않게 한다. 터미널 장면은 `docs/demo/*.tape`(VHS)로 다시 찍을 수 있고, 명령은 `demo-cluster.sh`가 IP를 `<control-IP>`처럼 가려서 보여 준다.
Grafana 장면은 브라우저 자동화(Playwright)로 대시보드를 찍은 클립이다.

| # | 시간 | 장면 | 화면 | 말할 내용(자막) |
|---|---|---|---|---|
| 1 | 0:00–0:30 | 소개 | README 구성도 | 온라인 코딩 테스트 채점 서버. 1순위 성능·확장, 2순위 비용. Solid Cloud CKS 위에 Terraform으로 만들었다 |
| 2 | 0:30–1:10 | 인프라 | `terraform plan`(변경 없음), `kubectl get nodes` | 클러스터는 Terraform으로만 만든다. control 1 + worker 3, Kubernetes 1.32, cgroup v2 |
| 3 | 1:10–2:00 | 구성요소 | `kubectl get pods -n judge`, `helm list -A` | API 2개(HPA), 채점 워커(KEDA), go-judge 사이드카, Valkey 큐, PostgreSQL(CNPG), 모니터링은 컨트롤 노드 |
| 4 | 2:00–2:50 | 채점 동작 | `tests/smoke/smoke.sh` 결과 표 | C·C++·Python 정답, 오답, 컴파일 에러, 시간 초과, 메모리 초과, 런타임 에러가 모두 맞게 판정된다 |
| 5 | 2:50–3:50 | 부하·확장 | Grafana 대시보드(접수율, p95, 큐 lag, 워커 수) | 0.5→1.5→3건/초 램프. 큐가 쌓이면 KEDA가 워커를 늘리고, 접수 p95와 채점 p95가 SLO 안에 있다(수치는 README 표) |
| 6 | 3:50–4:50 | S1 장애 | `scenarios/S1` 타임라인, curl 로그, 유실 대조 SQL | 워커 VM 강제 정지. ACK 전 메시지는 30초 뒤 다른 워커가 회수, 멱등 재시도로 제출 유실 0건. 전후 비교 |
| 7 | 4:50–5:30 | S4 보안 | `scenarios/S4/result.md` 표 | 포크 폭탄·메모리 폭탄·네트워크 접속·토큰 읽기가 모두 샌드박스에서 막히고, 같은 시간의 정상 제출은 AC |
| 8 | 5:30–6:00 | 정리 | REPORT 목차, ai-log | 비용 모델, AI가 틀린 사례와 검증 방법, 한계와 다음 단계 |

## 다시 찍는 법

```bash
cd docs/demo
vhs cluster.tape
vhs smoke.tape
```

결과: `docs/demo/out/*.mp4`. 합친 영상은 `docs/demo/out/demo.mp4`.
