import redis
from packages.core.config import settings

# ── Redis DB 분리 정책 ────────────────────────────────────────────
# 0: Celery Broker
# 1: Celery Backend
# 2: Buffers   (10초 segment 임시 저장, FastAPI → Worker)
# 3: Signals   (window 단위 누적 ECG segment)
# 4: Features  (HRV feature)

_clients: dict[int, redis.Redis] = {}


def _conn(db: int) -> redis.Redis:
    if db not in _clients:
        _clients[db] = redis.Redis(
            host=settings.REDIS_HOST,
            port=settings.REDIS_PORT,
            db=db,
            decode_responses=False,
        )
    return _clients[db]


def get_redis() -> redis.Redis:
    """기본 Redis 연결 (db=0). 일반 캐시/락 용도."""
    return _conn(0)


def get_buffer_redis() -> redis.Redis:
    return _conn(2)


def get_signal_redis() -> redis.Redis:
    return _conn(3)


def get_feature_redis() -> redis.Redis:
    return _conn(4)


# ── Key 패턴: {prefix}{session_id} (worker/task_common.py 와 동기화) ──
BUFFER_KEY_PREFIX = "buffers:"
SIGNAL_KEY_PREFIX = "signals:"
FEATURE_KEY_PREFIX = "features:"


def buffer_key(session_id: int | str) -> str:
    return f"{BUFFER_KEY_PREFIX}{session_id}"


def signal_key(session_id: int | str) -> str:
    return f"{SIGNAL_KEY_PREFIX}{session_id}"


def feature_key(session_id: int | str) -> str:
    return f"{FEATURE_KEY_PREFIX}{session_id}"
