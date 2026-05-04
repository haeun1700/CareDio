# packages/services/s3_migration.py
#
# 역할: NFS → S3 파일 이관 비즈니스 로직
# 세션 종료 시점에 호출됨

import structlog
from datetime import datetime, timezone
from pathlib import Path
from typing import List
from sqlalchemy.orm import Session

from packages.core.hash_util import compute_sha256_from_file
from packages.core.storage import upload_to_s3, delete_local_file
from packages.core.exceptions import HashMismatchError
from packages.db.models.recording import Signal, Preprocessing
# from packages.db.models.session import Session as SessionModel

log = structlog.get_logger("s3_migration")


# ── S3 키 생성 ────────────────────────────────────────────────

# packages/services/s3_migration.py

from packages.core.config import settings


# 카테고리별 prefix 매핑
CATEGORY_PREFIX = {
    "raw":          settings.S3_PREFIX_RAW,           # ecg/raw
    "preprocessed": settings.S3_PREFIX_PREPROCESSED,  # ecg/preprocessed
    "merged":       settings.S3_PREFIX_MERGED,        # ecg/merged
}


def _build_s3_key(category: str, session_id: int, filename: str) -> str:
    """
    S3 키 생성
    
    Args:
        category: "raw" / "preprocessed" / "merged"
        session_id: 세션 ID
        filename: 파일명
    """
    if category not in CATEGORY_PREFIX:
        raise ValueError(f"Unknown category: {category}")
    
    prefix = CATEGORY_PREFIX[category]
    today = datetime.now(timezone.utc)
    date_path = today.strftime("%Y/%m/%d")
    
    return f"{prefix}/{date_path}/session_{session_id}/{filename}"
# ── 단일 파일 이관 ────────────────────────────────────────────

def migrate_file_to_s3(
    local_path: str,
    s3_key: str,
    expected_hash: str,
    target_id: str = "",
) -> str:
    """
    단일 파일을 S3로 이관
    
    절차:
      1. 로컬 파일 hash 검증 (이관 전 무결성 확인)
      2. S3 업로드
      3. S3 업로드 검증 (다운로드해서 hash 재확인) ← 선택
      4. 로컬 파일 삭제
    
    Args:
        local_path: NFS 로컬 경로
        s3_key: S3 저장 키
        expected_hash: DB에 저장된 hash (검증용)
        target_id: 로깅용 식별자
        
    Returns:
        업로드된 S3 키
        
    Raises:
        HashMismatchError: 이관 전 파일이 변조된 경우
        Exception: S3 업로드 실패
    """
    log.info(
        "migration_start",
        target=target_id,
        local_path=local_path,
        s3_key=s3_key,
    )
    
    # 1. 이관 전 무결성 검증
    actual_hash = compute_sha256_from_file(local_path)
    if actual_hash.lower() != expected_hash.lower():
        log.error(
            "migration_hash_mismatch_before_upload",
            target=target_id,
            expected=expected_hash[:12],
            actual=actual_hash[:12],
        )
        raise HashMismatchError(expected_hash, actual_hash, target_id)
    
    # 2. S3 업로드
    upload_to_s3(local_path=local_path, s3_key=s3_key)
    
    log.info(
        "migration_uploaded",
        target=target_id,
        s3_key=s3_key,
    )
    
    # 3. 로컬 파일 삭제
    delete_local_file(local_path)
    
    log.info(
        "migration_complete",
        target=target_id,
        s3_key=s3_key,
    )
    
    return s3_key


# ── 세션 단위 이관 ────────────────────────────────────────────

def migrate_session_to_s3(db: Session, session_id: int) -> dict:
    log.info("session_migration_start", session_id=session_id)

    success_count = 0
    failed_count = 0
    failed_items = []

    # ── signal 이관 ───────────────────────────────────────────
    # signal → batch → session 경로로 조회
    from packages.db.models.recording import Batch

    signals = db.query(Signal).join(
    Batch, Signal.batch_id == Batch.id
    ).filter(
        Batch.session_id == session_id,
        Signal.file_path.isnot(None),
        Signal.file_path.like("./storage/%"),  # ← NFS 경로인 것만
    ).all()

    for signal in signals:
        try:
            s3_key = _build_s3_key(
                category="raw",
                session_id=session_id,
                filename=Path(signal.file_path).name,
            )

            migrate_file_to_s3(
                local_path=signal.file_path,
                s3_key=s3_key,
                expected_hash=signal.hash,
                target_id=f"signal_id={signal.id}",
            )

            signal.file_path = s3_key
            db.commit()
            success_count += 1

        except Exception as ex:
            db.rollback()
            failed_count += 1
            failed_items.append({"type": "signal", "id": signal.id, "error": str(ex)})
            log.error("signal_migration_failed", signal_id=signal.id, error=str(ex))

    # ── preprocessing 이관 ─────────────────────────────────────
    # preprocessing → batch → session 경로로 조회
    preprocessings = db.query(Preprocessing).join(
    Batch, Preprocessing.id == Batch.id
    ).filter(
        Batch.session_id == session_id,
        Preprocessing.file_path.isnot(None),
        Preprocessing.file_path.like("./storage/%"),  # ← NFS 경로인 것만
    ).all()

    for prep in preprocessings:
        try:
            s3_key = _build_s3_key(
                category="preprocessed",
                session_id=session_id,
                filename=Path(prep.file_path).name,
            )

            migrate_file_to_s3(
                local_path=prep.file_path,
                s3_key=s3_key,
                expected_hash=prep.hash,
                target_id=f"preprocessing_id={prep.id}",
            )

            prep.file_path = s3_key
            db.commit()
            success_count += 1

        except Exception as ex:
            db.rollback()
            failed_count += 1
            failed_items.append({"type": "preprocessing", "id": prep.id, "error": str(ex)})
            log.error("preprocessing_migration_failed", preprocessing_id=prep.id, error=str(ex))

    log.info(
        "session_migration_complete",
        session_id=session_id,
        success=success_count,
        failed=failed_count,
    )

    return {
        "session_id": session_id,
        "success_count": success_count,
        "failed_count": failed_count,
        "failed_items": failed_items,
    }