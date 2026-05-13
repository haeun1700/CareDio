from typing import Any

from packages.core.audit.log_helper import celery_step
from packages.core.sms_client import send_sms
from worker.celery_app import celery_app

TASK_NAME = "celery.send_sms"


@celery_app.task(
    name="worker.tasks.send_sms",
    bind=True,
    max_retries=3,
    default_retry_delay=60,
)
def send_sms_task(
    self,
    to_number: str,
    text: str,
    metadata: dict[str, Any] | None = None,
):
    metadata = metadata or {}
    try:
        result = send_sms(to_number, text)
        celery_step(
            "sms_send_success",
            task_name=TASK_NAME,
            to_number_masked=f"***{to_number[-4:]}",
            provider="solapi",
            **metadata,
        )
        return result
    except Exception as ex:
        retry_count = getattr(self.request, "retries", 0)
        celery_step(
            "sms_send_failed",
            task_name=TASK_NAME,
            level="warning",
            retry_count=retry_count,
            error_type=ex.__class__.__name__,
            error_message=str(ex),
            **metadata,
        )
        if retry_count >= self.max_retries:
            return {"status": "failed", "error": str(ex)}
        raise self.retry(exc=ex)
