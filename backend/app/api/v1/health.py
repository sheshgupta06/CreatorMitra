"""Liveness and dependency readiness endpoints."""

from fastapi import APIRouter, status
from fastapi.responses import JSONResponse

from app.core.config import get_settings
from app.core.logging import get_logger
from app.core.redis_client import ping_redis
from app.database.session import check_database_health
from app.schemas.common import HealthResponse, ReadinessChecks, ReadinessResponse

router = APIRouter(tags=["health"])
logger = get_logger(__name__)


async def check_redis_health(redis_url: str) -> bool:
    """Verify Redis connectivity via PING using managed Redis pool helpers."""
    return await ping_redis(redis_url)


@router.get("/health", response_model=HealthResponse, status_code=status.HTTP_200_OK)
async def health_liveness() -> HealthResponse:
    """Lightweight liveness probe with no external dependencies."""
    settings = get_settings()
    return HealthResponse(
        status="ok",
        service="creatormitra-api",
        environment=settings.app_env,
    )


@router.get(
    "/health/ready",
    response_model=ReadinessResponse,
    responses={status.HTTP_503_SERVICE_UNAVAILABLE: {"model": ReadinessResponse}},
)
async def health_readiness() -> JSONResponse:
    """Readiness probe verifying PostgreSQL and Redis connectivity."""
    settings = get_settings()

    db_ok = False
    try:
        db_ok = await check_database_health()
    except Exception as exc:
        logger.warning("readiness_database_unavailable", exc_type=type(exc).__name__)

    redis_ok = False
    try:
        redis_ok = await check_redis_health(settings.redis_url)
    except Exception as exc:
        logger.warning("readiness_redis_unavailable", exc_type=type(exc).__name__)

    is_ready = db_ok and redis_ok
    payload = ReadinessResponse(
        status="ready" if is_ready else "degraded",
        checks=ReadinessChecks(
            database="ok" if db_ok else "unavailable",
            redis="ok" if redis_ok else "unavailable",
        ),
    )
    return JSONResponse(
        status_code=status.HTTP_200_OK if is_ready else status.HTTP_503_SERVICE_UNAVAILABLE,
        content=payload.model_dump(),
    )
