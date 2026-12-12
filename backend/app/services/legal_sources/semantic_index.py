"""Experimental independent semantic candidate retrieval, not enabled in runtime.

Operator supplies vectors from one reviewed local encoder revision. This
bounded in-memory index is intended for evaluation before persistent indexing.
"""

import math
from dataclasses import dataclass


def unit(vector):
    if not vector or len(vector) > 4096 or not all(math.isfinite(v) for v in vector):
        raise ValueError("Invalid vector")
    norm = math.hypot(*vector)
    if not norm or not math.isfinite(norm):
        raise ValueError("Invalid norm")
    return tuple(v / norm for v in vector)


@dataclass(frozen=True)
class Candidate:
    opinion_id: str
    corpus: str
    jurisdiction: str
    text_sha256: str
    vector: tuple


class SemanticIndex:
    def __init__(self, candidates, *, encoder_revision):
        self.encoder_revision = encoder_revision
        if not encoder_revision or not 1 <= len(candidates) <= 1000:
            raise ValueError("Encoder revision and bounded corpus required")
        self.rows = tuple((c, unit(c.vector)) for c in candidates)
        self.width = len(self.rows[0][1])
        keys = set()
        for c, v in self.rows:
            key = (c.corpus, c.opinion_id)
            if key in keys or len(v) != self.width or not c.corpus or not c.opinion_id:
                raise ValueError("Invalid candidate identity or dimensions")
            if len(c.text_sha256) != 64 or any(x not in "0123456789abcdef" for x in c.text_sha256):
                raise ValueError("Invalid source hash")
            keys.add(key)

    def search(self, vector, *, corpus, jurisdiction, encoder_revision, limit=12):
        if (
            not corpus
            or not jurisdiction
            or encoder_revision != self.encoder_revision
            or not 1 <= limit <= 50
        ):
            raise ValueError("Invalid search scope or encoder revision")
        q = unit(vector)
        if len(q) != self.width:
            raise ValueError("Query dimensions mismatch")
        hits = [
            (sum(a * b for a, b in zip(q, v)), c)
            for c, v in self.rows
            if c.corpus == corpus and c.jurisdiction == jurisdiction
        ]
        return [c for _, c in sorted(hits, key=lambda h: (-h[0], h[1].opinion_id))[:limit]]
