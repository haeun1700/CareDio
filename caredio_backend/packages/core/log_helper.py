# packages/core/log_helper.py

import time
import uuid
import functools
import asyncio
import structlog
from datetime import datetime, timezone
from typing import Callable, Any

log = structlog.get_logger()


def get_today_log_filename() -> str:
    today = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    return f"access-{today}.log"


def access_log(action_success: str, action_failure: str, task_name: str):
    def decorator(func: Callable) -> Callable:

        # 함수가 async인지 확인
        if asyncio.iscoroutinefunction(func):
            # ─── async 함수용 wrapper ─────────────────────
            @functools.wraps(func)
            async def async_wrapper(*args, **kwargs) -> Any:
                from packages.core.audit_log import insert_audit_log

                input_data = _extract_input(kwargs)
                keycloak_id = _extract_keycloak_id(kwargs)
                session_id = kwargs.get("session_id") or input_data.get("session_id")
                task_id = str(kwargs.get("task_id") or input_data.get("task_id") or uuid.uuid4())
                start_time = time.perf_counter()
                created_at = datetime.now(timezone.utc)

                try:
                    result = await func(*args, **kwargs)
                    _log_success(
                        action_success, task_name, result, input_data,
                        keycloak_id, session_id, task_id,
                        start_time, created_at, insert_audit_log,
                    )
                    return result

                except Exception as ex:
                    _log_failure(
                        action_failure, task_name, ex, input_data,
                        keycloak_id, session_id, task_id,
                        start_time, created_at, insert_audit_log,
                    )
                    raise

            return async_wrapper

        else:
            # ─── 동기 함수용 wrapper ──────────────────────
            @functools.wraps(func)
            def sync_wrapper(*args, **kwargs) -> Any:
                from packages.core.audit_log import insert_audit_log

                input_data = _extract_input(kwargs)
                keycloak_id = _extract_keycloak_id(kwargs)
                session_id = kwargs.get("session_id") or input_data.get("session_id")
                task_id = str(kwargs.get("task_id") or input_data.get("task_id") or uuid.uuid4())
                start_time = time.perf_counter()
                created_at = datetime.now(timezone.utc)

                try:
                    result = func(*args, **kwargs)
                    _log_success(
                        action_success, task_name, result, input_data,
                        keycloak_id, session_id, task_id,
                        start_time, created_at, insert_audit_log,
                    )
                    return result

                except Exception as ex:
                    _log_failure(
                        action_failure, task_name, ex, input_data,
                        keycloak_id, session_id, task_id,
                        start_time, created_at, insert_audit_log,
                    )
                    raise

            return sync_wrapper

    return decorator


# ──────────────────────────────────────────────────────────────
# 헬퍼 함수들
# ──────────────────────────────────────────────────────────────

def _extract_input(kwargs: dict) -> dict:
    """엔드포인트 파라미터 중 db, current_user 제외하고 직렬화"""
    return {
        k: v.model_dump() if hasattr(v, "model_dump") else str(v)
        for k, v in kwargs.items()
        if k not in ("db", "current_user")
    }


def _extract_keycloak_id(kwargs: dict) -> str | None:
    """current_user에서 keycloak_id(sub) 추출"""
    current_user = kwargs.get("current_user")
    return getattr(current_user, "sub", None)


def _log_success(
    action, task_name, result, input_data,
    keycloak_id, session_id, task_id,
    start_time, created_at, insert_audit_log,
):
    """성공 시 access log + audit DB 기록"""
    elapsed_ms = round((time.perf_counter() - start_time) * 1000, 2)
    completed_at = datetime.now(timezone.utc)

    output_data = (
        result.model_dump() if hasattr(result, "model_dump") else str(result)
    )

    # ── access log 파일 기록 ──────────────────────────
    log.info(
        action,
        task_name=task_name,
        service_name="fastapi-server",
        keycloak_id=keycloak_id,
        session_id=session_id,
        task_id=task_id,
        input=input_data,
        output=output_data,
        time_diff=elapsed_ms,
    )

    # ── audit DB INSERT ─────────────────────────────
    insert_audit_log(
        keycloak_id=keycloak_id,
        task_id=task_id,
        session_id=session_id,
        task_name=task_name,
        action=action,
        content={
            "input": input_data,
            "output": output_data,
            "time_diff": elapsed_ms,
        },
        access_log_path=get_today_log_filename(),
        created_at=created_at,
        completed_at=completed_at,
    )


def _log_failure(
    action, task_name, ex, input_data,
    keycloak_id, session_id, task_id,
    start_time, created_at, insert_audit_log,
):
    """실패 시 access log + audit DB 기록"""
    elapsed_ms = round((time.perf_counter() - start_time) * 1000, 2)
    completed_at = datetime.now(timezone.utc)

    # ── access log 파일 기록 (스택트레이스 포함) ─────
    log.exception(
        action,
        task_name=task_name,
        service_name="fastapi-server",
        keycloak_id=keycloak_id,
        session_id=session_id,
        task_id=task_id,
        input=input_data,
        error=str(ex),
        time_diff=elapsed_ms,
    )

    # ── audit DB INSERT ─────────────────────────────
    insert_audit_log(
        keycloak_id=keycloak_id,
        task_id=task_id,
        session_id=session_id,
        task_name=task_name,
        action=action,
        content={
            "input": input_data,
            "exception": str(ex),
            "time_diff": elapsed_ms,
        },
        access_log_path=get_today_log_filename(),
        created_at=created_at,
        completed_at=completed_at,
    )