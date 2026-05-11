# worker/tasks/mark_session_timeout.py

import structlog
from datetime import datetime, timezone

from worker.celery_app import celery_app
from packages.core.audit.log_helper import celery_step
from packages.core.realtime_events import publish_active_session_changed, publish_patient_event
from packages.db.session import SessionLocal
from packages.db.models.recording import RecordSession, Signal
from packages.db.crud.caredio import update_session

log = structlog.get_logger("worker.tasks.mark_session_timeout")

SESSION_MARK_TIMEOUT_SEC = 60


@celery_app.task(name="worker.tasks.mark_session_timeout")
def mark_session_timeout(session_id: int):
    task_name = "celery.mark_session_timeout"
    db = SessionLocal()
    try:
        session = db.query(RecordSession).filter(RecordSession.id == session_id).first()
        if not session or session.status != "RECORDING":
            return

        last_signal = (
            db.query(Signal)
            .filter(Signal.session_id == session_id)
            .order_by(Signal.seq_no.desc())
            .first()
        )
        last_seen_at = (
            last_signal.send_at
            if last_signal and last_signal.send_at
            else session.start_at or session.created_at
        )
        if not last_seen_at:
            return

        if last_seen_at.tzinfo is None:
            last_seen_at = last_seen_at.replace(tzinfo=timezone.utc)
        else:
            last_seen_at = last_seen_at.astimezone(timezone.utc)
        elapsed_sec = (datetime.now(timezone.utc) - last_seen_at).total_seconds()
        if elapsed_sec < SESSION_MARK_TIMEOUT_SEC:
            log.info(
                "session_timeout_skipped_recent_signal",
                session_id=session_id,
                elapsed_sec=round(elapsed_sec, 3),
            )
            return

        update_session(db, session_id, status="TIMEOUT")
        celery_step("session_marked_timeout", task_name=task_name, level="warning", session_id=session_id)
        publish_patient_event(
            patient_id=session.patient_id,
            event_type="SESSION_TIMEOUT",
            data={
                "session_id": session_id,
                "session_status": "TIMEOUT",
            },
        )
        publish_active_session_changed(db, session.patient_id, reason="SESSION_TIMEOUT")
    finally:
        db.close()
