# 녹화용 셸 설정. kubectl·helm은 컨트롤 노드에서 실행하고, 출력의 IP를 가린다.
# 사용 전: export CONTROL=<control-IP>  (값은 화면에 나오지 않는다)
mask() { sed -E 's/([0-9]{1,3}\.){3}[0-9]{1,3}/<IP>/g'; }
on_control() { ssh -q -i "$HOME/.ssh/id_ed25519" "cloud@$CONTROL" "$@" 2>&1 | mask; }
kubectl() { on_control kubectl "$@"; }
helm() { on_control helm "$@"; }
smoke() { on_control "cd ~/judge && API=http://127.0.0.1:30080 WAIT=15 ./tests/smoke/smoke.sh"; }
export PS1='$ '
s4() { on_control "cd ~/judge/scenarios/S4 && python3 attacks.py http://127.0.0.1:30080 | sed 's/ | / |/g'"; }
