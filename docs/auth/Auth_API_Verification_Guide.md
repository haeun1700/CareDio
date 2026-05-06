> Deprecated.
> 이 문서는 백엔드가 Keycloak authorize/token/refresh/logout 흐름을 감싸는 Backend Auth Adapter 방식 검증용 문서이다.
> 현재 기본 인증 구조는 프론트가 Keycloak OIDC API를 직접 호출하고, 백엔드는 Resource Server로서 JWT 검증과 Role 기반 접근 제어만 담당하는 A안으로 전환한다.
> 백엔드 인증 검증은 `Backend_Resource_Server_Verification_Guide.md`를 기준으로 한다.

---

# Auth API 검증 및 Keycloak 연동 가이드

## 1. 문서 목적

본 문서는 OceansBio 프로젝트의 Keycloak OIDC 기반 Auth API 검증 절차와 팀 내 연동 기준을 정리한다.

특히 다음 내용을 명확히 한다.

- Swagger 기반 Auth API 검증 절차
- `/authorize-url`, `/login`, `/refresh`, `/logout`, `/me`, `*-only` API의 역할
- 왜 백엔드에 `/auth/login` API가 존재하는지
- Keycloak에서 제공하는 API를 사용하지 않는 것이 아니라, 왜 프론트에서 직접 호출하지 않고 백엔드 API로 감싸는지
- 서버 장애 또는 Keycloak 설정 오류 발생 시 판단 기준

---

## 2. 현재 Auth 구조 요약

본 프로젝트의 인증 주체는 **Keycloak**이다.

FastAPI 백엔드는 자체적으로 ID/PW를 검증하거나 토큰을 발급하는 인증 서버가 아니다.  
FastAPI의 `/auth/*` API는 Keycloak OIDC 흐름을 프로젝트 구조에 맞게 연결하는 **Backend Auth Adapter** 또는 **Auth Facade** 역할을 한다.

즉 구조는 다음과 같다.

```text
Flutter Client / Swagger
        |
        | 1. /auth/authorize-url 요청
        v
FastAPI Auth API
        |
        | 2. Keycloak authorization endpoint URL 생성
        v
Keycloak Login Page
        |
        | 3. 로그인 성공 후 authorization code 발급
        v
Client / Swagger
        |
        | 4. /auth/login 으로 code + code_verifier 전달
        v
FastAPI Auth API
        |
        | 5. Keycloak token endpoint 호출
        v
Keycloak
        |
        | 6. access_token / refresh_token 발급
        v
FastAPI Auth API
        |
        | 7. 프로젝트 공통 응답 형태로 client에 반환
        v
Client
```

중요한 점은 다음과 같다.

```text
Keycloak API를 사용하지 않는 것이 아니다.
Keycloak API를 프론트에서 직접 호출하지 않고,
FastAPI Auth API가 중간에서 호출하도록 감싼 구조이다.
```

---

## 3. 왜 `/auth/login` API가 있는가

### 3.1 결론

`/auth/login`은 사용자의 ID/PW를 직접 검증하는 API가 아니다.

이 API의 실제 역할은 다음과 같다.

```text
Authorization Code + PKCE Flow에서
Keycloak이 발급한 authorization code를
Keycloak token endpoint에 전달하여
access_token / refresh_token으로 교환하는 API
```

즉 `/auth/login`이라는 이름 때문에 일반적인 자체 로그인 API처럼 보이지만, 실제로는 다음 역할에 가깝다.

```text
/auth/login
= Keycloak authorization code exchange adapter
= code -> token 교환 API
```

---

### 3.2 `/auth/login`이 하는 일

`/auth/login`은 일반적으로 아래 값을 받는다.

```json
{
  "code": "Keycloak이 발급한 authorization code",
  "redirect_uri": "code 발급 시 사용한 redirect_uri",
  "code_verifier": "PKCE 검증용 code_verifier"
}
```

그리고 백엔드에서 Keycloak의 token endpoint를 호출한다.

```text
POST /realms/oceansbio/protocol/openid-connect/token
```

Keycloak이 검증하는 항목은 다음과 같다.

| 항목 | 설명 |
|---|---|
| `code` | Keycloak이 발급한 1회용 authorization code |
| `redirect_uri` | code 발급 때 사용한 redirect_uri와 완전히 동일해야 함 |
| `code_verifier` | `/authorize-url` 단계의 `code_challenge`와 쌍이 맞아야 함 |
| `client_id` | Keycloak client ID |
| `grant_type` | `authorization_code` |

