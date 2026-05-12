"""notification-service: WebSocket-сервер для live-уведомлений + gRPC publish.

В Фазе 1 — только HTTP-роль с /healthz на ws_port. WS endpoint и Redis Pub/Sub
fan-out появятся в Фазе 6.
"""

from __future__ import annotations

from contextlib import asynccontextmanager
from typing import TYPE_CHECKING

from fastapi import FastAPI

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

log = get_logger("mediqueue.notifications")


def create_app(settings: Settings) -> FastAPI:
    engine = create_engine(settings)
    redis_client = create_redis(settings)

    @asynccontextmanager
    async def lifespan(_: FastAPI) -> AsyncIterator[None]:
        log.info("notification_service_started")
        try:
            yield
        finally:
            log.info("notification_service_shutting_down")
            await dispose_engine(engine)
            await close_redis(redis_client)

    app = FastAPI(
        title="MediQueue Notifications",
        version=settings.app_version,
        openapi_url=None,
        docs_url=None,
        lifespan=lifespan,
    )
    app.add_middleware(RequestIDMiddleware)
    register_exception_handlers(app)
    app.include_router(build_health_router(engine=engine, redis_client=redis_client))

    # TODO Phase 6: WebSocket endpoint /ws/notifications
    # TODO Phase 6: подписка на Redis Pub/Sub и fan-out по user_id

    return app


app = create_app(get_settings())


def run(settings: Settings) -> None:
    # WS port (HTTP_PORT для notification-service = 8001)
    serve_asgi(
        target="mediqueue.runtime.notification_service:app",
        settings=settings,
        port=settings.ws_port,
    )
