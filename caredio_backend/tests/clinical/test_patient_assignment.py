import os
import sys
from datetime import date, datetime, timezone
from pathlib import Path
from unittest.mock import ANY, MagicMock, patch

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


def _make_list_patient(
    patient_id: int = 12,
    name: str = "홍길동",
    gender: str | None = "M",
    birthday: date | None = date(1990, 5, 15),
    phone_number: str | None = "010-1234-5678",
    created_at: datetime = _ASSIGNED_AT,
) -> MagicMock:
    p = MagicMock()
    p.id = patient_id
    p.name = name
    p.gender = gender
    p.birthday = birthday
    p.phone_number = phone_number
    p.created_at = created_at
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


# ═══════════════════════════════════════════════════════════════
# GET /api/v1/clinical/patient-assignments  (272)
# ═══════════════════════════════════════════════════════════════

# ── 200: 목록 조회 성공, envelope 구조 확인 ────────────────────


def test_list_assigned_patients_returns_200_with_envelope():
    doctor = _make_doctor()
    patients = [
        _make_list_patient(patient_id=1, name="홍길동"),
        _make_list_patient(patient_id=2, name="김영희"),
    ]

    app.dependency_overrides[require_doctor] = _doctor_override()
    app.dependency_overrides[get_db] = _mock_db()

    with (
        patch(f"{_CRUD_MODULE}.get_doctor_by_keycloak_id", return_value=doctor),
        patch(f"{_CRUD_MODULE}.count_patients_assigned_to_doctor", return_value=2),
        patch(f"{_CRUD_MODULE}.list_patients_assigned_to_doctor", return_value=patients),
        TestClient(app) as client,
    ):
        response = client.get(_API_PATH)

    app.dependency_overrides.clear()

    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "success"
    assert body["message"] == "조회 성공"

    data = body["data"]
    assert data["total"] == 2
    assert data["page"] == 1
    assert data["size"] == 20
    assert len(data["items"]) == 2
    assert data["items"][0]["patient_id"] == 1
    assert data["items"][0]["name"] == "홍길동"
    assert "gender" in data["items"][0]
    assert "birthday" in data["items"][0]
    assert "phone_number" in data["items"][0]
    assert "created_at" in data["items"][0]


# ── 200: 배정 환자 없음 → items: [], total: 0 ──────────────────


def test_list_assigned_patients_returns_empty_when_no_patients():
    doctor = _make_doctor()

    app.dependency_overrides[require_doctor] = _doctor_override()
    app.dependency_overrides[get_db] = _mock_db()

    with (
        patch(f"{_CRUD_MODULE}.get_doctor_by_keycloak_id", return_value=doctor),
        patch(f"{_CRUD_MODULE}.count_patients_assigned_to_doctor", return_value=0),
        patch(f"{_CRUD_MODULE}.list_patients_assigned_to_doctor", return_value=[]),
        TestClient(app) as client,
    ):
        response = client.get(_API_PATH)

    app.dependency_overrides.clear()

    assert response.status_code == 200
    data = response.json()["data"]
    assert data["total"] == 0
    assert data["items"] == []


# ── 200: pagination 파라미터 적용 확인 ──────────────────────────


def test_list_assigned_patients_pagination():
    doctor = _make_doctor()
    page2_patients = [_make_list_patient(patient_id=3, name="박철수")]

    app.dependency_overrides[require_doctor] = _doctor_override()
    app.dependency_overrides[get_db] = _mock_db()

    with (
        patch(f"{_CRUD_MODULE}.get_doctor_by_keycloak_id", return_value=doctor),
        patch(f"{_CRUD_MODULE}.count_patients_assigned_to_doctor", return_value=3),
        patch(f"{_CRUD_MODULE}.list_patients_assigned_to_doctor", return_value=page2_patients) as mock_list,
        TestClient(app) as client,
    ):
        response = client.get(_API_PATH, params={"page": 2, "size": 2})

    app.dependency_overrides.clear()

    assert response.status_code == 200
    data = response.json()["data"]
    assert data["total"] == 3
    assert data["page"] == 2
    assert data["size"] == 2
    assert len(data["items"]) == 1

    mock_list.assert_called_once_with(
        ANY,
        doctor.id,
        offset=2,   # (page-1)*size = (2-1)*2 = 2
        limit=2,
    )


