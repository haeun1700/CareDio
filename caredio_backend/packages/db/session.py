from sqlalchemy import create_engine
from sqlalchemy.orm import declarative_base, sessionmaker

from ..core.config import settings

_POSTGRES_ENGINE_KWARGS = {
    "client_encoding": "utf8",
}

# APP_DB
engine = create_engine(
    settings.DATABASE_URL,
    pool_size=20,
    max_overflow=20,
    **_POSTGRES_ENGINE_KWARGS,
)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
Base = declarative_base()

# AUDIT_DB
audit_engine = create_engine(
    settings.AUDIT_URL,
    pool_size=10,
    max_overflow=10,
    **_POSTGRES_ENGINE_KWARGS,
)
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
