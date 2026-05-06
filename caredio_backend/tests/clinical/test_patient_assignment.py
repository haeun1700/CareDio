import os
import sys
from datetime import datetime, timezone
from pathlib import Path
from unittest.mock import MagicMock, patch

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

from fastapi.testclient import TestClient

from fast_api.api.dependencies import get_current_user, require_doctor
from fast_api.main import app
from packages.core.auth_user import AuthUser
from packages.db.session import get_db

_CRUD_MODULE = "fast_api.api.v1.endpoints.clinical.patient_assignment"
_API_PATH = "/api/v1/clinical/patient-assignments"

_ASSIGNED_AT = datetime(2026, 4, 26, 9, 0, 0, tzinfo=timezone.utc)

_DOCTOR_AUTH_USER = AuthUser(
    sub="doctor-keycloak-uuid",
    username="doctor_test",
    email="doctor_test@example.com",
    roles=["doctor"],
    client_id="oceansbio-windows",
)


def _doctor_override():
    async def _override() -> AuthUser:
        return _DOCTOR_AUTH_USER
    return _override


def _mock_db():
    def _override():
        yield MagicMock()
    return _override


def _make_doctor(doctor_id: int = 3, name: str = "김의사") -> MagicMock:
    d = MagicMock()
    d.id = doctor_id
    d.name = name
    d.keycloak_id = _DOCTOR_AUTH_USER.sub
    return d


def _make_patient(
    patient_id: int = 12,
    name: str = "홍길동",
    doctor_id=None,
    updated_at: datetime = _ASSIGNED_AT,
) -> MagicMock:
    p = MagicMock()
    p.id = patient_id
    p.name = name
    p.doctor_id = doctor_id
    p.updated_at = updated_at
    return p


# ── 201: 배정 성공 ───────────────────────────────────────────────


def test_assign_patient_returns_201_with_full_body():
    doctor = _make_doctor()
    patient = _make_patient(doctor_id=None)
    assigned = _make_patient(doctor_id=doctor.id)

    app.dependency_overrides[require_doctor] = _doctor_override()
    app.dependency_overrides[get_db] = _mock_db()

    with (
        patch(f"{_CRUD_MODULE}.get_doctor_by_keycloak_id", return_value=doctor),
        patch(f"{_CRUD_MODULE}.get_patient", return_value=patient),
        patch(f"{_CRUD_MODULE}.assign_patient_to_doctor", return_value=(assigned, _ASSIGNED_AT)),
        TestClient(app) as client,
    ):
        response = client.post(_API_PATH, json={"patient_id": 12})

    app.dependency_overrides.clear()

    assert response.status_code == 201

    body = response.json()
    assert body["status"] == "success"
    assert body["message"] == "환자 배정 완료"

    data = body["data"]
    assert data["patient_id"] == assigned.id
    assert data["patient_name"] == assigned.name
    assert data["doctor_id"] == doctor.id
    assert data["doctor_name"] == doctor.name
    assert "assigned_at" in data


# ── 404: 의사 레코드 없음 ────────────────────────────────────────


def test_assign_patient_returns_404_when_doctor_not_found():
    app.dependency_overrides[require_doctor] = _doctor_override()
    app.dependency_overrides[get_db] = _mock_db()

    with (
        patch(f"{_CRUD_MODULE}.get_doctor_by_keycloak_id", return_value=None),
        TestClient(app) as client,
    ):
        response = client.post(_API_PATH, json={"patient_id": 12})

    app.dependency_overrides.clear()

    assert response.status_code == 404
    assert response.json()["detail"] == "Doctor not found."


# ── 404: 환자 레코드 없음 ────────────────────────────────────────


def test_assign_patient_returns_404_when_patient_not_found():
    doctor = _make_doctor()

    app.dependency_overrides[require_doctor] = _doctor_override()
    app.dependency_overrides[get_db] = _mock_db()

    with (
        patch(f"{_CRUD_MODULE}.get_doctor_by_keycloak_id", return_value=doctor),
        patch(f"{_CRUD_MODULE}.get_patient", return_value=None),
        TestClient(app) as client,
    ):
        response = client.post(_API_PATH, json={"patient_id": 999})

    app.dependency_overrides.clear()

    assert response.status_code == 404
    assert response.json()["detail"] == "Patient not found."


# ── 409: 이미 배정된 환자 ───────────────────────────────────────


def test_assign_patient_returns_409_when_already_assigned():
    doctor = _make_doctor()
    patient = _make_patient(doctor_id=99)  # 다른 의사에게 이미 배정

    app.dependency_overrides[require_doctor] = _doctor_override()
    app.dependency_overrides[get_db] = _mock_db()

    with (
        patch(f"{_CRUD_MODULE}.get_doctor_by_keycloak_id", return_value=doctor),
        patch(f"{_CRUD_MODULE}.get_patient", return_value=patient),
        TestClient(app) as client,
    ):
        response = client.post(_API_PATH, json={"patient_id": 12})

    app.dependency_overrides.clear()

    assert response.status_code == 409
    assert response.json()["detail"] == "Patient is already assigned."


# ── 403: doctor role 없는 사용자 ────────────────────────────────


def test_assign_patient_returns_403_without_doctor_role():
    patient_auth_user = AuthUser(
        sub="patient-sub",
        username="patient_test",
        email="patient_test@example.com",
        roles=["patient"],
        client_id="oceansbio-windows",
    )

    async def _patient_override() -> AuthUser:
        return patient_auth_user

    app.dependency_overrides[get_current_user] = _patient_override

    with TestClient(app) as client:
        response = client.post(_API_PATH, json={"patient_id": 12})

    app.dependency_overrides.clear()

    assert response.status_code == 403


# ── 422: patient_id 누락 ────────────────────────────────────────


def test_assign_patient_returns_422_when_patient_id_missing():
    app.dependency_overrides[require_doctor] = _doctor_override()
    app.dependency_overrides[get_db] = _mock_db()

    with TestClient(app) as client:
        response = client.post(_API_PATH, json={})

    app.dependency_overrides.clear()

    assert response.status_code == 422
