"""worker: Outbox processor.

Читает необработанные строки из events.outbox через FOR UPDATE SKIP LOCKED
и публикует их в Redis Pub/Sub канал mediqueue:notifications:{user_id}.
Notification-service подписывается и доставляет сообщения через WebSocket.
"""

from __future__ import annotations

import asyncio
import json
from typing import TYPE_CHECKING

from mediqueue.common.db import create_engine, create_session_factory, dispose_engine
from mediqueue.common.lifecycle import ShutdownEvent, run_with_graceful_shutdown
from mediqueue.common.logging import get_logger
from mediqueue.common.metrics import (
    OUTBOX_FAILED_TOTAL,
    OUTBOX_PROCESSED_TOTAL,
    start_metrics_server,
)
from mediqueue.common.redis import close_redis, create_redis
from mediqueue.modules.appointments.infrastructure.repository import OutboxRepository

if TYPE_CHECKING:
    from redis.asyncio import Redis
    from sqlalchemy.ext.asyncio import AsyncEngine, async_sessionmaker

    from mediqueue.config import Settings

log = get_logger("mediqueue.worker")

POLL_INTERVAL = 5.0
BATCH_SIZE = 100
REDIS_CHANNEL_PREFIX = "mediqueue:notifications:"


async def _process_batch(
    session_factory: async_sessionmaker,
    redis: Redis,
    outbox: OutboxRepository,
) -> int:
    """Обработать один batch. Возвращает кол-во обработанных событий."""
    processed = 0
    async with session_factory() as session:
        events = await outbox.fetch_unprocessed(session, limit=BATCH_SIZE)
        for event in events:
            try:
                user_id = event.payload.get("user_id")
                if user_id:
                    channel = f"{REDIS_CHANNEL_PREFIX}{user_id}"
                    message = json.dumps(
                        {
                            "event_type": event.event_type,
                            "aggregate_id": event.aggregate_id,
                            "payload": event.payload,
                        },
                        ensure_ascii=False,
                    )
                    await redis.publish(channel, message)

                await outbox.mark_processed(session, event.id)
                OUTBOX_PROCESSED_TOTAL.inc()
                processed += 1
            except Exception as e:  # noqa: BLE001
                log.warning(
                    "outbox_event_failed",
                    event_id=str(event.id),
                    event_type=event.event_type,
                    error=str(e),
                )
                await outbox.mark_failed(session, event.id, error=str(e))
                OUTBOX_FAILED_TOTAL.inc()

        await session.commit()
    return processed


async def _outbox_loop(
    shutdown: ShutdownEvent,
    session_factory: async_sessionmaker,
    redis: Redis,
) -> None:
    outbox = OutboxRepository()
    log.info("worker_started", poll_interval=POLL_INTERVAL, batch_size=BATCH_SIZE)

    while not shutdown.is_set():
        count = 0
        try:
            count = await _process_batch(session_factory, redis, outbox)
            if count:
                log.info("outbox_batch_processed", count=count)
        except Exception:  # noqa: BLE001
            log.exception("outbox_loop_error")

        # Полный batch — сразу следующий; меньше — пауза.
        if count < BATCH_SIZE:
            try:
                await asyncio.wait_for(shutdown.wait(), timeout=POLL_INTERVAL)
            except asyncio.TimeoutError:
                pass

    log.info("worker_stopped")


def run(settings: Settings) -> None:
    async def _serve(shutdown: ShutdownEvent) -> None:
        engine: AsyncEngine = create_engine(settings)
        session_factory = create_session_factory(engine)
        redis = create_redis(settings)
        # HTTP-эндпоинт /metrics — Prometheus снимает outbox_events_*
        start_metrics_server(settings.metrics_port)
        try:
            await _outbox_loop(shutdown, session_factory, redis)
        finally:
            await dispose_engine(engine)
            await close_redis(redis)

    asyncio.run(
        run_with_graceful_shutdown(
            serve=_serve,
            shutdown_timeout=settings.shutdown_timeout_seconds + 5,
        )
    )
