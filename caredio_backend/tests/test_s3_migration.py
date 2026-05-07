# scripts/test_s3.py
import os
import sys

sys.path.append(os.path.abspath("."))

from packages.db.crud.s3_migration import migrate_file_to_s3
from packages.core.hash_util import compute_sha256_from_file
from packages.core.storage import read_file_bytes


def test_s3_upload():
    print("=== S3 이관(NFS → S3) 테스트 시작 ===")

    # 1. 테스트 파일 생성
    dummy_file_path = "nfs_dummy.csv"
    with open(dummy_file_path, "w") as f:
        f.write("0.12,0.34\n0.56,0.78")

    # 2. hash 계산
    expected_hash = compute_sha256_from_file(dummy_file_path)
    print(f"✅ 테스트 파일 생성: {dummy_file_path}")
    print(f"✅ 해시값: {expected_hash}")

    # 3. S3 키 지정
    s3_key = "test/ecg/raw/2026/05/04/session_999/test_nfs_dummy.csv"

    try:
        # 4. 이관
        result_key = migrate_file_to_s3(
            local_path=dummy_file_path,
            s3_key=s3_key,
            expected_hash=expected_hash,
            target_id="test_target_01",
        )
        print(f"\n🎉 S3 업로드 성공: {result_key}")

        # 5. 로컬 파일 삭제 확인
        if not os.path.exists(dummy_file_path):
            print("🎉 로컬 파일 삭제 완료")
        else:
            print("❌ 로컬 파일 삭제 안 됨")

    except Exception as ex:
        print(f"\n❌ 실패: {ex}")


if __name__ == "__main__":
    run_s3_test()

# tests/test_s3_migration.py에 추가

from packages.core.storage import read_file_bytes

def verify_s3_upload():
    """S3에 실제로 저장됐는지 다운로드로 확인"""
    s3_key = "test/ecg/raw/2026/05/04/session_999/test_nfs_dummy.csv"
    
    try:
        data = read_file_bytes(s3_key, "S3")
        print(f"✅ S3 파일 확인: {len(data)} bytes")
        print(f"내용: {data.decode()}")
    except Exception as ex:
        print(f"❌ S3 파일 없음: {ex}")

if __name__ == "__main__":
    verify_s3_upload()