검증이 성공하면 Keycloak은 다음 토큰을 발급한다.

```text
access_token
refresh_token
id_token
token_type
expires_in
```

---

## 4. 그러면 왜 프론트에서 Keycloak API를 직접 호출하지 않는가

### 4.1 먼저 정확히 정리할 점

프론트에서 Keycloak API를 직접 호출하는 방식도 가능하다.

특히 Flutter Windows / Android 같은 네이티브 또는 데스크톱 앱은 보통 **Public Client + PKCE** 방식으로 Keycloak과 직접 연동할 수 있다.

따라서 아래 표현은 부정확하다.

```text
Keycloak API를 사용하지 않기 위해 백엔드 Auth API를 만들었다.
```

정확한 표현은 다음과 같다.

```text
Keycloak API는 사용한다.
다만 프로젝트에서는 프론트가 직접 Keycloak token/refresh/logout endpoint를 호출하지 않고,
FastAPI Auth API가 이를 감싸서 호출하도록 구성했다.
```

---

### 4.2 백엔드 Auth API를 둔 이유

백엔드 Auth API를 둔 이유는 “Keycloak 기능이 부족해서”가 아니다.  
프로젝트 공통 처리와 서버 측 통제 지점을 만들기 위해서이다.

주요 이유는 다음과 같다.

| 이유 | 설명 |
|---|---|
| 응답 형식 통일 | Keycloak 원본 응답을 그대로 프론트에 노출하지 않고 프로젝트 공통 응답 형식으로 정리 가능 |
| 에러 처리 통일 | Keycloak 오류를 프로젝트 표준 에러 코드와 메시지로 변환 가능 |
| doctor/patient DB 매핑 | Keycloak `sub`를 내부 `doctor`, `patient` 테이블과 연결 가능 |
| Role 기반 분기 기준 정리 | `realm_access.roles`에서 `doctor`, `patient`만 추출해 프로젝트 기준으로 사용 가능 |
| Audit Log 연계 | 로그인, 갱신, 로그아웃 실패/성공 이벤트를 audit DB에 남길 수 있음 |
| 프론트 결합도 감소 | 프론트가 Keycloak endpoint, realm, token 요청 세부사항을 덜 알도록 만들 수 있음 |
| 배포 환경 차이 흡수 | Windows, Android, Swagger 테스트 등 redirect_uri 차이를 백엔드 정책으로 관리 가능 |
| 추후 BFF 구조 확장 가능 | 향후 백엔드가 토큰을 직접 보관하고 세션 쿠키 기반으로 전환할 여지를 남김 |

---

## 5. 보안 관점에서 오해하면 안 되는 점

### 5.1 백엔드 `/auth/login`이 있다고 해서 토큰 탈취 위험이 완전히 사라지는 것은 아니다

현재 구조에서 `/auth/login`이 access_token과 refresh_token을 다시 클라이언트에 반환한다면, 결국 클라이언트는 토큰을 보관해야 한다.

즉 다음이 사실이다.

```text
백엔드가 code 교환을 대신해도,
토큰을 클라이언트에 반환하는 구조라면
클라이언트 토큰 보관 리스크는 여전히 존재한다.
```

따라서 `/auth/login`의 보안상 의미를 과장하면 안 된다.

부정확한 설명:

```text
프론트가 Keycloak을 직접 호출하면 토큰이 탈취되므로,
백엔드 login API를 만들었다.
```

더 정확한 설명:

```text
프론트 직접 Keycloak 연동도 OIDC PKCE 표준 방식으로 가능하다.
다만 본 프로젝트에서는 공통 응답, 에러 처리, Role/Profile 매핑, Audit Log 연계를 위해
백엔드 Auth Adapter를 두었다.
```

---

### 5.2 진짜 보안 경계는 보호 API의 JWT 검증이다

Auth에서 가장 중요한 서버 측 보안 경계는 다음이다.

```text
FastAPI 보호 API가 매 요청마다 Bearer Access Token을 검증하는 것
```

검증 항목은 다음과 같다.

