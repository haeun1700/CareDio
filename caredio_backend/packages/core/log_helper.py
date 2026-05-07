# packages/core/log_helper.py

import inspect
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


# ── FastAPI 엔드포인트용 ────────────────────────────────────────

def access_log(task_name: str, action_success: str | None = None, action_failure: str | None = None):
    _action_success = action_success or f"{task_name}.success"
    _action_failure = action_failure or f"{task_name}.failed"

    def decorator(func: Callable) -> Callable:

        if asyncio.iscoroutinefunction(func):
            @functools.wraps(func)
            async def async_wrapper(*args, **kwargs) -> Any:
                from packages.core.audit_log import insert_audit_log

                input_data = _extract_input(kwargs)
                keycloak_id = _extract_keycloak_id(kwargs)
                session_id = _to_int(kwargs.get("session_id") or input_data.get("session_id"))
                task_id = str(kwargs.get("task_id") or input_data.get("task_id") or uuid.uuid4())
                start_time = time.perf_counter()
                created_at = datetime.now(timezone.utc)

                try:
                    result = await func(*args, **kwargs)
                    _log_success(
                        _action_success, task_name, result, input_data,
                        keycloak_id, session_id, task_id,
                        start_time, created_at, insert_audit_log,
                    )
                    return result

                except Exception as ex:
                    _log_failure(
                        _action_failure, task_name, ex, input_data,
                        keycloak_id, session_id, task_id,
                        start_time, created_at, insert_audit_log,
                    )
                    raise

            return async_wrapper

        else:
            @functools.wraps(func)
            def sync_wrapper(*args, **kwargs) -> Any:
                from packages.core.audit_log import insert_audit_log

                input_data = _extract_input(kwargs)
                keycloak_id = _extract_keycloak_id(kwargs)
                session_id = _to_int(kwargs.get("session_id") or input_data.get("session_id"))
                task_id = str(kwargs.get("task_id") or input_data.get("task_id") or uuid.uuid4())
                start_time = time.perf_counter()
                created_at = datetime.now(timezone.utc)

                try:
                    result = func(*args, **kwargs)
                    _log_success(
                        _action_success, task_name, result, input_data,
                        keycloak_id, session_id, task_id,
                        start_time, created_at, insert_audit_log,
                    )
                    return result

                except Exception as ex:
                    _log_failure(
                        _action_failure, task_name, ex, input_data,
                        keycloak_id, session_id, task_id,
                        start_time, created_at, insert_audit_log,
                    )
                    raise

            return sync_wrapper

    return decorator


# ── Celery 워커용 ──────────────────────────────────────────────

def task_audit_log(task_name: str, action_success: str | None = None, action_failure: str | None = None):
    """Celery 태스크 audit 데코레이터 — 태스크 1회 실행당 Audit DB 1행 기록.

    action_success/failure를 생략하면 "{task_name}.success / .failed"로 자동 설정.
    Retry 예외는 실패로 기록하지 않고 그대로 재전파.
    bind=True 태스크의 self 파라미터는 자동으로 제외.
    """
    _action_success = action_success or f"{task_name}.success"
    _action_failure = action_failure or f"{task_name}.failed"
    def decorator(func: Callable) -> Callable:
        @functools.wraps(func)
        def wrapper(*args, **kwargs) -> Any:
            from packages.core.audit_log import insert_audit_log

            task_id = str(uuid.uuid4())
            start_time = time.perf_counter()
            created_at = datetime.now(timezone.utc)

            named = _extract_task_input(func, args, kwargs)
            session_id = _to_int(named.get("session_id"))

            try:
                result = func(*args, **kwargs)
                elapsed_ms = round((time.perf_counter() - start_time) * 1000, 2)

                log.info(
                    _action_success,
                    task_name=task_name,
                    task_id=task_id,
                    service_name="celery-worker",
                    time_diff_ms=elapsed_ms,
                    **named,
                )
                insert_audit_log(
                    keycloak_id=None,
                    task_id=task_id,
                    session_id=session_id,
                    task_name=task_name,
                    action=_action_success,
                    content={**named, "time_diff_ms": elapsed_ms},
                    access_log_path=get_today_log_filename(),
                    created_at=created_at,
                    completed_at=datetime.now(timezone.utc),
                    service_name="celery-worker",
                )
                return result

            except Exception as ex:
                # Celery Retry는 실패가 아님 — 로그 없이 재전파
                try:
                    from celery.exceptions import Retry
                    if isinstance(ex, Retry):
                        raise
                except ImportError:
                    pass

                elapsed_ms = round((time.perf_counter() - start_time) * 1000, 2)

                log.exception(
                    _action_failure,
                    task_name=task_name,
                    task_id=task_id,
                    service_name="celery-worker",
                    time_diff_ms=elapsed_ms,
                    error=str(ex),
                    **named,
                )
                insert_audit_log(
                    keycloak_id=None,
                    task_id=task_id,
                    session_id=session_id,
                    task_name=task_name,
                    action=_action_failure,
                    content={**named, "exception": str(ex), "time_diff_ms": elapsed_ms},
                    access_log_path=get_today_log_filename(),
                    created_at=created_at,
                    completed_at=datetime.now(timezone.utc),
                    service_name="celery-worker",
                )
                raise

        return wrapper
    return decorator


