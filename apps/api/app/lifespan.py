from contextlib import asynccontextmanager

from fastapi import FastAPI

from .config import DATA_DIR, RESULTS_DIR, UPLOADS_DIR


@asynccontextmanager
async def app_lifespan(_: FastAPI):
    RESULTS_DIR.mkdir(parents=True, exist_ok=True)
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    UPLOADS_DIR.mkdir(parents=True, exist_ok=True)
    yield
