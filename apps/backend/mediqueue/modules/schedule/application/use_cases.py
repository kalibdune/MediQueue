"""Use cases ScheduleService: кабинеты, услуги, расписания, слоты."""

from __future__ import annotations

import uuid
from dataclasses import dataclass
from datetime import date, datetime, timedelta, timezone
from typing import TYPE_CHECKING

from mediqueue.common.errors import ConflictError, NotFoundError, ValidationFailedError
from mediqueue.modules.schedule.infrastructure.repository import (
    CabinetRepository,
    MedicalServiceRepository,
    ScheduleRepository,
    TimeSlotRepository,
)

if TYPE_CHECKING:
    from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

    from mediqueue.modules.schedule.infrastructure.models import (
        Cabinet,
        MedicalService,
        Schedule,
        TimeSlot,
    )


# ---------- DTOs ----------

@dataclass(frozen=True, slots=True)
class CabinetDTO:
    id: str
    number: str
    floor: int
    description: str


@dataclass(frozen=True, slots=True)
class MedicalServiceDTO:
    id: str
    name: str
    duration_minutes: int
    price_cents: int
    description: str


@dataclass(frozen=True, slots=True)
class ScheduleDTO:
    id: str
    doctor_id: str
    work_date: str    # "YYYY-MM-DD"
    starts_at: str    # ISO 8601
    ends_at: str
    cabinet_id: str   # "" if none
    slot_count: int


@dataclass(frozen=True, slots=True)
class ScheduleListDTO:
    schedules: list[ScheduleDTO]
    total: int


@dataclass(frozen=True, slots=True)
class TimeSlotDTO:
    id: str
    schedule_id: str
    starts_at: str
    ends_at: str
    is_reserved: bool


@dataclass(frozen=True, slots=True)
class GeneratedSlotsDTO:
    slots: list[TimeSlotDTO]
    generated: int


# ---------- Converters ----------

def _cabinet_to_dto(c: Cabinet) -> CabinetDTO:
    return CabinetDTO(
        id=str(c.id),
        number=c.number,
        floor=c.floor or 0,
        description=c.description or "",
    )


def _service_to_dto(s: MedicalService) -> MedicalServiceDTO:
    return MedicalServiceDTO(
        id=str(s.id),
        name=s.name,
        duration_minutes=s.duration_minutes,
        price_cents=s.price_cents,
        description=s.description or "",
    )


def _schedule_to_dto(s: Schedule, slot_count: int = 0) -> ScheduleDTO:
    return ScheduleDTO(
        id=str(s.id),
        doctor_id=str(s.doctor_id),
        work_date=s.work_date.date().isoformat(),
        starts_at=s.starts_at.isoformat(),
        ends_at=s.ends_at.isoformat(),
        cabinet_id=str(s.cabinet_id) if s.cabinet_id else "",
        slot_count=slot_count,
    )


def _slot_to_dto(s: TimeSlot) -> TimeSlotDTO:
    return TimeSlotDTO(
        id=str(s.id),
        schedule_id=str(s.schedule_id),
        starts_at=s.starts_at.isoformat(),
        ends_at=s.ends_at.isoformat(),
        is_reserved=s.is_reserved,
    )


# ---------- Cabinet use cases ----------

class CreateCabinetUseCase:
    def __init__(self, session_factory: async_sessionmaker[AsyncSession]) -> None:
        self._session_factory = session_factory
        self._repo = CabinetRepository()

    async def execute(
        self, *, number: str, floor: int = 0, description: str = ""
    ) -> CabinetDTO:
        if not number.strip():
            raise ValidationFailedError("Cabinet number cannot be empty")
        async with self._session_factory() as session:
            if await self._repo.get_by_number(session, number) is not None:
                raise ConflictError(f"Cabinet '{number}' already exists")
            cab = await self._repo.create(
                session, number=number, floor=floor or None, description=description or None
            )
            await session.commit()
            return _cabinet_to_dto(cab)


class ListCabinetsUseCase:
    def __init__(self, session_factory: async_sessionmaker[AsyncSession]) -> None:
        self._session_factory = session_factory
        self._repo = CabinetRepository()

    async def execute(self) -> list[CabinetDTO]:
        async with self._session_factory() as session:
            return [_cabinet_to_dto(c) for c in await self._repo.list_all(session)]


