import logging
from typing import Any

import jwt
from fastapi import HTTPException, status
from jwt import PyJWKClient
from jwt.exceptions import (
    ExpiredSignatureError,
    InvalidAudienceError,
    InvalidIssuerError,
    InvalidTokenError,
    PyJWKClientError,
)

from packages.core.auth_user import AuthUser
from packages.core.config import settings

logger = logging.getLogger(__name__)

_jwk_client: PyJWKClient | None = None


def _auth_exception(code: str, message: str) -> HTTPException:
    return HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail={"code": code, "message": message},
        headers={"WWW-Authenticate": "Bearer"},
    )

# Keycloak JWKS URL로 공개키 가져오기
def _get_jwk_client() -> PyJWKClient:
    global _jwk_client
    if _jwk_client is None:
        _jwk_client = PyJWKClient(settings.KEYCLOAK_JWKS_URL)
    return _jwk_client

# 허용 client 확인
def _allowed_client_ids() -> set[str]:
    return {
        client_id
        for client_id in (
            settings.KEYCLOAK_WINDOWS_CLIENT_ID,
            settings.KEYCLOAK_ANDROID_CLIENT_ID,
        )
        if client_id
    }

# azp(authorized party) 검증
def _validate_authorized_party(payload: dict[str, Any]) -> None:
    allowed_clients = _allowed_client_ids()
    if not allowed_clients:
        return

    client_id = payload.get("azp")
    if client_id not in allowed_clients:
        raise _auth_exception(
            "INVALID_CLIENT",
            "Token authorized party is not allowed",
        )

# 실제 JWT 검증
async def verify_token(token: str) -> dict[str, Any]:
    try:
        signing_key = _get_jwk_client().get_signing_key_from_jwt(token)
        payload = jwt.decode(
            token,
            signing_key.key,
            algorithms=["RS256"],
            issuer=settings.KEYCLOAK_ISSUER_URL,
            audience=settings.KEYCLOAK_AUDIENCE,
        )
        _validate_authorized_party(payload)
        return payload
    except ExpiredSignatureError:
        raise _auth_exception("TOKEN_EXPIRED", "Token has expired")
    except InvalidIssuerError:
        raise _auth_exception("INVALID_ISSUER", "Token issuer is invalid")
    except InvalidAudienceError:
        raise _auth_exception("INVALID_AUDIENCE", "Token audience is invalid")
    except PyJWKClientError:
        raise _auth_exception("TOKEN_VERIFICATION_FAILED", "Token signing key verification failed")
    except InvalidTokenError:
        raise _auth_exception("INVALID_TOKEN", "Token is invalid")

    except HTTPException:
        raise
    except Exception:
        logger.exception("token_verification_failed")
        raise _auth_exception("TOKEN_VERIFICATION_FAILED", "Token verification failed")

# claims를 AuthUser로 변환
def claims_to_auth_user(claims: dict[str, Any]) -> AuthUser:
    subject = claims.get("sub")
    if not subject:
        raise _auth_exception("INVALID_TOKEN_CLAIMS", "Token subject is missing")
    
    realm_access = claims.get("realm_access") or {}
    roles = realm_access.get("roles") or []
    if not isinstance(roles, list):
        roles = []

    return AuthUser(
        sub=subject,
        username=claims.get("preferred_username"),
        email=claims.get("email"),
        roles=roles,
        client_id=claims.get("azp"),
        raw_claims=claims,
    )
