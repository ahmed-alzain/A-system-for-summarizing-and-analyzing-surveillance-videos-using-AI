from __future__ import annotations

import time
from collections import defaultdict

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import JSONResponse
from starlette.middleware.base import BaseHTTPMiddleware

from .config import API_KEY, API_KEY_NAME, RATE_LIMIT_DEFAULT, RATE_LIMIT_ENABLED


# ──────────────────────────────────────────────
# 1. API Key Authentication
# ──────────────────────────────────────────────


def verify_api_key(request: Request) -> str | None:
    """Extract and validate the API key from the request headers.

    Returns the key value on success, or raises 401 if the key is missing/invalid
    and an API key is configured.
    """
    if API_KEY is None:
        # Auth is disabled in development / when no key is set
        return None

    provided = request.headers.get(API_KEY_NAME)
    if provided is None:
        raise HTTPException(
            status_code=401,
            detail=f"Missing authentication header: {API_KEY_NAME}",
        )
    if provided != API_KEY:
        raise HTTPException(
            status_code=403,
            detail="Invalid API key",
        )
    return provided


# ──────────────────────────────────────────────
# 2. Token Bucket Rate Limiter
# ──────────────────────────────────────────────


class TokenBucket:
    """Per-client token bucket rate limiter.

    refill_rate  – tokens added per second.
    burst        – maximum accumulated tokens (bucket capacity).
    """

    def __init__(self, refill_rate: float, burst: int) -> None:
        self.refill_rate = refill_rate
        self.burst = burst
        self.tokens = float(burst)
        self.last_refill = time.monotonic()

    def consume(self, tokens: int = 1) -> bool:
        now = time.monotonic()
        elapsed = now - self.last_refill
        self.tokens = min(self.burst, self.tokens + elapsed * self.refill_rate)
        self.last_refill = now

        if self.tokens >= tokens:
            self.tokens -= tokens
            return True
        return False


def _parse_rate_limit(rule: str) -> tuple[float, int]:
    """Parse a rule like '30/minute' or '5/second' into (refill_rate, burst)."""
    parts = rule.split("/", 1)
    if len(parts) != 2:
        return 1.0, 30  # fallback

    try:
        count = int(parts[0])
    except ValueError:
        count = 30

    period = parts[1].strip().lower()
    if period in ("second", "seconds", "s"):
        divisor = 1.0
    elif period in ("minute", "minutes", "m"):
        divisor = 60.0
    elif period in ("hour", "hours", "h"):
        divisor = 3600.0
    else:
        divisor = 60.0

    return count / divisor, count


# Derive bucket parameters from config
_RATE_REFILL, _RATE_BURST = _parse_rate_limit(RATE_LIMIT_DEFAULT)
_buckets: dict[str, TokenBucket] = defaultdict(
    lambda: TokenBucket(_RATE_REFILL, _RATE_BURST)
)


def _client_ip(request: Request) -> str:
    """Extract client IP from request, with proxy support."""
    # Try X-Forwarded-For first (when behind a reverse proxy)
    forwarded = request.headers.get("X-Forwarded-For")
    if forwarded:
        return forwarded.split(",", 1)[0].strip()
    # Fall back to direct client IP
    if request.client:
        return request.client.host
    return "unknown"


def check_rate_limit(request: Request) -> JSONResponse | None:
    """Apply token-bucket rate limiting keyed by client IP.

    Returns a 429 JSONResponse when the bucket is empty, or None if OK.
    We return a response instead of raising HTTPException because
    ``BaseHTTPMiddleware`` catches exceptions thrown inside ``dispatch``
    and re-wraps them as 500 errors — the 429 status is lost.
    """
    if not RATE_LIMIT_ENABLED:
        return None

    client_ip = _client_ip(request)
    bucket = _buckets[client_ip]

    if not bucket.consume():
        return JSONResponse(
            status_code=429,
            content={"error": f"Rate limit exceeded ({RATE_LIMIT_DEFAULT}). Try again later.", "status_code": 429},
        )
    return None


# ──────────────────────────────────────────────
# 3. FastAPI Middleware
# ──────────────────────────────────────────────


class AuthRateLimitMiddleware(BaseHTTPMiddleware):
    """Combined middleware that applies auth + rate limiting to every request."""

    # Paths exempt from rate-limiting (high-frequency polling / streaming)
    _RATE_EXEMPT_PREFIXES = ("/ai/crowd-count/live",)

    async def dispatch(self, request: Request, call_next):
        # Skip health-check endpoints for simplicity
        path = request.url.path
        if (
            path in ("/health", "/health/")
            or path.startswith("/results/")
            or path.startswith("/uploads/")
            or path.startswith("/ai/tasks/")
            or any(path.startswith(pfx) for pfx in self._RATE_EXEMPT_PREFIXES)
        ):
            # Still apply API-key auth for exempt paths, just skip rate-limit
            verify_api_key(request)
            return await call_next(request)

        verify_api_key(request)

        rate_response = check_rate_limit(request)
        if rate_response is not None:
            return rate_response

        return await call_next(request)


# ──────────────────────────────────────────────
# 4. Global Exception Handlers
# ──────────────────────────────────────────────


def register_exception_handlers(app: FastAPI) -> None:
    """Attach custom JSON exception handlers to the FastAPI app."""

    @app.exception_handler(HTTPException)
    async def http_exception_handler(request: Request, exc: HTTPException):
        return JSONResponse(
            status_code=exc.status_code,
            content={"error": exc.detail, "status_code": exc.status_code},
        )

    @app.exception_handler(Exception)
    async def generic_exception_handler(request: Request, exc: Exception):
        return JSONResponse(
            status_code=500,
            content={
                "error": "Internal server error",
                "detail": str(exc) if __debug__ else None,
                "status_code": 500,
            },
        )



