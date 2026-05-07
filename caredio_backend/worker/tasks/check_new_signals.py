# worker/tasks/check_new_signals.py
#
# FastAPI에서 Redis buffer에 push하는 segment payload 형식 (pickle):
# {
#     "signal_id" : int,   # DB Signal.id (FastAPI가 생성)
#     "seq_no"    : int,
#     "data"      : bytes, # numpy array (250Hz * 10s = 2500 samples)
#     "start_at"  : str,   # ISO 8601
# }

import time
import pickle
import structlog
from worker.celery_app import celery_app
from worker.task_common import get_config, redis_buffer, redis_signal, SEGMENT_SECONDS, BATCH_WINDOW_KEY_PREFIX
from worker.pipeline.buffer import get_active_sessions, pop_segment, push_segment_front
from worker.pipeline.signal import push_to_window, pop_from_window, get_window, clear_window
from worker.pipeline.feature import clear_features
from packages.db.session import SessionLocal
from packages.db.models.recording import Batch, BatchSignal, Signal
from packages.db.crud.caredio import (
    create_batch, create_preprocessing, create_lost_signal,
    update_signal_status, bulk_update_signal_status, bulk_create_batch_signals,
)

log = structlog.get_logger("worker.tasks.check_new_signals")

LOCK_KEY            = "processing_lock"
LOCK_TTL            = 5      # 최대 태스크 수행 시간(초) — 초과 시 락 자동 해제
LAST_SEQ_PREFIX     = "last_seq:"
GAP_WAIT_PREFIX     = "gap_wait:"
GAP_TIMEOUT_SEC     = 2.0   # gap 발생 후 대기 시간(초)
TIMEOUT_TASK_PREFIX = "timeout_task:"
SESSION_TIMEOUT_SEC = 3600  # 신호 무수신 시 세션 강제 종료 기준(초)


# ── Redis 헬퍼 ────────────────────────────────────────────────────

def _last_seq_key(session_id: str) -> str:
    return f"{LAST_SEQ_PREFIX}{session_id}"

def _gap_wait_key(session_id: str) -> str:
    return f"{GAP_WAIT_PREFIX}{session_id}"

def _get_last_seq(session_id: str) -> int | None:
    val = redis_buffer.get(_last_seq_key(session_id))
    return int(val) if val is not None else None

def _set_last_seq(session_id: str, seq_no: int) -> None:
    redis_buffer.set(_last_seq_key(session_id), seq_no)


# ── 유실 처리 ─────────────────────────────────────────────────────

def _handle_lost(session_id: str, missing_seq_no: int, pending_raw: bytes | None = None) -> None:
    """순서 유실: window/features 초기화, LOST placeholder 생성, pending segment 복원."""
    window_signal_ids = [
        pickle.loads(raw)["signal_id"]
        for raw in get_window(session_id)
    ]

    clear_window(session_id)
    clear_features(session_id)
    redis_buffer.delete(_gap_wait_key(session_id))

    db = SessionLocal()
    try:
        batch = (
            db.query(Batch)
            .filter(Batch.session_id == int(session_id))
            .order_by(Batch.id.desc())
            .first()
        )
        if batch:
            create_lost_signal(db, batch.id, missing_seq_no)
        bulk_update_signal_status(db, window_signal_ids, "DROPPED")
    finally:
        db.close()

    # last_seq 갱신 → 늦게 도착한 missing_seq_no 재수신 방지
    _set_last_seq(session_id, missing_seq_no)

    # out-of-order로 보류된 segment를 buffer 앞에 복원 → 3번부터 이어서 처리
    if pending_raw:
        push_segment_front(session_id, pending_raw)

    log.warning(
        "signal_lost",
        session_id=session_id,
        missing_seq_no=missing_seq_no,
        dropped_signal_ids=window_signal_ids,
    )


# ── 지연 수신 처리 ───────────────────────────────────────────────────

def _handle_delayed(session_id: str, signal_id: int, seq_no: int) -> None:
    """LOST 확정 후 뒤늦게 도착한 신호 → DELAYED 처리, window 미포함.

    LOST placeholder(데이터 없음)를 삭제하고 실제 신호(signal_id)를 DELAYED로 마킹.
    """
    db = SessionLocal()
    try:
        # LOST placeholder 삭제 (BatchSignal 경유로 session 범위 한정)
        lost = (
            db.query(Signal)
            .join(BatchSignal, Signal.id == BatchSignal.signal_id)
            .join(Batch, BatchSignal.batch_id == Batch.id)
            .filter(
                Batch.session_id == int(session_id),
                Signal.seq_no == seq_no,
                Signal.status == "LOST",
            )
            .first()
        )
        if lost:
            db.query(BatchSignal).filter(BatchSignal.signal_id == lost.id).delete()
            db.delete(lost)

        update_signal_status(db, signal_id, "DELAYED")
    finally:
        db.close()

    log.warning(
        "signal_delayed",
        session_id=session_id,
        signal_id=signal_id,
        seq_no=seq_no,
    )


# ── window push ───────────────────────────────────────────────────

