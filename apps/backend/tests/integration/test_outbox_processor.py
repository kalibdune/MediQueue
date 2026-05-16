"""Интеграционный тест outbox-worker.

Проверяет, что `_process_batch` из mediqueue.runtime.worker:
  - подписчик в Redis получает payload на mediqueue:notifications:{user_id}
  - событие отмечается как processed_at IS NOT NULL
  - повторный вызов не публикует то же событие второй раз
"""

from __future__ import annotations

import asyncio
import json
import uuid
from typing import TYPE_CHECKING

import pytest
from sqlalchemy import select

from mediqueue.contracts.outbox_model import OutboxEvent
from mediqueue.modules.appointments.application.use_cases import BookAppointmentUseCase
from mediqueue.modules.appointments.infrastructure.repository import OutboxRepository
from mediqueue.runtime.worker import REDIS_CHANNEL_PREFIX, _process_batch

from tests.integration.conftest import BookingSetup

if TYPE_CHECKING:
    from redis.asyncio import Redis

pytestmark = [pytest.mark.integration, pytest.mark.asyncio]


async def _collect_one(pubsub, timeout: float = 5.0) -> dict | None:
    """Ждать одно реальное сообщение (не subscribe-ack) из pubsub."""
    end = asyncio.get_running_loop().time() + timeout
    while True:
        remaining = end - asyncio.get_running_loop().time()
        if remaining <= 0:
            return None
        msg = await pubsub.get_message(ignore_subscribe_messages=True, timeout=remaining)
        if msg is None:
            continue
        if msg.get("type") == "message":
            data = msg["data"]
            if isinstance(data, bytes):
                data = data.decode("utf-8")
            return json.loads(data)


async def test_worker_publishes_booking_event_to_redis(
    session_factory,
    redis_client: Redis,
    booking_setup: BookingSetup,
) -> None:
    book_uc = BookAppointmentUseCase(session_factory)
    booked = await book_uc.execute(
        patient_id=str(booking_setup.patient_id),
        doctor_id=str(booking_setup.doctor_id),
        slot_id=str(booking_setup.slot_ids[0]),
        idempotency_key="outbox-1",
    )

    channel = f"{REDIS_CHANNEL_PREFIX}{booking_setup.patient_user_id}"
    pubsub = redis_client.pubsub()
    await pubsub.subscribe(channel)
    try:
        outbox = OutboxRepository()
        processed = await _process_batch(session_factory, redis_client, outbox)
        assert processed >= 1

        message = await _collect_one(pubsub)
        assert message is not None, "сообщение должно прийти в Redis Pub/Sub"
        assert message["event_type"] == "appointment.booked"
        assert message["aggregate_id"] == booked.id
        assert message["payload"]["user_id"] == str(booking_setup.patient_user_id)
    finally:
        await pubsub.unsubscribe(channel)
        await pubsub.aclose()

    async with session_factory() as session:
        events = (
            (
                await session.execute(
                    select(OutboxEvent).where(OutboxEvent.aggregate_id == booked.id)
                )
            )
            .scalars()
            .all()
        )
        assert all(e.processed_at is not None for e in events)


async def test_worker_does_not_republish_processed_events(
    session_factory,
    redis_client: Redis,
    booking_setup: BookingSetup,
) -> None:
    book_uc = BookAppointmentUseCase(session_factory)
    await book_uc.execute(
        patient_id=str(booking_setup.patient_id),
        doctor_id=str(booking_setup.doctor_id),
        slot_id=str(booking_setup.slot_ids[0]),
        idempotency_key="outbox-once",
    )

    outbox = OutboxRepository()
    first_count = await _process_batch(session_factory, redis_client, outbox)
    second_count = await _process_batch(session_factory, redis_client, outbox)

    assert first_count >= 1
    assert second_count == 0, "обработанные события не должны браться повторно"


async def test_worker_skips_events_without_user_id_but_marks_processed(
    session_factory,
    redis_client: Redis,
) -> None:
    """Событие без user_id в payload не публикуется, но считается обработанным."""
    async with session_factory() as session:
        event = OutboxEvent(
            aggregate_type="appointment",
            aggregate_id=str(uuid.uuid4()),
            event_type="appointment.booked",
            payload={"note": "no user_id here"},
        )
        session.add(event)
        await session.commit()
        event_id = event.id

    outbox = OutboxRepository()
    processed = await _process_batch(session_factory, redis_client, outbox)
    assert processed == 1

    async with session_factory() as session:
        row = (
            await session.execute(select(OutboxEvent).where(OutboxEvent.id == event_id))
        ).scalar_one()
        assert row.processed_at is not None
