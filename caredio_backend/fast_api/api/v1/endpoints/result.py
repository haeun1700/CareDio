# fast_api/api/v1/endpoints/result.py

import asyncio
import json
import uuid
from datetime import datetime, timezone

import structlog
from fastapi import APIRouter, Depends, HTTPException, WebSocket, WebSocketDisconnect
from sqlalchemy.orm import Session

from fast_api.api.dependencies import get_current_user, require_role
from packages.core.audit_log import insert_audit_log
from packages.core.auth_user import AuthUser
from packages.core.log_helper import access_log, get_today_log_filename
from packages.core.datetime_utils import utc_isoformat
from packages.core.redis_client import get_redis
from packages.core.realtime_events import build_active_session_payload, get_patient_channel
from packages.db.session import get_db
from packages.db.models.recording import RecordSession, Signal, Batch, Preprocessing
from packages.db.models.analysis import Feature, PredictResult
from packages.db.models.user import Doctor, Patient
from packages.db.crud.caredio import get_active_session_by_patient

log = structlog.get_logger("result")
router = APIRouter()


# ── 목록 조회 ──────────────────────────────────────────────────────
@router.get("")
@access_log(task_name="result.list")
def get_result_list(
    patient_id: int,
    current_user: AuthUser = Depends(require_role("doctor")),
    db: Session = Depends(get_db),
):
    """
    의료진이 특정 환자의 완료된 Recording 목록 조회
    
    - doctor role만 접근 가능
    - 완료된 세션만 반환 (COMPLETED, COMPLETED_WITH_GAP, TERMINATED_BY_TIMEOUT)
   
    # 의료진이 담당 환자인지 확인
    """
    doctor = db.query(Doctor).filter(
        Doctor.keycloak_id == current_user.sub
    ).first()

    if not doctor:
        log.warning("validation_failed", reason="DOCTOR_NOT_FOUND", keycloak_id=current_user.sub)
        raise HTTPException(status_code=404, detail="Doctor not found")

    patient = db.query(Patient).filter(
        Patient.id == patient_id,
        Patient.doctor_id == doctor.id,
    ).first()

    if not patient:
        log.warning("validation_failed", reason="PATIENT_ACCESS_DENIED", patient_id=patient_id, doctor_id=doctor.id)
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
                    "start_at": utc_isoformat(s.start_at),
                    "end_at": utc_isoformat(s.end_at),
                    "status": s.status,
                    "created_at": utc_isoformat(s.created_at),
                }
                for s in sessions
            ]
        }
    }