| 검증 항목 | 설명 |
|---|---|
| 서명 검증 | Keycloak JWKS 공개키로 RS256 서명 검증 |
| issuer 검증 | 토큰 발급자가 `https://auth.ssafywte.site/realms/oceansbio`인지 확인 |
| audience 검증 | 토큰이 우리 client/API 대상으로 발급되었는지 확인 |
| exp 검증 | 만료된 토큰 거부 |
| role 검증 | `doctor`, `patient` 권한 확인 |
| key rotation 대응 | kid 불일치 시 JWKS 재조회 후 재검증 |

즉 `/auth/login`보다 더 중요한 것은 다음이다.

```text
/me
/doctor-only
/patient-only
기타 보호 API에서 JWT 검증과 Role 기반 접근 제어가 정상 동작하는지
```

---

## 6. 왜 매 요청마다 Keycloak API를 호출하지 않는가

Access Token이 JWT라면 매 요청마다 Keycloak에 introspection 요청을 보낼 필요가 없다.

일반적인 구조는 다음과 같다.

```text
1. Keycloak에서 JWT 발급
2. FastAPI가 Keycloak JWKS 공개키를 캐싱
3. FastAPI가 로컬에서 JWT 서명/만료/issuer/audience 검증
4. Role 기반 접근 제어 수행
```

이렇게 하는 이유는 다음과 같다.

| 이유 | 설명 |
|---|---|
| 성능 | 매 API 요청마다 Keycloak 호출 시 병목 발생 |
| 가용성 | Keycloak이 잠깐 느려져도 이미 받은 JWT 검증은 가능 |
| 표준 JWT 방식 | JWT는 자체 검증 가능한 토큰 형식 |
| 장애 격리 | 보호 API가 Keycloak 네트워크 호출에 과도하게 의존하지 않음 |

따라서 본 프로젝트에서 보호 API는 다음 방식이 적절하다.

```text
매 요청마다 Keycloak introspection API 호출 X
JWKS 캐싱 기반 로컬 JWT 검증 O
```

---

## 7. 멘토링 질문 대응용 설명

### 질문 1. “Keycloak에서 로그인 기능을 제공하는데 왜 백엔드 `/auth/login` API를 만들었나요?”

답변:

```text
Keycloak을 대체하려고 만든 API는 아닙니다.

본 프로젝트의 인증 주체는 Keycloak이고,
백엔드 `/auth/login`은 Keycloak Authorization Code + PKCE Flow에서
authorization code를 token으로 교환하는 Backend Auth Adapter 역할입니다.

이 API를 둔 이유는 Keycloak 응답을 프로젝트 공통 응답 형식으로 정리하고,
doctor/patient 내부 DB profile 매핑, Role 추출, 에러 처리 표준화,
추후 audit log 기록과 연결하기 위해서입니다.

프론트가 Keycloak을 직접 호출하는 방식도 가능하지만,
이번 프로젝트에서는 인증 흐름을 백엔드에서 한 번 감싸서
팀 공통 처리 지점을 두는 구조를 선택했습니다.
```

---

### 질문 2. “그럼 Keycloak에서 제공하는 API를 사용하지 않는 건가요?”

답변:

```text
아닙니다. Keycloak API를 사용합니다.

다만 프론트가 Keycloak token endpoint, refresh endpoint, logout endpoint를 직접 호출하지 않고,
FastAPI의 `/auth/login`, `/auth/refresh`, `/auth/logout`이 내부에서 Keycloak API를 호출하는 구조입니다.

즉 Keycloak을 사용하지 않는 것이 아니라,
Keycloak API를 백엔드에서 감싸서 프로젝트 표준 응답, 에러 처리, audit 연계가 가능하도록 만든 구조입니다.
```

---

### 질문 3. “프론트에서 직접 Keycloak 연동하면 안 되나요?”

답변:

```text
가능합니다.

Flutter 같은 Public Client에서는 Authorization Code + PKCE 방식으로
프론트가 직접 Keycloak과 연동하는 구조도 표준적인 방식입니다.

다만 어떤 방식을 선택하더라도 보호 API에서는 반드시
JWT 서명 검증, issuer 검증, audience 검증, 만료 검증, Role 기반 접근 제어가 필요합니다.

따라서 프론트 직접 연동 방식과 백엔드 Auth Adapter 방식은 선택지의 차이이고,
보호 API의 JWT 검증은 반드시 유지되어야 하는 보안 경계입니다.
```

---

### 질문 4. “백엔드 `/auth/login`을 만들면 보안적으로 더 안전한가요?”

답변:

