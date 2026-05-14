"""seed: одноразовая идемпотентная загрузка демо-данных.

Создаёт:
  * 5 специальностей (auth.users.specialties)
  * 3 кабинета (schedule.cabinets)
  * 3 услуги (schedule.medical_services)
  * 2 врача (auth.auth_users + users.doctors)
  * расписания на 7 рабочих дней вперёд со слотами по 30 минут (Пн-Пт)

Идемпотентен: повторный запуск ничего не дублирует — все проверки по
естественным ключам (email, name, number, doctor_id+work_date).

Запуск:
    SERVICE_ROLE=seed python -m mediqueue.main
"""

from __future__ import annotations

import asyncio
import sys
from dataclasses import dataclass
from datetime import date, datetime, time, timedelta, timezone
from typing import TYPE_CHECKING

from mediqueue.common.db import create_engine, create_session_factory, dispose_engine
from mediqueue.common.logging import get_logger
from mediqueue.common.security.passwords import hash_password
from mediqueue.modules.auth.infrastructure.models import AuthUser
from mediqueue.modules.auth.infrastructure.repository import UserRepository
from mediqueue.modules.schedule.infrastructure.repository import (
    CabinetRepository,
    MedicalServiceRepository,
    ScheduleRepository,
    TimeSlotRepository,
)
from mediqueue.modules.users.infrastructure.models import Doctor, Specialty
from mediqueue.modules.users.infrastructure.repository import (
    DoctorRepository,
    SpecialtyRepository,
)

if TYPE_CHECKING:
    from sqlalchemy.ext.asyncio import AsyncSession

    from mediqueue.config import Settings

log = get_logger("mediqueue.seed")


# ---------- Fixtures ----------


SPECIALTIES: list[tuple[str, str]] = [
    ("Терапевт", "Общая терапия, первичный приём, направления к узким специалистам"),
    ("Хирург", "Общая хирургия, амбулаторные операции, перевязки"),
    ("Кардиолог", "Заболевания сердца и сосудов, ЭКГ"),
    ("Невролог", "Заболевания нервной системы, головные боли, остеохондроз"),
    ("Офтальмолог", "Заболевания глаз, проверка зрения"),
]

CABINETS: list[tuple[str, int, str]] = [
    ("101", 1, "Кабинет терапевта"),
    ("202", 2, "Кабинет кардиолога"),
    ("303", 3, "Универсальный кабинет"),
]

MEDICAL_SERVICES: list[tuple[str, int, int, str]] = [
    # (name, duration_minutes, price_cents, description)
    ("Первичный приём", 30, 150_000, "Первичная консультация специалиста"),
    ("Повторный приём", 15, 90_000, "Повторная консультация"),
    ("Профосмотр", 45, 250_000, "Полный профилактический осмотр"),
]


@dataclass(frozen=True)
class SeedDoctor:
    email: str
    full_name: str
    specialty_name: str
    bio: str


DOCTORS: list[SeedDoctor] = [
    SeedDoctor(
        email="doctor.therapist@mediqueue.local",
        full_name="Иванов Иван Иванович",
        specialty_name="Терапевт",
        bio="Терапевт высшей категории, стаж 15 лет",
    ),
    SeedDoctor(
        email="doctor.cardio@mediqueue.local",
        full_name="Петров Пётр Петрович",
        specialty_name="Кардиолог",
        bio="Кардиолог, кандидат медицинских наук",
    ),
]

DOCTOR_PASSWORD = "DoctorDemo123!"  # noqa: S105 — фикстура для dev-стенда

WORK_START_HOUR = 9
WORK_END_HOUR = 13
SLOT_DURATION_MIN = 30
WORKDAYS_AHEAD = 7  # календарных дней; выходные пропускаются ниже


# ---------- Seeding logic ----------


async def _seed_specialties(session: AsyncSession) -> dict[str, Specialty]:
    repo = SpecialtyRepository()
    out: dict[str, Specialty] = {}
    for name, description in SPECIALTIES:
        existing = await repo.get_by_name(session, name)
        if existing is not None:
            out[name] = existing
            continue
        out[name] = await repo.create(session, name=name, description=description)
        log.info("seed_specialty_created", name=name)
    return out


async def _seed_cabinets(session: AsyncSession) -> int:
    repo = CabinetRepository()
    created = 0
    for number, floor, description in CABINETS:
        if await repo.get_by_number(session, number) is not None:
            continue
        await repo.create(
            session, number=number, floor=floor, description=description
        )
        created += 1
        log.info("seed_cabinet_created", number=number)
    return created


