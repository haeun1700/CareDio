# worker/tasks/retry_s3_migration.py

from pathlib import Path

import structlog

from worker.celery_app import celery_app
from packages.core.config import settings
from packages.db.crud.s3_migration import migrate_session_to_s3
from packages.db.models.recording import RecordSession
from packages.db.session import SessionLocal

log = structlog.get_logger("worker.tasks.retry_s3_migration")

MIGRATION_RECOVERY_STATUSES = {
    "TIMEOUT",
    "TIMEOUT_PROCESSING",
    "TERMINATED_BY_TIMEOUT",
}


def _session_dir_exists(session_id: int) -> bool:
    for root_dir in (
        settings.ECG_SEGMENT_DIR,
        settings.ECG_PREPROCESS_DIR,
        settings.ECG_MERGE_DIR,
    ):
        if (Path(root_dir) / str(session_id)).exists():
            return True
    return False


def enqueue_s3_migration_retry_if_needed(session_id: int, *, countdown: int = 300) -> bool:
    if not _session_dir_exists(session_id):
        log.info(
            "s3_migration_retry_not_scheduled",
            session_id=session_id,
            reason="NO_NFS_SESSION_DIR",
        )
        return False

    celery_app.send_task(
        "worker.tasks.retry_s3_migration",
        args=[session_id],
        countdown=countdown,
    )
    log.info(
        "s3_migration_retry_scheduled",
        session_id=session_id,
        task="worker.tasks.retry_s3_migration",
        countdown_sec=countdown,
    )
    return True


@celery_app.task(
    name="worker.tasks.retry_s3_migration",
    bind=True,
    max_retries=5,
    default_retry_delay=300,
)
def retry_s3_migration(self, session_id: int):
    db = SessionLocal()
    try:
        session = db.query(RecordSession).filter(RecordSession.id == session_id).first()
        if not session:
            log.warning("s3_migration_retry_skipped", session_id=session_id, reason="SESSION_NOT_FOUND")
            return

        if session.status not in MIGRATION_RECOVERY_STATUSES:
            log.info(
                "s3_migration_retry_skipped",
                session_id=session_id,
                session_status=session.status,
                reason="SESSION_STATUS_NOT_RECOVERABLE",
            )
            return

        if not _session_dir_exists(session_id):
            log.info(
                "s3_migration_retry_skipped",
                session_id=session_id,
                session_status=session.status,
                reason="NO_NFS_SESSION_DIR",
            )
            return

        log.info(
            "s3_migration_retry_start",
            session_id=session_id,
            session_status=session.status,
            retry_count=self.request.retries,
        )
        result = migrate_session_to_s3(db, session_id)
        log.info("s3_migration_retry_complete", session_id=session_id, result=result)

        if result["failed_count"] > 0:
            raise RuntimeError(f"s3 migration still has failures: {result['failed_items']}")

        return result
    except Exception as ex:
        retry_count = getattr(self.request, "retries", 0)
        if retry_count >= self.max_retries:
            log.error(
                "s3_migration_retry_exhausted",
                session_id=session_id,
                retry_count=retry_count,
                error=str(ex),
            )
            return

        countdown = min(300 * (2 ** retry_count), 3600)
        log.warning(
            "s3_migration_retry_rescheduled",
            session_id=session_id,
            retry_count=retry_count,
            countdown_sec=countdown,
            error=str(ex),
        )
        raise self.retry(exc=ex, countdown=countdown)
    finally:
        db.close()


@celery_app.task(name="worker.tasks.recover_stuck_s3_migrations")
def recover_stuck_s3_migrations():
    db = SessionLocal()
    try:
        sessions = (
            db.query(RecordSession)
            .filter(RecordSession.status.in_(MIGRATION_RECOVERY_STATUSES))
            .all()
        )
        candidate_ids = [session.id for session in sessions if _session_dir_exists(session.id)]
        if not candidate_ids:
            log.info("stuck_s3_migration_scan_complete", candidate_count=0)
            return {"candidate_count": 0, "candidate_ids": []}

        for session_id in candidate_ids:
            celery_app.send_task("worker.tasks.retry_s3_migration", args=[session_id])

        log.info(
            "stuck_s3_migration_scan_complete",
            candidate_count=len(candidate_ids),
            candidate_ids=candidate_ids,
        )
        return {"candidate_count": len(candidate_ids), "candidate_ids": candidate_ids}
    finally:
        db.close()
