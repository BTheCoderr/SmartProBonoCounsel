"""Grounded review of stored public legal text.

A provider may only propose quotations. This module decides whether each
quotation occurs in the stored section it names. A quotation that cannot be
found, or that names a section that was not retrieved, is unverified and is
not a finding. Findings are issues for a practitioner to review. They are not
a patentability determination.

No provider is required. ``ExtractiveModel`` copies a verbatim slice of each
retrieved section and still passes that slice through the same verifier.
``PromptModel`` adapts any callable that returns text, including an
OpenAI-compatible server. The HTTP route uses ``PromptModel`` only when this
instance is pointed at a custom endpoint. A hosted API key alone does not
send the question anywhere.
"""

from __future__ import annotations

import json
import re
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from typing import Any, Protocol

from app.services.legal_sources.mpep import check_mpep_url
from app.services.legal_sources.search import default_source, query_terms, search_sections
from app.services.quote_verify import find_quote_offset

NOTICE = (
    "Issues for practitioner review only. This is not a patentability "
    "determination, a rejection, or a filing. A finding is a quotation the "
    "server located in the stored section. Anything unverified is listed "
    "separately and is not a finding."
)
EXCERPT_CHARS = 240
MAX_CLAIMS = 8
MAX_QUOTE_CHARS = 600


@dataclass(frozen=True)
class Passage:
    section_id: str
    title: str
    text: str
    url: str
    revision_note: str
    text_sha256: str
    fetched_at: Any


@dataclass(frozen=True)
class QuoteClaim:
    section_id: str
    quote: str


class AnalysisModel(Protocol):
    """Something that proposes quotations. It does not decide that they are real."""

    name: str

    async def propose(self, question: str, passages: list[Passage]) -> list[QuoteClaim]:
        """Quotations to check. The verifier ignores any section it was not given."""


@dataclass(frozen=True)
class CheckedQuote:
    section_id: str
    title: str
    revision_note: str
    url: str
    text_sha256: str
    fetched_at: Any
    quote: str
    verified: bool
    reason: str
    start: int | None
    end: int | None


@dataclass(frozen=True)
class GroundedAnalysis:
    provider: str
    question: str
    notice: str
    source: Any
    findings: list[CheckedQuote]
    unverified: list[CheckedQuote]


class ExtractiveModel:
    """Copy a verbatim excerpt from each passage. No network and no model."""

    name = "extractive"

    async def propose(self, question: str, passages: list[Passage]) -> list[QuoteClaim]:
        claims: list[QuoteClaim] = []
        terms = query_terms(question)
        for passage in passages:
            quote = verbatim_excerpt(passage.text, terms)
            if quote:
                claims.append(QuoteClaim(passage.section_id, quote))
        return claims


def select_model() -> AnalysisModel:
    """The reviewer for this process.

    A hosted API key does not select a provider. ``PromptModel`` is used only
    when the operator has set a custom OpenAI-compatible endpoint, such as a
    model running on the same machine. Otherwise the review copies stored text
    and never leaves the server.
    """
    from app.services.llm_clients import (
        is_custom_endpoint,
        make_openai,
        openai_chat,
        utility_model,
    )

    if not is_custom_endpoint():
        return ExtractiveModel()
    client = make_openai(async_=True)
    if client is None:
        return ExtractiveModel()

    async def complete(system: str, user: str) -> str:
        response = await openai_chat(
            client,
            model=utility_model(),
            messages=[
                {"role": "system", "content": system},
                {"role": "user", "content": user},
            ],
            temperature=0,
            max_tokens=800,
            purpose="mpep_grounded_analysis",
        )
        content = response.choices[0].message.content
        return content or ""

    return PromptModel(complete, name="openai_compatible")


class PromptModel:
    """Ask a text-completion callable for quotations, then let the verifier decide.

    ``complete(system, user)`` is the only provider-shaped dependency. Tests
    pass a fake. A custom OpenAI-compatible endpoint can pass a function that
    calls that endpoint. This class never chooses a host itself.
    """

    def __init__(self, complete: Callable[[str, str], Awaitable[str]], *, name: str) -> None:
        self._complete = complete
        self.name = name

    async def propose(self, question: str, passages: list[Passage]) -> list[QuoteClaim]:
        system = (
            "Quote only the passages you are given. Return JSON "
            '{"claims":[{"section_id":"...","quote":"..."}]}. '
            "Each quote must be copied verbatim from the passage with that "
            "section_id. Do not add a section you were not given. Do not say "
            "whether a claim is patentable."
        )
        payload = {
            "question": question,
            "passages": [
                {"section_id": passage.section_id, "text": passage.text[:8000]}
                for passage in passages
            ],
        }
        raw = await self._complete(system, json.dumps(payload))
        claims = parse_claims(raw)
        if claims is None:
            raise ValueError("unreadable")
        return claims


