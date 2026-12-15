"""Where the document registry is persisted.

Two stores with one interface:

- ``JsonRegistryStore`` — ``index.json`` / ``folders.json`` in the upload
  directory: the historical layout, still used by a service built without a
  database (unit tests) and as the source of a one-time import.
- ``DatabaseRegistryStore`` — the ``document_registry`` / ``document_folders``
  tables, written incrementally (only rows that changed) in one transaction,
  with a shared version counter so every process notices a change another
  made. This is what the running app uses; ``DocumentService.use_database_store``
  switches to it at startup and imports ``index.json`` the first time.

The stores are synchronous: the registry is mutated and saved from
synchronous service code, as the JSON file always was. The database store
uses the sync engine; each save is a few small statements.
"""

from __future__ import annotations

import json
import logging
import os
import tempfile
import time
from datetime import UTC, datetime
from typing import Any

from app.models.schemas import Document
from app.services.registry_concurrency import reserve_registry_write

logger = logging.getLogger(__name__)

REGISTRY_VERSION = "document_registry"


def document_json(doc: Document) -> str:
    """A canonical serialisation, used to tell a changed document from an
    unchanged one without comparing objects field by field."""
    return json.dumps(doc.model_dump(mode="json"), sort_keys=True, default=str)


class JsonRegistryStore:
    """``index.json`` and ``folders.json`` under the upload directory."""

    shared = False  # one process only: nothing to refresh from

    def __init__(self, upload_dir: str):
        self.upload_dir = upload_dir
        self._version = 0

    @property
    def index_path(self) -> str:
        return os.path.join(self.upload_dir, "index.json")

    @property
    def folders_path(self) -> str:
        return os.path.join(self.upload_dir, "folders.json")

    def load_documents(self) -> dict[str, Document]:
        """Raises on an unreadable file: see DocumentService._load_index."""
        if not os.path.exists(self.index_path):
            return {}
        with open(self.index_path) as f:
            data = json.load(f)
        loaded: dict[str, Document] = {}
        for doc_data in data:
            if "user_id" not in doc_data:  # legacy rows
                doc_data["user_id"] = "legacy"
            doc = Document(**doc_data)
            loaded[doc.id] = doc
        return loaded

    def save_documents(
        self,
        documents: dict[str, Document],
        changed: dict[str, Document],
        removed: set[str],
    ) -> None:
        """The whole file, atomically (temp + rename). Raises OSError/ValueError."""
        tmp_path: str | None = None
        try:
            data = [doc.model_dump(mode="json") for doc in documents.values()]
            os.makedirs(self.upload_dir, exist_ok=True)
            with tempfile.NamedTemporaryFile(
                mode="w", dir=self.upload_dir, suffix=".tmp", delete=False
            ) as f:
                tmp_path = f.name
                json.dump(data, f, default=str)
                f.flush()
                os.fsync(f.fileno())
            os.replace(tmp_path, self.index_path)  # Atomic on POSIX
        except BaseException:
            if tmp_path:
                try:
                    os.unlink(tmp_path)
                except OSError:
                    pass
            raise
        self._version += 1

    def load_folders(self) -> dict[str, list[str]]:
        if not os.path.exists(self.folders_path):
            return {}
        try:
            with open(self.folders_path) as f:
                data = json.load(f)
            if isinstance(data, dict):
                return {u: list(v) for u, v in data.items()}
        except (ValueError, KeyError, OSError) as e:
            logger.error(f"Error loading folders: {e}")
        return {}

    def save_folders(self, folders: dict[str, list[str]]) -> None:
        try:
            os.makedirs(self.upload_dir, exist_ok=True)
            with tempfile.NamedTemporaryFile(
                mode="w", dir=self.upload_dir, suffix=".tmp", delete=False
            ) as f:
                json.dump(folders, f)
                tmp_path = f.name
            os.replace(tmp_path, self.folders_path)
        except (ValueError, KeyError, OSError) as e:
            logger.error(f"Error saving folders: {e}")

    def version(self) -> int:
        return self._version

    def bump(self) -> int:
        return self._version


