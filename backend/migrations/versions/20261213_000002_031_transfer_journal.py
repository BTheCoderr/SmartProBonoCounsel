"""Audit H-03: add durable document transfer journal.

Revision ID: 031
Revises: 030
"""

from alembic import op

from app.models.transfer_journal import DocumentTransfer, TRANSFER_POLICY_STATEMENTS

revision = "031"
down_revision = "030"
branch_labels = None
depends_on = None


def upgrade() -> None:
    bind = op.get_bind()
    DocumentTransfer.__table__.create(bind, checkfirst=True)
    if bind.dialect.name == "postgresql":
        for statement in TRANSFER_POLICY_STATEMENTS:
            op.execute(statement)


def downgrade() -> None:
    bind = op.get_bind()
    # Do not erase unfinished recovery state on downgrade.
    from sqlalchemy import select, func

    pending = bind.execute(
        select(func.count()).select_from(DocumentTransfer.__table__).where(
            DocumentTransfer.active_document_id.is_not(None)
        )
    ).scalar_one()
    if pending:
        raise RuntimeError("Resolve active document transfers before downgrade")
    DocumentTransfer.__table__.drop(bind, checkfirst=True)
