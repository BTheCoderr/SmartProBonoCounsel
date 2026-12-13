"""Fail-closed startup gate for offline transfer recovery."""

from sqlalchemy import select

from app.models.transfer_journal import DocumentTransfer
from app.rls import bypassed


class PendingTransferError(RuntimeError):
    """Startup cannot safely proceed with an unfinished document transfer."""


def assert_no_pending_transfers(sessions) -> None:
    """Check the durable journal before any document or vector maintenance.

    Online transfer creation remains disabled. Operators must stop all workers
    before creating or resolving recovery entries. An inaccessible journal is
    also a startup failure; there is deliberately no exception fallback.
    """
    with bypassed("startup: check for unfinished document transfers"):
        with sessions() as db:
            active = db.execute(
                select(DocumentTransfer.id)
                .where(DocumentTransfer.active_document_id.is_not(None))
                .limit(1)
            ).first()
    if active is not None:
        raise PendingTransferError(
            "Unfinished document transfer detected. Keep Counsel offline and "
            "complete operator recovery before restarting."
        )
