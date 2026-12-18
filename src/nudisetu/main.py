"""FastAPI application entrypoint for NudiSetu."""

import logging
from contextlib import asynccontextmanager
from typing import Any, Dict

from fastapi import Depends, FastAPI, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from pydantic import BaseModel

from nudisetu.config import Settings, get_settings
from nudisetu.storage.database import check_database_health, close_engine

# Configure logging format
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] [%(name)s] %(message)s",
)
logger = logging.getLogger("nudisetu")


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application lifespan manager handling startup and shutdown events."""
    settings = get_settings()
    logger.info(
        "NudiSetu starting up (env=%s, host=%s, port=%d)",
        settings.environment,
        settings.host,
        settings.port,
    )
    yield
    logger.info("NudiSetu shutting down, releasing resources...")
    await close_engine()


app = FastAPI(
    title="NudiSetu Backend",
    description="Autonomous local-first Kannada/English voice AI qualification platform",
    version="0.1.0",
    lifespan=lifespan,
)

# Add CORS middleware for local development
settings = get_settings()
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_allowed_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


class HealthLiveResponse(BaseModel):
    """Schema for liveness probe response."""
    status: str
    service: str
    version: str


class HealthReadyResponse(BaseModel):
    """Schema for readiness probe response."""
    status: str
    database: str


@app.get(
    "/health/live",
    response_model=HealthLiveResponse,
    status_code=status.HTTP_200_OK,
    summary="Process Liveness Probe",
    description="Confirms that the FastAPI process is responsive. Does not check database connectivity.",
)
async def health_live() -> HealthLiveResponse:
    """Liveness probe: returns 200 immediately if process is running."""
    return HealthLiveResponse(
        status="alive",
        service="nudisetu",
        version="0.1.0",
    )


@app.get(
    "/health/ready",
    response_model=HealthReadyResponse,
    responses={
        200: {"description": "Service and database are healthy and ready to accept traffic"},
        503: {"description": "Database connectivity check failed; service not ready"},
    },
    summary="Readiness Probe",
    description="Executes a lightweight SELECT 1 database query to verify database connectivity.",
)
async def health_ready(
    settings: Settings = Depends(get_settings),
) -> JSONResponse:
    """Readiness probe: validates database connectivity via a lightweight ping."""
    is_db_ready = await check_database_health()
    if is_db_ready:
        return JSONResponse(
            status_code=status.HTTP_200_OK,
            content={"status": "ready", "database": "connected"},
        )
    return JSONResponse(
        status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
        content={"status": "degraded", "database": "disconnected"},
    )


# Mount internal development policy router
from nudisetu.policy.router import internal_policy_router
app.include_router(internal_policy_router)

# Mount streaming audio gateway router
from nudisetu.audio.router import audio_router
app.include_router(audio_router)


