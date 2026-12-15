"""Owner-scoped folder transactions; no shared document cache mutations."""

from datetime import UTC, datetime

from sqlalchemy import select

from app.models.registry import DocumentFolderRow, DocumentRegistryRow


def _now() -> datetime:
    return datetime.now(UTC).replace(tzinfo=None)


def lock_owner_folders(db, user_id: str):
    """Serialize even the first folder mutation, when no owner row exists."""
    if not user_id:
        raise ValueError("Owner ID required")
    dialect = db.get_bind().dialect.name
    if dialect == "postgresql":
        from sqlalchemy.dialects.postgresql import insert
    elif dialect == "sqlite":
        from sqlalchemy.dialects.sqlite import insert
    else:
        raise ValueError("Unsupported registry database")
    table = DocumentFolderRow.__table__
    db.execute(
        insert(table)
        .values(user_id=user_id, folders=[], updated_at=_now())
        .on_conflict_do_nothing(index_elements=[table.c.user_id])
    )
    return db.execute(
        select(DocumentFolderRow).where(DocumentFolderRow.user_id == user_id).with_for_update()
    ).scalar_one()


def _payload(row):
    data = row.data
    if (
        not isinstance(data, dict)
        or data.get("id") != row.id
        or data.get("user_id") != row.user_id
        or (data.get("matter_id") or None) != (row.matter_id or None)
    ):
        raise ValueError("Registry authorization metadata mismatch")
    path = data.get("folder_path")
    if path is not None and not isinstance(path, str):
        raise ValueError("Invalid stored folder path")
    return data


def edit_folder(db, user_id: str, path: str, *, remove: bool) -> bool:
    """Mutate an owner's folder and affected documents in one transaction."""
    folder_row = lock_owner_folders(db, user_id)
    old = list(folder_row.folders or [])
    new = [p for p in old if p != path] if remove else list(dict.fromkeys([*old, path]))
    changed = new != old
    if changed:
        folder_row.folders = new
        folder_row.updated_at = _now()
    if remove:
        rows = db.execute(
            select(DocumentRegistryRow)
            .where(DocumentRegistryRow.user_id == user_id)
            .order_by(DocumentRegistryRow.id)
            .with_for_update()
        ).scalars()
        for row in rows:
            data = _payload(row)
            current = data.get("folder_path")
            if current and (current == path or current.startswith(path + "/")):
                row.data = {**data, "folder_path": None}
                row.updated_at = _now()
                changed = True
    return changed


def move_document_folder(db, user_id: str, doc_id: str, path: str | None) -> tuple[bool, bool]:
    """Return found/changed; never write a document belonging to another owner."""
    lock_owner_folders(db, user_id)
    row = db.execute(
        select(DocumentRegistryRow)
        .where(DocumentRegistryRow.id == doc_id, DocumentRegistryRow.user_id == user_id)
        .with_for_update()
    ).scalar_one_or_none()
    if row is None:
        return False, False
    data = _payload(row)
    if data.get("folder_path") == path:
        return True, False
    row.data = {**data, "folder_path": path}
    row.updated_at = _now()
    return True, True
