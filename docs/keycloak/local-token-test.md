# Keycloak Local Token Issuance Test

## 1. 목적

로컬 개발 환경에서 Keycloak `oceansbio` Realm을 구성하고, 테스트 사용자 계정으로 access token을 발급받아 JWT payload에 사용자 Role이 포함되는지 확인한다.

본 문서는 FastAPI 보호 API 연동 전, Keycloak 인증 구성이 정상 동작하는지 검증하기 위한 로컬 테스트 절차를 정리한다.

---

## 2. 테스트 환경

| 항목 | 값 |
|---|---|
| Keycloak URL | `http://127.0.0.1:8080` |
| Realm | `oceansbio` |
| Backend Client | `oceansbio-backend` |
| Windows/Test Client | `oceansbio-windows` |
| PostgreSQL DB | `oceans_db` |
| Redis | `127.0.0.1:6379` |
| FastAPI URL | `http://127.0.0.1:8000` |

---

## 3. Docker 컨테이너 실행 확인

Docker Compose로 로컬 인프라를 실행한다.

```bash
docker compose -f docker-compose-local.yml --env-file .env up -d
```

컨테이너 상태를 확인한다.

```bash
docker compose -f docker-compose-local.yml ps
```

Keycloak 컨테이너가 아래와 같이 실행 중이어야 한다.

```text
caredio-keycloak   Up   0.0.0.0:8080->8080/tcp
```

---

## 4. Keycloak Schema 생성 이슈 해결

초기 실행 시 Keycloak 로그에서 아래 오류가 발생했다.

```text
ERROR: schema "keycloak" does not exist
```

원인은 Keycloak이 PostgreSQL의 `keycloak` schema에 내부 테이블을 생성하려 했으나, 해당 schema가 존재하지 않았기 때문이다.

DataGrip 또는 SQL Console에서 `oceans_db`에 접속한 뒤 아래 SQL을 실행한다.

```sql
CREATE SCHEMA IF NOT EXISTS keycloak AUTHORIZATION oceansbio;
```

이후 Keycloak 컨테이너를 재시작한다.

```bash
docker compose -f docker-compose-local.yml restart keycloak
```

Keycloak 로그에서 아래와 같은 정상 기동 로그를 확인한다.

```text
Keycloak started
Listening on: http://0.0.0.0:8080
```

---

## 5. oceansbio Realm 생성

Keycloak Admin Console에 접속한다.

```text
http://127.0.0.1:8080/admin
```

`master` Realm이 아닌 별도의 프로젝트 Realm을 생성한다.

| 항목 | 값 |
|---|---|
| Realm name | `oceansbio` |

Realm 생성 후 OIDC 설정 endpoint를 확인한다.

```powershell
Invoke-RestMethod "http://127.0.0.1:8080/realms/oceansbio/.well-known/openid-configuration"
```

정상 응답에서 아래 값을 확인한다.

```text
issuer : http://127.0.0.1:8080/realms/oceansbio
```

---

## 6. Client 설정

### 6.1 `oceansbio-backend`

FastAPI 백엔드 API 서버용 client이다.

| 항목 | 값 |
|---|---|
| Client ID | `oceansbio-backend` |
| Client authentication | `On` |
| Authorization | `Off` |
| Standard flow | `Off` |
| Direct access grants | `Off` |
| Service accounts roles | `Off` |

생성 후 `Credentials` 탭에서 Client Secret을 확인하고 `.env`에 반영한다.

```env
KEYCLOAK_BACKEND_CLIENT_ID=oceansbio-backend
KEYCLOAK_BACKEND_CLIENT_SECRET=<KEYCLOAK_BACKEND_CLIENT_SECRET>
```

> 실제 secret 값은 Git에 커밋하지 않는다.

---

### 6.2 `oceansbio-windows`

Windows 앱 및 로컬 토큰 발급 테스트용 client이다.

| 항목 | 값 |
|---|---|
| Client ID | `oceansbio-windows` |
| Client authentication | `Off` |
| Authorization | `Off` |
| Standard flow | `On` |
| Direct access grants | `On` |
| Implicit flow | `Off` |
| Service accounts roles | `Off` |

