# API Endpoint Inventory

| Tag | Method | Endpoint | Summary | Auth |
|---|---|---|---|---|
| assignments | `GET` | `/api/v1/assignments` | List Assigned Patients | Y |
| assignments | `POST` | `/api/v1/assignments` | Assign Patient | Y |
| assignments | `GET` | `/api/v1/assignments/unassigned-patients` | List Unassigned Patient Candidates | Y |
| assignments | `DELETE` | `/api/v1/assignments/{patient_id}` | Unassign Patient | Y |
| assignments | `GET` | `/api/v1/assignments/{patient_id}` | Get Assigned Patient Detail | Y |
| audit | `GET` | `/api/v1/audit-logs` | Get Audit Logs | N |
| auth | `GET` | `/api/v1/auth/doctor-only` | Doctor Only | Y |
| auth | `GET` | `/api/v1/auth/me` | Get Me | Y |
| auth | `GET` | `/api/v1/auth/patient-only` | Patient Only | Y |
| diary | `GET` | `/api/v1/diary/search` | Search Diaries | Y |
| diary | `GET` | `/api/v1/diary/search/monthly` | Search Monthly Diaries | Y |
| medication-diary | `GET` | `/api/v1/medication-diary/` | List Diaries | N |
| medication-diary | `POST` | `/api/v1/medication-diary/` | Create Diary | N |
| medication-diary | `DELETE` | `/api/v1/medication-diary/{diary_id}` | Delete Diary | N |
| medication-diary | `GET` | `/api/v1/medication-diary/{diary_id}` | Get Diary | N |
| medication-diary | `PATCH` | `/api/v1/medication-diary/{diary_id}` | Update Diary | N |
| result | `GET` | `/api/v1/results` | Get Result List | Y |
| result | `GET` | `/api/v1/results/{session_id}` | Get Result Detail | Y |
| seizure-diary | `POST` | `/api/v1/seizure-diaries` | Create Diary | Y |
| seizure-diary | `DELETE` | `/api/v1/seizure-diaries/{diary_id}` | Delete Diary | Y |
| seizure-diary | `GET` | `/api/v1/seizure-diaries/{diary_id}` | Get Diary | Y |
| seizure-diary | `PATCH` | `/api/v1/seizure-diaries/{diary_id}` | Update Diary | Y |
| session | `GET` | `/api/v1/session/active` | Get Active Session | Y |
| session | `POST` | `/api/v1/session/finish` | Finish Record | Y |
| session | `POST` | `/api/v1/session/send` | Send Record | Y |
| session | `POST` | `/api/v1/session/start` | Start Record | Y |
