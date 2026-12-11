# S1: 채점 노드(worker VM) 정지

- 실행: `CONTROL=<control-IP> VICTIM_VM=<VM 이름> ./run-s1.sh <before|after>` (내 PC, VPN 연결)
- `before/`: 개선 전, `after-1/`: 개선 후 1차, `after/`: 개선 후(최종)
- `postmortem.md`: 포스트모템(타임라인·전후 수치)
- 그래프: `evidence/S1/*.png`

결과: 세 번 모두 제출 유실 0건. 용량 복구 5분 19초 → 1분 32초. 접수 중단 약 50초(SLO 60초 이내).
