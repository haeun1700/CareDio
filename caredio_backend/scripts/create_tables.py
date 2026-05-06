"""
테이블 생성 및 확인 스크립트.
프로젝트 루트에서 실행: python scripts/create_tables.py
마이그레이션:          python scripts/create_tables.py --migrate
"""
import sys
from sqlalchemy import inspect, text

sys.path.insert(0, ".")

from packages.core.config import settings
from packages.db.session import engine
import packages.db.base  # 모든 모델을 Base.metadata 에 등록

from packages.db.base import Base


def create_tables():
    print(f"DB 연결: {settings.DATABASE_URL}\n")
    Base.metadata.create_all(engine)
    print("테이블 생성 완료.\n")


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
2

def show_tables():
    inspector = inspect(engine)
    tables = inspector.get_table_names()
    print(f"생성된 테이블 목록 ({len(tables)}개):")
    for table in sorted(tables):
        cols = [c["name"] for c in inspector.get_columns(table)]
        print(f"  {table}: {', '.join(cols)}")


if __name__ == "__main__":
    if "--migrate" in sys.argv:
        migrate_columns()
    else:
        create_tables()
    show_tables()
