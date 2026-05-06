from datetime import date, datetime

from pydantic import BaseModel, Field


# ── 271: POST /api/v1/clinical/patient-assignments ───────────────

class PatientAssignmentRequest(BaseModel):
    patient_id: int = Field(..., gt=0, examples=[12], description="배정할 환자 ID")


class PatientAssignmentData(BaseModel):
    patient_id: int = Field(..., examples=[12])
    patient_name: str = Field(..., examples=["홍길동"])
    doctor_id: int = Field(..., examples=[3])
    doctor_name: str = Field(..., examples=["김의사"])
    assigned_at: datetime = Field(..., examples=["2026-04-26T09:00:00Z"])


class PatientAssignmentResponse(BaseModel):
    status: str = Field(..., examples=["success"])
    message: str = Field(..., examples=["환자 배정 완료"])
    data: PatientAssignmentData


# ── 272: GET /api/v1/clinical/patient-assignments ────────────────

class AssignedPatientItem(BaseModel):
    patient_id: int = Field(..., examples=[12])
    name: str = Field(..., examples=["홍길동"])
    gender: str | None = Field(None, examples=["M"])
    birthday: date | None = Field(None, examples=["1990-05-15"])
    phone_number: str | None = Field(None, examples=["010-1234-5678"])
    created_at: datetime = Field(..., examples=["2026-04-20T10:00:00Z"])


class AssignedPatientListData(BaseModel):
    total: int = Field(..., examples=[15])
    page: int = Field(..., examples=[1])
    size: int = Field(..., examples=[20])
    items: list[AssignedPatientItem]


class AssignedPatientListResponse(BaseModel):
    status: str = Field(..., examples=["success"])
    message: str = Field(..., examples=["조회 성공"])
    data: AssignedPatientListData


# ── 담당 환자 상세 조회: GET /api/v1/clinical/patient-assignments/{patient_id} ──

class AssignedPatientDetailData(BaseModel):
    patient_id: int = Field(..., examples=[12])
    name: str = Field(..., examples=["홍길동"])
    gender: str | None = Field(None, examples=["M"])
    birthday: date | None = Field(None, examples=["1990-05-15"])
    phone_number: str | None = Field(None, examples=["010-1234-5678"])
    doctor_id: int = Field(..., examples=[3])
    doctor_name: str = Field(..., examples=["김의사"])
    created_at: datetime = Field(..., examples=["2026-04-20T10:00:00Z"])


class AssignedPatientDetailResponse(BaseModel):
    status: str = Field(..., examples=["success"])
    message: str = Field(..., examples=["조회 성공"])
    data: AssignedPatientDetailData


class PatientUnassignResponse(BaseModel):
    status: str = Field(..., examples=["success"])
    message: str = Field(..., examples=["배정 해제 완료"])
