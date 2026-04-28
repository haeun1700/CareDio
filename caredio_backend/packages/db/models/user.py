import enum
from datetime import datetime, timezone
from sqlalchemy import Column, Integer, String, Date, ForeignKey
from sqlalchemy import Enum as SAEnum
from sqlalchemy.dialects.postgresql import TIMESTAMP

from ..session import Base


class GenderEnum(str, enum.Enum):
    F = "F"
    M = "M"


class Doctor(Base):
    __tablename__ = "doctor"

    id = Column(Integer, primary_key=True, autoincrement=True)
    name = Column(String(50), nullable=False)
    gender = Column(SAEnum(GenderEnum, name="gender_enum"), nullable=True)
    keycloak_id = Column(String(36), nullable=False)
    created_at = Column(TIMESTAMP(timezone=True), nullable=False, default=lambda: datetime.now(timezone.utc))
    updated_at = Column(TIMESTAMP(timezone=True), nullable=True)
    deleted_at = Column(TIMESTAMP(timezone=True), nullable=True)


class Patient(Base):
    __tablename__ = "patient"

    id = Column(Integer, primary_key=True, autoincrement=True)
    doctor_id = Column(Integer, ForeignKey("doctor.id"), nullable=True)
    name = Column(String(50), nullable=False)
    birthday = Column(Date, nullable=True)
    gender = Column(SAEnum(GenderEnum, name="gender_enum"), nullable=True)
    phone_number = Column(String(50), nullable=True)
    keycloak_id = Column(String(36), nullable=False)
    created_at = Column(TIMESTAMP(timezone=True), nullable=False, default=lambda: datetime.now(timezone.utc))
    updated_at = Column(TIMESTAMP(timezone=True), nullable=True)
    deleted_at = Column(TIMESTAMP(timezone=True), nullable=True)
