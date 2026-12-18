"""Atomic Redis-backed hosted admission quotas (no browser fingerprinting)."""

import hmac
import re
import secrets
from datetime import UTC, datetime, timedelta
from hashlib import sha256

from app.exceptions import RateLimitedError, ServiceUnavailableError
from app.redis_utils import RedisError, require_redis

SIGNUP_COOKIE_NAME = "counsel_signup_browser"


def signup_browser_identity(cookie: str | None, secret_key: str) -> tuple[str, str]:
    """Return a daily anonymous id and its signed cookie; no fingerprint or PII."""
    day = datetime.now(UTC).date().isoformat()

    def sign(identity: str) -> str:
        message = f"counsel-signup-browser-v1:{day}:{identity}"
        return hmac.new(secret_key.encode(), message.encode(), sha256).hexdigest()

    if cookie and len(cookie) == 97:
        identity, _, signature = cookie.partition(".")
        if re.fullmatch(r"[0-9a-f]{32}", identity) and re.fullmatch(r"[0-9a-f]{64}", signature):
            if hmac.compare_digest(sign(identity), signature):
                return identity, cookie

    identity = secrets.token_hex(16)
    return identity, f"{identity}.{sign(identity)}"


# Both counters are checked and incremented in one Redis operation. Rejected
# admissions never increment either counter. Keys share a Redis hash slot.
_ADMIT = """
local account_limit = tonumber(ARGV[1])
local global_limit = tonumber(ARGV[2])
local ttl = tonumber(ARGV[3])
local account_used = tonumber(redis.call('GET', KEYS[1]) or '0')
local global_used = tonumber(redis.call('GET', KEYS[2]) or '0')
if account_limit > 0 and account_used >= account_limit then return 1 end
if global_limit > 0 and global_used >= global_limit then return 2 end
if account_limit > 0 then
    redis.call('INCR', KEYS[1])
    redis.call('EXPIRE', KEYS[1], ttl)
end
if global_limit > 0 then
    redis.call('INCR', KEYS[2])
    redis.call('EXPIRE', KEYS[2], ttl)
end
return 0
"""


def _counter_keys(scope: str, subject: str, now: datetime) -> tuple[str, str]:
    prefix = f"hosted-quota:{{{scope}:{now.date().isoformat()}}}"
    account = sha256(subject.encode()).hexdigest()
    return f"{prefix}:account:{account}", f"{prefix}:global"


def read_account_allowance(scope: str, subject: str, limit: int, now: datetime) -> dict:
    """Report the caller's allowance without consuming it or exposing global counters."""
    if not limit:
        return {"limit": None, "used": None, "remaining": None}
    client = require_redis()
    if client is None:
        raise ServiceUnavailableError("Usage limits are temporarily unavailable. Try again later.")
    account_key, _ = _counter_keys(scope, subject, now)
    try:
        used = int(client.get(account_key) or 0)
    except (RedisError, ConnectionError, OSError, ValueError) as exc:
        raise ServiceUnavailableError(
            "Usage limits are temporarily unavailable. Try again later."
        ) from exc
    return {"limit": limit, "used": used, "remaining": max(0, limit - used)}


def consume_daily_quota(scope: str, subject: str, account_limit: int, global_limit: int) -> None:
    """Admit an attempt or raise 429/503. No process-local fallback."""
    if not account_limit and not global_limit:
        return
    now = datetime.now(UTC)
    tomorrow = now.replace(hour=0, minute=0, second=0, microsecond=0) + timedelta(days=1)
    retry_after = max(1, int((tomorrow - now).total_seconds()) + 1)
    account_key, global_key = _counter_keys(scope, subject, now)
    client = require_redis()
    if client is None:
        raise ServiceUnavailableError("Usage limits are temporarily unavailable. Try again later.")
    try:
        result = client.eval(
            _ADMIT,
            2,
            account_key,
            global_key,
            account_limit,
            global_limit,
            retry_after + 60,
        )
    except (RedisError, ConnectionError, OSError) as exc:
        raise ServiceUnavailableError(
            "Usage limits are temporarily unavailable. Try again later."
        ) from exc

    if result == 0:
        return
    if result in (1, 2):
        message = (
            f"Your daily {scope} allowance has been reached."
            if result == 1
            else "This instance has reached its daily allowance."
        )
        raise RateLimitedError(
            f"{message} Limits reset at midnight UTC.",
            headers={"Retry-After": str(retry_after)},
        )
    raise ServiceUnavailableError("Usage limits are temporarily unavailable. Try again later.")
