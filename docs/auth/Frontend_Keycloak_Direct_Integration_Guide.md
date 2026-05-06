# 프론트팀용 Keycloak 직접 연동 가이드

## 0. 이 문서의 목적

이 문서는 프론트팀이 **백엔드 Auth API를 거치지 않고 Keycloak OIDC API를 직접 호출하는 방식**으로 로그인, 토큰 발급, 토큰 갱신, 로그아웃을 구현하기 위한 가이드이다.

앞으로 프론트 로그인 흐름은 아래 구조를 기준으로 한다.

```text
Flutter Client
  -> Keycloak 로그인 화면
  -> Keycloak Token API
  -> access_token / refresh_token 직접 수령
  -> FastAPI 보호 API 호출 시 Authorization Bearer token 첨부
```

백엔드는 더 이상 로그인 토큰 발급을 대신하지 않고, **Resource Server** 역할을 한다.

```text
FastAPI Backend
  -> access_token 검증
  -> JWT 서명 검증
  -> issuer / audience / exp 검증
  -> doctor / patient role 확인
  -> 보호 API 접근 허용 또는 거부
```

---

## 1. 전체 인증 흐름 한눈에 보기

프론트에서 구현해야 하는 전체 흐름은 다음과 같다.

```text
1. 프론트가 PKCE 값 생성
   - code_verifier
   - code_challenge

2. 프론트가 Keycloak authorization URL 생성

3. 프론트가 브라우저 또는 WebView로 Keycloak 로그인 화면 열기

4. 사용자가 Keycloak에서 로그인

5. Keycloak이 redirect_uri로 authorization code 전달

6. 프론트가 callback URL에서 code 추출

7. 프론트가 Keycloak token endpoint 직접 호출

8. Keycloak이 access_token / refresh_token 반환

9. 프론트가 access_token으로 FastAPI 보호 API 호출

10. FastAPI가 JWT를 검증하고 doctor / patient role에 따라 응답
```

---

## 2. 사용해야 하는 Keycloak 정보

현재 프로젝트 기준 Keycloak 정보는 아래와 같다.

| 구분 | 값 |
|---|---|
| Keycloak Base URL | `https://auth.ssafywte.site` |
| Realm | `oceansbio` |
| Windows Client ID | `oceansbio-windows` |
| Android Client ID | `oceansbio-android` |
| Backend Client ID | `oceansbio-backend` |
| API Server | `https://api.ssafywte.site` |

Keycloak OIDC endpoint는 아래와 같다.

| 용도 | URL |
|---|---|
| OpenID Discovery | `https://auth.ssafywte.site/realms/oceansbio/.well-known/openid-configuration` |
| Authorization Endpoint | `https://auth.ssafywte.site/realms/oceansbio/protocol/openid-connect/auth` |
| Token Endpoint | `https://auth.ssafywte.site/realms/oceansbio/protocol/openid-connect/token` |
| Logout Endpoint | `https://auth.ssafywte.site/realms/oceansbio/protocol/openid-connect/logout` |
| JWKS Endpoint | `https://auth.ssafywte.site/realms/oceansbio/protocol/openid-connect/certs` |

가능하면 endpoint를 하드코딩하지 말고 OpenID Discovery URL에서 받아 사용하는 방식을 권장한다.

---

## 3. 플랫폼별 client_id 선택 기준

프론트는 실행 플랫폼에 따라 Keycloak client_id를 직접 선택해야 한다.

| 플랫폼 | client_id |
|---|---|
| Windows | `oceansbio-windows` |
| Android | `oceansbio-android` |

예시:

```text
Windows 앱 로그인:
client_id=oceansbio-windows

Android 앱 로그인:
client_id=oceansbio-android
```

백엔드 client인 `oceansbio-backend`는 프론트 로그인용으로 사용하지 않는다.

---

## 4. Redirect URI 설정

Keycloak은 redirect_uri를 매우 엄격하게 비교한다.

다음 값들은 전부 다른 값으로 취급된다.

```text
localhost != 127.0.0.1
49152 != 3000
/callback != /auth/callback
/callback != /callback/
http != https
```

### 4.1 Windows 테스트용 redirect_uri

현재 Swagger/수동 테스트에서 사용하던 Windows loopback redirect URI는 아래와 같다.

