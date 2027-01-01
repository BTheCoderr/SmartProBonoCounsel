"""Transport-level SMTP regression tests; no outbound network."""
import smtplib
import socket
import ssl
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime, timedelta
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
        patch.object(email.smtplib, factory, return_value=client) as factory_mock,
    ):
        assert await email.send_password_reset_email(
            "user@example.test", "https://example.test/reset?token=synthetic"
        )
    if security == "starttls":
        client.starttls.assert_called_once()
        context = client.starttls.call_args.kwargs["context"]
    else:
        context = factory_mock.call_args.kwargs["context"]
    assert context.verify_mode == ssl.CERT_REQUIRED
    assert context.check_hostname is True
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


@pytest.mark.parametrize("trusted", [False, True], ids=["self-signed", "hostname-mismatch"])
def test_starttls_rejects_real_invalid_certificate(tmp_path, trusted):
    """Real SMTP STARTTLS handshake over local sockets, no external mail."""
    from cryptography import x509
    from cryptography.hazmat.primitives import hashes, serialization
    from cryptography.hazmat.primitives.asymmetric import rsa
    from cryptography.x509.oid import NameOID

    key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    name = x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, "wrong.example.test")])
    now = datetime.now(UTC)
    cert = (
        x509.CertificateBuilder()
        .subject_name(name)
        .issuer_name(name)
        .public_key(key.public_key())
        .serial_number(x509.random_serial_number())
        .not_valid_before(now - timedelta(days=1))
        .not_valid_after(now + timedelta(days=1))
        .add_extension(x509.BasicConstraints(ca=True, path_length=None), critical=True)
        .add_extension(
            x509.SubjectAlternativeName([x509.DNSName("wrong.example.test")]),
            critical=False,
        )
        .sign(key, hashes.SHA256())
    )
    cert_path = tmp_path / "cert.pem"
    key_path = tmp_path / "key.pem"
    cert_path.write_bytes(cert.public_bytes(serialization.Encoding.PEM))
    key_path.write_bytes(
        key.private_bytes(
            serialization.Encoding.PEM,
            serialization.PrivateFormat.PKCS8,
            serialization.NoEncryption(),
        )
    )
    server_context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    server_context.load_cert_chain(cert_path, key_path)
    client_context = ssl.create_default_context()
    if trusted:
        # Trust only this generated certificate in addition to normal roots.
        # The connection still must fail because its hostname is different.
        client_context.load_verify_locations(cafile=str(cert_path))
    assert client_context.verify_mode == ssl.CERT_REQUIRED
    assert client_context.check_hostname is True

    client_sock, server_sock = socket.socketpair()
    client_sock.settimeout(5)
    server_sock.settimeout(5)
    commands = []

    def server():
        with server_sock, server_sock.makefile("rb") as reader:
            commands.append(reader.readline())
            server_sock.sendall(b"250-local.test\r\n250 STARTTLS\r\n")
            commands.append(reader.readline())
            server_sock.sendall(b"220 Ready for TLS\r\n")
            with pytest.raises(ssl.SSLError):
                server_context.wrap_socket(server_sock, server_side=True)

    smtp = smtplib.SMTP(timeout=5)
    smtp.sock = client_sock
    smtp._host = "localhost"
    cfg = settings.model_copy(
        update={
            "email_backend": "smtp",
            "smtp_host": "localhost",
            "smtp_security": "starttls",
            "smtp_username": "test-user",
            "smtp_password": "test-password",
            "noreply_email": "sender@example.test",
        }
    )
    with ThreadPoolExecutor(max_workers=1) as pool:
        future = pool.submit(server)
        try:
            with (
                patch.object(email, "settings", cfg),
                patch.object(email.smtplib, "SMTP", return_value=smtp),
                patch.object(email.ssl, "create_default_context", return_value=client_context),
                pytest.raises(ssl.SSLCertVerificationError) as exc,
            ):
                email._send_via_smtp("user@example.test", "Test", "<p>Test</p>")
            if trusted:
                assert exc.value.verify_code in (62, 64)
            else:
                assert exc.value.verify_code in (18, 19)
        finally:
            smtp.close()
        future.result(timeout=6)
    assert commands[0].lower().startswith(b"ehlo ")
    assert commands[1].lower() == b"starttls\r\n"
