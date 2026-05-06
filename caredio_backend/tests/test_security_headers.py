import os
import sys
from pathlib import Path

import pytest

PROJECT_ROOT = Path(__file__).resolve().parents[1]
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

from fastapi.testclient import TestClient

from fast_api.api.dependencies import get_current_user
from fast_api.main import app, _API_SECURITY_HEADERS
from packages.core.auth_user import AuthUser


@pytest.fixture
def client():
    app.dependency_overrides.clear()
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()


@pytest.fixture
def authenticated_client():
    async def _override() -> AuthUser:
        return AuthUser(
            sub="doctor-sub",
            username="doctor_test",
            email="doctor_test@example.com",
            roles=["doctor"],
            client_id="oceansbio-windows",
        )

    app.dependency_overrides[get_current_user] = _override
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()


# ── 401 응답 (인증 없음) ────────────────────────────────────────


def test_api_401_response_has_x_content_type_options(client):
    response = client.get("/api/v1/auth/me")

    assert response.status_code == 401
    assert response.headers["X-Content-Type-Options"] == "nosniff"


def test_api_401_response_has_x_frame_options(client):
    response = client.get("/api/v1/auth/me")

    assert response.status_code == 401
    assert response.headers["X-Frame-Options"] == "DENY"


def test_api_401_response_has_referrer_policy(client):
    response = client.get("/api/v1/auth/me")

    assert response.status_code == 401
    assert response.headers["Referrer-Policy"] == "no-referrer"


def test_api_401_response_has_permissions_policy(client):
    response = client.get("/api/v1/auth/me")

    assert response.status_code == 401
    assert response.headers["Permissions-Policy"] == (
        "camera=(), microphone=(), geolocation=(), payment=(), usb=()"
    )


def test_api_401_response_has_cache_control(client):
    response = client.get("/api/v1/auth/me")

    assert response.status_code == 401
    assert response.headers["Cache-Control"] == "no-store"


def test_api_401_response_has_pragma(client):
    response = client.get("/api/v1/auth/me")

    assert response.status_code == 401
    assert response.headers["Pragma"] == "no-cache"


def test_api_401_response_has_expires(client):
    response = client.get("/api/v1/auth/me")

    assert response.status_code == 401
    assert response.headers["Expires"] == "0"


def test_api_401_response_has_content_security_policy(client):
    response = client.get("/api/v1/auth/me")

    assert response.status_code == 401
    assert response.headers["Content-Security-Policy"] == (
        "default-src 'none'; frame-ancestors 'none'; base-uri 'none'; form-action 'none'"
    )


# ── 200 응답 (인증 성공) ────────────────────────────────────────


def test_api_200_response_has_all_security_headers(authenticated_client):
    response = authenticated_client.get("/api/v1/auth/me")

    assert response.status_code == 200
    for header, expected_value in _API_SECURITY_HEADERS.items():
        assert response.headers[header] == expected_value, (
            f"Missing or wrong value for header {header!r}"
        )


# ── HSTS 미포함 확인 ────────────────────────────────────────────


def test_api_response_does_not_have_hsts(client):
    response = client.get("/api/v1/auth/me")

    assert "Strict-Transport-Security" not in response.headers


# ── /docs 경로 CSP 미적용 확인 ─────────────────────────────────


def test_docs_path_does_not_have_restrictive_csp(client):
    response = client.get("/docs")

    assert "Content-Security-Policy" not in response.headers or (
        "default-src 'none'" not in response.headers.get("Content-Security-Policy", "")
    )


def test_docs_path_does_not_have_api_security_headers(client):
    response = client.get("/docs")

    assert response.headers.get("X-Frame-Options") != "DENY"
    assert response.headers.get("Cache-Control") != "no-store"
