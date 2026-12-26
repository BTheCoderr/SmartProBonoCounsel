"""Dependency-light exact cosine store for small self-hosted installations.

Experimental storage engine; it never opens or alters Chroma's files.
All connections are short-lived, writes transactional, and queries scoped
before ranking. The caller must supply server-authorized tenant identities.
"""

from __future__ import annotations

import heapq
import json
import math
import os
import sqlite3
from contextlib import closing
from pathlib import Path
from typing import Any

from app.services.lexical_index import build_match_query, compile_filter

_SCHEMA = """
CREATE TABLE IF NOT EXISTS collections (
    name TEXT PRIMARY KEY,
    dimensions INTEGER NOT NULL CHECK (dimensions > 0)
);
CREATE TABLE IF NOT EXISTS chunks (
    collection TEXT NOT NULL REFERENCES collections(name),
    chunk_id TEXT NOT NULL,
    document_id TEXT NOT NULL,
    user_id TEXT NOT NULL CHECK (length(user_id) > 0),
    matter_id TEXT NOT NULL DEFAULT '',
    text TEXT NOT NULL,
    metadata TEXT NOT NULL,
    embedding TEXT NOT NULL,
    PRIMARY KEY (collection, chunk_id)
);
CREATE VIRTUAL TABLE IF NOT EXISTS vector_fts USING fts5(
    text, heading, tokenize='porter unicode61 remove_diacritics 2'
);
CREATE TRIGGER IF NOT EXISTS vec_insert AFTER INSERT ON chunks BEGIN
    INSERT INTO vector_fts(rowid,text,heading) VALUES (
        new.rowid,new.text,
        coalesce(json_extract(new.metadata,'$.filename'),'') || ' ' ||
        coalesce(json_extract(new.metadata,'$.doc_context'),'') || ' ' ||
        coalesce(json_extract(new.metadata,'$.section'),'')
    );
END;
CREATE TRIGGER IF NOT EXISTS vec_delete AFTER DELETE ON chunks BEGIN
    DELETE FROM vector_fts WHERE rowid=old.rowid;
END;
CREATE INDEX IF NOT EXISTS vec_user ON chunks(collection, user_id);
CREATE INDEX IF NOT EXISTS vec_matter ON chunks(collection, matter_id);
CREATE INDEX IF NOT EXISTS vec_document ON chunks(collection, document_id);
"""


def _vector(values: list[float]) -> list[float]:
    out = [float(value) for value in values]
    if not out or len(out) > 8192 or not all(math.isfinite(v) for v in out):
        raise ValueError("Invalid embedding")
    if not math.isfinite(math.hypot(*out)):
        raise ValueError("Embedding norm exceeds numeric range")
    return out


def _tenant_scope(condition: dict | None) -> bool:
    """Each possible OR branch must be pinned to an owner or named matter."""
    if not isinstance(condition, dict):
        return False
    for key in ("user_id", "matter_id"):
        value = condition.get(key)
        if isinstance(value, dict) and set(value) == {"$eq"}:
            value = value["$eq"]
        if isinstance(value, str) and value:
            return True
        if key == "matter_id" and isinstance(value, dict) and set(value) == {"$in"}:
            ids = value["$in"]
            if isinstance(ids, list) and ids and all(isinstance(v, str) and v for v in ids):
                return True
    terms = condition.get("$and")
    if isinstance(terms, list) and any(_tenant_scope(term) for term in terms):
        return True
    terms = condition.get("$or")
    return isinstance(terms, list) and bool(terms) and all(_tenant_scope(term) for term in terms)


def _tenant_candidates(condition: dict) -> list[tuple[str, str]]:
    """Conservative indexed candidate scope; the full predicate still decides access.

    For a conjunction, any required tenant condition is sufficient to narrow
    candidates. For a disjunction, collect candidates from every branch.
    Never translate optional metadata or caller-provided SQL identifiers.
    """
    for key in ("user_id", "matter_id"):
        value = condition.get(key)
        if isinstance(value, dict) and set(value) == {"$eq"}:
            value = value["$eq"]
        if isinstance(value, str) and value:
            return [(key, value)]
        if key == "matter_id" and isinstance(value, dict) and set(value) == {"$in"}:
            ids = value["$in"]
            if isinstance(ids, list) and ids and all(isinstance(v, str) and v for v in ids):
                return [(key, item) for item in ids]
    terms = condition.get("$and")
    if isinstance(terms, list):
        for term in terms:
            if _tenant_scope(term):
                return _tenant_candidates(term)
    terms = condition.get("$or")
    if isinstance(terms, list) and terms and all(_tenant_scope(term) for term in terms):
        return [pair for term in terms for pair in _tenant_candidates(term)]
    raise ValueError("user_id or matter_id scope required")