```text
http://127.0.0.1:49152/callback
```

Windows 앱에서 loopback callback 서버를 사용할 경우 Keycloak에 아래 URI가 등록되어 있어야 한다.

```text
http://127.0.0.1:49152/callback
http://127.0.0.1:49152/*
```

### 4.2 Android redirect_uri

Android는 프론트 구현 방식에 따라 custom scheme 또는 app link를 선택해야 한다.

예시 후보:

```text
oceansbio://callback
```

또는:

```text
com.oceansbio.app:/callback
```

Android redirect_uri는 프론트팀이 최종 구현 방식을 정한 뒤 Keycloak 설정에 반영해야 한다.

---

## 5. Keycloak client 설정 체크리스트

프론트 직접 연동을 위해 Keycloak client 설정이 맞아야 한다.

### 5.1 Windows client

Client ID:

```text
oceansbio-windows
```

필수 설정:

```text
Client authentication: Off
Standard flow: On
PKCE: S256
Valid Redirect URIs: Windows redirect_uri 등록
Web Origins: Windows origin 등록
```

예시:

```text
Valid Redirect URIs:
http://127.0.0.1:49152/callback
http://127.0.0.1:49152/*

Web Origins:
http://127.0.0.1:49152
```

### 5.2 Android client

Client ID:

```text
oceansbio-android
```

필수 설정:

```text
Client authentication: Off
Standard flow: On
PKCE: S256
Valid Redirect URIs: Android redirect_uri 등록
```

예시:

```text
Valid Redirect URIs:
oceansbio://callback
```

---

## 6. PKCE란 무엇인가

PKCE는 Public Client에서 Authorization Code Flow를 안전하게 사용하기 위한 방식이다.

프론트 앱은 client_secret을 안전하게 숨길 수 없으므로, 대신 아래 두 값을 사용한다.

```text
code_verifier
code_challenge
```

관계는 다음과 같다.

```text
code_challenge = BASE64URL(SHA256(code_verifier))
```

로그인 시작 시에는 `code_challenge`를 Keycloak에 보낸다.

토큰 교환 시에는 `code_verifier`를 Keycloak에 보낸다.

Keycloak은 두 값이 같은 세트인지 검증한다.

주의:

```text
code_verifier와 code_challenge는 반드시 같은 세트여야 한다.
로그인 시작 후 token 교환 전까지 code_verifier를 메모리에 보관해야 한다.
```

---

## 7. 로그인 URL 생성

프론트는 로그인 시작 시 아래 URL을 만든다.

Authorization Endpoint:

```text
https://auth.ssafywte.site/realms/oceansbio/protocol/openid-connect/auth
```

필수 query parameter:

| 이름 | 값 |
|---|---|
| `response_type` | `code` |
| `client_id` | `oceansbio-windows` 또는 `oceansbio-android` |
| `redirect_uri` | 플랫폼별 redirect_uri |
| `scope` | `openid email profile` |
| `code_challenge` | PKCE code_challenge |
| `code_challenge_method` | `S256` |

Windows 예시:

```text
https://auth.ssafywte.site/realms/oceansbio/protocol/openid-connect/auth
?response_type=code
&client_id=oceansbio-windows
&redirect_uri=http%3A%2F%2F127.0.0.1%3A49152%2Fcallback
&scope=openid%20email%20profile
&code_challenge={CODE_CHALLENGE}
&code_challenge_method=S256
```

실제 구현에서는 query parameter를 반드시 URL encoding해야 한다.

---

## 8. Keycloak 로그인 화면 열기

프론트는 생성한 authorization URL을 브라우저 또는 WebView로 열어야 한다.

권장 방식은 플랫폼 구현 상황에 따라 선택한다.

```text
Windows:
- system browser
- loopback redirect server
- WebView

Android:
- system browser / Custom Tabs
- app link
- custom scheme
```

로그인 성공 후 Keycloak은 redirect_uri로 이동한다.

예시:

```text
http://127.0.0.1:49152/callback?code=abc123&session_state=...
```

프론트는 callback URL에서 `code` 값을 추출해야 한다.

---

## 9. Authorization Code 주의사항

authorization code는 다음 특성을 가진다.

