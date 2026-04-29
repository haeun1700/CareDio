# worker/tasks/finalize_analysis.py

import structlog
from worker.celery_app import celery_app

log = structlog.get_logger("worker.tasks.finalize_analysis")


@celery_app.task(name="worker.tasks.finalize_analysis")
def finalize_analysis(session_id: str):
    # TODO: 예측 결과 DB 저장 → alert 발송
    log.info("finalize_analysis_stub", session_id=session_id)
