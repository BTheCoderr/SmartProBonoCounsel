"""The document registry in the database: shared between processes.

Each process keeps the registry in memory, saves only what changed, and
picks up what other processes saved through a shared version counter — never
losing an unsaved local change. index.json is imported once and kept.
"""

import json
from datetime import UTC, datetime
from unittest.mock import AsyncMock, patch

import pytest
from app.models.registry import DocumentFolderRow, DocumentRegistryRow, SharedVersion
from app.models.schemas import ConnectorType, Document, DocumentStatus
from app.services.documents import DocumentService, RegistryWriteError
from app.services.registry_store import (
    REGISTRY_VERSION,
    DatabaseRegistryStore,
    JsonRegistryStore,
    import_json_into_database,
)
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker


@pytest.fixture
def sessions(tmp_path):
    """A throwaway SQLite database holding only the registry tables."""
    from app.models.base import Base

    engine = create_engine(f"sqlite:///{tmp_path / 'registry.db'}")
    Base.metadata.create_all(
        engine,
        tables=[
            DocumentRegistryRow.__table__,
            DocumentFolderRow.__table__,
            SharedVersion.__table__,
        ],
    )
    yield sessionmaker(bind=engine, expire_on_commit=False)
    engine.dispose()


def _doc(doc_id: str, user_id: str = "u1", **overrides) -> Document:
    fields = {
        "id": doc_id,
        "user_id": user_id,
        "filename": f"{doc_id}.pdf",
        "content_type": "application/pdf",
        "size": 10,
        "source": ConnectorType.LOCAL,
        "status": DocumentStatus.INDEXED,
        "created_at": datetime(2026, 1, 1, tzinfo=UTC),
        "chunk_count": 3,
    }
    fields.update(overrides)
    return Document(**fields)


def _service(sessions, upload_dir) -> DocumentService:
    with patch("app.services.documents.settings") as mock_settings:
        mock_settings.upload_dir = str(upload_dir)
        return DocumentService(store=DatabaseRegistryStore(sessions))


# ---- store -----------------------------------------------------------------------


def test_save_writes_only_what_changed_and_bumps_the_version(sessions):
    store = DatabaseRegistryStore(sessions)
    a, b = _doc("a"), _doc("b")
    store.save_documents({"a": a, "b": b}, {"a": a, "b": b}, set())
    assert store.version() == 1
    assert set(store.load_documents()) == {"a", "b"}

    b2 = _doc("b", status=DocumentStatus.FAILED)
    store.save_documents({"b": b2}, {"b": b2}, {"a"})
    assert store.version() == 2
    loaded = store.load_documents()
    assert set(loaded) == {"b"} and loaded["b"].status == DocumentStatus.FAILED

    store.save_documents({"b": b2}, {}, set())  # nothing changed: no bump
    assert store.version() == 2


def test_folders_round_trip(sessions):
    store = DatabaseRegistryStore(sessions)
    store.save_folders({"u1": ["/Cases", "/Cases/Smith"], "u2": []})
    assert store.load_folders() == {"u1": ["/Cases", "/Cases/Smith"], "u2": []}
    store.save_folders({"u1": ["/Cases"]})
    assert store.load_folders() == {"u1": ["/Cases"], "u2": []}
    store.save_folders({}, removed={"u2"})
    assert store.load_folders() == {"u1": ["/Cases"]}


def test_independent_registry_writes_preserve_other_owners(sessions):
    first = DatabaseRegistryStore(sessions)
    second = DatabaseRegistryStore(sessions)
    assert first.load_folders() == second.load_folders() == {}
    first.save_folders({"alice": ["/Alice"]})
    second.save_folders({"bob": ["/Bob"]})
    assert first.load_user_folders("alice") == ["/Alice"]
    assert second.load_user_folders("bob") == ["/Bob"]
    first.save_folders({"alice": ["/Updated"]})
    assert second.load_folders() == {"alice": ["/Updated"], "bob": ["/Bob"]}
    second.save_folders({}, removed={"bob"})
    assert first.load_folders() == {"alice": ["/Updated"]}