# ──────────────────────────────────────────────────────────────
# 내부 헬퍼
# ──────────────────────────────────────────────────────────────

def _extract_input(kwargs: dict) -> dict:
    return {
        k: v.model_dump() if hasattr(v, "model_dump") else str(v)
        for k, v in kwargs.items()
        if k not in ("db", "current_user")
    }


def _extract_keycloak_id(kwargs: dict) -> str | None:
    current_user = kwargs.get("current_user")
    return getattr(current_user, "sub", None)


def _extract_task_input(func: Callable, args: tuple, kwargs: dict) -> dict:
    """Celery 태스크의 positional args를 파라미터명에 매핑. bind=True의 self는 제외."""
    params = list(inspect.signature(func).parameters.keys())
    has_self = bool(params) and params[0] == "self"

    named_params = params[1:] if has_self else params
    actual_args = args[1:] if has_self else args

    result = {
        name: str(actual_args[i])
        for i, name in enumerate(named_params)
        if i < len(actual_args)
    }
    result.update({k: str(v) for k, v in kwargs.items()})
    return result


def _to_int(value) -> int | None:
    try:
        return int(value) if value is not None else None
    except (ValueError, TypeError):
        return None


def _log_success(
    action, task_name, result, input_data,
    keycloak_id, session_id, task_id,
    start_time, created_at, insert_audit_log,
):
    elapsed_ms = round((time.perf_counter() - start_time) * 1000, 2)
    completed_at = datetime.now(timezone.utc)

    output_data = (
        result.model_dump() if hasattr(result, "model_dump") else str(result)
    )

    # access log 파일 — 입출력 전체 기록 (디버깅용)
    log.info(
        action,
        task_name=task_name,
        service_name="fastapi-server",
        keycloak_id=keycloak_id,
        session_id=session_id,
        task_id=task_id,
        input=input_data,
        output=output_data,
        time_diff_ms=elapsed_ms,
    )

    # audit DB — flat content, 핵심 입력값 + 처리 시간만 기록
    insert_audit_log(
        keycloak_id=keycloak_id,
        task_id=task_id,
        session_id=session_id,
        task_name=task_name,
        action=action,
        content={
            **input_data,
            "time_diff_ms": elapsed_ms,
        },
        access_log_path=get_today_log_filename(),
        created_at=created_at,
        completed_at=completed_at,
        service_name="fastapi-server",
    )


def _log_failure(
    action, task_name, ex, input_data,
    keycloak_id, session_id, task_id,
    start_time, created_at, insert_audit_log,
):
    elapsed_ms = round((time.perf_counter() - start_time) * 1000, 2)
    completed_at = datetime.now(timezone.utc)

    # access log 파일 — 스택트레이스 포함
    log.exception(
        action,
        task_name=task_name,
        service_name="fastapi-server",
        keycloak_id=keycloak_id,
        session_id=session_id,
        task_id=task_id,
        input=input_data,
        error=str(ex),
        time_diff_ms=elapsed_ms,
    )

    # audit DB — flat content
    insert_audit_log(
        keycloak_id=keycloak_id,
        task_id=task_id,
        session_id=session_id,
        task_name=task_name,
        action=action,
        content={
            **input_data,
            "exception": str(ex),
            "time_diff_ms": elapsed_ms,
        },
        access_log_path=get_today_log_filename(),
        created_at=created_at,
        completed_at=completed_at,
    )
