# fast_api/api/v1/endpoints/result.py

import asyncio
import json
import uuid
from datetime import datetime, timezone

import structlog
from fastapi import APIRouter, Depends, HTTPException, WebSocket, WebSocketDisconnect
from sqlalchemy.orm import Session

from fast_api.api.dependencies import require_role
from packages.core.audit.audit_log import insert_audit_log
from packages.core.audit.constants import AuditAction, AuditMessage, AuditResult
from packages.core.auth_user import AuthUser
from packages.core.audit.log_helper import access_log, access_step, get_today_log_filename
from packages.core.datetime_utils import utc_isoformat
from packages.core.redis_client import get_redis
from packages.core.realtime_events import get_patient_channel, build_active_session_payload
from packages.db.session import get_db
from packages.db.models.recording import RecordSession, Signal, Batch, Preprocessing
from packages.db.models.analysis import Feature, PredictResult
from packages.db.models.user import Doctor, Patient

log = structlog.get_logger("result")
router = APIRouter()


def _build_session_result_data(
    db: Session,
    session: RecordSession,
) -> dict:
    features = db.query(Feature, Preprocessing).join(
        Preprocessing, Feature.id == Preprocessing.id
    ).join(
        Batch, Preprocessing.id == Batch.id
    ).filter(
        Batch.session_id == session.id,
    ).order_by(Preprocessing.measured_at).all()

    predicts = db.query(PredictResult).filter(
        PredictResult.session_id == session.id,
    ).order_by(PredictResult.measured_at).all()

    signals = db.query(Signal).filter(
        Signal.session_id == session.id
    ).order_by(Signal.seq_no).all()

    preprocessings = db.query(Preprocessing, Batch).join(
        Batch, Preprocessing.id == Batch.id
    ).filter(
        Batch.session_id == session.id,
    ).order_by(Preprocessing.measured_at, Preprocessing.created_at).all()

    return {
        "session_id": session.id,
        "patient_id": session.patient_id,
        "start_at": utc_isoformat(session.start_at),
        "end_at": utc_isoformat(session.end_at),
        "status": session.status,
        "features": [
            {
                "measured_at": utc_isoformat(prep.measured_at),
                **feat.features,
            }
            for feat, prep in features
        ],
        "predicts": [
            {
                "measured_at": utc_isoformat(p.measured_at),
                "score": p.score,
                "status": p.status,
            }
            for p in predicts
        ],
        "signal_segments": [
            {
                "seq_no": s.seq_no,
                "start_at": utc_isoformat(s.start_at),
                "end_at": utc_isoformat(s.end_at),
                "status": s.status,
            }
            for s in signals
        ],
        "preprocessings": [
            {
                "batch_id": batch.id,
                "measured_at": utc_isoformat(prep.measured_at),
                "status": prep.status,
                "file_path": prep.file_path,
                "hash": prep.hash,
            }
            for prep, batch in preprocessings
        ],
    }

# 가장 마지막 세션의 정보만 WS으로 보내기 위한 함수
def _get_latest_session(db: Session, patient_id: int) -> RecordSession | None:
    return db.query(RecordSession).filter(
        RecordSession.patient_id == patient_id,
    ).order_by(
        RecordSession.id.desc(),
    ).first()


def _build_patient_session_snapshot_data(db: Session, patient_id: int) -> dict:
    latest_session = _get_latest_session(db, patient_id)

    latest_payload = None
    if latest_session:
        latest_payload = {
            "session_id": latest_session.id,
            "status": latest_session.status,
            "start_at": utc_isoformat(latest_session.start_at),
            "end_at": utc_isoformat(latest_session.end_at),
            "created_at": utc_isoformat(latest_session.created_at),
        }

    return {
        "patient_id": patient_id,
        "active_session": build_active_session_payload(db, patient_id),
        "latest_session": latest_payload,
    }


