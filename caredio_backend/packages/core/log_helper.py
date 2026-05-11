"""Compatibility wrapper for the canonical audit logging helpers.

Do not add logging logic here. The implementation lives in
``packages.core.audit.log_helper`` so FastAPI access logs and Celery worker logs
share one policy for sanitization, audit DB writes, and Celery file logging.
"""

from packages.core.audit.log_helper import (  # noqa: F401
    access_log,
    access_step,
    celery_step,
    get_today_celery_log_filename,
    get_today_log_filename,
    task_audit_log,
)