```text
- 짧게 만료된다.
- 1회용이다.
- token endpoint에서 한 번 사용하면 다시 사용할 수 없다.
- 발급받을 때 사용한 redirect_uri와 token 교환 때 사용하는 redirect_uri가 완전히 같아야 한다.
```

따라서 code를 받은 즉시 token endpoint로 교환해야 한다.

---

## 10. Token Endpoint 호출

프론트는 authorization code를 받으면 Keycloak token endpoint를 직접 호출한다.

Endpoint:

```text
POST https://auth.ssafywte.site/realms/oceansbio/protocol/openid-connect/token
```

Content-Type:

```text
application/x-www-form-urlencoded
```

Body:

```text
grant_type=authorization_code
client_id={platform_client_id}
code={authorization_code}
redirect_uri={authorize 단계에서 사용한 redirect_uri}
code_verifier={CODE_VERIFIER}
```

Windows 예시:

```text
grant_type=authorization_code
client_id=oceansbio-windows
code=abc123
redirect_uri=http://127.0.0.1:49152/callback
code_verifier={CODE_VERIFIER}
```

성공 응답 예시:

```json
{
  "access_token": "...",
  "expires_in": 300,
  "refresh_expires_in": 1800,
  "refresh_token": "...",
  "token_type": "Bearer",
  "id_token": "...",
  "scope": "openid email profile"
}
```

---

## 11. 토큰 저장 정책

본 프로젝트는 의료 MVP 성격이 있으므로 토큰 저장은 보수적으로 처리한다.

권장 정책:

```text
access_token: 메모리 보관 우선
refresh_token: 메모리 보관 우선
id_token: 필요 시 메모리 보관
앱 종료 시 토큰 삭제
비정상 종료 후 재실행 시 재로그인 요구
로그아웃 시 모든 토큰 및 사용자 상태 삭제
```

로컬 영구 저장이 필요하면 별도 협의가 필요하다.

---

## 12. FastAPI 보호 API 호출

Keycloak에서 받은 access_token으로 FastAPI 보호 API를 호출한다.

모든 보호 API 요청에는 아래 헤더를 붙인다.

```http
Authorization: Bearer {access_token}
```

예시:

```http
GET https://api.ssafywte.site/api/v1/auth/me
Authorization: Bearer eyJ...
```

보호 API 예시:

```text
GET  /api/v1/auth/me
GET  /api/v1/auth/doctor-only
GET  /api/v1/auth/patient-only
POST /api/v1/session/start
POST /api/v1/ecg/signal
POST /api/v1/session/finish
GET  /api/v1/session/list
GET  /api/v1/session/{id}/result
```

---

## 13. 로그인 직후 반드시 `/auth/me` 호출

프론트가 token을 받은 직후 FastAPI의 `/auth/me`를 호출한다.

Endpoint:

```text
GET https://api.ssafywte.site/api/v1/auth/me
```

Header:

```http
Authorization: Bearer {access_token}
```

목적:

```text
- access_token으로 백엔드 보호 API 접근 가능한지 확인
- 백엔드 JWT 검증 성공 여부 확인
- keycloak sub 확인
- roles 확인
- doctor / patient 화면 분기
```

기대 결과:

```text
200 OK
roles에 doctor 또는 patient 포함
```

---

## 14. Role 기반 화면 분기

화면 분기는 `doctor`, `patient` role만 기준으로 한다.

사용할 role:

```text
doctor
patient
```

무시할 Keycloak 기본 role 예시:

```text
offline_access
default-roles-oceansbio
uma_authorization
```

화면 분기:

```text
doctor  -> 의사 화면
patient -> 환자 화면
```

---

## 15. Access Token Refresh

access_token이 만료되기 전 refresh_token으로 새 token을 발급받는다.

Endpoint:

```text
POST https://auth.ssafywte.site/realms/oceansbio/protocol/openid-connect/token
```

Content-Type:

```text
application/x-www-form-urlencoded
```

Body:

```text
grant_type=refresh_token
client_id={platform_client_id}
refresh_token={refresh_token}
```

성공 시 갱신해야 하는 값:

```text
access_token
refresh_token
id_token
expires_in
refresh_expires_in
```

주의:

```text
Keycloak 설정에 따라 refresh 응답에서 새 refresh_token이 내려올 수 있다.
새 refresh_token이 내려오면 기존 refresh_token을 교체해야 한다.
```

