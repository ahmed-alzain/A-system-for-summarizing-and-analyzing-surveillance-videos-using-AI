from __future__ import annotations

import time
from unittest.mock import ANY, MagicMock, patch

import pytest
from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import JSONResponse

from apps.api.app.security import (
    AuthRateLimitMiddleware,
    TokenBucket,
    _client_ip,
    _parse_rate_limit,
    check_rate_limit,
    register_exception_handlers,
    verify_api_key,
)


class TestVerifyApiKey:
    """Tests for API key authentication."""

    def test_no_key_configured_returns_none(self):
        with patch("apps.api.app.security.API_KEY", None):
            mock_request = MagicMock(spec=Request)
            result = verify_api_key(mock_request)
            assert result is None

    def test_missing_header_raises_401(self):
        with patch("apps.api.app.security.API_KEY", "secret-123"):
            mock_request = MagicMock(spec=Request)
            mock_request.headers = {}
            with pytest.raises(HTTPException) as exc:
                verify_api_key(mock_request)
            assert exc.value.status_code == 401
            assert "Missing" in exc.value.detail

    def test_invalid_key_raises_403(self):
        with patch("apps.api.app.security.API_KEY", "secret-123"):
            mock_request = MagicMock(spec=Request)
            mock_request.headers = {"X-API-Key": "wrong-key"}
            with pytest.raises(HTTPException) as exc:
                verify_api_key(mock_request)
            assert exc.value.status_code == 403
            assert "Invalid" in exc.value.detail

    def test_valid_key_succeeds(self):
        with patch("apps.api.app.security.API_KEY", "secret-123"):
            mock_request = MagicMock(spec=Request)
            mock_request.headers = {"X-API-Key": "secret-123"}
            result = verify_api_key(mock_request)
            assert result == "secret-123"


class TestTokenBucket:
    """Tests for the token bucket rate limiter."""

    def test_allows_initial_burst(self):
        bucket = TokenBucket(refill_rate=10, burst=5)
        for _ in range(5):
            assert bucket.consume() is True

    def test_blocks_after_burst(self):
        bucket = TokenBucket(refill_rate=10, burst=3)
        for _ in range(3):
            assert bucket.consume() is True
        assert bucket.consume() is False

    def test_refills_over_time(self):
        bucket = TokenBucket(refill_rate=10, burst=5)
        # Consume all tokens
        for _ in range(5):
            bucket.consume()
        # Wait enough for ~1 token to refill (0.12s * 10/s ≈ 1.2)
        time.sleep(0.12)
        # Should have ~1 token
        assert bucket.consume() is True  # Consume the single refilled token
        assert bucket.consume() is False  # No tokens left

    def test_cannot_exceed_burst(self):
        bucket = TokenBucket(refill_rate=100, burst=5)
        time.sleep(1)
        # Even after 1 second, should only have burst
        for _ in range(5):
            assert bucket.consume() is True
        assert bucket.consume() is False


class TestParseRateLimit:
    """Tests for rate limit rule parsing."""

    def test_parses_per_minute(self):
        refill, burst = _parse_rate_limit("30/minute")
        assert burst == 30
        assert refill == pytest.approx(0.5, rel=0.01)  # 30/60 = 0.5

    def test_parses_per_second(self):
        refill, burst = _parse_rate_limit("5/second")
        assert burst == 5
        assert refill == 5.0

    def test_parses_per_hour(self):
        refill, burst = _parse_rate_limit("100/hour")
        assert burst == 100
        assert refill == pytest.approx(100 / 3600, rel=0.01)

    def test_invalid_rule_falls_back(self):
        refill, burst = _parse_rate_limit("invalid")
        assert burst == 30
        assert refill == 1.0


class TestClientIP:
    """Tests for client IP extraction."""

    def test_uses_forwarded_for(self):
        mock_request = MagicMock(spec=Request)
        mock_request.headers = {"X-Forwarded-For": "203.0.113.1, 10.0.0.1"}
        assert _client_ip(mock_request) == "203.0.113.1"

    def test_falls_back_to_client_host(self):
        mock_request = MagicMock(spec=Request)
        mock_request.headers = {}
        mock_request.client.host = "192.168.1.1"
        assert _client_ip(mock_request) == "192.168.1.1"

    def test_unknown_when_no_info(self):
        mock_request = MagicMock(spec=Request)
        mock_request.headers = {}
        mock_request.client = None
        assert _client_ip(mock_request) == "unknown"


class TestCheckRateLimit:
    """Tests for the rate limit check."""

    def test_passes_when_disabled(self):
        with patch("apps.api.app.security.RATE_LIMIT_ENABLED", False):
            mock_request = MagicMock(spec=Request)
            result = check_rate_limit(mock_request)  # Should return None
            assert result is None

    def test_blocks_after_limit_exceeded(self):
        """Verify that after exhausting the burst, additional requests are blocked.

        The default config gives 30 tokens so we consume 31 to trigger rejection.
        check_rate_limit now returns a JSONResponse (status 429) instead of raising
        HTTPException so that BaseHTTPMiddleware doesn't swallow the status code.
        """
        with patch("apps.api.app.security.RATE_LIMIT_ENABLED", True):
            mock_request = MagicMock(spec=Request)
            mock_request.headers = {}
            mock_request.client.host = "10.0.0.2"

            # Consume all tokens (burst is 30 by default)
            for _ in range(30):
                check_rate_limit(mock_request)

            # The 31st call should return a 429 JSONResponse
            result = check_rate_limit(mock_request)
            assert isinstance(result, JSONResponse)
            assert result.status_code == 429


class TestExceptionHandlers:
    """Tests for global exception handlers."""

    def test_registers_handlers(self):
        app = FastAPI()
        register_exception_handlers(app)
        # Verify handlers are registered
        assert len(app.exception_handlers) >= 2  # HTTPException + generic


class TestAuthRateLimitMiddleware:
    """Tests for the combined auth + rate limit middleware."""

    def test_skips_health_endpoint(self):
        app = FastAPI()
        app.add_middleware(AuthRateLimitMiddleware)

        @app.get("/health")
        def health():
            return {"status": "ok"}

        from fastapi.testclient import TestClient

        client = TestClient(app)
        response = client.get("/health")
        assert response.status_code == 200

    def test_allows_request_with_valid_key(self):
        app = FastAPI()
        app.add_middleware(AuthRateLimitMiddleware)

        @app.get("/test")
        def test():
            return {"ok": True}

        with patch("apps.api.app.security.API_KEY", "valid-key"):
            from fastapi.testclient import TestClient

            client = TestClient(app)
            response = client.get("/test", headers={"X-API-Key": "valid-key"})
            assert response.status_code == 200

    def test_rate_limit_exempt_prefix_bypasses_limiter(self):
        """Paths under /ai/crowd-count/live should bypass rate limiting."""
        app = FastAPI()
        app.add_middleware(AuthRateLimitMiddleware)

        @app.get("/ai/crowd-count/live/count")
        def live_count():
            return {"count": 0}

        from fastapi.testclient import TestClient

        client = TestClient(app)
        # Make many requests — none should be rate-limited
        for _ in range(50):
            response = client.get("/ai/crowd-count/live/count")
            assert response.status_code == 200, f"Got {response.status_code} on poll request"
