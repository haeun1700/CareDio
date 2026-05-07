"""
테이블 생성 및 확인 스크립트.
프로젝트 루트에서 실행:
  python scripts/create_tables.py                  # 신규 부트스트랩 (Base.metadata.create_all)
  python scripts/create_tables.py --migrate        # 컬럼명 일회성 마이그레이션
  python scripts/create_tables.py --migrate-window # signal/batch_signal 슬라이딩 윈도우 전환
"""
import sys
from sqlalchemy import inspect, text

sys.path.insert(0, ".")

from packages.core.config import settings
from packages.db.session import engine, audit_engine
import packages.db.base  # 모든 모델을 각자 Base/AuditBase.metadata 에 등록

from packages.db.base import Base, AuditBase


def create_tables():
    print(f"APP_DB:   {settings.DATABASE_URL}")
    print(f"AUDIT_DB: {settings.AUDIT_URL}\n")

    Base.metadata.create_all(engine)
    print("APP_DB 테이블 생성 완료.")

    AuditBase.metadata.create_all(audit_engine)
    print("AUDIT_DB 테이블 생성 완료.\n")


def migrate_columns():
    """컬럼명 변경 마이그레이션 (이미 생성된 테이블 대상)."""
    statements = [
        # signal: preprocessing_id → batch_id (FK 대상도 batch로 변경)
        "ALTER TABLE signal DROP CONSTRAINT IF EXISTS signal_preprocessing_id_fkey;",
        "ALTER TABLE signal RENAME COLUMN preprocessing_id TO batch_id;",
        "ALTER TABLE signal ADD CONSTRAINT signal_batch_id_fkey FOREIGN KEY (batch_id) REFERENCES batch(id);",

        # predict_feature: feature_rd → feature_id
        "ALTER TABLE predict_feature DROP CONSTRAINT IF EXISTS predict_feature_feature_rd_fkey;",
        "ALTER TABLE predict_feature RENAME COLUMN feature_rd TO feature_id;",
        "ALTER TABLE predict_feature ADD CONSTRAINT predict_feature_feature_id_fkey FOREIGN KEY (feature_id) REFERENCES feature(id);",
    ]

    with engine.begin() as conn:
        for sql in statements:
            print(f"  실행: {sql}")
            conn.execute(text(sql))

    print("마이그레이션 완료.\n")


def migrate_seizure_diary():
    """seizure_diary 테이블에 deleted_at 컬럼 및 patient_id 인덱스 추가."""
    statements = [
        "ALTER TABLE seizure_diary ADD COLUMN IF NOT EXISTS deleted_at TIMESTAMPTZ;",
        "CREATE INDEX IF NOT EXISTS ix_seizure_diary_patient_id ON seizure_diary(patient_id);",
    ]
    with engine.begin() as conn:
        for sql in statements:
            print(f"  실행: {sql}")
            conn.execute(text(sql))
    print("seizure_diary 마이그레이션 완료.\n")


def migrate_sliding_window():
    """슬라이딩 윈도우 도입에 따른 signal ↔ batch 관계 재편.

    - signal.batch_id 컬럼 + ix_signal_batch_seq 인덱스 제거
    - ix_signal_seq 인덱스 신설
    - batch_signal junction 테이블 + ix_batch_signal_batch_seq 인덱스 생성

    ⚠️ 기존 signal.batch_id 데이터를 batch_signal 로 옮기는 데이터 마이그레이션은
       이 함수에 포함돼 있지 않다. 운영 데이터가 있다면 DROP 전에 별도 백필이 필요하다.
    """
    statements = [
        # signal: batch_id 제거 (FK / 인덱스 / 컬럼)
        "ALTER TABLE signal DROP CONSTRAINT IF EXISTS signal_batch_id_fkey;",
        "DROP INDEX IF EXISTS ix_signal_batch_seq;",
        "ALTER TABLE signal DROP COLUMN IF EXISTS batch_id;",
        "CREATE INDEX IF NOT EXISTS ix_signal_seq ON signal(seq_no);",

        # batch_signal junction
        """
        CREATE TABLE IF NOT EXISTS batch_signal (
            signal_id  INTEGER     NOT NULL REFERENCES signal(id),
            batch_id   INTEGER     NOT NULL REFERENCES batch(id),
            seq_no     INTEGER     NOT NULL,
            created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
            PRIMARY KEY (signal_id, batch_id)
        );
        """,
        "CREATE INDEX IF NOT EXISTS ix_batch_signal_batch_seq ON batch_signal(batch_id, seq_no);",
    ]

    with engine.begin() as conn:
        for sql in statements:
            print(f"  실행: {sql.strip()}")
            conn.execute(text(sql))

    print("슬라이딩 윈도우 마이그레이션 완료.\n")


def show_tables():
    for label, eng in (("APP_DB", engine), ("AUDIT_DB", audit_engine)):
        inspector = inspect(eng)
        tables = inspector.get_table_names()
        print(f"[{label}] 테이블 목록 ({len(tables)}개):")
        for table in sorted(tables):
            cols = [c["name"] for c in inspector.get_columns(table)]
            print(f"  {table}: {', '.join(cols)}")
        print()


def migrate_signal_session_id():
    """signal.session_id 컬럼 신설 + (session_id, seq_no) 인덱스.

    seq_no 연속성 검증을 batch_signal junction 의존에서 분리해 즉시 가능하게 한다.
     기존 signal 행에는 session_id 가 없으므로 dev 데이터를 비운 뒤 NOT NULL 적용.
    """
    statements = [
        "DELETE FROM batch_signal;",
        "DELETE FROM signal;",
        "ALTER TABLE signal ADD COLUMN IF NOT EXISTS session_id INTEGER;",
        "ALTER TABLE signal ALTER COLUMN session_id SET NOT NULL;",
        """
        DO $$
        BEGIN
            IF NOT EXISTS (
                SELECT 1 FROM pg_constraint WHERE conname = 'signal_session_id_fkey'
            ) THEN
                ALTER TABLE signal
                    ADD CONSTRAINT signal_session_id_fkey
                    FOREIGN KEY (session_id) REFERENCES session(id);
            END IF;
        END $$;
        """,
        "DROP INDEX IF EXISTS ix_signal_seq;",
        "CREATE INDEX IF NOT EXISTS ix_signal_session_seq ON signal(session_id, seq_no);",
    ]
    with engine.begin() as conn:
        for sql in statements:
            print(f"  실행: {sql.strip()}")
            conn.execute(text(sql))
    print("signal.session_id 마이그레이션 완료.\n")


if __name__ == "__main__":
    if "--migrate" in sys.argv:
        migrate_columns()
    elif "--migrate-window" in sys.argv:
        migrate_sliding_window()
    elif "--migrate-seizure-diary" in sys.argv:
        migrate_seizure_diary()
    elif "--migrate-signal-session" in sys.argv:
        migrate_signal_session_id()
    else:
        create_tables()
    show_tables()