---

## 16. API 401 처리

FastAPI 보호 API에서 `401 Unauthorized`가 발생하면 인증 실패이다.

처리 순서:

```text
1. refresh_token으로 access_token 재발급 시도
2. refresh 성공 시 원래 API 요청 1회 재시도
3. refresh 실패 시 모든 토큰 삭제
4. 로그인 화면으로 이동
```

주의:

```text
무한 재시도 금지
401당 refresh는 1회만 시도
```

---

## 17. API 403 처리

`403 Forbidden`은 인증 실패가 아니라 권한 부족이다.

처리 방식:

```text
- refresh 재시도하지 않음
- 사용자에게 권한 없음 안내
- 화면 분기 또는 role 매핑 오류 확인
```

정상 예시:

```text
patient token으로 doctor-only 호출 -> 403 정상
doctor token으로 patient-only 호출 -> 403 정상
```

---

## 18. Logout 처리

프론트는 Keycloak logout endpoint를 직접 호출한다.

Endpoint:

```text
POST https://auth.ssafywte.site/realms/oceansbio/protocol/openid-connect/logout
```

Content-Type:

```text
application/x-www-form-urlencoded
```

Body:

```text
client_id={platform_client_id}
refresh_token={refresh_token}
```

성공 후 삭제할 값:

```text
access_token
refresh_token
id_token
role
profile
auth state
```

로그아웃 완료 후 로그인 화면으로 이동한다.

---

## 19. ECG 전송 중 로그아웃 처리

ECG 전송 중 로그아웃할 때는 token을 먼저 삭제하면 안 된다.

권장 순서:

```text
1. 로그아웃 버튼 클릭
2. ECG 전송 중인지 확인
3. 전송 중이면 사용자에게 중단 확인
4. /session/finish 호출
5. finish 성공 또는 처리 결과 수신
6. Keycloak logout endpoint 호출
7. 로컬 토큰 삭제
8. 로그인 화면 이동
```

이유:

```text
토큰을 먼저 삭제하면 /session/finish 호출이 불가능해질 수 있다.
```

---

## 20. 앱 종료 처리

앱 종료 또는 비정상 종료 후 재실행 시 로그인 상태를 유지하지 않는 정책으로 구현한다.

요청사항:

```text
앱 종료 시 토큰 삭제
앱 재실행 시 로그인 화면부터 시작
이전 refresh_token으로 자동 로그인하지 않음
```

---

## 21. 프론트에서 더 이상 사용하지 않는 백엔드 API

A안 전환 후 프론트 메인 로그인 플로우에서는 아래 백엔드 API를 사용하지 않는다.

```text
GET  /api/v1/auth/authorize-url
POST /api/v1/auth/login
POST /api/v1/auth/refresh
POST /api/v1/auth/logout
```

위 API들은 백엔드에 남아 있더라도 프론트 메인 플로우에서는 사용하지 않는다.

---

## 22. 프론트에서 계속 사용하는 백엔드 API

아래 API는 계속 사용한다.

```text
GET /api/v1/auth/me
GET /api/v1/auth/doctor-only
GET /api/v1/auth/patient-only
```

목적:

```text
access_token 검증 확인
doctor / patient role 검증 확인
백엔드 보호 API 접근 가능 여부 확인
```

---

## 23. Doctor 계정 테스트

Doctor 계정으로 Keycloak 직접 로그인 후 아래를 확인한다.

| 테스트 | 기대 결과 |
|---|---|
| Keycloak 로그인 화면 진입 | 성공 |
| 로그인 후 authorization code 수신 | 성공 |
| token endpoint 호출 | access_token / refresh_token 수령 |
| `GET /api/v1/auth/me` | 200, roles에 doctor 포함 |
| `GET /api/v1/auth/doctor-only` | 200 |
| `GET /api/v1/auth/patient-only` | 403 |
| refresh token으로 access token 갱신 | 성공 |
| logout endpoint 호출 | 성공 |
| logout 후 로컬 토큰 삭제 | 완료 |

---

## 24. Patient 계정 테스트

Patient 계정으로 Keycloak 직접 로그인 후 아래를 확인한다.

