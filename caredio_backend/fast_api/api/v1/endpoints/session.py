import hashlib
import io
import pickle
from packages.core.exceptions import HashMismatchError
from packages.core.integrity import compute_and_verify_on_upload
import structlog
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional
from packages.core.log_helper import access_log

import numpy as np
from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from sqlalchemy.orm import Session
from starlette import status

from packages.core.config import settings
from packages.core.redis_client import get_redis_buffer
from fast_api.celery_client import complete_session
from packages.db.session import get_db
from packages.db.crud.caredio import (
    create_session,
    get_session,
    update_session,
    create_batch,
    create_preprocessing,
    get_last_signal,
    create_signal,
)
from packages.schemas.session import (
    StartRecordRequest, StartRecordResponse,
    SendRecordResponse,
    FinishRecordRequest, FinishRecordResponse,
)

log = structlog.get_logger("session")
router = APIRouter()


# ──────────────────────────────────────────────────────────────
# POST /api/v1/session/start
# ──────────────────────────────────────────────────────────────

@router.post("/start", response_model=StartRecordResponse)
@access_log(
    action_success="SESSION_START_SUCCESS",
    action_failure="SESSION_START_FAILED",
    task_name="SESSION_START"
)
def start_record(body: StartRecordRequest, db: Session = Depends(get_db)):
    structlog.contextvars.bind_contextvars(patient_id=body.patient_id)

    session = None
    try:
        # 1. 세션 생성 (upload_type / batch_duration은 현재 고정값)
        session = create_session(db, patient_id=body.patient_id, fs=body.fs, upload_type="STREAM")

        # 2. 세션 디렉토리 경로 기록
        session_dir = Path(settings.ECG_MERGE_DIR) / str(session.id)
        update_session(db, session.id, file_path=str(session_dir))

        # 3. 첫 번째 batch + preprocessing 생성 (session과 원자적으로 묶임)
        batch = create_batch(db, session_id=session.id, batch_duration=300)
        create_preprocessing(db, batch_id=batch.id)

        log.info("session_started", session_id=session.id, patient_id=body.patient_id)

        return StartRecordResponse(
            session_id=session.id,
            status="RECORDING",
            message="Recording started.",
        )

    except HTTPException:
        raise
    except Exception as ex:
        # batch/preprocessing 생성 실패 시 orphan session 정리
        if session:
            update_session(db, session.id, status="FAILED")
        log.exception("system_error", task="SESSION_START", error=str(ex))
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail="Failed to start recording.")
    finally:
        structlog.contextvars.clear_contextvars()


# ──────────────────────────────────────────────────────────────
# POST /api/v1/session/send
# ──────────────────────────────────────────────────────────────

