import structlog
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from starlette import status

from fast_api.api.dependencies import require_doctor
from packages.core.auth_user import AuthUser
from packages.db.session import get_db
from packages.db.crud.clinical.patient_assignment import (
    get_doctor_by_keycloak_id,
    get_patient,
    assign_patient_to_doctor,
)
from packages.schemas.clinical.patient_assignment import (
    PatientAssignmentRequest,
    PatientAssignmentResponse,
    PatientAssignmentData,
)

log = structlog.get_logger("patient_assignment")

router = APIRouter()


# ── POST /api/v1/clinical/patient-assignments ────────────────────
@router.post("", response_model=PatientAssignmentResponse, status_code=status.HTTP_201_CREATED)
def assign_patient(
    body: PatientAssignmentRequest,
    current_user: AuthUser = Depends(require_doctor),
    db: Session = Depends(get_db),
):
    structlog.contextvars.bind_contextvars(patient_id=body.patient_id)
    try:
        doctor = get_doctor_by_keycloak_id(db, current_user.sub)
        if not doctor:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Doctor not found.")

        patient = get_patient(db, body.patient_id)
        if not patient:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Patient not found.")

        if patient.doctor_id is not None:
            raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Patient is already assigned.")

        updated, assigned_at = assign_patient_to_doctor(db, doctor.id, body.patient_id)
        log.info("patient_assigned", doctor_id=doctor.id, patient_id=body.patient_id)

        return PatientAssignmentResponse(
            status="success",
            message="환자 배정 완료",
            data=PatientAssignmentData(
                patient_id=updated.id,
                patient_name=updated.name,
                doctor_id=doctor.id,
                doctor_name=doctor.name,
                assigned_at=assigned_at,
            ),
        )

    except HTTPException:
        raise
    except Exception as ex:
        log.exception("patient_assignment_failed", error=str(ex))
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail="환자 배정에 실패했습니다.")
    finally:
        structlog.contextvars.clear_contextvars()
