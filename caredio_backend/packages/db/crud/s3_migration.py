# packages/db/crud/s3_migration.py
#
# 역할: NFS → S3 파일 이관 비즈니스 로직
# 세션 종료 시점에 호출됨

import time
import uuid
import structlog
from datetime import datetime, timezone
from pathlib import Path
from sqlalchemy.orm import Session

from packages.core.config import settings
from packages.core.hash_util import compute_sha256_from_file
from packages.core.storage import upload_to_s3, delete_local_file
from packages.core.exceptions import HashMismatchError
from packages.db.models.recording import Signal, Preprocessing, Batch, BatchSignal

log = structlog.get_logger("s3_migration")

CATEGORY_PREFIX = {
    "raw":          settings.S3_PREFIX_RAW,
    "preprocessed": settings.S3_PREFIX_PREPROCESSED,
    "merged":       settings.S3_PREFIX_MERGED,
}

# step → action prefix 매핑
_STEP_ACTION = {
    "HASH_VERIFY":  "s3.hash_verify",
    "S3_UPLOAD":    "s3.upload",
    "LOCAL_DELETE": "s3.local_delete",
    "DB_UPDATE":    "s3.db_update",
}


# ── 내부 헬퍼 ─────────────────────────────────────────────────

def _ms(t0: float) -> float:
    return round((time.perf_counter() - t0) * 1000, 2)


def _audit_step(
    workflow_id: str,
    session_id: int,
    step: str,
    status: str,           # "success" | "failed"
    target_type: str,      # "SIGNAL" | "PREPROCESSING" | "MERGED"
    target_id: str,
    elapsed_ms: float,
    **extra,
) -> None:
    """단일 step 결과를 Audit DB에 1 row로 기록."""
    from packages.core.audit_log import insert_audit_log
    from packages.core.log_helper import get_today_log_filename

    action = f"{_STEP_ACTION[step]}.{status}"
    content = {
        "step": step,
        "target_type": target_type,
        "target_id": target_id,
        "elapsed_ms": elapsed_ms,
        **extra,
    }
    now = datetime.now(timezone.utc)
    insert_audit_log(
        keycloak_id=None,
        task_id=workflow_id,
        session_id=session_id,
        task_name="s3.migration",
        action=action,
        content=content,
        access_log_path=get_today_log_filename(),
        created_at=now,
        completed_at=now,
        service_name="celery-worker",
    )


def _build_s3_key(category: str, session_id: int, filename: str) -> str:
    if category not in CATEGORY_PREFIX:
        raise ValueError(f"Unknown category: {category}")
    prefix = CATEGORY_PREFIX[category]
    date_path = datetime.now(timezone.utc).strftime("%Y/%m/%d")
    return f"{prefix}/{date_path}/session_{session_id}/{filename}"


# ── 단일 파일 이관 ────────────────────────────────────────────

def migrate_file_to_s3(
    local_path: str,
    s3_key: str,
    expected_hash: str,
    workflow_id: str,
    session_id: int,
    target_type: str,
    target_id: str,
) -> str:
    """
    단일 파일을 S3로 이관. 각 단계별 Audit DB 1 row 기록.

    Steps: HASH_VERIFY → S3_UPLOAD → LOCAL_DELETE
    DB_UPDATE는 호출자(migrate_session_to_s3)가 commit 후 기록.

    Raises:
        HashMismatchError: 이관 전 파일 변조 감지
        Exception: S3 업로드 / 로컬 삭제 실패
    """
    # ── Step 1: HASH_VERIFY ───────────────────────────────────
    t = time.perf_counter()
    actual_hash = compute_sha256_from_file(local_path)
    elapsed = _ms(t)

    if actual_hash.lower() != expected_hash.lower():
        log.error(
            "hash_verify_failed",
            target_type=target_type, target_id=target_id,
            expected=expected_hash[:12], actual=actual_hash[:12],
        )
        _audit_step(
            workflow_id, session_id, "HASH_VERIFY", "failed",
            target_type, target_id, elapsed,
            reason="hash_mismatch",
            expected=expected_hash[:12],
            actual=actual_hash[:12],
        )
        raise HashMismatchError(expected_hash, actual_hash, target_id)

    log.info(
        "hash_verify_ok",
        target_type=target_type, target_id=target_id, elapsed_ms=elapsed,
    )
    _audit_step(
        workflow_id, session_id, "HASH_VERIFY", "success",
        target_type, target_id, elapsed,
        sha256=actual_hash[:16],
    )

    # ── Step 2: S3_UPLOAD ────────────────────────────────────
    t = time.perf_counter()
    try:
        upload_to_s3(local_path=local_path, s3_key=s3_key)
        elapsed = _ms(t)
    except Exception as ex:
        elapsed = _ms(t)
        log.error(
            "s3_upload_failed",
            target_type=target_type, target_id=target_id,
            s3_key=s3_key, error=str(ex), elapsed_ms=elapsed,
        )
        _audit_step(
            workflow_id, session_id, "S3_UPLOAD", "failed",
            target_type, target_id, elapsed,
            s3_key=s3_key, reason=str(ex),
        )
        raise

    log.info(
        "s3_upload_ok",
        target_type=target_type, target_id=target_id,
        s3_key=s3_key, elapsed_ms=elapsed,
    )
    _audit_step(
        workflow_id, session_id, "S3_UPLOAD", "success",
        target_type, target_id, elapsed,
        s3_key=s3_key,
    )

    # ── Step 3: LOCAL_DELETE ─────────────────────────────────
    t = time.perf_counter()
    try:
        delete_local_file(local_path)
        elapsed = _ms(t)
    except Exception as ex:
        elapsed = _ms(t)
        log.error(
            "local_delete_failed",
            target_type=target_type, target_id=target_id,
            local_path=local_path, error=str(ex), elapsed_ms=elapsed,
        )
        _audit_step(
            workflow_id, session_id, "LOCAL_DELETE", "failed",
            target_type, target_id, elapsed,
            local_path=local_path, reason=str(ex),
        )
        raise

    log.info(
        "local_delete_ok",
        target_type=target_type, target_id=target_id, elapsed_ms=elapsed,
    )
    _audit_step(
        workflow_id, session_id, "LOCAL_DELETE", "success",
        target_type, target_id, elapsed,
    )

    return s3_key


