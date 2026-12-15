import sqlite3
from contextlib import closing
from unittest.mock import Mock

import pytest
from app.models.base import Base
from app.models.registry import DocumentRegistryRow, SharedVersion
from app.models.transfer_journal import DocumentTransfer
from app.rls import rls_bypass
from offline_matter_move import MoveRefused, move_offline
from sqlalchemy import create_engine, select
from sqlalchemy.exc import OperationalError
from sqlalchemy.orm import sessionmaker


@pytest.fixture
def setup(tmp_path):
    engine = create_engine(f"sqlite:///{tmp_path / 'registry.db'}")
    Base.metadata.create_all(engine, tables=[
        DocumentRegistryRow.__table__, DocumentTransfer.__table__, SharedVersion.__table__,
    ])
    sessions = sessionmaker(bind=engine)
    with sessions() as db:
        db.add(DocumentRegistryRow(id="doc", user_id="alice", matter_id="source", data={
            "id": "doc", "user_id": "alice", "matter_id": "source", "status": "indexed",
            "metadata": {}, "filename": "memo.pdf", "chunk_count": 2,
        }))
        db.commit()
    vectors = tmp_path / "vectors.db"
    with closing(sqlite3.connect(vectors)) as db, db:
        db.execute("CREATE TABLE chunks(id INTEGER PRIMARY KEY, matter TEXT)")
        db.executemany("INSERT INTO chunks VALUES (?, ?)", [(1, "source"), (2, "source")])

    def verify(data, scope):
        with closing(sqlite3.connect(vectors)) as db:
            rows = db.execute("SELECT matter FROM chunks").fetchall()
        if any(row[0] != scope for row in rows):
            raise MoveRefused("Unexpected vector scope")
        return len(rows)

    def retag(data, source, target):
        with closing(sqlite3.connect(vectors)) as db, db:
            return db.execute("UPDATE chunks SET matter=? WHERE matter=?", (target, source)).rowcount

    token = rls_bypass.set(True)
    try:
        yield sessions, verify, retag
    finally:
        rls_bypass.reset(token)
        engine.dispose()


def _move(setup, **overrides):
    sessions, verify, retag = setup
    options = dict(reviewed=True, authorize=Mock(), verify=verify, retag=retag)
    options.update(overrides)
    return move_offline(sessions, "doc", "target", **options)


def _state(sessions):
    with sessions() as db:
        row = db.get(DocumentRegistryRow, "doc")
        op = db.execute(select(DocumentTransfer)).scalar_one_or_none()
        version = db.get(SharedVersion, "document_registry")
        return (row.matter_id, row.data["matter_id"],
                op.state if op else None, op.active_document_id if op else None,
                version.version if version else None)


def test_commit_scope_and_terminal_journal_together(setup):
    sessions, verify, _ = setup
    operation, count = _move(setup)
    assert operation and count == 2
    assert _state(sessions) == ("target", "target", "committed", None, 1)
    assert verify({}, "target") == 2


def test_interrupted_retag_keeps_source_and_pending_intent(setup):
    sessions, verify, retag = setup

    def interrupted(data, source, target):
        retag(data, source, target)
        raise OSError("interrupted")

    with pytest.raises(OSError):
        _move(setup, retag=interrupted)
    assert _state(sessions) == ("source", "source", "prepared", "doc", None)
    assert verify({}, "target") == 2
    with pytest.raises(MoveRefused, match="pending"):
        _move(setup)


def test_version_failure_rolls_back_terminal_and_registry(setup):
    sessions, verify, retag = setup
    SharedVersion.__table__.drop(sessions.kw["bind"])
    with pytest.raises(OperationalError):
        _move(setup)
    SharedVersion.__table__.create(sessions.kw["bind"])
    assert _state(sessions) == ("source", "source", "prepared", "doc", None)
    assert verify({}, "target") == 2


def test_preflight_refusal_has_no_side_effects(setup):
    sessions, verify, retag = setup
    with pytest.raises(MoveRefused, match="review"):
        _move(setup, reviewed=False)
    with pytest.raises(MoveRefused, match="denied"):
        _move(setup, authorize=Mock(side_effect=MoveRefused("denied")))
    assert _state(sessions) == ("source", "source", None, None, None)
    assert verify({}, "source") == 2


def test_document_hold_refuses_move(setup):
    sessions, verify, retag = setup
    with sessions() as db:
        row = db.get(DocumentRegistryRow, "doc")
        row.data = {**row.data, "metadata": {"legal_hold": {"reason": "hold"}}}
        db.commit()
    with pytest.raises(MoveRefused, match="hold"):
        _move(setup)
    assert _state(sessions) == ("source", "source", None, None, None)
    assert verify({}, "source") == 2


def test_failed_target_verification_keeps_pending_intent(setup):
    sessions, verify, retag = setup
    with pytest.raises(MoveRefused, match="Target storage"):
        _move(setup, verify=Mock(side_effect=[2, 1]))
    assert _state(sessions) == ("source", "source", "prepared", "doc", None)
    assert verify({}, "target") == 2
