# worker/tasks/complete_session.py

import structlog
from sqlalchemy import func

from worker.celery_app import celery_app
from worker.pipeline.buffer import buffer_length
from worker.pipeline.signal import window_length, clear_window
from worker.pipeline.feature import clear_features
from worker.task_common import redis_buffer
from packages.db.session import SessionLocal
from packages.db.models.recording import Signal, Batch, BatchSignal, RecordSession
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

    # 2. LOST signal 존재 여부 + session 상태로 최종 상태 결정
    db = SessionLocal()
    try:
        session = db.query(RecordSession).filter(RecordSession.id == session_id).first()
        session_status = session.status if session else None

        # LOST는 항상 BatchSignal 레코드를 가짐 (create_lost_signal 보장)
        # DROPPED는 window 완성 전 gap 시 BatchSignal 없을 수 있어 제외
        has_gap = (
            db.query(Signal)
            .join(BatchSignal, Signal.id == BatchSignal.signal_id)
            .join(Batch, BatchSignal.batch_id == Batch.id)
            .filter(
                Batch.session_id == session_id,
                Signal.status == "LOST",
            )
            .first()
            is not None
        )

        if session_status == "TIMEOUT_PROCESSING":
            final_status = "COMPLETED_WITH_TIMEOUT"
        elif has_gap:
            final_status = "COMPLETED_WITH_GAP"
        else:
            final_status = "COMPLETED"

        update_session(db, session_id, status=final_status)
        log.info("session_completed", session_id=session_id, status=final_status)
    finally:
        db.close()

    # 3. Redis 정리
    clear_window(sid)
    clear_features(sid)
    redis_buffer.delete(f"last_seq:{sid}")
    redis_buffer.delete(f"gap_wait:{sid}")
