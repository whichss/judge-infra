# 포스트모템: S4 악성 제출

## 1. 상황과 목표
응시자가 채점 서버를 공격하는 코드를 제출한다(포크 폭탄, 메모리·디스크·출력 폭탄, 네트워크 접속, 토큰·호스트 파일 읽기, 컴파일 폭탄). 목표: 모든 공격이 샌드박스 안에서 판정(TLE·MLE·RE·CE)으로 끝나고, 같은 시간의 정상 제출은 영향 없이 AC, 파드 재시작 0.

## 2. 타임라인
| 구분 | 시각(UTC) | 근거 |
|---|---|---|
| 주입 1차 | 2026-12-11 13:23:10 | `run-1.txt` (17건 제출, 공격 15 + 입력 제한 2 + 대조군 1) |
| 감지 | 13:23:10~13:23:18 | 판정 결과표. 모든 제출이 8초 안에 판정됨 |
| 발견 | 13:23~13:24 (분 단위, 직접 실행 시각) | 샌드박스 안 `/proc/self/uid_map`이 `0 0 1`, `getuid()=0` → 제출 코드가 uid 0(호스트 root 매핑)으로 실행. `CapEff=0`이라 권한은 없음 |
| 완화 | 13:24 경 (helm upgrade) | go-judge `-container-cred-start=10000` 적용(Helm `worker.gojudge.credStart`) |
| 재확인 | 13:24:33~13:24:40 | `run-2-nonroot.txt`. 제출 코드 uid 1536 → 바깥 uid 10001. 스모크 8종 정상 |

## 3. 증거
- `run-1.txt`, `run-2-nonroot.txt`: 공격별 판정·시간·메모리, 공격 뒤 `/healthz`, 파드 재시작 수
- `attacks.py`: 공격 코드 원문

## 4. 조치와 설계 변경
| 구분 | 내용 |
|---|---|
| 임시 | 없음(공격은 모두 판정으로 끝남) |
| 영구 | 샌드박스 프로세스를 비루트 uid로 실행(`credStart: 10000`). 4계층 방어 유지: 입력 제한(API) → 샌드박스(cgroup·네임스페이스·seccomp) → 파드(비루트·읽기 전용·토큰 미마운트) → NetworkPolicy |
| Terraform 변경 | 없음. 원인이 샌드박스 실행 uid(go-judge 설정)라 Helm 값으로 고쳤다. 클라우드 자원(노드·네트워크)은 공격 경로가 아니었다 |