def test_index_json_is_imported_once_and_kept(sessions, tmp_path):
    json_store = JsonRegistryStore(str(tmp_path))
    (tmp_path / "index.json").write_text(json.dumps([_doc("a").model_dump(mode="json")]), "utf-8")
    (tmp_path / "folders.json").write_text(json.dumps({"u1": ["/Cases"]}), "utf-8")
    db_store = DatabaseRegistryStore(sessions)

    result = import_json_into_database(json_store, db_store)
    assert result["migrated"] is True and result["documents"] == 1 and result["folders"] == 1
    assert set(db_store.load_documents()) == {"a"}
    assert db_store.load_folders() == {"u1": ["/Cases"]}
    assert not (tmp_path / "index.json").exists()
    assert [p.name for p in tmp_path.glob("index.json.migrated-*")]
    assert [p.name for p in tmp_path.glob("folders.json.migrated-*")]

    # A second start finds the tables populated and leaves things alone.
    (tmp_path / "index.json").write_text("[]", "utf-8")
    assert import_json_into_database(json_store, db_store)["migrated"] is False
    assert (tmp_path / "index.json").exists()


# ---- service ---------------------------------------------------------------------


def test_service_persists_through_the_database_and_reloads(sessions, tmp_path):
    svc = _service(sessions, tmp_path)
    svc.documents["a"] = _doc("a")
    svc._save_index()
    assert svc.registry_backend == "database"

    again = _service(sessions, tmp_path)
    assert set(again.documents) == {"a"}
    assert not (tmp_path / "index.json").exists()


def test_two_processes_see_each_others_changes(sessions, tmp_path):
    one = _service(sessions, tmp_path)
    two = _service(sessions, tmp_path)
    one.documents["a"] = _doc("a")
    one._save_index()
    two._last_version_check = 0.0  # the refresh throttle would otherwise wait
    assert "a" in two.documents

    two.documents.pop("a")
    two._save_index()
    one._last_version_check = 0.0
    assert "a" not in one.documents


def test_a_refresh_keeps_an_unsaved_local_change(sessions, tmp_path):
    one = _service(sessions, tmp_path)
    two = _service(sessions, tmp_path)
    one.documents["a"] = _doc("a")
    one.documents["b"] = _doc("b")
    one._save_index()
    two._last_version_check = 0.0
    assert set(two.documents) == {"a", "b"}

    # Process two edits "a" but has not saved; process one deletes "b" and
    # changes "a" as well.
    two._documents["a"].status = DocumentStatus.FAILED
    one.documents.pop("b")
    one.documents["a"].chunk_count = 99
    one._save_index()

    two._last_version_check = 0.0
    docs = two.documents
    assert "b" not in docs  # deleted elsewhere, untouched here: gone
    assert docs["a"].status == DocumentStatus.FAILED  # the unsaved local edit survives
    assert docs["a"].chunk_count == 3  # ...and is not overwritten by the other change
    with pytest.raises(RegistryWriteError):
        two._save_index()
    one._last_version_check = 0.0
    assert one.documents["a"].status == DocumentStatus.INDEXED
    assert one.documents["a"].chunk_count == 99


def test_a_failed_database_write_is_a_registry_write_error(sessions, tmp_path):
    svc = _service(sessions, tmp_path)
    svc.documents["a"] = _doc("a")
    with (
        patch.object(svc._store, "save_documents", side_effect=RuntimeError("db down")),
        pytest.raises(RegistryWriteError),
    ):
        svc._save_index()
    # Nothing is recorded as persisted; the next save retries the row.
    assert "a" not in svc._snapshot


def test_version_counter_row(sessions):
    store = DatabaseRegistryStore(sessions)
    assert store.version() == 0
    assert store.bump() == 1
    with sessions() as db:
        assert db.get(SharedVersion, REGISTRY_VERSION).version == 1