```text
무조건 더 안전하다고 말하기는 어렵습니다.

현재처럼 백엔드가 token을 발급받은 뒤 다시 클라이언트에 반환한다면,
클라이언트는 여전히 access_token과 refresh_token을 보관해야 합니다.

따라서 보안상 핵심은 `/auth/login` 존재 여부가 아니라,
PKCE 적용, TLS 적용, refresh token 관리, logout 처리,
그리고 보호 API의 JWT 검증과 Role 기반 접근 제어입니다.

백엔드 Auth API의 장점은 보안 만능 해결책이라기보다는
프로젝트 공통 처리, profile 매핑, audit log 연계, 에러 표준화에 있습니다.
```

---

## 8. Auth API 역할 정리

| API | 역할 | Keycloak 연동 여부 |
|---|---|---|
| `GET /api/v1/auth/authorize-url` | Keycloak 로그인 URL 생성 | authorization endpoint URL 생성 |
| `POST /api/v1/auth/login` | authorization code를 token으로 교환 | token endpoint 호출 |
| `POST /api/v1/auth/refresh` | refresh token으로 access token 재발급 | token endpoint 호출 |
| `POST /api/v1/auth/logout` | refresh token 무효화 / 로그아웃 처리 | logout endpoint 호출 |
| `GET /api/v1/auth/me` | 현재 토큰 사용자 정보 확인 | Keycloak 직접 호출 X, JWT 로컬 검증 |
| `GET /api/v1/auth/doctor-only` | doctor Role 접근 확인 | Keycloak 직접 호출 X, JWT 로컬 검증 |
| `GET /api/v1/auth/patient-only` | patient Role 접근 확인 | Keycloak 직접 호출 X, JWT 로컬 검증 |

---

## 9. Swagger 검증 기준

Swagger URL:

```text
https://api.ssafywte.site/docs
```

API Base URL:

```text
https://api.ssafywte.site
```

Keycloak URL:

```text
https://auth.ssafywte.site
```

Swagger 수동 검증용 Redirect URI:

```text
http://127.0.0.1:49152/callback
```

주의:

```text
localhost와 127.0.0.1은 다르다.
포트가 다르면 다르다.
path가 다르면 다르다.
마지막 / 유무도 가능하면 동일하게 맞춘다.
```

---

## 10. PKCE 값 생성

Swagger 테스트 전 매번 새 PKCE 값을 생성한다.

```bash
python - <<'PY'
import secrets, hashlib, base64

verifier = secrets.token_urlsafe(64)
challenge = base64.urlsafe_b64encode(
    hashlib.sha256(verifier.encode()).digest()
).rstrip(b"=").decode()

print("CODE_VERIFIER=" + verifier)
print("CODE_CHALLENGE=" + challenge)
PY
```

사용 위치:

| 값 | 사용 API |
|---|---|
| `CODE_CHALLENGE` | `/authorize-url` |
| `CODE_VERIFIER` | `/login` |

주의:

```text
CODE_CHALLENGE와 CODE_VERIFIER는 반드시 같은 세트여야 한다.
새로 challenge를 만들었으면 verifier도 새로 만든 값을 사용해야 한다.
이전 값을 섞으면 login에서 실패한다.
```

---

## 11. Swagger 테스트 절차

### 11.1 `/authorize-url`

Endpoint:

```text
GET /api/v1/auth/authorize-url
```

Query Parameters:

| 이름 | 값 |
|---|---|
| `redirect_uri` | `http://127.0.0.1:49152/callback` |
| `code_challenge` | 새로 생성한 `CODE_CHALLENGE` |

기대 결과:

```text
Code 200
```

응답 예시:

```json
{
  "authorization_url": "https://auth.ssafywte.site/realms/oceansbio/protocol/openid-connect/auth?response_type=code&client_id=oceansbio-windows&redirect_uri=http%3A%2F%2F127.0.0.1%3A49152%2Fcallback&scope=openid+email+profile&code_challenge=...&code_challenge_method=S256"
}
```

캡처 기준:

```text
GET /authorize-url
Code 200
authorization_url 생성 확인
code_challenge_method=S256 확인
```

---

### 11.2 Keycloak 로그인

`authorization_url`을 브라우저 새 탭에서 연다.

Keycloak 로그인 페이지가 뜨면 doctor 또는 patient 계정으로 로그인한다.

로그인 성공 후 브라우저가 아래 주소로 이동한다.