# ── 403: patient role 접근 ───────────────────────────────────────


def test_list_assigned_patients_returns_403_without_doctor_role():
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
        response = client.get(_API_PATH)

    app.dependency_overrides.clear()

    assert response.status_code == 403


# ── 404: doctor row 없음 ─────────────────────────────────────────


def test_list_assigned_patients_returns_404_when_doctor_not_found():
    app.dependency_overrides[require_doctor] = _doctor_override()
    app.dependency_overrides[get_db] = _mock_db()

    with (
        patch(f"{_CRUD_MODULE}.get_doctor_by_keycloak_id", return_value=None),
        TestClient(app) as client,
    ):
        response = client.get(_API_PATH)

    app.dependency_overrides.clear()

    assert response.status_code == 404
    assert response.json()["detail"] == "Doctor not found."


# ── OpenAPI: GET 200 schema가 object인지 확인 ────────────────────


def test_list_assigned_patients_openapi_schema_is_object():
    with TestClient(app) as client:
        schema = client.get("/openapi.json").json()

    path_schema = (
        schema["paths"][_API_PATH]["get"]
        ["responses"]["200"]
        ["content"]["application/json"]
        ["schema"]
    )
    if "$ref" in path_schema:
        ref = path_schema["$ref"].lstrip("#/").split("/")
        node = schema
        for part in ref:
            node = node[part]
        path_schema = node

    assert path_schema.get("type") == "object"


# ═══════════════════════════════════════════════════════════════
# GET /api/v1/clinical/patient-assignments/{patient_id}  (상세)
# ═══════════════════════════════════════════════════════════════

_DETAIL_CRUD_MODULE = "fast_api.api.v1.endpoints.clinical.patient_assignment"


def _make_detail_patient(
    patient_id: int = 12,
    name: str = "홍길동",
    gender: str | None = "M",
    birthday=date(1990, 5, 15),
    phone_number: str | None = "010-1234-5678",
    doctor_id: int | None = 3,
    created_at: datetime = _ASSIGNED_AT,
) -> MagicMock:
    p = MagicMock()
    p.id = patient_id
    p.name = name
    p.gender = gender
    p.birthday = birthday
    p.phone_number = phone_number
    p.doctor_id = doctor_id
    p.created_at = created_at
    p.deleted_at = None
    return p


# ── 200: 상세 조회 성공 ──────────────────────────────────────────


def test_get_patient_detail_returns_200_with_full_body():
    doctor = _make_doctor()
    patient = _make_detail_patient(doctor_id=doctor.id)

    app.dependency_overrides[require_doctor] = _doctor_override()
    app.dependency_overrides[get_db] = _mock_db()

    with (
        patch(f"{_DETAIL_CRUD_MODULE}.get_doctor_by_keycloak_id", return_value=doctor),
        patch(f"{_DETAIL_CRUD_MODULE}.get_patient_by_id", return_value=patient),
        TestClient(app) as client,
    ):
        response = client.get(f"{_API_PATH}/12")

    app.dependency_overrides.clear()

    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "success"
    assert body["message"] == "조회 성공"

    data = body["data"]
    assert data["patient_id"] == patient.id
    assert data["name"] == patient.name
    assert "gender" in data
    assert "birthday" in data
    assert "phone_number" in data
    assert data["doctor_id"] == doctor.id
    assert data["doctor_name"] == doctor.name
    assert "created_at" in data


# ── 404: doctor row 없음 ─────────────────────────────────────────


def test_get_patient_detail_returns_404_when_doctor_not_found():
    app.dependency_overrides[require_doctor] = _doctor_override()
    app.dependency_overrides[get_db] = _mock_db()

    with (
        patch(f"{_DETAIL_CRUD_MODULE}.get_doctor_by_keycloak_id", return_value=None),
        TestClient(app) as client,
    ):
        response = client.get(f"{_API_PATH}/12")

    app.dependency_overrides.clear()

    assert response.status_code == 404
    assert response.json()["detail"] == "Doctor not found."


