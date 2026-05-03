from datetime import date

from pydantic import BaseModel, Field


class LoginRequest(BaseModel):
    code: str = Field(..., min_length=1)
    code_verifier: str = Field(..., min_length=1)
    redirect_uri: str = Field(..., min_length=1)


class RefreshTokenRequest(BaseModel):
    refresh_token: str = Field(..., min_length=1)


class LogoutRequest(BaseModel):
    refresh_token: str = Field(..., min_length=1)


class TokenData(BaseModel):
    access_token: str
    refresh_token: str | None = None
    token_type: str
    expires_in: int
    refresh_expires_in: int | None = None
    scope: str | None = None


class DoctorProfile(BaseModel):
    id: int
    name: str
    gender: str | None = None


class PatientProfile(BaseModel):
    id: int
    name: str
    gender: str | None = None
    birthday: date | None = None
    phone_number: str | None = None
    doctor_id: int | None = None


class LoginData(TokenData):
    doctor: DoctorProfile | None = None
    patient: PatientProfile | None = None


class LoginResponse(BaseModel):
    status: str
    message: str
    data: LoginData | None = None


class RefreshResponse(BaseModel):
    status: str
    message: str
    data: TokenData | None = None


class LogoutResponse(BaseModel):
    status: str
    message: str
    data: None = None


class AuthorizeUrlResponse(BaseModel):
    authorization_url: str
