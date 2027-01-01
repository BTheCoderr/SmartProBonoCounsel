# Offline vector migration (release candidate)

Status: experimental. Do not switch a running installation or deploy this branch. The migration was exercised with real legacy test collections, not customer files.

## Prerequisites

- Schedule downtime and stop every writer before taking a filesystem-consistent backup of the entire Chroma persistence directory, including SQLite WAL files and vector segments.
- Preserve the original application database, uploaded documents, configuration, and legacy vector backup separately. Restrict backup and destination permissions to the service operator.
- Prepare a disposable, network-isolated legacy Python environment using the exact legacy lock from commit c0e292093492e9703dd12731452ebf39a9650851. It contains the vulnerable legacy dependency; do not expose this environment as a service or use untrusted input. The target runtime must not include Chroma or orjson.
- Keep the original instance and backup unchanged until validation and sign-off.

## Run against a backup, never live data

From the repository root, with the isolated legacy environment activated:

```sh
PYTHONPATH=backend python scripts/migrate_chroma_to_sqlite.py \
  --source-backup /absolute/path/to/stopped-chroma-backup \
  --destination /absolute/path/to/new-vectors.sqlite3
```

Use a backup with no symbolic links inside it. Choose a new filename in an existing private directory. The migration rejects existing destination entries, including dangling links, and SQLite sidecars (`-wal`, `-shm`, `-journal`). If you find sidecars, preserve them for recovery and choose a fresh path. Keep all other writers stopped throughout migration. The tool creates a second temporary copy of the backup before opening Chroma, migrates all nonempty collections, rebuilds the lexical index, verifies each record and collection count, checks SQLite integrity, and publishes the staged file without overwriting an existing destination. Empty collection dimensions are not available from records; an empty collection is initialized on its first write in the target.

If anything fails, leave the original untouched. Do not automatically reindex or delete the legacy data. Record the reported collection counts and compare the expected corpus.

## Candidate validation before cutover

In an isolated instance with the audited Chroma-free environment, set:

```ini
VECTOR_DB=sqlite
SQLITE_VECTOR_PATH=/absolute/path/to/new-vectors.sqlite3
```

Test authenticated search and keyword retrieval, shared matter permissions, revocation, collection switching, document deletion, process restart, backup and restoration. Verify representative documents and the current embedding-model setting. The exact-search engine is intended for small installations; measure latency on the intended corpus before larger deployments.

Do not switch production until full application regression and backup/restore validation pass. Never restore the old vector store independently of the matching application database and documents after writes resume. For rollback, stop writers and restore the entire consistent pre-cutover snapshot; reconcile any post-cutover changes before reopening service. Legacy vectors are not automatically synchronized after cutover.

SQLite is now the candidate's default local backend; its committed hashed requirements and generated NOTICE, Chroma-free audit, adapter tests, isolated real-Chroma fixture migration, and production backup/restore drill passed CI on `d76140a4ddda98609f47a058186b9077a9324438`. A real existing installation cutover/rollback has not been exercised; validate a complete snapshot on the target host before switching. A successful CI run is not release approval.

New SQLite vector databases are created with owner-only file permissions on POSIX, including migration output. Existing databases are not chmodded automatically. With all writers stopped, verify owner-only permissions on existing database and sidecar files and restrict the parent directory to the service account; use encrypted storage. Do not apply recursive permission changes to unrelated files.