# ── 목록 조회 ──────────────────────────────────────────────────────
@router.get("")
@access_log(task_name="result.list", action=AuditAction.RESULT_LIST)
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
    doctor = db.query(Doctor).filter(
        Doctor.keycloak_id == current_user.sub
    ).first()

    if not doctor:
        access_step(
            AuditMessage.API_RESULT_LIST,
            step="validation_failed",
            action=AuditAction.RESULT_LIST,
            task_name="result.list",
            reason="doctor_not_found",
            keycloak_id=current_user.sub,
        )
        raise HTTPException(status_code=404, detail="Doctor not found")

    patient = db.query(Patient).filter(
        Patient.id == patient_id,
        Patient.doctor_id == doctor.id,
    ).first()

    if not patient:
        access_step(
            AuditMessage.API_RESULT_LIST,
            step="validation_failed",
            action=AuditAction.RESULT_LIST,
            task_name="result.list",
            reason="patient_access_denied",
            patient_id=patient_id,
            doctor_id=doctor.id,
        )
        raise HTTPException(
            status_code=403,
            detail="해당 환자에 대한 접근 권한이 없습니다",
        )

    sessions = db.query(RecordSession).filter(
        RecordSession.patient_id == patient_id,
        RecordSession.status.in_([
            "COMPLETED",
            "COMPLETED_WITH_GAP",
            "COMPLETED_WITH_TIMEOUT",
            "TERMINATED_BY_TIMEOUT",
        ])
    ).order_by(RecordSession.created_at.desc()).all()

    access_step(
        AuditMessage.API_RESULT_LIST,
        step="result_list_success",
        action=AuditAction.RESULT_LIST,
        task_name="result.list",
        patient_id=patient_id,
        doctor_id=doctor.id,
        recording_count=len(sessions),
    )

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
        },
    }


# ── 상세 결과 조회 ─────────────────────────────────────────────────
@router.get("/{session_id}")
@access_log(task_name="result.detail", action=AuditAction.RESULT_DETAIL)
def get_result_detail(
    session_id: int,
    current_user: AuthUser = Depends(require_role("doctor")),
    db: Session = Depends(get_db),
):
    """
    특정 Recording의 상세 분석 결과 조회

    반환:
      - feature 시계열
      - predict score 시계열
      - signal 상태 구간
    """
    session = db.query(RecordSession).filter(
        RecordSession.id == session_id
    ).first()

    if not session:
        access_step(
            AuditMessage.API_RESULT_DETAIL,
            step="validation_failed",
            action=AuditAction.RESULT_DETAIL,
            task_name="result.detail",
            reason="session_not_found",
            session_id=session_id,
        )
        raise HTTPException(status_code=404, detail="Recording not found")

    doctor = db.query(Doctor).filter(
        Doctor.keycloak_id == current_user.sub
    ).first()

    if not doctor:
        access_step(
            AuditMessage.API_RESULT_DETAIL,
            step="validation_failed",
            action=AuditAction.RESULT_DETAIL,
            task_name="result.detail",
            reason="doctor_not_found",
            keycloak_id=current_user.sub,
            session_id=session_id,
        )
        raise HTTPException(status_code=404, detail="Doctor not found")

    patient = db.query(Patient).filter(
        Patient.id == session.patient_id,
        Patient.doctor_id == doctor.id,
    ).first()

    if not patient:
        access_step(
            AuditMessage.API_RESULT_DETAIL,
            step="validation_failed",
            action=AuditAction.RESULT_DETAIL,
            task_name="result.detail",
            reason="patient_access_denied",
            session_id=session_id,
            patient_id=session.patient_id,
            doctor_id=doctor.id,
        )
        raise HTTPException(
            status_code=403,
            detail="해당 Recording에 대한 접근 권한이 없습니다",
        )

    if session.status == "RECORDING":
        access_step(
            AuditMessage.API_RESULT_DETAIL,
            step="validation_failed",
            action=AuditAction.RESULT_DETAIL,
            task_name="result.detail",
            reason="session_still_recording",
            session_id=session_id,
            patient_id=session.patient_id,
            session_status=session.status,
        )
        raise HTTPException(
            status_code=409,
            detail="Recording이 아직 진행 중입니다",
        )

    data = _build_session_result_data(db, session)

    access_step(
        AuditMessage.API_RESULT_DETAIL,
        step="result_detail_success",
        action=AuditAction.RESULT_DETAIL,
        task_name="result.detail",
        session_id=session_id,
        patient_id=session.patient_id,
        session_status=session.status,
        feature_count=len(data["features"]),
        predict_count=len(data["predicts"]),
        signal_count=len(data["signal_segments"]),
    )

    return {
        "status": "success",
        "data": data,
    }


