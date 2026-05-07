# SDS Change Notes

## SDS 6.8 User Tables

- Remove `doctor.gender`.
- Remove `patient.gender`.
- User gender is not used in MVP scope based on mentor feedback.
- Keep ORM models aligned with the actual DB schema, where `doctor.gender` and `patient.gender` do not exist.
- Keep doctor/patient auth profile mapping based on `name` and `keycloak_id`.
