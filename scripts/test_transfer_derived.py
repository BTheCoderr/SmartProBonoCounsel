from datetime import UTC, datetime
from unittest.mock import Mock

import pytest
from sqlalchemy import Column, Integer, MetaData, String, Table, create_engine
from sqlalchemy.orm import sessionmaker

from app.models.transfer_journal import DocumentTransfer
from app.rls import rls_bypass
from transfer_derived import FinalizationRefused, finalize_source_rollback, reference_counts

TABLES = {
    "contract_analysis_runs": ("document_id",), "review_cells": ("document_id",),
    "review_tables": ("document_ids",), "review_runs": ("scope",),
    "chat_messages": ("citations", "strategy", "stats"),
    "deep_research_runs": ("scope", "result", "plan"), "workflows": ("steps",),
    "workflow_versions": ("steps",), "workflow_runs": ("input_document_ids", "steps"),
    "workflow_step_runs": ("input_document_ids", "produced_ids", "output"),
}


@pytest.fixture
def setup(tmp_path):
    engine = create_engine(f"sqlite:///{tmp_path / 'derived.db'}")
    metadata = MetaData()
    for name, cols in TABLES.items():
        Table(name, metadata, Column("id", Integer, primary_key=True),
              *(Column(col, String) for col in cols))
    metadata.create_all(engine)
    DocumentTransfer.__table__.create(engine)
    sessions = sessionmaker(bind=engine)
    now = datetime.now(UTC).replace(tzinfo=None)
    with sessions() as db:
        db.add(DocumentTransfer(id="op", document_id="doc-123", active_document_id="doc-123",
               source_owner="alice", target_owner="bob", state="recovery_required",
               revision=2, created_at=now, updated_at=now))
        db.commit()
    token = rls_bypass.set(True)
    try:
        yield sessions, metadata
    finally:
        rls_bypass.reset(token)
        engine.dispose()


def test_known_references_across_tables(setup):
    sessions, metadata = setup
    with sessions() as db:
        for name, cols in TABLES.items():
            value = "doc-123" if name in ("contract_analysis_runs", "review_cells") else '["doc-123"]'
            db.execute(metadata.tables[name].insert().values(**{cols[0]: value}))
        db.commit()
        assert reference_counts(db, "doc-123") == dict.fromkeys(TABLES, 1)
        assert reference_counts(db, "unrelated") == dict.fromkeys(TABLES, 0)


def test_finalize_only_verified_source_rollback(setup):
    sessions, _ = setup
    verify = Mock()
    with sessions() as db:
        op = db.get(DocumentTransfer, "op")
        finalize_source_rollback(db, op, actual_scope=("alice", None), reviewed=True,
                                 verify=verify, counts=reference_counts(db, "doc-123"))
        db.commit()
    verify.assert_called_once()
    with sessions() as db:
        op = db.get(DocumentTransfer, "op")
        assert (op.state, op.active_document_id, op.revision) == ("rolled_back", None, 3)


@pytest.mark.parametrize("case", ["target", "references", "unreviewed", "missing-count", "verify-failed"])
def test_refused_finalization_preserves_journal(setup, case):
    sessions, metadata = setup
    with sessions() as db:
        op = db.get(DocumentTransfer, "op")
        if case == "references":
            db.execute(metadata.tables["review_cells"].insert().values(document_id="doc-123"))
        counts = reference_counts(db, "doc-123")
        if case == "missing-count":
            counts.pop("chat_messages")
        verify = Mock(side_effect=FinalizationRefused("bad storage") if case == "verify-failed" else None)
        with pytest.raises(FinalizationRefused):
            finalize_source_rollback(db, op, actual_scope=("bob" if case == "target" else "alice", None),
                                     reviewed=case != "unreviewed", verify=verify, counts=counts)
        assert op.state == "recovery_required" and op.active_document_id == "doc-123"
        if case != "verify-failed":
            verify.assert_not_called()


def test_missing_table_fails_closed(setup):
    sessions, metadata = setup
    with sessions() as db:
        metadata.tables["chat_messages"].drop(db.connection())
        with pytest.raises(Exception, match="chat_messages"):
            reference_counts(db, "doc-123")


def test_operator_scope_required(setup):
    sessions, _ = setup
    token = rls_bypass.set(False)
    try:
        with sessions() as db, pytest.raises(PermissionError):
            reference_counts(db, "doc-123")
    finally:
        rls_bypass.reset(token)
