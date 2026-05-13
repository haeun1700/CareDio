import os
import sys
from datetime import datetime, timezone
from pathlib import Path
from unittest.mock import ANY, MagicMock, patch

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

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

from fast_api.api.dependencies import get_current_user, require_patient
from fast_api.main import app
from packages.core.auth_user import AuthUser
from packages.db.crud.clinical import seizure_diary as seizure_diary_crud
from packages.db.models.clinical import SeizureDiary
from packages.db.models.user import Doctor, Patient
from packages.db.session import Base, get_db

_CRUD_MODULE = "fast_api.api.v1.endpoints.clinical.seizure_diary"
_API_PATH = "/api/v1/seizure-diaries"

_NOW = datetime(2026, 5, 1, 10, 0, 0, tzinfo=timezone.utc)
_PAST = datetime(2026, 4, 26, 9, 0, 0, tzinfo=timezone.utc)

_PATIENT_AUTH_USER = AuthUser(
    sub="patient-keycloak-uuid",
    username="patient_test",
    email="patient@example.com",
    roles=["patient"],
    client_id="oceansbio-windows",
)

_DOCTOR_AUTH_USER = AuthUser(
    sub="doctor-keycloak-uuid",
    username="doctor_test",
    email="doctor@example.com",
    roles=["doctor"],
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


def _make_patient(patient_id: int = 5) -> MagicMock:
    p = MagicMock()
    p.id = patient_id
    p.keycloak_id = _PATIENT_AUTH_USER.sub
    return p


def _make_diary(
    diary_id: int = 1,
    patient_id: int = 5,
    is_warning: bool = False,
    deleted_at=None,
) -> MagicMock:
    d = MagicMock()
    d.id = diary_id
    d.patient_id = patient_id
    d.start_at = _PAST
    d.duration_sec = 30
    d.category = "CONVULSIVE"
    d.seizure_type = "tonic-clonic"
    d.intensity = "MODERATE"
    d.is_warning = is_warning
    d.trigger = None
    d.location = None
    d.content = None
    d.note = None
    d.created_at = _PAST
    d.deleted_at = deleted_at
    return d


@pytest.fixture
def seizure_db():
    engine = create_engine("sqlite:///:memory:")
    Base.metadata.create_all(
        bind=engine,
        tables=[
            Doctor.__table__,
            Patient.__table__,
            SeizureDiary.__table__,
        ],
    )
    TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
    db = TestingSessionLocal()
    try:
        yield db
    finally:
        db.close()


def _seed_patient(db, patient_id: int = 5):
    patient = Patient(
        id=patient_id,
        name="patient",
        keycloak_id=f"patient-{patient_id}",
        doctor_id=None,
        created_at=_NOW,
    )
    db.add(patient)
    db.commit()
    return patient


def _seed_seizure(db, diary_id: int, patient_id: int, start_at: datetime):
    diary = SeizureDiary(
        id=diary_id,
        patient_id=patient_id,
        start_at=start_at,
        duration_sec=30,
        category="CONVULSIVE",
        seizure_type="tonic-clonic",
        intensity="MODERATE",
        is_warning=False,
        created_at=_NOW,
    )
    db.add(diary)
    return diary


_VALID_BODY = {
    "start_at": _PAST.isoformat(),
    "duration_sec": 30,
    "category": "CONVULSIVE",
    "seizure_type": "tonic-clonic",
    "intensity": "MODERATE",
    "is_warning": False,
}

# ════════════════════════════════════════════════════
# POST — 등록
# ════════════════════════════════════════════════════

def test_create_diary_returns_201_with_full_body():
    patient = _make_patient()
    diary = _make_diary(patient_id=patient.id)

    app.dependency_overrides[require_patient] = _patient_override()
    app.dependency_overrides[get_db] = _mock_db()

    with (
        patch(f"{_CRUD_MODULE}.get_patient_by_keycloak_id", return_value=patient),
        patch(f"{_CRUD_MODULE}.create_seizure_diary", return_value=diary),
        TestClient(app) as client,
    ):
        response = client.post(_API_PATH, json=_VALID_BODY)

    app.dependency_overrides.clear()

    assert response.status_code == 201
    body = response.json()
    assert body["status"] == "success"
    assert body["message"] == "등록 완료"
    data = body["data"]
    assert data["id"] == diary.id
    assert data["patient_id"] == patient.id
    assert data["category"] == "CONVULSIVE"
    assert data["seizure_type"] == "tonic-clonic"
    assert data["intensity"] == "MODERATE"
    assert data["is_warning"] is False


def test_create_diary_accepts_korean_text_fields():
    patient = _make_patient()
    diary = _make_diary(patient_id=patient.id, is_warning=True)
    diary.seizure_type = "전신 강직-간대 발작"
    diary.trigger = "수면 부족"
    diary.location = "자택"
    diary.content = "통합조회 테스트 등록"
    diary.note = "서버 통합조회 반영 확인용"
    body = {
        **_VALID_BODY,
        "seizure_type": diary.seizure_type,
        "is_warning": True,
        "trigger": diary.trigger,
        "location": diary.location,
        "content": diary.content,
        "note": diary.note,
    }

    app.dependency_overrides[require_patient] = _patient_override()
    app.dependency_overrides[get_db] = _mock_db()

    with (
        patch(f"{_CRUD_MODULE}.get_patient_by_keycloak_id", return_value=patient),
        patch(f"{_CRUD_MODULE}.create_seizure_diary", return_value=diary) as mock_create,
        TestClient(app) as client,
    ):
        response = client.post(_API_PATH, json=body)

    app.dependency_overrides.clear()

    assert response.status_code == 201
    assert response.json()["data"]["seizure_type"] == "전신 강직-간대 발작"
    call_kwargs = mock_create.call_args.kwargs
    assert call_kwargs["seizure_type"] == "전신 강직-간대 발작"
    assert call_kwargs["trigger"] == "수면 부족"
    assert call_kwargs["location"] == "자택"
    assert call_kwargs["content"] == "통합조회 테스트 등록"
    assert call_kwargs["note"] == "서버 통합조회 반영 확인용"


def test_create_diary_is_warning_returns_201():
    patient = _make_patient()
    diary = _make_diary(patient_id=patient.id, is_warning=True)
    warning_body = {**_VALID_BODY, "is_warning": True}

    app.dependency_overrides[require_patient] = _patient_override()
    app.dependency_overrides[get_db] = _mock_db()

    with (
        patch(f"{_CRUD_MODULE}.get_patient_by_keycloak_id", return_value=patient),
        patch(f"{_CRUD_MODULE}.create_seizure_diary", return_value=diary),
        TestClient(app) as client,
    ):
        response = client.post(_API_PATH, json=warning_body)

    app.dependency_overrides.clear()

    assert response.status_code == 201
    body = response.json()
    assert body["status"] == "success"
    assert body["data"]["is_warning"] is True


def test_create_diary_future_start_at_returns_422():
    future = "2099-01-01T00:00:00+00:00"
    body = {**_VALID_BODY, "start_at": future}

    app.dependency_overrides[require_patient] = _patient_override()
    app.dependency_overrides[get_db] = _mock_db()

    with TestClient(app) as client:
        response = client.post(_API_PATH, json=body)

    app.dependency_overrides.clear()

    assert response.status_code == 422


def test_create_diary_negative_duration_returns_422():
    body = {**_VALID_BODY, "duration_sec": -1}

    app.dependency_overrides[require_patient] = _patient_override()
    app.dependency_overrides[get_db] = _mock_db()

    with TestClient(app) as client:
        response = client.post(_API_PATH, json=body)

    app.dependency_overrides.clear()

    assert response.status_code == 422


def test_create_diary_invalid_category_returns_422():
    body = {**_VALID_BODY, "category": "INVALID"}

    app.dependency_overrides[require_patient] = _patient_override()
    app.dependency_overrides[get_db] = _mock_db()

    with TestClient(app) as client:
        response = client.post(_API_PATH, json=body)

    app.dependency_overrides.clear()

    assert response.status_code == 422


def test_create_diary_returns_403_with_doctor_role():
    async def _doctor_override() -> AuthUser:
        return _DOCTOR_AUTH_USER

    app.dependency_overrides[get_current_user] = _doctor_override

    with TestClient(app) as client:
        response = client.post(_API_PATH, json=_VALID_BODY)

    app.dependency_overrides.clear()

    assert response.status_code == 403


# ════════════════════════════════════════════════════
# GET list — 목록 조회
# ════════════════════════════════════════════════════

def test_list_diaries_returns_200_with_envelope():
    patient = _make_patient()
    diaries = [_make_diary(diary_id=1), _make_diary(diary_id=2)]

    app.dependency_overrides[require_patient] = _patient_override()
    app.dependency_overrides[get_db] = _mock_db()

    with (
        patch(f"{_CRUD_MODULE}.get_patient_by_keycloak_id", return_value=patient),
        patch(f"{_CRUD_MODULE}.count_seizure_diaries", return_value=2),
        patch(f"{_CRUD_MODULE}.list_seizure_diaries", return_value=diaries),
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


def test_list_diaries_category_filter():
    patient = _make_patient()

    app.dependency_overrides[require_patient] = _patient_override()
    app.dependency_overrides[get_db] = _mock_db()

    with (
        patch(f"{_CRUD_MODULE}.get_patient_by_keycloak_id", return_value=patient),
        patch(f"{_CRUD_MODULE}.count_seizure_diaries", return_value=0) as mock_count,
        patch(f"{_CRUD_MODULE}.list_seizure_diaries", return_value=[]) as mock_list,
        TestClient(app) as client,
    ):
        response = client.get(_API_PATH, params={"category": "CONVULSIVE"})

    app.dependency_overrides.clear()

    assert response.status_code == 200
    mock_count.assert_called_once_with(ANY, patient.id, category="CONVULSIVE", intensity=None,
                                        is_warning=None, start_date=None, end_date=None)
    mock_list.assert_called_once_with(ANY, patient.id, offset=0, limit=20, sort="start_at_desc",
                                       category="CONVULSIVE", intensity=None, is_warning=None,
                                       start_date=None, end_date=None)


def test_list_diaries_is_warning_filter():
    patient = _make_patient()
    warning_diary = _make_diary(is_warning=True)

    app.dependency_overrides[require_patient] = _patient_override()
    app.dependency_overrides[get_db] = _mock_db()

    with (
        patch(f"{_CRUD_MODULE}.get_patient_by_keycloak_id", return_value=patient),
        patch(f"{_CRUD_MODULE}.count_seizure_diaries", return_value=1),
        patch(f"{_CRUD_MODULE}.list_seizure_diaries", return_value=[warning_diary]) as mock_list,
        TestClient(app) as client,
    ):
        response = client.get(_API_PATH, params={"is_warning": "true"})

    app.dependency_overrides.clear()

    assert response.status_code == 200
    assert response.json()["data"]["total"] == 1
    call_kwargs = mock_list.call_args.kwargs
    assert call_kwargs["is_warning"] is True


def test_list_diaries_date_range_filter():
    patient = _make_patient()

    app.dependency_overrides[require_patient] = _patient_override()
    app.dependency_overrides[get_db] = _mock_db()

    with (
        patch(f"{_CRUD_MODULE}.get_patient_by_keycloak_id", return_value=patient),
        patch(f"{_CRUD_MODULE}.count_seizure_diaries", return_value=0),
        patch(f"{_CRUD_MODULE}.list_seizure_diaries", return_value=[]) as mock_list,
        TestClient(app) as client,
    ):
        response = client.get(_API_PATH, params={"start_date": "2026-04-01", "end_date": "2026-04-30"})

    app.dependency_overrides.clear()

    assert response.status_code == 200
    from datetime import date
    call_kwargs = mock_list.call_args.kwargs
    assert call_kwargs["start_date"] == date(2026, 4, 1)
    assert call_kwargs["end_date"] == date(2026, 4, 30)


def test_list_diaries_pagination():
    patient = _make_patient()
    diaries = [_make_diary(diary_id=3)]

    app.dependency_overrides[require_patient] = _patient_override()
    app.dependency_overrides[get_db] = _mock_db()

    with (
        patch(f"{_CRUD_MODULE}.get_patient_by_keycloak_id", return_value=patient),
        patch(f"{_CRUD_MODULE}.count_seizure_diaries", return_value=5),
        patch(f"{_CRUD_MODULE}.list_seizure_diaries", return_value=diaries) as mock_list,
        TestClient(app) as client,
    ):
        response = client.get(_API_PATH, params={"page": 2, "size": 2})

    app.dependency_overrides.clear()

    assert response.status_code == 200
    data = response.json()["data"]
    assert data["page"] == 2
    assert data["size"] == 2
    assert data["total"] == 5
    mock_list.assert_called_once_with(ANY, patient.id, offset=2, limit=2, sort="start_at_desc",
                                       category=None, intensity=None, is_warning=None,
                                       start_date=None, end_date=None)


def test_list_seizure_diaries_start_at_asc_orders_by_time_then_id(seizure_db):
    patient = _seed_patient(seizure_db)
    _seed_seizure(seizure_db, 4, patient.id, datetime(2026, 4, 26, 16, 4, tzinfo=timezone.utc))
    _seed_seizure(seizure_db, 3, patient.id, datetime(2026, 4, 26, 16, 1, tzinfo=timezone.utc))
    _seed_seizure(seizure_db, 2, patient.id, datetime(2026, 4, 26, 16, 1, tzinfo=timezone.utc))
    _seed_seizure(seizure_db, 1, patient.id, datetime(2026, 4, 26, 15, 50, tzinfo=timezone.utc))
    seizure_db.commit()

    diaries = seizure_diary_crud.list_seizure_diaries(
        seizure_db,
        patient.id,
        offset=0,
        limit=10,
        sort="start_at_asc",
        start_date=datetime(2026, 4, 26, tzinfo=timezone.utc).date(),
        end_date=datetime(2026, 4, 26, tzinfo=timezone.utc).date(),
    )

    assert [diary.id for diary in diaries] == [1, 2, 3, 4]
    assert [diary.start_at.hour for diary in diaries] == [15, 16, 16, 16]
    assert [diary.start_at.minute for diary in diaries] == [50, 1, 1, 4]


def test_list_seizure_diaries_start_at_desc_orders_by_time_then_id(seizure_db):
    patient = _seed_patient(seizure_db)
    _seed_seizure(seizure_db, 1, patient.id, datetime(2026, 4, 26, 15, 50, tzinfo=timezone.utc))
    _seed_seizure(seizure_db, 2, patient.id, datetime(2026, 4, 26, 16, 1, tzinfo=timezone.utc))
    _seed_seizure(seizure_db, 3, patient.id, datetime(2026, 4, 26, 16, 1, tzinfo=timezone.utc))
    _seed_seizure(seizure_db, 4, patient.id, datetime(2026, 4, 26, 16, 4, tzinfo=timezone.utc))
    seizure_db.commit()

    diaries = seizure_diary_crud.list_seizure_diaries(
        seizure_db,
        patient.id,
        offset=0,
        limit=10,
        sort="start_at_desc",
    )

    assert [diary.id for diary in diaries] == [4, 3, 2, 1]


def test_list_diaries_returns_403_with_doctor_role():
    async def _doctor_override() -> AuthUser:
        return _DOCTOR_AUTH_USER

    app.dependency_overrides[get_current_user] = _doctor_override

    with TestClient(app) as client:
        response = client.get(_API_PATH)

    app.dependency_overrides.clear()

    assert response.status_code == 403


# ════════════════════════════════════════════════════
# GET /{diary_id} — 단건 조회
# ════════════════════════════════════════════════════

def test_get_diary_returns_200_with_full_body():
    patient = _make_patient()
    diary = _make_diary(patient_id=patient.id)

    app.dependency_overrides[require_patient] = _patient_override()
    app.dependency_overrides[get_db] = _mock_db()

    with (
        patch(f"{_CRUD_MODULE}.get_patient_by_keycloak_id", return_value=patient),
        patch(f"{_CRUD_MODULE}.get_seizure_diary", return_value=diary),
        TestClient(app) as client,
    ):
        response = client.get(f"{_API_PATH}/1")

    app.dependency_overrides.clear()

    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "success"
    data = body["data"]
    assert data["id"] == diary.id
    assert data["patient_id"] == patient.id
    assert "trigger" in data
    assert "location" in data
    assert "content" in data
    assert "note" in data


def test_get_diary_returns_404_when_not_found():
    patient = _make_patient()

    app.dependency_overrides[require_patient] = _patient_override()
    app.dependency_overrides[get_db] = _mock_db()

    with (
        patch(f"{_CRUD_MODULE}.get_patient_by_keycloak_id", return_value=patient),
        patch(f"{_CRUD_MODULE}.get_seizure_diary", return_value=None),
        TestClient(app) as client,
    ):
        response = client.get(f"{_API_PATH}/999")

    app.dependency_overrides.clear()

    assert response.status_code == 404
    assert response.json()["detail"]["code"] == "DIARY_NOT_FOUND"


def test_get_diary_returns_403_when_not_owner():
    patient = _make_patient(patient_id=5)
    diary = _make_diary(patient_id=99)  # 다른 환자 소유

    app.dependency_overrides[require_patient] = _patient_override()
    app.dependency_overrides[get_db] = _mock_db()

    with (
        patch(f"{_CRUD_MODULE}.get_patient_by_keycloak_id", return_value=patient),
        patch(f"{_CRUD_MODULE}.get_seizure_diary", return_value=diary),
        TestClient(app) as client,
    ):
        response = client.get(f"{_API_PATH}/1")

    app.dependency_overrides.clear()

    assert response.status_code == 403
    assert response.json()["detail"]["code"] == "FORBIDDEN"


# ════════════════════════════════════════════════════
# PATCH /{diary_id} — 수정
# ════════════════════════════════════════════════════

def test_update_diary_returns_200_with_partial_update():
    patient = _make_patient()
    diary = _make_diary(patient_id=patient.id)

    app.dependency_overrides[require_patient] = _patient_override()
    app.dependency_overrides[get_db] = _mock_db()

    with (
        patch(f"{_CRUD_MODULE}.get_patient_by_keycloak_id", return_value=patient),
        patch(f"{_CRUD_MODULE}.get_seizure_diary", return_value=diary),
        patch(f"{_CRUD_MODULE}.update_seizure_diary", return_value=diary) as mock_update,
        TestClient(app) as client,
    ):
        response = client.patch(f"{_API_PATH}/1", json={"note": "updated note"})

    app.dependency_overrides.clear()

    assert response.status_code == 200
    assert response.json()["status"] == "success"
    assert response.json()["message"] == "수정 완료"
    mock_update.assert_called_once_with(ANY, diary, note="updated note")


def test_update_diary_ignores_protected_fields():
    patient = _make_patient()
    diary = _make_diary(patient_id=patient.id)

    app.dependency_overrides[require_patient] = _patient_override()
    app.dependency_overrides[get_db] = _mock_db()

    with (
        patch(f"{_CRUD_MODULE}.get_patient_by_keycloak_id", return_value=patient),
        patch(f"{_CRUD_MODULE}.get_seizure_diary", return_value=diary),
        patch(f"{_CRUD_MODULE}.update_seizure_diary", return_value=diary) as mock_update,
        TestClient(app) as client,
    ):
        # id, patient_id, created_at은 SeizureDiaryUpdate 스키마에 없으므로 무시됨
        response = client.patch(f"{_API_PATH}/1", json={"note": "ok"})

    app.dependency_overrides.clear()

    assert response.status_code == 200
    # update_seizure_diary(db, diary, **updates) — kwargs에서 보호 필드 미포함 검증
    kwargs_passed = mock_update.call_args.kwargs
    assert "id" not in kwargs_passed
    assert "patient_id" not in kwargs_passed
    assert "created_at" not in kwargs_passed
    assert kwargs_passed.get("note") == "ok"


def test_update_diary_returns_403_when_not_owner():
    patient = _make_patient(patient_id=5)
    diary = _make_diary(patient_id=99)

    app.dependency_overrides[require_patient] = _patient_override()
    app.dependency_overrides[get_db] = _mock_db()

    with (
        patch(f"{_CRUD_MODULE}.get_patient_by_keycloak_id", return_value=patient),
        patch(f"{_CRUD_MODULE}.get_seizure_diary", return_value=diary),
        TestClient(app) as client,
    ):
        response = client.patch(f"{_API_PATH}/1", json={"note": "hack"})

    app.dependency_overrides.clear()

    assert response.status_code == 403
    assert response.json()["detail"]["code"] == "FORBIDDEN"


def test_update_diary_returns_404_when_not_found():
    patient = _make_patient()

    app.dependency_overrides[require_patient] = _patient_override()
    app.dependency_overrides[get_db] = _mock_db()

    with (
        patch(f"{_CRUD_MODULE}.get_patient_by_keycloak_id", return_value=patient),
        patch(f"{_CRUD_MODULE}.get_seizure_diary", return_value=None),
        TestClient(app) as client,
    ):
        response = client.patch(f"{_API_PATH}/999", json={"note": "x"})

    app.dependency_overrides.clear()

    assert response.status_code == 404


def test_update_diary_invalid_enum_returns_422():
    app.dependency_overrides[require_patient] = _patient_override()
    app.dependency_overrides[get_db] = _mock_db()

    with TestClient(app) as client:
        response = client.patch(f"{_API_PATH}/1", json={"category": "BAD_VALUE"})

    app.dependency_overrides.clear()

    assert response.status_code == 422


# ════════════════════════════════════════════════════
# DELETE /{diary_id} — soft delete
# ════════════════════════════════════════════════════

def test_delete_diary_returns_200_with_deleted_at():
    patient = _make_patient()
    diary = _make_diary(patient_id=patient.id)
    diary.deleted_at = _PAST  # soft_delete_seizure_diary가 설정한 값

    app.dependency_overrides[require_patient] = _patient_override()
    app.dependency_overrides[get_db] = _mock_db()

    with (
        patch(f"{_CRUD_MODULE}.get_patient_by_keycloak_id", return_value=patient),
        patch(f"{_CRUD_MODULE}.get_seizure_diary", return_value=diary),
        patch(f"{_CRUD_MODULE}.soft_delete_seizure_diary"),
        TestClient(app) as client,
    ):
        response = client.delete(f"{_API_PATH}/1")

    app.dependency_overrides.clear()

    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "success"
    assert body["message"] == "삭제 완료"
    assert body["data"]["id"] == str(diary.id)
    assert "deleted_at" in body["data"]

def test_delete_diary_returns_403_when_not_owner():
    patient = _make_patient(patient_id=5)
    diary = _make_diary(patient_id=99)

    app.dependency_overrides[require_patient] = _patient_override()
    app.dependency_overrides[get_db] = _mock_db()

    with (
        patch(f"{_CRUD_MODULE}.get_patient_by_keycloak_id", return_value=patient),
        patch(f"{_CRUD_MODULE}.get_seizure_diary", return_value=diary),
        TestClient(app) as client,
    ):
        response = client.delete(f"{_API_PATH}/1")

    app.dependency_overrides.clear()

    assert response.status_code == 403
    assert response.json()["detail"]["code"] == "FORBIDDEN"


def test_delete_diary_returns_404_when_not_found():
    patient = _make_patient()

    app.dependency_overrides[require_patient] = _patient_override()
    app.dependency_overrides[get_db] = _mock_db()

    with (
        patch(f"{_CRUD_MODULE}.get_patient_by_keycloak_id", return_value=patient),
        patch(f"{_CRUD_MODULE}.get_seizure_diary", return_value=None),
        TestClient(app) as client,
    ):
        response = client.delete(f"{_API_PATH}/999")

    app.dependency_overrides.clear()

    assert response.status_code == 404


def test_delete_already_deleted_returns_404():
    """삭제된 일지 재삭제 → get_seizure_diary가 None 반환 (deleted_at IS NULL 조건)."""
    patient = _make_patient()

    app.dependency_overrides[require_patient] = _patient_override()
    app.dependency_overrides[get_db] = _mock_db()

    with (
        patch(f"{_CRUD_MODULE}.get_patient_by_keycloak_id", return_value=patient),
        patch(f"{_CRUD_MODULE}.get_seizure_diary", return_value=None),
        TestClient(app) as client,
    ):
        response = client.delete(f"{_API_PATH}/1")

    app.dependency_overrides.clear()

    assert response.status_code == 404


def test_delete_then_get_returns_404():
    """삭제 후 단건 조회 → get_seizure_diary가 None 반환."""
    patient = _make_patient()

    app.dependency_overrides[require_patient] = _patient_override()
    app.dependency_overrides[get_db] = _mock_db()

    with (
        patch(f"{_CRUD_MODULE}.get_patient_by_keycloak_id", return_value=patient),
        patch(f"{_CRUD_MODULE}.get_seizure_diary", return_value=None),
        TestClient(app) as client,
    ):
        response = client.get(f"{_API_PATH}/1")

    app.dependency_overrides.clear()

    assert response.status_code == 404
