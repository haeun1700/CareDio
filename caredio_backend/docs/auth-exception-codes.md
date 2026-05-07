# AUTH 예외 코드

AUTH 인증/인가 실패 응답은 기존 FastAPI `HTTPException` 기반 구조를 유지한다.

응답 형식:

```json
{
  "detail": {
    "code": "INVALID_TOKEN",
    "message": "Token is invalid"
  }
}
```

## 코드 목록

| Code | HTTP status | 발생 조건 | Audit action |
|---|---:|---|---|
| `AUTHORIZATION_HEADER_MISSING` | 401 | `Authorization` header 없음 | `AUTH_FAILED` |
| `INVALID_AUTH_SCHEME` | 401 | Bearer scheme이 아님 | `AUTH_FAILED` |
| `INVALID_TOKEN` | 401 | Bearer token 없음, token 형식 오류, JWT 검증 실패 | `AUTH_FAILED` |
| `TOKEN_EXPIRED` | 401 | token `exp` 만료 | `AUTH_FAILED` |
| `INVALID_ISSUER` | 401 | token `iss`가 `KEYCLOAK_ISSUER_URL`과 불일치 | `AUTH_FAILED` |
| `INVALID_AUDIENCE` | 401 | token `aud`에 백엔드 audience가 없음 | `AUTH_FAILED` |
| `INVALID_CLIENT` | 401 | token `azp`가 허용된 frontend client가 아님 | `AUTH_FAILED` |
| `ALLOWED_CLIENTS_NOT_CONFIGURED` | 401 | 허용 frontend client 설정이 비어 있음 | `AUTH_FAILED` |
| `TOKEN_VERIFICATION_FAILED` | 401 | JWKS 조회, signing key, 기타 token 검증 실패 | `AUTH_FAILED` |
| `INSUFFICIENT_ROLE` | 403 | 유효한 token이지만 필요한 role이 없음 | `AUTH_FORBIDDEN` |

## Audit 연계

| 구분 | Action | Task name |
|---|---|---|
| 인증 실패 | `AUTH_FAILED` | `auth.verify_token` |
| 권한 실패 | `AUTH_FORBIDDEN` | `auth.require_role` |

Audit 기록 실패는 API 응답을 변경하지 않는다. Audit insert 실패 시 warning log만 남기고 기존 401/403 응답을 유지한다.

## 민감정보 저장 금지

Audit content와 log에는 아래 값을 저장하지 않는다.

| 저장 금지 항목 |
|---|
| raw access token |
| Authorization header 전체 |
| refresh token |
| password |
| client secret |
| JWT 원문 |
