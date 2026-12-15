"""Operator-only same-owner filing change. Stop every worker first."""

import argparse
import hashlib
import json
import os
import re
from pathlib import Path

from offline_matter_move import MoveRefused, move_offline
from recover_transfer_storage import recover_storage
from transfer_derived import reference_counts
from transfer_storage import StorageMismatch, verify_storage


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--document", required=True)
    destination = parser.add_mutually_exclusive_group(required=True)
    destination.add_argument("--target-matter")
    destination.add_argument("--personal", action="store_true")
    parser.add_argument("--ciphertext-sha256", required=True)
    parser.add_argument("--confirm-untracked-content-reviewed", action="store_true", required=True)
    args = parser.parse_args()
    if not re.fullmatch(r"[0-9a-f]{64}", args.ciphertext_sha256):
        parser.error("Trusted backup ciphertext SHA-256 required")
    if os.name != "posix":
        parser.error("POSIX instance locking required")

    from app.config import settings
    from app.database import SyncSessionLocal
    from app.models.auth import User
    from app.models.matters import Matter, MatterMember, MatterWall
    from app.models.schemas import Document
    from app.rls import bypassed
    from app.utils import file_crypto
    from app.utils.instance_lock import instance_lock_path, open_instance_lock
    from sqlalchemy import select

    if settings.vector_db != "sqlite":
        parser.error("Only the SQLite vector backend is supported")
    root = Path(settings.upload_dir).resolve(strict=True)

    def authorize(db, data, target):
        doc = Document(**data)
        user = db.get(User, doc.user_id)
        if user is None or not user.is_active:
            raise MoveRefused("Document owner must be an active account")
        for matter_id in {doc.matter_id, target} - {None, ""}:
            matter = db.get(Matter, matter_id)
            if matter is None or matter.legal_hold:
                raise MoveRefused("Missing matter or matter-level legal hold")
            if matter.is_personal and (matter.owner_id != doc.user_id or matter_id == target):
                raise MoveRefused("Use --personal for owner-only filing")
            if db.execute(select(MatterWall.id).where(
                MatterWall.matter_id == matter_id, MatterWall.user_id == doc.user_id
            )).first() is not None:
                raise MoveRefused("Document owner is walled from a matter")
            if db.execute(select(MatterMember.id).where(
                MatterMember.matter_id == matter_id, MatterMember.user_id == doc.user_id
            )).first() is None:
                raise MoveRefused("Document owner must belong to both matters")
        if any(reference_counts(db, doc.id).values()):
            raise MoveRefused("Derived references require manual reconciliation")

    def authenticate(blob):
        if not file_crypto.is_encrypted(blob):
            raise StorageMismatch("Legacy plaintext is not accepted")
        return file_crypto.decrypt_bytes(blob)

    def scope(data, matter):
        doc = Document(**data)
        return dict(
            upload_root=root, vector_path=Path(settings.sqlite_vector_path),
            document_id=doc.id, filename=doc.filename, owner=doc.user_id,
            other_owner=doc.user_id, matter=matter, size=doc.size,
            indexed=True, authenticate=authenticate,
        )

    def verify(data, matter):
        count = verify_storage(**scope(data, matter))
        doc = Document(**data)
        if doc.chunk_count <= 0 or count < doc.chunk_count:
            raise StorageMismatch("Fewer chunks than recorded in registry")
        path = root / doc.user_id / (doc.id + os.path.splitext(doc.filename)[1])
        if hashlib.sha256(path.read_bytes()).hexdigest() != args.ciphertext_sha256:
            raise StorageMismatch("Ciphertext differs from trusted backup")
        return count

    def retag(data, source, target):
        return recover_storage(
            **scope(data, target), other_matter=source,
            ciphertext_sha256=args.ciphertext_sha256,
        )

    with (
        open_instance_lock(instance_lock_path(settings.upload_dir)),
        bypassed("offline: operator-authorized same-owner matter move"),
    ):
        operation, count = move_offline(
            SyncSessionLocal, args.document, args.target_matter,
            reviewed=args.confirm_untracked_content_reviewed,
            authorize=authorize, verify=verify, retag=retag,
        )
    print(json.dumps({"operation": operation, "matching_chunks": count, "state": "committed"}))


if __name__ == "__main__":
    main()
