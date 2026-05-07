from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker, declarative_base
from ..core.config import settings

# ── APP_DB ──────────────────────────────────────────────────
engine = create_engine(settings.DATABASE_URL, pool_size=20, max_overflow=20)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
Base = declarative_base()

# ── AUDIT_DB (분리된 별도 데이터베이스) ─────────────────────
# audit 테이블은 APP_DB가 아닌 AUDIT_DB에 INSERT/SELECT 됨.
# Base와 다른 declarative_base를 사용해야 metadata가 섞이지 않음.
audit_engine = create_engine(settings.AUDIT_URL, pool_size=10, max_overflow=10)
AuditSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=audit_engine)
AuditBase = declarative_base()


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def get_audit_db():
    db = AuditSessionLocal()
    try:
        yield db
    finally:
        db.close()