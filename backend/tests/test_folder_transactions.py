from concurrent.futures import ThreadPoolExecutor
from threading import Barrier

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.models.registry import DocumentFolderRow, DocumentRegistryRow
from app.services.folder_transactions import edit_folder, move_document_folder


@pytest.fixture
def sessions(tmp_path):
    engine = create_engine(f"sqlite:///{tmp_path / 'folders.db'}")
    DocumentFolderRow.__table__.create(engine)
    DocumentRegistryRow.__table__.create(engine)
    factory = sessionmaker(bind=engine)
    with factory() as db:
        db.add_all([DocumentRegistryRow(id=doc, user_id=owner, data={
            "id": doc, "user_id": owner, "matter_id": None,
            "folder_path": path, "chunk_count": 7,
        }) for doc, owner, path in (("a", "alice", "/Cases/Sub"),
            ("b", "bob", "/Cases"), ("c", "alice", "/Cases2"))])
        db.commit()
    yield factory
    engine.dispose()


def test_concurrent_first_folder_create_preserves_both(sessions):
    barrier = Barrier(2)

    def create(path):
        barrier.wait(timeout=5)
        with sessions() as db:
            assert edit_folder(db, "alice", path, remove=False)
            db.commit()

    with ThreadPoolExecutor(max_workers=2) as pool:
        list(pool.map(create, ("/A", "/B")))
    with sessions() as db:
        assert set(db.get(DocumentFolderRow, "alice").folders) == {"/A", "/B"}


def test_delete_only_updates_matching_owner_and_path(sessions):
    with sessions() as db:
        edit_folder(db, "alice", "/Cases", remove=False)
        edit_folder(db, "alice", "/Cases", remove=True)
        db.commit()
    with sessions() as db:
        assert db.get(DocumentFolderRow, "alice").folders == []
        assert db.get(DocumentRegistryRow, "a").data["folder_path"] is None
        assert db.get(DocumentRegistryRow, "a").data["chunk_count"] == 7
        assert db.get(DocumentRegistryRow, "b").data["folder_path"] == "/Cases"
        assert db.get(DocumentRegistryRow, "c").data["folder_path"] == "/Cases2"


def test_failure_rolls_back_folder_and_document_changes(sessions):
    with sessions() as db:
        edit_folder(db, "alice", "/Cases", remove=False)
        row = db.get(DocumentRegistryRow, "c")
        row.data = {**row.data, "user_id": "bob"}
        db.commit()
    with sessions() as db, pytest.raises(ValueError, match="metadata mismatch"):
        edit_folder(db, "alice", "/Cases", remove=True)
    with sessions() as db:
        assert db.get(DocumentFolderRow, "alice").folders == ["/Cases"]
        assert db.get(DocumentRegistryRow, "a").data["folder_path"] == "/Cases/Sub"


def test_move_updates_only_selected_document(sessions):
    with sessions() as db:
        assert move_document_folder(db, "alice", "b", "/No") == (False, False)
        assert move_document_folder(db, "alice", "a", "/New") == (True, True)
        assert move_document_folder(db, "alice", "a", "/New") == (True, False)
        db.commit()
    with sessions() as db:
        assert db.get(DocumentRegistryRow, "a").data["folder_path"] == "/New"
        assert db.get(DocumentRegistryRow, "b").data["folder_path"] == "/Cases"
