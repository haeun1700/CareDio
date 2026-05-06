from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from fast_api.api.dependencies import get_current_user, require_role
from packages.core.auth_user import AuthUser
from packages.core.log_helper import access_log
from packages.core.keycloak_client import (
    build_authorization_url,
    exchange_authorization_code,
    logout_token,
    refresh_token,
)
from packages.core.security import verify_token
from packages.db.models.user import Doctor, Patient
from packages.db.session import get_db
from packages.schemas.auth import (
    AuthorizeUrlResponse,
    DoctorProfile,
    LoginData,
    LoginRequest,
    LoginResponse,
    LogoutRequest,
    LogoutResponse,
    PatientProfile,
    RefreshTokenRequest,
    RefreshResponse,
    TokenData,
)

# NOTE:
# 이 라우터는 Keycloak 인증을 대체하는 자체 로그인 시스템이 아닙니다.
# Keycloak OIDC Authorization Code + PKCE 흐름을 백엔드 응답 형식,
# doctor/patient DB profile 매핑, refresh/logout 처리와 연결하는
# Backend Auth Adapter 역할을 합니다.
#
# 프론트엔드가 Keycloak Authorization Code + PKCE Flow를 직접 처리하는
# Frontend Direct 방식도 가능한 설계 대안입니다. 이 경우 /auth/login, /auth/refresh,
# /auth/logout은 선택적 연동 endpoint로 볼 수 있습니다.
#
# 단, 어떤 연동 방식을 사용하더라도 보호 API의 보안 경계는 백엔드입니다.
# 따라서 JWT 서명 검증, issuer/audience 검증, JWKS 캐싱 및 Key Rotation 대응,
# role 기반 접근 제어는 백엔드에서 유지해야 합니다.
#
# /auth/me는 서버 기준으로 현재 Bearer token을 검증하고 사용자 정보를 확인합니다.
# /auth/doctor-only, /auth/patient-only는 운영 비즈니스 API가 아니라
# doctor/patient role 접근 제어를 검증하기 위한 개발용 endpoint입니다.


router = APIRouter(prefix="/auth", tags=["auth"])


@router.get("/authorize-url", response_model=AuthorizeUrlResponse)
async def get_authorize_url(
    redirect_uri: str = Query(..., min_length=1),
    code_challenge: str = Query(..., min_length=1),
    state: str | None = Query(default=None),
):
    authorization_url = build_authorization_url(
        redirect_uri=redirect_uri,
        code_challenge=code_challenge,
        state=state,
    )
    return AuthorizeUrlResponse(authorization_url=authorization_url)


def _auth_api_error(status_code: int, message: str) -> HTTPException:
    return HTTPException(
        status_code=status_code,
        detail={"status": "error", "message": message, "data": None},
    )


def _map_keycloak_error(exc: HTTPException, *, flow: str) -> HTTPException:
    detail = exc.detail if isinstance(exc.detail, dict) else {}
    code = detail.get("code")
    message = detail.get("message") or ""
    lower_message = message.lower()

    if code == "KEYCLOAK_INVALID_GRANT":
        if flow == "login" and ("redirect_uri" in lower_message or "redirect uri" in lower_message):
            return _auth_api_error(exc.status_code, "Redirect URI가 일치하지 않습니다.")
        if flow == "refresh":
            return _auth_api_error(exc.status_code, "유효하지 않은 refresh token입니다. 다시 로그인해 주세요.")
        return _auth_api_error(exc.status_code, "유효하지 않은 인증 코드입니다. 다시 로그인해 주세요.")
    if code == "KEYCLOAK_INVALID_REFRESH_TOKEN" and flow == "logout":
        return _auth_api_error(status.HTTP_401_UNAUTHORIZED, "유효하지 않은 refresh token입니다.")
    if code == "KEYCLOAK_UNAVAILABLE":
        return _auth_api_error(status.HTTP_502_BAD_GATEWAY, "인증 서버에 연결할 수 없습니다.")

    return _auth_api_error(exc.status_code, message or "인증 요청에 실패했습니다.")


