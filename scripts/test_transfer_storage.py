import json
import sqlite3
from contextlib import closing

import pytest
from cryptography.hazmat.primitives.ciphers.aead import AESGCM

from transfer_storage import StorageMismatch, verify_storage


@pytest.fixture
def storage(tmp_path):
    root = tmp_path / "uploads"
    (root / "alice").mkdir(parents=True)
    (root / "bob").mkdir()
    key = AESGCM(b"a" * 32)
    magic = b"PARAENC1"
    nonce = b"b" * 12
    plain = b"private legal material"
    path = root / "alice" / "doc.pdf"
    path.write_bytes(magic + nonce + key.encrypt(nonce, plain, magic))

    def authenticate(blob):
        if blob[:8] != magic:
            raise ValueError("not encrypted")
        return key.decrypt(blob[8:20], blob[20:], magic)

    vectors = tmp_path / "vectors.sqlite3"
    with closing(sqlite3.connect(vectors)) as db, db:
        db.execute("CREATE TABLE chunks(collection,document_id,user_id,matter_id,metadata)")
        for model in ("a", "b"):
            db.execute("INSERT INTO chunks VALUES (?,?,?,?,?)", (
                model, "doc", "alice", "matter", json.dumps({
                    "document_id": "doc", "user_id": "alice", "matter_id": "matter",
                }),
            ))
    args = dict(upload_root=root, vector_path=vectors, document_id="doc", filename="x.pdf",
                owner="alice", other_owner="bob", matter="matter", size=len(plain),
                indexed=True, authenticate=authenticate)
    return args, path


def test_consistent_storage_is_read_only(storage):
    args, path = storage
    before = (path.read_bytes(), args["vector_path"].read_bytes())
    assert verify_storage(**args) == 2
    assert before == (path.read_bytes(), args["vector_path"].read_bytes())


def test_misplaced_or_duplicate_file(storage):
    args, path = storage
    duplicate = args["upload_root"] / "bob" / path.name
    duplicate.write_bytes(path.read_bytes())
    with pytest.raises(StorageMismatch, match="Duplicate or misplaced"):
        verify_storage(**args)
    path.unlink()
    with pytest.raises(StorageMismatch, match="Duplicate or misplaced"):
        verify_storage(**args)


def test_corrupt_ciphertext(storage):
    args, path = storage
    data = bytearray(path.read_bytes())
    data[-1] ^= 1
    path.write_bytes(data)
    with pytest.raises(StorageMismatch, match="authentication failed"):
        verify_storage(**args)


def test_wrong_vector_scope_in_second_collection(storage):
    args, _ = storage
    with closing(sqlite3.connect(args["vector_path"])) as db, db:
        db.execute("UPDATE chunks SET user_id='bob' WHERE collection='b'")
    with pytest.raises(StorageMismatch, match="ownership metadata"):
        verify_storage(**args)


def test_missing_indexed_vectors(storage):
    args, _ = storage
    with closing(sqlite3.connect(args["vector_path"])) as db, db:
        db.execute("DELETE FROM chunks")
    with pytest.raises(StorageMismatch, match="no vector chunks"):
        verify_storage(**args)


def test_path_escape_refused(storage):
    args, _ = storage
    args["owner"] = "../outside"
    with pytest.raises(StorageMismatch, match="Unsafe"):
        verify_storage(**args)


def test_symlink_refused(storage):
    args, path = storage
    original = path.with_name("other.pdf")
    path.rename(original)
    path.symlink_to(original)
    with pytest.raises(StorageMismatch, match="regular file"):
        verify_storage(**args)


def test_metadata_mismatch_rejected(storage):
    args, _ = storage
    with closing(sqlite3.connect(args["vector_path"])) as db, db:
        db.execute("UPDATE chunks SET metadata=json_set(metadata,'$.document_id','other')")
    with pytest.raises(StorageMismatch, match="ownership metadata"):
        verify_storage(**args)
