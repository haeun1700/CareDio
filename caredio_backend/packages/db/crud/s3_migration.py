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
#
# S3 키 패턴:
#   ecg/raw/2026/05/02/session_39/1.csv
#   ecg/preprocessed/2026/05/02/session_39/2min_001.npy
#   ecg/merged/2026/05/02/session_39/full.csv

from datetime import datetime, timezone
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
    
    예시:
      _build_s3_key("raw", 39, "1.csv")
      → "ecg/raw/2026/05/02/session_39/1.csv"
    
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
    """
    세션 종료 시 해당 세션의 모든 파일을 S3로 이관
    
    이관 대상:
      - signal: 모든 10초 ECG 파일
      - preprocessing: 모든 2분 전처리 파일
      - 합본 파일 (있다면)
    
    절차:
      1. 세션 소속 signal/preprocessing 조회
      2. 각 파일을 S3로 이관
      3. DB의 storage_type, file_path 업데이트
    
    Args:
        db: DB 세션
        session_id: 이관할 세션 ID
        
    Returns:
        이관 결과 통계 (성공/실패 개수)
    """
    log.info("session_migration_start", session_id=session_id)
    
    success_count = 0
    failed_count = 0
    failed_items: List[dict] = []
    
    # 1. signal 이관
    signals = db.query(Signal).filter(
        Signal.batch_id.in_(
            db.query(Preprocessing.id).filter(
                Preprocessing.session_id == session_id  # 실제 ERD 관계에 맞게 수정 필요
            )
        ),
        Signal.storage_type == "LOCAL",
    ).all()
    
    for signal in signals:
        try:
            s3_key = _build_s3_key(
                category="signals",
                session_id=session_id,
                filename=Path(signal.file_path).name,
            )
            
            migrate_file_to_s3(
                local_path=signal.file_path,
                s3_key=s3_key,
                expected_hash=signal.hash,
                target_id=f"signal_id={signal.id}",
            )
            
            # DB 업데이트
            signal.file_path = s3_key
            signal.storage_type = "S3"
            db.commit()
            
            success_count += 1
            
        except Exception as ex:
            db.rollback()
            failed_count += 1
            failed_items.append({
                "type": "signal",
                "id": signal.id,
                "error": str(ex),
            })
            log.error(
                "signal_migration_failed",
                signal_id=signal.id,
                error=str(ex),
            )
    
    # 2. preprocessing 이관
    preprocessings = db.query(Preprocessing).filter(
        Preprocessing.session_id == session_id,  # ERD 관계에 맞게 수정 필요
        Preprocessing.storage_type == "LOCAL",
    ).all()
    
    for prep in preprocessings:
        try:
            s3_key = _build_s3_key(
                category="preprocessings",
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
            prep.storage_type = "S3"
            db.commit()
            
            success_count += 1
            
        except Exception as ex:
            db.rollback()
            failed_count += 1
            failed_items.append({
                "type": "preprocessing",
                "id": prep.id,
                "error": str(ex),
            })
    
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