"""Small in-memory limiter. Enough for one server process; use Redis if you run several."""
import threading
import time

from app.core.errors import AppError


class RateLimiter:
    def __init__(self, limit: int, window_seconds: int):
        self.limit, self.window = limit, window_seconds
        self._hits: dict[str, list[float]] = {}
        self._lock = threading.Lock()

    def hit(self, key: str) -> None:
        now = time.monotonic()
        with self._lock:
            if len(self._hits) > 10_000:  # drop stale keys so memory stays bounded
                self._hits = {k: v for k, v in self._hits.items() if now - v[-1] < self.window}
            recent = [t for t in self._hits.get(key, []) if now - t < self.window]
            if len(recent) >= self.limit:
                raise AppError(429, "too_many_attempts", "Too many attempts. Wait a few minutes and try again.")
            recent.append(now)
            self._hits[key] = recent

    def reset(self, key: str | None = None) -> None:
        with self._lock:
            self._hits.clear() if key is None else self._hits.pop(key, None)


login_limiter = RateLimiter(limit=8, window_seconds=300)
register_limiter = RateLimiter(limit=10, window_seconds=3600)
password_limiter = RateLimiter(limit=8, window_seconds=300)
