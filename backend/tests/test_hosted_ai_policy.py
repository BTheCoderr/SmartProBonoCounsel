"""Zero-spend hosted policy regressions (no real provider calls)."""

from types import SimpleNamespace
from unittest.mock import Mock

import pytest

from app.services import llm_clients, provider_policy, user_keys


@pytest.mark.parametrize(
    "provider",
    ["openai", "anthropic", "google", "voyage", "cohere", "self_hosted", "api.groq.com"],
)
def test_zero_spend_overrides_allowlist(monkeypatch, provider):
    monkeypatch.setattr(
        provider_policy,
        "settings",
        SimpleNamespace(
            hosted_zero_ai_spend=True,
            hipaa_enforcement_enabled=False,
            approved_ai_providers=[provider],
        ),
    )
    with pytest.raises(provider_policy.ProviderNotAllowedError, match="disabled"):
        provider_policy.enforce_provider_allowed(provider)


def test_private_mode_preserves_existing_allowlist_behavior(monkeypatch):
    monkeypatch.setattr(
        provider_policy,
        "settings",
        SimpleNamespace(hosted_zero_ai_spend=False, hipaa_enforcement_enabled=False),
    )
    provider_policy.enforce_provider_allowed("openai")


@pytest.mark.parametrize("async_", [False, True])
def test_openai_factory_never_creates_client_in_zero_spend(monkeypatch, async_):
    monkeypatch.setattr(llm_clients, "settings", SimpleNamespace(hosted_zero_ai_spend=True))
    sync_factory = Mock()
    async_factory = Mock()
    monkeypatch.setattr(llm_clients, "OpenAI", sync_factory)
    monkeypatch.setattr(llm_clients, "AsyncOpenAI", async_factory)
    assert llm_clients.make_openai("synthetic-user-key", async_=async_) is None
    sync_factory.assert_not_called()
    async_factory.assert_not_called()


def test_anthropic_and_google_factories_disabled(monkeypatch):
    monkeypatch.setattr(user_keys, "settings", SimpleNamespace(hosted_zero_ai_spend=True))
    keys = user_keys.UserAPIKeys()
    keys.anthropic = "synthetic-user-key"
    keys.google = "synthetic-user-key"
    assert keys.get_anthropic_client() is None
    assert keys.get_async_anthropic_client() is None
    assert keys.get_google_model() is None
