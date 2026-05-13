from datetime import datetime, timezone, date
from typing import Optional

from sqlalchemy.orm import Session
from sqlalchemy import func

from ...models.clinical import SeizureDiary
from ...models.user import Patient
from ....core.datetime_utils import ensure_aware_utc


def get_patient_by_keycloak_id(db: Session, keycloak_id: str) -> Optional[Patient]:
    return (
        db.query(Patient)
        .filter(Patient.keycloak_id == keycloak_id, Patient.deleted_at.is_(None))
        .first()
    )


def _commit(db: Session, obj):
    try:
        db.add(obj)
        db.commit()
        db.refresh(obj)
        return obj
    except Exception:
        db.rollback()
        raise


def create_seizure_diary(db: Session, patient_id: int, **kwargs) -> SeizureDiary:
    if "start_at" in kwargs and kwargs["start_at"] is not None:
        kwargs["start_at"] = ensure_aware_utc(kwargs["start_at"], field_name="start_at")
    obj = SeizureDiary(patient_id=patient_id, **kwargs)
    return _commit(db, obj)


def get_seizure_diary(db: Session, diary_id: int) -> Optional[SeizureDiary]:
    return (
        db.query(SeizureDiary)
        .filter(SeizureDiary.id == diary_id, SeizureDiary.deleted_at.is_(None))
        .first()
    )


def _apply_filters(
    query,
    patient_id: int,
    category: Optional[str] = None,
    intensity: Optional[str] = None,
    is_warning: Optional[bool] = None,
    start_date: Optional[date] = None,
    end_date: Optional[date] = None,
):
    query = query.filter(
        SeizureDiary.patient_id == patient_id,
        SeizureDiary.deleted_at.is_(None),
    )
    if category is not None:
        query = query.filter(SeizureDiary.category == category)
    if intensity is not None:
        query = query.filter(SeizureDiary.intensity == intensity)
    if is_warning is not None:
        query = query.filter(SeizureDiary.is_warning == is_warning)
    if start_date is not None:
        query = query.filter(func.date(SeizureDiary.start_at) >= start_date)
    if end_date is not None:
        query = query.filter(func.date(SeizureDiary.start_at) <= end_date)
    return query


def count_seizure_diaries(
    db: Session,
    patient_id: int,
    *,
    category: Optional[str] = None,
    intensity: Optional[str] = None,
    is_warning: Optional[bool] = None,
    start_date: Optional[date] = None,
    end_date: Optional[date] = None,
) -> int:
    q = db.query(func.count(SeizureDiary.id))
    q = _apply_filters(q, patient_id, category=category, intensity=intensity,
                       is_warning=is_warning, start_date=start_date, end_date=end_date)
    return q.scalar() or 0


def list_seizure_diaries(
    db: Session,
    patient_id: int,
    *,
    offset: int,
    limit: int,
    sort: str = "start_at_desc",
    category: Optional[str] = None,
    intensity: Optional[str] = None,
    is_warning: Optional[bool] = None,
    start_date: Optional[date] = None,
    end_date: Optional[date] = None,
) -> list[SeizureDiary]:
    q = db.query(SeizureDiary)
    q = _apply_filters(q, patient_id, category=category, intensity=intensity,
                       is_warning=is_warning, start_date=start_date, end_date=end_date)
    if sort == "start_at_asc":
        q = q.order_by(SeizureDiary.start_at.asc(), SeizureDiary.id.asc())
    else:
        q = q.order_by(SeizureDiary.start_at.desc(), SeizureDiary.id.desc())
    return q.offset(offset).limit(limit).all()


def update_seizure_diary(db: Session, diary: SeizureDiary, **kwargs) -> SeizureDiary:
    if "start_at" in kwargs and kwargs["start_at"] is not None:
        kwargs["start_at"] = ensure_aware_utc(kwargs["start_at"], field_name="start_at")
    for key, value in kwargs.items():
        setattr(diary, key, value)
    try:
        db.commit()
        db.refresh(diary)
    except Exception:
        db.rollback()
        raise
    return diary


def soft_delete_seizure_diary(db: Session, diary: SeizureDiary) -> SeizureDiary:
    diary.deleted_at = datetime.now(timezone.utc)
    try:
        db.commit()
        db.refresh(diary)
    except Exception:
        db.rollback()
        raise
    return diary
