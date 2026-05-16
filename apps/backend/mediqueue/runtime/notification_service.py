"""notification-service: WebSocket live-уведомления через Redis Pub/Sub.

Поток:
  1. Клиент подключается: GET /ws/notifications?token=<access_token>
  2. Сервис верифицирует JWT локально → получает user_id.
  3. Подписывается на Redis Pub/Sub канал mediqueue:notifications:{user_id}.
  4. Пересылает сообщения клиенту по мере поступления.
  5. При дисконнекте — отписывается от канала.

Worker публикует в тот же канал когда обрабатывает outbox-события.
"""

from __future__ import annotations

import asyncio
from contextlib import asynccontextmanager
from typing import TYPE_CHECKING

from fastapi import FastAPI, Query, WebSocket, WebSocketDisconnect

from mediqueue.common.errors import AuthenticationError, register_exception_handlers
from mediqueue.common.logging import get_logger
from mediqueue.common.middleware import RequestIDMiddleware
from mediqueue.common.redis import close_redis, create_redis
from mediqueue.common.security.jwt import decode_jwt
from mediqueue.config import Settings, get_settings
from mediqueue.runtime._granian import serve_asgi
from mediqueue.runtime._health import build_health_router

if TYPE_CHECKING:
    from collections.abc import AsyncIterator

    from redis.asyncio import Redis

log = get_logger("mediqueue.notifications")

REDIS_CHANNEL_PREFIX = "mediqueue:notifications:"


def create_app(settings: Settings) -> FastAPI:
    redis_client: Redis = create_redis(settings)

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        app.state.redis = redis_client
        log.info("notification_service_started")
        try:
            yield
        finally:
            log.info("notification_service_shutting_down")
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

    from mediqueue.common.db import create_engine

    engine = create_engine(settings)
    app.include_router(build_health_router(engine=engine, redis_client=redis_client))

    @app.websocket("/ws/notifications")
    async def ws_notifications(
        websocket: WebSocket,
        token: str = Query(..., description="JWT access token"),
    ) -> None:
        # Аутентификация до accept() — неверный токен = close без upgrade.
        try:
            payload = decode_jwt(token, settings=get_settings(), expected_type="access")
        except AuthenticationError:
            await websocket.close(code=4001, reason="Invalid token")
            return

        await websocket.accept()
        user_id = payload.sub
        channel = f"{REDIS_CHANNEL_PREFIX}{user_id}"
        log.info("ws_connected", user_id=user_id)

        redis: Redis = websocket.app.state.redis
        pubsub = redis.pubsub()
        await pubsub.subscribe(channel)

        try:
            await _relay(pubsub, websocket)
        except WebSocketDisconnect:
            pass
        finally:
            await pubsub.unsubscribe(channel)
            # redis-py 5.x runtime-aliased close() → aclose() для совместимости
            # с asynccontextmanager, но в .pyi обнажён только sync close().
            # Pylance ругается на attribute access → явный type: ignore.
            await pubsub.aclose()  # type: ignore[attr-defined]
            log.info("ws_disconnected", user_id=user_id)

    return app


async def _relay(pubsub, websocket: WebSocket) -> None:
    """Пересылает Redis Pub/Sub сообщения в WebSocket.

    Опрашивает Pub/Sub с таймаутом 1 с, чтобы не блокировать
    обнаружение дисконнекта от клиента.
    """
    while True:
        message = await pubsub.get_message(ignore_subscribe_messages=True, timeout=1.0)
        if message is not None and message["type"] == "message":
            await websocket.send_text(message["data"])
            continue

        # Проверяем, жив ли клиент: пытаемся получить ping/pong.
        try:
            await asyncio.wait_for(websocket.receive_bytes(), timeout=0.001)
        except asyncio.TimeoutError:
            pass
        except WebSocketDisconnect:
            return
        except Exception:  # noqa: BLE001
            return


app = create_app(get_settings())


def run(settings: Settings) -> None:
    serve_asgi(
        target="mediqueue.runtime.notification_service:app",
        settings=settings,
        port=settings.ws_port,
    )
