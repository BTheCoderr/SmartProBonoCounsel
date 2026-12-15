"""Consistent PostgreSQL transport policy for asyncpg and libpq."""

import ssl
from collections.abc import Mapping

from sqlalchemy.engine import make_url


def postgres_tls_args(url: str, environ: Mapping[str, str], *, async_driver: bool) -> dict:
    """Build driver-specific arguments; verified TLS is the production default.

    DB_SSL_CA supplies a PEM trust bundle for both drivers. Reject competing
    URL options rather than silently permitting a transport downgrade.
    """
    parsed = make_url(url)
    if any(key.lower().startswith("ssl") or key.lower() == "gssencmode" for key in parsed.query):
        raise ValueError("Configure PostgreSQL TLS with DB_SSL and DB_SSL_CA, not URL options")
    production = environ.get("DEBUG", "").lower() not in ("true", "1")
    mode = environ.get("DB_SSL", "").strip().lower()
    if mode not in ("", "require", "true", "1", "internal", "disable"):
        raise ValueError("Invalid DB_SSL mode; use require or internal")
    if production and mode == "disable":
        raise ValueError("DB_SSL=disable is not allowed in production; use verified TLS")
    verified = mode in ("require", "true", "1") or (production and mode != "internal")
    if not verified:
        return {"ssl": False} if async_driver else {"sslmode": "disable", "gssencmode": "disable"}
    if not parsed.host or parsed.host.startswith("/") or "host" in parsed.query:
        raise ValueError(
            "Verified PostgreSQL TLS requires an explicit network hostname in DATABASE_URL"
        )
    ca_file = environ.get("DB_SSL_CA") or ssl.get_default_verify_paths().cafile
    if not ca_file:
        raise ValueError("No system CA bundle found; set DB_SSL_CA to a trusted PEM bundle")
    # Validate the bundle even for libpq so configuration errors fail early.
    context = ssl.create_default_context(cafile=ca_file)
    if async_driver:
        return {"ssl": context}
    return {"sslmode": "verify-full", "sslrootcert": ca_file, "gssencmode": "disable"}
