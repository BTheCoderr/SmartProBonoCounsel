"""Atomic Redis state transitions for one-time device codes."""

import json

from app.exceptions import ServiceUnavailableError
from app.redis_utils import RedisError

_ERRORS = (RedisError, ConnectionError, TimeoutError, OSError, RuntimeError)

# Both keys are owned by the same grant. Compare the complete stored state
# before editing or deleting it; a stale poll cannot recreate a spent code.
_TRANSITION = """
local current = redis.call('GET', KEYS[1])
local mapping = redis.call('GET', KEYS[2])
if ARGV[1] == 'create' then
    if current or mapping then return 0 end
else
    if current ~= ARGV[2] or mapping ~= ARGV[3] then return 0 end
end
if ARGV[1] == 'delete' then
    redis.call('DEL', KEYS[1], KEYS[2])
else
    redis.call('SET', KEYS[1], ARGV[4], 'EX', ARGV[5])
    redis.call('SET', KEYS[2], ARGV[3], 'EX', ARGV[5])
end
return 1
"""


def transition(
    client,
    device_key: str,
    user_key: str,
    device_hash: str,
    *,
    expected: dict | None,
    replacement: dict | None,
    ttl: int,
) -> bool:
    if expected is None and replacement is None:
        raise ValueError("Missing device code state")
    mode = "create" if expected is None else ("delete" if replacement is None else "update")
    try:
        result = client.eval(
            _TRANSITION,
            2,
            device_key,
            user_key,
            mode,
            json.dumps(expected) if expected is not None else "",
            device_hash,
            json.dumps(replacement) if replacement is not None else "",
            max(1, ttl),
        )
    except _ERRORS:
        raise ServiceUnavailableError("Device sign-in temporarily unavailable") from None
    if result not in (0, 1):
        raise ServiceUnavailableError("Device sign-in temporarily unavailable")
    return result == 1


def require_device_store(client, *, debug: bool):
    """Production must never use a process-local grant after Redis fails."""
    if client is None and not debug:
        raise ServiceUnavailableError("Device sign-in temporarily unavailable")
    return client
