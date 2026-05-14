"""Репозиторий схемы appointments + прямой доступ к schedule.time_slots для FOR UPDATE."""

from __future__ import annotations

import uuid
from datetime import date, datetime
from typing import TYPE_CHECKING

from sqlalchemy import func, select, update
from sqlalchemy.dialects.postgresql import insert as pg_insert

from mediqueue.modules.appointments.infrastructure.models import (
    ACTIVE_APPOINTMENT_STATUSES,
    APPOINTMENT_STATUSES,
    Appointment,
)

# Прямой доступ к time_slots — SELECT FOR UPDATE живёт здесь, а не в schedule-service,
# чтобы BookAppointment и INSERT выполнялись в одной PG-транзакции (ACID).
from mediqueue.modules.schedule.infrastructure.models import TimeSlot

if TYPE_CHECKING:
    from sqlalchemy.ext.asyncio import AsyncSession


class AppointmentRepository:
    async def get_by_id(
        self, session: AsyncSession, appointment_id: uuid.UUID
    ) -> Appointment | None:
        result = await session.execute(
            select(Appointment).where(Appointment.id == appointment_id)
        )
        return result.scalar_one_or_none()

    async def get_by_idempotency_key(
        self, session: AsyncSession, key: str
    ) -> Appointment | None:
        result = await session.execute(
            select(Appointment).where(Appointment.idempotency_key == key)
        )
        return result.scalar_one_or_none()

    async def lock_slot_for_update(
        self, session: AsyncSession, slot_id: uuid.UUID
    ) -> TimeSlot | None:
        """SELECT ... FOR UPDATE на time_slot — первый барьер от двойного бронирования."""
        result = await session.execute(
            select(TimeSlot)
            .where(TimeSlot.id == slot_id)
            .with_for_update()
        )
        return result.scalar_one_or_none()

    async def mark_slot_reserved(
        self, session: AsyncSession, slot_id: uuid.UUID
    ) -> None:
        await session.execute(
            update(TimeSlot)
            .where(TimeSlot.id == slot_id)
            .values(is_reserved=True)
        )

    async def mark_slot_free(
        self, session: AsyncSession, slot_id: uuid.UUID
    ) -> None:
        await session.execute(
            update(TimeSlot)
            .where(TimeSlot.id == slot_id)
            .values(is_reserved=False)
        )

    async def create(
        self,
        session: AsyncSession,
        *,
        patient_id: uuid.UUID,
        doctor_id: uuid.UUID,
        slot_id: uuid.UUID,
        service_id: uuid.UUID | None,
        starts_at: datetime,
        ends_at: datetime,
        notes: str | None = None,
        idempotency_key: str | None = None,
    ) -> Appointment:
        appointment = Appointment(
            patient_id=patient_id,
            doctor_id=doctor_id,
            slot_id=slot_id,
            service_id=service_id,
            starts_at=starts_at,
            ends_at=ends_at,
            status="created",
            notes=notes,
            idempotency_key=idempotency_key,
        )
        session.add(appointment)
        await session.flush()
        await session.refresh(appointment)
        return appointment

    async def update_status(
        self,
        session: AsyncSession,
        appointment_id: uuid.UUID,
        status: str,
    ) -> Appointment | None:
        await session.execute(
            update(Appointment)
            .where(Appointment.id == appointment_id)
            .values(status=status)
        )
        await session.flush()
        return await self.get_by_id(session, appointment_id)

    async def list_by_patient(
        self,
        session: AsyncSession,
        *,
        patient_id: uuid.UUID,
        status: str | None = None,
        limit: int = 20,
        offset: int = 0,
    ) -> tuple[list[Appointment], int]:
        base = select(Appointment).where(Appointment.patient_id == patient_id)
        count_q = select(func.count()).select_from(Appointment).where(
            Appointment.patient_id == patient_id
        )
        if status:
            base = base.where(Appointment.status == status)
            count_q = count_q.where(Appointment.status == status)

        total = (await session.execute(count_q)).scalar_one()
        rows = await session.execute(
            base.order_by(Appointment.starts_at.desc()).limit(limit).offset(offset)
        )
        return list(rows.scalars().all()), total

    async def list_by_doctor(
        self,
        session: AsyncSession,
        *,
        doctor_id: uuid.UUID,
        date_from: date | None = None,
        date_to: date | None = None,
        status: str | None = None,
        limit: int = 20,
        offset: int = 0,
    ) -> tuple[list[Appointment], int]:
        from sqlalchemy import cast
        from sqlalchemy.dialects.postgresql import DATE

        base = select(Appointment).where(Appointment.doctor_id == doctor_id)
        count_q = select(func.count()).select_from(Appointment).where(
            Appointment.doctor_id == doctor_id
        )
        if date_from:
            base = base.where(cast(Appointment.starts_at, DATE) >= date_from)
            count_q = count_q.where(cast(Appointment.starts_at, DATE) >= date_from)
        if date_to:
            base = base.where(cast(Appointment.starts_at, DATE) <= date_to)
            count_q = count_q.where(cast(Appointment.starts_at, DATE) <= date_to)
        if status:
            base = base.where(Appointment.status == status)
            count_q = count_q.where(Appointment.status == status)

        total = (await session.execute(count_q)).scalar_one()
        rows = await session.execute(
            base.order_by(Appointment.starts_at).limit(limit).offset(offset)
        )
        return list(rows.scalars().all()), total
