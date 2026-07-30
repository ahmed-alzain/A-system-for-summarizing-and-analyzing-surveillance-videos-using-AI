from __future__ import annotations

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from apps.api.app.torch_runtime import bootstrap_cuda_environment
from apps.api.app.lifespan import app_lifespan
from apps.api.app.config import RESULTS_DIR, UPLOADS_DIR
from apps.api.app.security import (
    AuthRateLimitMiddleware,
    register_exception_handlers,
)


# ──────────────────────────────────────────────
# Early CUDA bootstrap (must run before torch imports)
# ──────────────────────────────────────────────
bootstrap_cuda_environment()

# ──────────────────────────────────────────────
# Imports that depend on torch (must come AFTER bootstrap)
# ──────────────────────────────────────────────
from apps.api.features.ai.router import router as ai_router


# ──────────────────────────────────────────────
# Application Factory
# ──────────────────────────────────────────────
app = FastAPI(
    title="Surveillance Video AI API",
    description="A system for summarizing and analyzing surveillance videos using AI — "
    "supports motion detection, crowd counting, video summarization, and live streaming.",
    version="0.3.0",
    lifespan=app_lifespan,
    contact={"name": "Surveillance AI Team"},
)

# ──────────────────────────────────────────────
# CORS Middleware (first – always allow through)
# ──────────────────────────────────────────────
app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:3000",
        "http://127.0.0.1:3000",
        "http://localhost:8000",
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ──────────────────────────────────────────────
# Global Exception Handlers
# ──────────────────────────────────────────────
register_exception_handlers(app)

# ──────────────────────────────────────────────
# Initialize Database (creates tables on startup)
# ──────────────────────────────────────────────
from apps.api.app.auth.database import init_db
init_db()

# ──────────────────────────────────────────────
# Routers
# ──────────────────────────────────────────────
app.include_router(ai_router, prefix="/ai", tags=["ai"])

# Auth & camera routers
from apps.api.app.auth.router import router as auth_router
from apps.api.app.cameras.router import router as cameras_router
app.include_router(auth_router)
app.include_router(cameras_router)

# Analytics router
from apps.api.app.analytics.router import router as analytics_router
app.include_router(analytics_router)

# Notifications WebSocket router
from apps.api.app.notifications.router import router as notifications_router
app.include_router(notifications_router)

# ──────────────────────────────────────────────
# Auth & Rate Limiting Middleware (after routers)
# ──────────────────────────────────────────────
app.add_middleware(AuthRateLimitMiddleware)

# ──────────────────────────────────────────────
# Static file mounts
# ──────────────────────────────────────────────
app.mount("/results", StaticFiles(directory=RESULTS_DIR, check_dir=False), name="results")
app.mount("/uploads", StaticFiles(directory=UPLOADS_DIR, check_dir=False), name="uploads")


# ──────────────────────────────────────────────
# Health-check endpoint
# ──────────────────────────────────────────────
@app.get("/health")
def healthcheck() -> dict:
    return {"status": "ok", "version": "0.2.0"}

