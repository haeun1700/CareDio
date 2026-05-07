# SDS 변경 메모

## SDS 6.8 Doctor 테이블

- `doctor.gender` 필드는 서비스 DB 모델에서 제거한다.
- `patient.gender` 필드는 유지한다.
- doctor auth/profile 매핑은 `name`, `keycloak_id` 중심으로 유지한다.
