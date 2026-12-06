from __future__ import annotations

import logging
import threading
import time
from typing import Protocol

from drawmentor.config import get_settings

logger = logging.getLogger(__name__)


class SessionFrameStore(Protocol):
    def get_last_frame(self, session_id: str) -> bytes | None: ...
    def set_last_frame(self, session_id: str, data: bytes, *, ttl_seconds: int = 1800) -> None: ...
    def get_last_analysis_ts(self, session_id: str) -> float | None: ...
    def set_last_analysis_ts(self, session_id: str, ts: float, *, ttl_seconds: int = 1800) -> None: ...
    def clear(self, session_id: str) -> None: ...


class InMemoryFrameStore:
    """Thread-safe bounded in-memory store for single-worker deployments."""

    def __init__(self, *, max_sessions: int = 256) -> None:
        self._lock = threading.Lock()
        self._max_sessions = max_sessions
        self._frames: dict[str, tuple[bytes, float]] = {}
        self._timestamps: dict[str, tuple[float, float]] = {}

    def _evict_expired(self, now: float) -> None:
        expired_f = [k for k, (_, exp) in self._frames.items() if exp < now]
        for k in expired_f:
            self._frames.pop(k, None)
        expired_t = [k for k, (_, exp) in self._timestamps.items() if exp < now]
        for k in expired_t:
            self._timestamps.pop(k, None)
        while len(self._frames) > self._max_sessions:
            oldest = next(iter(self._frames))
            self._frames.pop(oldest, None)

    def get_last_frame(self, session_id: str) -> bytes | None:
        now = time.time()
        with self._lock:
            item = self._frames.get(session_id)
            if item is None:
                return None
            data, exp = item
            if exp < now:
                self._frames.pop(session_id, None)
                return None
            return data

    def set_last_frame(self, session_id: str, data: bytes, *, ttl_seconds: int = 1800) -> None:
        now = time.time()
        with self._lock:
            self._evict_expired(now)
            self._frames[session_id] = (data, now + ttl_seconds)

    def get_last_analysis_ts(self, session_id: str) -> float | None:
        now = time.time()
        with self._lock:
            item = self._timestamps.get(session_id)
            if item is None:
                return None
            ts, exp = item
            if exp < now:
                self._timestamps.pop(session_id, None)
                return None
            return ts

    def set_last_analysis_ts(self, session_id: str, ts: float, *, ttl_seconds: int = 1800) -> None:
        now = time.time()
        with self._lock:
            self._timestamps[session_id] = (ts, now + ttl_seconds)

    def clear(self, session_id: str) -> None:
        with self._lock:
            self._frames.pop(session_id, None)
            self._timestamps.pop(session_id, None)


class RedisFrameStore:
    """Shared Redis frame store enabling multi-worker horizontal scaling."""

    def __init__(self, redis_url: str) -> None:
        import redis  # type: ignore[import-not-found]

        self._client = redis.Redis.from_url(redis_url, decode_responses=False)

    def get_last_frame(self, session_id: str) -> bytes | None:
        val = self._client.get(f"drawmentor:frame:{session_id}")
        return bytes(val) if val is not None else None

    def set_last_frame(self, session_id: str, data: bytes, *, ttl_seconds: int = 1800) -> None:
        self._client.setex(f"drawmentor:frame:{session_id}", ttl_seconds, data)

    def get_last_analysis_ts(self, session_id: str) -> float | None:
        val = self._client.get(f"drawmentor:ts:{session_id}")
        return float(val.decode("ascii")) if val is not None else None

    def set_last_analysis_ts(self, session_id: str, ts: float, *, ttl_seconds: int = 1800) -> None:
        self._client.setex(f"drawmentor:ts:{session_id}", ttl_seconds, f"{ts:.6f}".encode("ascii"))

    def clear(self, session_id: str) -> None:
        self._client.delete(f"drawmentor:frame:{session_id}", f"drawmentor:ts:{session_id}")


_default_store: SessionFrameStore | None = None


def get_frame_store() -> SessionFrameStore:
    global _default_store
    if _default_store is not None:
        return _default_store
    settings = get_settings()
    if settings.redis_url:
        try:
            _default_store = RedisFrameStore(settings.redis_url)
            logger.info("Using RedisFrameStore for multi-worker coaching session state.")
            return _default_store
        except Exception as exc:
            logger.warning("Redis unavailable (%s); falling back to InMemoryFrameStore.", exc)
    _default_store = InMemoryFrameStore()
    return _default_store
