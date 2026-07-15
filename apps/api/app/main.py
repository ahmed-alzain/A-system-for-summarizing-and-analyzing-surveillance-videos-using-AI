from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from apps.api.app.torch_runtime import bootstrap_cuda_environment
from apps.api.app.lifespan import app_lifespan
from apps.api.app.config import RESULTS_DIR, UPLOADS_DIR


bootstrap_cuda_environment()

from apps.api.features.ai.router import router as ai_router


app = FastAPI(
    title="Surveillance Video AI API",
    version="0.1.0",
    lifespan=app_lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000", "http://127.0.0.1:3000"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(ai_router, prefix="/ai", tags=["ai"])
app.mount("/results", StaticFiles(directory=RESULTS_DIR, check_dir=False), name="results")
app.mount("/uploads", StaticFiles(directory=UPLOADS_DIR, check_dir=False), name="uploads")


@app.get("/health")
def healthcheck() -> dict:
    return {"status": "ok"}
