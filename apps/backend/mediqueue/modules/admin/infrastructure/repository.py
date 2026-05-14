"""Репозиторий admin-операций: update/delete справочников + поиск/обновление пользователей."""

from __future__ import annotations

import uuid
from typing import TYPE_CHECKING

from sqlalchemy import delete, func, or_, select, update

from mediqueue.modules.auth.infrastructure.models import AuthUser
from mediqueue.modules.schedule.infrastructure.models import Cabinet, MedicalService
from mediqueue.modules.users.infrastructure.models import Specialty

if TYPE_CHECKING:
    from sqlalchemy.ext.asyncio import AsyncSession


class AdminSpecialtyRepository:
    async def get_by_id(
        self, session: AsyncSession, specialty_id: uuid.UUID
    ) -> Specialty | None:
        result = await session.execute(
            select(Specialty).where(Specialty.id == specialty_id)
        )
        return result.scalar_one_or_none()

    async def get_by_name(self, session: AsyncSession, name: str) -> Specialty | None:
        result = await session.execute(select(Specialty).where(Specialty.name == name))
        return result.scalar_one_or_none()

    async def update_fields(
        self,
        session: AsyncSession,
        specialty_id: uuid.UUID,
        values: dict,
    ) -> Specialty | None:
        if not values:
            return await self.get_by_id(session, specialty_id)
        await session.execute(
            update(Specialty).where(Specialty.id == specialty_id).values(**values)
        )
        await session.flush()
        return await self.get_by_id(session, specialty_id)

    async def delete(self, session: AsyncSession, specialty_id: uuid.UUID) -> int:
        result = await session.execute(
            delete(Specialty).where(Specialty.id == specialty_id)
        )
        await session.flush()
        return result.rowcount or 0


class AdminCabinetRepository:
    async def get_by_id(
        self, session: AsyncSession, cabinet_id: uuid.UUID
    ) -> Cabinet | None:
        result = await session.execute(select(Cabinet).where(Cabinet.id == cabinet_id))
        return result.scalar_one_or_none()

    async def get_by_number(self, session: AsyncSession, number: str) -> Cabinet | None:
        result = await session.execute(select(Cabinet).where(Cabinet.number == number))
        return result.scalar_one_or_none()

    async def update_fields(
        self,
        session: AsyncSession,
        cabinet_id: uuid.UUID,
        values: dict,
    ) -> Cabinet | None:
        if not values:
            return await self.get_by_id(session, cabinet_id)
        await session.execute(
            update(Cabinet).where(Cabinet.id == cabinet_id).values(**values)
        )
        await session.flush()
        return await self.get_by_id(session, cabinet_id)

    async def delete(self, session: AsyncSession, cabinet_id: uuid.UUID) -> int:
        result = await session.execute(delete(Cabinet).where(Cabinet.id == cabinet_id))
        await session.flush()
        return result.rowcount or 0


class AdminMedicalServiceRepository:
    async def get_by_id(
        self, session: AsyncSession, service_id: uuid.UUID
    ) -> MedicalService | None:
        result = await session.execute(
            select(MedicalService).where(MedicalService.id == service_id)
        )
        return result.scalar_one_or_none()

    async def get_by_name(
        self, session: AsyncSession, name: str
    ) -> MedicalService | None:
        result = await session.execute(
            select(MedicalService).where(MedicalService.name == name)
        )
        return result.scalar_one_or_none()

    async def update_fields(
        self,
        session: AsyncSession,
        service_id: uuid.UUID,
        values: dict,
    ) -> MedicalService | None:
        if not values:
            return await self.get_by_id(session, service_id)
        await session.execute(
            update(MedicalService).where(MedicalService.id == service_id).values(**values)
        )
        await session.flush()
        return await self.get_by_id(session, service_id)

    async def delete(self, session: AsyncSession, service_id: uuid.UUID) -> int:
        result = await session.execute(
            delete(MedicalService).where(MedicalService.id == service_id)
        )
        await session.flush()
        return result.rowcount or 0


class AdminUserRepository:
    async def get_by_id(
        self, session: AsyncSession, user_id: uuid.UUID
    ) -> AuthUser | None:
        result = await session.execute(select(AuthUser).where(AuthUser.id == user_id))
        return result.scalar_one_or_none()

    async def list_users(
        self,
        session: AsyncSession,
        *,
        role: str | None = None,
        query: str | None = None,
        limit: int = 20,
        offset: int = 0,
    ) -> tuple[list[AuthUser], int]:
        base = select(AuthUser)
        count_q = select(func.count()).select_from(AuthUser)
        if role:
            base = base.where(AuthUser.role == role)
            count_q = count_q.where(AuthUser.role == role)
        if query:
            pattern = f"%{query.lower()}%"
            cond = or_(
                func.lower(AuthUser.email).like(pattern),
                func.lower(AuthUser.full_name).like(pattern),
            )
            base = base.where(cond)
            count_q = count_q.where(cond)

        total = (await session.execute(count_q)).scalar_one()
        rows = await session.execute(
            base.order_by(AuthUser.created_at.desc()).limit(limit).offset(offset)
        )
        return list(rows.scalars().all()), total

    async def set_active(
        self, session: AsyncSession, user_id: uuid.UUID, *, is_active: bool
    ) -> AuthUser | None:
        await session.execute(
            update(AuthUser).where(AuthUser.id == user_id).values(is_active=is_active)
        )
        await session.flush()
        return await self.get_by_id(session, user_id)

    async def set_role(
        self, session: AsyncSession, user_id: uuid.UUID, *, role: str
    ) -> AuthUser | None:
        await session.execute(
            update(AuthUser).where(AuthUser.id == user_id).values(role=role)
        )
        await session.flush()
        return await self.get_by_id(session, user_id)
