from unittest.mock import Mock

import pytest
from fastapi import HTTPException

from app.redis_utils import RedisError
from app.services.revocation_store import persist_shared_revocation


@pytest.mark.parametrize("key", ["revoked_token:test", "revoked_user:test"])
def test_acknowledged_write(key):
    client = Mock()
    client.setex.return_value = True
    assert persist_shared_revocation(client, key, 60, debug=False)
    client.setex.assert_called_once_with(key, 60, "1")


@pytest.mark.parametrize("error", [RedisError, ConnectionError, TimeoutError, OSError, RuntimeError])
def test_failed_write_is_unavailable(error):
    client = Mock()
    client.setex.side_effect = error("offline")
    with pytest.raises(HTTPException) as exc:
        persist_shared_revocation(client, "revoked_token:test", 60, debug=False)
    assert exc.value.status_code == 503
    assert not persist_shared_revocation(client, "revoked_token:test", 60, debug=True)


@pytest.mark.parametrize("result", [None, False, 0])
def test_unacknowledged_write_is_unavailable(result):
    client = Mock()
    client.setex.return_value = result
    with pytest.raises(HTTPException) as exc:
        persist_shared_revocation(client, "revoked_user:test", 60, debug=False)
    assert exc.value.status_code == 503


def test_missing_store_is_only_allowed_in_debug():
    with pytest.raises(HTTPException) as exc:
        persist_shared_revocation(None, "revoked_token:test", 60, debug=False)
    assert exc.value.status_code == 503
    assert not persist_shared_revocation(None, "revoked_token:test", 60, debug=True)