@router.post("/send", response_model=SendRecordResponse)
@access_log(
    action_success="SIGNAL_SEND_SUCCESS",
    action_failure="SIGNAL_SEND_FAILED",
    task_name="SIGNAL_SEND"
)
async def send_record(
    session_id: int = Form(...),
    seq_no: int = Form(...),
    start_at: datetime = Form(...),
    duration: int = Form(...),
    file: UploadFile = File(..., description="CSV 신호 파일"),
    hash: str = Form(..., description="SHA-256 무결성 해시"),
    db: Session = Depends(get_db),
):
    structlog.contextvars.bind_contextvars(session_id=session_id, seq_no=seq_no)

    signal_file: Path | None = None
    try:
        # 1. 세션 유효성 검사
        # RECORDING / TIMEOUT / TIMEOUT_PROCESSING / TERMINATED_BY_TIMEOUT(end_at 미설정)이면 신호 수신 허용
        # → 60초 무수신으로 마킹된 세션도 client가 밀린 신호를 보내올 수 있음
        session = get_session(db, session_id)
        if not session:
            log.warning("validation_failed", reason="SESSION_NOT_FOUND", session_id=session_id)
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Session not found.")
        if session.end_at is not None:
            log.warning("validation_failed", reason="SESSION_ALREADY_ENDED", session_id=session_id)
            raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Session is already ended.")
        if session.status not in ("RECORDING", "TERMINATED_BY_TIMEOUT"):
            log.warning("validation_failed", reason="INVALID_SESSION_STATUS", status=session.status, session_id=session_id)
            raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=f"Session is not accepting signals: {session.status}")

        # 2. seq_no 연속성 검증 + 60초 갭 검사
        last_signal = get_last_signal(db, session_id)

        # 진입 시점 status 스냅샷 — update_session 후 SQLAlchemy identity map에 의해
        # session.status 가 즉시 갱신되므로, 같은 요청 안에서 RECORDING→TIMEOUT→TIMEOUT_PROCESSING
        # 연쇄 전이가 발생하지 않도록 분기 기준은 entry_status로 고정한다.
        entry_status = session.status

        # 직전 send 후 60초 이상 경과 → RECORDING이었던 세션을 TIMEOUT으로 마킹 (요청은 정상 수신)
        if (
            entry_status == "RECORDING"
            and last_signal is not None
            and last_signal.send_at is not None
            and (datetime.now(timezone.utc) - last_signal.send_at).total_seconds() >= 60
        ):
            update_session(db, session_id, status="TIMEOUT")
            log.warning(
                "session_marked_timeout_on_send",
                session_id=session_id,
                gap_sec=int((datetime.now(timezone.utc) - last_signal.send_at).total_seconds()),
            )
        # 이미 TIMEOUT으로 마킹된 세션에 다음 신호가 들어옴 → TIMEOUT_PROCESSING 으로 전이
        elif entry_status == "TIMEOUT":
            update_session(db, session_id, status="TIMEOUT_PROCESSING")
            log.info("session_timeout_processing", session_id=session_id)

        if last_signal is not None:
            expected = last_signal.seq_no + 1
            if seq_no != expected:
                log.warning("validation_failed", reason="SEQ_NO_MISMATCH", expected=expected, got=seq_no, session_id=session_id)
                raise HTTPException(
                    status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                    detail=f"seq_no mismatch: expected {expected}, got {seq_no}",
                )
        elif seq_no != 0:
            log.warning("validation_failed", reason="FIRST_SEQ_NO_NOT_ZERO", got=seq_no, session_id=session_id)
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="First seq_no must be 0.",
            )

        # 3. CSV 파일 읽기 및 NFS 저장
        raw_bytes = await file.read()
        segment_dir = Path(settings.ECG_SEGMENT_DIR) / str(session_id)
        segment_dir.mkdir(parents=True, exist_ok=True)

        # 파일 시스템 레벨 seq_no 순서 검증: 이전 파일이 반드시 존재해야 함
        if seq_no > 0:
            prev_file = segment_dir / f"{seq_no - 1}.csv"
            if not prev_file.exists():
                log.warning("validation_failed", reason="PREVIOUS_FILE_MISSING", missing_seq_no=seq_no-1, session_id=session_id)
                raise HTTPException(
                    status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                    detail=f"Previous segment file (seq_no={seq_no - 1}) not found. Files must arrive in order.",
                )

        signal_file = segment_dir / f"{seq_no}.csv"
        signal_file.write_bytes(raw_bytes)

        # 4. 해시 계산 (클라이언트가 안 보내면 서버에서 생성)
        # computed_hash = hashlib.sha256(raw_bytes).hexdigest()
        # if hash and hash != computed_hash:
        #     signal_file.unlink(missing_ok=True)
        #     raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail="Hash mismatch.")
        # 4. ★ 해시 검증 (새 hash_util 사용) ★
        try:
            computed_hash = compute_and_verify_on_upload(
                raw_data=raw_bytes,
                expected_hash=hash,
                target_id=f"session_id={session_id}, seq_no={seq_no}",
            )
        except HashMismatchError:
            signal_file.unlink(missing_ok=True)
            log.warning("validation_failed", reason="HASH_MISMATCH", session_id=session_id, seq_no=seq_no)
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="Hash mismatch."
            )

        # 5. preprocessing 조회 후 signal DB 기록
        preprocessing = get_preprocessing_by_session(db, session_id)
        if not preprocessing:
            log.warning("validation_failed", reason="PREPROCESSING_NOT_FOUND", session_id=session_id)
            raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail="Preprocessing record not found.")

        end_at = datetime.fromtimestamp(
            start_at.timestamp() + duration, tz=timezone.utc
        )
        signal = create_signal(
            db,
            seq_no=seq_no,
            duration=duration,
            start_at=start_at,
            end_at=end_at,
            file_path=str(signal_file),
            hash_value=computed_hash,
            send_at=datetime.now(timezone.utc),
        )

        # 6. CSV → numpy array → Redis buffer push
        # shape 고정: (2500, n_channels) — 250Hz × 10초
        # 워커에서 np.frombuffer(data, dtype=np.float64).reshape(2500, -1) 로 복원
        arr = np.genfromtxt(io.BytesIO(raw_bytes), delimiter=",")
        entry = pickle.dumps({
            "signal_id": signal.id,
            "seq_no": seq_no,
            "data": arr.tobytes(),
            "start_at": start_at.isoformat(),
        })
        get_redis_buffer().rpush(f"buffers:{session_id}", entry)

        log.info("signal_received", session_id=session_id, seq_no=seq_no, signal_id=signal.id)

        return SendRecordResponse(
            session_id=session_id,
            seq_no=seq_no,
            signal_id=signal.id,
            status="RECEIVED",
            message="Signal received.",
        )

    except HTTPException:
        raise
    except Exception as ex:
        if signal_file and signal_file.exists():
            signal_file.unlink(missing_ok=True)
        log.exception("system_error", task="SIGNAL_SEND", error=str(ex))
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail="Failed to receive signal.")
    finally:
        structlog.contextvars.clear_contextvars()


