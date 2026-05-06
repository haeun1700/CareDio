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
from packages.db.models.recording import Signal, Preprocessing, Batch, BatchSignal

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


# ── 원본 병합 ─────────────────────────────────────────────────

def _create_merged_file(signals: list, session_id: int) -> tuple[str, str] | tuple[None, None]:
    """
    NFS에 남아있는 raw CSV들을 seq_no 순으로 하나의 파일로 병합.
    raw 파일 S3 이관(삭제) 전에 호출해야 함.
    Returns: (merged_local_path, sha256_hash) | (None, None)
    """
    local_signals = sorted(
        [s for s in signals if s.file_path and Path(s.file_path).exists()],
        key=lambda s: s.seq_no,
    )
    if not local_signals:
        log.warning("merge_skipped_no_local_files", session_id=session_id)
        return None, None

    merge_dir = Path(settings.ECG_MERGE_DIR) / str(session_id)
    merge_dir.mkdir(parents=True, exist_ok=True)
    merged_path = merge_dir / "merged.csv"

    with merged_path.open("wb") as out:
        for signal in local_signals:
            out.write(Path(signal.file_path).read_bytes())

    file_hash = compute_sha256_from_file(str(merged_path))
    log.info(
        "merge_complete",
        session_id=session_id,
        n_segments=len(local_signals),
        merged_path=str(merged_path),
        hash=file_hash[:12],
    )
    return str(merged_path), file_hash


# ── 세션 단위 이관 ────────────────────────────────────────────

def migrate_session_to_s3(db: Session, session_id: int) -> dict:
    """
    세션 종료 후 NFS → S3 전체 이관.

    실행 순서:
      1. 원본 병합 (raw CSV → merged.csv) — raw 파일 삭제 전에 수행
      2. raw 개별 파일 S3 이관 + NFS 삭제
      3. 전처리 파일 S3 이관 + NFS 삭제
      4. 병합 파일 S3 이관 + NFS 삭제
    """
    log.info("session_migration_start", session_id=session_id)

    success_count = 0
    failed_count = 0
    failed_items = []

    # ── 1. raw signal 목록 조회 ───────────────────────────────
    # Signal ↔ Batch 는 BatchSignal(M:N) junction 경유, distinct로 중복 제거
    signals = (
        db.query(Signal)
        .join(BatchSignal, Signal.id == BatchSignal.signal_id)
        .join(Batch, BatchSignal.batch_id == Batch.id)
        .filter(
            Batch.session_id == session_id,
            Signal.file_path.isnot(None),
            Signal.hash.isnot(None),
            ~Signal.file_path.like(f"{settings.S3_PREFIX_RAW}%"),
        )
        .distinct()
        .all()
    )

    # ── 2. 원본 병합 (raw 파일이 로컬에 있을 때 먼저 수행) ────
    merged_local_path, merged_hash = _create_merged_file(signals, session_id)

    # ── 3. raw 개별 파일 S3 이관 ──────────────────────────────
    for signal in signals:
        try:
            s3_key = _build_s3_key("raw", session_id, Path(signal.file_path).name)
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

    # ── 4. 전처리 파일 S3 이관 ────────────────────────────────
    preprocessings = (
        db.query(Preprocessing)
        .join(Batch, Preprocessing.id == Batch.id)
        .filter(
            Batch.session_id == session_id,
            Preprocessing.file_path.isnot(None),
            Preprocessing.hash.isnot(None),
            ~Preprocessing.file_path.like(f"{settings.S3_PREFIX_PREPROCESSED}%"),
        )
        .all()
    )

    for prep in preprocessings:
        try:
            s3_key = _build_s3_key("preprocessed", session_id, Path(prep.file_path).name)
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

    # ── 5. 병합 파일 S3 이관 ──────────────────────────────────
    if merged_local_path and merged_hash:
        try:
            s3_key = _build_s3_key("merged", session_id, "merged.csv")
            migrate_file_to_s3(
                local_path=merged_local_path,
                s3_key=s3_key,
                expected_hash=merged_hash,
                target_id=f"session_id={session_id}_merged",
            )
            # session.file_path를 S3 키로 업데이트
            from packages.db.models.recording import RecordSession
            db.query(RecordSession).filter(RecordSession.id == session_id).update(
                {"file_path": s3_key}
            )
            db.commit()
            success_count += 1
        except Exception as ex:
            db.rollback()
            failed_count += 1
            failed_items.append({"type": "merged", "id": session_id, "error": str(ex)})
            log.error("merged_migration_failed", session_id=session_id, error=str(ex))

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