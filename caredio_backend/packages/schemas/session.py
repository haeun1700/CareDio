from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field


class StartRecordRequest(BaseModel):
    patient_id: int = Field(..., gt=0, description="환자 ID (TODO : 추후 키클록 연동)")
    fs: int = Field(..., gt=0, description="샘플링 주파수 (Hz)")
    upload_type: Literal["stream", "chunk"] = Field(default="stream", description="stream | chunk")
    batch_duration: int = Field(default=300, gt=0, description="배치 길이(초). 기본 5분")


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
