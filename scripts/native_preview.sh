#!/bin/bash
# Disposable local UI preview. Never use client data or real provider keys.
set -euo pipefail
umask 077
cd "$(dirname "$0")/.."
case "${1:-}" in
  --check|--run) ;;
  *) echo "Usage: bash scripts/native_preview.sh --check | --run" >&2; exit 2 ;;
esac
failed=0
problem() { echo "Missing or incompatible: $1" >&2; failed=1; }
for tool in git tar curl python3.11 node npm; do
  command -v "$tool" >/dev/null || problem "$tool"
done
git rev-parse --verify HEAD >/dev/null 2>&1 || problem 'Git checkout'
node -e 'const [major,minor]=process.versions.node.split(".").map(Number); process.exit(major===20 && minor>=19 || major===22 && minor>=12 || major>=24 ? 0 : 1)' || problem 'Node 20.19+, 22.12+ or 24+'
if command -v python3.11 >/dev/null; then
python3.11 -I - <<'PY' || problem 'Python 3.11 with venv, SQLite FTS5 and available local ports'
import socket, sqlite3, sys, venv
if sys.version_info[:2] != (3, 11):
    sys.exit("Expected Python 3.11")
sqlite3.connect(":memory:").execute("CREATE VIRTUAL TABLE probe USING fts5(body)")
for port in (3000, 8000, 8089):
    with socket.socket() as sock:
        try:
            sock.bind(("127.0.0.1", port))
        except OSError as exc:
            sys.exit(f"Port {port}: {exc}")
PY
fi
[[ "$failed" == 0 ]] || exit 1
echo "Prerequisites OK on $(uname -sm). Package installation and app startup still require --run."
[[ "$1" == --run ]] || exit 0

work=$(mktemp -d "${TMPDIR:-/tmp}/counsel-preview.XXXXXXXX")
pids=()
cleanup() {
  trap - EXIT INT TERM
  for pid in "${pids[@]:-}"; do
    if [[ -n "$pid" ]]; then kill "$pid" 2>/dev/null || true; fi
  done
  wait || true
  rm -rf -- "$work"
}
trap cleanup EXIT
trap 'exit 130' INT TERM
echo "Temporary preview of $(git rev-parse --short HEAD). Mock AI. Fictional data only. Ctrl+C erases preview."
git archive HEAD backend frontend scripts/mock_llm_server.py | tar -xf - -C "$work"
cd "$work"
for file in backend/.env frontend/.env frontend/.env.*; do
  case "$file" in *.example) continue ;; esac
  [[ ! -e "$file" ]] || { echo "Refusing bundled $file" >&2; exit 1; }
done
python3.11 -I -m venv venv
py="$work/venv/bin/python"
"$py" -m pip install --require-hashes -r backend/requirements.lock
(cd frontend && npm ci --no-audit --no-fund)
mkdir home
clean=(env -i "PATH=$PATH" "HOME=$work/home" "LANG=en_US.UTF-8")
ready() {
  local count
  for ((count=0; count<90; count++)); do
    kill -0 "$1" 2>/dev/null || { echo "Service exited on port $2" >&2; return 1; }
    if curl -q --noproxy '*' -fs --max-time 2 "http://127.0.0.1:$2$3" >/dev/null; then return; fi
    sleep 1
  done
  echo "Startup timed out on port $2" >&2
  return 1
}
"${clean[@]}" "$py" scripts/mock_llm_server.py --port 8089 &
pids+=("$!")
ready "$!" 8089 /health
cd backend
"${clean[@]}" DEBUG=true SECRET_KEY="$("$py" -c 'import secrets; print(secrets.token_hex(32))')" \
  ENCRYPTION_SALT="$("$py" -c 'import secrets; print(secrets.token_hex(24))')" \
  OPENAI_API_KEY=mock-key-for-the-mock-provider OPENAI_BASE_URL=http://127.0.0.1:8089/v1 \
  EMBEDDING_BASE_URL=http://127.0.0.1:8089/v1 EMBEDDING_MODEL=hash-768 EMBEDDING_DIMENSIONS=768 \
  VECTOR_DB=sqlite DATABASE_URL=sqlite+aiosqlite:///./preview.db \
  CORS_ORIGINS=http://127.0.0.1:3000 \
  "$py" -m uvicorn app.main:app --host 127.0.0.1 --port 8000 &
pids+=("$!")
ready "$!" 8000 /health
cd ../frontend
"${clean[@]}" node --dns-result-order=ipv4first node_modules/vite/bin/vite.js --host 127.0.0.1 --strictPort --port 3000 &
pids+=("$!")
ready "$!" 3000 /
echo "Open http://127.0.0.1:3000 in a private window. Use fictional data only."
while sleep 2; do
  for pid in "${pids[@]}"; do kill -0 "$pid" || exit 1; done
done
