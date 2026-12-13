"""Transport restrictions for provider downloads, not local model endpoints."""

import ipaddress

import httpx


def address_is_public(value: str) -> bool:
    """Accept only globally routable unicast addresses."""
    try:
        ip = ipaddress.ip_address(value)
    except ValueError:
        return False
    if isinstance(ip, ipaddress.IPv6Address):
        if ip.scope_id is not None:
            return False
        if ip.ipv4_mapped is not None:
            ip = ip.ipv4_mapped
        elif ip.sixtofour is not None or ip.teredo is not None:
            return False
    return ip.is_global and not (ip.is_multicast or ip.is_reserved)


def new_hop_client(timeout: float) -> httpx.AsyncClient:
    """One direct TLS connection context per validated redirect hop.

    Pinned IP URLs may have the same connection-pool origin even when
    their logical Host and TLS SNI differ. Do not reuse that connection
    or a cookie jar across hops. Environment proxies must not bypass
    the validated socket destination.
    """
    return httpx.AsyncClient(timeout=timeout, follow_redirects=False, trust_env=False)
