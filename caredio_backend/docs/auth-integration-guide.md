# Auth Integration Guide (Keycloak OIDC + Backend)

## 1. 문서 목적

이 문서는 Keycloak OIDC 기반 인증 흐름을 프론트엔드와 백엔드가 함께 이해하고 테스트하기 위한 가이드입니다.


- Keycloak 로그인 흐름이 어떻게 백엔드 로그인 응답으로 이어지는지
- `/api/v1/auth/login`이 username/password 로그인이 아니라 Authorization Code 교환 API라는 점
- Keycloak user와 서비스 DB의 doctor / patient profile이 어떻게 연결되는지
- 프론트 앱 없이 브라우저와 curl만으로 Auth E2E 테스트를 수행하는 방법
- access token, refresh token으로 보호 API, refresh, logout을 검증하는 방법

---

## 2. 한 줄 요약

Keycloak이 실제 로그인을 처리하고 token을 발급합니다.  
Backend는 그 token을 검증한 뒤 `token.sub`에 연결된 서비스 DB profile을 찾아서 우리 서비스 응답 형식으로 반환합니다.

즉, Backend Auth API는 Keycloak을 대체하는 자체 로그인 시스템이 아니라 **Backend Auth Adapter**입니다.

---

## 3. 전체 인증 흐름

```text
Client
  -> GET /api/v1/auth/authorize-url
  -> Keycloak 로그인 페이지 이동
  -> 사용자 로그인 성공
  -> redirect_uri로 Authorization Code 전달
  -> Client가 code + code_verifier + redirect_uri를 Backend /api/v1/auth/login에 전달
  -> Backend가 Keycloak token endpoint에 code 교환 요청
  -> Keycloak이 access_token / refresh_token 반환
  -> Backend가 access_token JWT 검증
  -> Backend가 token.sub 기준으로 doctor / patient DB profile 조회
  -> Backend가 로그인 성공 응답 반환
```

여기서 중요한 점은 Backend가 사용자 password를 받지 않는다는 것입니다.

---

## 4. 핵심 개념

### 4.1 Keycloak 역할

Keycloak은 인증 서버입니다.

- 로그인 화면 제공
- 사용자 인증 처리
- Access Token / Refresh Token 발급
- Realm role 관리
  - `doctor`
  - `patient`

### 4.2 Backend 역할

Backend는 Keycloak에서 받은 token을 서비스에 맞게 검증하고 연결합니다.

- JWT 서명 검증
- issuer / audience 검증
- JWKS 캐싱 및 Key Rotation 대응
- `realm_access.roles`에서 doctor / patient role 추출
- `token.sub` 기준으로 DB profile 조회
- 서비스 응답 형식으로 로그인 결과 반환

### 4.3 Frontend 역할

Frontend는 Keycloak Authorization Code + PKCE Flow를 시작하고, 로그인 완료 후 받은 authorization code를 Backend에 전달합니다.

Frontend가 직접 Keycloak token endpoint까지 처리하는 방식도 가능하지만, 현재 프로젝트에서는 Backend가 `/api/v1/auth/login`, `/refresh`, `/logout`을 통해 연동을 감싸는 구조를 제공합니다.

현재 프로젝트에서 Backend Auth Adapter 구조를 둔 이유는 다음과 같습니다.

- Keycloak OIDC 흐름을 유지하면서도 Backend 공통 응답 형식으로 로그인 결과를 반환하기 위함
- Keycloak token의 `sub` 값을 서비스 DB의 doctor/patient profile과 매핑하기 위함
- refresh/logout 실패 응답을 프로젝트 API 응답 형식으로 통일하기 위함
- 추후 Auth Audit Log, access log, 보안 정책을 Backend에서 일관되게 연결하기 위함
- 프론트 구현 방식이 바뀌어도 보호 API의 보안 경계는 Backend에 유지하기 위함

즉 Frontend Direct 방식도 가능하지만, 
현재 MVP에서는 Keycloak과 서비스 DB profile 매핑을 Backend에서 함께 처리하기 위해 Adapter 구조를 사용합니다.

---

## 5. DB Profile 매핑 구조

Keycloak 로그인에 성공했다고 해서 서비스 로그인이 바로 완료되는 것은 아닙니다.

Backend는 Keycloak token 안의 `sub` 값을 DB profile과 매칭합니다.

```text
token.sub
  -> doctor.keycloak_id
  -> patient.keycloak_id
```

