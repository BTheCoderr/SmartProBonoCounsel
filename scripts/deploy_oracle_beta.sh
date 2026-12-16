#!/bin/bash
# Check, and on an ARM VM start, the zero-cost Counsel beta.
#
# This script does not create an Oracle account, attach a card, buy capacity,
# or change DNS. It will not start the stack on this development Mac.
#
#   ./scripts/deploy_oracle_beta.sh            # validate only
#   ./scripts/deploy_oracle_beta.sh --apply    # ARM VM only: build and start
#
# Before --apply, on the VM, copy deploy/counsel-beta.env.example to
# deploy/counsel-beta.env, fill it, and keep that file off git:
#   set -a; source deploy/counsel-beta.env; set +a
#   ./scripts/deploy_oracle_beta.sh --apply
#
# After the first boot, create the admin account once with
# REGISTRATION_BOOTSTRAP_TOKEN, enrol MFA, then invite practitioners from
# the admin user screen. Self-service registration is off. Do not add a
# provider API key. Do not point the SmartProBonoIP site at this VM.

set -euo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT"
COMPOSE_FILE="docker-compose.oracle.yml"
APPLY=0
if [ "${1:-}" = "--apply" ]; then
  APPLY=1
elif [ -n "${1:-}" ] && [ "${1:-}" != "--check" ]; then
  echo "Usage: $0 [--check|--apply]" >&2
  exit 2
fi

required() {
  local name="$1"
  if [ -z "${!name:-}" ]; then
    echo "Missing $name" >&2
    return 1
  fi
}

blank_provider() {
  local name="$1"
  if [ -n "${!name:-}" ]; then
    echo "$name must stay empty. This beta does not use a paid provider." >&2
    return 1
  fi
}

fail=0
for name in DOMAIN POSTGRES_PASSWORD APP_DB_USER APP_DB_PASSWORD REDIS_PASSWORD \
  SECRET_KEY ENCRYPTION_SALT AUDIT_HMAC_KEY REGISTRATION_BOOTSTRAP_TOKEN \
  BACKUP_ENCRYPTION_KEY; do
  required "$name" || fail=1
done
for name in OPENAI_API_KEY OPENAI_BASE_URL EMBEDDING_BASE_URL ANTHROPIC_API_KEY \
  GOOGLE_API_KEY VOYAGE_API_KEY COHERE_API_KEY PINECONE_API_KEY SENDGRID_API_KEY; do
  blank_provider "$name" || fail=1
done
if [ "${DISK_ENCRYPTION_ACKNOWLEDGED:-}" != "true" ]; then
  echo "DISK_ENCRYPTION_ACKNOWLEDGED must be true after the VM disk is encrypted." >&2
  fail=1
fi
if [ "${ALLOW_REGISTRATION:-false}" != "false" ]; then
  echo "ALLOW_REGISTRATION must stay false. Invite practitioners instead." >&2
  fail=1
fi
case "$(printf '%s' "${DOMAIN:-}" | tr '[:upper:]' '[:lower:]')" in
  localhost|127.0.0.1|smartprobonoip.*|*smartprobonoip*)
    echo "DOMAIN must be a new beta hostname, not localhost and not SmartProBonoIP." >&2
    fail=1
    ;;
esac
if [ "$fail" -ne 0 ]; then
  exit 1
fi

echo "Invitation-only beta: registration closed, provider keys empty."
echo "Compose file: $COMPOSE_FILE"
echo "Backup command, from this directory, with BACKUP_ENCRYPTION_KEY set outside .env:"
echo "  COMPOSE_FILE_PATH=$COMPOSE_FILE ./scripts/backup_database.sh"

if command -v docker >/dev/null 2>&1; then
  docker compose -f "$COMPOSE_FILE" config --quiet
  echo "Compose file parses. Containers were not started."
else
  echo "Docker is not on PATH. The file was not started."
fi

if [ "$APPLY" -ne 1 ]; then
  echo "Check only. On the ARM VM, rerun with --apply after DNS points at that VM."
  exit 0
fi

arch="$(uname -m)"
case "$arch" in
  aarch64|arm64) ;;
  *)
    echo "Refusing to start the stack on $arch. Build it on the ARM VM." >&2
    exit 2
    ;;
esac

docker compose -f "$COMPOSE_FILE" up -d --build
echo "Stack started. Confirm https://$DOMAIN/health after DNS and the certificate exist."
echo "Then create the first admin with the bootstrap token and invite practitioners."
echo "Schedule backups: COMPOSE_FILE_PATH=$COMPOSE_FILE ./scripts/backup_database.sh"
