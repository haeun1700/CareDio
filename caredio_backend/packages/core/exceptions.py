# packages/core/exceptions.py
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