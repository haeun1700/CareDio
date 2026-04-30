# fast_api/api/v1/endpoints/preictal.py

import json
import uuid
import structlog
from datetime import datetime, timezone, timedelta

from fastapi import APIRouter, Depends, HTTPException, Path, Body
from sqlalchemy.orm import Session

from packages.core.auth_user import AuthUser
from packages.core.config import settings
from packages.core.redis_client import get_redis
from packages.db.session import get_db
from packages.db.models.system import Audit
from packages.db.crud.caredio import (
    get_session,
    create_batch,
    get_active_batch,
    create_signal,
    get_signal_by_seq,
    drop_active_signals,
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


# -------------------------------------------------------------------------------------
# POST /recording/{session_id}/signal
# SDS-4.2: ECG 신호 수신

@router.post("/recording/{session_id}/signal")
async def receive_signal(
    session_id: int = Path(...),
    body: SegmentCreate = Body(...),
    db: Session = Depends(get_db),
    current_user: AuthUser = Depends(require_patient),
):
    # ------------------------------------------------------------------
    # 1. 세션 존재 및 상태 검증
    session = get_session(db, session_id)
    if not session:
        raise HTTPException(
            status_code=404,
            detail={"code": "SESSION_NOT_FOUND", "message": "세션을 찾을 수 없습니다."},
        )
    if session.status != "RECORDING":
        raise HTTPException(
            status_code=409,
            detail={
                "code": "SESSION_NOT_RECORDING",
                "message": f"세션 상태가 RECORDING이 아닙니다: {session.status}",
            },
        )

    # ------------------------------------------------------------------
    # 2. seq_no 중복 체크 (SDS-4.2, TC-API-005, ERR E003)
    if get_signal_by_seq(db, session_id, body.seq_no):
        _write_audit(
            db, current_user.sub, session_id,
            action="DUPLICATE_SEQ",
            task_name="receive_signal",
            content={"seq_no": body.seq_no},
        )
        log.warning("preictal", step="duplicate_seq", session_id=session_id, seq_no=body.seq_no)
        raise HTTPException(
            status_code=409,
            detail={"code": "E003", "message": "중복된 seq_no입니다.", "seq_no": body.seq_no},
        )

    # ------------------------------------------------------------------
    # 3. send_at 시간차 검증 (SDS-4.2, TC-API-006, ERR E004)
    recv_time = datetime.now(timezone.utc)
    time_diff = abs((recv_time - body.send_at).total_seconds())

    if time_diff >= _TIMING_THRESHOLD:
        # UNRELIABLE 신호는 현재 batch에 기록 (cascade 트리거)
        batch = get_active_batch(db, session_id) or create_batch(
            db, session_id, settings.WINDOW_HRV * settings.STRIDE_HRV
        )
        end_at = body.start_time + timedelta(seconds=body.duration)
        create_signal(
            db, batch.id, body.seq_no, body.duration,
            start_at=body.start_time, end_at=end_at,
            send_at=body.send_at, status="UNRELIABLE",
        )

        # cascade: WAITING/QUEUED/BUFFERED → DROPPED
        dropped_count = drop_active_signals(db, session_id)

        # Redis flush: buf / signals / features
        r = get_redis()
        r.delete(
            f"buf:{session_id}",
            f"signals:{session_id}",
            f"features:{session_id}",
        )

        # 분석 윈도우 리셋: 다음 정상 신호가 깨끗한 batch에서 시작하도록 새 batch 생성
        create_batch(db, session_id, settings.WINDOW_HRV * settings.STRIDE_HRV)

        _write_audit(
            db, current_user.sub, session_id,
            action="TIME_DIFF",
            task_name="receive_signal",
            content={
                "seq_no": body.seq_no,
                "time_diff_sec": round(time_diff, 3),
                "dropped_count": dropped_count,
            },
        )
        log.warning(
            "preictal", step="unreliable_time_diff",
            session_id=session_id, seq_no=body.seq_no,
            time_diff=round(time_diff, 3), dropped=dropped_count,
        )
        raise HTTPException(
            status_code=400,
            detail={
                "code": "E004",
                "status": "UNRELIABLE",
                "message": "전송-수신 시간 차이가 허용치를 초과했습니다. 클라이언트 시간 보정이 필요합니다.",
                "time_diff_sec": round(time_diff, 3),
            },
        )

    # ------------------------------------------------------------------
    # 4. 정상 신호: DB 저장 (WAITING) + Redis_buffers 적재
    batch = get_active_batch(db, session_id) or create_batch(
        db, session_id, settings.WINDOW_HRV * settings.STRIDE_HRV
    )
    end_at = body.start_time + timedelta(seconds=body.duration)
    signal = create_signal(
        db, batch.id, body.seq_no, body.duration,
        start_at=body.start_time, end_at=end_at,
        send_at=body.send_at,
    )

    r = get_redis()
    buf_key = f"buf:{session_id}"
    r.zadd(buf_key, {
        json.dumps({"signal_id": signal.id, "seq_no": body.seq_no}).encode(): body.seq_no
    })

    log.info(
        "preictal", step="signal_received",
        session_id=session_id, seq_no=body.seq_no, signal_id=signal.id,
    )
    return SegmentResponse(
        session_id=session_id,
        seq_no=body.seq_no,
        status="WAITING",
        message="신호가 정상적으로 수신되었습니다.",
    )
