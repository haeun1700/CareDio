from datetime import datetime

from pydantic import BaseModel, Field


class StartRecordRequest(BaseModel):
    fs: int = Field(..., gt=0, description="Sampling frequency in Hz")


class StartRecordResponse(BaseModel):
    session_id: int
    status: str
    message: str


class SendRecordRequest(BaseModel):
    session_id: int = Field(..., gt=0)
    seq_no: int = Field(..., ge=0, description="Zero-based signal sequence number")
    start_at: datetime = Field(..., description="Signal start time in UTC")
    duration: int = Field(..., gt=0, description="Signal duration in seconds")
    hash: str = Field(..., description="SHA-256 hash")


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
