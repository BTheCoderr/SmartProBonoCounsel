"""Read-only validation of offline document transfer storage."""
from __future__ import annotations

import json
import os
import re
import sqlite3
import stat
from collections.abc import Callable
from contextlib import closing
from pathlib import Path


class StorageMismatch(RuntimeError):
    """The recovery snapshot is not safe to mark resolved."""


def _safe_component(value: str) -> str:
    if not isinstance(value, str) or not re.fullmatch(r"[A-Za-z0-9_-]{1,64}", value):
        raise StorageMismatch("Unsafe document or owner identifier")
    return value


def _regular_file(path: Path) -> bool:
    try:
        mode = path.lstat().st_mode
    except FileNotFoundError:
        return False
    if not stat.S_ISREG(mode):
        raise StorageMismatch("Expected a regular file, not a link or directory")
    return True


def verify_storage(
    *,
    upload_root: Path,
    vector_path: Path,
    document_id: str,
    filename: str,
    owner: str,
    matter: str | None,
    other_owner: str,
    size: int,
    indexed: bool,
    authenticate: Callable[[bytes], bytes],
) -> int:
    """Check a stopped instance's files and all SQLite model collections.

    The caller must supply an authenticated decryption function that rejects
    legacy plaintext, and authoritative registry fields, not user input.
    No files or database rows are modified. The result is a chunk count,
    not a proof that every expected chunk or other derived record exists.
    """
    doc_id = _safe_component(document_id)
    owner = _safe_component(owner)
    other_owner = _safe_component(other_owner)
    if not isinstance(filename, str) or not filename or '/' in filename or '\\' in filename:
        raise StorageMismatch("Unsafe document filename")
    extension = os.path.splitext(filename)[1]
    if not re.fullmatch(r"(?:\.[A-Za-z0-9_-]{1,32})?", extension):
        raise StorageMismatch("Unsupported file extension")
    if not isinstance(size, int) or size < 0:
        raise StorageMismatch("Invalid registry file size")
    root = upload_root.resolve(strict=True)
    if not root.is_dir():
        raise StorageMismatch("Upload root is not a directory")
    name = doc_id + extension
    for user in {owner, other_owner}:
        directory = root / user
        if directory.is_symlink() or (directory.exists() and not directory.is_dir()):
            raise StorageMismatch("Invalid owner directory")
    expected = root / owner / name
    alternatives = {root / name, root / other_owner / name} - {expected}
    if any(_regular_file(path) for path in alternatives):
        raise StorageMismatch("Duplicate or misplaced document file")
    if not _regular_file(expected):
        raise StorageMismatch("Authoritative owner file is missing")
    try:
        # The format uses an eight-byte header, twelve-byte nonce and
        # sixteen-byte authentication tag; reject unexpected sizes early.
        if expected.stat().st_size != size + 36:
            raise StorageMismatch("Ciphertext length does not match registry")
        if len(authenticate(expected.read_bytes())) != size:
            raise StorageMismatch("Decrypted length does not match registry")
    except StorageMismatch:
        raise
    except Exception as exc:
        raise StorageMismatch("File authentication failed") from exc

    if not _regular_file(vector_path):
        raise StorageMismatch("Vector database is missing")
    uri = vector_path.resolve(strict=True).as_uri() + "?mode=ro"
    count = 0
    with closing(sqlite3.connect(uri, uri=True)) as db:
        for row in db.execute(
            "SELECT user_id,matter_id,metadata FROM chunks WHERE document_id=?",
            (doc_id,),
        ):
            row_owner, row_matter, payload = row
            try:
                meta = json.loads(payload)
                valid = (
                    row_owner == owner and (row_matter or "") == (matter or "")
                    and meta.get("document_id") == doc_id
                    and meta.get("user_id") == owner
                    and (meta.get("matter_id") or "") == (matter or "")
                )
            except (ValueError, TypeError, AttributeError):
                valid = False
            if not valid:
                raise StorageMismatch("Vector ownership metadata disagrees with registry")
            count += 1
        if indexed and count == 0:
            raise StorageMismatch("Indexed document has no vector chunks")
    return count
