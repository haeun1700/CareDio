import uuid
from collections.abc import Callable
from datetime import datetime, timezone
from typing import Any

import structlog
from fastapi import Depends, HTTPException, Request, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from packages.core.audit_log import insert_audit_log
from packages.core.auth_user import AuthUser
from packages.core.log_helper import get_today_log_filename
from packages.core.security import claims_to_auth_user, verify_token

log = structlog.get_logger("auth")

# Bearer 토큰 추출
bearer_scheme = HTTPBearer(auto_error=False)
# auto_error = False 에러 응답을 통일하려고 / FastAPI 자체 에러를 막음


# 인증 실패 응답 생성
def _auth_exception(code: str, message: str) -> HTTPException:
    return HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail={"code": code, "message": message},
        headers={"WWW-Authenticate": "Bearer"},
    )


def _record_auth_failure(
    request: Request,
    reason: str,
    keycloak_id: str | None = None,
    **extra: Any,
) -> None:
    """
    인증/권한 실패 시 파일 로그(structlog) + audit DB 양쪽에 기록.

    - @access_log 데코레이터는 엔드포인트 함수 본체가 실행돼야 동작하지만,
      인증 실패는 Depends 단계에서 막혀서 데코레이터까지 도달하지 않음.
    - 명세상 "비정상 시도도 audit DB 기록" 요구 충족을 위해 직접 호출.
    """
    now = datetime.now(timezone.utc)
    log.warning("auth_failed", reason=reason, path=request.url.path, **extra)
    insert_audit_log(
        keycloak_id=keycloak_id,                # None이면 audit_log.py에서 ANONYMOUS로 치환
        task_id=str(uuid.uuid4()),
        task_name="AUTH_CHECK",
        action=f"AUTH_FAILED_{reason}",
        content={
            "reason": reason,
            "path": request.url.path,
            "method": request.method,
            **extra,
        },
        access_log_path=get_today_log_filename(),
        created_at=now,
        completed_at=now,
    )


# 현재 사용자 가져오기
async def get_current_user(
    request: Request,
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
) -> AuthUser:
    authorization = request.headers.get("Authorization")
    if not authorization:
        _record_auth_failure(request, "AUTHORIZATION_HEADER_MISSING")
        raise _auth_exception("AUTHORIZATION_HEADER_MISSING", "Authorization header is required")

    scheme = authorization.split(" ", 1)[0]
    if scheme.lower() != "bearer":
        _record_auth_failure(request, "INVALID_AUTH_SCHEME", scheme=scheme)
        raise _auth_exception("INVALID_AUTH_SCHEME", "Authorization scheme must be Bearer")

    if credentials is None or not credentials.credentials:
        _record_auth_failure(request, "INVALID_TOKEN")
        raise _auth_exception("INVALID_TOKEN", "Bearer token is required")

    # security.py에서 던지는 모든 토큰 검증 실패(만료/위조/audience/issuer 등)와
    # claims_to_auth_user의 INVALID_TOKEN_CLAIMS도 여기서 audit DB로 기록.
    try:
        claims = await verify_token(credentials.credentials)
        return claims_to_auth_user(claims)
    except HTTPException as ex:
        reason = (
            ex.detail.get("code")
            if isinstance(ex.detail, dict)
            else "TOKEN_VERIFICATION_FAILED"
        )
        _record_auth_failure(request, reason)
        raise


# role 검사
def require_role(required_role: str) -> Callable[..., Any]:
    async def role_dependency(
        request: Request,
        current_user: AuthUser = Depends(get_current_user),
    ) -> AuthUser:
        if required_role not in current_user.roles:
            _record_auth_failure(
                request,
                "INSUFFICIENT_ROLE",
                keycloak_id=current_user.sub,
                required_role=required_role,
                user_roles=current_user.roles,
            )
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail={
                    "code": "INSUFFICIENT_ROLE",
                    "message": f"{required_role} role is required",
                },
            )
        return current_user

    return role_dependency


async def require_doctor(current_user: AuthUser = Depends(require_role("doctor"))) -> AuthUser:
    return current_user


async def require_patient(current_user: AuthUser = Depends(require_role("patient"))) -> AuthUser:
    return current_user
