"""Audit H-03: enforce owner-only row-level security on knowledge-base folders.

No rows are rewritten or removed. SQLite has no RLS.

Revision ID: 030
Revises: 029
Create Date: 2026-12-13
"""

from alembic import op

revision: str = "030"
down_revision: str = "029"
branch_labels = None
depends_on = None


def upgrade() -> None:
    if op.get_bind().dialect.name != "postgresql":
        return
    from app.rls import table_policy_statements

    for statement in table_policy_statements(("document_folders",)):
        op.execute(statement)


def downgrade() -> None:
    if op.get_bind().dialect.name != "postgresql":
        return
    op.execute("DROP POLICY IF EXISTS document_folders_scope ON document_folders")
    op.execute("ALTER TABLE document_folders NO FORCE ROW LEVEL SECURITY")
    op.execute("ALTER TABLE document_folders DISABLE ROW LEVEL SECURITY")
