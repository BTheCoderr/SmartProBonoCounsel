#!/usr/bin/env bash
# Development-preview installer. No system package installation or CA trust changes.
set -euo pipefail
cd "$(dirname "$0")"
project=smartprobonocounsel-quickstart
fail() { printf 'ERROR: %s\n' "$*" >&2; exit 1; }
usage() {
  cat <<'HELP'
Counsel Community Edition developer preview (fresh installation only)
  ./install.sh --check
  ./install.sh --install --confirm-encrypted-storage
Requires local Docker Engine + Compose >= 2.24.4, Git and Python 3.9+.
The install starts a loopback-only HTTPS stack at https://localhost:8443.
Confirm the Docker VM/volume storage is encrypted before installing; the script
cannot certify encryption itself. No provider keys or CA trust changes are made.
HELP
}
case "${1:---help}" in
  --help|-h) [[ $# -le 1 ]] || fail 'Unexpected arguments'; usage; exit 0 ;;
  --check) [[ $# -eq 1 ]] || fail 'Unexpected arguments' ;;
  --install) [[ $# -eq 2 && "$2" == --confirm-encrypted-storage ]] || fail 'Explicit encrypted-storage confirmation required' ;;
  *) usage; exit 2 ;;
esac
case "$(uname -s)" in Darwin|Linux) ;; *) fail 'Use a supported macOS or Linux shell (Windows native is not yet tested)' ;; esac
for cmd in git python3 docker; do command -v "$cmd" >/dev/null || fail "$cmd is required"; done
python3 -c 'import sys; sys.exit(0 if sys.version_info >= (3,9) else 1)' || fail 'Python 3.9+ required'
[[ -z "${DOCKER_HOST:-}" && -z "${DOCKER_CONTEXT:-}" ]] || fail 'Unset Docker endpoint overrides and select a local context explicitly'
endpoint=$(docker context inspect --format '{{.Endpoints.docker.Host}}')
[[ "$endpoint" == unix://* ]] || fail 'Only a local Unix Docker socket is supported'
docker info >/dev/null || fail 'Docker engine not running'
version=$(docker compose version --short)
python3 - "$version" <<'PY'
import re, sys
m = re.match(r'v?(\d+)\.(\d+)\.(\d+)', sys.argv[1])
if not m or tuple(map(int, m.groups())) < (2, 24, 4):
    sys.exit('Docker Compose >= 2.24.4 required')
PY
[[ -z "$(git status --porcelain --untracked-files=no)" ]] || fail 'Use a clean checkout (tracked files have changes)'
COUNSEL_SOURCE_COMMIT=$(git rev-parse HEAD)
export COUNSEL_SOURCE_COMMIT
for var in COMPOSE_ENV_FILES COMPOSE_FILE COMPOSE_PROFILES COMPOSE_PROJECT_NAME; do
  [[ -z "${!var:-}" ]] || fail "Unset $var before installing"
done
[[ ! -e .env && ! -L .env ]] || fail 'Existing .env found; refusing to overwrite or reuse credentials. See docs/quickstart.md.'
git check-ignore -q .env || fail '.env is not ignored by Git'
for kind in container volume network; do
  if [[ "$kind" == container ]]; then
    names=$(docker container ls -a --format '{{.Names}}') || fail 'Cannot list containers'
  else
    names=$(docker "$kind" ls --format '{{.Name}}') || fail "Cannot list $kind resources"
  fi
  if printf '%s\n' "$names" | grep -Eq "^${project}[-_]"; then fail "Existing $project $kind resource; refusing to reuse it"; fi
done
network_ids=$(docker network ls -q)
if [[ -n "$network_ids" ]]; then
  # ID strings contain no whitespace apart from the separating newlines.
  # shellcheck disable=SC2086
  docker network inspect $network_ids --format '{{json .IPAM.Config}}' | python3 -c '
import ipaddress,json,sys
wanted=ipaddress.ip_network("172.29.0.0/24")
for line in sys.stdin:
    for item in json.loads(line) or []:
        if item.get("Subnet"):
            net=ipaddress.ip_network(item["Subnet"], strict=False)
            if net.version==4 and net.overlaps(wanted):
                sys.exit("Docker network overlaps quickstart subnet 172.29.0.0/24")'
fi
python3 - <<'PY'
import socket
with socket.socket() as s:
    try:
        s.bind(('127.0.0.1',8443))
    except OSError:
        raise SystemExit('Port 8443 is unavailable')
PY
printf 'Prerequisite checks passed. Commit: %s\n' "$COUNSEL_SOURCE_COMMIT"
if [[ "$1" == --check ]]; then exit 0; fi
python3 scripts/setup_production.py --create-env --domain localhost --disk-encrypted
printf '\nALLOW_REGISTRATION=false\n' >> .env
python3 scripts/setup_production.py --validate
# Shell variables take precedence over .env during Compose interpolation. Reject
# any collisions rather than accidentally importing credentials from elsewhere.
python3 - <<'PYENV'
import os, pathlib, sys
keys={line.split('=',1)[0].strip() for line in pathlib.Path('.env').read_text().splitlines() if '=' in line and not line.lstrip().startswith('#')}
if keys.intersection(os.environ):
    sys.exit('Generated configuration overlaps variables in the current shell; no services started. Keep .env and see recovery instructions.')
PYENV
compose=(docker compose -p "$project" -f docker-compose.prod.yml -f docker-compose.quickstart.yml)
"${compose[@]}" config --format json | python3 -c '
import json,sys
c=json.load(sys.stdin); s=c["services"]; p=s["caddy"]["ports"]
assert len(p)==1 and p[0]["host_ip"]=="127.0.0.1" and str(p[0]["published"])=="8443" and p[0]["target"]==443
assert all(not v.get("ports") for k,v in s.items() if k!="caddy")
assert s["backend"]["image"]==s["frontend-build"]["image"]=="smartprobonocounsel:quickstart"
e=s["backend"]["environment"]
assert e["DEBUG"]=="false" and e["DISK_ENCRYPTION_ACKNOWLEDGED"]=="true" and e["ALLOW_REGISTRATION"]=="false"
assert e["FRONTEND_URL"]==e["CORS_ORIGINS"]=="https://localhost:8443"
assert not any(e.get(k) for k in ("OPENAI_API_KEY","ANTHROPIC_API_KEY","VOYAGE_API_KEY","COHERE_API_KEY","GEMINI_API_KEY"))
print("Private HTTPS Compose checks passed.")'
"${compose[@]}" up -d --build
"${compose[@]}" ps -a
printf '\nStartup requested. Follow docs/quickstart.md to verify health and trust the local CA before signing in. Do not use real client data during this preview.\n'
