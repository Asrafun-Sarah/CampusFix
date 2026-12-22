"""Lightweight thread-safe sliding-window rate limiter & anti-spam helpers."""

from collections import defaultdict, deque
from functools import wraps
import threading
import time
from typing import Callable

from flask import abort, current_app, g, jsonify, request


class SlidingWindowRateLimiter:
    """In-memory per-key sliding-window rate limiter (no external service required).

    For multi-worker production deployments, replace or back this with Redis
    (e.g., Flask-Limiter + Redis storage) so counters are shared across workers.
    """

    def __init__(self) -> None:
        self._buckets: dict[str, deque[float]] = defaultdict(deque)
        self._lock = threading.Lock()

    def is_allowed(self, key: str, max_requests: int, window_seconds: int) -> tuple[bool, int]:
        now = time.monotonic()
        cutoff = now - window_seconds
        with self._lock:
            q = self._buckets[key]
            while q and q[0] <= cutoff:
                q.popleft()
            if len(q) >= max_requests:
                retry_after = max(1, int(window_seconds - (now - q[0])))
                return False, retry_after
            q.append(now)
            return True, 0

    def reset(self) -> None:
        with self._lock:
            self._buckets.clear()


rate_limiter = SlidingWindowRateLimiter()


def get_client_ip() -> str:
    """Return best-effort client IP address (respects ProxyFix when configured)."""
    forwarded = request.headers.get("X-Forwarded-For", "").split(",")[0].strip()
    if forwarded and current_app.config.get("TRUST_PROXY", False):
        return forwarded
    return request.remote_addr or "unknown"


def rate_limit(
    bucket: str,
    max_requests: int,
    window_seconds: int,
    *,
    by_user: bool = False,
    methods: tuple[str, ...] = ("POST",),
) -> Callable:
    """Decorator to throttle repeated requests per IP (or per authenticated user)."""

    def decorator(view: Callable) -> Callable:
        @wraps(view)
        def wrapped(*args, **kwargs):
            if current_app.config.get("TESTING") and not current_app.config.get("RATELIMIT_ENABLED_IN_TESTS", False):
                return view(*args, **kwargs)
            if methods and request.method not in methods:
                return view(*args, **kwargs)

            identity = f"u:{g.user['id']}" if by_user and g.get("user") else f"ip:{get_client_ip()}"
            key = f"{bucket}:{identity}"
            allowed, retry_after = rate_limiter.is_allowed(key, max_requests, window_seconds)
            if not allowed:
                msg = f"Too many requests. Please wait {retry_after} seconds and try again."
                if request.path.startswith("/api/"):
                    resp = jsonify({"error": msg, "retry_after": retry_after})
                    resp.status_code = 429
                    resp.headers["Retry-After"] = str(retry_after)
                    return resp
                abort(429, description=msg)
            return view(*args, **kwargs)

        return wrapped

    return decorator


def is_honeypot_triggered(field_name: str = "website") -> bool:
    """Return True if a hidden anti-bot honeypot field was populated."""
    return bool((request.form.get(field_name) or "").strip())
