# worker/tasks/analyze_segment.py

import structlog
from worker.celery_app import celery_app

log = structlog.get_logger("worker.tasks.analyze_segment")


@celery_app.task(name="worker.tasks.analyze_segment")
def analyze_segment(session_id: str):
    # TODO: 전처리 → feature 추출 → finalize_analysis 트리거
    log.info("analyze_segment_stub", session_id=session_id)
