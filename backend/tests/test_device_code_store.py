import json
from unittest.mock import Mock

import pytest

from app.exceptions import ServiceUnavailableError
from app.redis_utils import RedisError
from app.services.device_code_store import require_device_store, transition


@pytest.mark.parametrize("error", [RedisError, ConnectionError, TimeoutError, OSError, RuntimeError])
def test_failed_transition_never_reports_success(error):
    client = Mock()
    client.eval.side_effect = error("unavailable")
    with pytest.raises(ServiceUnavailableError):
        transition(client, "device", "user", "hash", expected={"status": "approved"},
                   replacement=None, ttl=10)


def test_production_rejects_missing_store():
    with pytest.raises(ServiceUnavailableError):
        require_device_store(None, debug=False)
    assert require_device_store(None, debug=True) is None


@pytest.mark.parametrize("expected,replacement,mode", [
    (None, {"status": "pending"}, "create"),
    ({"status": "pending"}, {"status": "approved"}, "update"),
    ({"status": "approved"}, None, "delete"),
])
def test_transition_supplies_expected_state_and_mapping(expected, replacement, mode):
    client = Mock()
    client.eval.return_value = 1
    assert transition(client, "device", "user", "hash", expected=expected,
                      replacement=replacement, ttl=10)
    args = client.eval.call_args.args
    assert args[1:6] == (2, "device", "user", mode, json.dumps(expected) if expected else "")
    assert args[6:] == ("hash", json.dumps(replacement) if replacement else "", 10)
    client.eval.return_value = 0
    assert not transition(client, "device", "user", "hash", expected=expected,
                          replacement=replacement, ttl=10)


def test_unexpected_store_response_fails_closed():
    client = Mock()
    client.eval.return_value = None
    with pytest.raises(ServiceUnavailableError):
        transition(client, "device", "user", "hash", expected=None,
                   replacement={"status": "pending"}, ttl=10)
