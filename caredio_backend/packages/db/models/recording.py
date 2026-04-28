import enum
from datetime import datetime, timezone
from sqlalchemy import Column, Integer, String, Float, Text, ForeignKey, Index
from sqlalchemy import Enum as SAEnum
from sqlalchemy.dialects.postgresql import TIMESTAMP

from ..session import Base


class SessionStatusEnum(str, enum.Enum):
    RECORDING = "RECORDING"
    COMPLETING = "COMPLETING"
    COMPLETED = "COMPLETED"
    COMPLETED_WITH_GAP = "COMPLETED_WITH_GAP"
    FAILED = "FAILED"
    TERMINATED_BY_TIMEOUT = "TERMINATED_BY_TIMEOUT"


class SignalStatusEnum(str, enum.Enum):
    WAITING = "WAITING"
    BUFFERED = "BUFFERED"
    QUEUED = "QUEUED"
    DONE = "DONE"
    DELAYED = "DELAYED"
    POOR = "POOR"
    UNRELIABLE = "UNRELIABLE"
    LOST = "LOST"
    DROPPED = "DROPPED"


class PreprocessingStatusEnum(str, enum.Enum):
    WAITING = "WAITING"
    DONE = "DONE"
    POOR = "POOR"


class RecordSession(Base):
    __tablename__ = "session"

    id = Column(Integer, primary_key=True, autoincrement=True)
    patient_id = Column(Integer, ForeignKey("patient.id"), nullable=False)
    start_at = Column(TIMESTAMP(timezone=True), nullable=True)
    end_at = Column(TIMESTAMP(timezone=True), nullable=True)
    upload_type = Column(String(50), default="stream", nullable=True)
    fs = Column(Integer, nullable=True)
    final_seq_no = Column(Integer, nullable=True)
    file_path = Column(String(200), nullable=False, default="")
    status = Column(
        SAEnum(SessionStatusEnum, name="session_status"),
        nullable=False,
        default=SessionStatusEnum.RECORDING,
    )
    created_at = Column(TIMESTAMP(timezone=True), nullable=False, default=lambda: datetime.now(timezone.utc))


class Batch(Base):
    __tablename__ = "batch"

    id = Column(Integer, primary_key=True, autoincrement=True)
    session_id = Column(Integer, ForeignKey("session.id"), nullable=False, index=True)
    batch_duration = Column(Integer, nullable=False)
    created_at = Column(TIMESTAMP(timezone=True), nullable=True)


class Preprocessing(Base):
    """batch 와 1:1 (shared PK)."""
    __tablename__ = "preprocessing"

    id = Column(Integer, ForeignKey("batch.id"), primary_key=True)
    processing_duration = Column(Float, nullable=True)
    measured_at = Column(TIMESTAMP(timezone=True), nullable=True)
    hash = Column(Text, nullable=False, default="")
    file_path = Column(Text, nullable=False, default="")
    status = Column(
        SAEnum(PreprocessingStatusEnum, name="preprocessing_status"),
        nullable=True,
        default=PreprocessingStatusEnum.WAITING,
    )
    created_at = Column(TIMESTAMP(timezone=True), nullable=False, default=lambda: datetime.now(timezone.utc))


class Signal(Base):
    __tablename__ = "signal"
    __table_args__ = (
        Index("ix_signal_preprocessing_seq", "preprocessing_id", "seq_no"),
    )

    id = Column(Integer, primary_key=True, autoincrement=True)
    preprocessing_id = Column(Integer, ForeignKey("preprocessing.id"), nullable=False)
    seq_no = Column(Integer, nullable=False)
    start_at = Column(TIMESTAMP(timezone=True), nullable=True)
    end_at = Column(TIMESTAMP(timezone=True), nullable=True)
    duration = Column(Integer, nullable=False)
    file_path = Column(Text, nullable=True)
    hash = Column(Text, nullable=True)
    status = Column(
        SAEnum(SignalStatusEnum, name="signal_status"),
        nullable=True,
        default=SignalStatusEnum.WAITING,
    )
    send_at = Column(TIMESTAMP(timezone=True), nullable=True)
    created_at = Column(TIMESTAMP(timezone=True), nullable=False, default=lambda: datetime.now(timezone.utc))
