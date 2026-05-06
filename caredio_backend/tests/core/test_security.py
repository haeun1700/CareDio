import os
import sys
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


def set_allowed_clients(monkeypatch, windows: str = "oceansbio-windows", android: str = "oceansbio-android") -> None:
    monkeypatch.setattr(security.settings, "KEYCLOAK_WINDOWS_CLIENT_ID", windows)
    monkeypatch.setattr(security.settings, "KEYCLOAK_ANDROID_CLIENT_ID", android)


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
