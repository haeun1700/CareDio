# worker/tasks/analyze_segment.py
"""
분석 트리거: check_new_signals 가 window 완성 시점에 호출.

흐름:
1. Redis_signals 에서 window 의 처음 N(=redis_signals_max_count) 개 회수
2. ECG bytes 통합 → Neurokit2 ecg_clean 전처리
3. hash 계산 + NFS 저장 + Preprocessing DB UPDATE (QUEUED)
4. ECGPipeline 으로 HRV feature 추출 → Feature DB INSERT (QUEUED)
5. Preprocessing → DONE, signals → DONE, window trim, finalize_analysis 트리거
"""

from __future__ import annotations

import hashlib
import pickle
import time
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import structlog

from packages.core.config import settings
from packages.db.session import SessionLocal
from packages.db.models.recording import RecordSession, Signal
from packages.db.crud.caredio import (
    bulk_update_signal_status,
    get_or_create_preprocessing,
    update_preprocessing,
    create_feature,
)

from worker.celery_app import celery_app
from worker.task_common import get_config
from worker.pipeline.signal import get_window, trim_window
from worker.pipeline.feature import push_feature
from worker.ai.processing.ecg.pipeline import ECGPipeline
from worker.ai.processing.ecg.base import NK2Detector

log = structlog.get_logger("worker.tasks.analyze_segment")


# ── NFS 저장 ──────────────────────────────────────────────────────

def _save_cleaned_to_nfs(session_id: str, batch_id: int, cleaned: np.ndarray) -> str:
    """cleaned signal 을 NFS(=ECG_MERGE_DIR) 에 .csv 로 저장하고 경로 반환."""
    base = Path(settings.ECG_MERGE_DIR) / str(session_id)
    base.mkdir(parents=True, exist_ok=True)
    file_path = base / f"{batch_id}.csv"
    np.savetxt(file_path, cleaned, delimiter=",")
    return str(file_path)


# ── Celery 태스크 ─────────────────────────────────────────────────

@celery_app.task(name="worker.tasks.analyze_segment")
def analyze_segment(session_id: str):
    config = get_config()
    max_count = config.redis_signals_max_count

    # 1. Redis_signals window 회수 (처음 N 개만 처리 → trim 과 일치)
    window_raw = get_window(session_id)
    if len(window_raw) < max_count:
        log.warning("window_not_full", session_id=session_id, window_len=len(window_raw))
        return
    window_raw = window_raw[:max_count]

    segments = [pickle.loads(raw) for raw in window_raw]
    signal_ids = [s["signal_id"] for s in segments]

    # 2. ECG bytes → numpy float64 array, 순서대로 concat
    arrays = [np.frombuffer(s["data"], dtype=np.float64) for s in segments]
    merged = np.concatenate(arrays)

    log.info(
        "analyze_window_loaded",
        session_id=session_id,
        n_segments=len(segments),
        merged_samples=int(merged.size),
    )

    db = SessionLocal()
    try:
        # batch 식별: window 의 첫 signal_id 로 batch_id 조회
        first_signal = db.query(Signal).filter(Signal.id == signal_ids[0]).first()
        if not first_signal:
            log.error("analyze_first_signal_missing", session_id=session_id, signal_id=signal_ids[0])
            return
        batch_id = first_signal.batch_id

        import neurokit2 as nk

        # 3. fs ≠ TARGET_FS 인 경우 리샘플링 (병합 후, 전처리 전)
        # signal이 존재하면 session은 FK 무결성상 반드시 존재해야 함.
        # 누락 = DB 손상 → silent fallback 시 잘못된 fs로 분석되어 결과 신뢰 불가
        record_session = db.query(RecordSession).filter(RecordSession.id == int(session_id)).first()
        if not record_session:
            log.error(
                "analyze_session_missing",
                session_id=session_id,
                signal_id=signal_ids[0],
                batch_id=batch_id,
            )
            return

        source_fs = record_session.fs
        if source_fs != settings.TARGET_FS:
            merged = np.asarray(
                nk.signal_resample(
                    merged,
                    sampling_rate=source_fs,
                    desired_sampling_rate=settings.TARGET_FS,
                    method="interpolation",
                ),
                dtype=np.float64,
            )
            log.info(
                "analyze_resampled",
                session_id=session_id,
                source_fs=source_fs,
                target_fs=settings.TARGET_FS,
                resampled_samples=int(merged.size),
            )

        # 4. NK2 전처리 (기본 method = "neurokit")
        t0 = time.perf_counter()
        cleaned = np.asarray(
            nk.ecg_clean(merged, sampling_rate=settings.TARGET_FS, method="neurokit"),
            dtype=np.float64,
        )

        # 4. 해시 + NFS 저장 + Preprocessing 'WAITING' (SDS-3.3.3)
        cleaned_bytes = cleaned.tobytes()
        file_hash = hashlib.sha256(cleaned_bytes).hexdigest()
        file_path = _save_cleaned_to_nfs(session_id, batch_id, cleaned)

        get_or_create_preprocessing(db, batch_id)
        update_preprocessing(
            db, batch_id,
            file_path=file_path,
            hash=file_hash,
            processing_duration=round(time.perf_counter() - t0, 3),
            measured_at=datetime.now(timezone.utc),
            status="WAITING",
        )
        log.info(
            "analyze_preprocessed",
            session_id=session_id, batch_id=batch_id,
            file_path=file_path, hash=file_hash[:12],
        )

        # 5. HRV 추출 — cleaned signal 그대로 ECGPipeline 에 투입
        pipeline = ECGPipeline(detector=NK2Detector("neurokit"), cleanup="neurokit")
        result = pipeline.run(cleaned, sampling_rate=settings.TARGET_FS, compute_hrv=True)

        if result.error:
            log.warning(
                "analyze_hrv_partial",
                session_id=session_id, batch_id=batch_id, error=result.error,
            )

        # Feature 'QUEUED' 저장 (SDS-3.3.4) — DONE 전이는 Redis_features 밀려나갈 때
        create_feature(db, batch_id, features=result.hrv, status="QUEUED")

        # 6. HRV 완료 → Preprocessing 'DONE' (SDS-3.3.4)
        update_preprocessing(db, batch_id, status="DONE")

        # 7. Redis_features push
        feature_len = push_feature(session_id, pickle.dumps({
            "batch_id": batch_id,
            "features": result.hrv,
            "n_peaks": result.n_cleaned,
        }))

        # 8. window 신호 상태 DONE
        bulk_update_signal_status(db, signal_ids, "DONE")

        log.info(
            "analyze_complete",
            session_id=session_id, batch_id=batch_id,
            n_signals=len(signal_ids), n_peaks=result.n_cleaned,
            hrv_keys=list(result.hrv.keys()),
        )
    finally:
        db.close()

    # 9. 처리한 N개만 제거 (텀블링 — 그 사이 쌓인 segment 는 유지)
    trim_window(session_id, max_count)

    # 10. finalize_analysis 트리거 (redis_features가 max_count 이상일 때만)
    if feature_len >= config.redis_features_max_count:
        celery_app.send_task("worker.tasks.finalize_analysis", args=[session_id])
        log.info("finalize_triggered", session_id=session_id)

    # 11. trim 후에도 window에 충분한 segment가 쌓여있으면 즉시 재트리거
    remaining = get_window(session_id)
    if len(remaining) >= max_count:
        celery_app.send_task("worker.tasks.analyze_segment", args=[session_id])
        log.info("analyze_retriggered", session_id=session_id, remaining=len(remaining))
