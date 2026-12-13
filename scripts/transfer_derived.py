"""Offline inventory of known derived references and source-rollback finalization."""

from datetime import UTC, datetime

from app.models.transfer_journal import DocumentTransfer
from app.rls import rls_bypass
from sqlalchemy import MetaData, Table, Text, cast, func, or_, select, update

# Direct IDs use equality. JSON fields use a conservative substring match:
# a false positive requires manual review rather than silently releasing data.
_DIRECT = {"contract_analysis_runs": ("document_id",), "review_cells": ("document_id",)}
_JSON = {
    "review_tables": ("document_ids",),
    "review_runs": ("scope",),
    "chat_messages": ("citations", "strategy", "stats"),
    "deep_research_runs": ("scope", "result", "plan"),
    "workflows": ("steps",),
    "workflow_versions": ("steps",),
    "workflow_runs": ("input_document_ids", "steps"),
    "workflow_step_runs": ("input_document_ids", "produced_ids", "output"),
}


class FinalizationRefused(RuntimeError):
    """Recovery cannot safely be marked complete."""


def reference_counts(db, document_id: str) -> dict[str, int]:
    """Count known structured references, not the contents of derived work.

    Run offline under explicit operator scope. Missing tables or columns are
    errors, not zero references. Free text and encrypted payloads are not
    provenance-traceable by this check and need independent operator review.
    """
    if not rls_bypass.get():
        raise PermissionError("Explicit operator scope required")
    if not document_id:
        raise ValueError("Document ID required")
    connection = db.connection()
    if connection.dialect.name == "postgresql":
        if connection.exec_driver_sql("SELECT app_rls_bypassed()").scalar_one() is not True:
            raise FinalizationRefused("Database operator scope not active")
    metadata = MetaData()
    counts = {}
    for name, columns in {**_DIRECT, **_JSON}.items():
        table = Table(name, metadata, autoload_with=connection)
        if name in _DIRECT:
            predicates = [table.c[column] == document_id for column in columns]
        else:
            predicates = [cast(table.c[column], Text).contains(document_id, autoescape=True)
                          for column in columns]
        counts[name] = int(db.execute(select(func.count()).select_from(table).where(
            or_(*predicates)
        )).scalar_one())
    return counts


def finalize_source_rollback(db, operation, *, actual_scope, reviewed: bool,
                             verify, counts: dict[str, int]) -> None:
    """Mark only a verified source rollback terminal in the caller's transaction.

    Caller holds the offline instance lock and locks the journal/registry rows.
    No new-owner finalization, data reassignment, or deletion is performed.
    """
    if not rls_bypass.get():
        raise PermissionError("Explicit operator scope required")
    if not reviewed:
        raise FinalizationRefused("Untracked content must be independently reviewed")
    if actual_scope != (operation.source_owner, operation.source_matter or None):
        raise FinalizationRefused("Only original-scope rollback is supported")
    if (set(counts) != set(_DIRECT) | set(_JSON)
            or any(type(value) is not int or value != 0 for value in counts.values())):
        raise FinalizationRefused("Derived references require manual reconciliation")
    if operation.active_document_id != operation.document_id or operation.state not in {
        "prepared", "vectors_applied", "file_applied", "recovery_required"
    }:
        raise FinalizationRefused("Operation is not an unfinished transfer")
    verify()
    result = db.execute(update(DocumentTransfer).where(
        DocumentTransfer.id == operation.id,
        DocumentTransfer.active_document_id == operation.document_id,
        DocumentTransfer.revision == operation.revision,
        DocumentTransfer.state == operation.state,
    ).values(state="rolled_back", active_document_id=None,
             revision=operation.revision + 1, updated_at=datetime.now(UTC).replace(tzinfo=None)))
    if result.rowcount != 1:
        raise FinalizationRefused("Transfer changed during verification")
