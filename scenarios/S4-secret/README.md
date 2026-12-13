# S4-2 시크릿 유출 의심 (가짜 키, 임시 저장소)

S4 카드의 "비정상 외부 통신과 시크릿 유출 의심" 중 시크릿 유출을 재현했다. 실제 키 대신 무작위로 만든 가짜 키를 쓰고,
실제 저장소가 아니라 임시 복제본과 임시 원격(bare 저장소)에서 진행했다. 증거 파일의 키 값은 모두 `REDACTED`/`****`다.
외부 통신은 실제 클러스터에서 확인했다(`egress.txt`).

| 파일 | 내용 |
|---|---|
| `timeline.txt` | 분·초 단위 타임라인 |
| `commit1.log` | pre-commit 훅(gitleaks)이 커밋을 막은 출력 |
| `ci-scan1.log` | 훅을 건너뛴 커밋을 이력 검사(CI와 같은 `gitleaks git`)가 찾은 출력 |
| `ci-scan2.log`, `ci-scan3.log` | 이력 정리 뒤 로컬·원격 재검사 (0건) |
| `mock-audit.log` | 폐기·재발급 모의 로그 |
| `egress.txt` | 앱 파드에서 외부 연결 시도 결과 |
| `postmortem.md` | 포스트모템 |
