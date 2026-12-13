from concurrent.futures import ThreadPoolExecutor
from threading import Barrier

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.models.transfer_journal import DocumentTransfer
from app.rls import rls_bypass
from app.services.transfer_journal import TransferConflict, TransferJournal


@pytest.fixture
def sessions(tmp_path):
    engine = create_engine(f"sqlite:///{tmp_path / 'journal.db'}")
    DocumentTransfer.__table__.create(engine)
    yield sessionmaker(bind=engine)
    engine.dispose()


@pytest.fixture
def operator():
    token = rls_bypass.set(True)
    try:
        yield
    finally:
        rls_bypass.reset(token)


def test_requires_explicit_operator_scope(sessions):
    journal = TransferJournal(sessions)
    with pytest.raises(PermissionError):
        journal.begin("doc", "alice", "bob", None, None)
    with pytest.raises(PermissionError):
        journal.pending()


def test_restart_and_compare_and_swap(sessions, operator):
    operation = TransferJournal(sessions).begin("doc", "alice", "bob", None, None)
    reopened = TransferJournal(sessions)
    assert reopened.pending()[0]["source_owner"] == "alice"
    assert reopened.advance(operation, state="prepared", revision=0, target="vectors_applied") == 1
    with pytest.raises(TransferConflict):
        reopened.advance(operation, state="prepared", revision=0, target="vectors_applied")
    with pytest.raises(ValueError):
        reopened.advance(operation, state="vectors_applied", revision=1, target="committed")
    assert reopened.advance(operation, state="vectors_applied", revision=1, target="recovery_required") == 2
    assert TransferJournal(sessions).pending()[0]["state"] == "recovery_required"
    reopened.advance(operation, state="recovery_required", revision=2, target="rolled_back")
    assert reopened.pending() == []
    assert reopened.begin("doc", "alice", "carol", None, None) != operation


def test_only_one_active_transfer_under_concurrency(sessions):
    barrier = Barrier(2)

    def attempt(owner):
        token = rls_bypass.set(True)
        try:
            barrier.wait(timeout=5)
            return TransferJournal(sessions).begin("doc", "alice", owner, None, None)
        except TransferConflict:
            return None
        finally:
            rls_bypass.reset(token)

    with ThreadPoolExecutor(max_workers=2) as pool:
        outcomes = list(pool.map(attempt, ("bob", "carol")))
    assert sum(result is not None for result in outcomes) == 1
