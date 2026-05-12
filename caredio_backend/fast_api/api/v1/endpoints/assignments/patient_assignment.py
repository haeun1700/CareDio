import structlog
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session
from starlette import status

from fast_api.api.dependencies import require_doctor
from packages.core.audit.log_helper import access_log
from packages.core.auth_user import AuthUser
from packages.db.session import get_db
from packages.db.crud.assignments.patient_assignment import (
    get_doctor_by_keycloak_id,
    get_patient,
    get_patient_by_id,
    assign_patient_to_doctor,
    unassign_patient_from_doctor,
    count_patients_assigned_to_doctor,
    list_patients_assigned_to_doctor,
    count_unassigned_patients,
    list_unassigned_patients,
)
from packages.schemas.assignments.patient_assignment import (
    PatientAssignmentRequest,
    PatientAssignmentResponse,
    PatientAssignmentData,
    AssignedPatientItem,
    AssignedPatientListData,
    AssignedPatientListResponse,
    AssignedPatientDetailData,
    AssignedPatientDetailResponse,
    PatientUnassignResponse,
    UnassignedPatientItem,
    UnassignedPatientListData,
    UnassignedPatientListResponse,
)

log = structlog.get_logger("patient_assignment")

router = APIRouter()

MSG_ASSIGN_SUCCESS = "\ud658\uc790 \ubc30\uc815 \uc644\ub8cc"
MSG_QUERY_SUCCESS = "\uc870\ud68c \uc131\uacf5"
MSG_UNASSIGN_SUCCESS = "\ubc30\uc815 \ud574\uc81c \uc644\ub8cc"

MSG_ASSIGN_FAILED = "\ud658\uc790 \ubc30\uc815\uc5d0 \uc2e4\ud328\ud588\uc2b5\ub2c8\ub2e4."
MSG_LIST_FAILED = "\ud658\uc790 \ubaa9\ub85d \uc870\ud68c\uc5d0 \uc2e4\ud328\ud588\uc2b5\ub2c8\ub2e4."
MSG_UNASSIGNED_LIST_FAILED = "\ubbf8\ubc30\uc815 \ud658\uc790 \ubaa9\ub85d \uc870\ud68c\uc5d0 \uc2e4\ud328\ud588\uc2b5\ub2c8\ub2e4."
MSG_DETAIL_FAILED = "\ud658\uc790 \uc0c1\uc138 \uc870\ud68c\uc5d0 \uc2e4\ud328\ud588\uc2b5\ub2c8\ub2e4."
MSG_UNASSIGN_FAILED = "\ud658\uc790 \ubc30\uc815 \ud574\uc81c\uc5d0 \uc2e4\ud328\ud588\uc2b5\ub2c8\ub2e4."

MSG_VIEW_OWN_PATIENT_ONLY = "\ubcf8\uc778\uc758 \ub2f4\ub2f9 \ud658\uc790\ub9cc \uc870\ud68c\ud560 \uc218 \uc788\uc2b5\ub2c8\ub2e4."
MSG_UNASSIGN_OWN_PATIENT_ONLY = "\ubcf8\uc778\uc758 \ub2f4\ub2f9 \ud658\uc790\ub9cc \ud574\uc81c\ud560 \uc218 \uc788\uc2b5\ub2c8\ub2e4."


def _get_current_doctor(db: Session, current_user: AuthUser):
    doctor = get_doctor_by_keycloak_id(db, current_user.sub)
    if not doctor:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail={"code": "DOCTOR_NOT_FOUND", "message": "Doctor not found."},
        )
    return doctor


def _get_existing_patient(db: Session, patient_id: int):
    patient = get_patient_by_id(db, patient_id)
    if not patient:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail={"code": "PATIENT_NOT_FOUND", "message": "Patient not found."},
        )
    return patient


@router.post("", response_model=PatientAssignmentResponse, status_code=status.HTTP_201_CREATED)
@access_log(task_name="assignment.create", action="assignment_create")
def assign_patient(
    body: PatientAssignmentRequest,
    current_user: AuthUser = Depends(require_doctor),
    db: Session = Depends(get_db),
):
    structlog.contextvars.bind_contextvars(patient_id=body.patient_id)
    try:
        doctor = _get_current_doctor(db, current_user)

        patient = get_patient(db, body.patient_id)
        if not patient:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail={"code": "PATIENT_NOT_FOUND", "message": "Patient not found."},
            )

        if patient.doctor_id is not None:
            if patient.doctor_id == doctor.id:
                assigned_at = patient.updated_at or patient.created_at
                return PatientAssignmentResponse(
                    status="success",
                    message=MSG_ASSIGN_SUCCESS,
                    data=PatientAssignmentData(
                        patient_id=patient.id,
                        patient_name=patient.name,
                        doctor_id=doctor.id,
                        doctor_name=doctor.name,
                        assigned_at=assigned_at,
                    ),
                )

            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail={
                    "code": "PATIENT_ALREADY_ASSIGNED",
                    "message": "Patient is already assigned.",
                },
            )

        updated, assigned_at = assign_patient_to_doctor(db, doctor.id, body.patient_id)
        log.info("patient_assigned", doctor_id=doctor.id, patient_id=body.patient_id)

        return PatientAssignmentResponse(
            status="success",
            message=MSG_ASSIGN_SUCCESS,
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
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=MSG_ASSIGN_FAILED,
        )
    finally:
        structlog.contextvars.clear_contextvars()


