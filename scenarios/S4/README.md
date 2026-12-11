# S4: 악성 제출

- `attacks.py`: 공격 15종 + 입력 제한 2종 + 대조군. `python3 attacks.py http://<node-IP>:30080`
- `run-1.txt`: 1차(13:23 UTC), `run-2-nonroot.txt`: 비루트 uid 적용 후(13:24 UTC)
- `postmortem.md`: 포스트모템

결과: 공격 15종 모두 샌드박스 판정(TLE·MLE·RE·CE)으로 끝남, 대조군 AC, 파드 재시작 0. 개선 1건(샌드박스 uid 0 → 비루트).
