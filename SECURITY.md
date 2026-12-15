<!-- Modified from CaseCite by the SmartProBono Counsel project; upstream copyright 2026 Thomas Unise. See LICENSE and NOTICE.md. -->

# Security Policy

## Supported Versions

No stable Counsel release has been published. Security fixes are developed on the active release candidate. Include the exact source commit in your report.

## Reporting a Vulnerability

Please report vulnerabilities privately, not in a public issue or pull request.

1. Use GitHub's private vulnerability reporting for the current repository (if enabled; otherwise email bferrell@smartprobono.org, not a public issue):
   <https://github.com/BTheCoderr/SmartProBonoCounsel/security/advisories/new>
2. Include a description, the affected version or commit, steps to reproduce,
   the impact you expect, and a suggested fix if you have one.
3. You will get an acknowledgement in the advisory thread. The project is
   maintained by a small team, so allow a few business days; the aim is an
   initial assessment within a week.
4. Please give us the chance to ship a fix before disclosing publicly. You will
   be credited in the advisory unless you ask not to be.

If you operate a Counsel instance and suspect it has been compromised, that is
an incident in *your* deployment — follow [docs/incident-response.md](docs/incident-response.md).

## Security Architecture

This section describes what the code does. It is not a certification: Counsel
is self-hosted software, and the operator is responsible for the host, the
network, disk encryption, backups and the firm's own policies. No SOC 2, ISO
27001 or HIPAA attestation is claimed or implied.

### Authentication
- Email + password with PBKDF2-SHA256 (600,000 iterations, per-password salt).
  Passwords must be 12+ characters with upper, lower, number and symbol.
- TOTP multi-factor authentication with recovery codes. Optional per user by
  default; `REQUIRE_MFA=true` makes it mandatory for every password account. An
  admin can reset a user's MFA (lost device); the user's sessions are ended.
  Disabling MFA requires the account password as well as a valid code.
- Accounts created by an admin get a temporary password and must change it at
  first sign-in.
- Azure AD single sign-on (RS256, JWKS validation, tenant-pinned) is available
  as a backend token exchange. There is no SAML, generic OIDC or SCIM support.
- JWT access tokens (HS256, 60-minute expiry) and rotating refresh tokens,
  delivered in httpOnly, `SameSite=Strict` cookies.
- Token revocation by JTI in Redis (required in production). "Sign out
  everywhere", password change, password reset, role change and deactivation
  invalidate every outstanding access and refresh token for the account.
- Sessions: at most 5 concurrent per user, an absolute lifetime of 8 hours
  (`SESSION_ABSOLUTE_TIMEOUT_HOURS`) and an idle timeout of 2 hours
  (`SESSION_IDLE_TIMEOUT_MINUTES`). Refreshing a token does not extend the
  absolute lifetime.
- Account lockout after 5 failed attempts in 15 minutes, with backoff.
- Session IP binding is available (`ENFORCE_SESSION_IP_BINDING`) and off by
  default.

### Authorization
- Four roles (admin, attorney, paralegal, viewer) mapped to permissions that an
  admin can adjust per role. Admin-only operations are gated by
  `require_permission("admin.*")`.
- The permission matrix fails closed. Every successful read of the saved
  matrix is mirrored to an encrypted last-known-good snapshot on the data
  volume. If the saved matrix cannot be read, decrypted or parsed, the
  snapshot is enforced; with no snapshot, every role is reduced to its locked
  permissions (admins keep user management so they can repair it). The shipped
  defaults are never restored silently. `/health` reports the policy source
  and the Users tab shows an alert while a degraded source is in force.
- Every document, chat, analysis and job is scoped to its owner (or to the
  members of the matter it is filed under). The vector store refuses a query
  that is not pinned to named tenants: every branch of an `$or` must carry a
  `user_id` or `matter_id` equality, and the server builds that scope and
  ANDs it outside any optional condition.
- On PostgreSQL, row-level security is a second fence (migration 024,
  `app/rls.py`): every transaction carries the authenticated user's id, and
  forced policies on the content tables (conversations, analyses, review
  tables, workflows, deep research runs, workspace sessions, patent workspaces and their child
  rows) admit a row only when the caller owns it or belongs to its matter
  and is not walled off. Endpoints gated by an `admin.*` permission lift the
  fence, and so does system work that must see every matter (the retention
  task, data migrations), each with a logged reason; a session that merely
  has no user set sees nothing, so a code path that forgets to say who is
  asking gets no rows rather than all of them. For the tables with forced policies, a query that forgets its user filter
  remains subject to those policies. This database fence does not cover
  `document_registry`, matters, memberships, ethical walls,
  users, usage events or audit logs. Local vector chunks also have no PostgreSQL
  RLS. Folder rows have an owner-only forced policy (migration 030); folder
  reads do not use a global database cache. The remaining unfenced paths rely
  on application authorization and tenant-scoped retrieval;
  extending the database fence is an open release-hardening task. PostgreSQL exempts superusers from RLS, so in
  production the app refuses to start unless its database role has the
  fence in force. SQLite has no RLS.