def test_visible_registry_query_never_deserializes_foreign_rows(sessions):
    store = DatabaseRegistryStore(sessions)
    docs = {
        "mine": _doc("mine", "alice"),
        "shared": _doc("shared", "bob", matter_id="matter-1"),
        "private": _doc("private", "bob"),
    }
    store.save_documents(docs, docs, set())
    with sessions() as db:
        # A foreign row that cannot deserialize must not affect Alice's read.
        row = db.get(DocumentRegistryRow, "private")
        row.data = {"invalid": True}
        db.commit()

    assert {d.id for d in store.load_visible_documents("alice")} == {"mine"}
    assert {d.id for d in store.load_visible_documents("alice", {"matter-1"})} == {
        "mine", "shared",
    }
    assert store.load_visible_documents("alice", document_id="private") == []
    assert store.load_visible_documents("alice", set(), document_id="shared") == []


def test_visible_registry_rejects_inconsistent_authorization_metadata(sessions):
    store = DatabaseRegistryStore(sessions)
    doc = _doc("mine", "alice")
    store.save_documents({"mine": doc}, {"mine": doc}, set())
    with sessions() as db:
        row = db.get(DocumentRegistryRow, "mine")
        row.data = {**row.data, "user_id": "bob"}
        db.commit()
    with pytest.raises(ValueError, match="authorization metadata mismatch"):
        store.load_visible_documents("alice")


@pytest.mark.asyncio
async def test_scoped_read_paths_bypass_stale_global_registry(sessions, tmp_path):
    svc = _service(sessions, tmp_path)
    docs = {
        "mine": _doc("mine", "alice"),
        "shared": _doc("shared", "bob", matter_id="matter-1"),
        "private": _doc("private", "bob"),
    }
    svc._store.save_documents(docs, docs, set())
    # The read paths must not refresh or trust this process-global snapshot.
    svc._documents = {"stale": _doc("stale", "alice")}
    with patch.object(svc, "_maybe_refresh", side_effect=AssertionError("global cache read")):
        assert await svc.count_documents("alice") == 1
        assert {d.id for d in await svc.list_documents(
            "alice", accessible_matter_ids={"matter-1"}
        )} == {"mine", "shared"}
        assert set(await svc.get_documents_by_filter(
            "alice", accessible_matter_ids={"matter-1"}
        )) == {"mine", "shared"}
        assert await svc.get_document_text("private", "alice") is None


def test_owned_document_write_rejects_stale_and_foreign_updates(sessions):
    store = DatabaseRegistryStore(sessions)
    original = _doc("a", "alice")
    expected = store.write_owned_document(original, expected=None)
    updated = original.model_copy(update={"chunk_count": 12})
    current = store.write_owned_document(updated, expected=expected)
    with pytest.raises(ValueError, match="changed concurrently"):
        store.write_owned_document(original, expected=expected)
    foreign = updated.model_copy(update={"user_id": "bob"})
    with pytest.raises(ValueError, match="changed concurrently"):
        store.write_owned_document(foreign, expected=current)
    assert not store.discard_owned_document(updated, expected=expected)
    assert store.load_visible_documents("alice")[0].chunk_count == 12
    assert store.discard_owned_document(updated, expected=current)
    with pytest.raises(ValueError, match="changed concurrently"):
        store.write_owned_document(updated, expected=current)


@pytest.mark.asyncio
async def test_upload_record_writes_do_not_flush_unrelated_dirty_cache(sessions, tmp_path):
    svc = _service(sessions, tmp_path)
    unrelated = _doc("other", "bob")
    svc._store.save_documents({"other": unrelated}, {"other": unrelated}, set())
    svc._documents["other"] = unrelated.model_copy(update={"chunk_count": 999})
    upload = _doc("new", "alice", status=DocumentStatus.PROCESSING)
    with patch.object(svc, "_save_index", side_effect=AssertionError("global write")):
        expected = await svc._write_upload_record(upload, None)
        upload.status = DocumentStatus.INDEXED
        # The legacy cache must contain the persisted state, not the live upload.
        assert svc._documents["new"].status == DocumentStatus.PROCESSING
        await svc._write_upload_record(upload, expected)
    assert svc._store.load_visible_documents("bob")[0].chunk_count == 3
    assert svc._store.load_visible_documents("alice")[0].status == DocumentStatus.INDEXED


