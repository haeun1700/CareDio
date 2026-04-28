import enum
from datetime import datetime, timezone
from sqlalchemy import Column, Integer, String, Text, Boolean, ForeignKey
from sqlalchemy import Enum as SAEnum
from sqlalchemy.dialects.postgresql import TIMESTAMP

from ..session import Base


class SeizureCategoryEnum(str, enum.Enum):
    CONVULSIVE = "CONVULSIVE"
    NON_CONVULSIVE = "NON_CONVULSIVE"
    UNKNOWN = "UNKNOWN"


class SeizureIntensityEnum(str, enum.Enum):
    MILD = "MILD"
    MODERATE = "MODERATE"
    SEVERE = "SEVERE"
    UNCERTAIN = "UNCERTAIN"


class MedicationUnitEnum(str, enum.Enum):
    mg = "mg"
    ml = "ml"
    g = "g"


class SeizureDiary(Base):
    __tablename__ = "seizure_diary"

    id = Column(Integer, primary_key=True, autoincrement=True)
    patient_id = Column(Integer, ForeignKey("patient.id"), nullable=False)
    content = Column(String(1000), nullable=True)
    start_at = Column(TIMESTAMP(timezone=True), nullable=False)
    duration_sec = Column(Integer, nullable=False)
    category = Column(SAEnum(SeizureCategoryEnum, name="seizure_category"), nullable=False)
    seizure_type = Column("type", String(50), nullable=False)   # 'type'은 SQLAlchemy 예약어라 속성명 분리
    intensity = Column(SAEnum(SeizureIntensityEnum, name="seizure_intensity"), nullable=False)
    trigger = Column(String(150), nullable=True)
    note = Column(String(1000), nullable=True)
    location = Column(String(200), nullable=True)
    is_warning = Column(Boolean, nullable=False)
    created_at = Column(TIMESTAMP(timezone=True), nullable=False, default=lambda: datetime.now(timezone.utc))


class MedicationDiary(Base):
    __tablename__ = "medication_diary"

    id = Column(Integer, primary_key=True, autoincrement=True)
    patient_id = Column(Integer, ForeignKey("patient.id"), nullable=False)
    medicine_name = Column(String(100), nullable=False)
    dosage = Column(Integer, nullable=True)
    taken_at = Column(TIMESTAMP(timezone=True), nullable=False)
    unit = Column(SAEnum(MedicationUnitEnum, name="medication_unit"), nullable=True)
    note = Column(Text, nullable=True)
    created_at = Column(TIMESTAMP(timezone=True), nullable=False, default=lambda: datetime.now(timezone.utc))
    updated_at = Column(TIMESTAMP(timezone=True), nullable=True)
    deleted_at = Column(TIMESTAMP(timezone=True), nullable=True)


class HrvBookmark(Base):
    __tablename__ = "hrv_bookmark"

    id = Column(Integer, primary_key=True, autoincrement=True)
    doctor_id = Column(Integer, ForeignKey("doctor.id"), nullable=False)
    session_id = Column(Integer, ForeignKey("session.id"), nullable=False)
    start_at = Column(TIMESTAMP(timezone=True), nullable=True)
    end_at = Column(TIMESTAMP(timezone=True), nullable=True)
    note = Column(String(1000), nullable=True)
    created_at = Column(TIMESTAMP(timezone=True), nullable=False, default=lambda: datetime.now(timezone.utc))


class EmergencyContact(Base):
    __tablename__ = "emergency_contact"

    id = Column(Integer, primary_key=True, autoincrement=True)
    patient_id = Column(Integer, ForeignKey("patient.id"), nullable=False)
    phone_number = Column(String(20), nullable=True)
    relationship = Column(String(50), nullable=True)
    contact_name = Column(String(100), nullable=True)
    created_at = Column(TIMESTAMP(timezone=True), nullable=False, default=lambda: datetime.now(timezone.utc))
