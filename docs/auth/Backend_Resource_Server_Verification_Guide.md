# Backend Resource Server 인증 검증 가이드

## 1. 목적

- 프론트가 Keycloak OIDC API를 직접 호출하여 access_token / refresh_token을 받는다.
- 백엔드는 전달받은 Bearer access_token을 검증한다.
- 백엔드 검증 대상은 JWT 서명, issuer, audience 또는 azp/client_id, exp, role이다.

## 2. A안 인증 구조

```text
Flutter Client
  -> Keycloak Authorization Endpoint
  -> Keycloak Token Endpoint
  -> access_token / refresh_token 수령
  -> FastAPI 보호 API 호출
  -> FastAPI JWT 검증 및 Role 기반 접근 제어
```

## 3. 백엔드 책임

- Authorization: Bearer token 추출
- JWKS 기반 JWT 서명 검증
- issuer 검증
- exp 검증
- audience 또는 azp/client_id 검증
- doctor / patient role 추출
- role 기반 접근 제어
- 401 Unauthorized 처리
- 403 Forbidden 처리
- JWT 검증 실패 및 권한 거부 audit 후보 정리

## 4. 프론트 책임

- platform별 client_id 선택
  - Windows: oceansbio-windows
  - Android: oceansbio-android
- PKCE code_verifier / code_challenge 생성
- Keycloak authorization endpoint 직접 호출
- redirect_uri callback에서 authorization code 수신
- Keycloak token endpoint 직접 호출
- refresh token으로 access token 갱신
- Keycloak logout endpoint 직접 호출
- FastAPI 보호 API 호출 시 Authorization: Bearer {access_token} 첨부

## 5. 백엔드에서 더 이상 메인 플로우로 검증하지 않는 API

아래 API들은 A안 기준 메인 인증 플로우에서는 사용하지 않는다.

- GET /api/v1/auth/authorize-url
- POST /api/v1/auth/login
- POST /api/v1/auth/refresh
- POST /api/v1/auth/logout

해당 API들은 기존 Backend Auth Adapter 방식의 optional endpoint로 남아 있을 수 있으나, A안 기준 프론트 메인 플로우에서는 사용하지 않는다.

## 6. 계속 검증해야 하는 API

- GET /api/v1/auth/me
- GET /api/v1/auth/doctor-only
- GET /api/v1/auth/patient-only
- 실제 보호 API 예시:
  - POST /api/v1/session/start
  - POST /api/v1/ecg/signal
  - POST /api/v1/session/finish
  - GET /api/v1/session/list
  - GET /api/v1/session/{id}/result

## 7. Swagger 검증 절차

전제:

- access_token은 프론트 또는 Keycloak 직접 호출 테스트로 이미 확보되어 있어야 한다.
- Swagger에서 /auth/login으로 token을 발급받는 절차는 사용하지 않는다.

절차:

1. Swagger 접속

   ```text
   https://api.ssafywte.site/docs
   ```

2. 우측 상단 Authorize 클릭

3. access_token 입력

   우선 access_token 원문만 입력:

   ```text
   eyJ...
   ```

   만약 401이면:

   ```text
   Bearer eyJ...
   ```

4. GET /api/v1/auth/me 실행

   기대:

   - 200 OK
   - sub 확인
   - roles에 doctor 또는 patient 포함
   - client_id 또는 azp가 oceansbio-windows 또는 oceansbio-android 중 하나

5. doctor token 검증

   - GET /api/v1/auth/me -> 200, roles에 doctor 포함
   - GET /api/v1/auth/doctor-only -> 200
   - GET /api/v1/auth/patient-only -> 403

6. patient token 검증

   - GET /api/v1/auth/me -> 200, roles에 patient 포함
   - GET /api/v1/auth/patient-only -> 200
   - GET /api/v1/auth/doctor-only -> 403

## 8. 401 / 403 판단 기준

401:

- token 없음
- token 만료
- 서명 검증 실패
- issuer 불일치
- audience 또는 azp/client_id 불일치
- JWKS 조회 실패 또는 kid 불일치 처리 실패

403:

- token은 유효하지만 필요한 role이 없음
- patient가 doctor-only API 호출
- doctor가 patient-only API 호출

## 9. 백엔드 JWT 검증 환경변수

- KEYCLOAK_ISSUER_URL
- KEYCLOAK_JWKS_URL
- KEYCLOAK_AUDIENCE
- KEYCLOAK_WINDOWS_CLIENT_ID=oceansbio-windows
- KEYCLOAK_ANDROID_CLIENT_ID=oceansbio-android
- KEYCLOAK_BACKEND_CLIENT_ID=oceansbio-backend

주의:

- A안에서는 프론트가 platform별 client_id를 사용해 token을 발급받는다.
- 백엔드는 windows/android token을 모두 허용해야 한다.
- 따라서 JWT 검증에서 허용 client 목록에 oceansbio-windows, oceansbio-android가 포함되어야 한다.

## 10. 완료 기준

| 구분 | 검증 | 기대 결과 |
|---|---|---|
| Doctor | /me | 200, doctor role |
| Doctor | /doctor-only | 200 |
| Doctor | /patient-only | 403 |
| Patient | /me | 200, patient role |
| Patient | /patient-only | 200 |
| Patient | /doctor-only | 403 |
| Invalid Token | /me | 401 |
| Missing Token | /me | 401 |
| Wrong Role | protected API | 403 |
