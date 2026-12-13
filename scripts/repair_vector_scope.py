"""Repair SQLite vector scope offline, publishing only a verified new copy."""
from __future__ import annotations

import argparse
import json
import os
import sqlite3
import tempfile
from contextlib import closing
from pathlib import Path


def repair(source: Path, manifest: Path, destination: Path) -> dict[str, int]:
    """Reconcile against an authoritative offline registry snapshot."""
    source = source.resolve(strict=True)
    destination = destination.resolve()
    if destination.exists():
        raise FileExistsError("Destination already exists")
    records = json.loads(manifest.read_text(encoding="utf-8"))
    if not isinstance(records, list):
        raise ValueError("Expected a registry record list")
    scopes = {}
    for row in records:
        doc_id, owner, matter = row["id"], row["user_id"], row["matter_id"] or ""
        data = row["data"]
        if (
            not isinstance(doc_id, str) or not doc_id
            or not isinstance(owner, str) or not owner
            or not isinstance(matter, str)
            or doc_id in scopes
            or data["id"] != doc_id or data["user_id"] != owner
            or (data.get("matter_id") or "") != matter
        ):
            raise ValueError("Invalid or conflicting registry ownership")
        scopes[doc_id] = (owner, matter)
    with tempfile.TemporaryDirectory(prefix=".scope-repair-", dir=destination.parent) as tmp:
        staged = Path(tmp) / "vectors.sqlite3"
        with closing(sqlite3.connect(source.as_uri() + "?mode=ro", uri=True)) as src:
            with closing(sqlite3.connect(staged)) as db:
                src.backup(db)
                db.execute("PRAGMA journal_mode=DELETE")
                db.execute("PRAGMA synchronous=FULL")
                with db:
                    db.execute("BEGIN IMMEDIATE")
                    total = db.execute("SELECT count(*) FROM chunks").fetchone()[0]
                    changed = 0
                    for (doc_id,) in db.execute("SELECT DISTINCT document_id FROM chunks"):
                        if doc_id not in scopes:
                            raise ValueError("Orphaned vector document; refusing repair")
                        owner, matter = scopes[doc_id]
                        changed += db.execute(
                            "UPDATE chunks SET user_id=?, matter_id=?, "
                            "metadata=json_set(metadata,'$.user_id',?,'$.matter_id',?) "
                            "WHERE document_id=? AND (user_id IS NOT ? OR matter_id IS NOT ? "
                            "OR json_extract(metadata,'$.user_id') IS NOT ? "
                            "OR coalesce(json_extract(metadata,'$.matter_id'),'') IS NOT ?)",
                            (owner, matter, owner, matter, doc_id, owner, matter, owner, matter),
                        ).rowcount
                    for doc_id, owner, matter, meta in db.execute(
                        "SELECT document_id,user_id,matter_id,metadata FROM chunks"
                    ):
                        data = json.loads(meta)
                        if (owner, matter) != scopes[doc_id] or (
                            data.get("document_id") != doc_id
                            or data.get("user_id") != owner
                            or (data.get("matter_id") or "") != matter
                        ):
                            raise ValueError("Vector scope verification failed")
                    if db.execute("SELECT count(*) FROM chunks").fetchone()[0] != total:
                        raise ValueError("Chunk count changed")
                    if db.execute("PRAGMA integrity_check").fetchall() != [("ok",)]:
                        raise ValueError("Database integrity check failed")
        os.chmod(staged, 0o600)
        os.link(staged, destination)
    return {"chunks": total, "repaired": changed}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source-backup", type=Path, required=True)
    parser.add_argument("--registry-manifest", type=Path, required=True)
    parser.add_argument("--destination", type=Path, required=True)
    args = parser.parse_args()
    print(json.dumps(repair(args.source_backup, args.registry_manifest, args.destination)))


if __name__ == "__main__":
    main()
