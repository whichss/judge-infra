#!/usr/bin/env bash
# 커밋 직전에 gitleaks로 스테이징된 변경에서 시크릿을 찾는다. 찾으면 커밋을 막는다.
set -euo pipefail
command -v gitleaks >/dev/null || { echo "gitleaks 가 없다. 먼저 설치한다 (macOS: brew install gitleaks)"; exit 1; }
hook="$(git rev-parse --git-dir)/hooks/pre-commit"
cat > "$hook" <<'HOOK'
#!/usr/bin/env bash
gitleaks protect --staged --redact -v
HOOK
chmod +x "$hook"
echo "pre-commit 훅 설치: $hook"
