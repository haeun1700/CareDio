# worker/tasks/analyze_segment.py

import pickle
import structlog
from worker.celery_app import celery_app
from worker.task_common import get_config
from worker.pipeline.signal import get_window, pop_from_window
from packages.db.session import SessionLocal
from packages.db.crud.caredio import update_signal_status

log = structlog.get_logger("worker.tasks.analyze_segment")


@celery_app.task(name="worker.tasks.analyze_segment")
def analyze_segment(session_id: str):
    config = get_config()

    # 1. Redis signals에서 window 전체 읽기
    window_raw = get_window(session_id)
    if len(window_raw) < config.redis_signals_max_count:
        log.warning("window_not_full", session_id=session_id, window_len=len(window_raw))
        return

    # 2. 전처리 함수 호출 (상대방 코드)
    # TODO: segments = [pickle.loads(raw)["data"] for raw in window_raw]
    # TODO: preprocessed = preprocess(segments)  # denoising, resampling

    # 3. NFS 저장
    # TODO: nfs_path = save_to_nfs(preprocessed, session_id)
    # TODO: hash_value = compute_hash(preprocessed)

    # 4. DB 업데이트 (Preprocessing WAITING, hash)
    # TODO: update_preprocessing(db, session_id, status="WAITING", hash=hash_value, file_path=nfs_path)

    # 5. 가장 오래된 segment 1개 LPOP → 해당 Signal "DONE" (슬라이딩)
    oldest_raw = pop_from_window(session_id)
    if oldest_raw is not None:
        oldest = pickle.loads(oldest_raw)
        db = SessionLocal()
        try:
            update_signal_status(db, oldest["signal_id"], "DONE")
        finally:
            db.close()
        log.info("oldest_signal_done", session_id=session_id, signal_id=oldest["signal_id"])

    # 6. finalize_analysis 트리거
    celery_app.send_task("worker.tasks.finalize_analysis", args=[session_id])
    log.info("finalize_triggered", session_id=session_id)
