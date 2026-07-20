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
    version="0.2.0",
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
# Auth & Rate Limiting Middleware (second)
# ──────────────────────────────────────────────
app.add_middleware(AuthRateLimitMiddleware)

# ──────────────────────────────────────────────
# Global Exception Handlers
# ──────────────────────────────────────────────
register_exception_handlers(app)

# ──────────────────────────────────────────────
# Routers
# ──────────────────────────────────────────────
app.include_router(ai_router, prefix="/ai", tags=["ai"])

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