def _push_to_signals(session_id: str, signal_id: int, seq_no: int, segment_raw: bytes, config) -> None:
    N = config.redis_signals_max_count
    current_len = push_to_window(session_id, segment_raw)
    _set_last_seq(session_id, seq_no)

    # 슬라이딩: window가 N 초과하면 가장 오래된 1개 pop → DONE
    popped_signal_id = None
    if current_len > N:
        popped_raw = pop_from_window(session_id)
        if popped_raw:
            popped_signal_id = pickle.loads(popped_raw)["signal_id"]
        current_len = N

    log.info(
        "segment_to_window",
        session_id=session_id,
        signal_id=signal_id,
        seq_no=seq_no,
        window_len=current_len,
        window_max=N,
    )

    batch_id = None
    window_snapshot = None

    db = SessionLocal()
    try:
        # 새로 들어온 신호 QUEUED, 슬라이드 아웃된 신호 DONE
        update_signal_status(db, signal_id, "QUEUED")
        if popped_signal_id:
            update_signal_status(db, popped_signal_id, "DONE")

        if current_len == N:
            window_raw = get_window(session_id)
            segments = [pickle.loads(raw) for raw in window_raw]
            window_snapshot = window_raw

            batch = create_batch(db, int(session_id), N * SEGMENT_SECONDS)
            create_preprocessing(db, batch.id)
            bulk_create_batch_signals(db, batch.id, [
                {"signal_id": s["signal_id"], "seq_no": s["seq_no"]}
                for s in segments
            ])
            batch_id = batch.id
    finally:
        db.close()

    # 신호 수신마다 timeout task 리셋 (기존 취소 → 새로 예약)
    old_task_id = redis_buffer.get(f"{TIMEOUT_TASK_PREFIX}{session_id}")
    if old_task_id:
        celery_app.control.revoke(old_task_id.decode())
    result = celery_app.send_task(
        "worker.tasks.terminate_session_by_timeout",
        args=[int(session_id)],
        countdown=SESSION_TIMEOUT_SEC,
    )
    redis_buffer.set(f"{TIMEOUT_TASK_PREFIX}{session_id}", result.id, ex=SESSION_TIMEOUT_SEC + 60)

    if batch_id is not None:
        # analyze_segment가 async 실행될 때 window가 이미 밀려있을 수 있으므로 스냅샷 보관
        redis_signal.set(
            f"{BATCH_WINDOW_KEY_PREFIX}{batch_id}",
            pickle.dumps(window_snapshot),
            ex=3600,
        )
        celery_app.send_task("worker.tasks.analyze_segment", args=[session_id, batch_id])
        log.info("analyze_triggered", session_id=session_id, batch_id=batch_id)


# ── 세션별 처리 ───────────────────────────────────────────────────

def _process_session(session_id: str, config) -> None:
    # gap 대기 중인지 확인
    gap_raw = redis_buffer.get(_gap_wait_key(session_id))
    if gap_raw:
        gap_info     = pickle.loads(gap_raw)
        expected_seq = gap_info["expected_seq"]
        wait_since   = gap_info["wait_since"]

        # 타임아웃 먼저 확인 → 초과 시 pop 없이 즉시 LOST 처리
        if time.time() - wait_since > GAP_TIMEOUT_SEC:
            _handle_lost(session_id, expected_seq, gap_info.get("pending_raw"))
            return

        segment_raw = pop_segment(session_id)
        if segment_raw is not None:
            segment = pickle.loads(segment_raw)
            if segment["seq_no"] == expected_seq:
                # 기다리던 segment 도착
                redis_buffer.delete(_gap_wait_key(session_id))
                _push_to_signals(session_id, segment["signal_id"], expected_seq, segment_raw, config)

                # 보관해둔 out-of-order segment를 buffer 앞에 되돌려 다음 틱에서 처리
                pending_raw = gap_info.get("pending_raw")
                if pending_raw:
                    push_segment_front(session_id, pending_raw)
                return
            else:
                # 여전히 기대하는 seq_no가 아님 — 되돌리기
                push_segment_front(session_id, segment_raw)

        log.info(
            "gap_waiting",
            session_id=session_id,
            expected_seq=expected_seq,
            elapsed_sec=round(time.time() - wait_since, 2),
        )
        return

    # 일반 처리
    segment_raw = pop_segment(session_id)
    if segment_raw is None:
        return

    segment   = pickle.loads(segment_raw)
    seq_no    = segment["seq_no"]
    signal_id = segment["signal_id"]

    # seq_no 순차 검증
    last_seq = _get_last_seq(session_id)
    if last_seq is not None:
        if seq_no <= last_seq:
            # LOST 확정 후 뒤늦게 도착한 신호 → DELAYED, window 미포함
            _handle_delayed(session_id, signal_id, seq_no)
            return
        if seq_no != last_seq + 1:
            # 순서 불일치 → gap 대기
            gap_info = pickle.dumps({
                "expected_seq": last_seq + 1,
                "wait_since":   time.time(),
                "pending_raw":  segment_raw,
            })
            redis_buffer.set(_gap_wait_key(session_id), gap_info)
            log.warning(
                "seq_gap_detected",
                session_id=session_id,
                expected=last_seq + 1,
                got=seq_no,
            )
            return

    _push_to_signals(session_id, signal_id, seq_no, segment_raw, config)


# ── Celery 태스크 ─────────────────────────────────────────────────

@celery_app.task(name="worker.tasks.check_new_signals", bind=True)
def check_new_signals(self):
    acquired = redis_buffer.set(LOCK_KEY, self.request.id, nx=True, ex=LOCK_TTL)
    if not acquired:
        return

    try:
        sessions = get_active_sessions()
        if not sessions:
            return

        config = get_config()
        for session_id in sessions:
            _process_session(session_id, config)

    except Exception as ex:
        log.error("check_new_signals_error", error=str(ex))

    finally:
        redis_buffer.delete(LOCK_KEY)
