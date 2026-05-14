# fast_api/api/v1/endpoints/audit.py

from datetime import datetime
from typing import Any

from fastapi import APIRouter, Depends, Query, Request, HTTPException
from starlette import status
from sqlalchemy.orm import Session

# 인증 관련 import 삭제됨
from packages.db.session import get_audit_db
from packages.db.models.system import Audit
from packages.core.datetime_utils import ensure_aware_utc, utc_isoformat
from packages.core.audit.log_helper import access_log, access_step
from packages.core.audit.constants import AuditAction

router = APIRouter()


@router.get("")
@access_log(task_name="audit.list", action=AuditAction.AUDIT_LOG_LIST)
def get_audit_logs(
    request: Request,  # 인증이 없으므로 요청한 사람의 IP라도 로그에 남기기 위해 추가
    keycloak_id: str | None = Query(None),
    session_id: int | None = Query(None),
    task_name: str | None = Query(None),
    service_name: str | None = Query(None),
    from_dt: datetime | None = Query(None, description="created_at 시작 (ISO 8601)"),
    to_dt: datetime | None = Query(None, description="created_at 종료 (ISO 8601)"),
    skip: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=500), # 한 번에 최대 500개까지만 (서버 보호용)
    audit_db: Session = Depends(get_audit_db),
) -> dict[str, Any]:
    """
    감사 로그 전체 조회 (인증 없음 - 내부망/개발용)
    
    - 파라미터 없이 호출하면 최신순으로 50개 반환
    - skip/limit으로 페이지네이션 조절
    """
    query = audit_db.query(Audit)

    try:
        if from_dt is not None:
            from_dt = ensure_aware_utc(from_dt, field_name="from_dt")
        if to_dt is not None:
            to_dt = ensure_aware_utc(to_dt, field_name="to_dt")
    except ValueError as ex:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(ex)) from ex

    access_step("audit_log filter applied", step="filter_applied", task_name="audit.list", client_ip=request.client.host, filters={"keycloak_id": keycloak_id, "session_id": session_id, "task_name": task_name, "service_name": service_name, "from_dt": from_dt.isoformat() if from_dt else None, "to_dt": to_dt.isoformat() if to_dt else None}, skip=skip, limit=limit)

    # 검색 필터 적용
    if keycloak_id:
        query = query.filter(Audit.keycloak_id == keycloak_id)
    if session_id is not None:
        query = query.filter(Audit.session_id == session_id)
    if task_name:
        query = query.filter(Audit.task_name == task_name)
    if service_name:
        query = query.filter(Audit.service_name == service_name)
    if from_dt:
        query = query.filter(Audit.created_at >= from_dt)
    if to_dt:
        query = query.filter(Audit.created_at <= to_dt)

    total = query.count()
    rows = query.order_by(Audit.created_at.desc()).offset(skip).limit(limit).all()

    access_step("audit_log query result", step="query_result", task_name="audit.list", total=total, returned=len(rows), skip=skip, limit=limit)

    # 인증이 없으므로 current_user 대신 client IP를 로그에 기록
    return {
        "total": total,
        "skip": skip,
        "limit": limit,
        "items": [
            {
                "id": r.id,
                "keycloak_id": r.keycloak_id,
                "task_id": r.task_id,
                "request_id": r.request_id,
                "session_id": r.session_id,
                "task_name": r.task_name,
                "service_name": r.service_name,
                "result": r.result,
                "content": r.content,
                "access_log_path": r.access_log_path,
                "created_at": utc_isoformat(r.created_at),
                "completed_at": utc_isoformat(r.completed_at),
            }
            for r in rows
        ],
    }
