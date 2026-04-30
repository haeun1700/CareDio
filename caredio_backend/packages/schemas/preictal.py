
# packages/schemas/preictal.py

from datetime import datetime, timezone
from pydantic import BaseModel, Field, field_validator
from typing import Dict, Any


# =============================================================================================
# Recording

class RecordingCreate(BaseModel):
    upload_type: str = Field(...)
    fs: int = Field(...)


class RecordingResponse(BaseModel):
    session_id: int
    status: str
    message: str


# =============================================================================================
# Signal (ECG 10초 단위 세그먼트)

class SegmentCreate(BaseModel):
    seq_no: int = Field(...)
    start_time: datetime = Field(...)   # UTC, 클라이언트 기준 시작 시각
    duration: int = Field(...)          # 세그먼트 길이 (초)
    send_at: datetime = Field(...)      # 클라이언트 전송 시각 (SDS-4.2 시간차 검증)
    fs: int = Field(...)
    data: Dict[str, Any]               # ecg, accel, temp 등 확장 고려

    # SDS-4.2: 시간정보는 UTC-ISO8601 강제 → naive 들어오면 UTC로 간주
    @field_validator("start_time", "send_at")
    @classmethod
    def _ensure_utc(cls, v: datetime) -> datetime:
        if v.tzinfo is None:
            return v.replace(tzinfo=timezone.utc)
        return v.astimezone(timezone.utc)


class SegmentResponse(BaseModel):
    session_id: int
    seq_no: int
    status: str
    message: str