| 테스트 | 기대 결과 |
|---|---|
| Keycloak 로그인 화면 진입 | 성공 |
| 로그인 후 authorization code 수신 | 성공 |
| token endpoint 호출 | access_token / refresh_token 수령 |
| `GET /api/v1/auth/me` | 200, roles에 patient 포함 |
| `GET /api/v1/auth/patient-only` | 200 |
| `GET /api/v1/auth/doctor-only` | 403 |
| refresh token으로 access token 갱신 | 성공 |
| logout endpoint 호출 | 성공 |
| logout 후 로컬 토큰 삭제 | 완료 |

---

## 25. 에러 상황 테스트

가능하면 아래 에러 케이스도 확인한다.

| 케이스 | 기대 동작 |
|---|---|
| access_token 만료 | refresh 후 원래 요청 1회 재시도 |
| refresh_token 만료 | 토큰 삭제 후 재로그인 |
| 잘못된 role로 API 호출 | 403 처리 |
| 잘못된 token으로 API 호출 | 401 처리 |
| 네트워크 오류 | 사용자 안내 |
| 앱 종료 후 재실행 | 재로그인 요구 |

---

## 26. 프론트가 공유해야 할 값

구현 후 아래 값을 백엔드/인프라에 공유한다.

```text
1. Windows redirect_uri
2. Android redirect_uri
3. Windows client_id
4. Android client_id
5. /auth/me 호출 성공 응답 예시
6. doctor 권한 테스트 결과
7. patient 권한 테스트 결과
8. refresh 성공 여부
9. logout 성공 여부
```

---

## 27. 빠른 수동 검증용 curl

프론트 구현 전 Keycloak token endpoint를 직접 확인할 때 사용할 수 있다.

단, 이 방식은 authorization code를 먼저 받아야 한다.

### 27.1 Token 교환

```bash
curl -X POST "https://auth.ssafywte.site/realms/oceansbio/protocol/openid-connect/token" \
  -H "Content-Type: application/x-www-form-urlencoded" \
  -d "grant_type=authorization_code" \
  -d "client_id=oceansbio-windows" \
  -d "code={AUTHORIZATION_CODE}" \
  -d "redirect_uri=http://127.0.0.1:49152/callback" \
  -d "code_verifier={CODE_VERIFIER}"
```

### 27.2 Refresh

```bash
curl -X POST "https://auth.ssafywte.site/realms/oceansbio/protocol/openid-connect/token" \
  -H "Content-Type: application/x-www-form-urlencoded" \
  -d "grant_type=refresh_token" \
  -d "client_id=oceansbio-windows" \
  -d "refresh_token={REFRESH_TOKEN}"
```

### 27.3 Logout

```bash
curl -X POST "https://auth.ssafywte.site/realms/oceansbio/protocol/openid-connect/logout" \
  -H "Content-Type: application/x-www-form-urlencoded" \
  -d "client_id=oceansbio-windows" \
  -d "refresh_token={REFRESH_TOKEN}"
```

---

## 28. 완료 기준

프론트 Keycloak 직접 연동 완료 기준은 다음과 같다.

```text
1. 프론트가 플랫폼별 client_id를 선택한다.
2. 프론트가 PKCE code_verifier/code_challenge를 생성한다.
3. 프론트가 Keycloak 로그인 화면을 직접 띄운다.
4. 프론트가 redirect_uri callback에서 authorization code를 받는다.
5. 프론트가 Keycloak token endpoint에서 token을 직접 받는다.
6. 프론트가 FastAPI 보호 API 호출 시 Authorization Bearer token을 붙인다.
7. /auth/me가 200으로 성공한다.
8. doctor token으로 doctor-only 200, patient-only 403이 확인된다.
9. patient token으로 patient-only 200, doctor-only 403이 확인된다.
10. refresh token으로 access token 갱신이 가능하다.
11. logout endpoint 호출 후 로컬 토큰이 삭제된다.
12. 앱 종료 후 재실행 시 재로그인이 요구된다.
```

---

## 29. 한 줄 요약

```text
프론트는 Keycloak에서 직접 token을 받고,
백엔드는 받은 access_token을 검증하는 Resource Server로 동작한다.
```

---

프론트가 Keycloak에서 access_token을 직접 받은 뒤 백엔드 검증은 `Backend_Resource_Server_Verification_Guide.md`를 기준으로 진행한다.
