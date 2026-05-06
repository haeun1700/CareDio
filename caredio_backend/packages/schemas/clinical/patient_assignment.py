from datetime import datetime

from pydantic import BaseModel, Field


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
