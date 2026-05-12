"""api-gateway: публичный REST API.

Модули регистрируют свои REST-роутеры; api-gateway проксирует/вызывает
внутренние gRPC-сервисы через клиенты.

В Фазе 1 это пока тонкий каркас: middleware, /healthz, /readyz, /openapi.
Реальные роутеры будут подключены по мере появления модулей.
"""

from __future__ import annotations

from contextlib import asynccontextmanager
from typing import TYPE_CHECKING

from fastapi import FastAPI
from starlette.middleware.cors import CORSMiddleware

from mediqueue.common.db import create_engine, dispose_engine
from mediqueue.common.errors import register_exception_handlers
from mediqueue.common.logging import get_logger
from mediqueue.common.middleware import RequestIDMiddleware
from mediqueue.common.redis import close_redis, create_redis
from mediqueue.config import Settings, get_settings
from mediqueue.runtime._granian import serve_asgi
from mediqueue.runtime._health import build_health_router

if TYPE_CHECKING:
    from collections.abc import AsyncIterator

log = get_logger("mediqueue.api_gateway")


def create_app(settings: Settings) -> FastAPI:
    engine = create_engine(settings)
    redis_client = create_redis(settings)

    @asynccontextmanager
    async def lifespan(_: FastAPI) -> AsyncIterator[None]:
        log.info("api_gateway_started")
        try:
            yield
        finally:
            log.info("api_gateway_shutting_down")
            await dispose_engine(engine)
            await close_redis(redis_client)
            log.info("api_gateway_stopped")

    app = FastAPI(
        title="MediQueue API",
        version=settings.app_version,
        openapi_url="/api/openapi.json",
        docs_url="/api/docs",
        redoc_url="/api/redoc",
        lifespan=lifespan,
    )

    # Middleware
    app.add_middleware(RequestIDMiddleware)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins_list,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
        expose_headers=["X-Request-ID"],
    )

    # Exception handlers
    register_exception_handlers(app)

    # Health endpoints (без префикса /api)
    app.include_router(build_health_router(engine=engine, redis_client=redis_client))

    # TODO: подключать REST-роутеры модулей по мере появления:
    # app.include_router(auth_router, prefix="/api/auth", tags=["auth"])
    # app.include_router(doctors_router, prefix="/api/doctors", tags=["doctors"])
    # ...

    return app


# Granian подхватывает этот модуль-level app по строке target.
app = create_app(get_settings())


def run(settings: Settings) -> None:
    serve_asgi(
        target="mediqueue.runtime.api_gateway:app",
        settings=settings,
        port=settings.http_port,
    )
