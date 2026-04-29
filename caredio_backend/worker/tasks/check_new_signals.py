# worker/tasks/check_new_signals.py

import structlog
from worker.celery_app import celery_app
from worker.task_common import get_config
from worker.pipeline.buffer import get_active_sessions, pop_segment
from worker.pipeline.signal import push_to_window

log = structlog.get_logger("worker.tasks.check_new_signals")


@celery_app.task(name="worker.tasks.check_new_signals")
def check_new_signals():
    sessions = get_active_sessions()
    if not sessions:
        return

    config = get_config()

    for session_id in sessions:
        segment = pop_segment(session_id)
        if segment is None:
            continue

        current_len = push_to_window(session_id, segment)

        log.info(
            "segment_moved_to_window",
            session_id=session_id,
            window_len=current_len,
            window_max=config.redis_signals_max_count,
        )

        if current_len >= config.redis_signals_max_count:
            celery_app.send_task(
                "worker.tasks.analyze_segment",
                args=[session_id],
            )
            log.info("analyze_triggered", session_id=session_id)
