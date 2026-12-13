import hashlib
import json
import os
import sqlite3
from contextlib import closing
from unittest.mock import patch

import pytest

from recover_transfer_storage import recover_storage
from test_transfer_storage import storage  # noqa: F401
from transfer_storage import StorageMismatch


def interrupted(storage):
    args, original = storage
    digest = hashlib.sha256(original.read_bytes()).hexdigest()
    moved = args["upload_root"] / "bob" / original.name
    original.rename(moved)
    with closing(sqlite3.connect(args["vector_path"])) as db, db:
        db.execute("UPDATE chunks SET user_id='bob',matter_id='new',"
                   "metadata=json_set(metadata,'$.user_id','bob','$.matter_id','new')")
    return args, original, moved, digest


def test_restore_interrupted_transfer_and_retry(storage):
    args, original, moved, digest = interrupted(storage)
    assert recover_storage(other_matter="new", ciphertext_sha256=digest, **args) == 2
    assert original.exists() and not moved.exists()
    assert hashlib.sha256(original.read_bytes()).hexdigest() == digest
    assert recover_storage(other_matter="new", ciphertext_sha256=digest, **args) == 2


def test_crash_between_vector_commit_and_file_link(storage):
    args, original, moved, digest = interrupted(storage)
    with patch("recover_transfer_storage.os.link", side_effect=OSError("interrupted")):
        with pytest.raises(OSError, match="interrupted"):
            recover_storage(other_matter="new", ciphertext_sha256=digest, **args)
    assert moved.exists() and not original.exists()
    assert recover_storage(other_matter="new", ciphertext_sha256=digest, **args) == 2


def test_resume_after_link_before_unlink(storage):
    args, original, moved, digest = interrupted(storage)
    os.link(moved, original)
    assert recover_storage(other_matter="new", ciphertext_sha256=digest, **args) == 2
    assert original.exists() and not moved.exists()


def test_distinct_duplicate_refused(storage):
    args, original, moved, digest = interrupted(storage)
    original.write_bytes(moved.read_bytes())
    with pytest.raises(StorageMismatch, match="ambiguous"):
        recover_storage(other_matter="new", ciphertext_sha256=digest, **args)
    assert original.exists() and moved.exists()


def test_wrong_backup_digest_refused(storage):
    args, original, moved, _ = interrupted(storage)
    with pytest.raises(StorageMismatch, match="trusted backup"):
        recover_storage(other_matter="new", ciphertext_sha256="0" * 64, **args)
    assert moved.exists() and not original.exists()


def test_foreign_vector_scope_rolls_back(storage):
    args, original, moved, digest = interrupted(storage)
    with closing(sqlite3.connect(args["vector_path"])) as db, db:
        db.execute("UPDATE chunks SET user_id='mallory',metadata=? WHERE collection='b'",
                   (json.dumps(dict(document_id="doc", user_id="mallory", matter_id="new")),))
    with pytest.raises(StorageMismatch, match="Unexpected vector scope"):
        recover_storage(other_matter="new", ciphertext_sha256=digest, **args)
    with closing(sqlite3.connect(args["vector_path"])) as db:
        assert db.execute("SELECT user_id FROM chunks WHERE collection='a'").fetchone() == ("bob",)
    assert moved.exists() and not original.exists()
