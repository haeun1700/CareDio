# worker/task_common.py

import redis
from packages.core.config import settings

# Redis DB 할당
# DB 0: Celery Broker
# DB 1: Celery Backend
# DB 2: Buffers  (10초 chunk 임시 저장)
# DB 3: Signals  (2분 윈도우 대상 signal)
# DB 4: Features (HRV feature)

def _conn(db: int) -> redis.Redis:
    return redis.Redis(
        host=settings.REDIS_HOST,
        port=settings.REDIS_PORT,
        db=db,
        decode_responses=False,
    )

redis_buffer  = _conn(2)
redis_signal  = _conn(3)
redis_feature = _conn(4)

# Key 패턴: {prefix}:{session_id}
BUFFER_KEY_PREFIX  = "buffers:"
SIGNAL_KEY_PREFIX  = "signals:"
FEATURE_KEY_PREFIX = "features:"
