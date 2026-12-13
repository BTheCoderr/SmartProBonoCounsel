"""Offline, retryable storage recovery to the authoritative registry scope."""
from __future__ import annotations

import hashlib
import json
import os
import re
import sqlite3
from contextlib import closing
from pathlib import Path

from transfer_storage import StorageMismatch, _regular_file, _safe_component, verify_storage


def _sync_dir(path: Path) -> None:
    fd = os.open(path, os.O_RDONLY | os.O_DIRECTORY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


def recover_storage(*, other_matter: str | None, ciphertext_sha256: str, **scope) -> int:
    """Restore a stopped instance's file and vectors; never resolve its journal.

    Caller holds the exclusive instance lock and has verified registry scope
    against the active journal. The digest must come from a trusted backup.
    Only source/target tags are accepted. A crash leaves a retryable state.
    """
    if not re.fullmatch(r"[0-9a-f]{64}", ciphertext_sha256):
        raise StorageMismatch("Trusted ciphertext SHA-256 required")
    owner = _safe_component(scope["owner"])
    other = _safe_component(scope["other_owner"])
    doc_id = _safe_component(scope["document_id"])
    filename = scope["filename"]
    if not filename or "/" in filename or "\\" in filename:
        raise StorageMismatch("Unsafe filename")
    extension = os.path.splitext(filename)[1]
    if not re.fullmatch(r"(?:\.[A-Za-z0-9_-]{1,32})?", extension):
        raise StorageMismatch("Unsupported extension")
    root = scope["upload_root"].resolve(strict=True)
    for user in {owner, other}:
        directory = root / user
        if directory.is_symlink() or not directory.is_dir():
            raise StorageMismatch("Owner directories must already exist")
    name = doc_id + extension
    expected, alternate = root / owner / name, root / other / name
    if _regular_file(root / name):
        raise StorageMismatch("Legacy file location requires manual recovery")
    found = [p for p in {expected, alternate} if _regular_file(p)]
    if not found or (len(found) == 2 and not os.path.samefile(*found)):
        raise StorageMismatch("Missing or ambiguous document file")
    blob = found[0].read_bytes()
    if hashlib.sha256(blob).hexdigest() != ciphertext_sha256:
        raise StorageMismatch("Ciphertext differs from trusted backup")
    try:
        if len(blob) != scope["size"] + 36 or len(scope["authenticate"](blob)) != scope["size"]:
            raise StorageMismatch("Ciphertext length mismatch")
    except Exception as exc:
        raise StorageMismatch("File authentication failed") from exc
    vector_path = scope["vector_path"]
    if not _regular_file(vector_path):
        raise StorageMismatch("Vector database is missing")
    desired = (owner, scope["matter"] or "")
    allowed = {desired, (other, other_matter or "")}
    with closing(sqlite3.connect(vector_path.resolve().as_uri() + "?mode=rw", uri=True)) as db:
        db.execute("PRAGMA synchronous=FULL")
        with db:
            db.execute("BEGIN IMMEDIATE")
            count = 0
            for user, matter, payload in db.execute(
                "SELECT user_id,matter_id,metadata FROM chunks WHERE document_id=?", (doc_id,)
            ):
                meta = json.loads(payload)
                pair = (user, matter or "")
                if pair not in allowed or meta.get("document_id") != doc_id or (
                    meta.get("user_id"), meta.get("matter_id") or ""
                ) != pair:
                    raise StorageMismatch("Unexpected vector scope; refusing recovery")
                count += 1
            if scope["indexed"] and not count:
                raise StorageMismatch("Indexed document has no vector chunks")
            db.execute(
                "UPDATE chunks SET user_id=?,matter_id=?,metadata=json_set(metadata,"
                "'$.user_id',?,'$.matter_id',?) WHERE document_id=?",
                (*desired, *desired, doc_id),
            )
    # A hard link never overwrites a destination. If interrupted between link
    # and unlink, the next run accepts only two names of the same inode.
    if alternate != expected and _regular_file(alternate):
        if not _regular_file(expected):
            os.link(alternate, expected, follow_symlinks=False)
        if not os.path.samefile(alternate, expected):
            raise StorageMismatch("Conflicting destination file")
        with expected.open("rb") as f:
            os.fsync(f.fileno())
        _sync_dir(expected.parent)
        alternate.unlink()
        _sync_dir(alternate.parent)
    return verify_storage(**scope)