# ── 404: 존재하지 않는 patient_id ────────────────────────────────


def test_get_patient_detail_returns_404_when_patient_not_found():
    doctor = _make_doctor()

    app.dependency_overrides[require_doctor] = _doctor_override()
    app.dependency_overrides[get_db] = _mock_db()

    with (
        patch(f"{_DETAIL_CRUD_MODULE}.get_doctor_by_keycloak_id", return_value=doctor),
        patch(f"{_DETAIL_CRUD_MODULE}.get_patient_by_id", return_value=None),
        TestClient(app) as client,
    ):
        response = client.get(f"{_API_PATH}/999")

    app.dependency_overrides.clear()

    assert response.status_code == 404
    assert response.json()["detail"] == "Patient not found."


# ── 403: 다른 doctor에게 배정된 환자 ────────────────────────────


def test_get_patient_detail_returns_403_when_assigned_to_other_doctor():
    doctor = _make_doctor(doctor_id=3)
    patient = _make_detail_patient(doctor_id=99)  # 다른 doctor

    app.dependency_overrides[require_doctor] = _doctor_override()
    app.dependency_overrides[get_db] = _mock_db()

    with (
        patch(f"{_DETAIL_CRUD_MODULE}.get_doctor_by_keycloak_id", return_value=doctor),
        patch(f"{_DETAIL_CRUD_MODULE}.get_patient_by_id", return_value=patient),
        TestClient(app) as client,
    ):
        response = client.get(f"{_API_PATH}/12")

    app.dependency_overrides.clear()

    assert response.status_code == 403
    assert response.json()["detail"] == "본인의 담당 환자만 조회할 수 있습니다."


# ── 403: 미배정 환자 (doctor_id=None) ────────────────────────────


def test_get_patient_detail_returns_403_when_patient_not_assigned():
    doctor = _make_doctor()
    patient = _make_detail_patient(doctor_id=None)  # 미배정

    app.dependency_overrides[require_doctor] = _doctor_override()
    app.dependency_overrides[get_db] = _mock_db()

    with (
        patch(f"{_DETAIL_CRUD_MODULE}.get_doctor_by_keycloak_id", return_value=doctor),
        patch(f"{_DETAIL_CRUD_MODULE}.get_patient_by_id", return_value=patient),
        TestClient(app) as client,
    ):
        response = client.get(f"{_API_PATH}/12")

    app.dependency_overrides.clear()

    assert response.status_code == 403
    assert response.json()["detail"] == "본인의 담당 환자만 조회할 수 있습니다."


# ── 403: patient role 접근 ───────────────────────────────────────


def test_get_patient_detail_returns_403_without_doctor_role():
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
        response = client.get(f"{_API_PATH}/12")

    app.dependency_overrides.clear()

    assert response.status_code == 403


# ── OpenAPI: GET /{patient_id} 200 schema가 object인지 확인 ──────


def test_get_patient_detail_openapi_schema_is_object():
    with TestClient(app) as client:
        schema = client.get("/openapi.json").json()

    detail_path = f"{_API_PATH}/{{patient_id}}"
    path_schema = (
        schema["paths"][detail_path]["get"]
        ["responses"]["200"]
        ["content"]["application/json"]
        ["schema"]
    )
    if "$ref" in path_schema:
        ref = path_schema["$ref"].lstrip("#/").split("/")
        node = schema
        for part in ref:
            node = node[part]
        path_schema = node

    assert path_schema.get("type") == "object"


def test_unassign_patient_returns_200_and_clears_doctor_id():
    doctor = _make_doctor()
    patient = _make_detail_patient(doctor_id=doctor.id)

    def _unassign_side_effect(db, *, patient):
        patient.doctor_id = None
        patient.updated_at = datetime.now(timezone.utc)
        return patient

    app.dependency_overrides[require_doctor] = _doctor_override()
    app.dependency_overrides[get_db] = _mock_db()

    with (
        patch(f"{_CRUD_MODULE}.get_doctor_by_keycloak_id", return_value=doctor),
        patch(f"{_CRUD_MODULE}.get_patient_by_id", return_value=patient),
        patch(f"{_CRUD_MODULE}.unassign_patient_from_doctor", side_effect=_unassign_side_effect) as mock_unassign,
        TestClient(app) as client,
    ):
        response = client.delete(f"{_API_PATH}/12")

    app.dependency_overrides.clear()

    assert response.status_code == 200
    assert response.json() == {"status": "success", "message": "배정 해제 완료"}
    assert patient.doctor_id is None
    mock_unassign.assert_called_once_with(ANY, patient=patient)


