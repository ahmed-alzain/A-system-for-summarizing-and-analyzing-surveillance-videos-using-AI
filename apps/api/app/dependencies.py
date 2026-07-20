from __future__ import annotations

from fastapi import Depends, Header, HTTPException

from .config import API_KEY, API_KEY_NAME, DEFAULT_SUMMARIZATION_CONFIG


def get_default_summarization_config() -> dict:
    return DEFAULT_SUMMARIZATION_CONFIG.copy()


def verify_api_key_dependency(x_api_key: str = Header(None, alias="X-API-Key")) -> None:
    """Optional dependency that validates the API key on specific endpoints.

    Use as a FastAPI Dependency for routes that need protection:
        @router.post("/summarize", dependencies=[Depends(verify_api_key_dependency)])
    """
    if API_KEY is None:
        return  # Auth disabled
    if x_api_key is None:
        raise HTTPException(status_code=401, detail=f"Missing header: {API_KEY_NAME}")
    if x_api_key != API_KEY:
        raise HTTPException(status_code=403, detail="Invalid API key")