@pytest.mark.asyncio
async def test_database_delete_only_removes_the_authorized_row(sessions, tmp_path):
    svc = _service(sessions, tmp_path)
    docs = {"mine": _doc("mine", "alice"), "private": _doc("private", "bob")}
    svc._store.save_documents(docs, docs, set())
    svc._documents["private"] = docs["private"].model_copy(update={"chunk_count": 99})
    rag = AsyncMock()
    rag.delete_document.return_value = True
    with (
        patch("app.services.documents.settings") as settings,
        patch("app.services.documents.rag_service", rag),
        patch.object(svc, "_delete_derived_data", AsyncMock()) as derived,
        patch.object(svc, "_save_index", side_effect=AssertionError("global write")),
    ):
        settings.upload_dir = str(tmp_path)
        assert not await svc.delete_document("private", "alice")
        rag.delete_document.assert_not_awaited()
        assert await svc.delete_document("mine", "alice")
        derived.assert_awaited_once_with(["mine"])
    assert svc._store.load_visible_documents("alice") == []
    assert svc._store.load_visible_documents("bob")[0].chunk_count == 3


@pytest.mark.asyncio
async def test_missing_vector_service_keeps_database_record_for_retry(sessions, tmp_path):
    from app.services.documents import DocumentDeletionError

    svc = _service(sessions, tmp_path)
    doc = _doc("mine", "alice")
    svc._store.write_owned_document(doc, expected=None)
    with (
        patch("app.services.documents.rag_service", None),
        patch.object(svc, "_delete_derived_data", AsyncMock()) as derived,
        patch.object(svc, "_save_index", side_effect=AssertionError("global write")),
        pytest.raises(DocumentDeletionError, match="search index"),
    ):
        await svc.delete_document("mine", "alice")
    saved = svc._store.load_visible_documents("alice")[0]
    assert saved.status == DocumentStatus.DELETE_FAILED
    assert saved.metadata["deletion"]["failed_step"] == "vectors"
    derived.assert_not_awaited()


@pytest.mark.asyncio
async def test_database_cross_store_moves_refused_before_mutation(sessions, tmp_path):
    from app.services.documents import DocumentMoveError
    from app.services.offboarding import TransferError, transfer_documents

    svc = _service(sessions, tmp_path)
    mine = _doc("mine", "alice")
    svc._store.write_owned_document(mine, expected=None)
    vectors = AsyncMock()
    with (
        patch("app.services.documents.document_service", svc),
        patch("app.services.vectordb.get_vector_db", return_value=vectors),
        patch.object(svc, "_save_index", side_effect=AssertionError("global write")),
    ):
        assert await svc.move_documents_to_matter([mine], None) == []
        with pytest.raises(DocumentMoveError, match="temporarily unavailable"):
            await svc.move_documents_to_matter([mine], "matter-1")
        with pytest.raises(TransferError, match="temporarily unavailable"):
            await transfer_documents("alice", "bob")
        assert await transfer_documents("nobody", "bob") == 0
    vectors.update_document_matter.assert_not_awaited()
    vectors.update_document_owner.assert_not_awaited()
    assert svc._store.load_visible_documents("alice") == [mine]
    assert svc._store.load_visible_documents("bob") == []


def test_concurrent_version_bumps_never_lose_updates(sessions):
    from concurrent.futures import ThreadPoolExecutor
    from threading import Barrier

    workers = 8
    barrier = Barrier(workers)

    def increment(_):
        barrier.wait(timeout=10)
        return DatabaseRegistryStore(sessions).bump()

    with ThreadPoolExecutor(max_workers=workers) as pool:
        versions = list(pool.map(increment, range(workers)))
    assert sorted(versions) == list(range(1, workers + 1))
    assert DatabaseRegistryStore(sessions).version() == workers


def test_version_increment_rolls_back_with_transaction(sessions):
    from app.services.shared_versions import _bump_sync

    with sessions() as db:
        assert _bump_sync(db, REGISTRY_VERSION) == 1
        db.rollback()
    assert DatabaseRegistryStore(sessions).version() == 0


