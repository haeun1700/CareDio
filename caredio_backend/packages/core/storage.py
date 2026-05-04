
# ─────────────────────────────────────────────────────────────
# 역할: 파일 읽기 통합 인터페이스 (LOCAL vs S3)
# ─────────────────────────────────────────────────────────────

from pathlib import Path
from typing import Union, Literal

from packages.core.exceptions import StorageTypeError, FileNotFoundIntegrityError


# Literal 타입:
#   storage_type 값은 'LOCAL' 또는 'S3'만 허용
StorageType = Literal["LOCAL", "S3"]


def read_file_bytes(file_path: str, storage_type: StorageType) -> bytes:
    """
    storage_type에 따라 파일을 읽어 바이트로 반환.
    
    Args:
        file_path: 파일 경로 (LOCAL이면 디스크 경로, S3면 S3 키)
        storage_type: 'LOCAL' 또는 'S3'
    
    Returns:
        파일 내용 (bytes)
    
    Raises:
        StorageTypeError: storage_type이 LOCAL/S3가 아닐 때
        FileNotFoundIntegrityError: 파일이 없을 때
    """
    if storage_type == "LOCAL":
        return _read_local(file_path)
    elif storage_type == "S3":
        return _read_s3(file_path)
    else:
        # DB에서 직접 읽어온 값은 타입 검사 안 되니까 안전장치
        raise StorageTypeError(f"Unknown storage_type: {storage_type}")


def _read_local(file_path: str) -> bytes:
    """
    로컬 디스크에서 파일 읽기.
    
    """
    path = Path(file_path)
    
    # 파일 존재 확인
    if not path.exists():
        raise FileNotFoundIntegrityError(f"Local file not found: {file_path}")

    return path.read_bytes()


def _read_s3(s3_key: str) -> bytes:
    """
    S3에서 파일 읽기.
    """
    raise NotImplementedError(
        "스토리3 (NFS-S3 이관) 완료 후 구현 예정."
    )