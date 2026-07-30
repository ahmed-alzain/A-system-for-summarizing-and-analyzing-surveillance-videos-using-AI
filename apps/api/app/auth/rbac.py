from __future__ import annotations

from fastapi import HTTPException, Request, status
from starlette.middleware.base import BaseHTTPMiddleware

from apps.api.app.auth.database import SessionLocal
from apps.api.app.auth.models import User
from apps.api.app.auth.utils import verify_token

# Paths that don't require authentication
PUBLIC_PATHS = {
    "/health", "/health/",
    "/auth/login", "/auth/register", "/auth/refresh",
    "/docs", "/redoc", "/openapi.json",
}


class AuthMiddleware(BaseHTTPMiddleware):
    """Middleware that attaches the current user to request.state if authenticated.

    This is optional — it doesn't block unauthenticated requests.
    For route-level protection, use the `get_current_user` / `require_role` dependencies.
    """

    async def dispatch(self, request: Request, call_next):
        # Skip public paths and static files
        path = request.url.path
        if path in PUBLIC_PATHS or path.startswith(("/results/", "/uploads/")):
            return await call_next(request)

        # Try to extract user from Authorization header
        auth_header = request.headers.get("Authorization", "")
        if auth_header.startswith("Bearer "):
            token = auth_header[7:]
            payload = verify_token(token)
            if payload:
                user_id = payload.get("sub")
                if user_id:
                    db = SessionLocal()
                    try:
                        user = db.query(User).filter(User.id == user_id, User.is_active == True).first()
                        if user:
                            request.state.current_user = user
                    finally:
                        db.close()

        response = await call_next(request)
        return response