class DatabaseRegistryStore:
    """The ``document_registry`` / ``document_folders`` tables."""

    shared = True

    def __init__(self, session_factory=None):
        if session_factory is None:
            from app.database import SyncSessionLocal

            session_factory = SyncSessionLocal
        self._sessions = session_factory

    def load_documents(self) -> dict[str, Document]:
        from app.models.registry import DocumentRegistryRow

        with self._sessions() as db:
            rows = db.query(DocumentRegistryRow).all()
            out: dict[str, Document] = {}
            for row in rows:
                try:
                    out[row.id] = Document(**row.data)
                except (ValueError, TypeError) as e:  # a row the schema outgrew
                    logger.error(f"Document registry row {row.id} is unreadable: {e}")
            return out

    def write_owned_document(self, doc: Document, *, expected: str | None) -> str:
        """Insert a new record or update exactly the previously read owner row.

        A stale update never recreates a deleted row or overwrites a newer
        record. PostgreSQL locks the candidate until the transaction commits.
        The caller must already have authorized the owner and matter.
        """
        from app.models.registry import DocumentRegistryRow

        current = document_json(doc)
        with self._sessions() as db:
            reserve_registry_write(db)
            row = (
                db.query(DocumentRegistryRow)
                .filter(DocumentRegistryRow.id == doc.id)
                .with_for_update()
                .one_or_none()
            )
            if expected is None:
                if row is not None:
                    raise ValueError("Document already exists")
                db.add(
                    DocumentRegistryRow(
                        id=doc.id,
                        user_id=doc.user_id,
                        matter_id=doc.matter_id,
                        data=doc.model_dump(mode="json"),
                    )
                )
            else:
                if (
                    row is None
                    or row.user_id != doc.user_id
                    or document_json(Document(**row.data)) != expected
                ):
                    raise ValueError("Document changed concurrently")
                row.data = doc.model_dump(mode="json")
                row.matter_id = doc.matter_id
                row.updated_at = datetime.now(UTC).replace(tzinfo=None)
            _bump(db, REGISTRY_VERSION)
            db.commit()
        return current

    def discard_owned_document(self, doc: Document, *, expected: str) -> bool:
        """Delete an upload's last committed state only if it is unchanged."""
        from app.models.registry import DocumentRegistryRow

        with self._sessions() as db:
            reserve_registry_write(db)
            row = (
                db.query(DocumentRegistryRow)
                .filter(DocumentRegistryRow.id == doc.id)
                .with_for_update()
                .one_or_none()
            )
            if row is None:
                return True
            if (
                row.user_id != doc.user_id
                or document_json(Document(**row.data)) != expected
            ):
                return False
            db.delete(row)
            _bump(db, REGISTRY_VERSION)
            db.commit()
            return True

    def load_visible_documents(
        self,
        user_id: str,
        matter_ids: set[str] | None = None,
        *,
        document_id: str | None = None,
        document_ids: list[str] | None = None,
    ) -> list[Document]:
        """Read only owner/member-matter candidates, not the global registry.

        Matter IDs must come from the caller's server-validated membership
        set. SQL predicates narrow rows before JSON deserialization. The
        duplicated authorization columns must agree with the payload.
        """
        from sqlalchemy import or_

        from app.models.registry import DocumentRegistryRow

        if not user_id:
            raise ValueError("An authenticated user is required")
        if document_id is not None and document_ids is not None:
            raise ValueError("Use one document ID filter")
        if document_ids is not None and not document_ids:
            return []
        with self._sessions() as db:
            visibility = DocumentRegistryRow.user_id == user_id
            if matter_ids:
                shared = DocumentRegistryRow.matter_id.in_(matter_ids)
                if db.get_bind().dialect.name == "postgresql":
                    from sqlalchemy import and_, exists

                    from app.models.matters import MatterMember, MatterWall

                    # The request's membership snapshot is an upper bound,
                    # not proof that membership still exists at query time.
                    shared = and_(
                        shared,
                        exists().where(
                            MatterMember.matter_id == DocumentRegistryRow.matter_id,
                            MatterMember.user_id == user_id,
                        ),
                        ~exists().where(
                            MatterWall.matter_id == DocumentRegistryRow.matter_id,
                            MatterWall.user_id == user_id,
                        ),
                    )
                visibility = or_(visibility, shared)
            query = db.query(DocumentRegistryRow).filter(visibility)
            if document_id is not None:
                query = query.filter(DocumentRegistryRow.id == document_id)
            if document_ids is not None:
                query = query.filter(DocumentRegistryRow.id.in_(document_ids))
            result = []
            for row in query:
                doc = Document(**row.data)
                if (
                    doc.id != row.id
                    or doc.user_id != row.user_id
                    or (doc.matter_id or None) != (row.matter_id or None)
                ):
                    raise ValueError("Document registry authorization metadata mismatch")
                result.append(doc)
            return result

    def save_documents(
        self,
        documents: dict[str, Document],
        changed: dict[str, Document],
        removed: set[str],
        *,
        expected: dict[str, str] | None = None,
    ) -> None:
        """Save a write set atomically, comparing the caller's loaded snapshot.

        The legacy no-snapshot form is retained for trusted import and
        compatibility callers. The running DocumentService supplies expected.
        """
        from sqlalchemy import delete

        from app.models.registry import DocumentRegistryRow

        if not changed and not removed:
            return
        if set(changed) & removed or any(doc.id != doc_id for doc_id, doc in changed.items()):
            raise ValueError("Invalid registry write set")
        now = datetime.now(UTC).replace(tzinfo=None)
        with self._sessions() as db:
            locked = None
            if expected is not None:
                from app.services.registry_concurrency import lock_expected_rows

                locked = lock_expected_rows(
                    db, DocumentRegistryRow, expected, set(changed) | removed,
                    lambda row: document_json(Document(**row.data)),
                )
            for doc_id, doc in changed.items():
                row = locked[doc_id] if locked is not None else db.get(DocumentRegistryRow, doc_id)
                payload = doc.model_dump(mode="json")
                if row is None:
                    db.add(
                        DocumentRegistryRow(
                            id=doc_id,
                            user_id=doc.user_id,
                            matter_id=doc.matter_id,
                            data=payload,
                            updated_at=now,
                        )
                    )
                else:
                    row.user_id = doc.user_id
                    row.matter_id = doc.matter_id
                    row.data = payload
                    row.updated_at = now
            if removed:
                db.execute(delete(DocumentRegistryRow).where(DocumentRegistryRow.id.in_(removed)))
            _bump(db, REGISTRY_VERSION)
            db.commit()

    def load_folders(self) -> dict[str, list[str]]:
        from app.models.registry import DocumentFolderRow

        with self._sessions() as db:
            return {row.user_id: list(row.folders or []) for row in db.query(DocumentFolderRow)}

    def edit_owner_folder(self, user_id: str, path: str, *, remove: bool) -> None:
        from app.services.folder_transactions import edit_folder

        with self._sessions() as db:
            if edit_folder(db, user_id, path, remove=remove):
                _bump(db, REGISTRY_VERSION)
                db.commit()

    def move_owner_document_folder(
        self, user_id: str, doc_id: str, path: str | None
    ) -> bool:
        from app.services.folder_transactions import move_document_folder

        with self._sessions() as db:
            found, changed = move_document_folder(db, user_id, doc_id, path)
            if changed:
                _bump(db, REGISTRY_VERSION)
                db.commit()
            return found

    def load_user_folders(self, user_id: str) -> list[str]:
        from app.models.registry import DocumentFolderRow

        with self._sessions() as db:
            row = db.get(DocumentFolderRow, user_id)
            return list(row.folders or []) if row is not None else []

    def save_folders(
        self, folders: dict[str, list[str]], *, removed: set[str] | None = None
    ) -> None:
        """Upsert only supplied users; absent users are never implicit deletions."""
        from sqlalchemy import delete

        from app.models.registry import DocumentFolderRow

        removed = removed or set()
        if removed.intersection(folders):
            raise ValueError("Cannot update and remove the same folder owner")
        if not folders and not removed:
            return
        now = datetime.now(UTC).replace(tzinfo=None)
        with self._sessions() as db:
            for user_id, paths in folders.items():
                row = db.get(DocumentFolderRow, user_id)
                if row is None:
                    db.add(DocumentFolderRow(user_id=user_id, folders=list(paths), updated_at=now))
                elif list(row.folders or []) != list(paths):
                    row.folders = list(paths)
                    row.updated_at = now
            if removed:
                db.execute(
                    delete(DocumentFolderRow).where(DocumentFolderRow.user_id.in_(removed))
                )
            _bump(db, REGISTRY_VERSION)
            db.commit()

    def version(self) -> int:
        with self._sessions() as db:
            return _version(db, REGISTRY_VERSION)

    def bump(self) -> int:
        with self._sessions() as db:
            value = _bump(db, REGISTRY_VERSION)
            db.commit()
            return value

    def is_empty(self) -> bool:
        from app.models.registry import DocumentFolderRow, DocumentRegistryRow

        with self._sessions() as db:
            return (
                db.query(DocumentRegistryRow.id).first() is None
                and db.query(DocumentFolderRow.user_id).first() is None
            )