# Fixed SQL and one JSON-bound array per tenant type avoid interpolation
# of user values and SQLite's variable-count limit.
def _candidate_params(collection: str, scope: dict) -> tuple[str, str, str, str]:
    candidates = _tenant_candidates(scope)
    users = sorted({value for column, value in candidates if column == "user_id"})
    matters = sorted({value for column, value in candidates if column == "matter_id"})
    if not users and not matters:
        raise ValueError("user_id or matter_id scope required")
    return collection, json.dumps(users), collection, json.dumps(matters)


def _scope_predicate(scope: dict):
    """Validate the entire filter, then evaluate bound data without SQL generation."""
    compile_filter(scope)

    def matches(condition, user, matter, document, metadata):
        for key, value in condition.items():
            if key in ("$and", "$or"):
                results = [matches(term, user, matter, document, metadata) for term in value]
                if not (all(results) if key == "$and" else any(results)):
                    return False
                continue
            actual = {"user_id": user, "matter_id": matter, "document_id": document}.get(
                key, metadata.get(key)
            )
            if isinstance(value, dict):
                if "$in" in value:
                    if actual is None or actual not in value["$in"]:
                        return False
                elif actual is None or actual != value["$eq"]:
                    return False
            elif actual is None or actual != value:
                return False
        return True

    def allowed(user, matter, document, metadata):
        return int(matches(scope, user, matter, document, json.loads(metadata)))

    return allowed


