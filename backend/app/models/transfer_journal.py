"""Durable document transfer intent and progress, without document content."""

from sqlalchemy import Column, DateTime, Integer, String, UniqueConstraint

from app.models.base import Base


class DocumentTransfer(Base):
    __tablename__ = "document_transfers"
    __table_args__ = (UniqueConstraint("active_document_id", name="uq_active_document_transfer"),)

    id = Column(String(36), primary_key=True)
    document_id = Column(String(64), nullable=False, index=True)
    active_document_id = Column(String(64), nullable=True)
    source_owner = Column(String(64), nullable=False)
    target_owner = Column(String(64), nullable=False)
    source_matter = Column(String(36), nullable=True)
    target_matter = Column(String(36), nullable=True)
    state = Column(String(32), nullable=False)
    revision = Column(Integer, nullable=False)
    created_at = Column(DateTime, nullable=False)
    updated_at = Column(DateTime, nullable=False)


TRANSFER_POLICY_STATEMENTS = (
    "ALTER TABLE document_transfers ENABLE ROW LEVEL SECURITY",
    "ALTER TABLE document_transfers FORCE ROW LEVEL SECURITY",
    "DROP POLICY IF EXISTS document_transfers_scope ON document_transfers",
    "CREATE POLICY document_transfers_scope ON document_transfers "
    "USING (app_rls_bypassed()) WITH CHECK (app_rls_bypassed())",
)
