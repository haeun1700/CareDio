# Auth PKCE Flow 테스트 가이드

이 문서는 Keycloak OIDC Authorization Code + PKCE 로그인 흐름을 Swagger 또는 수동 요청으로 확인하기 위한 간단한 테스트 가이드입니다.

Backend는 사용자 `username/password`를 직접 받지 않습니다.  
Keycloak 로그인 후 발급된 authorization code를 `/api/v1/auth/login`에서 token으로 교환하는 방식입니다.

---

## 1. Swagger에서 확인할 endpoint

FastAPI Swagger에서 아래 endpoint가 보여야 합니다.

- `GET /api/v1/auth/authorize-url`
- `POST /api/v1/auth/login`
- `POST /api/v1/auth/refresh`
- `GET /api/v1/auth/me`
- `GET /api/v1/auth/doctor-only`
- `GET /api/v1/auth/patient-only`

---

## 2. Authorization URL 생성

프론트 또는 테스트 클라이언트는 먼저 Keycloak 로그인 페이지로 이동할 URL을 만들어야 합니다.

요청 예시:

```text
GET /api/v1/auth/authorize-url?redirect_uri=http://127.0.0.1:49152/callback&code_challenge=test_challenge&state=test_state
```

응답의 `authorization_url`에는 아래 값들이 포함되어야 합니다.

- `response_type=code`
- `client_id=oceansbio-windows`
- `redirect_uri`
- `scope=openid+email+profile`
- `code_challenge=test_challenge`
- `code_challenge_method=S256`
- `state=test_state`

주의: 실제 로그인 테스트에서는 `test_challenge`가 아니라 `code_verifier`에서 S256 방식으로 만든 실제 `code_challenge`를 사용해야 합니다.

---

## 3. Login 흐름

`POST /api/v1/auth/login`은 authorization code를 token으로 교환하는 API입니다.

이 API는 아래 값을 받습니다.

- `code`: Keycloak 로그인 성공 후 redirect URI로 전달된 authorization code
- `code_verifier`: PKCE에서 처음 생성한 원본 verifier
- `redirect_uri`: authorization code를 발급받을 때 사용한 redirect URI

요청 예시:

```json
{
  "code": "authorization_code_from_keycloak",
  "code_verifier": "original_pkce_code_verifier",
  "redirect_uri": "http://127.0.0.1:49152/callback"
}
```

처리 순서:

1. 클라이언트가 PKCE `code_verifier`를 생성합니다.
2. `code_verifier`에서 S256 `code_challenge`를 생성합니다.
3. `/api/v1/auth/authorize-url`을 호출합니다.
4. 응답으로 받은 `authorization_url`을 브라우저에서 엽니다.
5. Keycloak 로그인 화면에서 로그인합니다.
6. 로그인 성공 후 callback URL의 `code` query parameter를 복사합니다.
7. 복사한 `code`, 원본 `code_verifier`, 동일한 `redirect_uri`로 `/api/v1/auth/login`을 호출합니다.

성공하면 응답에는 token과 doctor 또는 patient profile 정보가 포함됩니다.

---

## 4. Refresh

access token이 만료되면 refresh token으로 새 token을 발급받습니다.

요청:

```json
{
  "refresh_token": "refresh_token_from_login"
}
```

endpoint:

```text
POST /api/v1/auth/refresh
```

응답은 `status`, `message`, `data` wrapper 형식을 사용하며, `data` 안에 갱신된 token 정보가 들어갑니다.

---

## 5. 보호 API 호출

로그인 또는 refresh로 받은 `access_token`은 보호 API 호출 시 Authorization 헤더에 넣습니다.

```text
Authorization: Bearer <access_token>
```

예시:

```text
GET /api/v1/auth/me
```

doctor role 확인:

```text
GET /api/v1/auth/doctor-only
```

patient role 확인:

```text
GET /api/v1/auth/patient-only
```

예상 결과:

- doctor token으로 `/doctor-only` 호출 -> 200
- doctor token으로 `/patient-only` 호출 -> 403
- patient token으로 `/patient-only` 호출 -> 200
- patient token으로 `/doctor-only` 호출 -> 403
