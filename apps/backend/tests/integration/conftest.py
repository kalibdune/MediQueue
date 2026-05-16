"""Доменные fixtures для интеграционных тестов.

Создают связанные сущности (auth_user → patient/doctor, specialty, cabinet,
schedule + slots) и возвращают их id, чтобы тестам не приходилось воспроизводить
один и тот же setup-код.
"""

from __future__ import annotations

import uuid
from dataclasses import dataclass
from datetime import date, datetime, timedelta, timezone
from typing import TYPE_CHECKING

import pytest_asyncio

from mediqueue.common.security.passwords import hash_password
from mediqueue.modules.auth.infrastructure.models import AuthUser
from mediqueue.modules.schedule.infrastructure.models import (
    Cabinet,
    MedicalService,
    Schedule,
    TimeSlot,
)
from mediqueue.modules.users.infrastructure.models import Doctor, Patient, Specialty

if TYPE_CHECKING:
    from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker


@dataclass(frozen=True, slots=True)
class BookingSetup:
    patient_user_id: uuid.UUID
    patient_id: uuid.UUID
    doctor_user_id: uuid.UUID
    doctor_id: uuid.UUID
    specialty_id: uuid.UUID
    cabinet_id: uuid.UUID
    service_id: uuid.UUID
    schedule_id: uuid.UUID
    slot_ids: tuple[uuid.UUID, ...]


@pytest_asyncio.fixture
async def booking_setup(
    session_factory: async_sessionmaker[AsyncSession],
) -> BookingSetup:
    """Полный набор сущностей для бронирования: врач, пациент, расписание, слоты."""
    async with session_factory() as session:
        specialty = Specialty(name="Терапевт", description="Общая практика")
        session.add(specialty)
        await session.flush()

        cabinet = Cabinet(number="101", floor=1, description="Кабинет терапевта")
        session.add(cabinet)
        await session.flush()

        service = MedicalService(
            name="Первичный приём",
            duration_minutes=30,
            price_cents=150000,
            description="Первичный приём терапевта",
        )
        session.add(service)
        await session.flush()

        doctor_user = AuthUser(
            email="doctor@example.com",
            password_hash=hash_password("DoctorPass1!"),
            role="doctor",
            first_name="Иван",
            last_name="Иванов",
            is_active=True,
        )
        patient_user = AuthUser(
            email="patient@example.com",
            password_hash=hash_password("PatientPass1!"),
            role="patient",
            first_name="Пётр",
            last_name="Петров",
            is_active=True,
        )
        session.add_all([doctor_user, patient_user])
        await session.flush()

        doctor = Doctor(user_id=doctor_user.id, specialty_id=specialty.id, bio="")
        patient = Patient(
            user_id=patient_user.id, phone="+79001234567", birth_date=date(1990, 1, 1)
        )
        session.add_all([doctor, patient])
        await session.flush()

        # Расписание на завтра, 09:00–10:30 → 3 слота по 30 минут.
        work_date = datetime.now(timezone.utc).replace(
            hour=0, minute=0, second=0, microsecond=0
        ) + timedelta(days=1)
        starts_at = work_date.replace(hour=9)
        ends_at = work_date.replace(hour=10, minute=30)

        schedule = Schedule(
            doctor_id=doctor.id,
            work_date=work_date,
            starts_at=starts_at,
            ends_at=ends_at,
            cabinet_id=cabinet.id,
        )
        session.add(schedule)
        await session.flush()

        slot_ids: list[uuid.UUID] = []
        cursor = starts_at
        delta = timedelta(minutes=30)
        while cursor + delta <= ends_at:
            slot = TimeSlot(
                schedule_id=schedule.id,
                starts_at=cursor,
                ends_at=cursor + delta,
                is_reserved=False,
            )
            session.add(slot)
            await session.flush()
            slot_ids.append(slot.id)
            cursor += delta

        await session.commit()

        return BookingSetup(
            patient_user_id=patient_user.id,
            patient_id=patient.id,
            doctor_user_id=doctor_user.id,
            doctor_id=doctor.id,
            specialty_id=specialty.id,
            cabinet_id=cabinet.id,
            service_id=service.id,
            schedule_id=schedule.id,
            slot_ids=tuple(slot_ids),
        )