# ── 상세 결과 조회 ─────────────────────────────────────────────────
@router.get("/{session_id}")
@access_log(task_name="result.detail")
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
        log.warning("validation_failed", reason="SESSION_NOT_FOUND", session_id=session_id)
        raise HTTPException(status_code=404, detail="Recording not found")


    # 의료진 권한 확인
    doctor = db.query(Doctor).filter(
        Doctor.keycloak_id == current_user.sub
    ).first()

    if not doctor:
        log.warning("validation_failed", reason="DOCTOR_NOT_FOUND", keycloak_id=current_user.sub, session_id=session_id)
        raise HTTPException(status_code=404, detail="Doctor not found")


    patient = db.query(Patient).filter(
        Patient.id == session.patient_id,
        Patient.doctor_id == doctor.id,
    ).first()

    if not patient:
        log.warning("validation_failed", reason="PATIENT_ACCESS_DENIED", session_id=session_id, doctor_id=doctor.id)
        raise HTTPException(
            status_code=403,
            detail="해당 Recording에 대한 접근 권한이 없습니다"
        )
  

    # RECORDING 중인 세션은 조회 불가
    if session.status == "RECORDING":
        log.warning("validation_failed", reason="SESSION_STILL_RECORDING", status=session.status, session_id=session_id)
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
    signals = db.query(Signal).filter(
        Signal.session_id == session_id
    ).order_by(Signal.seq_no).all()

    return {
        "status": "success",
        "data": {
            "session_id": session.id,
            "patient_id": session.patient_id,
            "start_at": utc_isoformat(session.start_at),
            "end_at": utc_isoformat(session.end_at),
            "status": session.status,

            # HRV feature 시계열 (CSV와 동일한 컬럼)
            "features": [
                {
                    "measured_at": utc_isoformat(prep.measured_at),
                    **feat.features,  # HR, SDNN, RMSSD, LF, HF 등
                }
                for feat, prep in features
            ],

            # 예측 score 시계열
            "predicts": [
                {
                    "measured_at": utc_isoformat(p.measured_at),
                    "score": p.score,
                    "status": p.status,
                }
                for p in predicts
            ],

            # 신호 상태 구간 (색깔 표시용)
            "signal_segments": [
                {
                    "seq_no": s.seq_no,
                    "start_at": utc_isoformat(s.start_at),
                    "end_at": utc_isoformat(s.end_at),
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

    # WebSocket은 연결 1회 = 1 audit row. 이후 메시지는 별도 기록 안 함.
    # 현재 WS 인증 미적용 → keycloak_id는 None → audit_log.py가 ANONYMOUS로 채움.
    now = datetime.now(timezone.utc)
    insert_audit_log(
        keycloak_id=None,
        task_id=str(uuid.uuid4()),
        task_name="ws.realtime_session",
        action="ws.connect.success",
        content={
            "session_id": session_id,
            "path": f"/ws/sessions/{session_id}",
            "client_host": websocket.client.host if websocket.client else None,
        },
        access_log_path=get_today_log_filename(),
        created_at=now,
        completed_at=now,
        session_id=session_id,
        service_name="fastapi-server",
    )
    log.info("ws_connected", session_id=session_id)

    await websocket.send_text(f"{session_id}번 세션이 연결되었습니다")

    redis = get_redis()
    pubsub = redis.pubsub()
    channel = f"session:{session_id}"
    pubsub.subscribe(channel)

    try:
        while True:
            # Redis 메시지가 도착할 때까지 블로킹 대기해 불필요한 polling CPU 사용을 줄인다.
            message = await asyncio.to_thread(
                pubsub.get_message,
                ignore_subscribe_messages=True,
                timeout=30.0,
            )

            if message and message.get("data"):
                data = message["data"]
                if isinstance(data, bytes):
                    data = data.decode()
                await websocket.send_text(data)

    except WebSocketDisconnect:
        log.info("ws_disconnected", session_id=session_id)
    except Exception as ex:
        log.warning("ws_error", session_id=session_id, error=str(ex))
    finally:
        pubsub.unsubscribe(channel)
        pubsub.close()


@router.websocket("/ws/patients/{patient_id}")
async def realtime_patient(
    websocket: WebSocket,
    patient_id: int,
    db: Session = Depends(get_db),
):
    """
    환자 단위 상태 스트리밍

    - active session 변경
    - 새 세션 시작/종료/timeout 감지
    """
    await websocket.accept()

    patient = db.query(Patient).filter(Patient.id == patient_id).first()
    if not patient:
        await websocket.send_text(
            json.dumps(
                {
                    "status": "error",
                    "event_type": "PATIENT_NOT_FOUND",
                    "data": {"patient_id": patient_id},
                }
            )
        )
        await websocket.close(code=1008)
        return

    now = datetime.now(timezone.utc)
    insert_audit_log(
        keycloak_id=None,
        task_id=str(uuid.uuid4()),
        task_name="ws.realtime_patient",
        action="ws.connect.success",
        content={
            "patient_id": patient_id,
            "path": f"/ws/patients/{patient_id}",
            "client_host": websocket.client.host if websocket.client else None,
        },
        access_log_path=get_today_log_filename(),
        created_at=now,
        completed_at=now,
        service_name="fastapi-server",
    )
    log.info("ws_patient_connected", patient_id=patient_id)

    snapshot = {
        "status": "success",
        "event_type": "PATIENT_SNAPSHOT",
        "data": {
            "patient_id": patient_id,
            "active_session": get_active_session_by_patient(db, patient_id),
            "occurred_at": now.isoformat(),
        },
    }
    await websocket.send_text(json.dumps(snapshot))

    redis = get_redis()
    pubsub = redis.pubsub()
    channel = get_patient_channel(patient_id)
    pubsub.subscribe(channel)

    try:
        while True:
            # Redis 메시지가 도착할 때까지 블로킹 대기해 불필요한 polling CPU 사용을 줄인다.
            message = await asyncio.to_thread(
                pubsub.get_message,
                ignore_subscribe_messages=True,
                timeout=30.0,
            )

            if message and message.get("data"):
                data = message["data"]
                if isinstance(data, bytes):
                    data = data.decode()
                await websocket.send_text(data)

    except WebSocketDisconnect:
        log.info("ws_patient_disconnected", patient_id=patient_id)
    except Exception as ex:
        log.warning("ws_patient_error", patient_id=patient_id, error=str(ex))
    finally:
        pubsub.unsubscribe(channel)
        pubsub.close()