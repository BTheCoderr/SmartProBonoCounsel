"""Operator-ingested public statute snapshots; no tenant content or model calls.

Each section is its own edition; each distinct normalized text hash is a new
revision. Rechecking the same text updates only the observation timestamp.
The revision label is a hash prefix, not an official legislative revision date.
"""

from datetime import UTC, datetime
from hashlib import sha256
from uuid import uuid4

from sqlalchemy import select

from app.models.legal_sources import LegalSource, LegalSourceSection
from app.services.legal_sources.ingest import get_or_create_source
from app.services.legal_sources.ri_statutes import SOURCES, Statute

RI_SOURCE_NAME = "Rhode Island General Laws"


def _validate(statute: Statute) -> datetime:
    if SOURCES.get(statute.section) != statute.url or statute.section not in SOURCES:
        raise ValueError("Unsupported official statute URL")
    if sha256(statute.text.encode()).hexdigest() != statute.text_sha256:
        raise ValueError("Statute text hash mismatch")
    observed = datetime.fromisoformat(statute.fetched_at)
    if observed.tzinfo is None:
        raise ValueError("Statute observation must include a timezone")
    return observed.astimezone(UTC).replace(tzinfo=None)


async def archive_statute(session, statute: Statute) -> str:
    """Add a revision or recheck existing text. Caller controls transaction."""
    now = _validate(statute)
    source = await get_or_create_source(
        session,
        name=RI_SOURCE_NAME,
        edition=statute.section,
        revision=statute.text_sha256[:50],
        published_on=None,
        source_url=statute.url,
        now=now,
    )
    rows = await session.execute(
        select(LegalSourceSection).where(
            LegalSourceSection.source_id == source.id,
            LegalSourceSection.section_id == statute.section,
        )
    )
    existing = rows.scalars().first()
    if existing is None:
        session.add(
            LegalSourceSection(
                id=str(uuid4()),
                source_id=source.id,
                section_id=statute.section,
                title=f"R.I. Gen. Laws § {statute.section}",
                text=statute.text,
                text_sha256=statute.text_sha256,
                url=statute.url,
                revision_note="observed snapshot",
                fetched_at=now,
            )
        )
    elif (
        existing.text_sha256 != statute.text_sha256
        or existing.text != statute.text
        or existing.url != statute.url
    ):
        raise ValueError("Conflicting archived statute revision")
    source.fetched_at = max(source.fetched_at, now)
    await session.flush()
    return source.id


async def load_archived_statute(session, section: str) -> Statute:
    """Latest observed snapshot, not a statement of current legal effect."""
    if section not in SOURCES:
        raise ValueError("Unsupported RI statute section")
    rows = await session.execute(
        select(LegalSource, LegalSourceSection)
        .join(LegalSourceSection, LegalSourceSection.source_id == LegalSource.id)
        .where(
            LegalSource.name == RI_SOURCE_NAME,
            LegalSource.edition == section,
            LegalSourceSection.section_id == section,
        )
        .order_by(LegalSource.fetched_at.desc(), LegalSource.id.desc())
        .limit(1)
    )
    pair = rows.first()
    if pair is None:
        raise ValueError("No stored statute snapshot; ask the operator to ingest it")
    source, row = pair
    result = Statute(
        section,
        row.url,
        row.text,
        row.text_sha256,
        source.fetched_at.replace(tzinfo=UTC).isoformat(),
        retrieval_mode="stored",
    )
    _validate(result)
    return result
