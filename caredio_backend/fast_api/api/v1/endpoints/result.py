# fast_api/api/v1/endpoints/result.py

import asyncio
import json
from fastapi import APIRouter, Depends, HTTPException, WebSocket, WebSocketDisconnect
from sqlalchemy.orm import Session

from fast_api.api.dependencies import get_current_user, require_role
from packages.core.auth_user import AuthUser
from packages.core.log_helper import access_log
from packages.core.redis_client import get_redis
from packages.db.session import get_db
from packages.db.models.recording import RecordSession, Signal, Batch, Preprocessing
from packages.db.models.analysis import Feature, PredictResult
from packages.db.models.user import Doctor, Patient

router = APIRouter()


# ── 목록 조회 ──────────────────────────────────────────────────────
@router.get("")
@access_log(
    action_success="result_list_success",
    action_failure="result_list_failed",
    task_name="result_list",
)
def get_result_list(
    patient_id: int,
    current_user: AuthUser = Depends(require_role("doctor")),
    db: Session = Depends(get_db),
):
    """
    의료진이 특정 환자의 완료된 Recording 목록 조회
    
    - doctor role만 접근 가능
    - 완료된 세션만 반환 (COMPLETED, COMPLETED_WITH_GAP, TERMINATED_BY_TIMEOUT)
    """
    # 의료진이 담당 환자인지 확인
    doctor = db.query(Doctor).filter(
        Doctor.keycloak_id == current_user.sub
    ).first()

    if not doctor:
        raise HTTPException(status_code=404, detail="Doctor not found")

    patient = db.query(Patient).filter(
        Patient.id == patient_id,
        Patient.doctor_id == doctor.id,
    ).first()

    if not patient:
        raise HTTPException(
            status_code=403,
            detail="해당 환자에 대한 접근 권한이 없습니다"
        )

    sessions = db.query(RecordSession).filter(
        RecordSession.patient_id == patient_id,
        RecordSession.status.in_([
            "COMPLETED",
            "COMPLETED_WITH_GAP",
            "TERMINATED_BY_TIMEOUT",
        ])
    ).order_by(RecordSession.created_at.desc()).all()

    return {
        "status": "success",
        "data": {
            "recordings": [
                {
                    "session_id": s.id,
                    "start_at": s.start_at,
                    "end_at": s.end_at,
                    "status": s.status,
                    "created_at": s.created_at,
                }
                for s in sessions
            ]
        }
    }


# ── 상세 결과 조회 ─────────────────────────────────────────────────
@router.get("/{session_id}")
@access_log(
    action_success="result_detail_success",
    action_failure="result_detail_failed",
    task_name="result_detail",
)
def get_result_detail(
    session_id: int,
    current_user: AuthUser = Depends(require_role("doctor")),
    db: Session = Depends(get_db),
):
    """
    특정 Recording의 상세 분석 결과 조회
    
    반환:
      - feature 시계열 (HRV 값들 - CSV 형태와 동일한 데이터)
      - predict score 시계열
      - signal 상태 구간 (POOR/UNRELIABLE/LOST/DROPPED/DELAYED)
    """
    # 세션 존재 확인
    session = db.query(RecordSession).filter(
        RecordSession.id == session_id
    ).first()

    if not session:
        raise HTTPException(status_code=404, detail="Recording not found")

    # 의료진 권한 확인
    doctor = db.query(Doctor).filter(
        Doctor.keycloak_id == current_user.sub
    ).first()

    if not doctor:
        raise HTTPException(status_code=404, detail="Doctor not found")

    patient = db.query(Patient).filter(
        Patient.id == session.patient_id,
        Patient.doctor_id == doctor.id,
    ).first()

    if not patient:
        raise HTTPException(
            status_code=403,
            detail="해당 Recording에 대한 접근 권한이 없습니다"
        )

    # RECORDING 중인 세션은 조회 불가
    if session.status == "RECORDING":
        raise HTTPException(
            status_code=409,
            detail="Recording이 아직 진행 중입니다"
        )

    # feature 조회 (HRV 값들)
    features = db.query(Feature, Preprocessing).join(
        Preprocessing, Feature.id == Preprocessing.id
    ).join(
        Batch, Preprocessing.id == Batch.id
    ).filter(
        Batch.session_id == session_id,
    ).order_by(Preprocessing.measured_at).all()

    # predict 조회
    predicts = db.query(PredictResult).filter(
        PredictResult.session_id == session_id,
    ).order_by(PredictResult.measured_at).all()

    # signal 상태 구간 조회
    signals = db.query(Signal).join(
        Batch, Signal.batch_id == Batch.id
    ).filter(
        Batch.session_id == session_id,
    ).order_by(Signal.seq_no).all()

    return {
        "status": "success",
        "data": {
            "session_id": session.id,
            "patient_id": session.patient_id,
            "start_at": session.start_at,
            "end_at": session.end_at,
            "status": session.status,

            # HRV feature 시계열 (CSV와 동일한 컬럼)
            "features": [
                {
                    "measured_at": prep.measured_at,
                    **feat.features,  # HR, SDNN, RMSSD, LF, HF 등
                }
                for feat, prep in features
            ],

            # 예측 score 시계열
            "predicts": [
                {
                    "measured_at": p.measured_at,
                    "score": p.score,
                    "status": p.status,
                }
                for p in predicts
            ],

            # 신호 상태 구간 (색깔 표시용)
            "signal_segments": [
                {
                    "seq_no": s.seq_no,
                    "start_at": s.start_at,
                    "end_at": s.end_at,
                    "status": s.status,  # POOR/UNRELIABLE/LOST/DROPPED/DELAYED/DONE
                }
                for s in signals
            ],
        }
    }


# ── 실시간 WebSocket ───────────────────────────────────────────────
@router.websocket("/ws/sessions/{session_id}")
async def realtime_session(
    websocket: WebSocket,
    session_id: int,
):
    """
    실시간 분석 결과 스트리밍
    
    Celery가 분석 완료 시 Redis PUBLISH
    WebSocket이 SUBSCRIBE해서 클라이언트에 push
    """
    await websocket.accept()

    redis = get_redis()
    pubsub = redis.pubsub()
    channel = f"session:{session_id}"
    pubsub.subscribe(channel)

    try:
        while True:
            message = pubsub.get_message(ignore_subscribe_messages=True)

            if message and message.get("data"):
                data = message["data"]
                if isinstance(data, bytes):
                    data = data.decode()
                await websocket.send_text(data)

            await asyncio.sleep(0.1)

    except WebSocketDisconnect:
        pubsub.unsubscribe(channel)
        pubsub.close()