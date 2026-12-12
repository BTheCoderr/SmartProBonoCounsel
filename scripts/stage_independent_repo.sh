#!/usr/bin/env bash
# Counsel original migration utility. Apache-2.0; see LICENSE.
# Exports only a tracked tree to a known independent repository; never mirrors history.
set -euo pipefail
umask 077

usage() {
  cat <<'EOF'
Usage: scripts/stage_independent_repo.sh <reviewed-full-commit-sha> [--apply|--apply-public]
Default is a dry run. --apply requires a PRIVATE destination.
--apply-public allows the existing PUBLIC destination only after public-release
clearance. Both push only a signed-off initial snapshot. Actions remain disabled.
Requires git, gh, gitleaks, tar, and an authenticated owner GitHub CLI.
Use only after the snapshot is reviewed; this does not clear public release.
EOF
}
if [[ $# -lt 1 || $# -gt 2 ]]; then usage; exit 2; fi
ref="$1"
apply="${2:-}"
[[ "$ref" =~ ^[0-9a-f]{40}$ ]] || { echo "Provide an exact 40-character reviewed commit SHA." >&2; exit 2; }
[[ -z "$apply" || "$apply" == "--apply" || "$apply" == "--apply-public" ]] || { usage; exit 2; }
target="BTheCoderr/SmartProBonoCounsel"
bootstrap="3927a300d7bb34c6068ad917261a5895ef3ec42c"
baseline="bf235d45389a30670c32a12fcdfbd32204ca814e"
for exe in git gh gitleaks tar; do
  command -v "$exe" >/dev/null || { echo "Missing required tool: $exe" >&2; exit 1; }
done
root="$(git rev-parse --show-toplevel)"
git -C "$root" cat-file -e "$ref^{commit}"
git -C "$root" merge-base --is-ancestor "$baseline" "$ref"
expected="$(git -C "$root" rev-parse "$ref^{tree}")"
[[ "$(git -C "$root" rev-parse "$baseline:LICENSE")" == "$(git -C "$root" rev-parse "$ref:LICENSE")" ]] || {
  echo "Upstream LICENSE differs; review manually." >&2; exit 1;
}
if git -C "$root" ls-tree -r "$ref" | grep -E '^(120000|160000) ' >/dev/null; then
  echo "Symlink or submodule present; manual review required." >&2; exit 1
fi
stage="$(mktemp -d)"
trap 'rm -rf "$stage"' EXIT
git -C "$root" archive "$ref" | tar -x -C "$stage"
test -f "$stage/LICENSE"
test -f "$stage/NOTICE.md"
grep -Fq 'Thomas Unise' "$stage/NOTICE.md"
test -f "$stage/docs/counsel-independence-audit.md"

# Examples are allowed; real env files, private keys, data and backups are not.
bad="$(find "$stage" -type f \( -name '.env' -o -name '.env.local' -o -name '.env.production' -o -name 'counsel-beta.env' -o -name '*.pem' -o -name '*.key' -o -name '*.db' -o -name '*.sqlite' -o -name '*.sqlite3' -o -name '*.sql.gz' -o -name '*.sql.gz.enc' -o -name '*.tar.gz.enc' \) -print)"
[[ -z "$bad" ]] || { echo "Potential private files found; stop for review." >&2; exit 1; }
gitleaks detect --no-git --source "$stage" --redact
git -C "$stage" init -q -b main
git -C "$stage" add -f -- .
actual="$(git -C "$stage" write-tree)"
[[ "$actual" == "$expected" ]] || { echo "Export differs from reviewed tree; stop." >&2; exit 1; }
echo "Verified exact tracked tree: $actual"
echo "Destination: $target (independent snapshot)"
if [[ -z "$apply" ]]; then
  echo "Dry run complete; no remote repository or deployment changed."
  exit 0
fi

# The operator's sign-off is a DCO attestation, not an automated legal opinion.
gh auth status
[[ "$(gh api user --jq .login)" == "BTheCoderr" ]] || {
  echo "Authenticate as BTheCoderr first." >&2; exit 1;
}
git -C "$stage" var GIT_AUTHOR_IDENT >/dev/null
git -C "$stage" var GIT_COMMITTER_IDENT >/dev/null
expected_private=true
if [[ "$apply" == "--apply-public" ]]; then
  expected_private=false
  echo "Public transfer selected. Run only after license, asset, secret and release review."
fi
[[ "$(gh api "repos/$target" --jq "(.private == $expected_private and .fork == false)")" == "true" ]] || {
  echo "Unexpected repository state; no push performed." >&2; exit 1;
}
# Only the verified public landing-page commit is an acceptable parent.
# Stop if anyone has changed the destination since initialization.
[[ "$(gh api "repos/$target/branches" --jq 'length')" == "1" ]] || {
  echo "Destination branch inventory changed; stop for review." >&2; exit 1;
}
[[ "$(gh api "repos/$target/branches/main" --jq .commit.sha)" == "$bootstrap" ]] || {
  echo "Destination head changed; stop for review." >&2; exit 1;
}
git -C "$stage" -c credential.helper= -c 'credential.helper=!gh auth git-credential' \
  fetch --no-tags "https://github.com/$target.git" refs/heads/main
[[ "$(git -C "$stage" rev-parse FETCH_HEAD)" == "$bootstrap" ]] || {
  echo "Fetched destination head differs; stop." >&2; exit 1;
}
git -C "$stage" update-ref refs/heads/main "$bootstrap"
# The index still contains exactly the reviewed source snapshot.
[[ "$(git -C "$stage" write-tree)" == "$expected" ]] || exit 1
git -C "$stage" commit -s -m "Import reviewed SmartProBono Counsel snapshot" \
  -m "Derived from CaseCite, Copyright 2026 Thomas Unise, Apache-2.0. Upstream baseline: $baseline. Reviewed source: $ref. Original Git history remains in BTheCoderr/casecite."
# Stop before any push if Actions cannot be disabled.
gh api --method PUT "repos/$target/actions/permissions" -F enabled=false >/dev/null
[[ "$(gh api "repos/$target/actions/permissions" --jq .enabled)" == "false" ]] || {
  echo "Could not confirm Actions disabled; no push performed." >&2; exit 1;
}
git -C "$stage" -c credential.helper= -c 'credential.helper=!gh auth git-credential' \
  push "https://github.com/$target.git" refs/heads/main:refs/heads/main
remote_tree="$(gh api "repos/$target/git/commits/$(git -C "$stage" rev-parse HEAD)" --jq .tree.sha)"
[[ "$remote_tree" == "$expected" ]] || { echo "Remote tree mismatch; review before further changes." >&2; exit 1; }
echo "Independent repository verified: https://github.com/$target"
echo "Actions remain disabled. Verify repository governance and release settings before enabling them."