class SQLiteVectorIndex:
    """Collection-local embeddings, with exact rather than approximate ranking."""

    def __init__(self, path: str | Path):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        # SQLite otherwise creates the database using the process umask.
        # Pre-create new files atomically with owner-only access, before
        # writing document text or creating WAL/SHM sidecars. Do not truncate
        # or change an existing store during startup.
        try:
            fd = os.open(self.path, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
        except FileExistsError:
            pass
        else:
            os.close(fd)
        with closing(self._connect()) as db:
            db.execute("PRAGMA journal_mode=WAL")
            db.executescript(_SCHEMA)
            with db:
                db.execute("BEGIN IMMEDIATE")
                db.execute(
                    "INSERT INTO vector_fts(rowid,text,heading) "
                    "SELECT c.rowid,c.text, "
                    "coalesce(json_extract(c.metadata,'$.filename'),'') || ' ' || "
                    "coalesce(json_extract(c.metadata,'$.doc_context'),'') || ' ' || "
                    "coalesce(json_extract(c.metadata,'$.section'),'') FROM chunks c "
                    "WHERE NOT EXISTS (SELECT 1 FROM vector_fts f WHERE f.rowid=c.rowid)"
                )

    def _connect(self) -> sqlite3.Connection:
        db = sqlite3.connect(self.path, timeout=10)
        db.row_factory = sqlite3.Row
        db.execute("PRAGMA foreign_keys=ON")
        return db

    def add(self, collection: str, chunks: list[dict[str, Any]]) -> list[str]:
        if not collection:
            raise ValueError("Collection name required")
        rows = []
        ids = []
        dimensions = None
        for chunk in chunks:
            metadata = dict(chunk["metadata"])
            owner = metadata.get("user_id")
            if not isinstance(owner, str) or not owner:
                raise ValueError("user_id is required")
            document = metadata.get("document_id")
            if not isinstance(document, str) or not document:
                raise ValueError("document_id is required")
            matter = metadata.get("matter_id") or ""
            if not isinstance(matter, str):
                raise ValueError("Invalid matter_id")
            vector = _vector(chunk["embedding"])
            if dimensions is None:
                dimensions = len(vector)
            if len(vector) != dimensions:
                raise ValueError("Embedding dimensions differ")
            chunk_id = str(chunk["id"])
            if not chunk_id:
                raise ValueError("Chunk id required")
            ids.append(chunk_id)
            rows.append(
                (
                    collection,
                    chunk_id,
                    document,
                    owner,
                    matter,
                    chunk["text"],
                    json.dumps(metadata, allow_nan=False),
                    json.dumps(vector, allow_nan=False),
                )
            )
        if not rows:
            return []
        with closing(self._connect()) as db, db:
            db.execute("BEGIN IMMEDIATE")
            db.execute(
                "INSERT OR IGNORE INTO collections(name, dimensions) VALUES (?, ?)",
                (collection, dimensions),
            )
            current = db.execute(
                "SELECT dimensions FROM collections WHERE name = ?", (collection,)
            ).fetchone()
            if current["dimensions"] != dimensions:
                raise ValueError("Embedding dimensions differ from collection")
            db.executemany(
                "INSERT INTO chunks(collection, chunk_id, document_id, user_id, "
                "matter_id, text, metadata, embedding) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                rows,
            )
        return ids

    @staticmethod
    def _chunk(row: sqlite3.Row) -> dict[str, Any]:
        return {"id": row["chunk_id"], "text": row["text"], "metadata": json.loads(row["metadata"])}

    def search(
        self, collection: str, query: list[float], scope: dict, top_k: int = 10
    ) -> list[dict[str, Any]]:
        if not _tenant_scope(scope):
            raise ValueError("user_id or matter_id scope required")
        if not 1 <= top_k <= 1000:
            raise ValueError("Invalid top_k")
        vector = _vector(query)
        norm = math.hypot(*vector)
        if not norm:
            raise ValueError("Query embedding has zero norm")
        unit = [v / norm for v in vector]
        predicate = _scope_predicate(scope)
        with closing(self._connect()) as db:
            db.create_function("scope_allowed", 4, predicate, deterministic=True)
            dims = db.execute(
                "SELECT dimensions FROM collections WHERE name = ?", (collection,)
            ).fetchone()
            if dims is None:
                return []
            if dims["dimensions"] != len(vector):
                raise ValueError("Query dimensions differ from collection")
            # Indexed tenant candidates are a superset of authorized rows.
            # The original full predicate is retained, including metadata and
            # nested AND/OR conditions. Only authorized embeddings are scored.
            cursor = db.execute(
                "SELECT c.chunk_id,c.text,c.metadata,c.embedding FROM chunks c "
                "WHERE c.rowid IN ("
                "SELECT rowid FROM chunks WHERE collection=? "
                "AND user_id IN (SELECT value FROM json_each(?)) "
                "UNION SELECT rowid FROM chunks WHERE collection=? "
                "AND matter_id IN (SELECT value FROM json_each(?))) "
                "AND scope_allowed(c.user_id,c.matter_id,c.document_id,c.metadata)",
                _candidate_params(collection, scope),
            )

            def scored():
                for row in cursor:
                    stored = _vector(json.loads(row["embedding"]))
                    if len(stored) != len(unit):
                        raise ValueError("Corrupt stored embedding dimensions")
                    size = math.hypot(*stored)
                    similarity = (
                        math.fsum(a * (b / size) for a, b in zip(unit, stored, strict=True))
                        if size
                        else 0.0
                    )
                    yield {**self._chunk(row), "similarity": max(-1.0, min(1.0, similarity))}

            hits = heapq.nsmallest(
                top_k, scored(), key=lambda item: (-item["similarity"], item["id"])
            )
        return [{**hit, "rank": index} for index, hit in enumerate(hits, 1)]

    def document_chunks(
        self, collection: str, document_id: str, scope: dict, limit: int = 20
    ) -> list[dict[str, Any]]:
        if not _tenant_scope(scope):
            raise ValueError("user_id or matter_id scope required")
        if not 1 <= limit <= 10000:
            raise ValueError("Invalid limit")
        predicate = _scope_predicate(scope)
        with closing(self._connect()) as db:
            db.create_function("scope_allowed", 4, predicate, deterministic=True)
            rows = db.execute(
                "SELECT c.chunk_id,c.text,c.metadata FROM chunks c "
                "WHERE c.collection = ? AND c.document_id = ? "
                "AND scope_allowed(c.user_id,c.matter_id,c.document_id,c.metadata) "
                "ORDER BY json_extract(c.metadata, '$.chunk_index'), c.chunk_id LIMIT ?",
                (collection, document_id, limit),
            )
            return [self._chunk(row) for row in rows]

    def delete_document(self, collection: str, document_id: str) -> None:
        """Internal mutation; caller must authorize the document first."""
        with closing(self._connect()) as db, db:
            db.execute(
                "DELETE FROM chunks WHERE collection = ? AND document_id = ?",
                (collection, document_id),
            )

    def retag(
        self,
        collection: str,
        document_id: str,
        *,
        owner: str | None = None,
        matter: str | None = None,
    ) -> None:
        """Internal mutation; empty matter clears sharing, None leaves unchanged."""
        if owner is not None and (not isinstance(owner, str) or not owner):
            raise ValueError("Invalid owner")
        if matter is not None and not isinstance(matter, str):
            raise ValueError("Invalid matter")
        with closing(self._connect()) as db, db:
            db.execute("BEGIN IMMEDIATE")
            if owner is not None:
                db.execute(
                    "UPDATE chunks SET user_id=?, metadata=json_set(metadata,'$.user_id',?) "
                    "WHERE collection=? AND document_id=?",
                    (owner, owner, collection, document_id),
                )
            if matter is not None:
                db.execute(
                    "UPDATE chunks SET matter_id=?, metadata=json_set(metadata,'$.matter_id',?) "
                    "WHERE collection=? AND document_id=?",
                    (matter, matter, collection, document_id),
                )

    def count(self, collection: str) -> int:
        with closing(self._connect()) as db:
            return int(
                db.execute(
                    "SELECT count(*) FROM chunks WHERE collection=?", (collection,)
                ).fetchone()[0]
            )

    def keyword_search(
        self,
        collection: str,
        query: str,
        scope: dict | None,
        limit: int = 30,
        phrases: list[str] | None = None,
    ) -> list[dict[str, Any]]:
        if not _tenant_scope(scope):
            raise ValueError("user_id or matter_id scope required")
        if not 1 <= limit <= 1000:
            raise ValueError("Invalid limit")
        match = build_match_query(query, phrases or ())
        if not match:
            return []
        predicate = _scope_predicate(scope)
        # Filter fragments are generated from a fixed allowlist, with bound values.
        sql = (
            "SELECT c.chunk_id,c.text,c.metadata,bm25(vector_fts,1.0,0.6) AS score "
            "FROM vector_fts JOIN chunks c ON c.rowid=vector_fts.rowid "
            "WHERE vector_fts MATCH ? AND c.collection=? "
            "AND scope_allowed(c.user_id,c.matter_id,c.document_id,c.metadata) "
            "ORDER BY score,c.chunk_id LIMIT ?"
        )
        with closing(self._connect()) as db:
            db.create_function("scope_allowed", 4, predicate, deterministic=True)
            rows = db.execute(sql, (match, collection, limit))
            return [
                {**self._chunk(row), "bm25": -float(row["score"]), "lexical_rank": i}
                for i, row in enumerate(rows, 1)
            ]

    def has_document(self, collection: str, document_id: str) -> bool:
        with closing(self._connect()) as db:
            return (
                db.execute(
                    "SELECT 1 FROM chunks WHERE collection=? AND document_id=? LIMIT 1",
                    (collection, document_id),
                ).fetchone()
                is not None
            )

    def embeddings(self, collection: str, ids: list[str]) -> dict[str, list[float]]:
        with closing(self._connect()) as db:
            out = {}
            for chunk_id in ids:
                row = db.execute(
                    "SELECT embedding FROM chunks WHERE collection=? AND chunk_id=?",
                    (collection, chunk_id),
                ).fetchone()
                if row is not None:
                    out[chunk_id] = _vector(json.loads(row["embedding"]))
            return out

    def delete_ids(self, collection: str, ids: list[str]) -> None:
        with closing(self._connect()) as db, db:
            db.executemany(
                "DELETE FROM chunks WHERE collection=? AND chunk_id=?",
                [(collection, chunk_id) for chunk_id in ids],
            )

    def delete_document_everywhere(self, document_id: str) -> None:
        with closing(self._connect()) as db, db:
            db.execute("DELETE FROM chunks WHERE document_id=?", (document_id,))

    def retag_everywhere(
        self,
        document_id: str,
        *,
        owner: str | None = None,
        matter: str | None = None,
    ) -> None:
        if owner is not None and (not isinstance(owner, str) or not owner):
            raise ValueError("Invalid owner")
        if matter is not None and not isinstance(matter, str):
            raise ValueError("Invalid matter")
        with closing(self._connect()) as db, db:
            db.execute("BEGIN IMMEDIATE")
            if owner is not None:
                db.execute(
                    "UPDATE chunks SET user_id=?, metadata=json_set(metadata,'$.user_id',?) "
                    "WHERE document_id=?",
                    (owner, owner, document_id),
                )
            if matter is not None:
                db.execute(
                    "UPDATE chunks SET matter_id=?, metadata=json_set(metadata,'$.matter_id',?) "
                    "WHERE document_id=?",
                    (matter, matter, document_id),
                )

    def dimensions(self, collection: str) -> int | None:
        with closing(self._connect()) as db:
            row = db.execute(
                "SELECT dimensions FROM collections WHERE name=?", (collection,)
            ).fetchone()
            return int(row[0]) if row is not None else None

    def document_count(self, collection: str) -> int:
        with closing(self._connect()) as db:
            return int(
                db.execute(
                    "SELECT count(DISTINCT document_id) FROM chunks WHERE collection=?",
                    (collection,),
                ).fetchone()[0]
            )
