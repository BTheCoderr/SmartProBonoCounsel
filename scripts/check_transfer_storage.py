"""Offline storage recovery, reference inventory and restricted source rollback."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path

from transfer_storage import StorageMismatch, verify_storage


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--operation", required=True, help="Active journal operation ID")
    modes = parser.add_mutually_exclusive_group()
    modes.add_argument("--recover", action="store_true", help="Repair storage to registry scope")
    modes.add_argument("--finalize-source-rollback", action="store_true", help="Finalize verified rollback only")
    parser.add_argument("--inventory-derived", action="store_true", help="Count known derived references")
    parser.add_argument("--confirm-untracked-content-reviewed", action="store_true")
    parser.add_argument("--ciphertext-sha256", help="Digest from a trusted encrypted backup")
    args = parser.parse_args()
    if (args.recover or args.finalize_source_rollback) != bool(args.ciphertext_sha256):
        parser.error("Recovery or finalization requires --ciphertext-sha256; otherwise omit it")
    if args.finalize_source_rollback != args.confirm_untracked_content_reviewed:
        parser.error("Finalization requires explicit confirmation of untracked content review")
    if os.name != "posix":
        parser.error("This command requires POSIX offline locking")
    from app.config import settings
    from app.database import SyncSessionLocal
    from app.models.registry import DocumentRegistryRow
    from app.models.schemas import Document, DocumentStatus
    from app.models.transfer_journal import DocumentTransfer
    from app.rls import bypassed
    from app.utils import file_crypto
    from app.utils.instance_lock import instance_lock_path, open_instance_lock

    if settings.vector_db != "sqlite":
        parser.error("Only the SQLite vector backend is supported")
    root = Path(settings.upload_dir).resolve(strict=True)

    def authenticate(blob: bytes) -> bytes:
        if not file_crypto.is_encrypted(blob):
            raise StorageMismatch("Legacy plaintext is not accepted")
        return file_crypto.decrypt_bytes(blob)

    # The server holds this same lock for its lifetime. Do not delete the
    # lock file to force access. Every worker sharing this instance must stop.
    with open_instance_lock(instance_lock_path(settings.upload_dir)):
        with bypassed("offline: inspect active document transfer"):
            with SyncSessionLocal() as db:
                op = db.get(DocumentTransfer, args.operation, with_for_update=True)
                if op is None or op.active_document_id != op.document_id:
                    raise StorageMismatch("Active operation not found")
                row = db.get(DocumentRegistryRow, op.document_id, with_for_update=True)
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
                scope = dict(
                    upload_root=root, vector_path=Path(settings.sqlite_vector_path),
                    document_id=doc.id, filename=doc.filename, owner=doc.user_id,
                    matter=doc.matter_id, other_owner=other, size=doc.size,
                    indexed=doc.status == DocumentStatus.INDEXED, authenticate=authenticate,
                )
                if args.recover:
                    from recover_transfer_storage import recover_storage

                    other_matter = target[1] if actual == source else source[1]
                    chunks = recover_storage(
                        other_matter=other_matter,
                        ciphertext_sha256=args.ciphertext_sha256,
                        **scope,
                    )
                else:
                    chunks = verify_storage(**scope)
                counts = None
                resolved = False
                if args.inventory_derived or args.finalize_source_rollback:
                    from transfer_derived import reference_counts

                    counts = reference_counts(db, doc.id)
                if args.finalize_source_rollback:
                    from transfer_derived import finalize_source_rollback

                    def verify_again():
                        verify_storage(**scope)
                        path = root / doc.user_id / (doc.id + os.path.splitext(doc.filename)[1])
                        if hashlib.sha256(path.read_bytes()).hexdigest() != args.ciphertext_sha256:
                            raise StorageMismatch("Ciphertext differs from trusted backup")

                    finalize_source_rollback(
                        db, op, actual_scope=actual,
                        reviewed=args.confirm_untracked_content_reviewed,
                        verify=verify_again, counts=counts,
                    )
                    db.commit()
                    resolved = True
                result = {
                    "operation": op.id,
                    "registry_endpoint": "source" if actual == source else "target",
                    "matching_chunks": chunks,
                    "file_authenticated": True,
                    "storage_recovery_requested": args.recover,
                    "known_derived_reference_counts": counts,
                    "journal_resolved": resolved,
                }
        print(json.dumps(result))


if __name__ == "__main__":
    main()
