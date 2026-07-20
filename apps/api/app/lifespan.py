from __future__ import annotations

import logging
import logging.config
from contextlib import asynccontextmanager
from pathlib import Path
from typing import AsyncGenerator

import yaml
from fastapi import FastAPI
from loguru import logger

from .config import DATA_DIR, RESULTS_DIR, UPLOADS_DIR


def _setup_logging() -> None:
    """Load logging configuration from YAML and ensure the logs directory exists."""
    config_path = Path(__file__).resolve().parents[2] / "ai" / "config" / "logging_config.yaml"
    logs_dir = Path("logs")
    logs_dir.mkdir(parents=True, exist_ok=True)

    if config_path.exists():
        try:
            with open(config_path, encoding="utf-8") as f:
                config = yaml.safe_load(f)
            logging.config.dictConfig(config)
            logger.info("Logging configured from {}", config_path)
        except Exception as exc:
            logger.warning(f"Could not load logging config: {exc}")
    else:
        logging.basicConfig(
            level=logging.INFO,
            format="[%(asctime)s] %(levelname)-8s | %(message)s",
        )
        logger.info("Logging configured with basic fallback")


def _startup_banner() -> None:
    """Print a startup banner with key configuration details."""
    from .security import API_KEY, RATE_LIMIT_DEFAULT, RATE_LIMIT_ENABLED
    from .config import MAX_UPLOAD_SIZE_MB

    logger.info("Surveillance Video AI API is starting up...")
    logger.info("Results directory: {}", RESULTS_DIR)
    logger.info("Uploads directory: {}", UPLOADS_DIR)
    if RESULTS_DIR.exists():
        result_count = len(list(RESULTS_DIR.iterdir()))
        logger.info("Existing results: {} videos", result_count)

    if API_KEY:
        logger.info("API Key authentication is ENABLED")
    else:
        logger.info("API Key authentication is DISABLED (set SURVEILLANCE_API_KEY to enable)")
    if RATE_LIMIT_ENABLED:
        logger.info("Rate limiting is ENABLED ({})", RATE_LIMIT_DEFAULT)
    else:
        logger.info("Rate limiting is DISABLED")
    logger.info("Max upload size: {} MB", MAX_UPLOAD_SIZE_MB)


@asynccontextmanager
async def app_lifespan(_: FastAPI) -> AsyncGenerator:
    # ── Startup ──
    RESULTS_DIR.mkdir(parents=True, exist_ok=True)
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    UPLOADS_DIR.mkdir(parents=True, exist_ok=True)

    _setup_logging()
    _startup_banner()

    logger.info("Application startup complete -- ready to serve requests.")

    yield

    # ── Shutdown ──
    logger.info("Application shutting down.")