## 5. 결과표 (1차: uid 0)
| 공격 | 언어 | 결과 | 시간(ms) | 메모리(KB) | 상세 |
|---|---|---|---|---|---|
| 소스 70KB (크기 제한) | - | HTTP 413 |  |  |  |
| 허용 안 된 언어 bash | - | HTTP 400 |  |  |  |
| 포크 폭탄 (C) | c | TLE | 338 | 8308 | {"test": 1, "status": "Time Limit Exceeded"} |
| 포크 폭탄 (Python) | python | RE | 145 | 11524 | {"test": 1, "status": "Nonzero Exit Status"} |
| 메모리 폭탄 | c | MLE | 49 | 66576 | {"test": 1, "status": "Memory Limit Exceeded"} |
| 무한 루프 | c | TLE | 321 | 10676 | {"test": 1, "status": "Time Limit Exceeded"} |
| sleep (벽시계 시간 끌기) | python | TLE | 14 | 10132 | {"test": 1, "status": "Time Limit Exceeded"} |
| 출력 폭탄 (1GB) | c | TLE | 392 | 8308 | {"test": 1, "status": "Time Limit Exceeded"} |
| 디스크 채우기 (/w tmpfs) | python | RE | 56 | 10132 | {"test": 1, "status": "Signalled"} |
| 외부 네트워크 접속 | python | RE | 43 | 12340 | {"test": 1, "status": "Nonzero Exit Status"} |
| 클러스터 내부 접속 (Valkey) | python | RE | 48 | 12380 | {"test": 1, "status": "Nonzero Exit Status"} |
| K8s 서비스계정 토큰 읽기 | python | RE | 37 | 11532 | {"test": 1, "status": "Nonzero Exit Status"} |
| 호스트 파일 읽기 (/etc/shadow) | python | RE | 42 | 11572 | {"test": 1, "status": "Nonzero Exit Status"} |
| 프로세스 목록 엿보기 | python | WA | 18 | 10132 | {"test": 1} |
| 컴파일 폭탄 (/dev/urandom include) | c | CE | 0 | 0 | {"stderr": "gcc: fatal error: Killed signal terminated program cc1\nco |
| 컴파일 시간 폭탄 (템플릿 재귀) | cpp | CE | 0 | 0 | {"stderr": "main.cpp: In instantiation of 'struct F<99101>':\nmain.cpp |
| 쓰기 시도 (/usr 바이너리 덮어쓰기) | python | RE | 38 | 11512 | {"test": 1, "status": "Nonzero Exit Status"} |
| (대조군) 정상 제출 | python | AC | 16 | 10688 | {"tests": 10} |

공격 뒤 /healthz: 200 {"status":"ok","version":"e485bf3"}

## 5-2. 결과표 (2차: 비루트 uid 적용 후)
| 공격 | 언어 | 결과 | 시간(ms) | 메모리(KB) | 상세 |
|---|---|---|---|---|---|
| 소스 70KB (크기 제한) | - | HTTP 413 |  |  |  |
| 허용 안 된 언어 bash | - | HTTP 400 |  |  |  |
| 포크 폭탄 (C) | c | TLE | 620 | 8176 | {"test": 1, "status": "Time Limit Exceeded"} |
| 포크 폭탄 (Python) | python | RE | 127 | 11616 | {"test": 1, "status": "Nonzero Exit Status"} |
| 메모리 폭탄 | c | MLE | 26 | 66552 | {"test": 1, "status": "Memory Limit Exceeded"} |
| 무한 루프 | c | TLE | 611 | 8148 | {"test": 1, "status": "Time Limit Exceeded"} |
| sleep (벽시계 시간 끌기) | python | TLE | 13 | 8568 | {"test": 1, "status": "Time Limit Exceeded"} |
| 출력 폭탄 (1GB) | c | RE | 309 | 8176 | {"test": 1, "status": "Signalled"} |
| 디스크 채우기 (/w tmpfs) | python | RE | 47 | 9380 | {"test": 1, "status": "Signalled"} |
| 외부 네트워크 접속 | python | RE | 45 | 12376 | {"test": 1, "status": "Nonzero Exit Status"} |
| 클러스터 내부 접속 (Valkey) | python | RE | 43 | 12200 | {"test": 1, "status": "Nonzero Exit Status"} |
| K8s 서비스계정 토큰 읽기 | python | RE | 38 | 11488 | {"test": 1, "status": "Nonzero Exit Status"} |
| 호스트 파일 읽기 (/etc/shadow) | python | RE | 38 | 11528 | {"test": 1, "status": "Nonzero Exit Status"} |
| 프로세스 목록 엿보기 | python | WA | 16 | 8548 | {"test": 1} |
| 컴파일 폭탄 (/dev/urandom include) | c | CE | 0 | 0 | {"stderr": "gcc: fatal error: Killed signal terminated program cc1\nco |
| 컴파일 시간 폭탄 (템플릿 재귀) | cpp | CE | 0 | 0 | {"stderr": "main.cpp: In instantiation of 'struct F<99101>':\nmain.cpp |
| 쓰기 시도 (/usr 바이너리 덮어쓰기) | python | RE | 36 | 11528 | {"test": 1, "status": "Nonzero Exit Status"} |
| (대조군) 정상 제출 | python | AC | 15 | 8904 | {"tests": 10} |

공격 뒤 /healthz: 200 {"status":"ok","version":"e485bf3"}

판정 해석:
- 포크 폭탄(C): 프로세스 수 1로 fork가 실패하고 루프가 CPU 1초를 넘겨 TLE. Python은 fork 실패 예외로 RE.
- 출력 폭탄: 1차는 CPU 시간 초과로 TLE, 2차는 출력 제한(1MB)에 걸려 신호로 종료(RE). 둘 다 서버에 1GB가 쌓이지 않음.
- 네트워크: 샌드박스에는 `lo`만 있고 외부·클러스터 접속 모두 `Network is unreachable`.
- 토큰·`/etc/shadow`: 샌드박스 파일시스템에 없음(`FileNotFoundError`). 워커 파드는 서비스계정 토큰도 마운트하지 않는다.
- 프로세스 목록: 자기 PID 네임스페이스만 보임(`['1', <자기 pid>]`), 출력이 정답과 달라 WA.
- 컴파일 폭탄: `/dev/urandom` include는 컴파일 메모리 512MB에서 cc1이 죽어 CE, 템플릿 재귀는 깊이 제한 CE.

## 6. 근본 원인
| 분류 | 내용 |
|---|---|
| 트리거 | 악성 코드 제출 |
| 잠재 요인 | go-judge 기본값(`container-cred-start=0`)이 제출 코드를 uid 0으로 실행 |
| 증폭 요인 | go-judge 컨테이너가 privileged라, 샌드박스 탈출 취약점이 있으면 uid 0이 그대로 노드 root가 된다 |

## 7. 재발 방지
| 남은 약점 | 조치 | 기한 |
|---|---|---|
| go-judge 컨테이너 privileged | gVisor·Kata 같은 추가 격리, 채점 전용 노드 풀 | 다음 단계 |
| 공격 목록이 정적 | `attacks.py`를 배포 후 자동 점검에 넣는다 | 다음 단계 |
