from datetime import date
from pathlib import Path
import os
import sys

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT))

from packages.db.session import SessionLocal, engine, Base
from packages.db.models.user import Doctor, Patient


def ensure_tables():
    Base.metadata.create_all(bind=engine)


def seed():
    db = SessionLocal()

    try:
        doctor_kc_id = os.getenv("AUTH_SEED_DOCTOR_KEYCLOAK_ID")
        patient_kc_id = os.getenv("AUTH_SEED_PATIENT_KEYCLOAK_ID")

        if not doctor_kc_id or not patient_kc_id:
            raise ValueError(
                "AUTH_SEED_DOCTOR_KEYCLOAK_ID and AUTH_SEED_PATIENT_KEYCLOAK_ID are required"
            )

        doctor = db.query(Doctor).filter_by(keycloak_id=doctor_kc_id).first()

        if not doctor:
            doctor = Doctor(
                name=os.getenv("AUTH_SEED_DOCTOR_NAME", "doctor_test_001"),
                keycloak_id=doctor_kc_id,
            )
            db.add(doctor)
            db.flush()
            print(f"[CREATE] doctor id={doctor.id}")
        else:
            print(f"[SKIP] doctor exists id={doctor.id}")

        patient = db.query(Patient).filter_by(keycloak_id=patient_kc_id).first()

        if not patient:
            patient = Patient(
                name=os.getenv("AUTH_SEED_PATIENT_NAME", "patient_test_001"),
                keycloak_id=patient_kc_id,
                doctor_id=doctor.id,
                gender="F",
                birthday=date(2000, 1, 1),
                phone_number="010-0000-0000",
            )
            db.add(patient)
            print(f"[CREATE] patient doctor_id={doctor.id}")
        else:
            print(f"[SKIP] patient exists id={patient.id}")

        db.commit()

    except Exception:
        db.rollback()
        raise

    finally:
        db.close()


if __name__ == "__main__":
    ensure_tables()
    seed()