def test_unassign_patient_returns_404_when_patient_not_found():
    doctor = _make_doctor()

    app.dependency_overrides[require_doctor] = _doctor_override()
    app.dependency_overrides[get_db] = _mock_db()

    with (
        patch(f"{_CRUD_MODULE}.get_doctor_by_keycloak_id", return_value=doctor),
        patch(f"{_CRUD_MODULE}.get_patient_by_id", return_value=None),
        TestClient(app) as client,
    ):
        response = client.delete(f"{_API_PATH}/999")

    app.dependency_overrides.clear()

    assert response.status_code == 404
    assert response.json()["detail"]["code"] == "PATIENT_NOT_FOUND"


def test_unassign_patient_returns_403_when_assigned_to_other_doctor():
    doctor = _make_doctor(doctor_id=3)
    patient = _make_detail_patient(doctor_id=99)

    app.dependency_overrides[require_doctor] = _doctor_override()
    app.dependency_overrides[get_db] = _mock_db()

    with (
        patch(f"{_CRUD_MODULE}.get_doctor_by_keycloak_id", return_value=doctor),
        patch(f"{_CRUD_MODULE}.get_patient_by_id", return_value=patient),
        TestClient(app) as client,
    ):
        response = client.delete(f"{_API_PATH}/12")

    app.dependency_overrides.clear()

    assert response.status_code == 403
    assert response.json()["detail"]["code"] == "PATIENT_NOT_ASSIGNED_TO_DOCTOR"


def test_unassign_patient_returns_403_when_patient_not_assigned():
    doctor = _make_doctor()
    patient = _make_detail_patient(doctor_id=None)

    app.dependency_overrides[require_doctor] = _doctor_override()
    app.dependency_overrides[get_db] = _mock_db()

    with (
        patch(f"{_CRUD_MODULE}.get_doctor_by_keycloak_id", return_value=doctor),
        patch(f"{_CRUD_MODULE}.get_patient_by_id", return_value=patient),
        TestClient(app) as client,
    ):
        response = client.delete(f"{_API_PATH}/12")

    app.dependency_overrides.clear()

    assert response.status_code == 403
    assert response.json()["detail"]["code"] == "PATIENT_NOT_ASSIGNED_TO_DOCTOR"


def test_unassign_patient_returns_403_without_doctor_role():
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
        response = client.delete(f"{_API_PATH}/12")

    app.dependency_overrides.clear()

    assert response.status_code == 403


def test_unassign_patient_returns_404_when_doctor_not_found():
    app.dependency_overrides[require_doctor] = _doctor_override()
    app.dependency_overrides[get_db] = _mock_db()

    with (
        patch(f"{_CRUD_MODULE}.get_doctor_by_keycloak_id", return_value=None),
        TestClient(app) as client,
    ):
        response = client.delete(f"{_API_PATH}/12")

    app.dependency_overrides.clear()

    assert response.status_code == 404
    assert response.json()["detail"]["code"] == "DOCTOR_NOT_FOUND"


def test_unassign_patient_openapi_schema_is_object():
    with TestClient(app) as client:
        schema = client.get("/openapi.json").json()

    detail_path = f"{_API_PATH}/{{patient_id}}"
    path_schema = (
        schema["paths"][detail_path]["delete"]
        ["responses"]["200"]
        ["content"]["application/json"]
        ["schema"]
    )
    if "$ref" in path_schema:
        ref = path_schema["$ref"].lstrip("#/").split("/")
        node = schema
        for part in ref:
            node = node[part]
        path_schema = node

    assert path_schema.get("type") == "object"
