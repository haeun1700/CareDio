from datetime import datetime, timezone
from typing import Optional, Any

from sqlalchemy.orm import Session

from ..models.recording import RecordSession, Batch, Preprocessing, Signal
from ..models.analysis import Feature


def _commit(db: Session, obj):
    """add → commit → refresh 공통 처리. 실패 시 rollback."""
    try:
        db.add(obj)
        db.commit()
        db.refresh(obj)
        return obj
    except Exception:
        db.rollback()
        raise


def create_session(
    db: Session,
    patient_id: int,
    fs: int,
    upload_type: str = "stream",
) -> RecordSession:
    obj = RecordSession(
        patient_id=patient_id,
        fs=fs,
        upload_type=upload_type,
        start_at=datetime.now(timezone.utc),
        status="RECORDING",
        file_path="",
    )
    return _commit(db, obj)


def get_session(db: Session, session_id: int) -> Optional[RecordSession]:
    return db.query(RecordSession).filter(RecordSession.id == session_id).first()


def update_session(db: Session, session_id: int, **kwargs) -> Optional[RecordSession]:
    obj = get_session(db, session_id)
    if not obj:
        return None
    for key, value in kwargs.items():
        setattr(obj, key, value)
    try:
        db.commit()
        db.refresh(obj)
    except Exception:
        db.rollback()
        raise
    return obj


def get_batch(db: Session, batch_id: int) -> Optional[Batch]:
    return db.query(Batch).filter(Batch.id == batch_id).first()


def create_batch(db: Session, session_id: int, batch_duration: int) -> Batch:
    obj = Batch(
        session_id=session_id,
        batch_duration=batch_duration,
        created_at=datetime.now(timezone.utc),
    )
    return _commit(db, obj)


def create_preprocessing(db: Session, batch_id: int) -> Preprocessing:
    # preprocessing.id = batch.id (shared PK, 1:1)
    obj = Preprocessing(id=batch_id)
    return _commit(db, obj)


def get_or_create_preprocessing(db: Session, batch_id: int) -> Preprocessing:
    obj = db.query(Preprocessing).filter(Preprocessing.id == batch_id).first()
    if obj:
        return obj
    return create_preprocessing(db, batch_id)


def update_preprocessing(
    db: Session,
    batch_id: int,
    *,
    file_path: Optional[str] = None,
    hash_value: Optional[str] = None,
    processing_duration: Optional[float] = None,
    measured_at: Optional[datetime] = None,
    status: Optional[str] = None,
) -> Optional[Preprocessing]:
    obj = db.query(Preprocessing).filter(Preprocessing.id == batch_id).first()
    if not obj:
        return None
    if file_path is not None:
        obj.file_path = file_path
    if hash_value is not None:
        obj.hash = hash_value
    if processing_duration is not None:
        obj.processing_duration = processing_duration
    if measured_at is not None:
        obj.measured_at = measured_at
    if status is not None:
        obj.status = status
    try:
        db.commit()
        db.refresh(obj)
    except Exception:
        db.rollback()
        raise
    return obj


def create_feature(
    db: Session,
    batch_id: int,
    features: dict[str, Any],
    status: str = "DONE",
) -> Feature:
    """feature.id = batch.id (shared PK, 1:1)."""
    obj = Feature(id=batch_id, features=features, status=status)
    return _commit(db, obj)


def get_preprocessing_by_session(db: Session, session_id: int) -> Optional[Preprocessing]:
    """세션의 현재 활성 batch 의 preprocessing 을 반환."""
    batch = (
        db.query(Batch)
        .filter(Batch.session_id == session_id)
        .order_by(Batch.id.desc())
        .first()
    )
    if not batch:
        return None
    return db.query(Preprocessing).filter(Preprocessing.id == batch.id).first()


def get_last_signal(db: Session, session_id: int) -> Optional[Signal]:
    """seq_no 연속성 검증용: 해당 세션의 마지막 signal 반환."""
    batch = (
        db.query(Batch)
        .filter(Batch.session_id == session_id)
        .order_by(Batch.id.desc())
        .first()
    )
    if not batch:
        return None
    return (
        db.query(Signal)
        .filter(Signal.batch_id == batch.id)
        .order_by(Signal.seq_no.desc())
        .first()
    )


def create_lost_signal(db: Session, batch_id: int, seq_no: int, segment_seconds: int = 10) -> Signal:
    """누락 seq_no에 대한 LOST placeholder Signal 생성."""
    obj = Signal(
        batch_id=batch_id,
        seq_no=seq_no,
        duration=segment_seconds,
        status="LOST",
    )
    return _commit(db, obj)



def update_signal_status(db: Session, signal_id: int, status: str) -> None:
    db.query(Signal).filter(Signal.id == signal_id).update({"status": status})
    db.commit()


def bulk_update_signal_status(db: Session, signal_ids: list[int], status: str) -> None:
    if not signal_ids:
        return
    db.query(Signal).filter(Signal.id.in_(signal_ids)).update({"status": status}, synchronize_session=False)
    db.commit()


def create_signal(
    db: Session,
    batch_id: int,
    seq_no: int,
    duration: int,
    start_at: Optional[datetime] = None,
    end_at: Optional[datetime] = None,
    file_path: Optional[str] = None,
    hash_value: Optional[str] = None,
    send_at: Optional[datetime] = None,
    status: str = "WAITING",
) -> Signal:
    obj = Signal(
        batch_id=batch_id,
        seq_no=seq_no,
        duration=duration,
        start_at=start_at,
        end_at=end_at,
        file_path=file_path,
        hash=hash_value,
        send_at=send_at,
        status=status,
    )
    return _commit(db, obj)


def get_signal_by_seq(db: Session, session_id: int, seq_no: int) -> Optional[Signal]:
    """seq_no 중복 검증용: 해당 세션에 동일 seq_no가 이미 존재하는지 확인."""
    subq = db.query(Batch.id).filter(Batch.session_id == session_id).subquery()
    return db.query(Signal).filter(
        Signal.batch_id.in_(subq),
        Signal.seq_no == seq_no,
    ).first()


def get_active_batch(db: Session, session_id: int) -> Optional[Batch]:
    """세션의 가장 최근 배치를 반환."""
    return (
        db.query(Batch)
        .filter(Batch.session_id == session_id)
        .order_by(Batch.id.desc())
        .first()
    )


def drop_active_signals(db: Session, session_id: int) -> int:
    """UNRELIABLE/LOST cascade: 현재 파이프라인에 있는 WAITING/QUEUED/BUFFERED 신호를 DROPPED 처리.
    Returns: DROPPED 처리된 row count.
    """
    subq = db.query(Batch.id).filter(Batch.session_id == session_id).subquery()
    rowcount = (
        db.query(Signal)
        .filter(
            Signal.batch_id.in_(subq),
            Signal.status.in_(["WAITING", "QUEUED", "BUFFERED"]),
        )
        .update({"status": "DROPPED"}, synchronize_session=False)
    )
    db.commit()
    return rowcount


def drop_active_preprocessing(db: Session, session_id: int) -> int:
    """UNRELIABLE/LOST cascade: 현재 세션의 WAITING/QUEUED Preprocessing → DROPPED."""
    subq = db.query(Batch.id).filter(Batch.session_id == session_id).subquery()
    rowcount = (
        db.query(Preprocessing)
        .filter(
            Preprocessing.id.in_(subq),
            Preprocessing.status.in_(["WAITING", "QUEUED", "BUFFERED"]),
        )
        .update({"status": "DROPPED"}, synchronize_session=False)
    )
    db.commit()
    return rowcount
