"""Exercise folder mutations with real registry models and version counters."""

import json
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier

import pytest
from sqlalchemy import create_engine
from sqlalchemy.exc import OperationalError
from sqlalchemy.orm import sessionmaker

from app.models.registry import DocumentFolderRow, DocumentRegistryRow, SharedVersion
from app.services.folder_transactions import edit_folder, move_document_folder
from app.services.registry_concurrency import RegistryConflict, lock_expected_rows
from app.services.shared_versions import _bump_sync

VERSION = "document_registry"


@pytest.fixture
def sessions(tmp_path):
    engine = create_engine(f"sqlite:///{tmp_path / 'registry.db'}")
    for model in (DocumentFolderRow, DocumentRegistryRow, SharedVersion):
        model.__table__.create(engine)
    factory = sessionmaker(bind=engine, autoflush=False)
    with factory() as db:
        db.add(DocumentRegistryRow(id="a", user_id="alice", data={
            "id": "a", "user_id": "alice", "matter_id": None,
            "folder_path": "/Cases", "chunk_count": 7,
        }))
        db.commit()
    yield factory
    engine.dispose()


def test_folder_change_and_version_commit_together(sessions):
    with sessions() as db:
        assert edit_folder(db, "alice", "/Cases", remove=False)
        assert _bump_sync(db, VERSION) == 1
        db.commit()
    with sessions() as db:
        assert edit_folder(db, "alice", "/Cases", remove=True)
        assert _bump_sync(db, VERSION) == 2
        db.commit()
    with sessions() as db:
        assert db.get(SharedVersion, VERSION).version == 2
        assert db.get(DocumentFolderRow, "alice").folders == []
        assert db.get(DocumentRegistryRow, "a").data["folder_path"] is None


def test_failed_version_write_rolls_back_folder_and_document(sessions):
    with sessions() as db:
        edit_folder(db, "alice", "/Cases", remove=False)
        _bump_sync(db, VERSION)
        db.commit()
    SharedVersion.__table__.drop(sessions.kw["bind"])
    with sessions() as db, pytest.raises(OperationalError):
        edit_folder(db, "alice", "/Cases", remove=True)
        _bump_sync(db, VERSION)
        db.commit()
    with sessions() as db:
        assert db.get(DocumentFolderRow, "alice").folders == ["/Cases"]
        assert db.get(DocumentRegistryRow, "a").data["folder_path"] == "/Cases"


def test_folder_move_invalidates_stale_registry_writer(sessions):
    def serialize(row):
        return json.dumps(row.data, sort_keys=True)

    with sessions() as db:
        expected = serialize(db.get(DocumentRegistryRow, "a"))
    with sessions() as db:
        assert move_document_folder(db, "alice", "a", "/New") == (True, True)
        _bump_sync(db, VERSION)
        db.commit()
    with sessions() as db, pytest.raises(RegistryConflict):
        lock_expected_rows(db, DocumentRegistryRow, {"a": expected}, {"a"}, serialize)
    with sessions() as db:
        assert db.get(DocumentRegistryRow, "a").data["folder_path"] == "/New"
        assert db.get(SharedVersion, VERSION).version == 1


def test_concurrent_first_folder_edits_commit_two_versions(sessions):
    barrier = Barrier(2)

    def create(path):
        barrier.wait(timeout=5)
        with sessions() as db:
            assert edit_folder(db, "alice", path, remove=False)
            version = _bump_sync(db, VERSION)
            db.commit()
            return version

    with ThreadPoolExecutor(max_workers=2) as pool:
        assert sorted(pool.map(create, ("/One", "/Two"))) == [1, 2]
    with sessions() as db:
        assert set(db.get(DocumentFolderRow, "alice").folders) == {"/One", "/Two"}
        assert db.get(SharedVersion, VERSION).version == 2
