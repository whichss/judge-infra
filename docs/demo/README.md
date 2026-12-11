# 시연 영상 만들기

결과: `out/demo.mp4` (약 3분 50초, 1600×900). `out/`은 커밋하지 않는다.

1. 터미널 장면(VHS): 내 PC, VPN 연결 상태. 화면의 IP는 `env.sh`가 `<IP>`로 가린다.
```bash
export CONTROL=<control-IP>
```
```bash
cd docs/demo && for t in cluster smoke s4; do vhs $t.tape; done
```
2. 슬라이드(PNG): 수치는 저장소의 실측 결과와 같은 값이다.
```bash
python3 docs/demo/make_slides.py <출력 폴더> .
```
3. ffmpeg로 슬라이드와 터미널 장면을 이어 붙인다(순서는 `docs/demo-script.md`).

목소리 해설은 넣지 않았다. 발표자가 녹음해 덧붙인다.
