# packages/core/integrity.py
#
# ─────────────────────────────────────────────────────────────
# 역할: 무결성 검증 비즈니스 로직
# ─────────────────────────────────────────────────────────────

import structlog

from packages.core.hash_util import (
    compute_sha256_from_bytes,
    verify_hash_bytes,
)
from packages.core.storage import read_file_bytes, StorageType
from packages.core.exceptions import HashMismatchError

# structlog logger
# 이 모듈에서 발생하는 로그는 "integrity" 카테고리로 분류됨
log = structlog.get_logger("integrity")


def compute_and_verify_on_upload(
    raw_data: bytes,
    expected_hash: str,
    target_id: str = "",
) -> str:
    """
    업로드 시점의 무결성 검증.
    
    Args:
        raw_data: 수신한 바이트 데이터 (예: ECG CSV 바이트)
        expected_hash: 클라이언트가 전송한 hash
        target_id: 로깅용 식별자 (예: "session=39, seq=12")
    
    Returns:
        서버가 계산한 hash (DB 저장용)
           → 변조된 hash일 수 있어서 신뢰 불가
    
    Raises:
        HashMismatchError: hash 불일치 (데이터 변조 의심)
    """

    computed_hash = compute_sha256_from_bytes(raw_data)
    
    # 비교 (대소문자 무관)
    if computed_hash.lower() != expected_hash.lower():
        log.error(
            "hash_mismatch_on_upload",
            target=target_id,
            expected=expected_hash[:12],  
            computed=computed_hash[:12],
        )
        # 커스텀 예외 발생
        raise HashMismatchError(expected_hash, computed_hash, target_id)
    
    # 일치하면 정상
    # INFO 레벨로 기록 (성공 케이스)
    log.info(
        "hash_verified_on_upload",
        target=target_id,
        hash=computed_hash[:12],
    )
    
    # 서버가 계산한 hash 반환 (이걸 DB에 저장해야 함)
    return computed_hash


def verify_on_read(
    file_path: str,
    expected_hash: str,
    storage_type: StorageType = "LOCAL",
    target_id: str = "",
) -> bytes:
    """
    파일 조회 시점의 무결성 검증.
    
    Args:
        file_path: 파일 경로
        expected_hash: DB에 저장된 hash
        storage_type: 'LOCAL' 또는 'S3'
        target_id: 로깅용 식별자
    
    Returns:
        검증 통과한 파일 바이트 데이터
        호출자는 이 데이터를 안심하고 사용 가능
    
    Raises:
        HashMismatchError: 변조 감지 → 절대 사용 금지
        FileNotFoundIntegrityError: 파일 없음
    """
    file_bytes = read_file_bytes(file_path, storage_type)
    
    # 2. hash 검증
    if not verify_hash_bytes(expected_hash, file_bytes):
        # 검증 실패 → 변조 감지
        actual_hash = compute_sha256_from_bytes(file_bytes)
        
        log.error(
            "hash_mismatch_on_read",
            target=target_id,
            file_path=file_path,
            storage_type=storage_type,
            expected=expected_hash[:12],
            actual=actual_hash[:12],
        )
        raise HashMismatchError(expected_hash, actual_hash, target_id)
    
    log.info(
        "hash_verified_on_read",
        target=target_id,
        file_path=file_path,
        storage_type=storage_type,
    )
    
    return file_bytes