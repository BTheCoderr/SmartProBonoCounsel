"""Transport-level SMTP regression tests; no outbound network."""
from unittest.mock import MagicMock, patch

import pytest

from app.config import settings
from app.services import email


@pytest.mark.asyncio
@pytest.mark.parametrize("security", ["starttls", "tls"])
async def test_smtp_uses_tls_and_delivers(security):
    cfg = settings.model_copy(update={
        "email_backend": "smtp",
        "smtp_host": "smtp.example.test",
        "smtp_port": 587 if security == "starttls" else 465,
        "smtp_security": security,
        "smtp_username": "test-user",
        "smtp_password": "test-password",
        "noreply_email": "sender@example.test",
    })
    client = MagicMock()
    client.__enter__.return_value = client
    factory = "SMTP" if security == "starttls" else "SMTP_SSL"
    with (
        patch.object(email, "settings", cfg),
        patch.object(email.smtplib, factory, return_value=client),
    ):
        assert await email.send_password_reset_email(
            "user@example.test", "https://example.test/reset?token=synthetic"
        )
    if security == "starttls":
        client.starttls.assert_called_once()
    client.login.assert_called_once_with("test-user", "test-password")
    msg = client.send_message.call_args.args[0]
    assert msg["To"] == "user@example.test"
    assert "synthetic" in msg.get_body(preferencelist=("html",)).get_content()
    names = [call[0] for call in client.method_calls]
    if security == "starttls":
        assert names.index("starttls") < names.index("login")
    assert names.index("login") < names.index("send_message")


@pytest.mark.asyncio
async def test_smtp_tls_failure_does_not_send():
    cfg = settings.model_copy(update={"email_backend": "smtp", "smtp_host": "smtp.example.test"})
    client = MagicMock()
    client.__enter__.return_value = client
    client.starttls.side_effect = OSError("TLS unavailable")
    with (
        patch.object(email, "settings", cfg),
        patch.object(email.smtplib, "SMTP", return_value=client),
    ):
        assert not await email.send_password_reset_email(
            "user@example.test", "https://example.test/reset?token=synthetic"
        )
    client.login.assert_not_called()
    client.send_message.assert_not_called()
