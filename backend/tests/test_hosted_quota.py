"""Hosted quotas cannot be bypassed by changing browsers or racing requests."""

from concurrent.futures import ThreadPoolExecutor
from unittest.mock import Mock
from uuid import uuid4

import pytest

from app.exceptions import RateLimitedError, ServiceUnavailableError
from app.services import hosted_quota


def test_disabled_quota_does_not_need_redis(monkeypatch):
    client = Mock(side_effect=AssertionError("Redis must not be called"))
    monkeypatch.setattr(hosted_quota, "require_redis", client)
    hosted_quota.consume_daily_quota("workspace", "user", 0, 0)


@pytest.mark.parametrize("failure", ["unavailable", "connection"])
def test_enabled_quota_fails_closed(monkeypatch, failure):
    client = None
    if failure == "connection":
        client = Mock()
        client.eval.side_effect = ConnectionError("unavailable")
    monkeypatch.setattr(hosted_quota, "require_redis", lambda: client)
    with pytest.raises(ServiceUnavailableError):
        hosted_quota.consume_daily_quota("workspace", "user", 5, 100)


@pytest.mark.parametrize("result", [1, 2])
def test_limit_returns_429_and_retry_after(monkeypatch, result):
    client = Mock()
    client.eval.return_value = result
    monkeypatch.setattr(hosted_quota, "require_redis", lambda: client)
    with pytest.raises(RateLimitedError) as exc:
        hosted_quota.consume_daily_quota("workspace", "user", 5, 100)
    assert int(exc.value.headers["Retry-After"]) > 0


def test_real_redis_atomic_account_and_global_quota():
    if hosted_quota.require_redis() is None:
        pytest.skip("Redis integration service is not available")

    scope = f"test-{uuid4().hex}"

    def admit(subject):
        try:
            hosted_quota.consume_daily_quota(scope, subject, 4, 7)
            return True
        except RateLimitedError:
            return False

    with ThreadPoolExecutor(max_workers=8) as pool:
        assert sum(pool.map(admit, ["same-account"] * 12)) == 4
        assert sum(pool.map(admit, [f"other-{i}" for i in range(12)])) == 3
    assert admit("another") is False
