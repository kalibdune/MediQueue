"""Конкурентное бронирование одного слота.

Цель — убедиться, что многоуровневая защита от двойного бронирования
действительно держит:
  - SELECT FOR UPDATE на time_slots сериализует попытки внутри одной
    транзакции (барьер 1);
  - partial UNIQUE INDEX на appointments(slot_id) WHERE status NOT IN
    (cancelled_*, no_show) страхует от race condition между транзакциями
    с READ COMMITTED (барьер 2).

В итоге N параллельных корутин на один и тот же slot_id должны привести
к ровно одной успешной брони, остальные — к ConflictError.
"""

from __future__ import annotations

import asyncio
import uuid

import pytest
from sqlalchemy import select

from mediqueue.common.errors import ConflictError
from mediqueue.modules.appointments.application.use_cases import BookAppointmentUseCase
from mediqueue.modules.appointments.infrastructure.models import Appointment

from tests.integration.conftest import BookingSetup

pytestmark = [pytest.mark.integration, pytest.mark.asyncio, pytest.mark.slow]


@pytest.mark.parametrize("concurrency", [5, 20])
async def test_only_one_concurrent_booking_succeeds(
    session_factory, booking_setup: BookingSetup, concurrency: int
) -> None:
    slot_id = str(booking_setup.slot_ids[0])
    uc = BookAppointmentUseCase(session_factory)

    async def attempt(idx: int) -> str:
        try:
            dto = await uc.execute(
                patient_id=str(booking_setup.patient_id),
                doctor_id=str(booking_setup.doctor_id),
                slot_id=slot_id,
                idempotency_key=f"concurrent-{idx}",
            )
            return f"ok:{dto.id}"
        except ConflictError as e:
            return f"conflict:{e}"

    results = await asyncio.gather(*(attempt(i) for i in range(concurrency)))

    successes = [r for r in results if r.startswith("ok:")]
    conflicts = [r for r in results if r.startswith("conflict:")]

    assert (
        len(successes) == 1
    ), f"только одна бронь должна пройти, получили {len(successes)}: {results}"
    assert len(conflicts) == concurrency - 1

    async with session_factory() as session:
        rows = (
            (
                await session.execute(
                    select(Appointment).where(
                        Appointment.slot_id == uuid.UUID(slot_id),
                        Appointment.status == "created",
                    )
                )
            )
            .scalars()
            .all()
        )
        assert len(rows) == 1, "в БД должна быть ровно одна активная запись на слот"


async def test_concurrent_bookings_on_different_slots_all_succeed(
    session_factory, booking_setup: BookingSetup
) -> None:
    """Конкурентные брони на разные слоты не должны мешать друг другу."""
    uc = BookAppointmentUseCase(session_factory)

    async def book(slot_id: uuid.UUID, idx: int) -> str:
        dto = await uc.execute(
            patient_id=str(booking_setup.patient_id),
            doctor_id=str(booking_setup.doctor_id),
            slot_id=str(slot_id),
            idempotency_key=f"distinct-{idx}",
        )
        return dto.id

    results = await asyncio.gather(*(book(sid, i) for i, sid in enumerate(booking_setup.slot_ids)))
    assert len(set(results)) == len(booking_setup.slot_ids)


async def test_cancelled_appointment_frees_slot_for_rebooking(
    session_factory, booking_setup: BookingSetup
) -> None:
    """После отмены partial UNIQUE INDEX позволяет повторно забронировать слот."""
    from mediqueue.modules.appointments.application.use_cases import CancelAppointmentUseCase

    uc = BookAppointmentUseCase(session_factory)
    cancel_uc = CancelAppointmentUseCase(session_factory)
    slot_id = str(booking_setup.slot_ids[0])

    first = await uc.execute(
        patient_id=str(booking_setup.patient_id),
        doctor_id=str(booking_setup.doctor_id),
        slot_id=slot_id,
        idempotency_key="rebook-1",
    )
    await cancel_uc.execute(appointment_id=first.id, reason="patient")

    second = await uc.execute(
        patient_id=str(booking_setup.patient_id),
        doctor_id=str(booking_setup.doctor_id),
        slot_id=slot_id,
        idempotency_key="rebook-2",
    )
    assert second.id != first.id
    assert second.status == "created"