- A workflow run re-checks the runner's matter membership (walls
  subtracted) and account status before every step and stops, as failed
  with the reason, when either is gone.
- Ethical walls: an admin can wall a user off a matter
  (`POST /matters/{id}/walls`). The wall removes their membership, refuses to
  add them back (with the same generic answer as an unknown address, so the
  wall is not disclosed to the inviter), hands any work they filed under the
  matter to its owner, and is subtracted from every membership lookup, so a
  membership row created around it grants nothing. A walled admin does not
  see the matter in the oversight list either. There are no per-document
  ACLs. See [ROADMAP.md](ROADMAP.md).

### Deletion
- Deleting a document is a tracked operation: search index entries, then the
  analysis rows derived from it, then the encrypted original. The document is
  reported deleted only when all three are gone. A step that fails leaves the
  document listed with status `delete_failed`, the step and error recorded;
  deleting it again resumes at that step, and admins can list and retry every
  failed deletion (`GET /documents/failed-deletions`,
  `POST /documents/{id}/retry-delete`).
- Deleting a user stops, with the account intact and signed out everywhere,
  if any of their documents could not be removed.
- Deleting a user who owns work product (shared matters, documents,
  conversations, analyses, review tables, saved schemas, workflows) is refused
  until the admin decides: `mode=transfer&transfer_to=<user>` hands all of it
  to an active colleague first (index tags and stored files included),
  `mode=purge` destroys it. Personal data (API keys, connector credentials,
  settings) is never transferred. Both paths are audited with what moved.
- The document registry never fails silently: a write that fails is a 503 and
  the operation rolls back; a registry that cannot be read at startup is fatal
  rather than replaced by an empty one.
- Legal hold: a matter's owner or an admin can place a hold (with a reason,
  audited). While held, the matter and everything filed under it — documents,
  conversations — cannot be deleted through any path: a member's delete, a
  purge of a departing owner's account, replacement by re-upload, or
  retention. A single document can be held on its own. Holds are enforced in
  the services that delete, so new delete paths inherit the check.
- Retention: a matter can keep documents and conversations for N days (7 to
  30 years); a daily run removes older content through the normal delete
  path and audits each removal as `retention_expired`. A hold suspends it.

### Data Protection
- Application-layer AES-256-GCM encryption for uploaded document originals,
  stored API keys (BYOK), connector OAuth tokens and TOTP secrets, with
  per-record keys derived via HKDF.
- **Not** application-encrypted: the vector index (document text chunks), the
  database (chat history, analyses, extracted clause text) and Redis (job
  results). These rely on disk encryption that the operator provides; the app
  refuses to start in production until `DISK_ENCRYPTION_ACKNOWLEDGED=true`.
- BYOK keys are stored server-side, shown to users only in masked form, and
  never returned to the browser.
- Document text and questions are sent to the AI providers the operator
  configures. See [docs/subprocessors.md](docs/subprocessors.md) for every
  outbound data flow and how to keep inference on your own network.
- `SECRET_KEY` cannot be rotated without re-encrypting or re-uploading stored
  documents; see [docs/secret-rotation.md](docs/secret-rotation.md).

### Web Security
- CSRF protection via double-submit cookies with HMAC signatures
- Content Security Policy (CSP) headers
- HSTS with 1-year max-age
- X-Frame-Options, X-Content-Type-Options, Permissions-Policy
- Host-header allowlist (`ALLOWED_HOSTS`) and an explicit CORS origin list

### Rate Limiting
Per client IP, resolved through `TRUSTED_PROXIES`:
- Default: 100 requests/minute
- Chat: 20 requests/minute
- Login: 3 attempts per 5 minutes
- Registration: 3 per 5 minutes
- MFA verify / enable / disable: 5 per 5 minutes

### Deployment Recommendations
- `REGISTRATION_BOOTSTRAP_TOKEN` is required in production to create the first
  (admin) account, so an attacker who finds a fresh instance cannot claim it.
- Keep `ALLOW_REGISTRATION=false` (the default) unless the instance runs on a
  trusted network.
- Set `TRUSTED_PROXIES` to the reverse proxy's address so rate limits, lockout
  and audit entries see real client IPs.
- Run exactly one backend process (the app enforces this) and run Redis with
  `maxmemory-policy noeviction`.