# ---------- MedicalService use cases ----------

class CreateMedicalServiceUseCase:
    def __init__(self, session_factory: async_sessionmaker[AsyncSession]) -> None:
        self._session_factory = session_factory
        self._repo = MedicalServiceRepository()

    async def execute(
        self,
        *,
        name: str,
        duration_minutes: int,
        price_cents: int = 0,
        description: str = "",
    ) -> MedicalServiceDTO:
        if not name.strip():
            raise ValidationFailedError("Service name cannot be empty")
        if duration_minutes <= 0:
            raise ValidationFailedError("duration_minutes must be positive")
        if price_cents < 0:
            raise ValidationFailedError("price_cents must be non-negative")
        async with self._session_factory() as session:
            if await self._repo.get_by_name(session, name) is not None:
                raise ConflictError(f"Medical service '{name}' already exists")
            svc = await self._repo.create(
                session,
                name=name,
                duration_minutes=duration_minutes,
                price_cents=price_cents,
                description=description or None,
            )
            await session.commit()
            return _service_to_dto(svc)


class ListMedicalServicesUseCase:
    def __init__(self, session_factory: async_sessionmaker[AsyncSession]) -> None:
        self._session_factory = session_factory
        self._repo = MedicalServiceRepository()

    async def execute(self) -> list[MedicalServiceDTO]:
        async with self._session_factory() as session:
            return [_service_to_dto(s) for s in await self._repo.list_all(session)]


# ---------- Schedule use cases ----------

class CreateScheduleUseCase:
    def __init__(self, session_factory: async_sessionmaker[AsyncSession]) -> None:
        self._session_factory = session_factory
        self._repo = ScheduleRepository()

    async def execute(
        self,
        *,
        doctor_id: str,
        work_date: str,
        starts_at: str,
        ends_at: str,
        cabinet_id: str = "",
    ) -> ScheduleDTO:
        did = uuid.UUID(doctor_id)
        wd = date.fromisoformat(work_date)
        sa = datetime.fromisoformat(starts_at)
        ea = datetime.fromisoformat(ends_at)
        if ea <= sa:
            raise ValidationFailedError("ends_at must be after starts_at")
        cid = uuid.UUID(cabinet_id) if cabinet_id else None

        # work_date stored as timezone-aware datetime at midnight
        wd_dt = datetime(wd.year, wd.month, wd.day, tzinfo=timezone.utc)

        async with self._session_factory() as session:
            existing = await self._repo.get_by_doctor_date(session, did, wd)
            if existing is not None:
                raise ConflictError("Schedule for this doctor and date already exists")
            schedule = await self._repo.create(
                session,
                doctor_id=did,
                work_date=wd_dt,
                starts_at=sa,
                ends_at=ea,
                cabinet_id=cid,
            )
            await session.commit()
            return _schedule_to_dto(schedule, slot_count=0)


class GetScheduleUseCase:
    def __init__(self, session_factory: async_sessionmaker[AsyncSession]) -> None:
        self._session_factory = session_factory
        self._schedules = ScheduleRepository()
        self._slots = TimeSlotRepository()

    async def execute(self, *, doctor_id: str, work_date: str) -> ScheduleDTO:
        did = uuid.UUID(doctor_id)
        wd = date.fromisoformat(work_date)
        async with self._session_factory() as session:
            schedule = await self._schedules.get_by_doctor_date(session, did, wd)
            if schedule is None:
                raise NotFoundError("Schedule not found")
            count = await self._slots.count_for_schedule(session, schedule.id)
            return _schedule_to_dto(schedule, slot_count=count)


