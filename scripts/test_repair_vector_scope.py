import json
import sqlite3
from contextlib import closing

import pytest

from repair_vector_scope import repair


@pytest.fixture
def scope_files(tmp_path):
    source = tmp_path / "source.sqlite3"
    manifest = tmp_path / "registry.json"
    destination = tmp_path / "repaired.sqlite3"
    with closing(sqlite3.connect(source)) as db, db:
        db.execute(
            "CREATE TABLE chunks(collection,chunk_id,document_id,user_id,matter_id,"
            "text,metadata,embedding,PRIMARY KEY(collection,chunk_id))"
        )
        for model in ("a", "b"):
            db.execute("INSERT INTO chunks VALUES (?,?,?,?,?,?,?,?)", (
                model, "chunk", "doc", "wrong", "wrong-matter", "private text",
                json.dumps({"document_id": "doc", "user_id": "wrong", "matter_id": "wrong-matter"}),
                b"embedding",
            ))
    row = {"id": "doc", "user_id": "alice", "matter_id": None}
    manifest.write_text(json.dumps([{**row, "data": row}]))
    return source, manifest, destination


def test_repair_preserves_source_and_content(scope_files):
    source, manifest, destination = scope_files
    original = source.read_bytes()
    assert repair(source, manifest, destination) == {"chunks": 2, "repaired": 2}
    assert source.read_bytes() == original
    with closing(sqlite3.connect(destination)) as db:
        rows = db.execute("SELECT user_id,matter_id,text,embedding,metadata FROM chunks").fetchall()
    for owner, matter, text, embedding, meta in rows:
        assert (owner, matter, text, embedding) == ("alice", "", "private text", b"embedding")
        assert json.loads(meta)["user_id"] == "alice"
    assert repair(destination, manifest, destination.with_name("second.sqlite3"))["repaired"] == 0


def test_orphan_refuses_publication(scope_files):
    source, manifest, destination = scope_files
    manifest.write_text("[]")
    with pytest.raises(ValueError, match="Orphaned"):
        repair(source, manifest, destination)
    assert not destination.exists()


def test_conflicting_registry_refuses_publication(scope_files):
    source, manifest, destination = scope_files
    rows = json.loads(manifest.read_text())
    rows[0]["data"]["user_id"] = "bob"
    manifest.write_text(json.dumps(rows))
    with pytest.raises(ValueError, match="conflicting"):
        repair(source, manifest, destination)
    assert not destination.exists()


def test_no_overwrite(scope_files):
    source, manifest, destination = scope_files
    destination.write_bytes(b"existing")
    with pytest.raises(FileExistsError):
        repair(source, manifest, destination)
    assert destination.read_bytes() == b"existing"


def test_wrong_document_metadata_refuses_publication(scope_files):
    source, manifest, destination = scope_files
    with closing(sqlite3.connect(source)) as db, db:
        db.execute("UPDATE chunks SET metadata=json_set(metadata,'$.document_id','other')")
    with pytest.raises(ValueError, match="verification failed"):
        repair(source, manifest, destination)
    assert not destination.exists()
