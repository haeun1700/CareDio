# packages/core/integrity.py
#
# ─────────────────────────────────────────────────────────────
# 역할: 무결성 검증 비즈니스 로직
# ─────────────────────────────────────────────────────────────
#
# hash_util.py와의 차이:
#   hash_util.py → "hash 계산만" (순수 함수)
#   integrity.py → "hash 계산 + 비교 + 에러 처리 + 로깅" (비즈니스 로직)
#
# 사용 예 비교:
#
# 분리 안 하면 (라우터에서 직접):
#   def send_record(...):
#       computed = compute_sha256_from_bytes(raw_bytes)
#       if computed.lower() != client_hash.lower():
#           log.error("hash mismatch...")
#           raise HashMismatchError(...)
#       log.info("hash verified")
#       return computed
#
# 분리하면 (integrity 함수 사용):
#   def send_record(...):
#       computed = compute_and_verify_on_upload(raw_bytes, client_hash)
#       # 한 줄로 끝
#
# 라우터가 깔끔해지고, 같은 검증을 여러 곳에서 동일하게 처리 가능.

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
    
    시나리오:
      클라이언트가 ECG + hash를 전송함.
      서버는 받은 ECG로 hash를 다시 계산해서
      클라이언트가 보낸 hash와 같은지 확인.
    
    왜 이게 필요?:
      네트워크 전송 중 데이터 손상 가능성:
        - 비트 오류 (드물지만 발생)
        - 네트워크 끊김으로 인한 데이터 잘림
        - 중간에 누군가 패킷 변조
      
      hash가 다르다 = 받은 데이터가 클라이언트가 보낸 것과 다르다
                   = 데이터 변조됨
                   = 사용하면 안 됨
    
    동작:
      1. raw_data로 hash 계산
      2. expected_hash와 비교 (대소문자 무관)
      3. 다르면 → HashMismatchError 발생 (라우터가 처리)
      4. 같으면 → 계산된 hash 반환 (DB 저장용)
      5. 모든 결과 로깅
    
    Args:
        raw_data: 수신한 바이트 데이터 (예: ECG CSV 바이트)
        expected_hash: 클라이언트가 전송한 hash
        target_id: 로깅용 식별자 (예: "session=39, seq=12")
    
    Returns:
        서버가 계산한 hash (DB 저장용)
        ⚠️ 클라이언트 hash 그대로 저장하면 안 됨!
           → 변조된 hash일 수 있어서 신뢰 불가
    
    Raises:
        HashMismatchError: hash 불일치 (데이터 변조 의심)
    """
    # 서버에서 직접 hash 계산
    # 이게 "진짜" hash임. 클라이언트가 보낸 건 "주장된" hash.
    computed_hash = compute_sha256_from_bytes(raw_data)
    
    # 비교 (대소문자 무관)
    # ⚠️ 중요: hash는 절대 문자열 == 으로만 비교하면 안 됨
    #         일부 클라이언트는 대문자, 서버는 소문자로 보낼 수 있음
    if computed_hash.lower() != expected_hash.lower():
        # 불일치 = 데이터 변조 의심
        # 보안 사건이므로 ERROR 레벨로 기록
        # → 추후 audit log에서 검색 가능
        log.error(
            "hash_mismatch_on_upload",
            target=target_id,
            expected=expected_hash[:12],   # 보안상 12자만 (전체 hash 노출 방지)
            computed=computed_hash[:12],
        )
        # 커스텀 예외 발생
        # 라우터에서 except HashMismatchError로 잡아서 처리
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
    
    시나리오:
      의료진이 환자 ECG 결과 조회.
      DB에서 file_path와 hash 가져옴.
      file_path 파일을 읽어서 hash 계산.
      DB hash와 실제 파일 hash 비교.
    
    왜 이게 필요?:
      파일이 저장된 후에도 변조 가능:
        - 디스크 비트 오류
        - 누군가 파일 수정
        - 백업/복원 과정에서 손상
        - 악의적 변조 (가장 위험)
      
      의료 데이터에서 이건 환자 안전과 직결되므로
      조회할 때마다 무결성 검증 필수.
    
    동작:
      1. storage_type에 따라 파일 읽기 (LOCAL/S3)
      2. 읽은 데이터의 hash 계산
      3. expected_hash와 비교
      4. 다르면 → HashMismatchError (절대 데이터 사용 X)
      5. 같으면 → 검증된 데이터 반환
    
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
    # 1. storage_type 보고 파일 읽기
    # storage.py가 LOCAL/S3 분기를 처리해줌
    file_bytes = read_file_bytes(file_path, storage_type)
    
    # 2. hash 검증
    # verify_hash_bytes는 hash 계산 + 비교를 한 번에 함
    if not verify_hash_bytes(expected_hash, file_bytes):
        # 검증 실패 → 변조 감지
        # 디버깅을 위해 실제 hash도 계산해서 로그에 남김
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
    
    # 3. 검증 통과
    log.info(
        "hash_verified_on_read",
        target=target_id,
        file_path=file_path,
        storage_type=storage_type,
    )
    
    # 4. 안전한 데이터 반환
    return file_bytes