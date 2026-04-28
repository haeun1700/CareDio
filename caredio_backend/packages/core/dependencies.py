from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from packages.core.security import verify_token

bearer_scheme = HTTPBearer()

async def get_current_user(
    credentials: HTTPAuthorizationCredentials = Depends(bearer_scheme)
) -> dict:
    payload = await verify_token(credentials.credentials)
    realm_roles = payload.get("realm_access", {}).get("roles", [])
    return {
        "sub_id": payload.get("sub"),
        "username": payload.get("preferred_username"),
        "email": payload.get("email"),
        "roles": realm_roles,
    }

async def require_doctor(user: dict = Depends(get_current_user)) -> dict:
    if "doctor" not in user["roles"]:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Doctor role required")
    return user

async def require_patient(user: dict = Depends(get_current_user)) -> dict:
    if "patient" not in user["roles"]:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Patient role required")
    return user