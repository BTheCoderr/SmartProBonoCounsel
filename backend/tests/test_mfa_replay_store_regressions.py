"""Production MFA must never fall back to process-local replay tracking."""
from unittest.mock import Mock

import pyotp
import pytest

from app import redis_utils
from app.services import mfa


@pytest.mark.parametrize("redis_failure", ["unavailable", "operation_error"])
def test_production_mfa_fails_closed(monkeypatch, redis_failure):
    monkeypatch.setattr(mfa, "settings", mfa.settings.model_copy(update={"debug": False}))
    client = None
    if redis_failure == "operation_error":
        client = Mock()
        client.set.side_effect = ConnectionError("Redis unavailable")
        client.exists.side_effect = ConnectionError("Redis unavailable")
    monkeypatch.setattr(redis_utils, "require_redis", lambda: client)
    monkeypatch.setattr(mfa, "_used_totp_codes", {})
    monkeypatch.setattr(mfa, "_consumed_challenges", {})
    secret = mfa.generate_secret()
    code = pyotp.TOTP(secret).now()
    token = mfa.create_challenge_token("test-user", now=1000)
    assert mfa.verify_totp(secret, code)
    assert not mfa.verify_totp_once("test-user", secret, code)
    assert mfa.verify_challenge_token(token, now=1001) is None
    assert not mfa.consume_challenge_token(token, now=1001)
    assert not mfa._used_totp_codes
    assert not mfa._consumed_challenges


def test_development_mfa_fallback_remains_single_use(monkeypatch):
    monkeypatch.setattr(mfa, "settings", mfa.settings.model_copy(update={"debug": True}))
    monkeypatch.setattr(redis_utils, "require_redis", lambda: None)
    monkeypatch.setattr(mfa, "_used_totp_codes", {})
    monkeypatch.setattr(mfa, "_consumed_challenges", {})
    secret = mfa.generate_secret()
    code = pyotp.TOTP(secret).now()
    assert mfa.verify_totp_once("test-user", secret, code)
    assert not mfa.verify_totp_once("test-user", secret, code)
    token = mfa.create_challenge_token("test-user", now=1000)
    assert mfa.verify_challenge_token(token, now=1001) == "test-user"
    assert mfa.consume_challenge_token(token, now=1001)
    assert not mfa.consume_challenge_token(token, now=1002)
    assert mfa.verify_challenge_token(token, now=1002) is None
