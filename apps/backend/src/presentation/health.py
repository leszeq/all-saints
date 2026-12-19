"""
Health check endpoints.

Provides liveness and readiness probes for Docker/Kubernetes.
No authentication required.
"""

from __future__ import annotations

from datetime import UTC, datetime

from fastapi import APIRouter, status
from fastapi.responses import JSONResponse

from src.core.config import settings
from src.infrastructure.ai.embeddings import get_embedding_service
from src.infrastructure.cache.redis_client import check_redis_connection
from src.infrastructure.db.session import check_db_connection

router = APIRouter(tags=["health"])


@router.get(
    "/health",
    summary="Liveness probe",
    description="Returns 200 if the application process is running.",
    responses={200: {"description": "Application is alive"}},
)
async def health_liveness() -> dict[str, object]:
    """
    Liveness probe.

    Returns basic application status without checking external dependencies.
    Used by Docker HEALTHCHECK and Kubernetes liveness probe.
    """
    return {
        "status": "alive",
        "app": settings.APP_NAME,
        "version": settings.APP_VERSION,
        "env": settings.APP_ENV,
        "timestamp": datetime.now(UTC).isoformat(),
    }


@router.get(
    "/health/ready",
    summary="Readiness probe",
    description="Returns 200 if all critical dependencies are healthy.",
    responses={
        200: {"description": "All dependencies healthy"},
        503: {"description": "One or more dependencies unavailable"},
    },
)
async def health_readiness() -> JSONResponse:
    """
    Readiness probe.

    Checks all critical dependencies (database, Redis).
    Returns 503 if any dependency is unavailable.
    Used by load balancers to route traffic away from unhealthy instances.
    """
    db_ok = await check_db_connection()
    redis_ok = await check_redis_connection()

    all_healthy = db_ok and redis_ok
    http_status = status.HTTP_200_OK if all_healthy else status.HTTP_503_SERVICE_UNAVAILABLE

    return JSONResponse(
        status_code=http_status,
        content={
            "status": "ready" if all_healthy else "unavailable",
            "timestamp": datetime.now(UTC).isoformat(),
            "checks": {
                "database": "ok" if db_ok else "error",
                "redis": "ok" if redis_ok else "error",
            },
        },
    )


@router.get(
    "/health/info",
    summary="Application info",
    description=(
        "Returns non-sensitive application metadata and deployed capability status. "
        "This endpoint does not probe external dependency health; use /health/ready for that."
    ),
)
async def health_info() -> dict[str, object]:
    """Report deployed capabilities separately from their old boolean projection."""
    embedding_provider = get_embedding_service().provider_name
    ai_search_enabled = embedding_provider != "disabled"

    capabilities: dict[str, dict[str, object]] = {
        "ai_search": {
            "implemented": True,
            "enabled": ai_search_enabled,
            "status": "configured" if ai_search_enabled else "provider_not_configured",
            "provider_health_checked": False,
        },
        "maps": {
            "implemented": False,
            "enabled": False,
            "status": "not_implemented",
        },
        "timeline": {
            "implemented": True,
            "enabled": True,
            "status": "available",
        },
        "exports": {
            "implemented": True,
            "enabled": True,
            "status": "available",
        },
    }
    # Keep the existing boolean keys for clients that consume the original
    # shape. The detailed capabilities object is authoritative; settings flags
    # remain available from the authenticated /api/v1/settings endpoint.
    features = {
        name: bool(capability["enabled"]) for name, capability in capabilities.items()
    }
    return {
        "app": settings.APP_NAME,
        "version": settings.APP_VERSION,
        "environment": settings.APP_ENV,
        "capabilities": capabilities,
        "features": features,
    }
