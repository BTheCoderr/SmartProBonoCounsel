# Transfer recovery journal (H-03, incomplete)

Migration 031 adds durable operation IDs, source and destination owner/matter
IDs, revision numbers and explicit progress states. PostgreSQL forces an
operator-bypass-only RLS policy on the journal. Ordinary application users
cannot access the journal API; no HTTP endpoints are introduced.

One active operation per document is enforced by a database unique constraint.
Progress uses compare-and-swap on the current revision and state. Completed
operations remain available in the database for operator inspection.

The journal does not perform side effects, establish document authorization,
or prevent legacy mutation paths from bypassing an active operation. Do not
call it as an online transfer service. A recovery-required record can only
be marked terminal after external state has been independently verified;
that verification and the worker/reconciliation protocol are not implemented.

Online database-backed transfers remain blocked. Before restoring them,
integrate the journal with authorization, document and search visibility
fences, encrypted file movement, registry commits and crash recovery. Test
failure at every boundary with real PostgreSQL and SQLite vector storage.

## Startup containment

After database initialization, startup checks the journal under an explicit
logged bypass, before registry import, file encryption or index reconciliation.
An active operation or an unreadable journal stops startup. Completed or
rolled-back operations do not block startup. The database registry is loaded
before maintenance is scheduled.

The gate does not lock documents against operations initiated after startup.
Until online recovery exists, operators must stop every worker before
creating or resolving journal entries; online transfers remain disabled.
The gate does not independently verify that terminal journal entries correspond
to correct files or vector tags. Full PostgreSQL startup integration remains
a release requirement.


## Offline storage consistency check

After stopping all workers and making consistent, encrypted backups, run from
the repository root with the normal application environment and dependencies:

```sh
PYTHONPATH=backend python scripts/check_transfer_storage.py --operation OPERATION_ID
```

The command acquires the server's exclusive POSIX instance lock, reads an
active journal entry and authoritative registry row under an explicit operator
bypass, and uses Counsel's AES-GCM decryption to authenticate the expected
owner's file. It checks that every SQLite vector row for the document has the
same ownership and matter in both indexed columns and JSON metadata, including
across older model collections. It refuses misplaced files, duplicates at the
source/target or legacy path, malformed metadata, and missing vectors for an
indexed document. It outputs only the operation ID, endpoint, and counts.

This command is read-only with respect to document data and journal state.
It does not move files, repair vector tags, establish that every expected
chunk exists, validate other derived tables or clear the startup gate.
Use the offline vector repair utility on consistent backup copies if needed.
A positive report is evidence for operator reconciliation, not authorization
to mark an ownership transfer complete. Online transfers remain disabled.


## Offline retryable storage recovery

After stopping every worker, preserve consistent encrypted backups of the
registry, journal, vector database (including WAL), and upload volume.
Check the operation first using the read-only command above. If the registry
is authoritative and the only inconsistencies are file location or vector
scope between the recorded source and target, use:

```sh
PYTHONPATH=backend python scripts/check_transfer_storage.py --operation OPERATION_ID --recover --ciphertext-sha256 TRUSTED_BACKUP_SHA256
```

The digest must be from the known correct encrypted backup, not calculated
from an untrusted candidate file. Both owner directories must exist on the
same filesystem. Recovery authenticates ciphertext, refuses distinct duplicate
files and unexpected vector scopes, updates SQLite tags transactionally,
then safely relocates the ciphertext without overwriting existing files.
An interruption between the vector commit and file move, or between hard
link and unlink, can be retried with the same arguments. Legacy file layouts
and other ambiguous states require manual recovery.

This command changes offline storage, not the authoritative registry or the
journal. It does not validate all derived records, prove all expected chunks
exist, or certify a complete ownership transfer. The pending journal keeps
startup blocked. Full integration and real process/power-loss testing remain
required. Online transfers remain disabled.


## Restricted source-rollback finalization

After storage recovery, use the same offline command with
`--inventory-derived` to count structured document references in contract
analyses, reviews, chat citations, deep research and workflows. A missing
table or column is an error. JSON matching is conservative and can produce
false positives; counts are not a complete provenance inventory. In particular,
free-text answers, encrypted patent workspace content and other untracked
material require independent review. No derived work is deleted or reassigned.

Only if the authoritative registry still points to the original owner and
matter, all known reference counts are zero, the file and vectors verify,
the ciphertext matches a trusted pre-transfer backup, and an authorized
operator has independently reviewed untracked material, use:

```sh
PYTHONPATH=backend python scripts/check_transfer_storage.py --operation OPERATION_ID --finalize-source-rollback --ciphertext-sha256 TRUSTED_BACKUP_SHA256 --confirm-untracked-content-reviewed
```

The exclusive instance lock remains held throughout. The journal and registry
rows are locked and the journal revision/state is compared before committing
a rolled_back terminal state. Any failed check leaves it unresolved. This
does not certify that all derived data is attributable or all vector chunks
exist. Target-owner completion is intentionally refused. If references
remain, preserve the journal and perform manual reconciliation; do not
delete legal work just to satisfy this guard. Online transfers remain disabled.
The application-level command and actual PostgreSQL schema still require
integration tests.

### Shared instance lock

The server and offline recovery command use the same lock helper and derive
the lock from the configured upload directory's parent, including when
the upload directory itself is a symlink. Use the same application config
and data directory for both. This is a cooperative local filesystem lock,
not a distributed lock across differently configured volumes or hosts.
Never unlink the lock file to get past a running worker. A normal process
exit releases its kernel lock even if the file remains. Stop all workers
before upgrading or running recovery.

## Restricted offline same-owner matter move

For a stopped, single-host instance with both SQLite registry and SQLite
vectors, an authorized operator can now change a fully indexed document's
matter without changing its owner. Make consistent encrypted backups of
both databases, including WAL state, and uploads before proceeding. Review
untracked derived content and the intended destination's access rights.

```sh
PYTHONPATH=backend python scripts/move_document_offline.py --document DOCUMENT_ID --target-matter MATTER_ID --ciphertext-sha256 TRUSTED_BACKUP_SHA256 --confirm-untracked-content-reviewed
```

Use `--personal` instead of `--target-matter` for owner-only scope. The
command requires an active owner account, membership in the applicable
matters, no ethical wall, no legal hold, no known derived references, and
verified source file and vector metadata. It rejects pending transfers.
The encrypted file stays in the owner's directory. An intent commits
before vector retagging; only after target verification does one registry
transaction change the scope, bump the version and finalize the journal.
A failure after intent creation keeps the original registry authoritative
and blocks startup until offline recovery. Consult the pending journal and
use the existing source rollback procedure; do not simply clear the intent.

This path is deliberately local and offline. It does not restore HTTP
matter moves or account-to-account ownership transfers, does not cover
PostgreSQL, and is not safe for independently configured workers or
distributed volumes. The transaction coordinator has isolated SQLite
tests using simplified vector callbacks; full command integration with
actual application schema, encrypted file verification and recovery remains
a release gate. No real user document has been moved during development.
