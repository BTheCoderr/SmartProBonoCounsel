# Offline vector scope recovery (audit H-03)

Use only for SQLite, with every Counsel worker stopped. Take consistent
backups of the registry, vector database including WAL state, and encrypted
uploads first. Keep backups private and encrypted. Do not use a stale or
user-submitted manifest.

Export a JSON array from the authoritative registry backup via a trusted
operator connection. Example PostgreSQL query:

```sql
SELECT COALESCE(json_agg(json_build_object(
  'id', id, 'user_id', user_id, 'matter_id', matter_id,
  'data', json_build_object('id', data->>'id',
     'user_id', data->>'user_id', 'matter_id', data->>'matter_id')
)), '[]'::json) FROM document_registry;
```

Save only the JSON result to a private file.

```sh
python scripts/repair_vector_scope.py --source-backup /private/backup/vectors.sqlite3 --registry-manifest /private/backup/registry-scope.json --destination /private/backup/vectors-repaired.sqlite3
```

The tool copies the vector database, aligns ownership and matter tags and
JSON metadata in all collections, checks every chunk and SQLite integrity,
and refuses to publish when orphaned vectors or conflicting metadata exist.
It does not modify the source database contents or overwrite a destination.
A second run against the repaired copy should report zero changes. Review
the report and independently verify files and legal holds before replacing
any live database. The manifest is sensitive.

This is offline vector-tag recovery only. It does not repair encrypted file
moves, other tables, missing chunks, or a stale registry. Online database
document transfers remain blocked pending a durable tested recovery protocol.