# ── 원본 병합 ─────────────────────────────────────────────────

def _create_merged_file(signals: list, session_id: int) -> tuple[str, str] | tuple[None, None]:
    """NFS raw CSV들을 seq_no 순으로 병합. raw 파일 S3 이관 전에 호출."""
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
      2. raw 개별 파일 S3 이관 (HASH_VERIFY → S3_UPLOAD → LOCAL_DELETE → DB_UPDATE)
      3. 전처리 파일 S3 이관
      4. 병합 파일 S3 이관
    """
    log.info("session_migration_start", session_id=session_id)

    success_count = 0
    failed_count = 0
    failed_items = []

    # ── 1. raw signal 목록 조회 ───────────────────────────────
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

    # ── 2. 원본 병합 ─────────────────────────────────────────
    merged_local_path, merged_hash = _create_merged_file(signals, session_id)

    # ── 3. raw 개별 파일 S3 이관 ──────────────────────────────
    for signal in signals:
        workflow_id = str(uuid.uuid4())
        try:
            s3_key = _build_s3_key("raw", session_id, Path(signal.file_path).name)
            migrate_file_to_s3(
                local_path=signal.file_path,
                s3_key=s3_key,
                expected_hash=signal.hash,
                workflow_id=workflow_id,
                session_id=session_id,
                target_type="SIGNAL",
                target_id=str(signal.id),
            )

            # Step 4: DB_UPDATE
            t = time.perf_counter()
            signal.file_path = s3_key
            db.commit()
            _audit_step(
                workflow_id, session_id, "DB_UPDATE", "success",
                "SIGNAL", str(signal.id), _ms(t),
                field="file_path", s3_key=s3_key,
            )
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
        workflow_id = str(uuid.uuid4())
        try:
            s3_key = _build_s3_key("preprocessed", session_id, Path(prep.file_path).name)
            migrate_file_to_s3(
                local_path=prep.file_path,
                s3_key=s3_key,
                expected_hash=prep.hash,
                workflow_id=workflow_id,
                session_id=session_id,
                target_type="PREPROCESSING",
                target_id=str(prep.id),
            )

            t = time.perf_counter()
            prep.file_path = s3_key
            db.commit()
            _audit_step(
                workflow_id, session_id, "DB_UPDATE", "success",
                "PREPROCESSING", str(prep.id), _ms(t),
                field="file_path", s3_key=s3_key,
            )
            success_count += 1

        except Exception as ex:
            db.rollback()
            failed_count += 1
            failed_items.append({"type": "preprocessing", "id": prep.id, "error": str(ex)})
            log.error("preprocessing_migration_failed", preprocessing_id=prep.id, error=str(ex))

    # ── 5. 병합 파일 S3 이관 ──────────────────────────────────
    if merged_local_path and merged_hash:
        workflow_id = str(uuid.uuid4())
        try:
            s3_key = _build_s3_key("merged", session_id, "merged.csv")
            migrate_file_to_s3(
                local_path=merged_local_path,
                s3_key=s3_key,
                expected_hash=merged_hash,
                workflow_id=workflow_id,
                session_id=session_id,
                target_type="MERGED",
                target_id=str(session_id),
            )

            t = time.perf_counter()
            from packages.db.models.recording import RecordSession
            db.query(RecordSession).filter(RecordSession.id == session_id).update(
                {"file_path": s3_key}
            )
            db.commit()
            _audit_step(
                workflow_id, session_id, "DB_UPDATE", "success",
                "MERGED", str(session_id), _ms(t),
                field="file_path", s3_key=s3_key,
            )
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