```text
http://127.0.0.1:49152/callback?code=...&session_state=...
```

페이지가 연결 실패로 떠도 무방하다.

중요한 것은 주소창에 `code=`가 존재하는지이다.

복사할 값:

```text
code= 뒤의 authorization code 값
```

주의:

```text
Authorization Code는 짧게 만료된다.
Authorization Code는 1회용이다.
code를 복사한 뒤 바로 /login을 실행해야 한다.
```

---

### 11.3 `/login`

Endpoint:

```text
POST /api/v1/auth/login
```

Request Body:

```json
{
  "code": "브라우저 callback URL에서 복사한 authorization code",
  "redirect_uri": "http://127.0.0.1:49152/callback",
  "code_verifier": "PKCE 생성 시 나온 CODE_VERIFIER"
}
```

기대 결과:

```text
Code 200
```

응답에 포함되어야 하는 값:

```text
access_token
refresh_token
token_type
```

캡처 기준:

```text
POST /login
Code 200
access_token 발급 확인
refresh_token 발급 확인
```

토큰 값은 공유용 캡처에서 일부 가리는 것을 권장한다.

---

### 11.4 Swagger Authorize 설정

`/login` 응답의 `access_token`을 복사한다.

Swagger 우측 상단 `Authorize` 버튼을 클릭한 뒤 access token을 입력한다.

우선 다음 형태로 입력한다.

```text
eyJ...
```

만약 `/me` 호출 시 401이 발생하면 다음 형태로 다시 입력한다.

```text
Bearer eyJ...
```

---

## 12. Doctor 권한 검증

Doctor 계정으로 로그인한 access token을 Swagger Authorize에 등록한 뒤 테스트한다.

| API | 기대 결과 |
|---|---|
| `GET /api/v1/auth/me` | 200, roles에 `doctor` 포함 |
| `GET /api/v1/auth/doctor-only` | 200 |
| `GET /api/v1/auth/patient-only` | 403 |

`doctor token -> patient-only -> 403`은 실패가 아니라 정상이다.

의미:

```text
doctor Role은 doctor-only API에 접근 가능하고,
patient-only API에는 접근할 수 없어야 한다.
```

---

## 13. Patient 권한 검증

Patient 계정은 새 PKCE 세트를 생성해서 다시 로그인한다.

Patient access token을 Swagger Authorize에 등록한 뒤 테스트한다.

| API | 기대 결과 |
|---|---|
| `GET /api/v1/auth/me` | 200, roles에 `patient` 포함 |
| `GET /api/v1/auth/patient-only` | 200 |
| `GET /api/v1/auth/doctor-only` | 403 |

`patient token -> doctor-only -> 403`은 실패가 아니라 정상이다.

의미:

```text
patient Role은 patient-only API에 접근 가능하고,
doctor-only API에는 접근할 수 없어야 한다.
```

---

## 14. Refresh 검증

Endpoint:

```text
POST /api/v1/auth/refresh
```

Request Body:

```json
{
  "refresh_token": "login 응답에서 받은 refresh_token"
}
```

기대 결과:

```text
Code 200
```

응답에 새 access token이 포함되어야 한다.

검증 의미:

```text
Refresh Token 기반 Access Token 재발급 정상
Keycloak token endpoint 연동 정상
```

---

## 15. Logout 검증

Endpoint:

```text
POST /api/v1/auth/logout
```

Request Body:

```json
{
  "refresh_token": "login 또는 refresh 응답에서 받은 refresh_token"
}
```

기대 결과:

```text
Code 200
```

또는 구현에 따라:

```text
Code 204
```

둘 다 정상 처리로 볼 수 있다.

검증 의미:

```text
Keycloak logout endpoint 연동 정상
Refresh Token 무효화 요청 정상 처리
```

---

## 16. 최종 검증 체크리스트

| 구분 | API | 기대 결과 | 상태 |
|---|---|---:|---|
| 공통 | `GET /authorize-url` | 200 | TODO |
| Doctor | `POST /login` | 200 | TODO |
| Doctor | `GET /me` | 200, doctor role | TODO |
| Doctor | `GET /doctor-only` | 200 | TODO |
| Doctor | `GET /patient-only` | 403 | TODO |
| Doctor | `POST /refresh` | 200 | TODO |
| Doctor | `POST /logout` | 200 또는 204 | TODO |
| Patient | `POST /login` | 200 | TODO |
| Patient | `GET /me` | 200, patient role | TODO |
| Patient | `GET /patient-only` | 200 | TODO |
| Patient | `GET /doctor-only` | 403 | TODO |
| Patient | `POST /refresh` | 200 | TODO |
| Patient | `POST /logout` | 200 또는 204 | TODO |

