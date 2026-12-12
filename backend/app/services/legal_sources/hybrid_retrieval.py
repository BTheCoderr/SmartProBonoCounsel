"""Bounded, optional semantic reranking of public historical opinions.

The lexical shortlist remains the candidate pool. This does not yet provide
corpus-wide semantic recall; no claim that it beats BM25. Local model folders
are configured by the operator, never downloaded during a request. No client
documents enter this index. Query encoding occurs locally on CPU.
"""

from __future__ import annotations

import math
import os
from functools import lru_cache
from pathlib import Path
from threading import Lock

from app.services.legal_sources.cap_fusion import fuse_rankings

MAX_CANDIDATES = 12
MAX_CHARS = 4000
_ENCODER_LOCK = Lock()


def configured_encoders() -> list[tuple[str, Path]]:
    out = []
    for name, env in (
        ("legalbert", "COUNSEL_LEGALBERT_DIR"),
        ("granite", "COUNSEL_GRANITE_DIR"),
    ):
        value = os.environ.get(env, "").strip()
        if value:
            path = Path(value)
            if not path.is_absolute() or not path.is_dir():
                raise ValueError(f"Invalid local {name} model directory")
            out.append((name, path.resolve()))
    return out


@lru_cache(maxsize=2)
def _load(name: str, path: str):
    if not Path(path).is_absolute() or not Path(path).is_dir():
        raise ValueError("A local model directory is required")
    if name == "granite":
        from sentence_transformers import SentenceTransformer

        return SentenceTransformer(
            path,
            device="cpu",
            local_files_only=True,
            trust_remote_code=False,
            model_kwargs={"use_safetensors": True},
        )
    if name == "legalbert":
        from transformers import AutoModel, AutoTokenizer

        tokenizer = AutoTokenizer.from_pretrained(
            path,
            local_files_only=True,
            trust_remote_code=False,
            revision="e8caa122d3b333467f1ca8f88dccc1b16588dc08",
        )
        model = AutoModel.from_pretrained(
            path,
            local_files_only=True,
            trust_remote_code=False,
            use_safetensors=True,
            revision="e8caa122d3b333467f1ca8f88dccc1b16588dc08",
        )
        model.eval()
        return tokenizer, model
    raise ValueError("Unsupported encoder")


def encode_local(name: str, path: Path, texts: list[str]) -> list[list[float]]:
    if not 1 <= len(texts) <= MAX_CANDIDATES + 1:
        raise ValueError("Encoder batch exceeds cap")
    if any(len(t) > MAX_CHARS for t in texts):
        raise ValueError("Encoder text exceeds cap")
    with _ENCODER_LOCK:
        encoder = _load(name, str(path))
        if name == "granite":
            return encoder.encode(
                texts, normalize_embeddings=True, batch_size=4, show_progress_bar=False
            ).tolist()
        import torch

        tokenizer, model = encoder
        vectors = []
        for start in range(0, len(texts), 4):
            batch = tokenizer(
                texts[start : start + 4],
                padding=True,
                truncation=True,
                max_length=512,
                return_tensors="pt",
            )
            with torch.inference_mode():
                hidden = model(**batch).last_hidden_state
                mask = batch["attention_mask"].unsqueeze(-1)
                pooled = (hidden * mask).sum(dim=1) / mask.sum(dim=1).clamp(min=1)
                vectors.extend(torch.nn.functional.normalize(pooled, dim=1).tolist())
        return vectors


def semantic_order(ids: list[str], vectors: list[list[float]]) -> list[str]:
    if len(vectors) != len(ids) + 1 or not vectors[0]:
        raise ValueError("Unexpected vector shape")
    width = len(vectors[0])
    normalized = []
    for vec in vectors:
        if len(vec) != width or not all(math.isfinite(x) for x in vec):
            raise ValueError("Invalid embedding")
        norm = math.sqrt(sum(x * x for x in vec))
        if not norm:
            raise ValueError("Zero embedding")
        normalized.append([x / norm for x in vec])
    scores = [sum(a * b for a, b in zip(normalized[0], vec, strict=True)) for vec in normalized[1:]]
    return [ids[i] for i in sorted(range(len(ids)), key=lambda i: (-scores[i], ids[i]))]


def rank_candidates(
    query: str, hits: list[dict], *, encoders=None, encode=encode_local
) -> list[dict]:
    """Reorder the bounded BM25 candidates, preserving provenance and ranks."""
    if len(hits) > MAX_CANDIDATES or len(query) > 1000:
        raise ValueError("Hybrid retrieval budget exceeded")
    if not hits:
        return []
    if encoders is None:
        encoders = configured_encoders()
    ids = [str(hit["rowid"]) for hit in hits]
    if len(set(ids)) != len(ids):
        raise ValueError("Duplicate candidate IDs")
    rankings = [ids]
    labels = ["bm25"]
    texts = [query] + [hit["excerpt"][:MAX_CHARS] for hit in hits]
    for name, path in encoders:
        rankings.append(semantic_order(ids, encode(name, path, texts)))
        labels.append(name)
    ordered = fuse_rankings(rankings, len(ids)) if encoders else ids
    by_id = dict(zip(ids, hits, strict=True))
    return [
        {
            **by_id[key],
            "retrieval_mode": "hybrid_rerank" if encoders else "bm25",
            "retrieval_models": labels,
            "retrieval_ranks": {
                label: ranking.index(key) + 1
                for label, ranking in zip(labels, rankings, strict=True)
            },
        }
        for key in ordered
    ]
