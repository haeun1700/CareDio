# worker/tasks/complete_session.py

import structlog
from sqlalchemy import func

from worker.celery_app import celery_app
from worker.pipeline.buffer import buffer_length
from worker.pipeline.signal import window_length, clear_window
from worker.pipeline.feature import clear_features
from worker.task_common import redis_buffer
from packages.db.session import SessionLocal
from packages.db.models.recording import Signal, Batch
from packages.db.crud.caredio import update_session

log = structlog.get_logger("worker.tasks.complete_session")

RETRY_COUNTDOWN = 5   # 미처리 신호 남아있을 때 재시도 간격(초)
MAX_RETRIES     = 60  # 최대 5분(5s × 60) 대기


@celery_app.task(name="worker.tasks.complete_session", bind=True, max_retries=MAX_RETRIES)
def complete_session(self, session_id: int):
    sid = str(session_id)

    # 1. buffer / signal window 처리가 완료될 때까지 대기
    buf_len = buffer_length(sid)
    win_len = window_length(sid)
    if buf_len > 0 or win_len > 0:
        log.info(
            "complete_session_waiting",
            session_id=session_id,
            buf_len=buf_len,
            win_len=win_len,
        )
        raise self.retry(countdown=RETRY_COUNTDOWN)

    # 2. LOST / DROPPED signal 존재 여부로 최종 상태 결정
    db = SessionLocal()
    try:
        has_gap = (
            db.query(Signal)
            .join(Batch, Signal.batch_id == Batch.id)
            .filter(
                Batch.session_id == session_id,
                Signal.status.in_(["LOST", "DROPPED"]),
            )
            .first()
            is not None
        )
        final_status = "COMPLETED_WITH_GAP" if has_gap else "COMPLETED"
        update_session(db, session_id, status=final_status)
        log.info("session_completed", session_id=session_id, status=final_status)
    finally:
        db.close()

    # 3. Redis 정리
    clear_window(sid)
    clear_features(sid)
    redis_buffer.delete(f"last_seq:{sid}")
    redis_buffer.delete(f"gap_wait:{sid}")
