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

The destination must not exist; the parent must already exist. The tool creates a second temporary copy of the backup before opening Chroma, migrates all nonempty collections, rebuilds the lexical index, verifies each record and collection count, checks SQLite integrity, and publishes the staged file without overwriting an existing destination. Empty collection dimensions are not available from records; an empty collection is initialized on its first write in the target.

If anything fails, leave the original untouched. Do not automatically reindex or delete the legacy data. Record the reported collection counts and compare the expected corpus.

## Candidate validation before cutover

In an isolated instance with the audited Chroma-free environment, set:

```ini
VECTOR_DB=sqlite
SQLITE_VECTOR_PATH=/absolute/path/to/new-vectors.sqlite3
```

Test authenticated search and keyword retrieval, shared matter permissions, revocation, collection switching, document deletion, process restart, backup and restoration. Verify representative documents and the current embedding-model setting. The exact-search engine is intended for small installations; measure latency on the intended corpus before larger deployments.

Do not switch production until full application regression and backup/restore validation pass. Never restore the old vector store independently of the matching application database and documents after writes resume. For rollback, stop writers and restore the entire consistent pre-cutover snapshot; reconcile any post-cutover changes before reopening service. Legacy vectors are not automatically synchronized after cutover.

The original Docker/Compose defaults, committed requirements and legacy test fixtures still require changes and review. A successful isolated migration or dependency audit is not a release approval.

### Binary embedding storage (audit H-01)

New SQLite chunks store lossless float64 little-endian BLOBs with a format marker.
Existing JSON rows remain readable; no startup rewrite or automatic deletion occurs.
The offline Chroma importer verifies either representation. Old releases cannot read
new binary rows: retain the original index backup before upgrading; never point an
older binary at the upgraded file. Existing JSON rows only gain the storage benefit
when rebuilt in a new index from a verified backup or original documents.

Exact search still scans the authorized tenant's candidates. This change is an
interim mitigation, not an indexed pgvector implementation or a resolution of H-03.