@router.get("", response_model=AssignedPatientListResponse)
@access_log(task_name="assignment.list", action="assignment_list")
def list_assigned_patients(
    page: int = Query(1, ge=1, description="\ud398\uc774\uc9c0 \ubc88\ud638"),
    size: int = Query(20, ge=1, le=100, description="\ud398\uc774\uc9c0\ub2f9 \ud56d\ubaa9 \uc218"),
    current_user: AuthUser = Depends(require_doctor),
    db: Session = Depends(get_db),
):
    try:
        doctor = _get_current_doctor(db, current_user)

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
                created_at=p.created_at,
            )
            for p in patients
        ]

        return AssignedPatientListResponse(
            status="success",
            message=MSG_QUERY_SUCCESS,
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
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=MSG_LIST_FAILED,
        )


@router.get("/unassigned-patients", response_model=UnassignedPatientListResponse)
@access_log(task_name="assignment.unassigned_list", action="assignment_unassigned_list")
def list_unassigned_patient_candidates(
    page: int = Query(1, ge=1, description="\ud398\uc774\uc9c0 \ubc88\ud638"),
    size: int = Query(20, ge=1, le=100, description="\ud398\uc774\uc9c0\ub2f9 \ud56d\ubaa9 \uc218"),
    current_user: AuthUser = Depends(require_doctor),
    db: Session = Depends(get_db),
):
    try:
        _get_current_doctor(db, current_user)

        total = count_unassigned_patients(db)
        patients = list_unassigned_patients(
            db,
            offset=(page - 1) * size,
            limit=size,
        )

        items = [
            UnassignedPatientItem(
                patient_id=p.id,
                name=p.name,
                created_at=p.created_at,
            )
            for p in patients
        ]

        return UnassignedPatientListResponse(
            status="success",
            message=MSG_QUERY_SUCCESS,
            data=UnassignedPatientListData(
                total=total,
                page=page,
                size=size,
                items=items,
            ),
        )

    except HTTPException:
        raise
    except Exception as ex:
        log.exception("list_unassigned_patients_failed", error=str(ex))
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=MSG_UNASSIGNED_LIST_FAILED,
        )


@router.get("/{patient_id}", response_model=AssignedPatientDetailResponse)
@access_log(task_name="assignment.detail", action="assignment_detail")
def get_assigned_patient_detail(
    patient_id: int,
    current_user: AuthUser = Depends(require_doctor),
    db: Session = Depends(get_db),
):
    structlog.contextvars.bind_contextvars(patient_id=patient_id)
    try:
        doctor = _get_current_doctor(db, current_user)
        patient = _get_existing_patient(db, patient_id)

        if patient.doctor_id != doctor.id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail={
                    "code": "PATIENT_NOT_ASSIGNED_TO_DOCTOR",
                    "message": MSG_VIEW_OWN_PATIENT_ONLY,
                },
            )

        return AssignedPatientDetailResponse(
            status="success",
            message=MSG_QUERY_SUCCESS,
            data=AssignedPatientDetailData(
                patient_id=patient.id,
                name=patient.name,
                doctor_id=doctor.id,
                doctor_name=doctor.name,
                created_at=patient.created_at,
            ),
        )

    except HTTPException:
        raise
    except Exception as ex:
        log.exception("get_assigned_patient_detail_failed", error=str(ex))
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=MSG_DETAIL_FAILED,
        )
    finally:
        structlog.contextvars.clear_contextvars()


@router.delete("/{patient_id}", response_model=PatientUnassignResponse)
@access_log(task_name="assignment.delete", action="assignment_delete")
def unassign_patient(
    patient_id: int,
    current_user: AuthUser = Depends(require_doctor),
    db: Session = Depends(get_db),
):
    structlog.contextvars.bind_contextvars(patient_id=patient_id)
    try:
        doctor = _get_current_doctor(db, current_user)
        patient = _get_existing_patient(db, patient_id)

        if patient.doctor_id != doctor.id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail={
                    "code": "PATIENT_NOT_ASSIGNED_TO_DOCTOR",
                    "message": MSG_UNASSIGN_OWN_PATIENT_ONLY,
                },
            )

        unassign_patient_from_doctor(db, patient=patient)
        log.info("patient_unassigned", doctor_id=doctor.id, patient_id=patient_id)

        return PatientUnassignResponse(status="success", message=MSG_UNASSIGN_SUCCESS)

    except HTTPException:
        raise
    except Exception as ex:
        log.exception("patient_unassignment_failed", error=str(ex))
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=MSG_UNASSIGN_FAILED,
        )
    finally:
        structlog.contextvars.clear_contextvars()
