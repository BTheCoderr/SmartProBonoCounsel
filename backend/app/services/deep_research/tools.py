"""The fixed tool set a deep-research run may call.

Every tool wraps an existing service and returns passages for the store to
reference; nothing here talks to a provider the rest of the application does
not already use. There is no open-ended tool calling: the planner chooses
from this list, the runner calls what the approved plan allows, and a budget
caps the total number of calls in a run.

- firm documents: ``rag.search.search_documents`` with the same tenant scope
  and document filter research chat uses;
- case law: CourtListener opinion search; for each candidate the opinion is
  fetched and the passage most relevant to the sub-question is cut from its
  real text, so a quote can be verified against what the court wrote (the
  search snippet is used only when the opinion text is unavailable);
- citation check: ``courtlistener_service.validate_citation`` for authorities
  the final answer cites (the treatment-language scan — not a citator).

Connector-backed fetches are deliberately absent: the connector services
import files into the index; there is no read-a-document-on-demand path to
wrap, and inventing one here would bypass the index's tenant scoping.
"""

from __future__ import annotations

import html
import logging
import re
from dataclasses import dataclass
from typing import Any

from app.services.contract_analysis.long_drafting import _relevance, _terms
from app.services.courtlistener import courtlistener_service
from app.services.legal_sources.cap_baseline import rank_cases
from app.services.legal_sources.ri_statutes import SOURCES, fetch_statute
from app.services.rag.search import SearchUnavailableError, search_documents
from app.services.vectordb import get_vector_db

logger = logging.getLogger(__name__)

# Passages per firm-document search and candidates per case-law search.
DOCUMENT_TOP_K = 6
CASE_LAW_CANDIDATES = 3
# A stored chunk is ~512 tokens; an opinion excerpt is cut to this length.
PASSAGE_MAX_CHARS = 4_000
_TAG_RE = re.compile(r"<[^>]+>")
_PARA_SPLIT_RE = re.compile(r"\n\s*\n")


class ToolBudgetExhausted(RuntimeError):
    """The run has made as many tool calls as it is allowed."""


@dataclass
class ToolBudget:
    """Counts tool calls across a whole run; ``take`` refuses past the cap."""

    max_calls: int
    used: int = 0

    def take(self) -> None:
        if self.used >= self.max_calls:
            raise ToolBudgetExhausted(f"The run reached its limit of {self.max_calls} tool calls.")
        self.used += 1

    @property
    def remaining(self) -> int:
        return max(0, self.max_calls - self.used)


def strip_html(value: str | None) -> str:
    return html.unescape(_TAG_RE.sub(" ", value or "")).strip()


