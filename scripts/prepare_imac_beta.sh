#!/usr/bin/env bash
# Read-only Counsel iMac preflight. No deployment, secret output or volume changes.
set -euo pipefail
cd "$(dirname "$0")/.."
fail() { printf '%s\n' "$*" >&2; exit 1; }
[[ "$(uname -s)" == Darwin ]] || fail "Run on the intended macOS host."
[[ $# == 0 ]] || fail "Preflight only; no apply mode."
command -v docker >/dev/null || fail "Docker CLI missing."
command -v python3 >/dev/null || fail "Python 3 missing."
fdesetup status | grep -q '^FileVault is On\.$' || fail "FileVault not confirmed enabled."
docker info >/dev/null 2>&1 || fail "Docker engine unavailable."
[[ -f .env ]] || fail "Missing .env; do not overwrite an existing deployment configuration."
python3 scripts/setup_production.py --validate
compose=(docker compose -p smartprobonocounsel -f docker-compose.prod.yml -f docker-compose.imac.yml)
"${compose[@]}" config --quiet
"${compose[@]}" config --format json | python3 -c '
import json, sys
c=json.load(sys.stdin)
s=c["services"]
p=s["caddy"]["ports"]
assert len(p)==1 and p[0]["host_ip"]=="127.0.0.1" and str(p[0]["published"])=="8080" and p[0]["target"]==80, "Unexpected proxy binding"
assert all(not v.get("ports") for k,v in s.items() if k!="caddy"), "Unexpected exposed service"
assert s["backend"]["image"]==s["frontend-build"]["image"]=="smartprobonocounsel:local", "Unexpected image"
assert s["backend"]["environment"]["DEBUG"]=="false", "Debug enabled"
assert s["backend"]["environment"]["DISK_ENCRYPTION_ACKNOWLEDGED"]=="true", "Encryption acknowledgement missing"
assert s["postgres"]["environment"].get("APP_DB_USER") and s["postgres"]["environment"].get("APP_DB_PASSWORD"), "Missing application DB role"
assert s["postgres"]["environment"]["APP_DB_USER"]!=s["postgres"]["environment"]["POSTGRES_USER"], "App DB role equals bootstrap role"
print("Compose configuration checks passed.")
'
if lsof -nP -iTCP:8080 -sTCP:LISTEN >/dev/null 2>&1; then
  fail "Port 8080 already in use; identify the owner before proceeding."
fi
printf '%s\n' "Existing Docker volumes (names only):"
docker volume ls --format '{{.Name}}'
printf '%s\n' "Existing Docker networks:"
docker network ls --format '{{.Name}}'
printf '%s\n' "Preflight passed. Manually verify Docker engine storage encryption, network overlap, existing volume ownership, and tunnel hostname before deployment."