- Encrypt backups and keep `BACKUP_ENCRYPTION_KEY`, `SECRET_KEY`,
  `ENCRYPTION_SALT` and `AUDIT_HMAC_KEY` off the server.

### Audit Trail
- 43 event types covering authentication, user administration, documents,
  exports, matter membership, connectors, settings and security events are
  recorded as JSONL, one file per UTC day. Admins can read, verify and export
  the log (Settings → Audit Log; `GET /api/v1/admin/audit/export`).
- Privileged and destructive actions — user administration, settings and
  key changes, document and matter deletion, exports, legal holds, ethical
  walls, matter membership — fail (503) without their audit record: the
  endpoints that gate them probe the log for writability before anything
  happens, and the write itself fails the request if it cannot complete.
  For every other event a failed write is logged at CRITICAL and the
  request proceeds; `AUDIT_FAIL_CLOSED=true` fails those requests too.
- Each entry carries an HMAC-SHA256 hash (keyed with `AUDIT_HMAC_KEY`) chained
  to the previous entry. The chain is verified at startup and on demand
  (`GET /api/v1/admin/audit/verify`); in production the app refuses to start if
  verification fails.
- The key lives on the same host as the log, so the chain detects edits,
  deletions and reordering by anyone without the key, not by a host
  administrator. Forward the log to external storage if you need that
  (not built in — see [ROADMAP.md](ROADMAP.md)).
- Retention: files are compressed after `AUDIT_RETENTION_DAYS` (default 90) and
  deleted after twice that. Raise it if your policy requires longer.

## Dependencies

- Python dependencies are installed from `backend/requirements.lock`, an exact,
  hash-pinned lock generated from `backend/requirements.txt`.
- CI runs `pip-audit` against that lock, `npm audit` on production frontend
  dependencies, Bandit, gitleaks, CodeQL, and a blocking Trivy scan of the
  built image. Dependabot opens update PRs weekly.
- Advisories that are knowingly accepted are listed, with the reason, in the
  `pip-audit` step of `.github/workflows/ci.yml` and in `.trivyignore`.

### Document registry hardening (in progress)

Document list, count, document filter and original-text retrieval read owner- or
server-authorized matter-scoped database rows rather than the process-wide
registry snapshot. The read queries run off the event loop and reject a mismatch
between row ownership columns and the serialized document. These are application
query constraints, not PostgreSQL RLS. Other reads, mutations, startup and
maintenance still use the global registry; H-03 remains open until those paths
are migrated and forced PostgreSQL policies are tested under a non-superuser.

Upload insertion and status updates now target a single owner record, with an
expected-state check and PostgreSQL row lock. A changed row or ambiguous
failed insert is retained for reconciliation rather than destructively cleaned
up. The existing global registry is still used by deletion, transfer, hold,
reindex and other legacy mutation paths. This is not complete registry RLS.

Database-backed user deletion and clear/purge paths now read only authorized
records and remove the expected individual registry row. An unavailable vector
service is a recorded deletion failure, not success. Derived-analysis cleanup
uses an explicit logged bypass confined to the authorized document IDs so RLS
cannot silently leave another collaborator's derived text behind. Operator retry
and global maintenance remain legacy paths. The expected-state check does not
serialize file/vector work against concurrent transfers or holds; that remains
an open release blocker.

Matter move admission now uses a fresh scoped record; database-backed moves
reject stale records, holds and unavailable vector storage, and persist only
the affected document. Ownership-transfer inventory uses scoped counts and
refuses a transfer when its vector service is missing. A failure after vector
retagging but before registry commit still requires manual reconciliation.
Cross-store transaction/recovery, ownership-transfer writes and complete
registry RLS remain open release blockers; do not treat these changes as an
atomic transfer guarantee.

**Temporary release containment:** database-backed document matter moves and
ownership transfers with documents are refused before modifying vector tags,
files or registry rows. No-op moves and transfers without documents remain
available. This is a deliberate temporary loss of functionality on the draft
branch, not transfer recovery. Do not release as a complete collaboration
system until the cross-store recovery protocol and its crash tests exist.
Shared registry, permission and legal-hold version counters use one atomic
SQL upsert to avoid losing concurrent increments; legacy cache writes no
longer acknowledge an unseen post-commit version. PostgreSQL concurrency
and full-suite verification are still required.

### PostgreSQL policy coverage probe

The startup RLS probe now checks the role and the catalog of expected
policies, including document folders and the transfer journal. A missing,
disabled, unforced or unexpected policy is treated as unenforced. This
structural probe does not prove policy expressions are correct, does not
protect unfenced tables such as document_registry, and does not replace
the non-superuser cross-tenant integration suite. Custom additional policies
require review before using this draft; they are deliberately refused by
the production enforcement gate.

