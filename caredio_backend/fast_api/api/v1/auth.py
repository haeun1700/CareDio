from fastapi import APIRouter, Depends

from fast_api.api.dependencies import get_current_user, require_role
from packages.core.auth_user import AuthUser


router = APIRouter(prefix="/auth", tags=["auth"])


@router.get("/me")
async def get_me(
    current_user: AuthUser = Depends(get_current_user),
):
    """
    현재 Bearer token을 검증하고 JWT에서 파싱한 사용자 정보를 반환한다.
    doctor/patient 모두 접근 가능하다.
    """
    return {
        "sub": current_user.sub,
        "username": current_user.username,
        "email": current_user.email,
        "roles": current_user.roles,
        "client_id": current_user.client_id,
    }


@router.get("/doctor-only")
async def doctor_only(
    current_user: AuthUser = Depends(require_role("doctor")),
):
    """
    doctor role 접근 제어 확인용 endpoint.
    doctor token은 200, patient token은 403을 기대한다.
    """
    return {
        "message": "doctor role access granted",
        "sub": current_user.sub,
        "username": current_user.username,
        "roles": current_user.roles,
        "client_id": current_user.client_id,
    }


@router.get("/patient-only")
async def patient_only(
    current_user: AuthUser = Depends(require_role("patient")),
):
    """
    patient role 접근 제어 확인용 endpoint.
    patient token은 200, doctor token은 403을 기대한다.
    """
    return {
        "message": "patient role access granted",
        "sub": current_user.sub,
        "username": current_user.username,
        "roles": current_user.roles,
        "client_id": current_user.client_id,
    }