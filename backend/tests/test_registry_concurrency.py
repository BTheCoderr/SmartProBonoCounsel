from concurrent.futures import ThreadPoolExecutor
from threading import Barrier

import pytest
from sqlalchemy import Column, String, create_engine
from sqlalchemy.orm import declarative_base, sessionmaker

from app.services.registry_concurrency import RegistryConflict, lock_expected_rows

Base = declarative_base()


class Row(Base):
    __tablename__ = "registry_test"
    id = Column(String, primary_key=True)
    state = Column(String, nullable=False)


@pytest.fixture
def sessions(tmp_path):
    engine = create_engine(f"sqlite:///{tmp_path / 'registry.db'}")
    Base.metadata.create_all(engine)
    factory = sessionmaker(bind=engine)
    with factory() as db:
        db.add_all([Row(id="a", state="old"), Row(id="b", state="old")])
        db.commit()
    yield factory
    engine.dispose()


def lock(db, expected, ids):
    return lock_expected_rows(db, Row, expected, ids, lambda row: row.state)


def test_current_snapshot_allows_write(sessions):
    with sessions() as db:
        rows = lock(db, {"a": "old"}, {"a"})
        rows["a"].state = "new"
        db.commit()
    with sessions() as db:
        assert db.get(Row, "a").state == "new"


def test_stale_batch_changes_nothing(sessions):
    with sessions() as db:
        with pytest.raises(RegistryConflict):
            lock(db, {"a": "old", "b": "wrong"}, {"a", "b"})
    with sessions() as db:
        assert db.get(Row, "a").state == "old"
        assert db.get(Row, "b").state == "old"


def test_missing_expected_row_is_conflict(sessions):
    with sessions() as db, pytest.raises(RegistryConflict):
        lock(db, {"gone": "old"}, {"gone"})


def test_existing_row_cannot_be_inserted_as_new(sessions):
    with sessions() as db, pytest.raises(RegistryConflict):
        lock(db, {}, {"a"})


def test_new_row_allowed(sessions):
    with sessions() as db:
        assert lock(db, {}, {"new"}) == {"new": None}
        db.add(Row(id="new", state="new"))
        db.commit()


def test_concurrent_writers_only_one_succeeds(sessions):
    barrier = Barrier(2)

    def write(value):
        barrier.wait(timeout=5)
        try:
            with sessions() as db:
                lock(db, {"a": "old"}, {"a"})["a"].state = value
                db.commit()
            return value
        except RegistryConflict:
            return None

    with ThreadPoolExecutor(max_workers=2) as pool:
        results = list(pool.map(write, ("first", "second")))
    winners = [value for value in results if value is not None]
    assert len(winners) == 1
    with sessions() as db:
        assert db.get(Row, "a").state == winners[0]
