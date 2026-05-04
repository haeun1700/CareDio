# worker/tasks/finalize_analysis.py

import structlog
from worker.celery_app import celery_app
from packages.db.session import SessionLocal
from packages.services.s3_migration import migrate_session_to_s3

log = structlog.get_logger("worker.tasks.finalize_analysis")


@celery_app.task(name="worker.tasks.finalize_analysis")
def finalize_analysis(session_id: str):
    """
    세션 종료 처리:
      1. 마지막 분석 완료 대기
      2. NFS → S3 이관
      3. session.status → COMPLETED
    """
    db = SessionLocal()
    try:
        # NFS → S3 이관
        result = migrate_session_to_s3(db, int(session_id))
        
        log.info(
            "finalize_complete",
            session_id=session_id,
            migration_result=result,
        )
        
        # session 상태 업데이트
        # update_session(db, session_id, status="COMPLETED")
        
    except Exception as ex:
        log.exception("finalize_failed", session_id=session_id, error=str(ex))
    finally:
        db.close()