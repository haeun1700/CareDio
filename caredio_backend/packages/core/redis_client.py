import redis
from packages.core.config import settings

_client: redis.Redis | None = None
_buffer_client: redis.Redis | None = None


def get_redis() -> redis.Redis:
    global _client
    if _client is None:
        _client = redis.Redis(
            host=settings.REDIS_HOST,
            port=settings.REDIS_PORT,
            db=0,
            decode_responses=False,  # bytes 값 그대로 저장
        )
    return _client


def get_redis_buffer() -> redis.Redis:
    """ECG segment buffer 전용 클라이언트 (DB 2, worker의 redis_buffer와 동일)."""
    global _buffer_client
    if _buffer_client is None:
        _buffer_client = redis.Redis(
            host=settings.REDIS_HOST,
            port=settings.REDIS_PORT,
            db=2,
            decode_responses=False,
        )
    return _buffer_client
