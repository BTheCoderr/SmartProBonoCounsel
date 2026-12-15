"""Operator-only transfer journal. No storage side effects or HTTP entrypoints."""

from datetime import UTC, datetime
from uuid import uuid4

from sqlalchemy import select, update
from sqlalchemy.exc import IntegrityError

from app.models.transfer_journal import DocumentTransfer
from app.rls import rls_bypass

_TERMINAL = frozenset({"committed", "rolled_back"})
_NEXT = {
    "prepared": {"vectors_applied", "recovery_required"},
    "vectors_applied": {"file_applied", "recovery_required"},
    "file_applied": {"committed", "recovery_required"},
    "recovery_required": {"rolled_back", "committed"},
}


class TransferConflict(RuntimeError):
    """A competing operation or stale journal revision."""


def _operator() -> None:
    if not rls_bypass.get():
        raise PermissionError("Explicit operator scope required")


def _now() -> datetime:
    return datetime.now(UTC).replace(tzinfo=None)


class TransferJournal:
    def __init__(self, sessions):
        self._sessions = sessions

    def begin(
        self,
        document_id: str,
        source_owner: str,
        target_owner: str,
        source_matter: str | None,
        target_matter: str | None,
    ) -> str:
        _operator()
        for value in (document_id, source_owner, target_owner):
            if not isinstance(value, str) or not value or len(value) > 64:
                raise ValueError("Invalid document or owner ID")
        for value in (source_matter, target_matter):
            if value is not None and (not isinstance(value, str) or not value or len(value) > 36):
                raise ValueError("Invalid matter ID")
        if (source_owner, source_matter) == (target_owner, target_matter):
            raise ValueError("Transfer does not change scope")
        operation = str(uuid4())
        now = _now()
        with self._sessions() as db:
            db.add(
                DocumentTransfer(
                    id=operation,
                    document_id=document_id,
                    active_document_id=document_id,
                    source_owner=source_owner,
                    target_owner=target_owner,
                    source_matter=source_matter,
                    target_matter=target_matter,
                    state="prepared",
                    revision=0,
                    created_at=now,
                    updated_at=now,
                )
            )
            try:
                db.commit()
            except IntegrityError as exc:
                raise TransferConflict("A transfer is already active or intent is invalid") from exc
        return operation

    def pending(self) -> list[dict]:
        _operator()
        with self._sessions() as db:
            rows = db.execute(
                select(DocumentTransfer)
                .where(DocumentTransfer.active_document_id.is_not(None))
                .order_by(DocumentTransfer.created_at)
            ).scalars()
            return [
                {col.name: getattr(row, col.name) for col in DocumentTransfer.__table__.columns}
                for row in rows
            ]

    def advance(self, operation: str, *, state: str, revision: int, target: str) -> int:
        """CAS progress; callers must verify the external side effect first."""
        _operator()
        if target not in _NEXT.get(state, set()):
            raise ValueError("Invalid transfer transition")
        changes = {"state": target, "revision": revision + 1, "updated_at": _now()}
        if target in _TERMINAL:
            changes["active_document_id"] = None
        with self._sessions() as db:
            result = db.execute(
                update(DocumentTransfer)
                .where(
                    DocumentTransfer.id == operation,
                    DocumentTransfer.state == state,
                    DocumentTransfer.revision == revision,
                    DocumentTransfer.active_document_id.is_not(None),
                )
                .values(**changes)
            )
            if result.rowcount != 1:
                raise TransferConflict("Transfer state changed; reload before proceeding")
            db.commit()
        return revision + 1
