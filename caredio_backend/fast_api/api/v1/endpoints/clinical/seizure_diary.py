import uuid
import structlog
from datetime import datetime, timezone, date
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session
from starlette import status

from fast_api.api.dependencies import require_patient
from packages.core.auth_user import AuthUser
from packages.core.audit_log import insert_audit_log
from packages.core.log_helper import access_log, get_today_log_filename
from packages.db.session import get_db
from packages.db.crud.clinical.seizure_diary import (
    get_patient_by_keycloak_id,
    create_seizure_diary,
    get_seizure_diary,
    count_seizure_diaries,
    list_seizure_diaries,
    update_seizure_diary,
    soft_delete_seizure_diary,
)
from packages.schemas.clinical.seizure_diary import (
    SeizureDiaryCreate,
    SeizureDiaryUpdate,
    SeizureDiaryCreateEnvelope,
    SeizureDiaryListEnvelope,
    SeizureDiaryDetailEnvelope,
    SeizureDiaryUpdateEnvelope,
    SeizureDiaryDeleteEnvelope,
    SeizureDiaryListData,
    SeizureDiaryDeleteData,
    SeizureDiaryResponse,
    SeizureDiaryItemResponse,
)

log = structlog.get_logger("seizure_diary")

router = APIRouter()


def _get_patient_or_404(db: Session, keycloak_id: str):
    patient = get_patient_by_keycloak_id(db, keycloak_id)
    if not patient:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail={"code": "PATIENT_NOT_FOUND", "message": "환자 정보를 찾을 수 없습니다."},
        )
    return patient


def _get_diary_or_404(db: Session, diary_id: int):
    diary = get_seizure_diary(db, diary_id)
    if not diary:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail={"code": "DIARY_NOT_FOUND", "message": "해당 발작일지를 찾을 수 없습니다."},
        )
    return diary


def _check_ownership(diary, patient_id: int, action: str):
    if diary.patient_id != patient_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail={"code": "FORBIDDEN", "message": f"본인의 발작일지만 {action}할 수 있습니다."},
        )


# ── POST /api/v1/seizure-diaries ─────────────────────────────
@router.post("", response_model=SeizureDiaryCreateEnvelope, status_code=status.HTTP_201_CREATED)
@access_log(
    action_success="seizure_diary_create_success",
    action_failure="seizure_diary_create_failed",
    task_name="seizure_diary.create",
)
async def create_diary(
    body: SeizureDiaryCreate,
    current_user: AuthUser = Depends(require_patient),
    db: Session = Depends(get_db),
):
    patient = _get_patient_or_404(db, current_user.sub)
    diary = create_seizure_diary(
        db,
        patient_id=patient.id,
        start_at=body.start_at,
        duration_sec=body.duration_sec,
        category=body.category,
        seizure_type=body.seizure_type,
        intensity=body.intensity,
        is_warning=body.is_warning,
        trigger=body.trigger,
        location=body.location,
        content=body.content,
        note=body.note,
    )
    if body.is_warning:
        insert_audit_log(
            keycloak_id=current_user.sub,
            task_id=str(uuid.uuid4()),
            session_id=None,
            task_name="seizure_diary.warning",
            action="seizure_diary_warning_created",
            content={"diary_id": diary.id, "patient_id": patient.id},
            access_log_path=get_today_log_filename(),
            created_at=datetime.now(timezone.utc),
        )
    return SeizureDiaryCreateEnvelope(
        status="success",
        message="등록 완료",
        data=SeizureDiaryResponse.model_validate(diary),
    )


