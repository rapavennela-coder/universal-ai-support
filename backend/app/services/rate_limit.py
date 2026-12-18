"""Sliding-window rate limiter (per application).

Uses Redis INCR/EXPIRE when available; falls back to an in-process window
sufficient for a single node."""
from __future__ import annotations

import threading
import time
from collections import defaultdict, deque

from app.core.config import settings
from app.core.logging import get_logger

logger = get_logger(__name__)
_local: dict[str, deque[float]] = defaultdict(deque)
_lock = threading.Lock()


def check_rate_limit(key: str, limit_rpm: int | None = None) -> tuple[bool, int]:
    """Returns (allowed, remaining)."""
    limit = limit_rpm or settings.rate_limit_requests_per_minute
    now = time.monotonic()

    redis_client = _get_redis()
    if redis_client is not None:
        try:
            window = f"rl:{key}:{int(now // 60)}"
            pipe = redis_client.pipeline()
            pipe.incr(window)
            pipe.expire(window, 65)
            count = pipe.execute()[0]
            return int(count) <= limit, max(0, limit - int(count))
        except Exception as exc:
            logger.warning("rate_limit_redis_failed", extra={"extra_fields": {"error": str(exc)}})

    with _lock:
        dq = _local[key]
        while dq and now - dq[0] > 60:
            dq.popleft()
        if len(dq) >= limit:
            return False, 0
        dq.append(now)
        return True, limit - len(dq)


_redis = None


def _get_redis():
    global _redis
    if _redis is not None:
        return _redis
    try:
        import redis as redis_lib

        client = redis_lib.Redis.from_url(settings.redis_url, socket_connect_timeout=0.5)
        client.ping()
        _redis = client
    except Exception:
        _redis = False
    return _redis or None