Redirect URI:

```text
http://127.0.0.1:49152/callback
http://127.0.0.1:8000/*
```

Web origins:

```text
http://127.0.0.1:8000
http://127.0.0.1:49152
```

---

## 7. Realm Role 설정

`oceansbio` Realm에 아래 Realm Role을 생성한다.

| Role | 설명 |
|---|---|
| `doctor` | 의료진 사용자 Role |
| `patient` | 환자 사용자 Role |

Keycloak 기본 Role은 삭제하지 않는다.

```text
default-roles-oceansbio
offline_access
uma_authorization
```

---

## 8. 테스트 사용자 생성

### 8.1 `doctor_test`

| 항목 | 값 |
|---|---|
| Username | `doctor_test` |
| Email | `doctor_test@example.com` |
| First name | `Doctor` |
| Last name | `Test` |
| Email verified | `Yes` |
| Enabled | `On` |
| Required user actions | 비어 있어야 함 |
| Password | `<LOCAL_TEST_PASSWORD>` |
| Temporary password | `Off` |
| Assigned role | `doctor` |

### 8.2 `patient_test`

| 항목 | 값 |
|---|---|
| Username | `patient_test` |
| Email | `patient_test@example.com` |
| First name | `Patient` |
| Last name | `Test` |
| Email verified | `Yes` |
| Enabled | `On` |
| Required user actions | 비어 있어야 함 |
| Password | `<LOCAL_TEST_PASSWORD>` |
| Temporary password | `Off` |
| Assigned role | `patient` |

> `Email`, `First name`, `Last name`, `Email verified`, `Required user actions`, `Temporary password` 설정이 맞지 않으면 토큰 발급 시 `Account is not fully set up` 오류가 발생할 수 있다.

---

## 9. Access Token 발급 테스트

### 9.1 `doctor_test` 토큰 발급

PowerShell에서 `doctor_test` 계정으로 access token을 발급한다.

```powershell
$doctorTokenResponse = Invoke-RestMethod `
  -Method Post `
  -Uri "http://127.0.0.1:8080/realms/oceansbio/protocol/openid-connect/token" `
  -ContentType "application/x-www-form-urlencoded" `
  -Body @{
    grant_type = "password"
    client_id  = "oceansbio-windows"
    username   = "doctor_test"
    password   = "<LOCAL_TEST_PASSWORD>"
  }
```

응답 요약을 확인한다.

```powershell
$doctorTokenResponse | Select-Object token_type, expires_in, refresh_expires_in, scope
```

정상 결과 예시:

```text
token_type expires_in refresh_expires_in scope
---------- ---------- ------------------ -----
Bearer            300               1800 email profile
```

Access token을 출력한다.

```powershell
$doctorTokenResponse.access_token
```

---

### 9.2 `patient_test` 토큰 발급

PowerShell에서 `patient_test` 계정으로 access token을 발급한다.

```powershell
$patientTokenResponse = Invoke-RestMethod `
  -Method Post `
  -Uri "http://127.0.0.1:8080/realms/oceansbio/protocol/openid-connect/token" `
  -ContentType "application/x-www-form-urlencoded" `
  -Body @{
    grant_type = "password"
    client_id  = "oceansbio-windows"
    username   = "patient_test"
    password   = "<LOCAL_TEST_PASSWORD>"
  }
```

응답 요약을 확인한다.

```powershell
$patientTokenResponse | Select-Object token_type, expires_in, refresh_expires_in, scope
```

정상 결과 예시:

```text
token_type expires_in refresh_expires_in scope
---------- ---------- ------------------ -----
Bearer            300               1800 email profile
```

Access token을 출력한다.

```powershell
$patientTokenResponse.access_token
```

---

## 10. JWT Payload 확인

Access token은 `header.payload.signature` 구조이므로 payload를 Base64 디코딩해 Role claim을 확인한다.

### 10.1 `doctor_test` Role 확인