@pytest.mark.asyncio
async def test_batch_read_and_tree_do_not_use_stale_cache(sessions, tmp_path):
    svc = _service(sessions, tmp_path)
    docs = {
        "mine": _doc("mine", "alice"),
        "shared": _doc("shared", "bob", matter_id="matter-1"),
        "private": _doc("private", "bob"),
    }
    svc._store.save_documents(docs, docs, set())
    svc._documents = {"private": _doc("private", "alice")}
    with patch.object(svc, "_maybe_refresh", side_effect=AssertionError("global cache read")):
        found = await svc.get_documents_by_ids(
            ["shared", "private", "mine", "shared"], "alice", {"matter-1"}
        )
        assert [doc.id for doc in found] == ["shared", "mine", "shared"]
        assert await svc.get_documents_by_ids([], "alice") == []
        assert await svc.get_document_for_read("private", "alice") is None
        assert (await svc.get_document_tree("alice")).total_documents == 1


def test_document_id_filter_is_explicit(sessions):
    store = DatabaseRegistryStore(sessions)
    docs = {"a": _doc("a", "alice"), "b": _doc("b", "alice")}
    store.save_documents(docs, docs, set())
    assert store.load_visible_documents("alice", document_ids=[]) == []
    assert [doc.id for doc in store.load_visible_documents("alice", document_ids=["b"])] == ["b"]
    with pytest.raises(ValueError, match="one document ID filter"):
        store.load_visible_documents("alice", document_id="a", document_ids=["b"])


def test_cached_deletion_cannot_erase_a_concurrent_edit(sessions, tmp_path):
    one = _service(sessions, tmp_path)
    one.documents["a"] = _doc("a")
    one._save_index()
    two = _service(sessions, tmp_path)
    two.documents.pop("a")
    one.documents["a"].chunk_count = 42
    one._save_index()
    two._last_version_check = 0.0
    assert "a" not in two.documents
    with pytest.raises(RegistryWriteError):
        two._save_index()
    assert one._store.load_documents()["a"].chunk_count == 42


def test_cached_edit_cannot_resurrect_deleted_record(sessions, tmp_path):
    one = _service(sessions, tmp_path)
    one.documents["a"] = _doc("a")
    one._save_index()
    two = _service(sessions, tmp_path)
    two.documents["a"].chunk_count = 42
    one.documents.pop("a")
    one._save_index()
    two._last_version_check = 0.0
    assert "a" in two.documents
    with pytest.raises(RegistryWriteError):
        two._save_index()
    assert one._store.load_documents() == {}


def test_folder_mutations_do_not_flush_unrelated_cached_edits(sessions, tmp_path):
    svc = _service(sessions, tmp_path)
    docs = {"a": _doc("a", "alice", folder_path="/Cases/Sub"),
            "b": _doc("b", "bob", folder_path="/Cases")}
    svc._store.save_documents(docs, docs, set())
    svc._documents = {"b": _doc("b", "bob", chunk_count=999)}
    with patch.object(svc, "_save_index", side_effect=AssertionError("global write")):
        assert svc.create_folder("alice", "/Cases") == "/Cases"
        assert svc.move_document("b", "alice", "/Wrong") is False
        assert svc.move_document("a", "alice", "/Cases/New") is True
        assert svc.delete_folder("alice", "/Cases") is True
    stored = svc._store.load_documents()
    assert stored["a"].folder_path is None
    assert stored["b"].folder_path == "/Cases"
    assert stored["b"].chunk_count == 3


def test_concurrent_owned_writes_reject_stale_state(sessions):
    from concurrent.futures import ThreadPoolExecutor
    from threading import Barrier

    store = DatabaseRegistryStore(sessions)
    original = _doc("concurrent")
    expected = store.write_owned_document(original, expected=None)
    barrier = Barrier(2)

    def write(filename):
        barrier.wait(timeout=5)
        try:
            store.write_owned_document(
                original.model_copy(update={"filename": filename}), expected=expected
            )
        except ValueError:
            return False
        return True

    with ThreadPoolExecutor(max_workers=2) as pool:
        assert sorted(pool.map(write, ("one.pdf", "two.pdf"))) == [False, True]
    assert store.load_documents()["concurrent"].filename in {"one.pdf", "two.pdf"}
    assert store.version() == 2