즉, 아래 값이 같아야 합니다.

```text
Keycloak user ID(sub) = DB doctor.keycloak_id 또는 patient.keycloak_id
```

이 값이 DB에 없으면 `/api/v1/auth/login`은 profile을 찾지 못해 실패합니다.

---

## 6. DB Profile Seed

### 6.1 목적

개발/테스트 환경에서 Keycloak user와 서비스 DB profile을 연결하기 위해 seed script를 사용합니다.

실제 스크립트 위치:

```text
caredio_backend/scripts/seed_auth_profiles.py
```

이 스크립트는 Keycloak user를 새로 만들지 않습니다.  
이미 존재하는 Keycloak user의 `sub` 값을 DB의 `keycloak_id`에 저장해 doctor / patient profile을 만듭니다.

### 6.2 실행 위치

아래 명령은 `caredio_backend` 디렉토리에서 실행하는 것을 기준으로 합니다.

```bash
cd caredio_backend
```

### 6.3 Git Bash / Linux 실행

```bash
export AUTH_SEED_DOCTOR_KEYCLOAK_ID=<doctor_sub>
export AUTH_SEED_PATIENT_KEYCLOAK_ID=<patient_sub>

python scripts/seed_auth_profiles.py
```

### 6.4 PowerShell 실행

```powershell
$env:AUTH_SEED_DOCTOR_KEYCLOAK_ID="<doctor_sub>"
$env:AUTH_SEED_PATIENT_KEYCLOAK_ID="<patient_sub>"

python scripts/seed_auth_profiles.py
```

### 6.5 특징

- 개발/테스트 환경에서 필요한 테이블이 없으면 생성합니다.
- `keycloak_id` 기준으로 doctor / patient profile을 생성합니다.
- 같은 `keycloak_id`가 이미 있으면 새로 만들지 않고 기존 데이터를 유지합니다.
- patient profile은 seed된 doctor를 `doctor_id`로 연결합니다.

### 6.6 주의사항

- 운영 환경에서는 DB migration 정책을 우선해야 합니다.
- 이 스크립트는 Keycloak user를 생성하지 않습니다.
- 로컬 Keycloak을 새로 만들면 user `sub` 값이 달라질 수 있습니다.

---

## 7. Keycloak User Sub 확인 방법

DB Profile Seed를 실행하려면 Keycloak user의 `sub` 값이 필요합니다.

`sub`는 Keycloak user의 고유 ID입니다. Backend는 이 값을 DB의 `doctor.keycloak_id` 또는 `patient.keycloak_id`와 비교합니다.

### 7.1 방법 1. Access Token Payload에서 확인

이미 access token이 있다면 payload를 디코딩해서 `sub` 값을 확인할 수 있습니다.

주의: 아래 코드는 token 내용을 보기 위한 디코딩만 수행합니다. 서명 검증은 하지 않습니다. 실제 API 인증 검증은 Backend가 JWKS 기반으로 수행합니다.

Git Bash / Linux:

```bash
export ACCESS_TOKEN='<access_token>'

python - <<'PY'
import os, json, base64

token = os.getenv("ACCESS_TOKEN")
if not token:
    raise SystemExit("ACCESS_TOKEN 환경변수를 먼저 설정해야 합니다.")

payload_part = token.split(".")[1]
payload_part += "=" * (-len(payload_part) % 4)
payload = json.loads(base64.urlsafe_b64decode(payload_part))

print("sub =", payload.get("sub"))
print("preferred_username =", payload.get("preferred_username"))
print("roles =", payload.get("realm_access", {}).get("roles"))
PY
```

PowerShell:

```powershell
$env:ACCESS_TOKEN="<access_token>"
```

PowerShell에서는 위 환경변수를 설정한 뒤 Python 디코딩 코드를 별도 파일이나 Python 콘솔에서 실행하면 됩니다.

### 7.2 방법 2. Keycloak Admin Console에서 확인

1. Keycloak Admin Console 접속
2. `oceansbio` Realm 선택
3. `Users` 메뉴 이동
4. `doctor_test` 또는 `patient_test` 선택
5. 사용자 상세 화면의 `ID` 값 확인

이 `ID` 값이 token의 `sub` 값과 같습니다.

### 7.3 서버 테스트 계정 sub 예시

현재 서버 테스트 환경 기준으로 확인된 값은 다음과 같습니다.

