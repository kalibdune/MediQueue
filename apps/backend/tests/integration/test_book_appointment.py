"""Интеграционные тесты полного цикла бронирования.

Проверяют, что:
  - BookAppointmentUseCase резервирует слот, создаёт appointment и пишет
    событие в events.outbox в одной PG-транзакции;
  - Повторный вызов с тем же idempotency_key возвращает существующую запись
    без побочных эффектов;
  - CancelAppointmentUseCase освобождает слот, переводит статус и пишет
    cancellation-событие в outbox;
  - Конфликтные сценарии (занятый слот, неизвестный id) маппятся в правильные
    доменные исключения.
"""

from __future__ import annotations

import uuid

import pytest
from sqlalchemy import select

from mediqueue.common.errors import ConflictError, NotFoundError
from mediqueue.contracts.outbox_model import OutboxEvent
from mediqueue.modules.appointments.application.use_cases import (
    BookAppointmentUseCase,
    CancelAppointmentUseCase,
)
from mediqueue.modules.appointments.infrastructure.models import Appointment
from mediqueue.modules.schedule.infrastructure.models import TimeSlot

from tests.integration.conftest import BookingSetup

pytestmark = [pytest.mark.integration, pytest.mark.asyncio]


async def test_book_appointment_full_flow(session_factory, booking_setup: BookingSetup) -> None:
    slot_id = booking_setup.slot_ids[0]
    uc = BookAppointmentUseCase(session_factory)

    dto = await uc.execute(
        patient_id=str(booking_setup.patient_id),
        doctor_id=str(booking_setup.doctor_id),
        slot_id=str(slot_id),
        service_id=str(booking_setup.service_id),
        notes="первичный приём",
        idempotency_key="book-1",
    )

    assert dto.status == "created"
    assert dto.patient_id == str(booking_setup.patient_id)
    assert dto.slot_id == str(slot_id)

    async with session_factory() as session:
        slot = (await session.execute(select(TimeSlot).where(TimeSlot.id == slot_id))).scalar_one()
        assert slot.is_reserved is True

        appointment = (
            await session.execute(select(Appointment).where(Appointment.id == uuid.UUID(dto.id)))
        ).scalar_one()
        assert appointment.idempotency_key == "book-1"
        assert appointment.notes == "первичный приём"

        events = (
            (
                await session.execute(
                    select(OutboxEvent).where(
                        OutboxEvent.aggregate_id == dto.id,
                        OutboxEvent.event_type == "appointment.booked",
                    )
                )
            )
            .scalars()
            .all()
        )
        assert len(events) == 1
        assert events[0].payload["user_id"] == str(booking_setup.patient_user_id)
        assert events[0].processed_at is None


async def test_book_appointment_is_idempotent(session_factory, booking_setup: BookingSetup) -> None:
    slot_id = booking_setup.slot_ids[0]
    uc = BookAppointmentUseCase(session_factory)
    args = dict(
        patient_id=str(booking_setup.patient_id),
        doctor_id=str(booking_setup.doctor_id),
        slot_id=str(slot_id),
        service_id=str(booking_setup.service_id),
        idempotency_key="same-key",
    )

    first = await uc.execute(**args)
    second = await uc.execute(**args)

    assert first.id == second.id

    async with session_factory() as session:
        appointments = (
            (
                await session.execute(
                    select(Appointment).where(Appointment.idempotency_key == "same-key")
                )
            )
            .scalars()
            .all()
        )
        assert len(appointments) == 1

        events = (
            (await session.execute(select(OutboxEvent).where(OutboxEvent.aggregate_id == first.id)))
            .scalars()
            .all()
        )
        assert len(events) == 1, "idempotent retry должен не плодить outbox-события"


async def test_book_appointment_rejects_reserved_slot(
    session_factory, booking_setup: BookingSetup
) -> None:
    slot_id = booking_setup.slot_ids[0]
    uc = BookAppointmentUseCase(session_factory)

    await uc.execute(
        patient_id=str(booking_setup.patient_id),
        doctor_id=str(booking_setup.doctor_id),
        slot_id=str(slot_id),
    )

    other_patient_id = str(uuid.uuid4())  # достаточно для триггера ConflictError
    with pytest.raises(ConflictError):
        await uc.execute(
            patient_id=other_patient_id,
            doctor_id=str(booking_setup.doctor_id),
            slot_id=str(slot_id),
        )


async def test_book_appointment_rejects_unknown_slot(
    session_factory, booking_setup: BookingSetup
) -> None:
    uc = BookAppointmentUseCase(session_factory)
    with pytest.raises(NotFoundError):
        await uc.execute(
            patient_id=str(booking_setup.patient_id),
            doctor_id=str(booking_setup.doctor_id),
            slot_id=str(uuid.uuid4()),
        )


async def test_cancel_appointment_releases_slot_and_emits_event(
    session_factory, booking_setup: BookingSetup
) -> None:
    slot_id = booking_setup.slot_ids[0]
    book_uc = BookAppointmentUseCase(session_factory)
    cancel_uc = CancelAppointmentUseCase(session_factory)

    booked = await book_uc.execute(
        patient_id=str(booking_setup.patient_id),
        doctor_id=str(booking_setup.doctor_id),
        slot_id=str(slot_id),
    )

    cancelled = await cancel_uc.execute(appointment_id=booked.id, reason="patient")

    assert cancelled.status == "cancelled_by_patient"

    async with session_factory() as session:
        slot = (await session.execute(select(TimeSlot).where(TimeSlot.id == slot_id))).scalar_one()
        assert slot.is_reserved is False, "слот должен освободиться после отмены"

        cancel_events = (
            (
                await session.execute(
                    select(OutboxEvent).where(
                        OutboxEvent.aggregate_id == booked.id,
                        OutboxEvent.event_type == "appointment.cancelled",
                    )
                )
            )
            .scalars()
            .all()
        )
        assert len(cancel_events) == 1
        assert cancel_events[0].payload["status"] == "cancelled_by_patient"


async def test_cancel_appointment_twice_raises_conflict(
    session_factory, booking_setup: BookingSetup
) -> None:
    book_uc = BookAppointmentUseCase(session_factory)
    cancel_uc = CancelAppointmentUseCase(session_factory)

    booked = await book_uc.execute(
        patient_id=str(booking_setup.patient_id),
        doctor_id=str(booking_setup.doctor_id),
        slot_id=str(booking_setup.slot_ids[0]),
    )
    await cancel_uc.execute(appointment_id=booked.id)

    with pytest.raises(ConflictError):
        await cancel_uc.execute(appointment_id=booked.id)
