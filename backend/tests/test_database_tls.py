import ssl
from pathlib import Path
from unittest.mock import patch

import pytest

from app.utils.database_tls import postgres_tls_args

URL = "postgresql+asyncpg://user:password@db.example.test:5432/counsel"


@pytest.mark.parametrize("env", [{}, {"DB_SSL": "require"}, {"DEBUG": "true", "DB_SSL": "require"}])
def test_verified_modes_for_both_drivers(env):
    context = postgres_tls_args(URL, env, async_driver=True)["ssl"]
    sync = postgres_tls_args(URL, env, async_driver=False)
    assert context.verify_mode == ssl.CERT_REQUIRED
    assert context.check_hostname
    assert sync["sslmode"] == "verify-full"
    assert sync["gssencmode"] == "disable"
    assert Path(sync["sslrootcert"]).is_file()


@pytest.mark.parametrize("env", [{"DB_SSL": "internal"}, {"DEBUG": "true"},
                                 {"DEBUG": "1", "DB_SSL": "disable"}])
def test_explicit_nonverified_modes(env):
    assert postgres_tls_args(URL, env, async_driver=True) == {"ssl": False}
    assert postgres_tls_args(URL, env, async_driver=False) == {
        "sslmode": "disable", "gssencmode": "disable"
    }


@pytest.mark.parametrize("async_driver", [True, False])
@pytest.mark.parametrize("env", [{"DB_SSL": "disable"}, {"DB_SSL": "typo"}])
def test_invalid_production_mode_refused(env, async_driver):
    with pytest.raises(ValueError, match="DB_SSL"):
        postgres_tls_args(URL, env, async_driver=async_driver)


@pytest.mark.parametrize("query", ["sslmode=prefer", "sslmode=require", "sslrootcert=bad", "gssencmode=prefer"])
def test_competing_url_settings_refused(query):
    for driver in (True, False):
        with pytest.raises(ValueError, match="not URL options"):
            postgres_tls_args(URL + "?" + query, {}, async_driver=driver)


def test_explicit_ca_bundle_used_by_both_drivers():
    bundle = ssl.get_default_verify_paths().cafile
    env = {"DB_SSL_CA": bundle}
    assert postgres_tls_args(URL, env, async_driver=False)["sslrootcert"] == bundle
    assert postgres_tls_args(URL, env, async_driver=True)["ssl"].check_hostname


@pytest.mark.parametrize("async_driver", [True, False])
def test_bad_ca_bundle_fails_closed(tmp_path, async_driver):
    invalid = tmp_path / "bad.pem"
    invalid.write_text("not a certificate")
    with pytest.raises(ssl.SSLError):
        postgres_tls_args(URL, {"DB_SSL_CA": str(invalid)}, async_driver=async_driver)


def test_missing_system_bundle_fails_closed():
    with patch("app.utils.database_tls.ssl.get_default_verify_paths") as paths:
        paths.return_value.cafile = None
        with pytest.raises(ValueError, match="DB_SSL_CA"):
            postgres_tls_args(URL, {}, async_driver=False)


@pytest.mark.parametrize("url", ["postgresql://user@/counsel", URL + "?host=/tmp"])
def test_verified_mode_refuses_socket_or_host_override(url):
    with pytest.raises(ValueError, match="network hostname"):
        postgres_tls_args(url, {}, async_driver=False)
