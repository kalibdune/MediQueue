"""Фабрика async Redis клиента."""

from __future__ import annotations

from typing import TYPE_CHECKING

from redis.asyncio import Redis, from_url

if TYPE_CHECKING:
    from mediqueue.config import Settings


def create_redis(settings: Settings) -> Redis:
    """Создать клиент Redis с разумными timeout-ами."""
    return from_url(
        settings.redis_url,
        encoding="utf-8",
        decode_responses=True,
        socket_timeout=5,
        socket_connect_timeout=5,
        retry_on_timeout=True,
        health_check_interval=30,
    )


async def close_redis(client: Redis) -> None:
    """Закрыть соединение (graceful shutdown)."""
    await client.aclose()
