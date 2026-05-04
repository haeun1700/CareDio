# packages/core/storage.py

from pathlib import Path
from typing import Union, Literal

from packages.core.s3_client import get_s3_client
from packages.core.config import settings
from packages.core.exceptions import StorageTypeError, FileNotFoundIntegrityError


StorageType = Literal["LOCAL", "S3"]


# ── 파일 읽기 ─────────────────────────────────────────────────

def read_file_bytes(file_path: str, storage_type: StorageType) -> bytes:
    """storage_type에 따라 파일을 읽어 바이트 반환"""
    if storage_type == "LOCAL":
        return _read_local(file_path)
    elif storage_type == "S3":
        return _read_s3(file_path)
    else:
        raise StorageTypeError(f"Unknown storage_type: {storage_type}")


def _read_local(file_path: str) -> bytes:
    path = Path(file_path)
    if not path.exists():
        raise FileNotFoundIntegrityError(f"Local file not found: {file_path}")
    return path.read_bytes()


def _read_s3(s3_key: str) -> bytes:
    """S3에서 파일 읽기"""
    s3 = get_s3_client()
    try:
        response = s3.get_object(
            Bucket=settings.S3_BUCKET_NAME,  # 단일 버킷
            Key=s3_key,
        )
        return response["Body"].read()
    except s3.exceptions.NoSuchKey:
        raise FileNotFoundIntegrityError(f"S3 file not found: {s3_key}")


# ── 파일 업로드 ───────────────────────────────────────────────

def upload_to_s3(local_path: str, s3_key: str) -> str:
    """
    로컬 파일을 S3에 업로드
    
    Args:
        local_path: 업로드할 로컬 파일 경로
        s3_key: S3 키 (prefix 포함, 예: ecg/raw/2026/05/02/123.csv)
    
    Returns:
        업로드된 S3 키
    """
    local = Path(local_path)
    if not local.exists():
        raise FileNotFoundIntegrityError(f"Local file not found: {local_path}")
    
    s3 = get_s3_client()
    
    s3.upload_file(
        Filename=str(local),
        Bucket=settings.S3_BUCKET_NAME,  # 단일 버킷
        Key=s3_key,
    )
    
    return s3_key


# ── 파일 삭제 ─────────────────────────────────────────────────

def delete_local_file(file_path: str) -> None:
    """로컬 파일 삭제"""
    path = Path(file_path)
    if path.exists():
        path.unlink()


def delete_s3_file(s3_key: str) -> None:
    """S3 파일 삭제"""
    s3 = get_s3_client()
    s3.delete_object(
        Bucket=settings.S3_BUCKET_NAME,
        Key=s3_key,
    )