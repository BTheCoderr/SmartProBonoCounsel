"""Hosted registration proof and email admission security tests."""

from concurrent.futures import ThreadPoolExecutor
from unittest.mock import Mock
from uuid import uuid4

import pytest

from app.exceptions import RateLimitedError, ServiceUnavailableError
from app.services import registration_verification as verification


def test_redis_unavailable_fails_closed(monkeypatch):
    monkeypatch.setattr(verification, "require_redis", lambda: None)
    with pytest.raises(ServiceUnavailableError):
        verification.issue_code("alice@example.com")
    with pytest.raises(ServiceUnavailableError):
        verification.check_code("alice@example.com", "x" * 43)
    with pytest.raises(ServiceUnavailableError):
        verification.consume_code("alice@example.com", "x" * 43)
    with pytest.raises(ServiceUnavailableError):
        verification.admit_email_attempt("alice@example.com", "192.0.2.1")


def test_quota_checks_all_dimensions_without_plaintext(monkeypatch):
    client = Mock()
    client.eval.return_value = 0
    monkeypatch.setattr(verification, "require_redis", lambda: client)
    with pytest.raises(RateLimitedError):
        verification.admit_email_attempt("alice@example.com", "192.0.2.1")
    args = client.eval.call_args.args
    assert args[1] == 3
    assert "alice@example.com" not in str(args[2:5])
    assert "192.0.2.1" not in str(args[2:5])


def test_proof_is_bound_to_email_and_single_use():
    if verification.require_redis() is None:
        pytest.skip("Redis integration service is not available")
    email = f"{uuid4().hex}@example.com"
    code = verification.issue_code(email)
    assert verification.check_code(email, code)
    assert not verification.check_code("other@example.com", code)
    assert not verification.consume_code("other@example.com", code)
    with ThreadPoolExecutor(max_workers=8) as pool:
        results = list(pool.map(lambda _: verification.consume_code(email, code), range(12)))
    assert sum(results) == 1
    assert not verification.check_code(email, code)


def test_code_storage_uses_expiry_and_no_plaintext(monkeypatch):
    client = Mock()
    client.set.return_value = True
    monkeypatch.setattr(verification, "require_redis", lambda: client)
    code = verification.issue_code("alice@example.com")
    args = client.set.call_args.args
    assert code not in args[0]
    assert "alice@example.com" not in args[0]
    assert client.set.call_args.kwargs == {"ex": 900, "nx": True}
