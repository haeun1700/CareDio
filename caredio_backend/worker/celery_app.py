# worker/celery_app.py

from celery import Celery
from packages.core.config import settings

celery_app = Celery(
    "worker",
    broker=settings.CELERY_BROKER_URL,
    backend=settings.CELERY_BACKEND_URL,
)

celery = celery_app   # celery CLI 자동 탐지용
