"""Offline Chroma-to-SQLite migration. Run on a stopped instance's backup.

The legacy dependency is needed only in a disposable migration environment.
The source backup is copied again before opening Chroma, because opening a
persistent client can itself modify its files. No live database is opened.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import shutil
import sqlite3
import tempfile
from contextlib import closing
from pathlib import Path

from app.services.sqlite_vector_index import SQLiteVectorIndex

BATCH_SIZE = 128


def digest(record):
    return hashlib.sha256(
        json.dumps(record, sort_keys=True, allow_nan=False, separators=(",", ":")).encode()
    ).hexdigest()


def checked_destination(path: Path) -> Path:
    # Resolve the parent only. Resolving a dangling final symlink would
    # silently redirect publication to an unrelated file.
    path = path.parent.resolve(strict=True) / path.name
    if not path.parent.is_dir():
        raise ValueError("Destination parent must be a directory")
    for suffix in ("", "-wal", "-shm", "-journal"):
        if os.path.lexists(str(path) + suffix):
            raise FileExistsError("Destination or SQLite sidecar already exists")
    return path


def migrate(client, destination: Path):
    """Copy every collection, validating each record against destination."""
    destination = checked_destination(destination)
    report = {}
    with tempfile.TemporaryDirectory(prefix=".vector-migrate-", dir=destination.parent) as tmp:
        staged = Path(tmp) / "vectors.sqlite3"
        index = SQLiteVectorIndex(staged)
        for item in client.list_collections():
            name = item if isinstance(item, str) else item.name
            collection = client.get_collection(name)
            expected = collection.count()
            seen = 0
            for offset in range(0, expected, BATCH_SIZE):
                result = collection.get(
                    limit=BATCH_SIZE, offset=offset, include=["documents", "metadatas", "embeddings"]
                )
                ids = result["ids"]
                vectors = result["embeddings"]
                records = [
                    {"id": str(cid), "text": text, "metadata": dict(meta), "embedding": [float(v) for v in vec]}
                    for cid, text, meta, vec in zip(ids, result["documents"], result["metadatas"], vectors, strict=True)
                ]
                if not records or any(not isinstance(r["text"], str) for r in records):
                    raise ValueError("Incomplete source batch")
                index.add(name, records)
                with closing(sqlite3.connect(staged)) as db:
                    for record in records:
                        row = db.execute(
                            "SELECT text,metadata,embedding FROM chunks WHERE collection=? AND chunk_id=?",
                            (name, record["id"]),
                        ).fetchone()
                        if row is None:
                            raise ValueError("Missing migrated record")
                        copied = {"id": record["id"], "text": row[0], "metadata": json.loads(row[1]), "embedding": json.loads(row[2])}
                        if digest(copied) != digest(record):
                            raise ValueError("Migrated record differs")
                seen += len(records)
            if seen != expected or index.count(name) != expected or collection.count() != expected:
                raise ValueError("Collection count mismatch")
            report[name] = expected
        with closing(sqlite3.connect(staged)) as db:
            if db.execute("PRAGMA integrity_check").fetchone()[0] != "ok":
                raise ValueError("SQLite integrity check failed")
            db.execute("PRAGMA wal_checkpoint(TRUNCATE)")
            db.execute("PRAGMA journal_mode=DELETE")
        # Atomic publication, refusing overwrite even if another process creates
        # the destination while migration is running. Same filesystem by design.
        checked_destination(destination)
        os.link(staged, destination)
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source-backup", type=Path, required=True)
    parser.add_argument("--destination", type=Path, required=True)
    args = parser.parse_args()
    source = args.source_backup.resolve(strict=True)
    try:
        destination = checked_destination(args.destination)
    except (OSError, ValueError) as exc:
        parser.error(str(exc))
    if source in destination.parents or source == destination:
        parser.error("Destination must be outside the source backup")
    if not (source / "chroma.sqlite3").is_file():
        parser.error("Source must be an existing Chroma backup")
    if any(entry.is_symlink() for entry in source.rglob("*")):
        parser.error("Source backup must not contain symbolic links")
    import chromadb
    from chromadb.config import Settings

    with tempfile.TemporaryDirectory(prefix="counsel-legacy-") as tmp:
        copy = Path(tmp) / "legacy"
        shutil.copytree(source, copy)
        client = chromadb.PersistentClient(path=str(copy), settings=Settings(anonymized_telemetry=False))
        report = migrate(client, destination)
    print(json.dumps({"collections": report, "total_chunks": sum(report.values())}, sort_keys=True))


if __name__ == "__main__":
    main()
