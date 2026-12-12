"""Grounded review of stored public text.

The fixture is the same synthetic 99xx page the MPEP parser tests use. No
network, no real section numbers, and no provider call. A hosted API key is
present in the test environment; the review must still stay on the extractive
model unless a custom endpoint is configured.
"""

import asyncio

import pytest
from app.models.legal_sources import LegalSource, LegalSourceSection
from app.services.legal_sources.grounded import (
    ExtractiveModel,
    Passage,
    PromptModel,
    QuoteClaim,
    check_claim,
    parse_claims,
    select_model,
    verbatim_excerpt,
)
from app.services.legal_sources.grounded import (
    analyze as grounded_analyze,
)
from sqlalchemy import delete
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.orm import Session
from tests.helpers import _sync_engine, headers, make_user
from tests.test_legal_sources import INDEX_URL, PAGE, PAGE_URL, _ingest

BASE = "/api/v1/legal-sources"


@pytest.fixture
def tables():
    from app.models.base import Base

    engine = _sync_engine()
    meta = Base.metadata
    meta.create_all(
        engine,
        tables=[meta.tables["legal_sources"], meta.tables["legal_source_sections"]],
        checkfirst=True,
    )

    def wipe():
        with Session(engine) as session:
            session.execute(delete(LegalSourceSection))
            session.execute(delete(LegalSource))
            session.commit()

    wipe()
    yield engine
    wipe()
    engine.dispose()


def _stored(engine, section_id: str) -> tuple[str, str, str, str]:
    with Session(engine) as session:
        row = session.query(LegalSourceSection).filter_by(section_id=section_id).one()
        return row.text, row.url, row.revision_note, row.text_sha256


def test_a_hosted_key_does_not_select_a_provider(monkeypatch):
    monkeypatch.setattr("app.services.llm_clients.is_custom_endpoint", lambda: False)
    assert select_model().name == "extractive"


def test_a_custom_endpoint_selects_the_prompt_adapter_without_calling_it(monkeypatch):
    monkeypatch.setattr("app.services.llm_clients.is_custom_endpoint", lambda: True)
    monkeypatch.setattr("app.services.llm_clients.make_openai", lambda *args, **kwargs: object())
    assert select_model().name == "openai_compatible"


def test_unreadable_model_text_is_not_claims():
    assert parse_claims("not json") is None
    assert parse_claims('{"claims": "nope"}') is None
    fenced = '```json\n{"claims":[{"section_id":"9990","quote":"FIXTURE TEXT ALPHA."}]}\n```'
    parsed = parse_claims(fenced)
    assert parsed == [QuoteClaim("9990", "FIXTURE TEXT ALPHA.")]


def test_excerpt_is_an_exact_slice():
    text = "FIXTURE TEXT ALPHA. This paragraph mentions a widget gasket twice."
    quote = verbatim_excerpt(text, ["widget"])
    assert quote in text
    assert "widget" in quote


def test_unknown_section_and_missing_quote_are_unverified():
    passage = Passage(
        "9990", "Synthetic", "FIXTURE TEXT ALPHA. The widget is fictional.", "", "", "", None
    )
    missing = check_claim(
        {"9990": passage},
        QuoteClaim("9990", "This sentence was never stored in the fixture."),
    )
    unknown = check_claim({"9990": passage}, QuoteClaim("9990.99", passage.text))
    assert missing.verified is False and missing.reason == "quote_not_in_section"
    assert unknown.verified is False and unknown.reason == "unknown_section"


def test_extractive_findings_are_verbatim_stored_text(tables):
    _ingest([(PAGE_URL, PAGE)])

    async def run():
        from app.database import async_engine

        engine = create_async_engine(str(async_engine.url))
        try:
            factory = async_sessionmaker(bind=engine, class_=AsyncSession, expire_on_commit=False)
            async with factory() as session:
                result = await grounded_analyze(
                    session, "widget gasket", ExtractiveModel(), limit=5
                )
                return (
                    result.provider,
                    result.notice,
                    result.source.source_url,
                    [
                        (
                            item.section_id,
                            item.quote,
                            item.url,
                            item.revision_note,
                            item.text_sha256,
                        )
                        for item in result.findings
                    ],
                )
        finally:
            await engine.dispose()

    provider, notice, source_url, findings = asyncio.run(run())
    assert provider == "extractive"
    assert findings
    assert source_url == INDEX_URL
    for section_id, quote, url, revision_note, digest in findings:
        text, stored_url, stored_revision, stored_digest = _stored(tables, section_id)
        assert quote in text
        assert url == stored_url == PAGE_URL
        assert revision_note == stored_revision
        assert digest == stored_digest
    assert any(section_id == "9990" for section_id, *_rest in findings)
    assert "practitioner review" in notice


def test_a_failing_provider_adds_no_finding(tables):
    _ingest([(PAGE_URL, PAGE)])

    class Boom:
        name = "fake"

        async def propose(self, question, passages):
            raise RuntimeError("do not surface this")

    async def run():
        from app.database import async_engine

        engine = create_async_engine(str(async_engine.url))
        try:
            factory = async_sessionmaker(bind=engine, class_=AsyncSession, expire_on_commit=False)
            async with factory() as session:
                return await grounded_analyze(session, "widget", Boom(), limit=3)
        finally:
            await engine.dispose()

    result = asyncio.run(run())
    assert result.findings == []
    assert [(item.reason, item.quote) for item in result.unverified] == [
        ("provider_unreadable", "")
    ]


def test_api_keeps_verified_quotes_and_drops_fabricated_ones(client, tables, app):
    from app.routers.legal_sources import get_analysis_model

    _ingest([(PAGE_URL, PAGE)])

    class Fake:
        name = "fake"

        async def propose(self, question, passages):
            real = next(item for item in passages if item.section_id == "9990")
            return [
                QuoteClaim(real.section_id, real.text[:160]),
                QuoteClaim(real.section_id, "This sentence was never stored in the fixture text."),
                QuoteClaim("9990.99", real.text[:160]),
            ]

    app.dependency_overrides[get_analysis_model] = lambda: Fake()
    try:
        user = make_user("grounded")
        resp = client.post(
            f"{BASE}/analysis",
            headers=headers(user),
            json={"question": "widget gasket"},
        )
    finally:
        app.dependency_overrides.pop(get_analysis_model, None)

    assert resp.status_code == 200
    body = resp.json()
    assert body["provider"] == "fake"
    assert "practitioner review" in body["notice"]
    assert [row["section_id"] for row in body["findings"]] == ["9990"]
    text, _url, revision_note, _digest = _stored(tables, "9990")
    finding = body["findings"][0]
    assert finding["quote"] in text
    assert finding["verified"] is True
    assert finding["url"] == PAGE_URL
    assert finding["revision_note"] == revision_note == "R-01.2030"
    reasons = {row["reason"] for row in body["unverified"]}
    assert reasons == {"quote_not_in_section", "unknown_section"}
    assert all(row["section_id"] != "9990.99" for row in body["findings"])


def test_api_default_review_does_not_use_a_provider(client, tables):
    _ingest([(PAGE_URL, PAGE)])
    user = make_user("grounded-default")
    resp = client.post(
        f"{BASE}/analysis",
        headers=headers(user),
        json={"question": "widget gasket"},
    )
    assert resp.status_code == 200
    body = resp.json()
    assert body["provider"] == "extractive"
    assert body["findings"]
    for finding in body["findings"]:
        text, _url, _revision, digest = _stored(tables, finding["section_id"])
        assert finding["quote"] in text
        assert finding["text_sha256"] == digest
    assert body["unverified"] == []
