from collections.abc import Callable
from typing import Any

from fastapi import Depends, HTTPException, Request, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from packages.core.auth_user import AuthUser
from packages.core.security import claims_to_auth_user, verify_token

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

# 현재 사용자 가져오기
async def get_current_user(
    request: Request,
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
) -> AuthUser:
    authorization = request.headers.get("Authorization")
    if not authorization:
        raise _auth_exception("AUTHORIZATION_HEADER_MISSING", "Authorization header is required")

    scheme = authorization.split(" ", 1)[0]
    if scheme.lower() != "bearer":
        raise _auth_exception("INVALID_AUTH_SCHEME", "Authorization scheme must be Bearer")

    if credentials is None or not credentials.credentials:
        raise _auth_exception("INVALID_TOKEN", "Bearer token is required")

    claims = await verify_token(credentials.credentials)
    return claims_to_auth_user(claims)

# role 검사
def require_role(required_role: str) -> Callable[..., Any]:
    async def role_dependency(current_user: AuthUser = Depends(get_current_user)) -> AuthUser:
        if required_role not in current_user.roles:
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
