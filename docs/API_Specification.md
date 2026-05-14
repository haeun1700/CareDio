# API Specification

## 1. 문서 목적

본 문서는 OceansBio ECG 분석 솔루션 MVP의 API 명세를 정리한 문서이다.
FastAPI에서 생성한 OpenAPI 원본(`docs/API_OpenAPI.json`)을 기준으로 작성한다.

## 2. 기본 정보

| 항목 | 값 |
|---|---|
| API Title | OceansBio Preictal Prediction with SSAFY |
| API Description | OceansBio Preictal Prediction with SSAFY FastAPI 서버 |
| API Version | 1.0 |
| OpenAPI Version | 3.1.0 |
| Base URL | `https://api.ssafywte.site` |
| 인증 방식 | HTTP Bearer Token |
| 주요 Content-Type | `application/json`, `multipart/form-data` |

## 3. 산출물

| 파일 | 설명 |
|---|---|
| `docs/API_OpenAPI.json` | FastAPI `/openapi.json` 원본 |
| `docs/API_Endpoint_Inventory.md` | Endpoint 목록 자동 요약 |
| `docs/API_Specification.md` | 제출용 API 명세서 |

## 4. Endpoint 그룹 요약

| Tag | Endpoint Count |
|---|---:|
| assignments | 5 |
| audit | 1 |
| auth | 3 |
| diary | 1 |
| medication-diary | 5 |
| result | 2 |
| seizure-diary | 5 |
| session | 4 |

## 5. Endpoint 목록

### 5.1 assignments

| Method | Endpoint | Summary | Auth |
|---|---|---|---|
| `GET` | `/api/v1/assignments` | List Assigned Patients | Required |
| `POST` | `/api/v1/assignments` | Assign Patient | Required |
| `GET` | `/api/v1/assignments/unassigned-patients` | List Unassigned Patient Candidates | Required |
| `DELETE` | `/api/v1/assignments/{patient_id}` | Unassign Patient | Required |
| `GET` | `/api/v1/assignments/{patient_id}` | Get Assigned Patient Detail | Required |

### 5.2 audit

| Method | Endpoint | Summary | Auth |
|---|---|---|---|
| `GET` | `/api/v1/audit-logs` | Get Audit Logs | Not declared |

### 5.3 auth

| Method | Endpoint | Summary | Auth |
|---|---|---|---|
| `GET` | `/api/v1/auth/doctor-only` | Doctor Only | Required |
| `GET` | `/api/v1/auth/me` | Get Me | Required |
| `GET` | `/api/v1/auth/patient-only` | Patient Only | Required |

### 5.4 diary

| Method | Endpoint | Summary | Auth |
|---|---|---|---|
| `GET` | `/api/v1/diary/search` | Search Diaries | Required |
| `GET` | `/api/v1/diary/search/monthly` | Search Monthly Diaries | Required |

### 5.5 medication-diary

| Method | Endpoint | Summary | Auth |
|---|---|---|---|
| `GET` | `/api/v1/medication-diary/` | List Diaries | Not declared |
| `POST` | `/api/v1/medication-diary/` | Create Diary | Not declared |
| `DELETE` | `/api/v1/medication-diary/{diary_id}` | Delete Diary | Not declared |
| `GET` | `/api/v1/medication-diary/{diary_id}` | Get Diary | Not declared |
| `PATCH` | `/api/v1/medication-diary/{diary_id}` | Update Diary | Not declared |

### 5.6 result

| Method | Endpoint | Summary | Auth |
|---|---|---|---|
| `GET` | `/api/v1/results` | Get Result List | Required |
| `GET` | `/api/v1/results/{session_id}` | Get Result Detail | Required |

### 5.7 seizure-diary

| Method | Endpoint | Summary | Auth |
|---|---|---|---|
| `POST` | `/api/v1/seizure-diaries` | Create Diary | Required |
| `DELETE` | `/api/v1/seizure-diaries/{diary_id}` | Delete Diary | Required |
| `GET` | `/api/v1/seizure-diaries/{diary_id}` | Get Diary | Required |
| `PATCH` | `/api/v1/seizure-diaries/{diary_id}` | Update Diary | Required |

### 5.8 session

| Method | Endpoint | Summary | Auth |
|---|---|---|---|
| `GET` | `/api/v1/session/active` | Get Active Session | Required |
| `POST` | `/api/v1/session/finish` | Finish Record | Required |
| `POST` | `/api/v1/session/send` | Send Record | Required |
| `POST` | `/api/v1/session/start` | Start Record | Required |

## 6. 공통 인증

OpenAPI security 항목이 선언된 API는 다음 HTTP Header를 사용한다.

```http
Authorization: Bearer <access_token>
```

`Auth`가 `Not declared`인 API는 OpenAPI 문서상 보안 스키마가 선언되지 않은 상태를 의미한다.
실제 접근 제어 여부는 구현 코드와 운영 정책 기준으로 별도 확인한다.

### 6.1 인증 미선언 API 관리

다음 API는 현재 OpenAPI 문서상 `security` 항목이 선언되어 있지 않다.

| Endpoint | Method | 현재 상태 | 관리 방침 |
|---|---|---|---|
| `/api/v1/audit-logs` | GET | 내부 개발용 API로 인증 미선언 의도됨 | 운영 외부 공개 대상 아님 |
| `/api/v1/medication-diary/` | GET, POST | 현재 JWT 인증 미적용 상태 | 기업 연계 기능 반영 후 JWT 인증 추가 예정 |
| `/api/v1/medication-diary/{diary_id}` | GET, PATCH, DELETE | 현재 JWT 인증 미적용 상태 | 기업 연계 기능 반영 후 JWT 인증 추가 예정 |

`Auth = Not declared`는 OpenAPI 문서상 Bearer Token security schema가 선언되지 않았음을 의미한다.
Medication Diary API는 추후 JWT 인증 적용 후 OpenAPI 원본과 API 명세서를 재생성한다.

## 6.2 API 범위 구분

본 API 명세서는 현재 배포된 FastAPI OpenAPI 원본을 기준으로 작성하므로,
현재 서버에 등록된 endpoint 전체를 포함한다.

다만 SRS/SDS 및 Validation Report의 공식 검증 범위와 현재 구현된 전체 API 범위는 다를 수 있으므로,
endpoint를 다음과 같이 구분하여 관리한다.

| 구분 | API Group | 처리 기준 |
|---|---|---|
| Core / Validation Scope | auth, session, result, audit | SRS/SDS 및 Validation Report와 직접 연결되는 핵심 API |
| Additional / Implementation Scope | assignments, seizure-diary, diary, medication-diary | 현재 구현되어 OpenAPI에 노출된 API. SDS/Validation 공식 범위 반영 여부는 별도 확인 또는 후속 문서에서 관리 |

Additional / Implementation Scope API는 실제 서버에 존재하므로 API 명세서에는 유지한다.
단, SRS/SDS 또는 Validation Report에 반영되지 않은 경우 공식 검증 범위로 단정하지 않는다.

## 7. 공통 오류

| HTTP Status | 설명 |
|---|---|
| 401 | 인증 실패 또는 토큰 오류 |
| 403 | 권한 부족 |
| 422 | 요청 파라미터 또는 request body 검증 실패 |
| 500 | 서버 내부 오류 |

## 8. 관리 기준

- API 변경 시 FastAPI `/openapi.json`을 다시 추출한다.
- `docs/API_OpenAPI.json`과 `docs/API_Endpoint_Inventory.md`를 함께 갱신한다.
- 인증 여부는 OpenAPI security 선언과 실제 middleware/route guard 구현을 함께 확인한다.
