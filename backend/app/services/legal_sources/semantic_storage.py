"""Experimental local semantic snapshots; operator-only, not runtime enabled."""

import json
import os
import tempfile
from dataclasses import asdict
from pathlib import Path

from app.services.legal_sources.semantic_index import Candidate, SemanticIndex

MAX_BYTES = 128 * 1024 * 1024


def save(path: Path, candidates, *, encoder_revision):
    index = SemanticIndex(candidates, encoder_revision=encoder_revision)
    payload = json.dumps(
        {
            "version": 1,
            "encoder_revision": encoder_revision,
            "candidates": [asdict(c) for c, _ in index.rows],
        },
        allow_nan=False,
        separators=(",", ":"),
    ).encode()
    if len(payload) > MAX_BYTES:
        raise ValueError("Snapshot too large")
    fd, name = tempfile.mkstemp(dir=path.parent)
    try:
        with os.fdopen(fd, "wb") as stream:
            stream.write(payload)
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(name, path)
    finally:
        if os.path.exists(name):
            os.unlink(name)


def load(path: Path, *, encoder_revision):
    with path.open("rb") as stream:
        raw = stream.read(MAX_BYTES + 1)
    if len(raw) > MAX_BYTES:
        raise ValueError("Snapshot too large")
    data = json.loads(raw)
    if data["version"] != 1 or data["encoder_revision"] != encoder_revision:
        raise ValueError("Snapshot version or encoder mismatch")
    return SemanticIndex(
        [Candidate(**{**row, "vector": tuple(row["vector"])}) for row in data["candidates"]],
        encoder_revision=encoder_revision,
    )
