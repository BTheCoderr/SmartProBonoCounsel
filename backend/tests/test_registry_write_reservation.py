"""Verify SQLite reserves a write transaction before inspecting a document."""

from concurrent.futures import ThreadPoolExecutor
from threading import Barrier

import pytest
from sqlalchemy import Column, String, create_engine, select
from sqlalchemy.orm import declarative_base, sessionmaker

from app.services.registry_concurrency import reserve_registry_write

Base = declarative_base()


class Row(Base):
    __tablename__ = "documents"
    id = Column(String, primary_key=True)
    value = Column(String, nullable=False)


@pytest.mark.parametrize("operation", ["update", "delete"])
def test_competing_writers_cannot_both_match_old_state(tmp_path, operation):
    engine = create_engine(f"sqlite:///{tmp_path / 'registry.db'}")
    Base.metadata.create_all(engine)
    sessions = sessionmaker(bind=engine)
    with sessions() as db:
        db.add(Row(id="doc", value="original"))
        db.commit()
    barrier = Barrier(2)

    def write(value):
        barrier.wait(timeout=5)
        with sessions() as db:
            reserve_registry_write(db)
            row = db.execute(select(Row).where(Row.id == "doc").with_for_update()).scalar_one_or_none()
            if row is None or row.value != "original":
                return False
            if operation == "delete":
                db.delete(row)
            else:
                row.value = value
            db.commit()
            return True

    try:
        with ThreadPoolExecutor(max_workers=2) as pool:
            assert sorted(pool.map(write, ("first", "second"))) == [False, True]
        with sessions() as db:
            row = db.get(Row, "doc")
            if operation == "delete":
                assert row is None
            else:
                assert row.value in {"first", "second"}
    finally:
        engine.dispose()
