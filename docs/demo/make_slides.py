"""시연 영상용 한국어 슬라이드(PNG)를 만든다. 수치는 저장소의 실측 결과 파일과 같은 값이다."""
import sys
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.image as mpimg

plt.rcParams["font.family"] = "Apple SD Gothic Neo"
OUT = sys.argv[1]
BG, FG, ACC, SUB = "#1e1e2e", "#cdd6f4", "#89b4fa", "#a6adc8"


def slide(name, title, lines=(), image=None, size=26):
    fig = plt.figure(figsize=(16, 9), dpi=100, facecolor=BG)
    fig.text(0.05, 0.95 if image else 0.9, title, fontsize=34 if image else 40, color=ACC, weight="bold", va="top")
    if image:
        ax = fig.add_axes([0.04, 0.01, 0.92, 0.80]); ax.imshow(mpimg.imread(image)); ax.axis("off")
        y = 0.87
        for l in lines:
            fig.text(0.05, y, l, fontsize=20, color=SUB, va="top"); y -= 0.04
    else:
        y = 0.76
        for l in lines:
            indent = l.startswith("  ")
            fig.text(0.08 if indent else 0.05, y, l.strip(), fontsize=size - (4 if indent else 0),
                     color=SUB if indent else FG, va="top")
            y -= 0.075 if not indent else 0.06
    fig.savefig(f"{OUT}/{name}.png", facecolor=BG); plt.close(fig)


slide("s00", "온라인 코딩 테스트 채점 서버", [
    "인프라 설계 및 구축 최종 과제 시연",
    "  Solid Cloud(CloudStack) · Terraform · Kubernetes(CKS) · go-judge",
    "  1순위 성능·확장: 마감 직전 몰림에도 제출을 잃지 않고 제때 채점",
    "  2순위 비용 효율: 안 쓸 때 줄이고, 같은 vCPU로 더 많이 채점"])
slide("s01", "구성: 3계층", [
    "표현: 응시자 / k6 → NodePort 30080",
    "애플리케이션: judge-api (HPA 2~6)  →  큐  →  judge-worker + go-judge 샌드박스 (KEDA 1~6)",
    "  접수와 채점을 Valkey Stream 큐로 분리 → 접수는 빠르게, 채점은 큐 길이만큼 확장",
    "데이터: PostgreSQL 17 (CloudNativePG) · Valkey (큐·결과 캐시) · 5분 백업",
    "자원: Medium 4대 = control 1 + worker 3 = 8 vCPU / 16GiB (한도 전부)",
    "  모니터링·운영자는 컨트롤 노드, 워커 3대는 채점·API·데이터"], size=24)
slide("s02", "1. 인프라와 구성요소", ["Terraform으로만 만든 클러스터, 노드 4대, 파드 배치, 자동 확장 설정을 확인한다"])
slide("s03", "2. 채점 동작", ["판정 종류별로 한 번씩 제출한다", "  C·C++·Python 정답(AC), 오답(WA), 컴파일 에러(CE), 시간 초과(TLE), 메모리 초과(MLE), 런타임 에러(RE)"])
slide("s04", "3. 부하 테스트 (k6, 클러스터 안 Job)", ["0.5 → 1.5 → 3건/초 램프, 869건 · 큐가 쌓이면 KEDA가 워커를 1 → 4로 늘림"],
      image=sys.argv[2] + "/evidence/load/ramp.png")
slide("s05", "부하 테스트 결과 (실측)", [
    "제출 869건 · 접수 실패 0건 · 미완료 0건 · 기대 판정 일치 869/869",
    "접수 API p95 24.4ms  (SLO 200ms)",
    "채점 완료 p95: 평균 2.16초 · 피크 3.66초 · 초과(3건/초) 1.99초  (SLO 10초 / 30초)",
    "제출 1건 채점 비용 0.95 CPU초 (가정 2 CPU초보다 작음)",
    "발견한 병목: 워커 축소 때 사이드카가 같이 죽어 2건이 33·41초",
    "  → go-judge를 네이티브 사이드카로 바꿔 해소 (이후 축소 중 재처리 0건)"], size=24)
slide("s06", "4. S1 장애: 채점 노드 VM 강제 정지 — 개선 전", ["파드가 죽은 노드에 5분간 묶임 (기본 축출 300초)"],
      image=sys.argv[2] + "/evidence/S1/before.png")
slide("s07", "S1 개선 후", ["축출 30초 + 멱등 재시도(지수 백오프) + 네이티브 사이드카"],
      image=sys.argv[2] + "/evidence/S1/after.png")
slide("s08", "S1 전후 비교 (실측, 제출 1건/초 × 10분)", [
    "제출 유실(접수됐는데 판정 안 됨): 0 / 569  →  0 / 569",
    "용량 복구(파드 재배치): 5분 19초 (VM 재시작 후)  →  1분 32초 (VM 꺼진 채)",
    "접수 정상화: 51초 → 52초  (노드 장애 감지 약 55초에 묶임, SLO 60초 이내)",
    "  클라이언트 재시도로 흡수: 1차 개선 때 1건 포기 → 백오프로 0건",
    "채점 완료 최대: 35.4초 → 18.1초"], size=24)
slide("s09", "5. S4 보안: 악성 제출 15종", ["포크·메모리·출력·디스크 폭탄, 네트워크 접속, 토큰·호스트 파일 읽기, 컴파일 폭탄을 정상 제출과 함께 넣는다"])
slide("s10", "S4 결과 · DB 복원", [
    "공격 15종 모두 샌드박스 판정(TLE·MLE·RE·CE), 대조군 AC, 파드 재시작 0",
    "  네트워크 없음, 토큰·/etc/shadow 없음, 프로세스는 자기 것만 보임",
    "발견: 제출 코드가 uid 0으로 실행 → 비루트(uid 10001)로 변경",
    "DB 복원 실측: RTO 31초 (목표 15분), RPO 최대 5분 (5분 백업)",
    "정적 분석: Trivy HIGH 9 → 4 (남은 것은 go-judge privileged, 수용·근거 기록), gitleaks 0"], size=24)
slide("s11", "정리", [
    "AI 활용: 코드·측정 자동화 초안은 AI, 우선순위·apply·검토는 사람",
    "  AI가 틀린 사례 11건을 ai-log.md에 기록 (지표 부풀림, 사이드카 종료 순서, S1 타이밍 등)",
    "  모든 수치는 k6 · Prometheus · DB 중 두 곳 이상으로 교차 확인",
    "한계와 다음 단계",
    "  DB·Valkey 단일 인스턴스(SPOF) → 증설 후 복제",
    "  go-judge privileged → gVisor 등 추가 격리",
    "저장소: README · docs/REPORT.md · scenarios/ · tests/results/"], size=24)
print("ok")
