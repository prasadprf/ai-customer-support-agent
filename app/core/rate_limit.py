from __future__ import annotations

import time
from collections import defaultdict, deque
from threading import Lock

from app.core.config import get_settings

try:
    import redis as redis_lib
except ImportError:  # pragma: no cover
    redis_lib = None


class RateLimitExceeded(Exception):
    pass


class InMemoryRateLimiter:
    def __init__(self, max_requests: int, window_seconds: int) -> None:
        self.max_requests = max_requests
        self.window_seconds = window_seconds
        self._hits: dict[str, deque[float]] = defaultdict(deque)
        self._lock = Lock()

    def check(self, key: str) -> None:
        now = time.monotonic()
        cutoff = now - self.window_seconds
        with self._lock:
            bucket = self._hits[key]
            while bucket and bucket[0] < cutoff:
                bucket.popleft()
            if len(bucket) >= self.max_requests:
                raise RateLimitExceeded("Rate limit exceeded")
            bucket.append(now)


class RedisRateLimiter:
    def __init__(self, url: str, max_requests: int, window_seconds: int) -> None:
        if redis_lib is None:
            raise RuntimeError("redis package is not installed")
        self._client = redis_lib.Redis.from_url(url, decode_responses=True)
        self.max_requests = max_requests
        self.window_seconds = window_seconds

    def check(self, key: str) -> None:
        redis_key = f"ratelimit:{key}"
        pipe = self._client.pipeline()
        pipe.incr(redis_key)
        pipe.expire(redis_key, self.window_seconds, nx=True)
        count, _ = pipe.execute()
        if int(count) > self.max_requests:
            raise RateLimitExceeded("Rate limit exceeded")


def build_rate_limiter():
    settings = get_settings()
    if settings.redis_url:
        try:
            limiter = RedisRateLimiter(
                settings.redis_url,
                settings.rate_limit_requests,
                settings.rate_limit_window_seconds,
            )
            limiter._client.ping()
            return limiter
        except Exception:
            pass
    return InMemoryRateLimiter(settings.rate_limit_requests, settings.rate_limit_window_seconds)
