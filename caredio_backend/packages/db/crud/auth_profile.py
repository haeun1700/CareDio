from datetime import datetime, timezone

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from packages.core.auth_user import AuthUser
from packages.db.models.user import Patient


def _patient_name_from_token(user: AuthUser) -> str:
    claims = user.raw_claims or {}
    name = user.username or claims.get("name") or "unknown"
    return str(name)[:50]


def get_or_create_patient_profile(db: Session, user: AuthUser) -> Patient:
    patient = (
        db.query(Patient)
        .filter(Patient.keycloak_id == user.sub, Patient.deleted_at.is_(None))
        .first()
    )
    if patient:
        return patient

    patient = Patient(
        keycloak_id=user.sub,
        name=_patient_name_from_token(user),
        doctor_id=None,
        created_at=datetime.now(timezone.utc),
    )
    db.add(patient)
    try:
        db.commit()
        db.refresh(patient)
        return patient
    except IntegrityError:
        db.rollback()
        patient = (
            db.query(Patient)
            .filter(Patient.keycloak_id == user.sub, Patient.deleted_at.is_(None))
            .first()
        )
        if patient:
            return patient
        raise
