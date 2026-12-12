"""Fictional fixtures only; no external corpus or network needed."""
import hashlib
import json

import pytest

from app.services.legal_sources.cap import iter_cases, normalize_case


def fixture():
    return {
        "id": 123,
        "jurisdiction": {"slug": "ri"},
        "name": "Fictional v. Example",
        "decision_date": "2000-01-01",
        "citations": [{"cite": "Fictional citation"}],
        "casebody": {"data": {"opinions": [{"text": "Example opinion."}]}},
    }


def test_normalize():
    case = normalize_case(fixture())
    assert case["jurisdiction"] == "US-RI"
    assert case["source_id"] == "123"
    assert case["precedential_status"] == "unverified"
    assert case["text_sha256"] == hashlib.sha256(b"Example opinion.").hexdigest()


def test_other_jurisdiction():
    record = fixture()
    record["jurisdiction"]["slug"] = "ma"
    with pytest.raises(ValueError):
        normalize_case(record)


def test_missing_opinion():
    record = fixture()
    record["casebody"]["data"]["opinions"] = []
    with pytest.raises(ValueError):
        normalize_case(record)


def test_bounded_read(tmp_path):
    path = tmp_path / "cases.jsonl"
    path.write_text((json.dumps(fixture()) + "\n") * 3, encoding="utf-8")
    assert len(list(iter_cases(path, limit=2))) == 2
    with pytest.raises(ValueError):
        list(iter_cases(path, limit=1001))
