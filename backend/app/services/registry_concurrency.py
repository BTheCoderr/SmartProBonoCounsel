"""Compare cached registry state with locked database rows before a bulk write."""

from collections.abc import Callable, Mapping
from typing import Any

from sqlalchemy import select


class RegistryConflict(ValueError):
    """A cached write no longer matches the authoritative registry."""


def reserve_registry_write(db: Any) -> None:
    """Reserve SQLite's write transaction before reading a mutation target."""
    if db.get_bind().dialect.name == "sqlite":
        db.connection().exec_driver_sql("BEGIN IMMEDIATE")


def lock_expected_rows(
    db: Any,
    model: Any,
    expected: Mapping[str, str],
    ids: set[str],
    serialize: Callable[[Any], str],
) -> dict[str, Any]:
    """Validate the complete write set before changing any row.

    PostgreSQL locks existing rows in ID order; concurrent inserts are
    protected by the primary key. SQLite reserves the write transaction
    before reading, since SELECT FOR UPDATE is not supported there.
    An absent expected entry means the row must not already exist.
    """
    if not ids:
        return {}
    reserve_registry_write(db)
    rows = {}
    for doc_id in sorted(ids):
        row = db.execute(
            select(model).where(model.id == doc_id).with_for_update()
        ).scalar_one_or_none()
        if doc_id in expected:
            if row is None or serialize(row) != expected[doc_id]:
                raise RegistryConflict("Document changed concurrently; reload before saving")
        elif row is not None:
            raise RegistryConflict("Document already exists; reload before saving")
        rows[doc_id] = row
    return rows