# ──────────────────────────────────────────────────────────────
# POST /api/v1/session/finish
# ──────────────────────────────────────────────────────────────

@router.post("/finish", response_model=FinishRecordResponse)
@access_log(action_success="SESSION_FINISH_SUCCESS", action_failure="SESSION_FINISH_FAILED", task_name="SESSION_FINISH")
def finish_record(body: FinishRecordRequest, db: Session = Depends(get_db)):
    structlog.contextvars.bind_contextvars(session_id=body.session_id)

    try:
        # 1. 세션 유효성 검사
        session = get_session(db, body.session_id)
        if not session:
            log.warning("validation_failed", reason="SESSION_NOT_FOUND", session_id=body.session_id)
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Session not found.")
        if session.status != "RECORDING":
            log.warning("validation_failed", reason="INVALID_SESSION_STATUS", status=session.status, session_id=body.session_id)
            raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=f"Session is not in RECORDING state: {session.status}")

        # 2. 마지막 seq_no 검증
        last_signal = get_last_signal(db, body.session_id)
        if last_signal and last_signal.seq_no != body.final_seq_no:
            log.warning(
                "validation_failed",
                reason="FINAL_SEQ_NO_MISMATCH",
                expected=last_signal.seq_no,
                received=body.final_seq_no,
            )

        # 3. 세션 완료 처리 — TIMEOUT_PROCESSING에서 끝났다면 COMPLETED_WITH_TIMEOUT 으로 종료
        new_status = "COMPLETED_WITH_TIMEOUT" if session.status == "TIMEOUT_PROCESSING" else "COMPLETING"

        update_session(
            db,
            body.session_id,
            status=new_status,
            end_at=datetime.now(timezone.utc),
            final_seq_no=body.final_seq_no,
        )

        complete_session.delay(body.session_id)

        log.info("session_finishing", session_id=body.session_id, final_seq_no=body.final_seq_no, status=new_status)

        return FinishRecordResponse(
            session_id=body.session_id,
            final_seq_no=body.final_seq_no,
            status=new_status,
            message="Recording finishing.",
        )

    except HTTPException:
        raise
    except Exception as ex:
        log.exception("system_error", task="SESSION_FINISH", error=str(ex))
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail="Failed to finish recording.")
    finally:
        structlog.contextvars.clear_contextvars()
