"""Experimental offline CAP JSONL normalizer. No network or database writes.

Historical opinions are not evidence of current precedential validity.
Only operator-reviewed public exports should be supplied.
"""

import hashlib
import json
from pathlib import Path


def normalize_case(record: dict) -> dict:
    jurisdiction = record.get("jurisdiction") or {}
    if jurisdiction.get("slug") != "ri":
        raise ValueError("Only Rhode Island records are supported")
    case_id = str(record.get("id") or "")
    if not case_id.isascii() or not case_id.isdecimal():
        raise ValueError("Invalid CAP case ID")
    body = record.get("casebody") or {}
    data = body.get("data", body)
    if not isinstance(data, dict):
        raise ValueError("Expected structured CAP casebody")
    opinions = data.get("opinions") or []
    text = "\n\n".join(o["text"] for o in opinions if isinstance(o.get("text"), str))
    if not text.strip():
        raise ValueError("Missing opinion text")
    return {
        "source": "Harvard Caselaw Access Project",
        "source_id": case_id,
        "jurisdiction": "US-RI",
        "title": record.get("name_abbreviation") or record.get("name") or "",
        "decision_date": record.get("decision_date"),
        "citations": [c["cite"] for c in record.get("citations", []) if c.get("cite")],
        "text": text,
        "text_sha256": hashlib.sha256(text.encode("utf-8")).hexdigest(),
        "precedential_status": "unverified",
    }


def iter_cases(path: Path, limit: int = 100):
    if not 1 <= limit <= 1000:
        raise ValueError("Limit must be between 1 and 1000")
    with path.open("rb") as stream:
        for _ in range(limit):
            line = stream.readline(8 * 1024 * 1024 + 1)
            if not line:
                break
            if len(line) > 8 * 1024 * 1024:
                raise ValueError("Oversized record")
            yield normalize_case(json.loads(line))
