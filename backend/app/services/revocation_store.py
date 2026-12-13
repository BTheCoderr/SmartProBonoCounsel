"""Require acknowledged shared revocation writes in production."""

from fastapi import HTTPException

from app.redis_utils import RedisError

_ERRORS = (RedisError, ConnectionError, TimeoutError, OSError, RuntimeError)


def persist_shared_revocation(client, key: str, ttl: int, *, debug: bool) -> bool:
    """Return whether the shared store acknowledged the revocation.

    Development may rely on local persistence; production must not report a
    successful revocation unless the shared store accepted it.
    """
    if client is not None:
        try:
            if client.setex(key, ttl, "1") is True:
                return True
        except _ERRORS:
            pass
    if not debug:
        raise HTTPException(status_code=503, detail="Session revocation unavailable")
    return False
