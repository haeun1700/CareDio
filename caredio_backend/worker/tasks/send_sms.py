import json
from typing import Any

from packages.core.audit.log_helper import celery_step
from packages.core.sms_client import send_sms
from packages.db.crud.sms import mark_sms_message_failed, mark_sms_message_sent
from packages.db.session import SessionLocal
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
    sms_message_id: int | None = None,
    metadata: dict[str, Any] | None = None,
):
    metadata = metadata or {}
    try:
        result = send_sms(to_number, text)
        if sms_message_id is not None:
            _safe_mark_sms_sent(sms_message_id, result, metadata)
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
            if sms_message_id is not None:
                _safe_mark_sms_failed(sms_message_id, str(ex), metadata)
            return {"status": "failed", "error": str(ex)}
        raise self.retry(exc=ex)


def _safe_mark_sms_sent(sms_message_id: int, result: dict[str, Any], metadata: dict[str, Any]) -> None:
    db = SessionLocal()
    try:
        mark_sms_message_sent(
            db,
            sms_message_id,
            provider_response=json.dumps(result, ensure_ascii=False),
        )
    except Exception as ex:
        celery_step(
            "sms_status_update_failed",
            task_name=TASK_NAME,
            level="error",
            sms_message_id=sms_message_id,
            next_status="SENT",
            error_type=ex.__class__.__name__,
            error_message=str(ex),
            **_status_log_metadata(metadata),
        )
    finally:
        db.close()


def _safe_mark_sms_failed(sms_message_id: int, error_message: str, metadata: dict[str, Any]) -> None:
    db = SessionLocal()
    try:
        mark_sms_message_failed(db, sms_message_id, error_message)
    except Exception as ex:
        celery_step(
            "sms_status_update_failed",
            task_name=TASK_NAME,
            level="error",
            sms_message_id=sms_message_id,
            next_status="FAILED",
            error_type=ex.__class__.__name__,
            error_message=str(ex),
            **_status_log_metadata(metadata),
        )
    finally:
        db.close()


def _status_log_metadata(metadata: dict[str, Any]) -> dict[str, Any]:
    return {key: value for key, value in metadata.items() if key != "sms_message_id"}