Document content, original-file and detail endpoints, batched document ID
reads, and the document tree now use scoped database queries rather than
the shared cache. On PostgreSQL shared reads recheck current membership and
ethical walls in the same SQL statement, treating the request's matter list
as an upper bound. This is still application-enforced SQL authorization, not
a forced RLS policy on document_registry. SQLite retains application-level
membership checks, and legacy cache mutation and maintenance paths remain.

### Cached registry write conflicts

The running database-backed DocumentService now submits its original loaded
snapshot with bulk writes. Existing PostgreSQL rows are locked in ID order;
SQLite uses BEGIN IMMEDIATE before comparison. A stale write, deletion or
attempted recreation of a deleted row refuses the entire transaction.
Uncommitted local edits are preserved for caller reconciliation, not silently
applied over newer records. The trusted legacy store interface without an
expected snapshot remains for compatibility; this does not establish full
document RLS or serialize external file/vector side effects. PostgreSQL and
complete application integration tests remain required.

### Owner-scoped folder transactions

Database-backed folder create, delete and document filing now serialize on the
owner's folder row, and folder deletion updates affected owned document JSON
and the version counter in the same transaction. Unrelated cached edits are
not flushed. Folder HTTP handlers offload synchronous store access to a worker
thread. These changes do not yet serialize all upload, deletion or transfer
paths, or install RLS on document_registry. Full PostgreSQL integration and
HTTP regression testing remain required.

### PostgreSQL transport consistency

The async engine, sync registry engine and Alembic online migrations now
share an explicit transport policy. Verified connections require
certificate and hostname verification, a trusted PEM bundle, and an
explicit network hostname. libpq uses sslmode=verify-full and disables
GSS encryption negotiation to require the configured TLS policy. An
explicit internal-network exception remains; development without a
TLS setting is unencrypted. Conflicting URL TLS parameters are refused.
The isolated tests verify driver arguments and SSL context behavior;
a real PostgreSQL valid/invalid-certificate connection test is still
required before release.

### Provider download transport hardening

The existing safe_download path now requires globally routable unicast
addresses (including explicit handling of IPv4-mapped IPv6 and rejection
of scoped and transition IPv6 addresses). Each validated redirect hop uses
a new HTTPX client; pinned IP origins cannot reuse a TLS connection or
cookie jar across logical hostnames. Environment proxies and environment
CA overrides are disabled for these provider downloads. This can affect
installations that rely on corporate HTTP proxies or custom environment
trust bundles. The change does not restrict operator-configured local model
endpoints or establish SSRF coverage of every outbound request path. The
transport helper has isolated regression coverage; full picker and live
TLS integration remain required.

### Device sign-in failure handling

Production device-code sign-in now requires Redis. Redis command failures
return service unavailable instead of silently writing or consuming local
grants. A single Redis script compares both the device state and user-code
mapping before creating, updating or consuming a grant; an approval is
returned only after successful consumption. Debug-only in-memory grants
use a lock and compare-and-set. This is not a complete Redis audit:
session-list and revocation-write durability still need review, and the
script requires a live Redis regression (standalone Redis, as bundled;
Redis Cluster cross-slot behavior is not supported by this implementation).

### Shared revocation write acknowledgement

In production, explicit token revocation and deleted-account tombstones now
require an acknowledged Redis write. Unavailable Redis returns HTTP 503
instead of reporting that a local marker invalidated tokens across workers.
Logout no longer suppresses refresh-token store outages; it revokes the
refresh token before the access token. These checks do not make multiple
revocations or session-list mutations atomic, and do not guarantee Redis
persistence after an acknowledged write. Session-list concurrency,
file-backed persistence failures and live Redis integration remain open.

### Individual registry write reservation

Single-document writes and conditional registry deletions reserve SQLite's
write transaction before reading the expected record. SQLite ignores
SELECT FOR UPDATE; the explicit BEGIN IMMEDIATE prevents two writers from
both accepting the same old state. PostgreSQL continues using row locks.
This is registry transaction protection only, not a solution for
cross-store document deletion or transfer consistency.

### Offline same-owner moves (restricted)

A local SQLite-only operator command can journal a same-owner matter
change while all application workers are stopped. The original registry
scope remains authoritative until verified vector retagging completes;
registry scope, version and journal terminal state commit together.
A failed post-intent operation blocks startup pending recovery. The
command refuses legal holds, ethical walls, missing memberships, known
derived references and unverifiable storage. Online transfers remain
disabled. Full command integration is outstanding.
