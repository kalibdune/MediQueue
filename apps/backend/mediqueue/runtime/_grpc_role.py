"""Общий каркас запуска gRPC-роли (auth/user/schedule/appointment/admin)."""

from __future__ import annotations

import asyncio
from collections.abc import Awaitable, Callable
from typing import TYPE_CHECKING

from mediqueue.common.db import create_engine, create_session_factory, dispose_engine
from mediqueue.common.grpc_utils import build_grpc_server, enable_reflection
from mediqueue.common.grpc_utils.server import mark_not_serving, mark_serving
from mediqueue.common.lifecycle import ShutdownEvent, run_with_graceful_shutdown
from mediqueue.common.logging import get_logger
from mediqueue.common.metrics import start_metrics_server
from mediqueue.common.redis import close_redis, create_redis

if TYPE_CHECKING:
    from grpc.aio import Server
    from grpc_health.v1.health import HealthServicer
    from sqlalchemy.ext.asyncio import AsyncEngine, async_sessionmaker

    from mediqueue.config import Settings


RegisterServicesFn = Callable[
    ["Server", "Settings", "async_sessionmaker"],
    Awaitable[list[str]],
]


def run_grpc_role(
    *,
    settings: Settings,
    role_name: str,
    register_services: RegisterServicesFn,
) -> None:
    """Стандартный flow gRPC-роли:

    1) подключиться к PG и Redis;
    2) построить grpc.aio.server с health/reflection;
    3) вызвать register_services(server, settings, session_factory) — там
       регистрируются доменные сервисы;
    4) запустить server, дождаться сигнала, остановить graceful.
    """
    log = get_logger(f"mediqueue.{role_name}")

    async def _serve(shutdown: ShutdownEvent) -> None:
        engine: AsyncEngine = create_engine(settings)
        session_factory = create_session_factory(engine)
        redis_client = create_redis(settings)

        # HTTP-эндпоинт /metrics на отдельном порту — для Prometheus scrape'а
        # gRPC-метрик (grpc_server_handled_total и т.д.).
        start_metrics_server(settings.metrics_port)

        server, health_servicer = build_grpc_server(port=settings.grpc_port)
        service_names = await register_services(server, settings, session_factory)
        enable_reflection(server, service_names)

        await server.start()
        await mark_serving(health_servicer)
        log.info(
            "grpc_role_started",
            role=role_name,
            port=settings.grpc_port,
            services=service_names,
        )

        async def _cleanup() -> None:
            log.info("grpc_role_stopping", role=role_name)
            await mark_not_serving(health_servicer)
            await server.stop(grace=settings.shutdown_timeout_seconds)
            await dispose_engine(engine)
            await close_redis(redis_client)
            log.info("grpc_role_stopped", role=role_name)

        try:
            await shutdown.wait()
        finally:
            await _cleanup()

    asyncio.run(
        run_with_graceful_shutdown(
            serve=_serve,
            shutdown_timeout=settings.shutdown_timeout_seconds + 5,
        )
    )
