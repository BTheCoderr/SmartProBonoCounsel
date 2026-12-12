"""Bounded independent semantic search over operator-reviewed public opinions.

The first 4000 characters of each opinion are embedded (encoder token limits
also apply). This is an opinion-prefix baseline, not full-opinion retrieval.
Use one immutable, operator-reviewed Granite model revision for both stages.
"""

import hashlib
import json
import sqlite3
from contextlib import closing
from pathlib import Path

from app.services.legal_sources.cap_fusion import fuse_rankings
from app.services.legal_sources.case_archive import search
from app.services.legal_sources.hybrid_retrieval import encode_local
from app.services.legal_sources.semantic_index import Candidate
from app.services.legal_sources.semantic_storage import load, save


def identity(row):
    return json.dumps([row["case_id"], row["opinion_id"]], separators=(",", ":"))


def read_rows(path, corpus, jurisdiction):
    uri = Path(path).resolve().as_uri() + "?mode=ro"
    with closing(sqlite3.connect(uri, uri=True)) as db:
        db.row_factory = sqlite3.Row
        db.execute("BEGIN")
        count, size = db.execute(
            "SELECT count(*), coalesce(sum(length(CAST(text AS BLOB))),0) FROM opinions WHERE corpus=? AND jurisdiction=?",
            (corpus, jurisdiction),
        ).fetchone()
        if not 1 <= count <= 1000 or size > 32 * 1024 * 1024:
            raise ValueError("Scoped archive exceeds semantic index budget")
        rows = db.execute(
            "SELECT * FROM opinions WHERE corpus=? AND jurisdiction=? ORDER BY case_id, opinion_id LIMIT 1001",
            (corpus, jurisdiction),
        ).fetchall()
    if not 1 <= len(rows) <= 1000:
        raise ValueError("Semantic snapshot requires 1 to 1000 scoped opinions")
    result = [dict(row) for row in rows]
    for row in result:
        if hashlib.sha256(row["text"].encode()).hexdigest() != row["text_sha256"]:
            raise ValueError("Stored opinion hash mismatch")
        row["precedential_status"] = "unverified"
    return result


def revision_key(revision):
    if len(revision) != 40 or any(c not in "0123456789abcdef" for c in revision):
        raise ValueError("Pinned Granite revision required")
    return "granite:" + revision + ":prefix4000-v1"


def build(path, snapshot, *, corpus, jurisdiction, model_dir, revision, encode=encode_local):
    path, snapshot = Path(path), Path(snapshot)
    if path.resolve() == snapshot.resolve():
        raise ValueError("Snapshot must not overwrite archive")
    key = revision_key(revision)
    rows = read_rows(path, corpus, jurisdiction)
    candidates = []
    for start in range(0, len(rows), 12):
        batch = rows[start : start + 12]
        vectors = encode("granite", Path(model_dir), [r["text"][:4000] for r in batch])
        for row, vector in zip(batch, vectors, strict=True):
            candidates.append(
                Candidate(identity(row), corpus, jurisdiction, row["text_sha256"], tuple(vector))
            )
    save(snapshot, candidates, encoder_revision=key)
    return len(candidates)


def retrieve(
    path,
    snapshot,
    query,
    *,
    corpus,
    jurisdiction,
    model_dir,
    revision,
    limit=12,
    encode=encode_local,
):
    if not query.strip() or len(query) > 1000 or not 1 <= limit <= 12:
        raise ValueError("Invalid search budget")
    key = revision_key(revision)
    index = load(Path(snapshot), encoder_revision=key)
    rows = read_rows(path, corpus, jurisdiction)
    by_id = {identity(r): r for r in rows}
    expected = {k: r["text_sha256"] for k, r in by_id.items()}
    actual = {
        c.opinion_id: c.text_sha256
        for c, _ in index.rows
        if c.corpus == corpus and c.jurisdiction == jurisdiction
    }
    if actual != expected or len(actual) != len(index.rows):
        raise ValueError("Semantic snapshot is stale or has a different scope; rebuild it")
    lexical = search(Path(path), query, corpus=corpus, jurisdiction=jurisdiction, limit=limit)
    (q,) = encode("granite", Path(model_dir), [query])
    semantic = index.search(
        q, corpus=corpus, jurisdiction=jurisdiction, encoder_revision=key, limit=limit
    )
    rankings = [[identity(r) for r in lexical], [c.opinion_id for c in semantic]]
    labels = ["bm25", "granite_index"]
    ordered = fuse_rankings(rankings, limit)
    return [
        {
            **by_id[k],
            "retrieval_mode": "independent_hybrid",
            "retrieval_models": labels,
            "retrieval_ranks": {
                name: rank.index(k) + 1
                for name, rank in zip(labels, rankings, strict=True)
                if k in rank
            },
            "encoder_revision": key,
        }
        for k in ordered
    ]
