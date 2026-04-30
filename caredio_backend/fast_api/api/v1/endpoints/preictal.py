# fast_api/api/v1/endpoints/preictal.py

import pickle
import uuid
import structlog
import numpy as np
from datetime import datetime, timezone, timedelta

from fastapi import APIRouter, Depends, HTTPException, Path, Body, status
from sqlalchemy.orm import Session

from packages.core.auth_user import AuthUser
from packages.core.config import settings
from packages.core.redis_client import (
    get_buffer_redis,
    get_signal_redis,
    get_feature_redis,
    buffer_key,
    signal_key,
    feature_key,
)
from packages.db.session import get_db
from packages.db.models.system import Audit
from packages.db.crud.caredio import (
    get_session,
    create_batch,
    get_active_batch,
    create_signal,
    get_signal_by_seq,
    drop_active_signals,
    drop_active_preprocessing,
    update_signal_status,
)
from packages.schemas.preictal import SegmentCreate, SegmentResponse
from fast_api.api.dependencies import require_patient

log = structlog.get_logger("preictal")
router = APIRouter()

# SDS-4.2: 전송-수신 허용 시간차 (초)
_TIMING_THRESHOLD = 5.0


def _write_audit(
    db: Session,
    keycloak_id: str,
    session_id: int,
    action: str,
    task_name: str,
    content: dict,
) -> None:
    entry = Audit(
        keycloak_id=keycloak_id,
        task_id=str(uuid.uuid4()),
        session_id=session_id,
        task_name=task_name,
        content=content,
        action=action,
        service_name="preictal",
    )
    db.add(entry)
    db.commit()


def _ensure_active_batch(db: Session, session_id: int):
    return get_active_batch(db, session_id) or create_batch(
        db, session_id, settings.WINDOW_HRV * settings.STRIDE_HRV
    )


# -------------------------------------------------------------------------------------
# POST /sessions/{session_id}/signals
# SDS-4.2: ECG 신호 수신 (UC-02)