```text
doctor_test  = 2d356182-08d2-4dbc-84ef-e142d5be93e6
patient_test = 0bc374f8-4e2c-40a6-b721-41fa7a49264b
```

서버 테스트 환경에서는 아래처럼 seed를 실행할 수 있습니다.

Git Bash / Linux:

```bash
export AUTH_SEED_DOCTOR_KEYCLOAK_ID=2d356182-08d2-4dbc-84ef-e142d5be93e6
export AUTH_SEED_PATIENT_KEYCLOAK_ID=0bc374f8-4e2c-40a6-b721-41fa7a49264b

python scripts/seed_auth_profiles.py
```

PowerShell:

```powershell
$env:AUTH_SEED_DOCTOR_KEYCLOAK_ID="2d356182-08d2-4dbc-84ef-e142d5be93e6"
$env:AUTH_SEED_PATIENT_KEYCLOAK_ID="0bc374f8-4e2c-40a6-b721-41fa7a49264b"

python scripts/seed_auth_profiles.py
```

주의: 로컬 Keycloak을 새로 구성하면 위 UUID가 달라질 수 있습니다. 이 경우 로컬 Keycloak user의 `sub`를 다시 확인해서 사용해야 합니다.

---

## 8. E2E 테스트 준비

아래 테스트는 프론트 앱 없이 브라우저와 curl만으로 진행합니다.

테스트 대상 서버 예시:

```text
https://api.ssafywte.site
```

로컬 서버에서 테스트할 경우 host만 바꿔서 사용합니다.

```text
http://127.0.0.1:8000
```

Redirect URI 예시:

```text
http://127.0.0.1:49152/callback
```

이 redirect URI는 Keycloak client에 등록된 값과 정확히 같아야 합니다.

---

## 9. E2E 테스트 절차

### 9.1 PKCE 값 생성

Authorization Code + PKCE Flow에서는 `code_verifier`와 `code_challenge`가 필요합니다.

- `code_verifier`: 앱이 보관하는 원본 검증 문자열
- `code_challenge`: `code_verifier`를 S256 방식으로 변환한 값

Git Bash / Linux:

```bash
python - <<'PY'
import base64
import hashlib
import secrets

verifier = base64.urlsafe_b64encode(secrets.token_bytes(32)).rstrip(b"=").decode()
challenge = base64.urlsafe_b64encode(
    hashlib.sha256(verifier.encode()).digest()
).rstrip(b"=").decode()

print(f"export CODE_VERIFIER='{verifier}'")
print(f"export CODE_CHALLENGE='{challenge}'")
PY
```

출력된 값을 복사해서 실행합니다.

```bash
export CODE_VERIFIER='...'
export CODE_CHALLENGE='...'
```

PowerShell에서는 출력된 값을 아래처럼 설정합니다.

```powershell
$env:CODE_VERIFIER="..."
$env:CODE_CHALLENGE="..."
```

### 9.2 Authorization URL 생성

Backend에 Keycloak 로그인 URL 생성을 요청합니다.

```bash
curl "https://api.ssafywte.site/api/v1/auth/authorize-url?redirect_uri=http://127.0.0.1:49152/callback&code_challenge=${CODE_CHALLENGE}"
```

응답 예시:

```json
{
  "authorization_url": "https://keycloak.../protocol/openid-connect/auth?..."
}
```

응답의 `authorization_url`을 브라우저 주소창에 붙여 넣습니다.

### 9.3 Keycloak 로그인

브라우저에서 Keycloak 로그인 화면이 열리면 테스트 계정으로 로그인합니다.

- `doctor_test`
- `patient_test`

로그인에 성공하면 브라우저가 redirect URI로 이동합니다.

주소창 예시:

```text
http://127.0.0.1:49152/callback?code=...
```

여기서 `code` 값을 복사합니다.

주의: authorization code는 수명이 짧습니다. 복사 후 바로 `/api/v1/auth/login`에 사용해야 합니다.

### 9.4 `/api/v1/auth/login` 호출

복사한 `code`와 처음 생성한 `CODE_VERIFIER`를 Backend에 전달합니다.

```bash
curl -X POST https://api.ssafywte.site/api/v1/auth/login \
  -H "Content-Type: application/json" \
  -d "{
    \"code\": \"<code>\",
    \"code_verifier\": \"${CODE_VERIFIER}\",
    \"redirect_uri\": \"http://127.0.0.1:49152/callback\"
  }"
```

