import structlog
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session
from starlette import status

from fast_api.api.dependencies import require_doctor
from packages.core.auth_user import AuthUser
from packages.db.session import get_db
from packages.db.crud.clinical.patient_assignment import (
    get_doctor_by_keycloak_id,
    get_patient,
    assign_patient_to_doctor,
    count_patients_assigned_to_doctor,
    list_patients_assigned_to_doctor,
)
from packages.schemas.clinical.patient_assignment import (
    PatientAssignmentRequest,
    PatientAssignmentResponse,
    PatientAssignmentData,
    AssignedPatientItem,
    AssignedPatientListData,
    AssignedPatientListResponse,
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


# ── GET /api/v1/clinical/patient-assignments ─────────────────────
@router.get("", response_model=AssignedPatientListResponse)
def list_assigned_patients(
    page: int = Query(1, ge=1, description="페이지 번호"),
    size: int = Query(20, ge=1, le=100, description="페이지당 항목 수"),
    current_user: AuthUser = Depends(require_doctor),
    db: Session = Depends(get_db),
):
    try:
        doctor = get_doctor_by_keycloak_id(db, current_user.sub)
        if not doctor:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Doctor not found.")

        total = count_patients_assigned_to_doctor(db, doctor.id)
        patients = list_patients_assigned_to_doctor(
            db,
            doctor.id,
            offset=(page - 1) * size,
            limit=size,
        )

        items = [
            AssignedPatientItem(
                patient_id=p.id,
                name=p.name,
                gender=p.gender,
                birthday=p.birthday,
                phone_number=p.phone_number,
                created_at=p.created_at,
            )
            for p in patients
        ]

        return AssignedPatientListResponse(
            status="success",
            message="조회 성공",
            data=AssignedPatientListData(
                total=total,
                page=page,
                size=size,
                items=items,
            ),
        )

    except HTTPException:
        raise
    except Exception as ex:
        log.exception("list_assigned_patients_failed", error=str(ex))
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail="환자 목록 조회에 실패했습니다.")