def _doctor_profile(doctor: Doctor) -> DoctorProfile:
    return DoctorProfile(
        id=doctor.id,
        name=doctor.name,
        gender=doctor.gender.value if doctor.gender else None,
    )


def _patient_profile(patient: Patient) -> PatientProfile:
    return PatientProfile(
        id=patient.id,
        name=patient.name,
        gender=patient.gender.value if patient.gender else None,
        birthday=patient.birthday,
        phone_number=patient.phone_number,
        doctor_id=patient.doctor_id,
    )


def _build_login_data(token_response: dict, claims: dict, db: Session) -> LoginData:
    sub = claims.get("sub")
    roles = claims.get("realm_access", {}).get("roles", [])

    doctor = None
    patient = None
    if "doctor" in roles:
        doctor = db.query(Doctor).filter(Doctor.keycloak_id == sub, Doctor.deleted_at.is_(None)).first()
    if "patient" in roles:
        patient = db.query(Patient).filter(Patient.keycloak_id == sub, Patient.deleted_at.is_(None)).first()
    if doctor is None and patient is None:
        doctor = db.query(Doctor).filter(Doctor.keycloak_id == sub, Doctor.deleted_at.is_(None)).first()
        patient = db.query(Patient).filter(Patient.keycloak_id == sub, Patient.deleted_at.is_(None)).first()

    if doctor is None and patient is None:
        raise _auth_api_error(status.HTTP_404_NOT_FOUND, "사용자 프로필을 찾을 수 없습니다.")

    return LoginData(
        access_token=token_response["access_token"],
        refresh_token=token_response.get("refresh_token"),
        token_type=token_response["token_type"],
        expires_in=token_response["expires_in"],
        refresh_expires_in=token_response.get("refresh_expires_in"),
        scope=token_response.get("scope"),
        doctor=_doctor_profile(doctor) if doctor else None,
        patient=_patient_profile(patient) if patient else None,
    )


@router.post("/login", response_model=LoginResponse, response_model_exclude_none=True)
@access_log(action_success="login_success", action_failure="login_failed", task_name="login")
async def login(body: LoginRequest, db: Session = Depends(get_db)):
    try:
        token_response = await exchange_authorization_code(
            code=body.code,
            code_verifier=body.code_verifier,
            redirect_uri=body.redirect_uri,
        )
    except HTTPException as exc:
        raise _map_keycloak_error(exc, flow="login")
    # 디버그 삭제
    try:
        claims = await verify_token(token_response["access_token"])
    except HTTPException:
        raise _auth_api_error(status.HTTP_401_UNAUTHORIZED, "발급된 토큰을 검증할 수 없습니다.")


    login_data = _build_login_data(token_response, claims, db)
    return LoginResponse(status="success", message="로그인 성공", data=login_data)


@router.post("/refresh", response_model=RefreshResponse, response_model_exclude_none=True)
@access_log(action_success="refresh_success", action_failure="refresh_failed", task_name="refresh")
async def refresh_access_token(body: RefreshTokenRequest):
    try:
        token_response = await refresh_token(body.refresh_token)
    except HTTPException as exc:
        raise _map_keycloak_error(exc, flow="refresh")

    return RefreshResponse(
        status="success",
        message="토큰 갱신 성공",
        data=TokenData(**token_response),
    )


@router.post("/logout", response_model=LogoutResponse)
@access_log(action_success="logout_success", action_failure="logout_failed", task_name="logout")
async def logout(body: LogoutRequest):
    try:
        await logout_token(body.refresh_token)
    except HTTPException as exc:
        raise _map_keycloak_error(exc, flow="logout")

    return LogoutResponse(status="success", message="로그아웃 성공", data=None)


@router.get("/me")
@access_log(action_success="me_success", action_failure="me_failed", task_name="me")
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
    doctor role 접근 제어 확인용 개발 endpoint.
    운영 비즈니스 API가 아니다.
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
    patient role 접근 제어 확인용 개발 endpoint.
    운영 비즈니스 API가 아니다.
    patient token은 200, doctor token은 403을 기대한다.
    """
    return {
        "message": "patient role access granted",
        "sub": current_user.sub,
        "username": current_user.username,
        "roles": current_user.roles,
        "client_id": current_user.client_id,
    }
