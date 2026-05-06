from datetime import datetime, timezone
from sqlalchemy import Column, Integer, String, Boolean, ForeignKey
from sqlalchemy.dialects.postgresql import JSONB, TIMESTAMP

from ..session import Base, AuditBase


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


# ── AUDIT_DB 전용 모델 ───────────────────────────────────────
# 별도 DB(audit_db)에 위치하므로 AuditBase 사용.
# session_id는 APP_DB의 session.id를 참조하지만 cross-DB FK는 PostgreSQL에서
# 지원되지 않으므로 일반 Integer 컬럼으로 둠 (참조 무결성은 애플리케이션이 보장).
class Audit(AuditBase):
    __tablename__ = "audit"

    id = Column(Integer, primary_key=True, autoincrement=True)
    # 인증 실패 등 사용자 식별이 불가한 경우는 코드 레벨에서 "ANONYMOUS"로 채움.
    keycloak_id     = Column(String(50),  nullable=False)   # UUID(36) + 여유
    task_id         = Column(String(50),  nullable=False)   # UUID(36)
    session_id      = Column(Integer,     nullable=True)
    task_name       = Column(String(50),  nullable=False)   # SESSION_START 등
    content         = Column(JSONB,       nullable=True)    # input/output/exception
    access_log_path = Column(String(255), nullable=True)    # access-YYYY-MM-DD.log
    created_at      = Column(TIMESTAMP(timezone=True), nullable=False, default=lambda: datetime.now(timezone.utc))
    completed_at    = Column(TIMESTAMP(timezone=True), nullable=True)
    action          = Column(String(100), nullable=False)   # SESSION_START_SUCCESS 등
    service_name    = Column(String(100), nullable=False)
