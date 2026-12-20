# Hosted beta admission policy

Apply only to a dedicated, single-process hosted beta with synthetic documents,
not to ordinary Community Edition installations. These proposed values are
not active simply because this document exists.

```dotenv
HOSTED_ACCOUNT_DAILY_REQUEST_LIMIT=500
HOSTED_GLOBAL_DAILY_REQUEST_LIMIT=5000
HOSTED_DAILY_SIGNUP_LIMIT=25
HOSTED_BROWSER_DAILY_SIGNUP_LIMIT=2
HOSTED_DAILY_RESEARCH_LIMIT=15
HOSTED_DAILY_UPLOAD_LIMIT=5
HOSTED_MAX_FILE_BYTES=10485760
HOSTED_ACCOUNT_STORAGE_BYTES=104857600
HOSTED_ACCOUNT_ACTIVE_JOBS=1
JOB_MAX_CONCURRENCY=2
MAX_UPLOAD_SIZE=10485760
REQUIRE_MFA=false
REQUIRE_ADMIN_MFA=true
ALLOW_REGISTRATION=false
```

The first two request ceilings and two global concurrent jobs are initial
operator tuning choices. Research plans and runs each count as an admission;
upload attempts include imports, and failed indexing does not refund an
admission. Storage is original-file bytes at ingestion, not derived index
or database storage. A replacement must fit alongside its predecessor.
Job polling, deletion and recovery are exempt from the general request
ceiling. Existing IP-based limits still apply. Account limits cannot be
reset by clearing browser cookies. The supplementary signup cookie uses a random,
signed daily identifier, is HttpOnly and first-party, and is not an authentication
credential or a fingerprint. Clearing it can bypass that browser-only layer,
not the global, account or existing IP limits.

Keep public registration off until verified-email registration, anti-abuse
and cross-account checks have passed. Keep server-paid keys disabled; user
keys do not bypass infrastructure limits. Anonymous demo cookies and provider
call budgets are separate, not implemented by these settings. Never accept
real client data until release and deployment security checks pass.

Users can inspect their own remaining daily allowances in Settings → Usage.
The allowance read endpoint does not spend a workspace admission.

## Verified registration backend (draft)

`HOSTED_VERIFIED_REGISTRATION=true` enables email ownership proof for non-bootstrap
registrations. Keep `ALLOW_REGISTRATION=false` until the UI and integration tests
are complete. Default email attempt limits are 3 per address, 10 per IP and 50
globally per UTC day, shared by registration and recovery. The first administrator
still requires the operator bootstrap token. Codes are opaque, email-bound, single-use
and expire after 15 minutes. An account insert failure after proof consumption requires
a fresh code. Do not enable paid provider keys. This backend increment is not a
production release, and does not yet implement token budgeting or audit every SSO path.

## Initial zero-AI-spend mode (draft)

The dedicated Oracle beta compose sets `HOSTED_ZERO_AI_SPEND=true` and clears
shared provider credentials. Startup rejects configured provider keys and custom
AI endpoints in this mode. The common provider gate denies all AI requests,
including BYOK and local gateways, and client factories suppress model creation.
Self-hosted Community Edition leaves this setting false by default.

This is an application-layer defense, not a verified network egress boundary.
Keep registration closed and provider credentials absent until full call-site,
background-job, and deployment egress tests pass. BYOK will be enabled only
in a later audited mode. Token reservations are not implemented by this change.
