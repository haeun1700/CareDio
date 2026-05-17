from datetime import datetime, timezone
from typing import Any
from uuid import uuid4

import structlog
from sqlalchemy import desc
from sqlalchemy.orm.attributes import flag_modified

from packages.db.session import AuditSessionLocal
from packages.db.models.system import Audit
from packages.core.audit.constants import AuditResult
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


def update_audit_content_celery(
    *,
    task_key: str,
    celery_content: dict[str, Any],
    content_updates: dict[str, Any] | None = None,
    request_id: str | None = None,
    parent_task_id: str | None = None,
    session_id: int | None = None,
    task_name: str = "session.finish",
    result: str | None = None,
) -> bool:
    """Merge Celery status into an existing FastAPI-owned audit row.

    This helper intentionally does not create a fallback audit row. The audit
    schema records one row per HTTP request, and Celery workers only enrich that
    parent row when request correlation is available.
    """
    if result is not None and result not in {AuditResult.SUCCESS, AuditResult.FAILED}:
        raise ValueError("audit result must be 'success' or 'failed'")

    audit_db = AuditSessionLocal()
    try:
        audit = _find_parent_audit(
            audit_db,
            request_id=request_id,
            parent_task_id=parent_task_id,
            session_id=session_id,
            task_name=task_name,
        )
        if audit is None:
            log.warning(
                "audit_celery_update_skipped",
                reason="parent_audit_not_found",
                request_id=request_id,
                parent_task_id=parent_task_id,
                session_id=session_id,
                task_name=task_name,
                celery_task_key=task_key,
            )
            return False

        content = dict(audit.content or {})
        celery = dict(content.get("celery") or {})
        task_content = dict(celery.get(task_key) or {})
        task_content.update(celery_content)
        celery[task_key] = task_content
        content["celery"] = celery
        if content_updates:
            content.update(content_updates)

        audit.content = content
        flag_modified(audit, "content")
        if result is not None:
            audit.result = result

        audit_db.commit()
        return True

    except Exception as ex:
        audit_db.rollback()
        log.exception(
            "audit_celery_update_failed",
            error_type=ex.__class__.__name__,
            error_message=str(ex),
            request_id=request_id,
            parent_task_id=parent_task_id,
            session_id=session_id,
            task_name=task_name,
            celery_task_key=task_key,
        )
        return False
    finally:
        audit_db.close()


def update_audit_celery_status(
    *,
    task_key: str,
    status: str,
    celery_task_id: str | None,
    request_id: str | None = None,
    parent_task_id: str | None = None,
    session_id: int | None = None,
    task_name: str = "session.finish",
    result: str | None = None,
    content_updates: dict[str, Any] | None = None,
    **fields: Any,
) -> bool:
    celery_content = {
        "status": status,
        "task_id": celery_task_id,
        "parent_task_id": parent_task_id,
        "request_id": request_id,
        **fields,
    }
    return update_audit_content_celery(
        task_key=task_key,
        celery_content=celery_content,
        request_id=request_id,
        parent_task_id=parent_task_id,
        session_id=session_id,
        task_name=task_name,
        result=result,
        content_updates=content_updates,
    )


def record_celery_task_failure(
    *,
    session_id: int | str | None,
    task_name: str,
    exception: dict[str, Any],
    task_input: dict[str, Any] | None = None,
    celery_task_id: str | None = None,
) -> bool:
    if session_id is None:
        return False

    try:
        parsed_session_id = int(session_id)
    except (TypeError, ValueError):
        return False

    now = datetime.now(timezone.utc)
    audit_db = AuditSessionLocal()
    try:
        audit = (
            audit_db.query(Audit)
            .filter(Audit.session_id == parsed_session_id, Audit.task_name == "session.pipeline")
            .order_by(desc(Audit.created_at))
            .first()
        )

        failure = {
            "task_name": task_name,
            "task_id": celery_task_id,
            "input": task_input or {},
            "exception": exception,
            "failed_at": now.isoformat(),
        }

        if audit is None:
            audit = Audit(
                keycloak_id=None,
                task_id=str(uuid4()),
                request_id=None,
                session_id=parsed_session_id,
                task_name="session.pipeline",
                service_name="celery-worker",
                result=AuditResult.FAILED,
                content={
                    "pipeline_status": "failed",
                    "pipeline_result": "failed",
                    "exception": exception,
                    "failed_task": task_name,
                    "celery_failures": [failure],
                },
                access_log_path=None,
                created_at=now,
                completed_at=now,
            )
            audit_db.add(audit)
        else:
            content = dict(audit.content or {})
            failures = list(content.get("celery_failures") or [])
            failures.append(failure)
            content["celery_failures"] = failures[-20:]
            content["pipeline_status"] = "failed"
            content["pipeline_result"] = "failed"
            content["exception"] = exception
            content["failed_task"] = task_name
            audit.content = content
            audit.result = AuditResult.FAILED
            audit.completed_at = now
            flag_modified(audit, "content")

        audit_db.commit()
        return True
    except Exception as ex:
        audit_db.rollback()
        log.exception(
            "audit_celery_failure_record_failed",
            error_type=ex.__class__.__name__,
            error_message=str(ex),
            session_id=parsed_session_id,
            task_name=task_name,
        )
        return False
    finally:
        audit_db.close()


def _find_parent_audit(
    audit_db,
    *,
    request_id: str | None,
    parent_task_id: str | None,
    session_id: int | None,
    task_name: str,
) -> Audit | None:
    if request_id:
        audit = (
            audit_db.query(Audit)
            .filter(Audit.request_id == request_id)
            .order_by(desc(Audit.created_at))
            .first()
        )
        if audit is not None:
            return audit

    if parent_task_id:
        audit = (
            audit_db.query(Audit)
            .filter(Audit.task_id == parent_task_id)
            .order_by(desc(Audit.created_at))
            .first()
        )
        if audit is not None:
            return audit

    if request_id or parent_task_id:
        return None

    if session_id is not None:
        return (
            audit_db.query(Audit)
            .filter(Audit.session_id == session_id, Audit.task_name == task_name)
            .order_by(desc(Audit.created_at))
            .first()
        )

    return None