```powershell
$payload = $doctorTokenResponse.access_token.Split('.')[1]
$payload = $payload.Replace('-', '+').Replace('_', '/')
switch ($payload.Length % 4) {
  2 { $payload += '==' }
  3 { $payload += '=' }
}
$json = [System.Text.Encoding]::UTF8.GetString([System.Convert]::FromBase64String($payload))
$claims = $json | ConvertFrom-Json
$claims.realm_access.roles
```

정상 결과 예시:

```text
doctor
offline_access
default-roles-oceansbio
uma_authorization
```

확인한 주요 claim 예시:

```json
{
  "iss": "http://127.0.0.1:8080/realms/oceansbio",
  "azp": "oceansbio-windows",
  "preferred_username": "doctor_test",
  "email": "doctor_test@example.com",
  "realm_access": {
    "roles": [
      "doctor",
      "offline_access",
      "default-roles-oceansbio",
      "uma_authorization"
    ]
  }
}
```

---

### 10.2 `patient_test` Role 확인

```powershell
$payload = $patientTokenResponse.access_token.Split('.')[1]
$payload = $payload.Replace('-', '+').Replace('_', '/')
switch ($payload.Length % 4) {
  2 { $payload += '==' }
  3 { $payload += '=' }
}
$json = [System.Text.Encoding]::UTF8.GetString([System.Convert]::FromBase64String($payload))
$claims = $json | ConvertFrom-Json
$claims.realm_access.roles
```

정상 결과 예시:

```text
patient
offline_access
default-roles-oceansbio
uma_authorization
```

확인한 주요 claim 예시:

```json
{
  "iss": "http://127.0.0.1:8080/realms/oceansbio",
  "azp": "oceansbio-windows",
  "preferred_username": "patient_test",
  "email": "patient_test@example.com",
  "realm_access": {
    "roles": [
      "patient",
      "offline_access",
      "default-roles-oceansbio",
      "uma_authorization"
    ]
  }
}
```

---

## 11. 확인 결과

아래 항목을 확인했다.

- Keycloak 컨테이너 정상 실행
- `keycloak` schema 누락 이슈 해결
- `oceansbio` Realm 생성
- `oceansbio-backend` client 생성
- `oceansbio-windows` client 생성
- `doctor`, `patient` Realm Role 생성
- `doctor_test`, `patient_test` 테스트 사용자 생성
- `doctor_test` 사용자에 `doctor` Role 매핑
- `patient_test` 사용자에 `patient` Role 매핑
- `doctor_test` 계정으로 access token 발급 성공
- `patient_test` 계정으로 access token 발급 성공
- JWT payload에 `doctor` Role 포함 확인
- JWT payload에 `patient` Role 포함 확인

---

## 12. 트러블슈팅

### 12.1 `Realm does not exist`

오류:

```text
Realm does not exist
```

원인:

```text
Keycloak 서버는 실행 중이지만 oceansbio Realm이 생성되지 않은 상태
```

해결:

```text
Keycloak Admin Console에서 oceansbio Realm 생성
```

---

### 12.2 `Account is not fully set up`

오류:

```text
invalid_grant
Account is not fully set up
```

원인:

```text
사용자 프로필 필수값이 비어 있거나 Required user actions가 남아 있는 상태
```

해결:

```text
Email, First name, Last name 입력
Email verified = Yes
Required user actions 비우기
Password Temporary = Off
```

---

### 12.3 `unauthorized_client`

원인:

```text
oceansbio-windows client에서 Direct access grants가 꺼져 있음
```

해결:

```text
Client settings에서 Direct access grants = On
```

---

## 13. 다음 작업

- FastAPI JWT 검증 dependency 구현
- Swagger Authorize에서 Bearer token 적용
- `doctor` / `patient` Role 기반 접근 제어 테스트
- 보호 API 예시 endpoint 추가 검토

---

## 14. FastAPI JWT 검증 구현

발급된 access token을 FastAPI에서 검증하고, Role 기반 접근 제어를 적용한다.

### 14.1 추가 패키지 설치

```powershell
pip install httpx python-jose[cryptography]
```

### 14.2 환경변수 추가 (`.env`)

```env
KEYCLOAK_ISSUER_URL=http://127.0.0.1:8080/realms/oceansbio
KEYCLOAK_JWKS_URL=http://127.0.0.1:8080/realms/oceansbio/protocol/openid-connect/certs
```

