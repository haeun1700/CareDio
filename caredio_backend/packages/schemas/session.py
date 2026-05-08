from datetime import datetime

from pydantic import BaseModel, Field, field_validator

from packages.core.datetime_utils import ensure_aware_utc


class StartRecordRequest(BaseModel):
    patient_id: int = Field(..., gt=0, description="환자 ID (TODO : 추후 키클록 연동)")
    fs: int = Field(..., gt=0, description="샘플링 주파수 (Hz)")


class StartRecordResponse(BaseModel):
    session_id: int
    status: str
    message: str


class SendRecordRequest(BaseModel):
    session_id: int = Field(..., gt=0)
    seq_no: int = Field(..., ge=0, description="0부터 시작하는 순서 번호")
    start_at: datetime = Field(..., description="신호 시작 시각 (UTC)")
    duration: int = Field(..., gt=0, description="신호 길이(초). 통상 10")
    hash: str = Field(..., description="SHA-256 무결성 해시")

    @field_validator("start_at")
    @classmethod
    def validate_start_at(cls, v: datetime) -> datetime:
        return ensure_aware_utc(v, field_name="start_at")


class SendRecordResponse(BaseModel):
    session_id: int
    seq_no: int
    signal_id: int
    status: str
    message: str


class FinishRecordRequest(BaseModel):
    session_id: int = Field(..., gt=0)
    final_seq_no: int = Field(..., ge=0)


class FinishRecordResponse(BaseModel):
    session_id: int
    final_seq_no: int
    status: str
    message: str
