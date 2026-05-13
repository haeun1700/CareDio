import os
import sys
from datetime import datetime, timezone
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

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
os.environ.setdefault("ECG_PREPROCESS_DIR", "test")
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

from fast_api.api.dependencies import require_patient
from fast_api.main import app
from packages.core.auth_user import AuthUser
from packages.db.session import get_db

_CRUD_MODULE = "fast_api.api.v1.endpoints.clinical.emergency_contact"
_API_PATH = "/api/v1/emergency-contacts"
_NOW = datetime(2026, 5, 12, 1, 2, 3, tzinfo=timezone.utc)

_PATIENT_AUTH_USER = AuthUser(
    sub="patient-keycloak-uuid",
    username="patient_test",
    email="patient@example.com",
    roles=["patient"],
    client_id="oceansbio-windows",
)


def _patient_override():
    async def _override() -> AuthUser:
        return _PATIENT_AUTH_USER

    return _override


def _mock_db():
    def _override():
        yield MagicMock()

    return _override


def _make_patient(patient_id: int = 5) -> SimpleNamespace:
    return SimpleNamespace(id=patient_id, keycloak_id=_PATIENT_AUTH_USER.sub)


def _make_contact(contact_id: int = 1, patient_id: int = 5) -> SimpleNamespace:
    return SimpleNamespace(
        id=contact_id,
        patient_id=patient_id,
        contact_name="Guardian",
        phone_number="010-1234-5678",
        relationship="mother",
        created_at=_NOW,
        updated_at=None,
        deleted_at=None,
    )


def _set_overrides():
    app.dependency_overrides[require_patient] = _patient_override()
    app.dependency_overrides[get_db] = _mock_db()


def _clear_overrides():
    app.dependency_overrides.clear()


def test_create_emergency_contact_uses_current_patient():
    contact = _make_contact()
    body = {
        "contact_name": "Guardian",
        "phone_number": "010-1234-5678",
        "relationship": "mother",
    }
    _set_overrides()

    with (
        patch(f"{_CRUD_MODULE}.get_patient_by_keycloak_id", return_value=_make_patient()),
        patch(f"{_CRUD_MODULE}.create_emergency_contact", return_value=contact) as mock_create,
        TestClient(app) as client,
    ):
        response = client.post(_API_PATH, json=body)

    _clear_overrides()

    assert response.status_code == 201
    assert response.json()["data"]["phone_number"] == "010-1234-5678"
    assert mock_create.call_args.kwargs["patient_id"] == 5
    assert mock_create.call_args.kwargs["contact_name"] == "Guardian"


def test_list_emergency_contacts_returns_current_patient_contacts():
    _set_overrides()

    with (
        patch(f"{_CRUD_MODULE}.get_patient_by_keycloak_id", return_value=_make_patient()),
        patch(f"{_CRUD_MODULE}.list_emergency_contacts", return_value=[_make_contact()]) as mock_list,
        TestClient(app) as client,
    ):
        response = client.get(_API_PATH)

    _clear_overrides()

    assert response.status_code == 200
    assert response.json()["data"]["items"][0]["contact_name"] == "Guardian"
    assert mock_list.call_args.kwargs["patient_id"] == 5


def test_update_emergency_contact_checks_ownership_and_updates_fields():
    contact = _make_contact()

    def _update(_db, obj, **kwargs):
        for key, value in kwargs.items():
            setattr(obj, key, value)
        obj.updated_at = _NOW
        return obj

    _set_overrides()

    with (
        patch(f"{_CRUD_MODULE}.get_patient_by_keycloak_id", return_value=_make_patient()),
        patch(f"{_CRUD_MODULE}.get_emergency_contact", return_value=contact),
        patch(f"{_CRUD_MODULE}.update_emergency_contact", side_effect=_update) as mock_update,
        TestClient(app) as client,
    ):
        response = client.patch(f"{_API_PATH}/1", json={"relationship": "father"})

    _clear_overrides()

    assert response.status_code == 200
    assert response.json()["data"]["relationship"] == "father"
    assert mock_update.call_args.kwargs == {"relationship": "father"}


def test_delete_emergency_contact_soft_deletes_owned_contact():
    contact = _make_contact()

    def _delete(_db, obj):
        obj.deleted_at = _NOW
        return obj

    _set_overrides()

    with (
        patch(f"{_CRUD_MODULE}.get_patient_by_keycloak_id", return_value=_make_patient()),
        patch(f"{_CRUD_MODULE}.get_emergency_contact", return_value=contact),
        patch(f"{_CRUD_MODULE}.soft_delete_emergency_contact", side_effect=_delete) as mock_delete,
        TestClient(app) as client,
    ):
        response = client.delete(f"{_API_PATH}/1")

    _clear_overrides()

    assert response.status_code == 200
    assert response.json()["data"]["id"] == "1"
    assert response.json()["data"]["deleted_at"] == "2026-05-12T01:02:03Z"
    mock_delete.assert_called_once()


def test_update_emergency_contact_rejects_other_patient_contact():
    _set_overrides()

    with (
        patch(f"{_CRUD_MODULE}.get_patient_by_keycloak_id", return_value=_make_patient(patient_id=5)),
        patch(f"{_CRUD_MODULE}.get_emergency_contact", return_value=_make_contact(patient_id=9)),
        TestClient(app) as client,
    ):
        response = client.patch(f"{_API_PATH}/1", json={"relationship": "father"})

    _clear_overrides()

    assert response.status_code == 403
    assert response.json()["detail"]["code"] == "FORBIDDEN"
