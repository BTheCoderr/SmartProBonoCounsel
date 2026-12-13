from datetime import UTC, datetime

import pytest
from sqlalchemy import create_engine, event
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import sessionmaker

from app.models.transfer_journal import DocumentTransfer
from app.rls import rls_bypass
from app.services.transfer_gate import PendingTransferError, assert_no_pending_transfers


@pytest.fixture
def sessions(tmp_path):
    engine = create_engine(f"sqlite:///{tmp_path / 'gate.db'}")
    DocumentTransfer.__table__.create(engine)
    yield sessionmaker(bind=engine)
    engine.dispose()


def seed(sessions, *, state, active):
    now = datetime.now(UTC).replace(tzinfo=None)
    with sessions() as db:
        db.add(DocumentTransfer(
            id="operation", document_id="doc", active_document_id=active,
            source_owner="alice", target_owner="bob", state=state,
            revision=0, created_at=now, updated_at=now,
        ))
        db.commit()


def test_empty_journal_allows_startup(sessions):
    assert_no_pending_transfers(sessions)


@pytest.mark.parametrize("state", ["prepared", "vectors_applied", "file_applied", "recovery_required"])
def test_unfinished_transfer_prevents_startup(sessions, state):
    seed(sessions, state=state, active="doc")
    with pytest.raises(PendingTransferError, match="Unfinished document transfer"):
        assert_no_pending_transfers(sessions)
    assert not rls_bypass.get()


@pytest.mark.parametrize("state", ["committed", "rolled_back"])
def test_terminal_transfer_allows_startup(sessions, state):
    seed(sessions, state=state, active=None)
    assert_no_pending_transfers(sessions)


def test_unavailable_journal_fails_closed(sessions):
    DocumentTransfer.__table__.drop(sessions.kw["bind"])
    with pytest.raises(SQLAlchemyError):
        assert_no_pending_transfers(sessions)
    assert not rls_bypass.get()


def test_query_uses_explicit_bypass_and_restores_scope(sessions):
    engine = sessions.kw["bind"]
    observed = []

    @event.listens_for(engine, "before_cursor_execute")
    def check_scope(*args):
        observed.append(rls_bypass.get())

    assert not rls_bypass.get()
    assert_no_pending_transfers(sessions)
    assert observed == [True]
    assert not rls_bypass.get()
