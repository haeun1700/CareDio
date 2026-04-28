from fastapi import APIRouter, Depends
from packages.core.dependencies import (
    get_current_user,
    require_doctor,
    require_patient
)

router = APIRouter(prefix="/auth", tags=["auth"])


@router.get("/me")
async def get_me(user: dict = Depends(get_current_user)):
    """
    토큰 유효성 확인용 — doctor/patient 모두 접근 가능
    JWT에서 파싱한 사용자 정보 반환
    """
    return {
        "sub_id": user["sub_id"],
        "username": user["username"],
        "email": user["email"],
        "roles": user["roles"]
    }


@router.get("/doctor-only")
async def doctor_only(user: dict = Depends(require_doctor)):
    """
    doctor role만 접근 가능
    patient 토큰으로 호출하면 403 반환 확인용
    """
    return {
        "message": f"Hello Doctor {user['username']}",
        "sub_id": user["sub_id"]
    }


@router.get("/patient-only")
async def patient_only(user: dict = Depends(require_patient)):
    """
    patient role만 접근 가능
    doctor 토큰으로 호출하면 403 반환 확인용
    """
    return {
        "message": f"Hello Patient {user['username']}",
        "sub_id": user["sub_id"]
    }