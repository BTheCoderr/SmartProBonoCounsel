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


@pytest.mark.asyncio
async def test_pending_jobs_share_one_account_slot(monkeypatch):
    import asyncio

    from app.services import job_queue

    monkeypatch.setattr(
        job_queue, "settings", job_queue.settings.model_copy(update={"hosted_account_active_jobs": 1})
    )
    manager = job_queue.JobManager()
    monkeypatch.setattr(manager, "_get_redis", lambda: None)
    release = asyncio.Event()

    async def work():
        await release.wait()
        return {"done": True}

    first = await manager.submit(work, user_id="alice", endpoint="/chat")
    with pytest.raises(RateLimitedError):
        await manager.submit(work, user_id="alice", endpoint="/chat")
    second = await manager.submit(work, user_id="bob", endpoint="/chat")
    release.set()
    await asyncio.gather(manager._tasks[first], manager._tasks[second])
    await asyncio.sleep(0)
    third = await manager.submit(work, user_id="alice", endpoint="/chat")
    await manager._tasks[third]


@pytest.mark.asyncio
async def test_ingestion_limits_count_original_bytes_and_imports(monkeypatch):
    from types import SimpleNamespace
    from unittest.mock import AsyncMock

    from app.exceptions import AppError
    from app.models.schemas import ConnectorType
    from app.services import documents

    monkeypatch.setattr(
        documents,
        "settings",
        documents.settings.model_copy(
            update={
                "hosted_max_file_bytes": 10,
                "hosted_account_storage_bytes": 20,
                "hosted_daily_upload_limit": 5,
            }
        ),
    )
    service = documents.DocumentService.__new__(documents.DocumentService)
    import asyncio

    service._hosted_upload_lock = asyncio.Lock()
    monkeypatch.setattr(
        service, "_read_visible_documents", AsyncMock(return_value=[SimpleNamespace(size=15)])
    )
    underlying = AsyncMock(return_value=object())
    monkeypatch.setattr(service, "_upload_and_index", underlying)
    quota = Mock()
    monkeypatch.setattr(hosted_quota, "consume_daily_quota", quota)
    with pytest.raises(AppError) as oversized:
        await service.upload_and_index(b"x" * 11, "x.txt", "text/plain", "alice")
    assert oversized.value.status_code == 413
    with pytest.raises(RateLimitedError):
        await service.upload_and_index(b"x" * 6, "x.txt", "text/plain", "alice")
    underlying.assert_not_awaited()
    quota.assert_not_called()
    await service.upload_and_index(
        b"x" * 5, "x.txt", "text/plain", "alice", source=ConnectorType.GOOGLE_DRIVE
    )
    quota.assert_called_once_with("upload", "alice", 5, 0)
    underlying.assert_awaited_once()

def test_signup_browser_cookie_is_signed_and_reused():
    secret = "unit-test-signing-key"
    identity, token = hosted_quota.signup_browser_identity(None, secret)
    assert hosted_quota.signup_browser_identity(token, secret) == (identity, token)
    other_id, other_token = hosted_quota.signup_browser_identity(token, "different-key")
    assert other_id != identity
    assert other_token != token
    tampered = token[:-1] + ("0" if token[-1] != "0" else "1")
    assert hosted_quota.signup_browser_identity(tampered, secret)[0] != identity


def test_allowance_reads_are_scoped_and_non_consuming(monkeypatch):
    from datetime import UTC, datetime

    now = datetime(2026, 12, 12, 12, tzinfo=UTC)
    client = Mock()
    client.get.return_value = "3"
    monkeypatch.setattr(hosted_quota, "require_redis", lambda: client)
    assert hosted_quota.read_account_allowance("research", "alice", 15, now) == {
        "limit": 15, "used": 3, "remaining": 12
    }
    alice_key = client.get.call_args.args[0]
    hosted_quota.read_account_allowance("research", "bob", 15, now)
    assert client.get.call_args.args[0] != alice_key
    assert "alice" not in alice_key
    assert "2026-12-12" in alice_key
    client.eval.assert_not_called()
    assert hosted_quota.read_account_allowance("research", "alice", 0, now) == {
        "limit": None, "used": None, "remaining": None
    }
    assert client.get.call_count == 2
