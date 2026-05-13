# fast_api/api/v1/endpoints/alert.py

import asyncio
import json
from datetime import datetime, timezone

import structlog
from fastapi import APIRouter, Depends, HTTPException, Query, WebSocket, WebSocketDisconnect
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from fast_api.api.dependencies import require_role
from packages.core.auth_user import AuthUser
from packages.core.datetime_utils import utc_isoformat
from packages.core.realtime_events import publish_doctor_event, get_doctor_channel
from packages.core.redis_client import get_redis
from packages.db.session import get_db
from packages.db.models.user import Doctor, Patient
from packages.db.crud.caredio import get_alerts_by_doctor, mark_alert_read, create_alert, get_active_sessions_by_doctor

log = structlog.get_logger("alert")

router = APIRouter()


def _get_doctor(db: Session, current_user: AuthUser) -> Doctor:
    doctor = db.query(Doctor).filter(Doctor.keycloak_id == current_user.sub).first()
    if not doctor:
        raise HTTPException(status_code=404, detail="Doctor not found")
    return doctor


def _alert_dict(alert) -> dict:
    return {
        "alert_id": alert.id,
        "alert_type": alert.alert_type,
        "alert_level": alert.alert_level,
        "title": alert.title,
        "message": alert.message,
        "status": alert.status,
        "patient_id": alert.patient_id,
        "triggered_at": utc_isoformat(alert.triggered_at),
        "read_at": utc_isoformat(alert.read_at),
    }


@router.get("")
def list_alerts(
    status: str | None = Query(None, description="CREATED | READ (없으면 전체)"),
    current_user: AuthUser = Depends(require_role("doctor")),
    db: Session = Depends(get_db),
):
    """
    의사 본인의 알림 목록 조회.
    status=CREATED 로 필터하면 읽지 않은 알림만 반환.
    """
    doctor = _get_doctor(db, current_user)
    alerts = get_alerts_by_doctor(db, doctor.id, status=status)
    return {
        "status": "success",
        "data": {"alerts": [_alert_dict(a) for a in alerts]},
    }


class _TestAlertBody(BaseModel):
    patient_id: int
    score: float = Field(..., ge=0.0, le=1.0, description="예측 score (0.5 이상이어야 알림 발생)")


@router.post("/test")
def test_alert(
    body: _TestAlertBody,
    current_user: AuthUser = Depends(require_role("doctor")),
    db: Session = Depends(get_db),
):
    """테스트용: score를 직접 지정해 alert DB INSERT + WS push까지 전체 흐름 확인."""
    doctor = _get_doctor(db, current_user)

    patient = db.query(Patient).filter(Patient.id == body.patient_id, Patient.doctor_id == doctor.id).first()
    if not patient:
        raise HTTPException(status_code=404, detail="Patient not found")

    level = "CRITICAL" if body.score >= 0.8 else "WARNING"
    alert = create_alert(db, doctor.id, patient.id, body.score, level=level)
    publish_doctor_event(
        doctor_id=doctor.id,
        event_type="ALERT_CREATED",
        data={
            "alert_id": alert.id,
            "alert_level": level,
            "title": alert.title,
            "message": alert.message,
            "patient_id": patient.id,
            "session_id": None,
            "score": body.score,
        },
    )
    return {"status": "success", "message": "테스트 알림 발송 완료", "data": _alert_dict(alert)}


@router.websocket("/ws/doctors/{doctor_id}")
async def realtime_doctor(
    websocket: WebSocket,
    doctor_id: int,
    db: Session = Depends(get_db),
):
    """의사 단위 실시간 알림 스트리밍. 연결 시 활성 세션 snapshot 전송 후 ALERT_CREATED 수신."""
    await websocket.accept()

    now = datetime.now(timezone.utc)
    client_host = websocket.client.host if websocket.client else None

    doctor = db.query(Doctor).filter(Doctor.id == doctor_id).first()
    if not doctor:
        await websocket.send_text(json.dumps({
            "status": "error",
            "event_type": "DOCTOR_NOT_FOUND",
            "data": {"doctor_id": doctor_id},
        }))
        await websocket.close(code=1008)
        return

    active_sessions = get_active_sessions_by_doctor(db, doctor_id)
    await websocket.send_text(json.dumps({
        "status": "success",
        "event_type": "DOCTOR_SNAPSHOT",
        "data": {
            "doctor_id": doctor_id,
            "active_sessions": [
                {
                    "session_id": s.id,
                    "patient_id": s.patient_id,
                    "status": s.status,
                    "start_at": utc_isoformat(s.start_at),
                }
                for s in active_sessions
            ],
            "occurred_at": now.isoformat(),
        },
    }))

    redis = get_redis()
    pubsub = redis.pubsub()
    pubsub.subscribe(get_doctor_channel(doctor_id))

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
        log.debug("ws_doctor_disconnected", doctor_id=doctor_id, client_host=client_host)

    except Exception as ex:
        log.error("ws_doctor_error", doctor_id=doctor_id, error_type=ex.__class__.__name__, error_message=str(ex))

    finally:
        pubsub.unsubscribe(get_doctor_channel(doctor_id))
        pubsub.close()


@router.patch("/{alert_id}/read")
def read_alert(
    alert_id: int,
    current_user: AuthUser = Depends(require_role("doctor")),
    db: Session = Depends(get_db),
):
    """알림 읽음 처리."""
    doctor = _get_doctor(db, current_user)
    alert = mark_alert_read(db, alert_id, doctor.id)
    if not alert:
        raise HTTPException(status_code=404, detail="Alert not found")
    return {
        "status": "success",
        "data": _alert_dict(alert),
    }
