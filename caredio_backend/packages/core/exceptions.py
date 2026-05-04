# packages/core/exceptions.py

class IntegrityError(Exception):
    """무결성 검증 실패 베이스 예외"""
    pass
class HashMismatchError(Exception):
    """해시 불일치 - 데이터 변조 가능성"""
    
    def __init__(self, expected: str, actual: str, target: str = ""):
        self.expected = expected
        self.actual = actual
        self.target = target
        super().__init__(
            f"Hash mismatch{' for ' + target if target else ''}: "
            f"expected={expected[:12]}..., actual={actual[:12]}..."
        )

class FileNotFoundIntegrityError(IntegrityError):
    """무결성 검증할 파일을 찾을 수 없음"""
    pass

class StorageTypeError(IntegrityError):
    """알 수 없는 storage_type"""
    pass