# ── Shared version counters ──────────────────────────────────────────────
# Also used by the permission matrix and legal-hold caches (see
# shared_versions.py) so one bump mechanism serves every process-local cache.


def _version(db, name: str) -> int:
    from app.models.registry import SharedVersion

    row = db.get(SharedVersion, name)
    return int(row.version) if row is not None else 0


def _bump(db, name: str) -> int:
    from app.services.shared_versions import _bump_sync

    return _bump_sync(db, name)


def import_json_into_database(
    json_store: JsonRegistryStore, db_store: DatabaseRegistryStore
) -> dict[str, Any]:
    """One-time move of index.json / folders.json into the tables.

    Only when the tables are empty and the files exist. The files are renamed
    (``*.migrated-<timestamp>``), never deleted, so the move can be inspected
    or reversed by hand.
    """
    result = {"documents": 0, "folders": 0, "migrated": False}
    if not db_store.is_empty():
        return result
    has_index = os.path.exists(json_store.index_path)
    has_folders = os.path.exists(json_store.folders_path)
    if not has_index and not has_folders:
        return result
    documents = json_store.load_documents() if has_index else {}
    folders = json_store.load_folders() if has_folders else {}
    db_store.save_documents(documents, dict(documents), set(), expected={})
    if folders:
        db_store.save_folders(folders)
    stamp = time.strftime("%Y%m%d-%H%M%S")
    for path in (json_store.index_path, json_store.folders_path):
        if os.path.exists(path):
            os.replace(path, f"{path}.migrated-{stamp}")
    result.update(documents=len(documents), folders=len(folders), migrated=True)
    logger.info(
        "Document registry moved into the database: %d document(s), %d folder list(s); "
        "index.json kept as index.json.migrated-%s",
        len(documents),
        len(folders),
        stamp,
    )
    return result
