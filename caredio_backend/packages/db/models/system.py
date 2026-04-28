from datetime import datetime, timezone
from sqlalchemy import Column, Integer, String, Text, Boolean, ForeignKey
from sqlalchemy.dialects.postgresql import JSONB, TIMESTAMP

from ..session import Base


class EnumCodeGroup(Base):
    __tablename__ = "enum_code_group"

    group_code = Column(String(50),  primary_key=True)
    group_name = Column(String(100), nullable=False)
    is_use     = Column(Boolean,     nullable=False, default=True)


class EnumCodeDetail(Base):
    __tablename__ = "enum_code_detail"

    group_code        = Column(String(50),  ForeignKey("enum_code_group.group_code"), primary_key=True)
    group_code_detail = Column(String(50),  primary_key=True)
    code_name         = Column(String(100), nullable=False)


class Config(Base):
    __tablename__ = "config"

    id = Column(Integer, primary_key=True, autoincrement=True)
    model_id = Column(Integer, ForeignKey("model.id"), nullable=False)
    redis_signals_max_count = Column(Integer, nullable=True)
    redis_features_max_count = Column(Integer, nullable=True)
    window_duration = Column(Integer, nullable=True)
    soft_time_limit_sec = Column(Integer, nullable=False)
    created_at = Column(TIMESTAMP(timezone=True), nullable=True)


class Audit(Base):
    __tablename__ = "audit"

    id = Column(Integer, primary_key=True, autoincrement=True)
    keycloak_id = Column(Text, nullable=False)
    task_id = Column(Text, nullable=False)
    session_id = Column(Integer, ForeignKey("session.id"), nullable=True)
    task_name = Column(Text, nullable=False)
    content = Column(JSONB, nullable=True)
    access_log_path = Column(Text, nullable=True)
    created_at = Column(TIMESTAMP(timezone=True), nullable=False, default=lambda: datetime.now(timezone.utc))
    completed_at = Column(TIMESTAMP(timezone=True), nullable=True)
    action = Column(Text, nullable=False)
    service_name = Column(Text, nullable=False)
