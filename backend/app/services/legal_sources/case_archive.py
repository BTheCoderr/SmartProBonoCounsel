"""Operator-only historical opinion archive (SQLite + FTS5).

Not a citator. Never infer jurisdiction, majority status, or current validity.
Separate from the tenant database and public statute archive. Ingest only
reviewed public exports; no network calls or model dependencies here.
"""

from __future__ import annotations

import hashlib
import json
import re
import sqlite3
from collections.abc import Iterable
from contextlib import closing
from pathlib import Path

MAX_RECORDS = 1000
MAX_BATCH_BYTES = 32 * 1024 * 1024
MAX_TEXT_BYTES = 2 * 1024 * 1024

SCHEMA = """
CREATE TABLE IF NOT EXISTS opinions (
    rowid INTEGER PRIMARY KEY,
    corpus TEXT NOT NULL,
    case_id TEXT NOT NULL,
    opinion_id TEXT NOT NULL,
    opinion_type TEXT NOT NULL,
    jurisdiction TEXT NOT NULL,
    court TEXT NOT NULL,
    title TEXT NOT NULL,
    decision_date TEXT NOT NULL,
    citations_json TEXT NOT NULL,
    source_locator TEXT NOT NULL,
    text_sha256 TEXT NOT NULL,
    text TEXT NOT NULL,
    UNIQUE(corpus, case_id, opinion_id)
);
CREATE VIRTUAL TABLE IF NOT EXISTS opinion_fts USING fts5(title, text, content='opinions', content_rowid='rowid');
CREATE TRIGGER IF NOT EXISTS opinions_ai AFTER INSERT ON opinions BEGIN
    INSERT INTO opinion_fts(rowid, title, text) VALUES (new.rowid, new.title, new.text);
END;
"""
FIELDS = (
    "corpus",
    "case_id",
    "opinion_id",
    "opinion_type",
    "jurisdiction",
    "court",
    "title",
    "decision_date",
    "citations_json",
    "source_locator",
    "text_sha256",
    "text",
)


def normalize_ri_opinions(record: dict) -> list[dict]:
    """Keep separate opinions separate; do not concatenate dissents with holdings."""
    from app.services.legal_sources.cap import normalize_case

    case = normalize_case(record)
    body = record["casebody"]
    opinions = body.get("data", body)["opinions"]
    result = []
    for index, opinion in enumerate(opinions):
        text = opinion.get("text")
        if not isinstance(text, str) or not text.strip():
            continue
        result.append(
            {
                "corpus": "cap-ri-structured",
                "case_id": case["source_id"],
                "opinion_id": str(index),
                "opinion_type": str(opinion.get("type") or "unknown"),
                "jurisdiction": case["jurisdiction"],
                "court": str((record.get("court") or {}).get("name") or ""),
                "title": case["title"],
                "decision_date": str(case["decision_date"] or ""),
                "citations_json": json.dumps(case["citations"], ensure_ascii=False),
                "source_locator": str(
                    record.get("frontend_url") or f"CAP case ID {case['source_id']}"
                ),
                "text": text,
                "text_sha256": hashlib.sha256(text.encode()).hexdigest(),
            }
        )
    return result


def ingest(path: Path, records: Iterable[dict]) -> dict:
    """Atomic bounded batch; existing rows never overwritten. Single operator writer."""
    inserted = unchanged = size = count = 0
    with closing(sqlite3.connect(path)) as db, db:
        db.executescript(SCHEMA)
        db.execute("BEGIN IMMEDIATE")
        for record in records:
            count += 1
            if count > MAX_RECORDS:
                raise ValueError("Too many opinions in one batch")
            values = tuple(record[field] for field in FIELDS)
            if not all(isinstance(value, str) for value in values):
                raise ValueError("Expected string metadata and text")
            text = record["text"]
            raw = text.encode()
            size += sum(len(value.encode()) for value in values)
            if not text.strip() or len(raw) > MAX_TEXT_BYTES or size > MAX_BATCH_BYTES:
                raise ValueError("Empty text or archive batch size exceeded")
            if hashlib.sha256(raw).hexdigest() != record["text_sha256"]:
                raise ValueError("Opinion text hash mismatch")
            if not all(record[k] for k in ("corpus", "case_id", "opinion_id", "source_locator")):
                raise ValueError("Missing provenance")
            key = values[:3]
            previous = db.execute(
                "SELECT corpus,case_id,opinion_id,opinion_type,jurisdiction,court,title,decision_date,"
                "citations_json,source_locator,text_sha256,text FROM opinions "
                "WHERE corpus=? AND case_id=? AND opinion_id=?",
                key,
            ).fetchone()
            if previous is not None:
                if previous != values:
                    raise ValueError(
                        "Conflicting case record; use a separately reviewed corpus version"
                    )
                unchanged += 1
            else:
                db.execute(
                    "INSERT INTO opinions (corpus,case_id,opinion_id,opinion_type,jurisdiction,court,"
                    "title,decision_date,citations_json,source_locator,text_sha256,text) "
                    "VALUES (?,?,?,?,?,?,?,?,?,?,?,?)",
                    values,
                )
                inserted += 1
    return {"inserted": inserted, "unchanged": unchanged}


def search(
    path: Path, query: str, *, corpus: str, jurisdiction: str | None = None, limit: int = 10
) -> list[dict]:
    """Read-only FTS5 BM25. Escape terms; no SQL/FTS syntax from caller."""
    if not 1 <= limit <= 50 or not corpus or len(query) > 1000:
        raise ValueError("Invalid search parameters")
    terms = list(dict.fromkeys(re.findall(r"[a-z0-9]+", query.lower())))[:20]
    if not terms:
        return []
    expression = " OR ".join(f'"{term}"' for term in terms)
    uri = path.resolve().as_uri() + "?mode=ro"
    with closing(sqlite3.connect(uri, uri=True)) as db:
        db.row_factory = sqlite3.Row
        rows = db.execute(
            """SELECT o.*, bm25(opinion_fts, 2.0, 1.0) AS rank
               FROM opinion_fts JOIN opinions o ON o.rowid=opinion_fts.rowid
               WHERE opinion_fts MATCH ? AND o.corpus=?
                 AND (? IS NULL OR o.jurisdiction=?)
               ORDER BY rank, o.case_id, o.opinion_id LIMIT ?""",
            (expression, corpus, jurisdiction, jurisdiction, limit),
        ).fetchall()
    out = []
    for row in rows:
        item = dict(row)
        if hashlib.sha256(item["text"].encode()).hexdigest() != item["text_sha256"]:
            raise ValueError("Stored opinion failed integrity verification")
        item["precedential_status"] = "unverified"
        out.append(item)
    return out