def verbatim_excerpt(text: str, terms: list[str], chars: int = EXCERPT_CHARS) -> str:
    """An exact slice of ``text``, long enough for the quotation check."""
    if not text or not text.strip():
        return ""
    lower = text.lower()
    positions = [lower.find(term) for term in terms if term and lower.find(term) >= 0]
    start = max(min(positions) - 40, 0) if positions else 0
    end = min(start + chars, len(text))
    while start < end and text[start].isspace():
        start += 1
    while end > start and text[end - 1].isspace():
        end -= 1
    quote = text[start:end]
    if len(re.sub(r"\s+", " ", quote).strip()) < 12:
        return ""
    return quote


def parse_claims(raw: str) -> list[QuoteClaim] | None:
    """Claims from a model's text. Unreadable text returns None."""
    text = (raw or "").strip()
    if text.startswith("```"):
        text = re.sub(r"^```(?:json)?\s*", "", text)
        text = re.sub(r"\s*```$", "", text)
    try:
        loaded = json.loads(text)
    except (json.JSONDecodeError, TypeError):
        return None
    items = loaded.get("claims") if isinstance(loaded, dict) else None
    if not isinstance(items, list):
        return None
    claims: list[QuoteClaim] = []
    for item in items[:MAX_CLAIMS]:
        if not isinstance(item, dict):
            continue
        section_id = str(item.get("section_id") or "").strip()
        quote = str(item.get("quote") or "").strip()
        if section_id and quote:
            claims.append(QuoteClaim(section_id, quote[:MAX_QUOTE_CHARS]))
    return claims


def check_claim(passages: dict[str, Passage], claim: QuoteClaim) -> CheckedQuote:
    """Locate ``claim`` in the named passage. The match is the stored text."""
    passage = passages.get(claim.section_id)
    if passage is None:
        return CheckedQuote(
            section_id=claim.section_id,
            title="",
            revision_note="",
            url="",
            text_sha256="",
            fetched_at=None,
            quote=claim.quote,
            verified=False,
            reason="unknown_section",
            start=None,
            end=None,
        )
    span = find_quote_offset(passage.text, claim.quote)
    if span is None:
        return CheckedQuote(
            section_id=passage.section_id,
            title=passage.title,
            revision_note=passage.revision_note,
            url=passage.url,
            text_sha256=passage.text_sha256,
            fetched_at=passage.fetched_at,
            quote=claim.quote,
            verified=False,
            reason="quote_not_in_section",
            start=None,
            end=None,
        )
    start, end = span
    return CheckedQuote(
        section_id=passage.section_id,
        title=passage.title,
        revision_note=passage.revision_note,
        url=passage.url,
        text_sha256=passage.text_sha256,
        fetched_at=passage.fetched_at,
        quote=passage.text[start:end],
        verified=True,
        reason="verified",
        start=start,
        end=end,
    )


async def analyze(
    session: Any,
    question: str,
    model: AnalysisModel,
    *,
    limit: int = 5,
) -> GroundedAnalysis:
    """Retrieve stored sections, ask ``model`` for quotations, and verify them."""
    source = await default_source(session)
    if source is None:
        return GroundedAnalysis(model.name, question, NOTICE, None, [], [])
    # The source URL was checked at ingest. Check again before it is returned.
    check_mpep_url(source.source_url)
    hits = await search_sections(session, source, question, limit=limit)
    passages = [
        Passage(
            section_id=row.section_id,
            title=row.title,
            text=row.text,
            url=check_mpep_url(row.url),
            revision_note=row.revision_note,
            text_sha256=row.text_sha256,
            fetched_at=row.fetched_at,
        )
        for row, _snippet in hits
    ]
    try:
        claims = await model.propose(question, passages)
        failed = False
    except Exception:
        claims = []
        failed = True
    by_id = {passage.section_id: passage for passage in passages}
    findings: list[CheckedQuote] = []
    unverified: list[CheckedQuote] = []
    if failed:
        unverified.append(
            CheckedQuote(
                section_id="",
                title="",
                revision_note="",
                url="",
                text_sha256="",
                fetched_at=None,
                quote="",
                verified=False,
                reason="provider_unreadable",
                start=None,
                end=None,
            )
        )
    for claim in claims[:MAX_CLAIMS]:
        checked = check_claim(by_id, claim)
        (findings if checked.verified else unverified).append(checked)
    return GroundedAnalysis(model.name, question, NOTICE, source, findings, unverified)
