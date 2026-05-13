from datetime import date

import structlog
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import func
from sqlalchemy.orm import Session
from starlette import status

from fast_api.api.dependencies import require_patient
from packages.core.auth_user import AuthUser
from packages.db.crud.clinical.seizure_diary import get_patient_by_keycloak_id
from packages.db.models.clinical import MedicationDiary, SeizureDiary
from packages.db.session import get_db
from packages.schemas.clinical.diary import (
    DiaryMedicineItem,
    DiarySearchData,
    DiarySearchEnvelope,
    DiarySeizureItem,
)

log = structlog.get_logger("diary")

router = APIRouter()


def _get_patient_or_404(db: Session, keycloak_id: str):
    patient = get_patient_by_keycloak_id(db, keycloak_id)
    if not patient:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail={"code": "PATIENT_NOT_FOUND", "message": "환자를 찾을 수 없습니다."},
        )
    return patient


@router.get("/search", response_model=DiarySearchEnvelope)
async def search_diaries(
    date: date = Query(...),
    current_user: AuthUser = Depends(require_patient),
    db: Session = Depends(get_db),
):
    """
    날짜별 일지 조회.

    발작일지 items는 start_at ASC, id ASC 기준으로 정렬되어 반환된다.
    """
    try:
        patient = _get_patient_or_404(db, current_user.sub)

        medicines = (
            db.query(MedicationDiary)
            .filter(
                MedicationDiary.patient_id == patient.id,
                func.date(MedicationDiary.taken_at) == date,
                MedicationDiary.deleted_at.is_(None),
            )
            .order_by(MedicationDiary.taken_at.asc())
            .all()
        )
        seizures = (
            db.query(SeizureDiary)
            .filter(
                SeizureDiary.patient_id == patient.id,
                func.date(SeizureDiary.start_at) == date,
                SeizureDiary.deleted_at.is_(None),
            )
            .order_by(SeizureDiary.start_at.asc(), SeizureDiary.id.asc())
            .all()
        )

        return DiarySearchEnvelope(
            status="success",
            message="일지 조회 완료",
            data=DiarySearchData(
                medicines=[
                    DiaryMedicineItem(
                        medicineDiary_id=medicine.id,
                        medicine_name=medicine.medicine_name,
                        dosage=medicine.dosage,
                        taken_at=medicine.taken_at,
                        unit=medicine.unit,
                    )
                    for medicine in medicines
                ],
                seizureDiaries=[
                    DiarySeizureItem(
                        seizureDiary_id=seizure.id,
                        start_at=seizure.start_at,
                        duration_sec=seizure.duration_sec,
                        category=seizure.category,
                        intensity=seizure.intensity,
                        is_warning=seizure.is_warning,
                        trigger=seizure.trigger,
                    )
                    for seizure in seizures
                ],
            ),
        )
    except HTTPException:
        raise
    except Exception as ex:
        log.exception("diary_search_failed", error=str(ex))
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="일지 조회에 실패했습니다.",
        )
