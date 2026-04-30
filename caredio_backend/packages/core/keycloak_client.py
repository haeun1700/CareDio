import logging

# FastAPI가 Keycloak 서버에 요청을 보내는 클라이언트
from typing import Any
from urllib.parse import urlencode

import httpx
from fastapi import HTTPException, status

from packages.core.config import settings

KEYCLOAK_TIMEOUT_SECONDS = 10.0
logger = logging.getLogger(__name__)


def _endpoint(path: str) -> str:
    return f"{settings.KEYCLOAK_ISSUER_URL.rstrip('/')}/protocol/openid-connect/{path}"


def _keycloak_exception(status_code: int, code: str, message: str) -> HTTPException:
    return HTTPException(
        status_code=status_code,
        detail={"code": code, "message": message},
    )

# 로그인 URL 생성
def build_authorization_url(
    redirect_uri: str,
    code_challenge: str,
    state: str | None = None,
) -> str:
    params = {
        "response_type": "code",
        "client_id": settings.KEYCLOAK_WINDOWS_CLIENT_ID,
        "redirect_uri": redirect_uri,
        "scope": "openid email profile",
        "code_challenge": code_challenge,
        "code_challenge_method": "S256",
    }
    if state:
        params["state"] = state

    return f"{_endpoint('auth')}?{urlencode(params)}"

# authorization code를 실제 token으로 바꿈
async def exchange_authorization_code(
    code: str,
    code_verifier: str,
    redirect_uri: str,
) -> dict[str, Any]:
    return await _post_token(
        {
            "grant_type": "authorization_code",
            "client_id": settings.KEYCLOAK_WINDOWS_CLIENT_ID,
            "code": code,
            "redirect_uri": redirect_uri,
            "code_verifier": code_verifier,
        }
    )

# refresh token으로 access token 재발급
async def refresh_token(refresh_token: str) -> dict[str, Any]:
    return await _post_token(
        {
            "grant_type": "refresh_token",
            "client_id": settings.KEYCLOAK_WINDOWS_CLIENT_ID,
            "refresh_token": refresh_token,
        }
    )


async def logout_token(refresh_token: str) -> None:
    try:
        async with httpx.AsyncClient(
            timeout=KEYCLOAK_TIMEOUT_SECONDS,
            trust_env=False,
        ) as client:
            response = await client.post(
                _endpoint("logout"),
                data={
                    "client_id": settings.KEYCLOAK_WINDOWS_CLIENT_ID,
                    "refresh_token": refresh_token,
                },
                headers={"Content-Type": "application/x-www-form-urlencoded"},
            )
    except httpx.TimeoutException:
        raise _keycloak_exception(
            status.HTTP_502_BAD_GATEWAY,
            "KEYCLOAK_UNAVAILABLE",
            "Keycloak logout endpoint timed out",
        )
    except httpx.HTTPError:
        raise _keycloak_exception(
            status.HTTP_502_BAD_GATEWAY,
            "KEYCLOAK_UNAVAILABLE",
            "Keycloak logout endpoint is unavailable",
        )
    except (FileNotFoundError, OSError):
        logger.exception("keycloak_logout_client_environment_error")
        raise _keycloak_exception(
            status.HTTP_502_BAD_GATEWAY,
            "KEYCLOAK_UNAVAILABLE",
            "Keycloak logout endpoint is unavailable",
        )

    if response.is_success:
        return

    _raise_keycloak_logout_error(response)

# Keycloak token endpoint에 실제 HTTP POST 요청을 보내는 공통 함수
async def _post_token(data: dict[str, str]) -> dict[str, Any]:
    try:
        async with httpx.AsyncClient(
            timeout=KEYCLOAK_TIMEOUT_SECONDS,
            trust_env=False,
        ) as client:
            response = await client.post(
                _endpoint("token"),
                data=data,
                headers={"Content-Type": "application/x-www-form-urlencoded"},
            )
    except httpx.TimeoutException:
        raise _keycloak_exception(
            status.HTTP_502_BAD_GATEWAY,
            "KEYCLOAK_UNAVAILABLE",
            "Keycloak token endpoint timed out",
        )
    except httpx.HTTPError:
        raise _keycloak_exception(
            status.HTTP_502_BAD_GATEWAY,
            "KEYCLOAK_UNAVAILABLE",
            "Keycloak token endpoint is unavailable",
        )
    except (FileNotFoundError, OSError):
        logger.exception("keycloak_token_client_environment_error")
        raise _keycloak_exception(
            status.HTTP_502_BAD_GATEWAY,
            "KEYCLOAK_UNAVAILABLE",
            "Keycloak token endpoint is unavailable",
        )

    if response.is_success:
        return response.json()

    _raise_keycloak_error(response)

# Keycloak 원본 에러를 그대로 노출하기보다, 우리 API 에러 형식으로 감싸는 구조
def _raise_keycloak_error(response: httpx.Response) -> None:
    try:
        error_body = response.json()
    except ValueError:
        error_body = {}

    keycloak_error = error_body.get("error") or "keycloak_error"
    description = error_body.get("error_description") or "Keycloak token request failed"

    if keycloak_error == "invalid_grant":
        raise _keycloak_exception(
            status.HTTP_401_UNAUTHORIZED,
            "KEYCLOAK_INVALID_GRANT",
            description,
        )
    if keycloak_error == "invalid_client":
        raise _keycloak_exception(
            status.HTTP_401_UNAUTHORIZED,
            "KEYCLOAK_INVALID_CLIENT",
            description,
        )
    if 400 <= response.status_code < 500:
        raise _keycloak_exception(
            status.HTTP_400_BAD_REQUEST,
            "KEYCLOAK_BAD_REQUEST",
            description,
        )

    raise _keycloak_exception(
        status.HTTP_502_BAD_GATEWAY,
        "KEYCLOAK_UPSTREAM_ERROR",
        description,
    )


def _raise_keycloak_logout_error(response: httpx.Response) -> None:
    try:
        error_body = response.json()
    except ValueError:
        error_body = {}

    keycloak_error = error_body.get("error") or "keycloak_error"
    description = error_body.get("error_description") or "Keycloak logout request failed"

    if keycloak_error in {"invalid_grant", "invalid_token"} or response.status_code in {400, 401}:
        raise _keycloak_exception(
            status.HTTP_401_UNAUTHORIZED,
            "KEYCLOAK_INVALID_REFRESH_TOKEN",
            description,
        )
    if 400 <= response.status_code < 500:
        raise _keycloak_exception(
            status.HTTP_401_UNAUTHORIZED,
            "KEYCLOAK_INVALID_REFRESH_TOKEN",
            description,
        )

    raise _keycloak_exception(
        status.HTTP_502_BAD_GATEWAY,
        "KEYCLOAK_UPSTREAM_ERROR",
        description,
    )
