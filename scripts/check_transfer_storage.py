"""Offline operator check of a pending transfer. Never repairs or resolves it."""

from __future__ import annotations

import argparse
import json
import os
from pathlib import Path

from transfer_storage import StorageMismatch, verify_storage


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--operation", required=True, help="Active journal operation ID")
    args = parser.parse_args()
    if os.name != "posix":
        parser.error("This command requires POSIX offline locking")
    import fcntl

    from app.config import settings
    from app.database import SyncSessionLocal
    from app.models.registry import DocumentRegistryRow
    from app.models.schemas import Document, DocumentStatus
    from app.models.transfer_journal import DocumentTransfer
    from app.rls import bypassed
    from app.utils import file_crypto

    if settings.vector_db != "sqlite":
        parser.error("Only the SQLite vector backend is supported")
    root = Path(settings.upload_dir).resolve(strict=True)

    def authenticate(blob: bytes) -> bytes:
        if not file_crypto.is_encrypted(blob):
            raise StorageMismatch("Legacy plaintext is not accepted")
        return file_crypto.decrypt_bytes(blob)

    # The server holds this same lock for its lifetime. Do not delete the
    # lock file to force access. Every worker sharing this instance must stop.
    with (root.parent / ".instance.lock").open("a+") as lock:
        fcntl.flock(lock.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
        with bypassed("offline: inspect active document transfer"):
            with SyncSessionLocal() as db:
                op = db.get(DocumentTransfer, args.operation)
                if op is None or op.active_document_id != op.document_id:
                    raise StorageMismatch("Active operation not found")
                row = db.get(DocumentRegistryRow, op.document_id)
                if row is None:
                    raise StorageMismatch("Registry record missing")
                doc = Document(**row.data)
                actual = (row.user_id, row.matter_id or None)
                if (doc.id, doc.user_id, doc.matter_id or None) != (
                    row.id, *actual
                ):
                    raise StorageMismatch("Registry metadata disagrees")
                source = (op.source_owner, op.source_matter or None)
                target = (op.target_owner, op.target_matter or None)
                if actual not in (source, target):
                    raise StorageMismatch("Registry scope matches neither transfer endpoint")
                if doc.status not in (DocumentStatus.INDEXED, DocumentStatus.FAILED):
                    raise StorageMismatch("Document is not in a stable indexing state")
                other = target[0] if actual == source else source[0]
                chunks = verify_storage(
                    upload_root=root, vector_path=Path(settings.sqlite_vector_path),
                    document_id=doc.id, filename=doc.filename, owner=doc.user_id,
                    matter=doc.matter_id, other_owner=other, size=doc.size,
                    indexed=doc.status == DocumentStatus.INDEXED, authenticate=authenticate,
                )
                result = {
                    "operation": op.id,
                    "registry_endpoint": "source" if actual == source else "target",
                    "matching_chunks": chunks,
                    "file_authenticated": True,
                    "journal_resolved": False,
                }
        print(json.dumps(result))


if __name__ == "__main__":
    main()
