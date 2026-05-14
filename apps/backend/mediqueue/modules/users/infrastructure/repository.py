"""Репозитории схемы users: пациенты, врачи, специальности."""

from __future__ import annotations

import uuid
from typing import TYPE_CHECKING

from sqlalchemy import func, select, update

from mediqueue.modules.users.infrastructure.models import Doctor, Patient, Specialty

if TYPE_CHECKING:
    from sqlalchemy.ext.asyncio import AsyncSession


class SpecialtyRepository:
    async def create(
        self,
        session: AsyncSession,
        *,
        name: str,
        description: str | None = None,
    ) -> Specialty:
        specialty = Specialty(name=name, description=description)
        session.add(specialty)
        await session.flush()
        await session.refresh(specialty)
        return specialty

    async def get_by_id(
        self, session: AsyncSession, specialty_id: uuid.UUID
    ) -> Specialty | None:
        result = await session.execute(
            select(Specialty).where(Specialty.id == specialty_id)
        )
        return result.scalar_one_or_none()

    async def get_by_name(self, session: AsyncSession, name: str) -> Specialty | None:
        result = await session.execute(
            select(Specialty).where(Specialty.name == name)
        )
        return result.scalar_one_or_none()

    async def list_all(self, session: AsyncSession) -> list[Specialty]:
        result = await session.execute(select(Specialty).order_by(Specialty.name))
        return list(result.scalars().all())


class PatientRepository:
    async def create(
        self,
        session: AsyncSession,
        *,
        user_id: uuid.UUID,
        phone: str | None = None,
        birth_date_str: str | None = None,
    ) -> Patient:
        from datetime import date

        bd = date.fromisoformat(birth_date_str) if birth_date_str else None
        patient = Patient(user_id=user_id, phone=phone, birth_date=bd)
        session.add(patient)
        await session.flush()
        await session.refresh(patient)
        return patient

    async def get_by_user_id(
        self, session: AsyncSession, user_id: uuid.UUID
    ) -> Patient | None:
        result = await session.execute(
            select(Patient).where(Patient.user_id == user_id)
        )
        return result.scalar_one_or_none()

    async def update(
        self,
        session: AsyncSession,
        *,
        user_id: uuid.UUID,
        phone: str | None,
        birth_date_str: str | None,
    ) -> Patient | None:
        from datetime import date

        bd = date.fromisoformat(birth_date_str) if birth_date_str else None
        values: dict = {}
        if phone is not None:
            values["phone"] = phone or None
        if birth_date_str is not None:
            values["birth_date"] = bd
        if not values:
            return await self.get_by_user_id(session, user_id)

        await session.execute(
            update(Patient).where(Patient.user_id == user_id).values(**values)
        )
        await session.flush()
        return await self.get_by_user_id(session, user_id)


class DoctorRepository:
    async def create(
        self,
        session: AsyncSession,
        *,
        user_id: uuid.UUID,
        specialty_id: uuid.UUID,
        bio: str | None = None,
    ) -> Doctor:
        doctor = Doctor(user_id=user_id, specialty_id=specialty_id, bio=bio)
        session.add(doctor)
        await session.flush()
        await session.refresh(doctor, ["specialty"])
        return doctor

    async def get_by_user_id(
        self, session: AsyncSession, user_id: uuid.UUID
    ) -> Doctor | None:
        from sqlalchemy.orm import selectinload

        result = await session.execute(
            select(Doctor)
            .options(selectinload(Doctor.specialty))
            .where(Doctor.user_id == user_id)
        )
        return result.scalar_one_or_none()

    async def list_doctors(
        self,
        session: AsyncSession,
        *,
        specialty_id: uuid.UUID | None = None,
        limit: int = 20,
        offset: int = 0,
    ) -> tuple[list[Doctor], int]:
        from sqlalchemy.orm import selectinload

        base = select(Doctor).options(selectinload(Doctor.specialty))
        count_q = select(func.count()).select_from(Doctor)
        if specialty_id is not None:
            base = base.where(Doctor.specialty_id == specialty_id)
            count_q = count_q.where(Doctor.specialty_id == specialty_id)

        total_res = await session.execute(count_q)
        total = total_res.scalar_one()

        rows = await session.execute(
            base.order_by(Doctor.created_at).limit(limit).offset(offset)
        )
        return list(rows.scalars().all()), total
