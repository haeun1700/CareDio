from datetime import datetime, timezone
from typing import Any

import structlog

from packages.db.session import AuditSessionLocal
from packages.db.models.system import Audit
from packages.core.datetime_utils import ensure_aware_utc

log = structlog.get_logger()


def insert_audit_log(
    keycloak_id: str | None,
    task_id: str,
    task_name: str,
    result: str,
    content: dict[str, Any] | None,
    access_log_path: str | None,
    created_at: datetime,
    request_id: str | None = None,
    session_id: int | None = None,
    completed_at: datetime | None = None,
    service_name: str = "fastapi-server",
) -> None:
    """
    Audit DB에 요청/작업 1건의 최종 결과를 저장한다.

    - keycloak_id는 인증 실패 또는 시스템 작업이면 NULL 가능
    - result는 success / failed
    - content에는 input, output, exception, http_status, elapsed_ms 등을 저장
    """
    created_at = ensure_aware_utc(created_at, field_name="created_at")
    if completed_at is not None:
        completed_at = ensure_aware_utc(completed_at, field_name="completed_at")

    audit_db = AuditSessionLocal()
    try:
        audit = Audit(
            keycloak_id=keycloak_id,
            task_id=task_id,
            request_id=request_id,
            session_id=session_id,
            task_name=task_name,
            service_name=service_name,
            result=result,
            content=content,
            access_log_path=access_log_path,
            created_at=created_at,
            completed_at=completed_at or datetime.now(timezone.utc),
        )
        audit_db.add(audit)
        audit_db.commit()

    except Exception as ex:
        audit_db.rollback()
        log.error(
            "audit_insert_failed",
            error=str(ex),
            task_id=task_id,
            request_id=request_id,
            task_name=task_name,
            result=result,
        )
    finally:
        audit_db.close()