@router.post("/sessions/{session_id}/signals", status_code=status.HTTP_202_ACCEPTED)
async def receive_signal(
    session_id: int = Path(...),
    body: SegmentCreate = Body(...),
    db: Session = Depends(get_db),
    current_user: AuthUser = Depends(require_patient),
):
    # ------------------------------------------------------------------
    # 0. 세션 존재 및 상태 검증 (스펙엔 없으나 안전장치)
    session = get_session(db, session_id)
    if not session:
        raise HTTPException(
            status_code=404,
            detail={"code": "SESSION_NOT_FOUND", "message": "세션을 찾을 수 없습니다."},
        )
    if session.status != "RECORDING":
        raise HTTPException(
            status_code=400,
            detail={
                "code": "SESSION_NOT_RECORDING",
                "message": f"세션 상태가 RECORDING이 아닙니다: {session.status}",
            },
        )

    # ------------------------------------------------------------------
    # SDS-4.2 정합성 체크 #3: seq_no 중복 (TC-API-005)
    # 다이어그램: signal INSERT(status='LOST') + audit DUPLICATE_SEQ + 400
    if get_signal_by_seq(db, session_id, body.seq_no):
        batch = _ensure_active_batch(db, session_id)
        end_at = body.start_time + timedelta(seconds=body.duration)
        lost_signal = create_signal(
            db, batch.id, body.seq_no, body.duration,
            start_at=body.start_time, end_at=end_at,
            send_at=body.send_at, status="LOST",
        )
        _write_audit(
            db, current_user.sub, session_id,
            action="DUPLICATE_SEQ",
            task_name="receive_signal",
            content={"seq_no": body.seq_no, "signal_id": lost_signal.id},
        )
        log.warning("preictal", step="duplicate_seq", session_id=session_id, seq_no=body.seq_no)
        raise HTTPException(
            status_code=400,
            detail={"code": "DUPLICATE_SEQ", "message": "중복된 seq_no입니다.", "seq_no": body.seq_no},
        )

    # ------------------------------------------------------------------
    # SDS-4.2 정합성 체크 #5: send_at 시간차 (TC-API-006)
    # 다이어그램: UNRELIABLE INSERT → audit TIME_DIFF_EXCEEDED → flush → bulk DROPPED → audit BUFFER_FLUSHED → 400
    recv_time = datetime.now(timezone.utc)
    time_diff = abs((recv_time - body.send_at).total_seconds())

    if time_diff >= _TIMING_THRESHOLD:
        batch = _ensure_active_batch(db, session_id)
        end_at = body.start_time + timedelta(seconds=body.duration)
        unreliable_signal = create_signal(
            db, batch.id, body.seq_no, body.duration,
            start_at=body.start_time, end_at=end_at,
            send_at=body.send_at, status="UNRELIABLE",
        )

        _write_audit(
            db, current_user.sub, session_id,
            action="TIME_DIFF_EXCEEDED",
            task_name="receive_signal",
            content={
                "signal_id": unreliable_signal.id,
                "seq_no": body.seq_no,
                "time_diff_sec": round(time_diff, 3),
            },
        )

        # Redis flush: buffers(db=2) / signals(db=3) / features(db=4)
        get_buffer_redis().delete(buffer_key(session_id))
        get_signal_redis().delete(signal_key(session_id))
        get_feature_redis().delete(feature_key(session_id))

        # cascade: 진행중 Signal/Preprocessing 모두 DROPPED
        dropped_signals = drop_active_signals(db, session_id)
        dropped_preprocessing = drop_active_preprocessing(db, session_id)

        # 분석 윈도우 리셋: 다음 정상 신호가 깨끗한 batch에서 시작
        create_batch(db, session_id, settings.WINDOW_HRV * settings.STRIDE_HRV)

        _write_audit(
            db, current_user.sub, session_id,
            action="BUFFER_FLUSHED",
            task_name="receive_signal",
            content={
                "dropped_signal_count": dropped_signals,
                "dropped_preprocessing_count": dropped_preprocessing,
            },
        )
        log.warning(
            "preictal", step="unreliable_time_diff",
            session_id=session_id, seq_no=body.seq_no,
            time_diff=round(time_diff, 3),
            dropped_signals=dropped_signals, dropped_preprocessing=dropped_preprocessing,
        )
        raise HTTPException(
            status_code=400,
            detail={
                "code": "TIME_DIFF_EXCEEDED",
                "message": "전송-수신 시간 차이가 허용치를 초과했습니다.",
                "time_diff_sec": round(time_diff, 3),
                "time_correction_required": True,
            },
        )

    # ------------------------------------------------------------------
    # 정상 흐름 (UC-02): WAITING INSERT → buffer push → BUFFERED UPDATE → audit
    batch = _ensure_active_batch(db, session_id)
    end_at = body.start_time + timedelta(seconds=body.duration)
    signal = create_signal(
        db, batch.id, body.seq_no, body.duration,
        start_at=body.start_time, end_at=end_at,
        send_at=body.send_at, status="WAITING",
    )

    # Redis_buffers (db=2) 적재: worker.tasks.check_new_signals 가 lpop 으로 소비
    # payload: pickle({signal_id, seq_no, data: bytes(numpy), start_at: str ISO8601})
    ecg_array = np.asarray(body.data.get("ecg", []), dtype=np.float64)
    payload = pickle.dumps({
        "signal_id": signal.id,
        "seq_no": body.seq_no,
        "data": ecg_array.tobytes(),
        "start_at": body.start_time.isoformat(),
    })
    get_buffer_redis().rpush(buffer_key(session_id), payload)

    # buffer 적재 성공 → 상태 BUFFERED 로 전이
    update_signal_status(db, signal.id, "BUFFERED")

    _write_audit(
        db, current_user.sub, session_id,
        action="SIGNAL_RECEIVED",
        task_name="receive_signal",
        content={"signal_id": signal.id, "seq_no": body.seq_no},
    )
    log.info(
        "preictal", step="signal_received",
        session_id=session_id, seq_no=body.seq_no, signal_id=signal.id,
    )
    return SegmentResponse(
        session_id=session_id,
        seq_no=body.seq_no,
        status="BUFFERED",
        message="신호가 정상적으로 수신되었습니다.",
    )
