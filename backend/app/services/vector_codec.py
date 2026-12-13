"""Backward-compatible binary embeddings; no mandatory third-party dependency."""

import json
import math
import struct

_MAGIC = b"CV1\x00"


def encode_embedding(values: list[float]) -> bytes:
    """Lossless little-endian float64, preserving existing cosine semantics."""
    return _MAGIC + struct.pack(f"<{len(values)}d", *values)


def decode_embedding(value: str | bytes, dimensions: int | None = None) -> list[float]:
    if isinstance(value, str):
        values = [float(item) for item in json.loads(value)]
    elif isinstance(value, bytes) and value.startswith(_MAGIC):
        size = len(value) - len(_MAGIC)
        if size <= 0 or size % 8 or size > 8192 * 8:
            raise ValueError("Corrupt binary embedding")
        values = list(struct.unpack_from(f"<{size // 8}d", value, len(_MAGIC)))
    else:
        raise ValueError("Unknown embedding encoding")
    if not values or len(values) > 8192 or not all(math.isfinite(v) for v in values):
        raise ValueError("Invalid stored embedding")
    if dimensions is not None and len(values) != dimensions:
        raise ValueError("Corrupt stored embedding dimensions")
    if not math.isfinite(math.hypot(*values)):
        raise ValueError("Embedding norm exceeds numeric range")
    return values