성공 응답 예시:

```json
{
  "status": "success",
  "message": "로그인 성공",
  "data": {
    "access_token": "...",
    "refresh_token": "...",
    "token_type": "Bearer",
    "expires_in": 300,
    "refresh_expires_in": 1800,
    "scope": "openid profile email",
    "patient": {
      "id": 1,
      "name": "patient_test_001"
    }
  }
}
```

참고: 실제 응답에서는 doctor 또는 patient 중 해당 profile만 포함될 수 있습니다.

---

## 10. 성공 기준

### 10.1 Doctor 로그인

doctor 계정으로 로그인했을 때:

```text
status = success
data.doctor 존재
```

### 10.2 Patient 로그인

patient 계정으로 로그인했을 때:

```text
status = success
data.patient 존재
```

---

## 11. Token 확인 및 사용

### 11.1 Access Token / Refresh Token 의미

`/api/v1/auth/login` 성공 응답의 `data` 안에는 token이 들어 있습니다.

- `access_token`
  - 보호 API 호출 시 `Authorization` 헤더에 넣는 token
  - 수명이 짧습니다.
  - 현재 서버 기준 `expires_in = 300`초입니다.

- `refresh_token`
  - access token을 다시 발급받기 위한 token
  - access token보다 수명이 깁니다.
  - 현재 서버 기준 `refresh_expires_in = 1800`초입니다.

Frontend는 Keycloak token endpoint를 직접 호출하지 않고, Backend `/api/v1/auth/login` 응답에서 access_token과 refresh_token을 받습니다.

### 11.2 Login 응답에서 token 추출

Git Bash / Linux에서 `jq`가 있으면 아래처럼 추출할 수 있습니다.

```bash
LOGIN_RESPONSE='<여기에_/auth/login_응답_JSON_전체를_붙여넣기>'

echo "$LOGIN_RESPONSE" | jq -r '.data.access_token'
echo "$LOGIN_RESPONSE" | jq -r '.data.refresh_token'

export ACCESS_TOKEN=$(echo "$LOGIN_RESPONSE" | jq -r '.data.access_token')
export REFRESH_TOKEN=$(echo "$LOGIN_RESPONSE" | jq -r '.data.refresh_token')
```

`jq`가 없으면 Python으로 추출할 수 있습니다.

```bash
export LOGIN_RESPONSE='<여기에_/auth/login_응답_JSON_전체를_붙여넣기>'

python - <<'PY'
import os, json

response = os.getenv("LOGIN_RESPONSE")
if not response:
    raise SystemExit("LOGIN_RESPONSE 환경변수를 먼저 설정해야 합니다.")

data = json.loads(response)["data"]

print("ACCESS_TOKEN=" + data["access_token"])
print("REFRESH_TOKEN=" + data["refresh_token"])
PY
```

PowerShell:

```powershell
$loginResponse = '<여기에_/auth/login_응답_JSON_전체를_붙여넣기>' | ConvertFrom-Json

$env:ACCESS_TOKEN = $loginResponse.data.access_token
$env:REFRESH_TOKEN = $loginResponse.data.refresh_token
```

### 11.3 보호 API 호출

로그인 후 받은 access token은 보호 API 호출 시 `Authorization` 헤더에 넣습니다.

```text
Authorization: Bearer <access_token>
```

현재 사용자 정보 확인:

```bash
curl https://api.ssafywte.site/api/v1/auth/me \
  -H "Authorization: Bearer ${ACCESS_TOKEN}"
```

doctor 권한 확인:

```bash
curl https://api.ssafywte.site/api/v1/auth/doctor-only \
  -H "Authorization: Bearer ${ACCESS_TOKEN}"
```

patient 권한 확인:

```bash
curl https://api.ssafywte.site/api/v1/auth/patient-only \
  -H "Authorization: Bearer ${ACCESS_TOKEN}"
```

예상 결과:

- doctor token -> `/doctor-only` 200
- doctor token -> `/patient-only` 403
- patient token -> `/patient-only` 200
- patient token -> `/doctor-only` 403

---

## 12. Refresh Token으로 Access Token 재발급

access token이 만료되면 refresh token으로 새 access token을 발급받습니다.

```bash
curl -X POST https://api.ssafywte.site/api/v1/auth/refresh \
  -H "Content-Type: application/json" \
  -d "{
    \"refresh_token\": \"${REFRESH_TOKEN}\"
  }"
```

