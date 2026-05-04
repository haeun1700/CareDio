"""
테스트용 스크립트: DB에 session/batch/signal 레코드 생성 후 Redis buffer에 push.

실행:
    python -m scripts.seed_test_signals          # 12개 (1 window)
    python -m scripts.seed_test_signals --count 24  # 24개 (2 window)
"""

import argparse
import pickle
from datetime import datetime, timezone

import numpy as np

from packages.core.config import settings
from packages.db.session import SessionLocal
from packages.db.models.user import Patient
from packages.db.models.recording import RecordSession, Batch, Signal
from worker.task_common import redis_buffer, BUFFER_KEY_PREFIX, SEGMENT_SECONDS

SAMPLES = settings.TARGET_FS * SEGMENT_SECONDS  # 250 * 10 = 2500


def seed(count: int) -> None:
    db = SessionLocal()
    try:
        # 1. 기존 patient 사용 (없으면 종료)
        patient = db.query(Patient).first()
        if not patient:
            print("[ERROR] patient 테이블이 비어있습니다. 먼저 patient 레코드를 추가하세요.")
            return

        # 2. 테스트 session 생성
        session = RecordSession(
            patient_id=patient.id,
            fs=settings.TARGET_FS,
            upload_type="STREAM",
            start_at=datetime.now(timezone.utc),
            status="RECORDING",
            file_path="",
        )
        db.add(session)
        db.commit()
        db.refresh(session)
        session_id = session.id
        print(f"[OK] session created: id={session_id}, patient_id={patient.id}")

        # 3. batch 생성
        batch = Batch(
            session_id=session_id,
            batch_duration=0,
            created_at=datetime.now(timezone.utc),
        )
        db.add(batch)
        db.commit()
        db.refresh(batch)
        print(f"[OK] batch created: id={batch.id}")

        # 4. signal 레코드 생성 + Redis buffer push
        for seq_no in range(1, count + 1):
            signal = Signal(
                batch_id=batch.id,
                seq_no=seq_no,
                duration=SEGMENT_SECONDS,
                start_at=datetime.now(timezone.utc),
                status="BUFFERED",
            )
            db.add(signal)
            db.commit()
            db.refresh(signal)

            # 250Hz * 10s = 2500 샘플 랜덤 데이터
            data = np.random.randn(SAMPLES).astype(np.float64).tobytes()

            payload = pickle.dumps({
                "signal_id": signal.id,
                "seq_no": seq_no,
                "data": data,
                "start_at": datetime.now(timezone.utc).isoformat(),
            })

            redis_buffer.rpush(f"{BUFFER_KEY_PREFIX}{session_id}", payload)
            print(f"  signal id={signal.id}, seq_no={seq_no} → Redis buffer pushed")

        print(f"\n[완료] session_id={session_id} 에 {count}개 signal push 완료.")
        print(f"  Celery worker 실행 후 check_new_signals 가 자동으로 처리합니다.")

    finally:
        db.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--count", type=int, default=12, help="push할 signal 수 (기본 12)")
    args = parser.parse_args()
    seed(args.count)
