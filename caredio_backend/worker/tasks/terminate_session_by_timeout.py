# worker/tasks/terminate_session_by_timeout.py
#
# 세션 시작 시 countdown=3600으로 예약.
# /finish 없이 클라이언트가 사라진 경우 세션을 강제 종료.
#
# 호출 예시 (FastAPI session/start):
#   celery_app.send_task(
#       "worker.tasks.terminate_session_by_timeout",
#       args=[session_id],
#       countdown=3600,
#   )

from datetime import datetime, timezone

import structlog

from worker.celery_app import celery_app
from packages.core.realtime_events import publish_active_session_changed, publish_patient_event
from packages.db.session import SessionLocal
from packages.db.models.recording import RecordSession
from packages.db.crud.caredio import update_session

log = structlog.get_logger("worker.tasks.terminate_session_by_timeout")

LIVE_STATUSES = {"RECORDING", "TIMEOUT", "TIMEOUT_PROCESSING"}


@celery_app.task(name="worker.tasks.terminate_session_by_timeout")
def terminate_session_by_timeout(session_id: int):
    db = SessionLocal()
    try:
        session = db.query(RecordSession).filter(RecordSession.id == session_id).first()
        if not session:
            log.warning("session_not_found", session_id=session_id)
            return

        if session.status not in LIVE_STATUSES:
            log.info(
                "session_already_ended",
                session_id=session_id,
                status=session.status,
            )
            return

        update_session(
            db,
            session_id,
            status="TERMINATED_BY_TIMEOUT",
            end_at=datetime.now(timezone.utc),
        )
        log.warning(
            "session_terminated_by_timeout",
            session_id=session_id,
            prev_status=session.status,
        )
        publish_patient_event(
            patient_id=session.patient_id,
            event_type="SESSION_TERMINATED_BY_TIMEOUT",
            data={
                "session_id": session_id,
                "session_status": "TERMINATED_BY_TIMEOUT",
            },
        )
        publish_active_session_changed(db, session.patient_id, reason="SESSION_TERMINATED_BY_TIMEOUT")
    finally:
        db.close()

    celery_app.send_task("worker.tasks.complete_session", args=[session_id])
