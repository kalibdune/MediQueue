"""api-gateway: публичный REST API.

Роутеры вызывают внутренние gRPC-сервисы через клиенты, хранящиеся в app.state.
JWT проверяется локально (decode_jwt) — gRPC-хоп на AuthService только для
Register/Login/Refresh/Logout/GetMe.
"""

from __future__ import annotations

from contextlib import asynccontextmanager
from typing import TYPE_CHECKING

from fastapi import FastAPI
from prometheus_fastapi_instrumentator import Instrumentator
from starlette.middleware.cors import CORSMiddleware

from mediqueue.common.errors import register_exception_handlers
from mediqueue.common.grpc_clients import (
    AdminClient,
    AppointmentClient,
    AuthClient,
    ScheduleClient,
    UserClient,
)
from mediqueue.common.logging import get_logger
from mediqueue.common.middleware import RequestIDMiddleware
from mediqueue.config import Settings, get_settings
from mediqueue.modules.admin.presentation.router import router as admin_router
from mediqueue.modules.appointments.presentation.router import (
    router as appointments_router,
)
from mediqueue.modules.auth.presentation.router import router as auth_router
from mediqueue.modules.schedule.presentation.router import router as schedule_router
from mediqueue.modules.users.presentation.router import router as users_router
from mediqueue.runtime._granian import serve_asgi
from mediqueue.runtime._health import build_health_router

if TYPE_CHECKING:
    from collections.abc import AsyncIterator

log = get_logger("mediqueue.api_gateway")


def create_app(settings: Settings) -> FastAPI:
    @asynccontextmanager
    async def lifespan(_: FastAPI) -> AsyncIterator[None]:
        auth_client = AuthClient(settings.auth_service_grpc_url)
        user_client = UserClient(settings.user_service_grpc_url)
        schedule_client = ScheduleClient(settings.schedule_service_grpc_url)
        appointment_client = AppointmentClient(settings.appointment_service_grpc_url)
        admin_client = AdminClient(settings.admin_service_grpc_url)

        _.state.auth_client = auth_client
        _.state.user_client = user_client
        _.state.schedule_client = schedule_client
        _.state.appointment_client = appointment_client
        _.state.admin_client = admin_client

        log.info(
            "api_gateway_started",
            grpc_clients=["auth", "user", "schedule", "appointment", "admin"],
        )
        try:
            yield
        finally:
            log.info("api_gateway_shutting_down")
            await auth_client.close()
            await user_client.close()
            await schedule_client.close()
            await appointment_client.close()
            await admin_client.close()
            log.info("api_gateway_stopped")

    app = FastAPI(
        title="MediQueue API",
        version=settings.app_version,
        openapi_url="/api/openapi.json",
        docs_url="/api/docs",
        redoc_url="/api/redoc",
        lifespan=lifespan,
    )

    app.add_middleware(RequestIDMiddleware)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins_list,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
        expose_headers=["X-Request-ID"],
    )

    register_exception_handlers(app)

    # Health (без /api-префикса, для load-balancer'а)
    from mediqueue.common.db import create_engine
    from mediqueue.common.redis import create_redis

    engine = create_engine(settings)
    redis_client = create_redis(settings)
    app.include_router(build_health_router(engine=engine, redis_client=redis_client))

    # Domain routers
    app.include_router(auth_router,         prefix="/api/auth")
    app.include_router(users_router,        prefix="/api/users")
    app.include_router(schedule_router,     prefix="/api/schedule")
    app.include_router(appointments_router, prefix="/api/appointments")
    app.include_router(admin_router,        prefix="/api/admin")

    # GET /metrics — Prometheus scrape endpoint (без /api/ префикса, как /healthz)
    Instrumentator(
        should_group_status_codes=False,
        excluded_handlers=["/metrics", "/healthz", "/readyz"],
    ).instrument(app).expose(app, endpoint="/metrics", include_in_schema=False)

    return app


app = create_app(get_settings())


def run(settings: Settings) -> None:
    serve_asgi(
        target="mediqueue.runtime.api_gateway:app",
        settings=settings,
        port=settings.http_port,
    )
