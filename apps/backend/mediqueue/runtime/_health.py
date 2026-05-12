"""Общие /healthz и /readyz роуты для всех HTTP-ролей."""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

from fastapi import APIRouter, status
from fastapi.responses import JSONResponse

if TYPE_CHECKING:
    from redis.asyncio import Redis
    from sqlalchemy.ext.asyncio import AsyncEngine


def build_health_router(
    *,
    engine: AsyncEngine | None = None,
    redis_client: Redis | None = None,
) -> APIRouter:
    """Возвращает роутер с /healthz и /readyz.

    /healthz — liveness: процесс жив (всегда 200, пока сервер отвечает).
    /readyz — readiness: проверяет, что PG и Redis отвечают.
    """
    router = APIRouter()

    @router.get("/healthz", tags=["health"])
    async def healthz() -> dict[str, str]:
        return {"status": "ok"}

    @router.get("/readyz", tags=["health"])
    async def readyz() -> JSONResponse:
        checks: dict[str, Any] = {}

        if engine is not None:
            try:
                async with engine.connect() as conn:
                    await conn.exec_driver_sql("SELECT 1")
                checks["postgres"] = "ok"
            except Exception as e:  # noqa: BLE001
                checks["postgres"] = f"error: {e!s}"

        if redis_client is not None:
            try:
                await redis_client.ping()
                checks["redis"] = "ok"
            except Exception as e:  # noqa: BLE001
                checks["redis"] = f"error: {e!s}"

        all_ok = all(v == "ok" for v in checks.values())
        return JSONResponse(
            status_code=status.HTTP_200_OK if all_ok else status.HTTP_503_SERVICE_UNAVAILABLE,
            content={"status": "ok" if all_ok else "degraded", "checks": checks},
        )

    return router
