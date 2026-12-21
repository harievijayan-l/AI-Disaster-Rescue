"""Security response headers and sliding-window auth rate limiting middleware."""

from collections import defaultdict, deque
import threading
import time

from fastapi import Request, status
from fastapi.responses import JSONResponse
from starlette.middleware.base import BaseHTTPMiddleware

from app.core.config import get_settings

RATE_LIMITED_PATHS = frozenset(
    {
        "/api/auth/login",
        "/api/auth/register",
        "/api/v1/auth/login",
        "/api/v1/auth/register",
    }
)


class SlidingWindowRateLimiter:
    """Thread-safe in-memory sliding-window rate limiter keyed by client IP and path."""

    def __init__(self) -> None:
        self._hits: dict[str, deque[float]] = defaultdict(deque)
        self._lock = threading.Lock()

    def reset(self) -> None:
        with self._lock:
            self._hits.clear()

    def allow(self, key: str, limit: int, window_seconds: float = 60.0) -> bool:
        if limit <= 0:
            return True
        now = time.monotonic()
        cutoff = now - window_seconds
        with self._lock:
            bucket = self._hits[key]
            while bucket and bucket[0] < cutoff:
                bucket.popleft()
            if len(bucket) >= limit:
                return False
            bucket.append(now)
            return True


auth_rate_limiter = SlidingWindowRateLimiter()


class SecurityHeadersAndRateLimitMiddleware(BaseHTTPMiddleware):
    """Attach hardened security headers and rate-limit login/register endpoints."""

    async def dispatch(self, request: Request, call_next):
        settings_provider = request.app.dependency_overrides.get(get_settings, get_settings)
        settings = settings_provider()
        limit = getattr(settings, "rate_limit_auth_per_minute", 60)

        if request.method.upper() == "POST" and request.url.path in RATE_LIMITED_PATHS:
            client_ip = request.client.host if request.client else "unknown"
            key = f"{client_ip}:{request.url.path}"
            if not auth_rate_limiter.allow(key, limit=limit, window_seconds=60.0):
                return JSONResponse(
                    status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                    content={"detail": "Too many authentication requests. Please retry shortly."},
                    headers={"Retry-After": "60"},
                )

        response = await call_next(request)
        response.headers.setdefault("X-Content-Type-Options", "nosniff")
        response.headers.setdefault("X-Frame-Options", "DENY")
        response.headers.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
        response.headers.setdefault(
            "Permissions-Policy",
            "geolocation=(), microphone=(), camera=()",
        )
        return response
