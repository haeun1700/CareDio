from datetime import datetime, timezone
from typing import Any
import structlog

from packages.db.session import SessionLocal 
from packages.db.models.system import Audit

log = structlog.get_logger()

def insert_audit_log(
    keycloak_id: str,                       # Keycloak 유저 UUID
    task_id: str,                           # 작업 아이디
    task_name: str,                         # 작업 이름
    action: str,                            # 행위
    content: dict[str, Any],                # JSONB (input/output/exception)
    access_log_path: str,                   # 연결된 access log 파일명
    created_at: datetime,                   # 요청 시작 시각
    session_id: int | None = None,          # 기록 아이디 (없을 수 있음)
    completed_at: datetime | None = None,   # 처리 완료 시각
) -> None:
    audit_db = SessionLocal()
    try:
        audit = Audit(
            keycloak_id=keycloak_id,
            task_id=task_id,
            session_id=session_id,
            task_name=task_name,
            content=content,
            access_log_path=access_log_path,
            created_at=created_at,
            completed_at=completed_at or datetime.now(timezone.utc),
            action=action,
            service_name="fastapi-server",
        )
        audit_db.add(audit)
        audit_db.commit()
    except Exception as ex:
        audit_db.rollback()
        log.error("audit_insert_failed", error=str(ex), action=action)
    finally:
        audit_db.close()