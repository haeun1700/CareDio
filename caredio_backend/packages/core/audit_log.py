from datetime import datetime, timezone
from typing import Any
import structlog

from packages.db.session import AuditSessionLocal
from packages.db.models.system import Audit
from packages.core.datetime_utils import ensure_aware_utc

log = structlog.get_logger()

ANONYMOUS_USER = "ANONYMOUS"  # 인증 전/실패 시점의 사용자 식별 placeholder


def insert_audit_log(
    keycloak_id: str | None,                # Keycloak 유저 UUID (인증 실패/시스템 태스크 시 None 가능)
    task_id: str,                           # 작업 아이디
    task_name: str,                         # 작업 이름
    action: str,                            # 행위
    content: dict[str, Any],                # JSONB (input/output/exception)
    access_log_path: str,                   # 연결된 access log 파일명
    created_at: datetime,                   # 요청 시작 시각
    session_id: int | None = None,          # 기록 아이디 (없을 수 있음)
    completed_at: datetime | None = None,   # 처리 완료 시각
    service_name: str = "fastapi-server",   # 서비스 이름 (worker 호출 시 "celery-worker")
) -> None:
    created_at = ensure_aware_utc(created_at, field_name="created_at")
    if completed_at is not None:
        completed_at = ensure_aware_utc(completed_at, field_name="completed_at")

    audit_db = AuditSessionLocal()
    try:
        audit = Audit(
            # DB는 NOT NULL이므로 사용자 식별 불가 시 ANONYMOUS로 채움
            keycloak_id=keycloak_id or ANONYMOUS_USER,
            task_id=task_id,
            session_id=session_id,
            task_name=task_name,
            content=content,
            access_log_path=access_log_path,
            created_at=created_at,
            completed_at=completed_at or datetime.now(timezone.utc),
            action=action,
            service_name=service_name,
        )
        audit_db.add(audit)
        audit_db.commit()
    except Exception as ex:
        audit_db.rollback()
        log.error("audit_insert_failed", error=str(ex), action=action)
    finally:
        audit_db.close()