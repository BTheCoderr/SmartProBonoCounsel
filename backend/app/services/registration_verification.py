"""Opt-in hosted registration proof and shared public email admission limits."""

import hmac
import logging
import secrets
from datetime import UTC, datetime, timedelta
from hashlib import sha256
from html import escape

from app.config import settings
from app.exceptions import RateLimitedError, ServiceUnavailableError
from app.redis_utils import RedisError, require_redis

logger = logging.getLogger(__name__)
CODE_TTL = 900

# All three counters are checked before any increment, in one Redis hash slot.
_ADMIT_EMAIL = """
for i = 1, 3 do
    if tonumber(redis.call('GET', KEYS[i]) or '0') >= tonumber(ARGV[i]) then
        return 0
    end
end
for i = 1, 3 do
    redis.call('INCR', KEYS[i])
    redis.call('EXPIRE', KEYS[i], tonumber(ARGV[4]))
end
return 1
"""
_CONSUME = """
if redis.call('GET', KEYS[1]) ~= '1' then return 0 end
redis.call('DEL', KEYS[1])
return 1
"""


def _digest(value: str) -> str:
    return hmac.new(settings.secret_key.encode(), value.encode(), sha256).hexdigest()


def _client():
    client = require_redis()
    if client is None:
        raise ServiceUnavailableError("Registration security is temporarily unavailable")
    return client


def admit_email_attempt(email: str, ip: str) -> None:
    """Share quotas between registration and password recovery, even for unknown users."""
    now = datetime.now(UTC)
    tomorrow = now.replace(hour=0, minute=0, second=0, microsecond=0) + timedelta(days=1)
    retry = max(1, int((tomorrow - now).total_seconds()) + 1)
    prefix = f"hosted-email:{{{now.date().isoformat()}}}"
    keys = (
        f"{prefix}:address:{_digest('email:' + email)}",
        f"{prefix}:ip:{_digest('ip:' + ip)}",
        f"{prefix}:global",
    )
    try:
        admitted = _client().eval(
            _ADMIT_EMAIL,
            3,
            *keys,
            settings.hosted_email_daily_per_address,
            settings.hosted_email_daily_per_ip,
            settings.hosted_email_daily_global,
            retry + 60,
        )
    except (RedisError, OSError, ConnectionError) as exc:
        raise ServiceUnavailableError("Registration security is temporarily unavailable") from exc
    if admitted != 1:
        raise RateLimitedError("Daily email request allowance reached", headers={"Retry-After": str(retry)})


def _code_key(email: str, code: str) -> str:
    # The key binds the code to the exact normalized email; neither is stored in plaintext.
    return "registration-proof:v1:" + _digest("registration:" + email + ":" + code)


def issue_code(email: str) -> str:
    code = secrets.token_urlsafe(32)
    try:
        stored = _client().set(_code_key(email, code), "1", ex=CODE_TTL, nx=True)
    except (RedisError, OSError, ConnectionError) as exc:
        raise ServiceUnavailableError("Registration security is temporarily unavailable") from exc
    if not stored:
        raise ServiceUnavailableError("Registration security is temporarily unavailable")
    return code


def check_code(email: str, code: str | None) -> bool:
    if not code or len(code) != 43:
        return False
    try:
        return _client().get(_code_key(email, code)) == "1"
    except (RedisError, OSError, ConnectionError) as exc:
        raise ServiceUnavailableError("Registration security is temporarily unavailable") from exc


def consume_code(email: str, code: str | None) -> bool:
    if not code or len(code) != 43:
        return False
    try:
        return _client().eval(_CONSUME, 1, _code_key(email, code)) == 1
    except (RedisError, OSError, ConnectionError) as exc:
        raise ServiceUnavailableError("Registration security is temporarily unavailable") from exc


async def deliver_code(email: str) -> None:
    """Generate and send after the response; never log the address or proof."""
    import asyncio

    from app.services.email import send_transactional_email

    try:
        code = await asyncio.to_thread(issue_code, email)
        await send_transactional_email(
            email,
            "Your SmartProBono Counsel registration code",
            "<p>Enter this code on the registration form to create your account:</p>"
            f"<p><strong>{escape(code)}</strong></p>"
            "<p>Expires in 15 minutes. Ignore this message if you did not request it.</p>",
        )
    except Exception as exc:
        logger.warning("Registration email delivery failed: %s", type(exc).__name__)
