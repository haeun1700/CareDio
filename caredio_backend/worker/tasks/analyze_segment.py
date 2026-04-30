# worker/tasks/analyze_segment.py
"""
분석 트리거: check_new_signals 가 window 완성 시점에 호출.

흐름 (사용자 스펙):
1. window(=batch_duration*6 segment) 의 ECG bytes 를 하나로 통합
2. Neurokit2 기본 전처리 (nk.ecg_clean) 로 cleaned signal 생성
3. cleaned signal 해시 + NFS 저장 + Preprocessing DB 갱신
4. cleaned signal 로 HRV 추출 → Feature DB 저장 → Redis_features push
5. window 신호 상태 DONE / window 클리어 / finalize_analysis 트리거 (있다면)
"""

from __future__ import annotations

import hashlib
import os
import pickle
import time
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import structlog

from packages.core.config import settings
from packages.db.session import SessionLocal
from packages.db.models.recording import Signal
from packages.db.crud.caredio import (
    bulk_update_signal_status,
    get_or_create_preprocessing,
    update_preprocessing,
    create_feature,
)

from worker.celery_app import celery_app
from worker.pipeline.signal import get_window, clear_window
from worker.pipeline.feature import push_feature
from worker.ai.processing.ecg.pipeline import ECGPipeline
from worker.ai.processing.ecg.base import NK2Detector

log = structlog.get_logger("worker.tasks.analyze_segment")


# ── NFS 저장 ──────────────────────────────────────────────────────

def _save_cleaned_to_nfs(session_id: str, batch_id: int, cleaned: np.ndarray) -> str:
    """cleaned signal 을 NFS(=ECG_MERGE_DIR) 에 .npy 로 저장하고 경로 반환."""
    base = Path(settings.ECG_MERGE_DIR) / str(session_id)
    base.mkdir(parents=True, exist_ok=True)
    file_path = base / f"{batch_id}.npy"
    np.save(file_path, cleaned)
    return str(file_path)


# ── 핵심 로직 ─────────────────────────────────────────────────────

def _run_analysis(session_id: str) -> None:
    # 1. window 에서 segment 회수
    raw_segments = get_window(session_id)
    if not raw_segments:
        log.warning("analyze_skip_empty_window", session_id=session_id)
        return

    segments = [pickle.loads(raw) for raw in raw_segments]
    signal_ids = [s["signal_id"] for s in segments]

    # ECG bytes → numpy float64 array, 순서대로 concat
    arrays = [np.frombuffer(s["data"], dtype=np.float64) for s in segments]
    merged = np.concatenate(arrays)

    log.info(
        "analyze_window_loaded",
        session_id=session_id,
        n_segments=len(segments),
        merged_samples=int(merged.size),
    )

    # 2. batch 식별: window 의 첫 signal_id 로 batch_id 조회
    db = SessionLocal()
    try:
        first_signal = db.query(Signal).filter(Signal.id == signal_ids[0]).first()
        if not first_signal:
            log.error("analyze_first_signal_missing", session_id=session_id, signal_id=signal_ids[0])
            return
        batch_id = first_signal.batch_id

        # 3. NK2 전처리 (기본 method = "neurokit")
        import neurokit2 as nk

        t0 = time.perf_counter()
        cleaned = np.asarray(
            nk.ecg_clean(merged, sampling_rate=settings.TARGET_FS, method="neurokit"),
            dtype=np.float64,
        )

        # 4. 해시 + NFS 저장 + Preprocessing 'QUEUED' (SDS-3.3.3)
        cleaned_bytes = cleaned.tobytes()
        file_hash = hashlib.sha256(cleaned_bytes).hexdigest()
        file_path = _save_cleaned_to_nfs(session_id, batch_id, cleaned)

        get_or_create_preprocessing(db, batch_id)
        update_preprocessing(
            db, batch_id,
            file_path=file_path,
            hash_value=file_hash,
            processing_duration=round(time.perf_counter() - t0, 3),
            measured_at=datetime.now(timezone.utc),
            status="QUEUED",
        )
        log.info(
            "analyze_preprocessed",
            session_id=session_id, batch_id=batch_id,
            file_path=file_path, hash=file_hash[:12],
        )

        # 5. HRV 추출 — cleaned signal 그대로 ECGPipeline 에 투입
        #    Detector 도 NK2Detector("neurokit") 사용 (기본 NK2)
        pipeline = ECGPipeline(detector=NK2Detector("neurokit"), cleanup="neurokit")
        result = pipeline.run(cleaned, sampling_rate=settings.TARGET_FS, compute_hrv=True)

        if result.error:
            log.warning(
                "analyze_hrv_partial",
                session_id=session_id, batch_id=batch_id, error=result.error,
            )

        # Feature 'QUEUED' 저장 (SDS-3.3.4) — DONE 전이는 Redis_features 밀려나갈 때
        create_feature(db, batch_id, features=result.hrv, status="QUEUED")

        # HRV 완료 → Preprocessing 'DONE' (SDS-3.3.4)
        update_preprocessing(db, batch_id, status="DONE")

        # 6. Redis_features push (max-count 관리 / overflow→DONE 은 별도 영역)
        push_feature(session_id, pickle.dumps({
            "batch_id": batch_id,
            "features": result.hrv,
            "n_peaks": result.n_cleaned,
        }))

        # 7. window 신호 상태 DONE, window 클리어 (현재 batch 모드)
        bulk_update_signal_status(db, signal_ids, "DONE")

        log.info(
            "analyze_complete",
            session_id=session_id, batch_id=batch_id,
            n_signals=len(signal_ids), n_peaks=result.n_cleaned,
            hrv_keys=list(result.hrv.keys()),
        )
    finally:
        db.close()

    clear_window(session_id)


# ── Celery 태스크 ─────────────────────────────────────────────────

@celery_app.task(name="worker.tasks.analyze_segment")
def analyze_segment(session_id: str):
    try:
        _run_analysis(session_id)
    except Exception as ex:
        log.error("analyze_segment_error", session_id=session_id, error=str(ex), exc_info=True)
        raise
