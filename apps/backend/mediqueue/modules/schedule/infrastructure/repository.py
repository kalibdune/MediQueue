"""Репозитории схемы schedule: кабинеты, услуги, расписания, слоты."""

from __future__ import annotations

import uuid
from datetime import date, datetime, timezone
from typing import TYPE_CHECKING

from sqlalchemy import func, select, update

from mediqueue.modules.schedule.infrastructure.models import (
    Cabinet,
    MedicalService,
    Schedule,
    TimeSlot,
)

if TYPE_CHECKING:
    from sqlalchemy.ext.asyncio import AsyncSession


class CabinetRepository:
    async def create(
        self,
        session: AsyncSession,
        *,
        number: str,
        floor: int | None = None,
        description: str | None = None,
    ) -> Cabinet:
        cab = Cabinet(number=number, floor=floor, description=description)
        session.add(cab)
        await session.flush()
        await session.refresh(cab)
        return cab

    async def get_by_number(self, session: AsyncSession, number: str) -> Cabinet | None:
        result = await session.execute(select(Cabinet).where(Cabinet.number == number))
        return result.scalar_one_or_none()

    async def list_all(self, session: AsyncSession) -> list[Cabinet]:
        result = await session.execute(select(Cabinet).order_by(Cabinet.number))
        return list(result.scalars().all())


class MedicalServiceRepository:
    async def create(
        self,
        session: AsyncSession,
        *,
        name: str,
        duration_minutes: int,
        price_cents: int = 0,
        description: str | None = None,
    ) -> MedicalService:
        svc = MedicalService(
            name=name,
            duration_minutes=duration_minutes,
            price_cents=price_cents,
            description=description,
        )
        session.add(svc)
        await session.flush()
        await session.refresh(svc)
        return svc

    async def get_by_name(self, session: AsyncSession, name: str) -> MedicalService | None:
        result = await session.execute(
            select(MedicalService).where(MedicalService.name == name)
        )
        return result.scalar_one_or_none()

    async def list_all(self, session: AsyncSession) -> list[MedicalService]:
        result = await session.execute(
            select(MedicalService).order_by(MedicalService.name)
        )
        return list(result.scalars().all())


class ScheduleRepository:
    async def create(
        self,
        session: AsyncSession,
        *,
        doctor_id: uuid.UUID,
        work_date: datetime,
        starts_at: datetime,
        ends_at: datetime,
        cabinet_id: uuid.UUID | None = None,
    ) -> Schedule:
        schedule = Schedule(
            doctor_id=doctor_id,
            work_date=work_date,
            starts_at=starts_at,
            ends_at=ends_at,
            cabinet_id=cabinet_id,
        )
        session.add(schedule)
        await session.flush()
        await session.refresh(schedule)
        return schedule

    async def get_by_doctor_date(
        self,
        session: AsyncSession,
        doctor_id: uuid.UUID,
        work_date: date,
    ) -> Schedule | None:
        # work_date stored as timestamp — match by date portion
        from sqlalchemy import cast
        from sqlalchemy.dialects.postgresql import DATE

        result = await session.execute(
            select(Schedule).where(
                Schedule.doctor_id == doctor_id,
                cast(Schedule.work_date, DATE) == work_date,
            )
        )
        return result.scalar_one_or_none()

    async def get_by_id(self, session: AsyncSession, schedule_id: uuid.UUID) -> Schedule | None:
        result = await session.execute(
            select(Schedule).where(Schedule.id == schedule_id)
        )
        return result.scalar_one_or_none()

    async def list_schedules(
        self,
        session: AsyncSession,
        *,
        doctor_id: uuid.UUID | None = None,
        date_from: date | None = None,
        date_to: date | None = None,
        limit: int = 20,
        offset: int = 0,
    ) -> tuple[list[Schedule], int]:
        from sqlalchemy import cast
        from sqlalchemy.dialects.postgresql import DATE

        base = select(Schedule)
        count_q = select(func.count()).select_from(Schedule)

        if doctor_id is not None:
            base = base.where(Schedule.doctor_id == doctor_id)
            count_q = count_q.where(Schedule.doctor_id == doctor_id)
        if date_from is not None:
            base = base.where(cast(Schedule.work_date, DATE) >= date_from)
            count_q = count_q.where(cast(Schedule.work_date, DATE) >= date_from)
        if date_to is not None:
            base = base.where(cast(Schedule.work_date, DATE) <= date_to)
            count_q = count_q.where(cast(Schedule.work_date, DATE) <= date_to)

        total = (await session.execute(count_q)).scalar_one()
        rows = await session.execute(
            base.order_by(Schedule.work_date).limit(limit).offset(offset)
        )
        return list(rows.scalars().all()), total


class TimeSlotRepository:
    async def bulk_create(
        self,
        session: AsyncSession,
        slots: list[dict],
    ) -> list[TimeSlot]:
        """slots: list of {schedule_id, starts_at, ends_at}."""
        objects = [
            TimeSlot(
                schedule_id=s["schedule_id"],
                starts_at=s["starts_at"],
                ends_at=s["ends_at"],
                is_reserved=False,
            )
            for s in slots
        ]
        session.add_all(objects)
        await session.flush()
        for obj in objects:
            await session.refresh(obj)
        return objects

    async def count_for_schedule(
        self, session: AsyncSession, schedule_id: uuid.UUID
    ) -> int:
        result = await session.execute(
            select(func.count()).select_from(TimeSlot).where(
                TimeSlot.schedule_id == schedule_id
            )
        )
        return result.scalar_one()

    async def list_available(
        self,
        session: AsyncSession,
        *,
        doctor_id: uuid.UUID,
        date_from: date,
        date_to: date,
    ) -> list[TimeSlot]:
        from sqlalchemy import cast
        from sqlalchemy.dialects.postgresql import DATE

        result = await session.execute(
            select(TimeSlot)
            .join(Schedule, TimeSlot.schedule_id == Schedule.id)
            .where(
                Schedule.doctor_id == doctor_id,
                cast(Schedule.work_date, DATE) >= date_from,
                cast(Schedule.work_date, DATE) <= date_to,
                TimeSlot.is_reserved.is_(False),
            )
            .order_by(TimeSlot.starts_at)
        )
        return list(result.scalars().all())

    async def get_by_id(
        self, session: AsyncSession, slot_id: uuid.UUID
    ) -> TimeSlot | None:
        result = await session.execute(
            select(TimeSlot).where(TimeSlot.id == slot_id)
        )
        return result.scalar_one_or_none()

    async def set_reserved(
        self,
        session: AsyncSession,
        slot_id: uuid.UUID,
        *,
        reserved: bool,
    ) -> TimeSlot | None:
        await session.execute(
            update(TimeSlot)
            .where(TimeSlot.id == slot_id)
            .values(is_reserved=reserved)
        )
        await session.flush()
        return await self.get_by_id(session, slot_id)
