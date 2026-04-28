"""
테이블 생성 및 확인 스크립트.
프로젝트 루트에서 실행: python scripts/create_tables.py
"""
import sys
from sqlalchemy import inspect

sys.path.insert(0, ".")

from packages.core.config import settings
from packages.db.session import engine
import packages.db.base  # 모든 모델을 Base.metadata 에 등록

from packages.db.base import Base


def create_tables():
    print(f"DB 연결: {settings.DATABASE_URL}\n")
    Base.metadata.create_all(engine)
    print("테이블 생성 완료.\n")


def show_tables():
    inspector = inspect(engine)
    tables = inspector.get_table_names()
    print(f"생성된 테이블 목록 ({len(tables)}개):")
    for table in sorted(tables):
        cols = [c["name"] for c in inspector.get_columns(table)]
        print(f"  {table}: {', '.join(cols)}")


if __name__ == "__main__":
    create_tables()
    show_tables()
