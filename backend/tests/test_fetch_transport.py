import httpx
import pytest

from app.utils.fetch_transport import address_is_public, new_hop_client


@pytest.mark.parametrize("address", [
    "100.64.0.1", "100.127.255.254", "127.0.0.1", "169.254.169.254",
    "10.0.0.1", "192.168.0.1", "224.0.0.1", "240.0.0.1",
    "::1", "::ffff:100.64.0.1", "::ffff:127.0.0.1", "fe80::1%eth0",
    "2002:7f00:1::1", "2001:0::1", "ff02::1", "not-an-ip",
])
def test_non_public_addresses_refused(address):
    assert not address_is_public(address)


@pytest.mark.parametrize("address", ["8.8.8.8", "93.184.216.34", "2606:4700:4700::1111"])
def test_public_addresses_allowed(address):
    assert address_is_public(address)


@pytest.mark.asyncio
async def test_hop_clients_ignore_environment_proxy_and_isolate_state(monkeypatch):
    monkeypatch.setenv("HTTPS_PROXY", "http://127.0.0.1:9999")
    monkeypatch.setenv("SSL_CERT_FILE", "/does/not/exist.pem")
    async with new_hop_client(1.0) as first, new_hop_client(1.0) as second:
        assert isinstance(first, httpx.AsyncClient)
        assert first.trust_env is False and second.trust_env is False
        assert first.follow_redirects is False
        first.cookies.set("secret", "value", domain="93.184.216.34")
        assert not second.cookies
        assert first._transport is not second._transport