성공 응답에는 새 `access_token`과 `refresh_token`이 포함됩니다.

---

## 13. Logout 처리

로그아웃은 refresh token을 Keycloak logout endpoint에 전달해서 해당 로그인 세션의 refresh token을 무효화하는 방식입니다.

```bash
curl -X POST https://api.ssafywte.site/api/v1/auth/logout \
  -H "Content-Type: application/json" \
  -d "{
    \"refresh_token\": \"${REFRESH_TOKEN}\"
  }"
```

성공 응답:

```json
{
  "status": "success",
  "message": "로그아웃 성공",
  "data": null
}
```

로그아웃 후 같은 refresh token으로 `/api/v1/auth/refresh`를 다시 호출하면 실패해야 합니다.

```bash
curl -X POST https://api.ssafywte.site/api/v1/auth/refresh \
  -H "Content-Type: application/json" \
  -d "{
    \"refresh_token\": \"${REFRESH_TOKEN}\"
  }"
```

예상 결과:

```text
401 Unauthorized
```

---

## 14. 자주 발생하는 오류

### 14.1 Redirect URI 불일치

증상:

```text
Invalid redirect_uri
Redirect URI가 일치하지 않습니다.
```

원인:

- `/authorize-url`에 전달한 `redirect_uri`
- `/login`에 전달한 `redirect_uri`
- Keycloak client에 등록된 redirect URI

위 세 값이 서로 다릅니다.

해결:

```text
세 곳의 redirect_uri를 완전히 동일하게 맞춥니다.
```

### 14.2 invalid_grant

원인:

- authorization code가 만료됨
- 이미 사용한 code를 다시 사용함
- `code_verifier`가 최초 `code_challenge`와 매칭되지 않음
- `redirect_uri`가 code 발급 시점과 다름

해결:

```text
PKCE 값을 새로 만들고 authorize-url부터 다시 진행합니다.
```

### 14.3 사용자 profile을 찾을 수 없음

원인:

```text
Keycloak user의 sub 값이 DB doctor.keycloak_id 또는 patient.keycloak_id에 없음
```

해결:

```text
seed_auth_profiles.py를 올바른 sub 값으로 다시 실행합니다.
```

### 14.4 401 Unauthorized

원인:

- Authorization 헤더 없음
- Bearer 형식 아님
- access token 만료
- issuer / audience / azp 불일치
- JWT 서명 검증 실패

해결:

```text
새로 로그인하거나 refresh token으로 access token을 재발급받습니다.
```

### 14.5 403 Forbidden

원인:

```text
JWT는 유효하지만 필요한 role이 없음
```

예시:

- doctor token으로 `/patient-only` 호출
- patient token으로 `/doctor-only` 호출

---

## 15. 프론트 연동 시 주의사항

- `redirect_uri`는 Keycloak client 설정과 완전히 동일해야 합니다.
- 프론트 도메인은 Backend의 `CORS_ALLOWED_ORIGINS`에 추가되어야 합니다.
- 보호 API 호출 시 access token을 `Authorization` 헤더에 넣어야 합니다.
- refresh token은 access token보다 오래 살아 있으므로 안전하게 저장해야 합니다.
- logout 시에는 refresh token을 `/api/v1/auth/logout`에 전달해야 합니다.

보호 API 호출 예시:

```text
Authorization: Bearer <access_token>
```

---

## 16. 서버 검증 예시 결과

현재 서버 테스트 환경에서 확인한 결과는 다음과 같습니다.

- seed script 실행 완료
- doctor row 생성 또는 기존 row 확인
- patient row 생성 또는 기존 row 확인
- doctor login 성공
- patient login 성공
- DB profile 매핑 정상 동작 확인

---

## 17. 결론

현재 Auth 구조는 다음 상태입니다.

- Keycloak OIDC + PKCE 기반 로그인 연동 구현 완료
- Backend `/api/v1/auth/login`을 통한 token 교환 및 DB profile 매핑 구현 완료
- `/api/v1/auth/refresh`로 token 갱신 가능
- `/api/v1/auth/logout`으로 Keycloak 세션 무효화 가능
- `/api/v1/auth/me`로 현재 Bearer token 검증 가능
- doctor / patient role 기반 접근 제어 검증 가능

프론트엔드는 이 문서를 기준으로 Keycloak 로그인 흐름과 Backend Auth Adapter API를 연동하면 됩니다.
