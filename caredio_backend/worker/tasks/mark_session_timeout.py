# worker/tasks/mark_session_timeout.py
#
# 신호 수신마다 countdown=60으로 재예약.
# 60초 동안 신호가 없으면 RECORDING → TIMEOUT 으로 마킹.

from worker.celery_app import celery_app
from packages.core.audit.log_helper import celery_step
from packages.core.realtime_events import publish_active_session_changed, publish_patient_event
from packages.db.session import SessionLocal
from packages.db.models.recording import RecordSession, Signal
from packages.db.crud.caredio import update_session

SESSION_MARK_TIMEOUT_SEC = 60


@celery_app.task(name="worker.tasks.mark_session_timeout")
def mark_session_timeout(session_id: int):
    task_name = "celery.mark_session_timeout"
    db = SessionLocal()
    try:
        session = db.query(RecordSession).filter(RecordSession.id == session_id).first()
        if not session or session.status != "RECORDING":
            return
        # 신호가 한 번이라도 왔으면 /send gap check가 담당
        last_signal = db.query(Signal).filter(Signal.session_id == session_id).first()
        if last_signal:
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