def best_excerpt(text: str, query: str, max_chars: int = PASSAGE_MAX_CHARS) -> str:
    """A contiguous slice of ``text`` around the paragraph most about ``query``.

    The slice is cut from the original text (not re-joined), so a quote the
    model copies from it verifies against the opinion verbatim.
    """
    if len(text) <= max_chars:
        return text
    focus = _terms(query)
    paragraphs: list[tuple[int, int]] = []
    pos = 0
    for sep in _PARA_SPLIT_RE.finditer(text):
        if sep.start() > pos:
            paragraphs.append((pos, sep.start()))
        pos = sep.end()
    if pos < len(text):
        paragraphs.append((pos, len(text)))
    if not paragraphs:
        return text[:max_chars]
    best = max(paragraphs, key=lambda span: _relevance(text[span[0] : span[1]], focus))
    centre = (best[0] + best[1]) // 2
    start = max(0, min(centre - max_chars // 2, len(text) - max_chars))
    return text[start : start + max_chars]


async def search_firm_documents(
    query: str,
    *,
    user_id: str,
    user_keys: Any,
    document_ids: list[str] | None,
    matter_ids: list[str] | None,
    top_k: int = DOCUMENT_TOP_K,
) -> list[dict[str, Any]]:
    """Semantic search over the caller's documents; raw search results.

    ``document_ids`` None searches everything the caller may see; an empty
    list searches nothing (a scope that matched no documents never widens).
    """
    vector_db = get_vector_db()
    if vector_db is None:
        raise SearchUnavailableError("The document index is unavailable.")
    return await search_documents(
        vector_db,
        query,
        top_k=top_k,
        user_keys=user_keys,
        document_ids=document_ids,
        user_id=user_id,
        matter_ids=matter_ids,
    )


async def _opinion_excerpt(opinion: Any, query: str) -> tuple[str, str]:
    """(passage text, where it came from) for one search hit."""
    try:
        full = await courtlistener_service.get_opinion(opinion.id)
    except Exception as e:  # per-candidate; the snippet is the fallback
        logger.warning("Deep research: opinion %s fetch failed: %s", opinion.id, e)
        full = None
    text = (getattr(full, "text", None) or "") if full else ""
    if text.strip():
        return best_excerpt(text, query), "opinion"
    return strip_html(getattr(opinion, "snippet", None)), "snippet"


async def search_case_law(query: str, *, limit: int = CASE_LAW_CANDIDATES) -> list[dict[str, Any]]:
    """CourtListener opinion search with each hit's most relevant passage.

    Returns passage dicts: case_name, citation, opinion_id, cluster_id, url,
    court, date_filed, text, excerpt_source, score. Raises on search failure
    (the caller records the error on the step); a failed opinion fetch
    degrades that one hit to its snippet.
    """
    search_query, court_ids = scoped_case_query(query)
    # Do not exclude recently decided authorities merely because they have
    # not yet accumulated citations.
    opinions = await courtlistener_service.search_opinions(
        query=search_query, limit=limit, court_ids=court_ids
    )
    out: list[dict[str, Any]] = []
    for opinion in (opinions or [])[:limit]:
        text, excerpt_source = await _opinion_excerpt(opinion, query)
        if not text:
            continue
        cites = getattr(opinion, "citation", None) or []
        citation = str(cites[0]) if cites else None
        date_filed = getattr(opinion, "date_filed", None)
        out.append(
            {
                "case_name": opinion.case_name,
                "citation": citation,
                "opinion_id": str(opinion.id),
                "cluster_id": str(opinion.cluster_id)
                if getattr(opinion, "cluster_id", None)
                else None,
                "url": getattr(opinion, "absolute_url", None),
                "court": getattr(opinion, "court", None) or None,
                "court_id": getattr(opinion, "court_id", None) or None,
                "date_filed": str(date_filed) if date_filed else None,
                "text": text,
                "excerpt_source": excerpt_source,
                "score": getattr(opinion, "score", None),
            }
        )
    return rank_case_passages(query, out)


def scoped_case_query(query: str) -> tuple[str, list[str] | None]:
    """Accept an explicit RI state-court prefix in an approved search query.

    Do not infer a jurisdiction from incidental mentions of a state: a
    comparative or federal-law question may need authorities elsewhere.
    """
    match = re.match(r"^\s*court:ri\s+(.+)$", query, flags=re.IGNORECASE | re.DOTALL)
    if match:
        return match.group(1).strip(), ["ri"]
    return query, None


def rank_case_passages(query: str, hits: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Re-rank retrieved passages lexically without discarding semantic-only hits.

    Preserve upstream order for zero-score passages. No additional external
    requests and no changes to citation or opinion metadata.
    """
    if not hits:
        return []
    cases = [{"source_id": str(i), "text": hit["text"]} for i, hit in enumerate(hits)]
    ranked = rank_cases(query, cases, limit=len(cases))
    indices = [int(item["case"]["source_id"]) for item in ranked]
    seen = set(indices)
    return [hits[i] for i in indices] + [hit for i, hit in enumerate(hits) if i not in seen]


async def search_ri_statute(query: str):
    """Fetch one explicitly named, allowlisted section; never forward the query."""
    sections = [
        section
        for section in SOURCES
        if re.search(r"(?<![\d.\-])" + re.escape(section) + r"(?![\d.\-])", query)
    ]
    if len(sections) != 1:
        raise ValueError("Choose exactly one supported RI section: " + ", ".join(sorted(SOURCES)))
    if query.strip().lower().startswith("stored:"):
        from app.database import AsyncSessionLocal
        from app.services.legal_sources.ri_archive import load_archived_statute

        async with AsyncSessionLocal() as session:
            return await load_archived_statute(session, sections[0])
    return await fetch_statute(sections[0])


async def search_federal_statute(query: str):
    """Select exactly one explicit Title 35 section from the local archive."""
    from app.database import AsyncSessionLocal
    from app.services.legal_sources.govinfo import CHAPTERS, load_federal_section

    matches = re.findall(
        r"\b35\s+U\.?S\.?C\.?\s*(?:§\s*|section\s+)?(\d+)(?![\d.])", query, flags=re.IGNORECASE
    )
    if len(matches) != 1 or matches[0] not in CHAPTERS:
        raise ValueError("Name exactly one archived section, e.g. 35 U.S.C. § 101")
    async with AsyncSessionLocal() as session:
        return await load_federal_section(session, matches[0])


def configured_case_archive():
    """Only an operator-selected, reviewed RI corpus can enter legal research."""
    import os
    from pathlib import Path

    path = os.environ.get("COUNSEL_CASE_ARCHIVE_PATH", "").strip()
    corpus = os.environ.get("COUNSEL_CASE_ARCHIVE_CORPUS", "").strip()
    if not path or not corpus.startswith("cap-ri-reviewed-"):
        return None
    if not Path(path).is_absolute() or not Path(path).is_file():
        return None
    return Path(path), corpus


async def search_archived_cases(query: str):
    """Read the configured public archive; never accept file paths from users."""
    import asyncio
    import json

    from app.services.legal_sources.case_archive import search

    configured = configured_case_archive()
    if configured is None:
        raise ValueError("Reviewed historical RI archive is not configured")
    path, corpus = configured
    import os
    from pathlib import Path

    snapshot = os.environ.get("COUNSEL_SEMANTIC_SNAPSHOT", "").strip()
    if snapshot:
        from app.services.legal_sources.semantic_archive import retrieve

        model = os.environ.get("COUNSEL_GRANITE_DIR", "").strip()
        revision = os.environ.get("COUNSEL_GRANITE_REVISION", "").strip()
        if not Path(snapshot).is_absolute() or not Path(model).is_absolute():
            raise ValueError("Absolute semantic snapshot and model paths required")
        hits = await asyncio.to_thread(
            retrieve,
            path,
            Path(snapshot),
            query,
            corpus=corpus,
            jurisdiction="US-RI",
            model_dir=Path(model),
            revision=revision,
        )
    else:
        hits = await asyncio.to_thread(
            search, path, query, corpus=corpus, jurisdiction="US-RI", limit=12
        )
    out = []
    for hit in hits:
        # Flattened and unattributed records are for retrieval evaluation only.
        if hit["opinion_type"].lower() not in {
            "majority",
            "dissent",
            "concurrence",
            "concurring",
            "per curiam",
        }:
            continue
        if not all(hit[k] for k in ("title", "court", "decision_date", "source_locator")):
            continue
        citations = json.loads(hit["citations_json"])
        if (
            not isinstance(citations, list)
            or not citations
            or not all(isinstance(c, str) for c in citations)
        ):
            continue
        hit["citation"] = citations[0]
        hit["excerpt"] = best_excerpt(hit["text"], query)
        out.append(hit)
    from app.services.legal_sources.hybrid_retrieval import rank_candidates

    if snapshot:
        return out[:3]
    return await asyncio.to_thread(lambda: rank_candidates(query, out)[:3])


async def check_citation(citation: str) -> dict[str, Any]:
    """Treatment-language scan for one reporter citation. Never raises."""
    try:
        result = await courtlistener_service.validate_citation(citation)
    except ValueError as e:  # no CourtListener token configured
        return {"citation": citation, "status": "unavailable", "detail": str(e)[:200]}
    except Exception as e:  # network, rate limit, upstream error
        logger.warning("Deep research: citation check for %r failed: %s", citation, e)
        return {"citation": citation, "status": "error", "detail": type(e).__name__}
    from app.services.legal_sources.authority import citation_relationships

    flagged = [
        c.model_dump(mode="json")
        for c in (result.negative_citations + result.caution_citations)[:10]
        if c.context_found
    ]
    return {
        "citation": citation,
        "citation_relationships": citation_relationships(result.case_id, flagged),
        "status": "checked"
        if result.analysis_basis == "language_near_citation"
        else "undetermined",
        "case_name": result.case_name,
        "method": result.method,
        "analysis_basis": result.analysis_basis,
        "total_citing_cases": result.total_citing_cases,
        "citing_cases_analyzed": result.citing_cases_analyzed,
        "notes": result.notes,
        "flagged_passages": flagged,
        "warning_level": result.warning_level,
        "is_good_law": None,
        "no_negative_language_found": result.is_good_law is True,
        "url": result.absolute_url,
        "negative": len(result.negative_citations),
        "caution": len(result.caution_citations),
    }