# ── 실시간 WebSocket ───────────────────────────────────────────────
@router.websocket("/ws/sessions/{session_id}")
async def realtime_session(
    websocket: WebSocket,
    session_id: int,
    db: Session = Depends(get_db),
):
    """
    실시간 분석 결과 스트리밍

    Celery가 분석 완료 시 Redis PUBLISH
    WebSocket이 SUBSCRIBE해서 클라이언트에 push
    """
    await websocket.accept()

    now = datetime.now(timezone.utc)
    task_id = str(uuid.uuid4())
    path = f"/ws/sessions/{session_id}"
    client_host = websocket.client.host if websocket.client else None

    insert_audit_log(
        keycloak_id=None,
        task_id=task_id,
        request_id=None,
        session_id=session_id,
        task_name="ws.realtime_session",
        service_name="fastapi-server",
        result=AuditResult.SUCCESS,
        content={
            "method": "WS",
            "path": path,
            "input": {
                "session_id": session_id,
                "client_host": client_host,
            },
            "output": {
                "connected": True,
            },
            "exception": None,
            "http_status": None,
            "elapsed_ms": 0,
        },
        access_log_path=get_today_log_filename(),
        created_at=now,
        completed_at=now,
    )

    access_step(
        "ws_connected",
        step="ws_session_connected",
        action=AuditAction.WS_SESSION_CONNECT,
        task_name="ws.realtime_session",
        task_id=task_id,
        session_id=session_id,
        client_host=client_host,
    )

    session = db.query(RecordSession).filter(RecordSession.id == session_id).first()
    if session:
        # Keep the original connection message for backward compatibility.
        await websocket.send_text(f"{session_id}번 세션이 연결되었습니다")

        snapshot_message = {
            "status": "success",
            "event_type": "SESSION_SNAPSHOT",
            "data": {
                **_build_session_result_data(db, session),
                "occurred_at": now.isoformat(),
            },
        }
        await websocket.send_text(json.dumps(snapshot_message))
    else:
        await websocket.send_text(
            json.dumps(
                {
                    "status": "error",
                    "event_type": "SESSION_NOT_FOUND",
                    "data": {"session_id": session_id},
                }
            )
        )
        await websocket.close(code=1008)
        return

    redis = get_redis()
    pubsub = redis.pubsub()
    channel = f"session:{session_id}"
    pubsub.subscribe(channel)

    try:
        while True:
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
        elapsed_s = round((datetime.now(timezone.utc) - now).total_seconds(), 2)
        access_step(
            "ws_disconnected",
            step="ws_session_disconnected",
            action=AuditAction.WS_SESSION_CONNECT,
            task_name="ws.realtime_session",
            level="warning",
            task_id=task_id,
            session_id=session_id,
            client_host=client_host,
            connected_duration_s=elapsed_s,
        )

    except Exception as ex:
        elapsed_s = round((datetime.now(timezone.utc) - now).total_seconds(), 2)
        access_step(
            "ws_error",
            step="ws_session_error",
            action=AuditAction.WS_SESSION_CONNECT,
            task_name="ws.realtime_session",
            level="error",
            task_id=task_id,
            session_id=session_id,
            client_host=client_host,
            connected_duration_s=elapsed_s,
            error_type=ex.__class__.__name__,
            error_message=str(ex),
        )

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

    task_id = str(uuid.uuid4())
    now = datetime.now(timezone.utc)
    path = f"/ws/patients/{patient_id}"
    client_host = websocket.client.host if websocket.client else None

    patient = db.query(Patient).filter(Patient.id == patient_id).first()
    if not patient:
        insert_audit_log(
            keycloak_id=None,
            task_id=task_id,
            request_id=None,
            session_id=None,
            task_name="ws.realtime_patient",
            service_name="fastapi-server",
            result=AuditResult.FAILED,
            content={
                "method": "WS",
                "path": path,
                "input": {
                    "patient_id": patient_id,
                    "client_host": client_host,
                },
                "output": None,
                "exception": {
                    "type": "WebSocketValidationError",
                    "reason": "patient_not_found",
                    "message": "Patient not found",
                },
                "http_status": None,
                "elapsed_ms": 0,
            },
            access_log_path=get_today_log_filename(),
            created_at=now,
            completed_at=datetime.now(timezone.utc),
        )

        access_step(
            "ws_patient_error",
            step="validation_failed",
            action=AuditAction.WS_PATIENT_CONNECT,
            task_name="ws.realtime_patient",
            task_id=task_id,
            patient_id=patient_id,
            reason="patient_not_found",
            client_host=client_host,
        )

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

    insert_audit_log(
        keycloak_id=None,
        task_id=task_id,
        request_id=None,
        session_id=None,
        task_name="ws.realtime_patient",
        service_name="fastapi-server",
        result=AuditResult.SUCCESS,
        content={
            "method": "WS",
            "path": path,
            "input": {
                "patient_id": patient_id,
                "client_host": client_host,
            },
            "output": {
                "connected": True,
            },
            "exception": None,
            "http_status": None,
            "elapsed_ms": 0,
        },
        access_log_path=get_today_log_filename(),
        created_at=now,
        completed_at=now,
    )

    access_step(
        "ws_patient_connected",
        step="ws_patient_connected",
        action=AuditAction.WS_PATIENT_CONNECT,
        task_name="ws.realtime_patient",
        task_id=task_id,
        patient_id=patient_id,
        client_host=client_host,
    )

    snapshot = {
        "status": "success",
        "event_type": "PATIENT_SNAPSHOT",
        "data": {
            **_build_patient_session_snapshot_data(db, patient_id),
            "occurred_at": now.isoformat(),
        },
    }
    await websocket.send_text(json.dumps(snapshot))

    redis = get_redis()
    pubsub = redis.pubsub()
    channel = get_patient_channel(patient_id)
    pubsub.subscribe(channel)

    # ACTIVE_SESSION_CHANGED는 publish_active_session_changed에서 session_id 없이 발행되므로
    # source_session_id 검증 로직과 충돌함 → 집합에서 제외.
    # 상태 변경 원인은 아래 각 이벤트로 충분히 커버된다.
    session_state_events = {
        "SESSION_STARTED",
        "SESSION_TIMEOUT",
        "SESSION_TIMEOUT_PROCESSING",
        "SESSION_FINISHING",
        "SESSION_COMPLETED",
        "SESSION_TERMINATED_BY_TIMEOUT",
    }

    # WS 연결 시점의 최신 세션 ID를 캐싱.
    # DB 조회를 루프 밖에서 1회만 수행하고, 세션 시작 이벤트 수신 시 갱신한다.
    cached_latest_session = _get_latest_session(db, patient_id)
    latest_session_id: int | None = cached_latest_session.id if cached_latest_session else None

    try:
        while True:
            message = await asyncio.to_thread(
                pubsub.get_message,
                ignore_subscribe_messages=True,
                timeout=30.0,
            )

            if message and message.get("data"):
                data = message["data"]
                if isinstance(data, bytes):
                    data = data.decode()

                try:
                    payload = json.loads(data)
                except (TypeError, json.JSONDecodeError):
                    continue

                event_type = payload.get("event_type")
                if event_type in session_state_events:
                    payload_data = payload.get("data") or {}
                    source_session_id = payload_data.get("session_id")

                    # source_session_id 없는 이벤트는 세션 특정 불가 → 명시적으로 드롭
                    if source_session_id is None:
                        log.debug(
                            "ws_patient_drop_no_session_id",
                            event_type=event_type,
                            patient_id=patient_id,
                        )
                        continue

                    try:
                        source_session_id = int(source_session_id)
                    except (TypeError, ValueError):
                        continue

                    # SESSION_STARTED는 새 세션이므로 캐시를 갱신하여 이후 기준으로 삼는다
                    if event_type == "SESSION_STARTED":
                        latest_session_id = source_session_id

                    # 캐싱된 최신 세션 ID와 다르면 구세션 이벤트 → 드롭
                    if latest_session_id is not None and source_session_id != latest_session_id:
                        log.debug(
                            "ws_patient_drop_old_session_event",
                            event_type=event_type,
                            source_session_id=source_session_id,
                            latest_session_id=latest_session_id,
                            patient_id=patient_id,
                        )
                        continue

                    normalized = {
                        "status": "success",
                        "event_type": "ACTIVE_SESSION_CHANGED",
                        "data": {
                            **_build_patient_session_snapshot_data(db, patient_id),
                            "original_event_type": event_type,
                            "reason": payload_data.get("reason") or event_type,
                            "occurred_at": datetime.now(timezone.utc).isoformat(),
                        },
                    }
                    await websocket.send_text(json.dumps(normalized))

    except WebSocketDisconnect:
        access_step(
            "ws_patient_disconnected",
            step="ws_patient_disconnected",
            action=AuditAction.WS_PATIENT_CONNECT,
            task_name="ws.realtime_patient",
            task_id=task_id,
            patient_id=patient_id,
        )

    except Exception as ex:
        access_step(
            "ws_patient_error",
            step="ws_patient_error",
            action=AuditAction.WS_PATIENT_CONNECT,
            task_name="ws.realtime_patient",
            task_id=task_id,
            patient_id=patient_id,
            error_type=ex.__class__.__name__,
            error_message=str(ex),
        )

    finally:
        pubsub.unsubscribe(channel)
        pubsub.close()
        