async def _seed_medical_services(session: AsyncSession) -> int:
    repo = MedicalServiceRepository()
    created = 0
    for name, duration, price, description in MEDICAL_SERVICES:
        if await repo.get_by_name(session, name) is not None:
            continue
        await repo.create(
            session,
            name=name,
            duration_minutes=duration,
            price_cents=price,
            description=description,
        )
        created += 1
        log.info("seed_medical_service_created", name=name)
    return created


async def _seed_doctors(
    session: AsyncSession, specialties: dict[str, Specialty]
) -> list[Doctor]:
    users_repo = UserRepository()
    doctors_repo = DoctorRepository()
    out: list[Doctor] = []

    for d in DOCTORS:
        specialty = specialties.get(d.specialty_name)
        if specialty is None:
            raise RuntimeError(f"seed: specialty {d.specialty_name!r} not found")

        user: AuthUser | None = await users_repo.get_by_email(session, d.email)
        if user is None:
            user = await users_repo.create_user(
                session,
                email=d.email,
                password_hash=hash_password(DOCTOR_PASSWORD),
                role="doctor",
                full_name=d.full_name,
            )
            log.info("seed_doctor_user_created", email=d.email)

        doctor = await doctors_repo.get_by_user_id(session, user.id)
        if doctor is None:
            doctor = await doctors_repo.create(
                session,
                user_id=user.id,
                specialty_id=specialty.id,
                bio=d.bio,
            )
            log.info("seed_doctor_profile_created", email=d.email)
        out.append(doctor)
    return out


def _workdays(start: date, count: int) -> list[date]:
    """Вернуть `count` рабочих дней (Пн-Пт), начиная с `start` (включительно)."""
    days: list[date] = []
    cursor = start
    while len(days) < count:
        if cursor.weekday() < 5:  # 0=Пн … 4=Пт
            days.append(cursor)
        cursor += timedelta(days=1)
    return days


async def _seed_schedules_and_slots(
    session: AsyncSession,
    doctors: list[Doctor],
) -> tuple[int, int]:
    sch_repo = ScheduleRepository()
    slot_repo = TimeSlotRepository()

    schedules_created = 0
    slots_created = 0

    today = datetime.now(tz=timezone.utc).date()
    workdays = _workdays(today, WORKDAYS_AHEAD)

    for doctor in doctors:
        for wd in workdays:
            existing = await sch_repo.get_by_doctor_date(session, doctor.id, wd)
            if existing is not None:
                continue

            starts_at = datetime.combine(
                wd, time(hour=WORK_START_HOUR), tzinfo=timezone.utc
            )
            ends_at = datetime.combine(
                wd, time(hour=WORK_END_HOUR), tzinfo=timezone.utc
            )
            wd_dt = datetime(wd.year, wd.month, wd.day, tzinfo=timezone.utc)

            schedule = await sch_repo.create(
                session,
                doctor_id=doctor.id,
                work_date=wd_dt,
                starts_at=starts_at,
                ends_at=ends_at,
                cabinet_id=None,
            )
            schedules_created += 1

            delta = timedelta(minutes=SLOT_DURATION_MIN)
            slot_data: list[dict] = []
            cursor = starts_at
            while cursor + delta <= ends_at:
                slot_data.append(
                    {
                        "schedule_id": schedule.id,
                        "starts_at": cursor,
                        "ends_at": cursor + delta,
                    }
                )
                cursor += delta
            if slot_data:
                await slot_repo.bulk_create(session, slot_data)
                slots_created += len(slot_data)

    return schedules_created, slots_created


async def _seed(settings: Settings) -> None:
    log.info("seed_start")
    engine = create_engine(settings)
    session_factory = create_session_factory(engine)

    try:
        async with session_factory() as session:
            specialties = await _seed_specialties(session)
            cabinets_created = await _seed_cabinets(session)
            services_created = await _seed_medical_services(session)
            doctors = await _seed_doctors(session, specialties)
            schedules_created, slots_created = await _seed_schedules_and_slots(
                session, doctors
            )
            await session.commit()

        log.info(
            "seed_done",
            specialties=len(specialties),
            cabinets_created=cabinets_created,
            services_created=services_created,
            doctors=len(doctors),
            schedules_created=schedules_created,
            slots_created=slots_created,
        )
    finally:
        await dispose_engine(engine)


def run(settings: Settings) -> None:
    try:
        asyncio.run(_seed(settings))
    except Exception:
        log.exception("seed_failed")
        sys.exit(1)
    sys.exit(0)
