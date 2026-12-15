"""Journaled same-owner matter moves for a stopped local SQLite instance."""

from copy import deepcopy
from datetime import UTC, datetime
from uuid import uuid4

from app.models.registry import DocumentRegistryRow
from app.models.transfer_journal import DocumentTransfer
from app.rls import rls_bypass
from app.services.registry_concurrency import reserve_registry_write
from app.services.shared_versions import _bump_sync
from sqlalchemy import select


class MoveRefused(RuntimeError):
    """An offline move could not be safely started or completed."""


def _now():
    return datetime.now(UTC).replace(tzinfo=None)


def _snapshot(row):
    if row is None or not isinstance(row.data, dict):
        raise MoveRefused("Document registry record missing or invalid")
    data = deepcopy(row.data)
    if (data.get("id"), data.get("user_id"), data.get("matter_id") or None) != (
        row.id, row.user_id, row.matter_id or None
    ):
        raise MoveRefused("Registry authorization fields disagree")
    metadata = data.get("metadata")
    if not isinstance(metadata, dict) or metadata.get("legal_hold") or metadata.get("deletion"):
        raise MoveRefused("Document hold or deletion state prevents move")
    if data.get("status") != "indexed":
        raise MoveRefused("Only fully indexed documents can be moved")
    return data


def move_offline(sessions, document_id, target, *, reviewed, authorize, verify, retag):
    """Caller holds exclusive instance lock throughout, with explicit operator scope.

    Verify and authorize before persisting an intent. The registry remains at
    the source until external storage verifies at the target. Commit the new
    scope, version counter and terminal journal state together. After any
    failure following intent creation the startup gate remains closed.
    Callbacks must be trusted offline operator code, not request handlers.
    """
    if not rls_bypass.get() or not reviewed:
        raise MoveRefused("Explicit operator scope and content review required")
    if target is not None and (not isinstance(target, str) or not target or len(target) > 36):
        raise MoveRefused("Invalid target matter")
    operation_id = str(uuid4())
    with sessions() as db:
        if db.get_bind().dialect.name != "sqlite":
            raise MoveRefused("Only a local SQLite registry is supported")
        reserve_registry_write(db)
        if db.execute(select(DocumentTransfer.id).where(
            DocumentTransfer.active_document_id.is_not(None)
        ).limit(1)).first() is not None:
            raise MoveRefused("Resolve existing pending transfers first")
        row = db.get(DocumentRegistryRow, document_id)
        data = _snapshot(row)
        source = row.matter_id or None
        owner = row.user_id
        if target == source:
            raise MoveRefused("Document already has the requested scope")
        authorize(db, deepcopy(data), target)
        count = verify(deepcopy(data), source)
        if type(count) is not int or count <= 0:
            raise MoveRefused("No verified source chunks")
        now = _now()
        db.add(DocumentTransfer(
            id=operation_id, document_id=document_id, active_document_id=document_id,
            source_owner=owner, target_owner=owner, source_matter=source,
            target_matter=target, state="prepared", revision=0,
            created_at=now, updated_at=now,
        ))
        db.commit()

    # A crash or error here leaves the durable intent and original registry.
    # Recovery can put the vector tags back to the original scope.
    if retag(deepcopy(data), source, target) != count:
        raise MoveRefused("Vector count changed during move; recovery required")
    with sessions() as db:
        reserve_registry_write(db)
        op = db.get(DocumentTransfer, operation_id)
        row = db.get(DocumentRegistryRow, document_id)
        if (op is None or op.active_document_id != document_id or op.document_id != document_id
                or op.state != "prepared" or op.revision != 0
                or (op.source_owner, op.source_matter) != (owner, source)
                or (op.target_owner, op.target_matter) != (owner, target)
                or _snapshot(row) != data):
            raise MoveRefused("Registry or journal changed; recovery required")
        authorize(db, deepcopy(data), target)
        if verify(deepcopy(data), target) != count:
            raise MoveRefused("Target storage verification failed; recovery required")
        row.data = {**data, "matter_id": target}
        row.matter_id = target
        row.updated_at = _now()
        op.state = "committed"
        op.active_document_id = None
        op.revision = 1
        op.updated_at = _now()
        _bump_sync(db, "document_registry")
        db.commit()
    return operation_id, count
