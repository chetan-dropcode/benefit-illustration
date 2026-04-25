"""app/main.py — FastAPI application entry point."""
from __future__ import annotations

import logging
import time

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

# ── Import routers AFTER app is defined to avoid circular imports ──────────
from app.api import auth, policy
from app.core.config import get_settings

settings = get_settings()

logging.basicConfig(
    level=settings.LOG_LEVEL,
    format="%(asctime)s %(levelname)s %(name)s — %(message)s",
)
logger = logging.getLogger(__name__)

# ── Create the FastAPI app ─────────────────────────────────────────────────
app = FastAPI(
    title="Benefit Illustration Module",
    description=(
        "Insurance benefit illustration API.\n\n"
        "All endpoints except /auth/register and /auth/login require a JWT Bearer token."
    ),
    version="1.0.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.middleware("http")
async def log_requests(request: Request, call_next):
    start = time.perf_counter()
    response = await call_next(request)
    ms = round((time.perf_counter() - start) * 1000, 2)
    logger.info(
        "%s %s → %d (%sms)",
        request.method, request.url.path, response.status_code, ms,
    )
    return response


@app.exception_handler(Exception)
async def global_exception_handler(request: Request, exc: Exception):
    logger.error("Unhandled error on %s: %s", request.url.path, exc, exc_info=True)
    return JSONResponse(
        status_code=500,
        content={"detail": "Internal server error."},
    )


app.include_router(auth.router)
app.include_router(policy.router)


@app.get("/health", include_in_schema=False)
def health():
    return {"status": "ok", "version": "1.0.0"}


@app.get("/", include_in_schema=False)
def root():
    return {"message": "Benefit Illustration API — visit /docs for Swagger UI."}