`packages/core/config.py`에 동일 필드를 추가한다.

```python
KEYCLOAK_ISSUER_URL: str
KEYCLOAK_JWKS_URL: str
```

### 14.3 구현 파일

| 파일 | 역할 |
|---|---|
| `packages/core/security.py` | Keycloak JWKS fetch + 캐싱, RS256 서명/issuer/exp 검증 |
| `packages/core/dependencies.py` | `get_current_user`, `require_doctor`, `require_patient` 의존성 |
| `fast_api/api/v1/auth.py` | `/auth/me`, `/auth/doctor-only`, `/auth/patient-only` 검증 endpoint |
| `fast_api/api/v1/routers.py` | `auth.router`를 `router_v1`에 등록 |

### 14.4 검증 방식

- 매 요청마다 Keycloak introspection 호출 대신, JWKS 공개키를 서버 메모리에 캐싱하여 로컬 RS256 서명 검증
- 검증 항목: 서명, issuer, exp
- `realm_access.roles`에서 `doctor` / `patient` Role 추출하여 권한 분기

---

## 15. 보호 Endpoint 검증 결과

FastAPI 서버를 실행한다.

```powershell
python -m dotenv run -- python -m uvicorn fast_api.main:app --reload
```

Swagger에서 `/api/v1/auth/me`, `/api/v1/auth/doctor-only`, `/api/v1/auth/patient-only` endpoint 확인.

### 15.1 doctor_test 토큰으로 검증

| Endpoint | 기대 결과 | 실제 결과 |
|---|---|---|
| `GET /api/v1/auth/me` | 200 OK + 사용자 정보 | ✅ 200 OK |
| `GET /api/v1/auth/doctor-only` | 200 OK | ✅ 200 OK |
| `GET /api/v1/auth/patient-only` | 403 Forbidden | ✅ 403 (`Patient role required`) |

응답 예시:

```text
sub_id   : bb59ccc7-5a5e-4ec0-af16-4a51bfd388df
username : doctor_test
email    : doctor_test@example.com
roles    : {doctor, offline_access, default-roles-oceansbio, uma_authorization}
```

### 15.2 patient_test 토큰으로 검증

| Endpoint | 기대 결과 | 실제 결과 |
|---|---|---|
| `GET /api/v1/auth/me` | 200 OK + 사용자 정보 | ✅ 200 OK |
| `GET /api/v1/auth/patient-only` | 200 OK | ✅ 200 OK |
| `GET /api/v1/auth/doctor-only` | 403 Forbidden | ✅ 403 (`Doctor role required`) |

PowerShell 예시 (상태 코드 확인):

```powershell
try {
    Invoke-RestMethod -Uri "http://127.0.0.1:8000/api/v1/auth/doctor-only" `
      -Headers @{ Authorization = "Bearer $patientToken" }
} catch {
    $_.Exception.Response.StatusCode.value__
}
```

결과: `403`

---

## 16. 검증 완료 항목

- FastAPI JWT 검증 dependency 구현
- Keycloak JWKS 기반 RS256 서명 검증
- issuer / exp 검증
- `realm_access.roles` 추출
- `/auth/me` 사용자 정보 반환 확인
- `/auth/doctor-only` doctor Role 검증 (200 / 403)
- `/auth/patient-only` patient Role 검증 (200 / 403)
- doctor_test 토큰으로 patient-only 호출 시 403 반환 확인
- patient_test 토큰으로 doctor-only 호출 시 403 반환 확인

> 본 검증으로 SRS 요구사항 SEC-005 (Role 기반 접근 제어) 및 TC-API-002, TC-SEC-008의 1차 검증 근거를 확보했다.

---

## 17. 다음 작업

- DB 마이그레이션 (Alembic) 세팅
- `recording`, `ecg_signal`, `ecg_feature`, `ecg_predict`, `audit` 테이블 생성
- `POST /recording/start`, `POST /ecg/signal`, `POST /recording/finish` endpoint 구현
- ECG payload Hash 검증 로직
- Redis 신호 버퍼 저장 로직