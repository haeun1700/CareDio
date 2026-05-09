import structlog
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session
from starlette import status

from packages.core.audit.log_helper import access_log
from packages.db.session import get_db
from packages.db.crud.clinical.medication_diary import (
    create_medication_diary,
    get_medication_diary,
    get_medication_diaries,
    update_medication_diary,
    delete_medication_diary,
)
from packages.schemas.clinical.medication_diary import (
    MedicationDiaryCreateRequest,
    MedicationDiaryUpdateRequest,
    MedicationDiaryResponse,
    MedicationDiaryListResponse,
)

log = structlog.get_logger("medication_diary")

router = APIRouter()


# ── POST /api/v1/medication-diary/ ───────────────────────────
@router.post("/", response_model=MedicationDiaryResponse, status_code=status.HTTP_201_CREATED)
def create_diary(body: MedicationDiaryCreateRequest, db: Session = Depends(get_db)):
    structlog.contextvars.bind_contextvars(patient_id=body.patient_id)
    try:
        diary = create_medication_diary(
            db,
            patient_id=body.patient_id,
            medicine_name=body.medicine_name,
            dosage=body.dosage,
            unit=body.unit,
            taken_at=body.taken_at,
            note=body.note,
        )
        log.info("medication_diary_created", diary_id=diary.id)
        return diary
    except HTTPException:
        raise
    except Exception as ex:
        log.exception("medication_diary_create_failed", error=str(ex))
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail="복약일지 생성에 실패했습니다.")
    finally:
        structlog.contextvars.clear_contextvars()


# ── GET /api/v1/medication-diary/ ────────────────────────────
@router.get("/", response_model=MedicationDiaryListResponse)
def list_diaries(patient_id: int = Query(..., description="환자 ID"), db: Session = Depends(get_db)):
    structlog.contextvars.bind_contextvars(patient_id=patient_id)
    try:
        items = get_medication_diaries(db, patient_id=patient_id)
        return MedicationDiaryListResponse(items=items)
    except HTTPException:
        raise
    except Exception as ex:
        log.exception("medication_diary_list_failed", error=str(ex))
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail="복약일지 목록 조회에 실패했습니다.")
    finally:
        structlog.contextvars.clear_contextvars()


# ── GET /api/v1/medication-diary/{diary_id} ──────────────────
@router.get("/{diary_id}", response_model=MedicationDiaryResponse)
def get_diary(diary_id: int, db: Session = Depends(get_db)):
    structlog.contextvars.bind_contextvars(diary_id=diary_id)
    try:
        diary = get_medication_diary(db, diary_id)
        if not diary:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="복약일지를 찾을 수 없습니다.")
        return diary
    except HTTPException:
        raise
    except Exception as ex:
        log.exception("medication_diary_get_failed", error=str(ex))
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail="복약일지 조회에 실패했습니다.")
    finally:
        structlog.contextvars.clear_contextvars()


# ── PATCH /api/v1/medication-diary/{diary_id} ────────────────
@router.patch("/{diary_id}", response_model=MedicationDiaryResponse)
def update_diary(diary_id: int, body: MedicationDiaryUpdateRequest, db: Session = Depends(get_db)):
    structlog.contextvars.bind_contextvars(diary_id=diary_id)
    try:
        diary = update_medication_diary(db, diary_id, **body.model_dump(exclude_none=True))
        if not diary:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="복약일지를 찾을 수 없습니다.")
        log.info("medication_diary_updated", diary_id=diary_id)
        return diary
    except HTTPException:
        raise
    except Exception as ex:
        log.exception("medication_diary_update_failed", error=str(ex))
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail="복약일지 수정에 실패했습니다.")
    finally:
        structlog.contextvars.clear_contextvars()


# ── DELETE /api/v1/medication-diary/{diary_id} ───────────────
@router.delete("/{diary_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_diary(diary_id: int, db: Session = Depends(get_db)):
    structlog.contextvars.bind_contextvars(diary_id=diary_id)
    try:
        diary = delete_medication_diary(db, diary_id)
        if not diary:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="복약일지를 찾을 수 없습니다.")
        log.info("medication_diary_deleted", diary_id=diary_id)
    except HTTPException:
        raise
    except Exception as ex:
        log.exception("medication_diary_delete_failed", error=str(ex))
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail="복약일지 삭제에 실패했습니다.")
    finally:
        structlog.contextvars.clear_contextvars()