---

## 17. 장애 상황 판단 기준

### 17.1 `/docs` 자체가 502인 경우

증상:

```text
https://api.ssafywte.site/docs
→ 502 Bad Gateway
```

판단:

```text
Auth API 입력값 문제가 아니라 Nginx -> FastAPI upstream 연결 문제
```

확인 대상:

- API 컨테이너 Up 상태
- FastAPI startup error
- 환경변수 누락
- DB 연결 실패
- Nginx upstream 설정
- Docker network 연결
- API 포트와 Nginx upstream 포트 일치 여부

---

### 17.2 Keycloak 로그인 화면에서 Invalid parameter: redirect_uri 발생

증상:

```text
We are sorry...
Invalid parameter: redirect_uri
```

판단:

```text
Keycloak client의 Valid Redirect URIs 설정 문제
```

확인 대상:

```text
Realm: oceansbio
Client: oceansbio-windows
Valid Redirect URIs
```

Swagger 테스트용 Redirect URI:

```text
http://127.0.0.1:49152/callback
```

---

### 17.3 `/login`에서 Redirect URI 불일치 발생

증상:

```json
{
  "detail": {
    "status": "error",
    "message": "Redirect URI가 일치하지 않습니다.",
    "data": null
  }
}
```

판단:

```text
authorization code를 발급받을 때 사용한 redirect_uri와
/login body의 redirect_uri가 다름
```

확인 항목:

```text
1. /authorize-url 입력 redirect_uri
2. Keycloak callback 주소창의 redirect_uri
3. /login body의 redirect_uri
```

세 값이 모두 다음과 정확히 같아야 한다.

```text
http://127.0.0.1:49152/callback
```

---

## 18. 팀장님 보고용 문구

```text
Auth API 재검증 진행 중입니다.

검증 대상:
- GET /api/v1/auth/authorize-url
- POST /api/v1/auth/login
- POST /api/v1/auth/refresh
- POST /api/v1/auth/logout
- GET /api/v1/auth/me
- GET /api/v1/auth/doctor-only
- GET /api/v1/auth/patient-only

검증 기준:
- Authorization Code + PKCE Flow 정상 동작
- access_token / refresh_token 발급 정상
- refresh token 기반 access token 재발급 정상
- logout 정상 처리
- JWT 기반 보호 API 접근 정상
- doctor / patient Role 기반 접근 제어 정상
  - doctor token -> doctor-only 200
  - doctor token -> patient-only 403
  - patient token -> patient-only 200
  - patient token -> doctor-only 403

참고:
백엔드 Auth API는 Keycloak을 대체하는 인증 서버가 아니라,
Keycloak OIDC API를 프로젝트 공통 응답, 에러 처리, Role/Profile 매핑,
Audit Log 연계 기준에 맞게 감싼 Backend Auth Adapter입니다.
```

---

## 19. 멘토링 답변 요약

```text
저희 프로젝트의 인증 주체는 Keycloak입니다.

FastAPI의 /auth/login은 자체 ID/PW 로그인 API가 아니라,
Keycloak Authorization Code + PKCE Flow에서 발급된 authorization code를
Keycloak token endpoint를 통해 access_token / refresh_token으로 교환하는
Backend Auth Adapter입니다.

프론트가 Keycloak을 직접 호출하는 방식도 가능하지만,
이번 프로젝트에서는 프로젝트 공통 응답 형식, 에러 처리 표준화,
doctor/patient 내부 profile 매핑, Role 추출, Audit Log 연계를 위해
백엔드 Auth API를 두었습니다.

따라서 Keycloak API를 사용하지 않는 것이 아니라,
FastAPI가 Keycloak API를 내부에서 호출하도록 감싼 구조입니다.

또한 보호 API에서는 매 요청마다 Keycloak을 호출하지 않고,
JWKS 캐싱 기반으로 JWT 서명, issuer, audience, 만료 시간, Role을 로컬 검증합니다.
이 방식은 JWT 기반 OIDC 구조에서 성능과 가용성을 고려한 일반적인 검증 방식입니다.
```
