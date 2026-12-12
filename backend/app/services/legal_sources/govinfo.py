"""Versioned federal patent statutes from GovInfo's public HTML renditions.

Fixed 2024 edition, not a current-law service. Includes publication notes as
published; never interprets those notes as operative statutory provisions.
"""

import re
from dataclasses import dataclass
from datetime import UTC, datetime
from hashlib import sha256
from html.parser import HTMLParser
from uuid import uuid4

import httpx
from sqlalchemy import select

from app.models.legal_sources import LegalSource, LegalSourceSection
from app.services.legal_sources.ingest import get_or_create_source

PACKAGE = "USCODE-2024-title35"
SOURCE_NAME = "United States Code Title 35"
CHAPTERS = {"101": "10", "102": "10", "103": "10", "112": "11"}
MAX_BYTES = 512 * 1024


def official_url(section: str) -> str:
    chapter = CHAPTERS[section]
    return f"https://www.govinfo.gov/content/pkg/{PACKAGE}/html/{PACKAGE}-partII-chap{chapter}-sec{section}.htm"


class _Text(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.parts = []
        self.hidden = 0

    def handle_starttag(self, tag, attrs):
        if tag in ("head", "style", "script"):
            self.hidden += 1

    def handle_endtag(self, tag):
        if tag in ("head", "style", "script") and self.hidden:
            self.hidden -= 1

    def handle_data(self, data):
        if not self.hidden and data.strip():
            self.parts.append(data.strip())


@dataclass(frozen=True)
class FederalSection:
    section: str
    url: str
    text: str
    text_sha256: str
    fetched_at: str


async def fetch_federal_section(section: str) -> FederalSection:
    url = official_url(section)
    async with (
        httpx.AsyncClient(timeout=25, follow_redirects=False) as client,
        client.stream(
            "GET", url, headers={"User-Agent": "SmartProBono-Counsel/0.1 public legal sources"}
        ) as response,
    ):
        response.raise_for_status()
        if "html" not in response.headers.get("content-type", "").lower():
            raise ValueError("Expected GovInfo HTML")
        body = bytearray()
        async for chunk in response.aiter_bytes():
            body.extend(chunk)
            if len(body) > MAX_BYTES:
                raise ValueError("GovInfo response exceeds size limit")
        encoding = response.encoding or "utf-8"
    parser = _Text()
    parser.feed(body.decode(encoding, errors="strict"))
    text = " ".join(" ".join(parser.parts).split())
    if len(text) < 200 or not re.search(r"§\s*" + re.escape(section) + r"\.", text):
        raise ValueError("Expected federal section heading missing")
    if "2024 Edition" not in text or "PATENTS" not in text:
        raise ValueError("Unexpected publication or edition")
    return FederalSection(
        section, url, text, sha256(text.encode()).hexdigest(), datetime.now(UTC).isoformat()
    )


async def archive_federal_section(session, item: FederalSection) -> str:
    if (
        item.url != official_url(item.section)
        or sha256(item.text.encode()).hexdigest() != item.text_sha256
    ):
        raise ValueError("Invalid federal source provenance or hash")
    observed = datetime.fromisoformat(item.fetched_at)
    if observed.tzinfo is None:
        raise ValueError("Timestamp must include timezone")
    now = observed.astimezone(UTC).replace(tzinfo=None)
    source = await get_or_create_source(
        session,
        name=SOURCE_NAME,
        edition=f"2024 Edition § {item.section}",
        revision=item.text_sha256[:50],
        published_on=None,
        source_url=item.url,
        now=now,
    )
    row = (
        (
            await session.execute(
                select(LegalSourceSection).where(
                    LegalSourceSection.source_id == source.id,
                    LegalSourceSection.section_id == item.section,
                )
            )
        )
        .scalars()
        .first()
    )
    if row is None:
        session.add(
            LegalSourceSection(
                id=str(uuid4()),
                source_id=source.id,
                section_id=item.section,
                title=f"35 U.S.C. § {item.section} (2024 Edition)",
                text=item.text,
                text_sha256=item.text_sha256,
                url=item.url,
                revision_note="2024 Edition",
                fetched_at=now,
            )
        )
    elif row.text != item.text or row.text_sha256 != item.text_sha256 or row.url != item.url:
        raise ValueError("Conflicting archived federal revision")
    source.fetched_at = max(source.fetched_at, now)
    await session.flush()
    return source.id


async def load_federal_section(session, section: str) -> FederalSection:
    """Read the latest observed copy of the pinned 2024 edition, never live law."""
    url = official_url(section)
    pair = (
        await session.execute(
            select(LegalSource, LegalSourceSection)
            .join(LegalSourceSection, LegalSourceSection.source_id == LegalSource.id)
            .where(
                LegalSource.name == SOURCE_NAME,
                LegalSource.edition == f"2024 Edition § {section}",
                LegalSourceSection.section_id == section,
            )
            .order_by(LegalSource.fetched_at.desc(), LegalSource.id.desc())
            .limit(1)
        )
    ).first()
    if pair is None:
        raise ValueError("Federal section not archived; operator ingestion required")
    source, row = pair
    if row.url != url or sha256(row.text.encode()).hexdigest() != row.text_sha256:
        raise ValueError("Stored federal source failed integrity validation")
    return FederalSection(
        section,
        row.url,
        row.text,
        row.text_sha256,
        source.fetched_at.replace(tzinfo=UTC).isoformat(),
    )
