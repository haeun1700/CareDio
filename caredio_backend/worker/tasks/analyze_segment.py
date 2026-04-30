# worker/tasks/analyze_segment.py

import pickle
import structlog
from worker.celery_app import celery_app
from worker.task_common import get_config
from worker.pipeline.signal import get_window, trim_window
from packages.db.session import SessionLocal
from packages.db.crud.caredio import get_preprocessing_by_session, update_preprocessing, bulk_update_signal_status

log = structlog.get_logger("worker.tasks.analyze_segment")


@celery_app.task(name="worker.tasks.analyze_segment")
def analyze_segment(session_id: str):
    config = get_config()

    # 1. Redis signals에서 window 전체 읽기
    window_raw = get_window(session_id)
    if len(window_raw) < config.redis_signals_max_count:
        log.warning("window_not_full", session_id=session_id, window_len=len(window_raw))
        return

    signal_ids = [pickle.loads(raw)["signal_id"] for raw in window_raw]

    # 2. 전처리 함수 호출 (상대방 코드)
    # TODO: segments = [pickle.loads(raw)["data"] for raw in window_raw]
    # TODO: preprocessed = preprocess(segments)

    # 3. NFS 저장
    # TODO: nfs_path = save_to_nfs(preprocessed, session_id)
    # TODO: hash_value = compute_hash(preprocessed)

    # 4. Preprocessing DB 업데이트 (status=DONE, hash/file_path는 전처리 완료 후 채워야 함)
    db = SessionLocal()
    try:
        preprocessing = get_preprocessing_by_session(db, int(session_id))
        if preprocessing:
            update_preprocessing(
                db,
                preprocessing.id,
                status="DONE",
                hash="",        # TODO: hash_value (전처리 결과)
                file_path="",   # TODO: nfs_path (전처리 결과)
            )
    finally:
        db.close()

    # 5. 처리한 12개만 제거 (그 사이 새로 쌓인 segment는 유지)
    trim_window(session_id, config.redis_signals_max_count)
    db = SessionLocal()
    try:
        bulk_update_signal_status(db, signal_ids, "DONE")
    finally:
        db.close()

    log.info("window_signals_done", session_id=session_id, count=len(signal_ids), signal_ids=signal_ids)

    # 6. finalize_analysis 트리거
    celery_app.send_task("worker.tasks.finalize_analysis", args=[session_id])
    log.info("finalize_triggered", session_id=session_id)