class ListSchedulesUseCase:
    def __init__(self, session_factory: async_sessionmaker[AsyncSession]) -> None:
        self._session_factory = session_factory
        self._schedules = ScheduleRepository()
        self._slots = TimeSlotRepository()

    async def execute(
        self,
        *,
        doctor_id: str = "",
        date_from: str = "",
        date_to: str = "",
        limit: int = 20,
        offset: int = 0,
    ) -> ScheduleListDTO:
        did = uuid.UUID(doctor_id) if doctor_id else None
        df = date.fromisoformat(date_from) if date_from else None
        dt = date.fromisoformat(date_to) if date_to else None
        limit = max(1, min(limit or 20, 100))
        offset = max(0, offset)

        async with self._session_factory() as session:
            schedules, total = await self._schedules.list_schedules(
                session,
                doctor_id=did,
                date_from=df,
                date_to=dt,
                limit=limit,
                offset=offset,
            )
            result = []
            for s in schedules:
                count = await self._slots.count_for_schedule(session, s.id)
                result.append(_schedule_to_dto(s, slot_count=count))
            return ScheduleListDTO(schedules=result, total=total)


# ---------- Time slot use cases ----------

class GenerateSlotsUseCase:
    def __init__(self, session_factory: async_sessionmaker[AsyncSession]) -> None:
        self._session_factory = session_factory
        self._schedules = ScheduleRepository()
        self._slots = TimeSlotRepository()

    async def execute(
        self, *, schedule_id: str, slot_duration_min: int
    ) -> GeneratedSlotsDTO:
        if slot_duration_min <= 0:
            raise ValidationFailedError("slot_duration_min must be positive")
        sid = uuid.UUID(schedule_id)

        async with self._session_factory() as session:
            schedule = await self._schedules.get_by_id(session, sid)
            if schedule is None:
                raise NotFoundError("Schedule not found")

            existing_count = await self._slots.count_for_schedule(session, sid)
            if existing_count > 0:
                raise ConflictError("Slots already generated for this schedule")

            delta = timedelta(minutes=slot_duration_min)
            slot_data = []
            cursor = schedule.starts_at
            while cursor + delta <= schedule.ends_at:
                slot_data.append(
                    {
                        "schedule_id": sid,
                        "starts_at": cursor,
                        "ends_at": cursor + delta,
                    }
                )
                cursor += delta

            if not slot_data:
                raise ValidationFailedError(
                    "Schedule window is too short for the given slot duration"
                )

            slots = await self._slots.bulk_create(session, slot_data)
            await session.commit()
            return GeneratedSlotsDTO(
                slots=[_slot_to_dto(s) for s in slots],
                generated=len(slots),
            )


class ListAvailableSlotsUseCase:
    def __init__(self, session_factory: async_sessionmaker[AsyncSession]) -> None:
        self._session_factory = session_factory
        self._repo = TimeSlotRepository()

    async def execute(
        self, *, doctor_id: str, date_from: str, date_to: str
    ) -> list[TimeSlotDTO]:
        did = uuid.UUID(doctor_id)
        df = date.fromisoformat(date_from)
        dt = date.fromisoformat(date_to)
        async with self._session_factory() as session:
            slots = await self._repo.list_available(
                session, doctor_id=did, date_from=df, date_to=dt
            )
            return [_slot_to_dto(s) for s in slots]


class ReserveSlotUseCase:
    def __init__(self, session_factory: async_sessionmaker[AsyncSession]) -> None:
        self._session_factory = session_factory
        self._repo = TimeSlotRepository()

    async def execute(self, *, slot_id: str) -> TimeSlotDTO:
        sid = uuid.UUID(slot_id)
        async with self._session_factory() as session:
            slot = await self._repo.get_by_id(session, sid)
            if slot is None:
                raise NotFoundError("Slot not found")
            if slot.is_reserved:
                raise ConflictError("Slot is already reserved")
            updated = await self._repo.set_reserved(session, sid, reserved=True)
            await session.commit()
            return _slot_to_dto(updated)  # type: ignore[arg-type]


class ReleaseSlotUseCase:
    def __init__(self, session_factory: async_sessionmaker[AsyncSession]) -> None:
        self._session_factory = session_factory
        self._repo = TimeSlotRepository()

    async def execute(self, *, slot_id: str) -> TimeSlotDTO:
        sid = uuid.UUID(slot_id)
        async with self._session_factory() as session:
            slot = await self._repo.get_by_id(session, sid)
            if slot is None:
                raise NotFoundError("Slot not found")
            updated = await self._repo.set_reserved(session, sid, reserved=False)
            await session.commit()
            return _slot_to_dto(updated)  # type: ignore[arg-type]
