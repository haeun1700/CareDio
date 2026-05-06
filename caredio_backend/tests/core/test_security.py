import os
import sys
import asyncio
from pathlib import Path

import pytest

PROJECT_ROOT = Path(__file__).resolve().parents[2]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

os.environ.setdefault("APP_ENV", "dev")
os.environ.setdefault("LOG_FORMAT", "dev")
os.environ.setdefault("DB_HOST", "localhost")
os.environ.setdefault("DB_PORT", "5432")
os.environ.setdefault("DB_USER", "test")
os.environ.setdefault("DB_PASSWORD", "test")
os.environ.setdefault("APP_DB_NAME", "test")
os.environ.setdefault("AUDIT_DB_NAME", "test")
os.environ.setdefault("REDIS_HOST", "localhost")
os.environ.setdefault("REDIS_PORT", "6379")
os.environ.setdefault("ECG_SEGMENT_DIR", "test")
os.environ.setdefault("ECG_MERGE_DIR", "test")
os.environ.setdefault("AWS_ACCESS_KEY_ID", "test")
os.environ.setdefault("AWS_SECRET_ACCESS_KEY", "test")
os.environ.setdefault("S3_BUCKET_NAME", "test")
os.environ.setdefault("KEYCLOAK_ISSUER_URL", "http://127.0.0.1:8080/realms/oceansbio")
os.environ.setdefault(
    "KEYCLOAK_JWKS_URL",
    "http://127.0.0.1:8080/realms/oceansbio/protocol/openid-connect/certs",
)
os.environ.setdefault("KEYCLOAK_AUDIENCE", "oceansbio-backend")
os.environ.setdefault("KEYCLOAK_WINDOWS_CLIENT_ID", "oceansbio-windows")
os.environ.setdefault("KEYCLOAK_ANDROID_CLIENT_ID", "oceansbio-android")

from fastapi import HTTPException

from packages.core import security


class DummySigningKey:
    key = "dummy-public-key"


class DummyJwkClient:
    def get_signing_key_from_jwt(self, token: str) -> DummySigningKey:
        return DummySigningKey()


def set_allowed_clients(monkeypatch, windows: str = "oceansbio-windows", android: str = "oceansbio-android") -> None:
    monkeypatch.setattr(security.settings, "KEYCLOAK_WINDOWS_CLIENT_ID", windows)
    monkeypatch.setattr(security.settings, "KEYCLOAK_ANDROID_CLIENT_ID", android)


def set_token_claims(monkeypatch, claims: dict) -> None:
    monkeypatch.setattr(security, "_get_jwk_client", lambda force_refresh=False: DummyJwkClient())

    def fake_decode(token, key, algorithms, issuer, audience):
        assert key == "dummy-public-key"
        assert algorithms == ["RS256"]

        if claims.get("iss") != issuer:
            raise security.InvalidIssuerError("invalid issuer")

        token_audience = claims.get("aud")
        if isinstance(token_audience, list):
            audience_matches = audience in token_audience
        else:
            audience_matches = token_audience == audience

        if not audience_matches:
            raise security.InvalidAudienceError("invalid audience")

        return claims

    monkeypatch.setattr(security.jwt, "decode", fake_decode)


def assert_auth_error(exc_info: pytest.ExceptionInfo, code: str) -> None:
    exc = exc_info.value
    assert exc.status_code == 401
    assert exc.detail["code"] == code


def test_validate_authorized_party_fails_when_allowed_clients_not_configured(monkeypatch):
    set_allowed_clients(monkeypatch, windows="", android="")

    with pytest.raises(HTTPException) as exc_info:
        security._validate_authorized_party({"azp": "oceansbio-windows"})

    assert_auth_error(exc_info, "ALLOWED_CLIENTS_NOT_CONFIGURED")


def test_validate_authorized_party_fails_when_azp_missing(monkeypatch):
    set_allowed_clients(monkeypatch)

    with pytest.raises(HTTPException) as exc_info:
        security._validate_authorized_party({})

    assert_auth_error(exc_info, "INVALID_CLIENT")


def test_validate_authorized_party_fails_when_azp_is_not_allowed(monkeypatch):
    set_allowed_clients(monkeypatch)

    with pytest.raises(HTTPException) as exc_info:
        security._validate_authorized_party({"azp": "unknown-client"})

    assert_auth_error(exc_info, "INVALID_CLIENT")


def test_validate_authorized_party_allows_windows_client(monkeypatch):
    set_allowed_clients(monkeypatch)

    security._validate_authorized_party({"azp": "oceansbio-windows"})


def test_validate_authorized_party_allows_android_client(monkeypatch):
    set_allowed_clients(monkeypatch)

    security._validate_authorized_party({"azp": "oceansbio-android"})


def test_verify_token_fails_when_issuer_mismatches(monkeypatch):
    set_allowed_clients(monkeypatch)
    set_token_claims(
        monkeypatch,
        {
            "iss": "http://127.0.0.1:8080/realms/other",
            "aud": "oceansbio-backend",
            "azp": "oceansbio-windows",
        },
    )

    with pytest.raises(HTTPException) as exc_info:
        asyncio.run(security.verify_token("token"))

    assert_auth_error(exc_info, "INVALID_ISSUER")


def test_verify_token_fails_when_audience_mismatches(monkeypatch):
    set_allowed_clients(monkeypatch)
    set_token_claims(
        monkeypatch,
        {
            "iss": "http://127.0.0.1:8080/realms/oceansbio",
            "aud": "unknown-audience",
            "azp": "oceansbio-windows",
        },
    )

    with pytest.raises(HTTPException) as exc_info:
        asyncio.run(security.verify_token("token"))

    assert_auth_error(exc_info, "INVALID_AUDIENCE")


def test_verify_token_allows_string_audience(monkeypatch):
    set_allowed_clients(monkeypatch)
    claims = {
        "iss": "http://127.0.0.1:8080/realms/oceansbio",
        "aud": "oceansbio-backend",
        "azp": "oceansbio-windows",
    }
    set_token_claims(monkeypatch, claims)

    assert asyncio.run(security.verify_token("token")) == claims


def test_verify_token_allows_list_audience(monkeypatch):
    set_allowed_clients(monkeypatch)
    claims = {
        "iss": "http://127.0.0.1:8080/realms/oceansbio",
        "aud": ["account", "oceansbio-backend"],
        "azp": "oceansbio-android",
    }
    set_token_claims(monkeypatch, claims)

    assert asyncio.run(security.verify_token("token")) == claims
