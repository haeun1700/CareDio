# worker/celery_app.py

from celery import Celery
from packages.core.config import settings

celery_app = Celery(
    "worker",
    broker=settings.CELERY_BROKER_URL,
    backend=settings.CELERY_BACKEND_URL,
    include=[
        "worker.tasks.check_new_signals",
        "worker.tasks.analyze_segment",
        "worker.tasks.finalize_analysis",
        "worker.tasks.complete_session",
        "worker.tasks.mark_session_timeout",
        "worker.tasks.terminate_session_by_timeout",
        "worker.tasks.auto_recovery",
    ],
)

celery_app.conf.beat_schedule = {
    "check-new-signals": {
        "task": "worker.tasks.check_new_signals",
        "schedule": 0.2,
    },
}
celery_app.conf.timezone = "UTC"

celery = celery_app   # celery CLI 자동 탐지용