# ── GET /api/v1/seizure-diaries ──────────────────────────────
@router.get("", response_model=SeizureDiaryListEnvelope)
@access_log(
    action_success="seizure_diary_list_success",
    action_failure="seizure_diary_list_failed",
    task_name="seizure_diary.list",
)
async def list_diaries(
    page: int = Query(1, ge=1),
    size: int = Query(20, ge=1, le=100),
    sort: str = Query("start_at_desc"),
    category: Optional[str] = Query(None),
    intensity: Optional[str] = Query(None),
    is_warning: Optional[bool] = Query(None),
    start_date: Optional[date] = Query(None),
    end_date: Optional[date] = Query(None),
    current_user: AuthUser = Depends(require_patient),
    db: Session = Depends(get_db),
):
    patient = _get_patient_or_404(db, current_user.sub)
    offset = (page - 1) * size
    total = count_seizure_diaries(
        db, patient.id,
        category=category, intensity=intensity, is_warning=is_warning,
        start_date=start_date, end_date=end_date,
    )
    items = list_seizure_diaries(
        db, patient.id,
        offset=offset, limit=size, sort=sort,
        category=category, intensity=intensity, is_warning=is_warning,
        start_date=start_date, end_date=end_date,
    )
    return SeizureDiaryListEnvelope(
        status="success",
        message="조회 성공",
        data=SeizureDiaryListData(
            total=total,
            page=page,
            size=size,
            items=[SeizureDiaryItemResponse.model_validate(i) for i in items],
        ),
    )


# ── GET /api/v1/seizure-diaries/{diary_id} ───────────────────
@router.get("/{diary_id}", response_model=SeizureDiaryDetailEnvelope)
@access_log(
    action_success="seizure_diary_get_success",
    action_failure="seizure_diary_get_failed",
    task_name="seizure_diary.get",
)
async def get_diary(
    diary_id: int,
    current_user: AuthUser = Depends(require_patient),
    db: Session = Depends(get_db),
):
    patient = _get_patient_or_404(db, current_user.sub)
    diary = _get_diary_or_404(db, diary_id)
    _check_ownership(diary, patient.id, "조회")
    return SeizureDiaryDetailEnvelope(
        status="success",
        message="조회 성공",
        data=SeizureDiaryResponse.model_validate(diary),
    )


# ── PATCH /api/v1/seizure-diaries/{diary_id} ─────────────────
@router.patch("/{diary_id}", response_model=SeizureDiaryUpdateEnvelope)
@access_log(
    action_success="seizure_diary_update_success",
    action_failure="seizure_diary_update_failed",
    task_name="seizure_diary.update",
)
async def update_diary(
    diary_id: int,
    body: SeizureDiaryUpdate,
    current_user: AuthUser = Depends(require_patient),
    db: Session = Depends(get_db),
):
    patient = _get_patient_or_404(db, current_user.sub)
    diary = _get_diary_or_404(db, diary_id)
    _check_ownership(diary, patient.id, "수정")
    updates = body.model_dump(exclude_none=True)
    if updates:
        update_seizure_diary(db, diary, **updates)
    return SeizureDiaryUpdateEnvelope(
        status="success",
        message="수정 완료",
        data=SeizureDiaryResponse.model_validate(diary),
    )


# ── DELETE /api/v1/seizure-diaries/{diary_id} ────────────────
@router.delete("/{diary_id}", response_model=SeizureDiaryDeleteEnvelope)
@access_log(
    action_success="seizure_diary_delete_success",
    action_failure="seizure_diary_delete_failed",
    task_name="seizure_diary.delete",
)
async def delete_diary(
    diary_id: int,
    current_user: AuthUser = Depends(require_patient),
    db: Session = Depends(get_db),
):
    patient = _get_patient_or_404(db, current_user.sub)
    diary = _get_diary_or_404(db, diary_id)
    _check_ownership(diary, patient.id, "삭제")
    soft_delete_seizure_diary(db, diary)
    deleted_at = diary.deleted_at
    insert_audit_log(
        keycloak_id=current_user.sub,
        task_id=str(uuid.uuid4()),
        session_id=None,
        task_name="seizure_diary.delete",
        action="seizure_diary_deleted",
        content={
            "diary_id": diary.id,
            "patient_id": patient.id,
            "deleted_at": deleted_at.isoformat(),
        },
        access_log_path=get_today_log_filename(),
        created_at=datetime.now(timezone.utc),
    )
    return SeizureDiaryDeleteEnvelope(
        status="success",
        message="삭제 완료",
        data=SeizureDiaryDeleteData(
            id=str(diary.id),
            deleted_at=deleted_at.isoformat(),
        ),
    )
