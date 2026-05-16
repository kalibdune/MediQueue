"""Use cases AdminService: справочники (update/delete) + пользователи."""

from __future__ import annotations

import uuid
from dataclasses import dataclass
from typing import TYPE_CHECKING

from sqlalchemy.exc import IntegrityError

from mediqueue.common.enums import Currency
from mediqueue.common.errors import ConflictError, NotFoundError, ValidationFailedError
from mediqueue.modules.admin.infrastructure.repository import (
    AdminCabinetRepository,
    AdminMedicalServiceRepository,
    AdminSpecialtyRepository,
    AdminUserRepository,
)

if TYPE_CHECKING:
    from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

    from mediqueue.modules.auth.infrastructure.models import AuthUser
    from mediqueue.modules.schedule.infrastructure.models import Cabinet, MedicalService
    from mediqueue.modules.users.infrastructure.models import Specialty


ALLOWED_ROLES = frozenset({"patient", "doctor", "admin"})
ALLOWED_CURRENCIES = frozenset(c.value for c in Currency)


# ---------- DTOs ----------


@dataclass(frozen=True, slots=True)
class SpecialtyDTO:
    id: str
    name: str
    description: str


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
    currency: str
    description: str


@dataclass(frozen=True, slots=True)
class AuthUserDTO:
    id: str
    email: str
    first_name: str
    last_name: str
    role: str
    is_active: bool
    created_at: str


@dataclass(frozen=True, slots=True)
class AuthUserListDTO:
    users: list[AuthUserDTO]
    total: int


# ---------- Converters ----------


def _specialty_to_dto(s: Specialty) -> SpecialtyDTO:
    return SpecialtyDTO(
        id=str(s.id),
        name=s.name,
        description=s.description or "",
    )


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
        currency=s.currency,
        description=s.description or "",
    )


def _user_to_dto(u: AuthUser) -> AuthUserDTO:
    return AuthUserDTO(
        id=str(u.id),
        email=u.email,
        first_name=u.first_name,
        last_name=u.last_name,
        role=u.role,
        is_active=u.is_active,
        created_at=u.created_at.isoformat(),
    )


# ---------- Specialty use cases ----------


class UpdateSpecialtyUseCase:
    def __init__(self, session_factory: async_sessionmaker[AsyncSession]) -> None:
        self._session_factory = session_factory
        self._repo = AdminSpecialtyRepository()

    async def execute(
        self,
        *,
        specialty_id: str,
        name: str | None = None,
        description: str | None = None,
        clear_description: bool = False,
    ) -> SpecialtyDTO:
        sid = uuid.UUID(specialty_id)
        values: dict = {}
        if name:
            if not name.strip():
                raise ValidationFailedError("Specialty name cannot be empty")
            values["name"] = name
        if clear_description:
            values["description"] = None
        elif description:
            values["description"] = description

        async with self._session_factory() as session:
            current = await self._repo.get_by_id(session, sid)
            if current is None:
                raise NotFoundError("Specialty not found")
            if "name" in values and values["name"] != current.name:
                clash = await self._repo.get_by_name(session, values["name"])
                if clash is not None:
                    raise ConflictError(f"Specialty '{values['name']}' already exists")
            updated = await self._repo.update_fields(session, sid, values)
            await session.commit()
            assert updated is not None  # noqa: S101 - guarded by get_by_id above
            return _specialty_to_dto(updated)


class DeleteSpecialtyUseCase:
    def __init__(self, session_factory: async_sessionmaker[AsyncSession]) -> None:
        self._session_factory = session_factory
        self._repo = AdminSpecialtyRepository()

    async def execute(self, *, specialty_id: str) -> None:
        sid = uuid.UUID(specialty_id)
        async with self._session_factory() as session:
            current = await self._repo.get_by_id(session, sid)
            if current is None:
                raise NotFoundError("Specialty not found")
            try:
                await self._repo.delete(session, sid)
                await session.commit()
            except IntegrityError as e:
                await session.rollback()
                # RESTRICT FK from doctors.specialty_id
                raise ConflictError(
                    "Specialty is referenced by doctors and cannot be deleted"
                ) from e


# ---------- Cabinet use cases ----------


class UpdateCabinetUseCase:
    def __init__(self, session_factory: async_sessionmaker[AsyncSession]) -> None:
        self._session_factory = session_factory
        self._repo = AdminCabinetRepository()

    async def execute(
        self,
        *,
        cabinet_id: str,
        number: str | None = None,
        floor: int | None = None,
        clear_floor: bool = False,
        description: str | None = None,
        clear_description: bool = False,
    ) -> CabinetDTO:
        cid = uuid.UUID(cabinet_id)
        values: dict = {}
        if number:
            if not number.strip():
                raise ValidationFailedError("Cabinet number cannot be empty")
            values["number"] = number
        if clear_floor:
            values["floor"] = None
        elif floor:
            values["floor"] = floor
        if clear_description:
            values["description"] = None
        elif description:
            values["description"] = description

        async with self._session_factory() as session:
            current = await self._repo.get_by_id(session, cid)
            if current is None:
                raise NotFoundError("Cabinet not found")
            if "number" in values and values["number"] != current.number:
                clash = await self._repo.get_by_number(session, values["number"])
                if clash is not None:
                    raise ConflictError(f"Cabinet '{values['number']}' already exists")
            updated = await self._repo.update_fields(session, cid, values)
            await session.commit()
            assert updated is not None  # noqa: S101
            return _cabinet_to_dto(updated)


class DeleteCabinetUseCase:
    def __init__(self, session_factory: async_sessionmaker[AsyncSession]) -> None:
        self._session_factory = session_factory
        self._repo = AdminCabinetRepository()

    async def execute(self, *, cabinet_id: str) -> None:
        cid = uuid.UUID(cabinet_id)
        async with self._session_factory() as session:
            current = await self._repo.get_by_id(session, cid)
            if current is None:
                raise NotFoundError("Cabinet not found")
            # schedules.cabinet_id ON DELETE SET NULL → удаление безопасно
            await self._repo.delete(session, cid)
            await session.commit()


# ---------- Medical service use cases ----------


class UpdateMedicalServiceUseCase:
    def __init__(self, session_factory: async_sessionmaker[AsyncSession]) -> None:
        self._session_factory = session_factory
        self._repo = AdminMedicalServiceRepository()

    async def execute(
        self,
        *,
        service_id: str,
        name: str | None = None,
        duration_minutes: int | None = None,
        price_cents: int | None = None,
        currency: str | None = None,
        description: str | None = None,
        clear_description: bool = False,
    ) -> MedicalServiceDTO:
        sid = uuid.UUID(service_id)
        values: dict = {}
        if name:
            if not name.strip():
                raise ValidationFailedError("Service name cannot be empty")
            values["name"] = name
        if duration_minutes is not None:
            if duration_minutes <= 0:
                raise ValidationFailedError("Duration must be positive")
            values["duration_minutes"] = duration_minutes
        if price_cents is not None:
            if price_cents < 0:
                raise ValidationFailedError("Price cannot be negative")
            values["price_cents"] = price_cents
        if currency:
            if currency not in ALLOWED_CURRENCIES:
                raise ValidationFailedError(
                    f"Unknown currency '{currency}'. Allowed: {sorted(ALLOWED_CURRENCIES)}"
                )
            values["currency"] = currency
        if clear_description:
            values["description"] = None
        elif description:
            values["description"] = description

        async with self._session_factory() as session:
            current = await self._repo.get_by_id(session, sid)
            if current is None:
                raise NotFoundError("Medical service not found")
            if "name" in values and values["name"] != current.name:
                clash = await self._repo.get_by_name(session, values["name"])
                if clash is not None:
                    raise ConflictError(f"Medical service '{values['name']}' already exists")
            updated = await self._repo.update_fields(session, sid, values)
            await session.commit()
            assert updated is not None  # noqa: S101
            return _service_to_dto(updated)


class DeleteMedicalServiceUseCase:
    def __init__(self, session_factory: async_sessionmaker[AsyncSession]) -> None:
        self._session_factory = session_factory
        self._repo = AdminMedicalServiceRepository()

    async def execute(self, *, service_id: str) -> None:
        sid = uuid.UUID(service_id)
        async with self._session_factory() as session:
            current = await self._repo.get_by_id(session, sid)
            if current is None:
                raise NotFoundError("Medical service not found")
            await self._repo.delete(session, sid)
            await session.commit()


# ---------- User use cases ----------


class ListUsersUseCase:
    def __init__(self, session_factory: async_sessionmaker[AsyncSession]) -> None:
        self._session_factory = session_factory
        self._repo = AdminUserRepository()

    async def execute(
        self,
        *,
        role: str = "",
        query: str = "",
        limit: int = 20,
        offset: int = 0,
    ) -> AuthUserListDTO:
        if role and role not in ALLOWED_ROLES:
            raise ValidationFailedError(f"Unknown role: {role}")
        limit = max(1, min(limit or 20, 100))
        offset = max(0, offset)
        async with self._session_factory() as session:
            users, total = await self._repo.list_users(
                session,
                role=role or None,
                query=query or None,
                limit=limit,
                offset=offset,
            )
            return AuthUserListDTO(
                users=[_user_to_dto(u) for u in users],
                total=total,
            )


class SetUserActiveUseCase:
    def __init__(self, session_factory: async_sessionmaker[AsyncSession]) -> None:
        self._session_factory = session_factory
        self._repo = AdminUserRepository()

    async def execute(self, *, user_id: str, is_active: bool) -> AuthUserDTO:
        uid = uuid.UUID(user_id)
        async with self._session_factory() as session:
            current = await self._repo.get_by_id(session, uid)
            if current is None:
                raise NotFoundError("User not found")
            if current.is_active == is_active:
                return _user_to_dto(current)
            updated = await self._repo.set_active(session, uid, is_active=is_active)
            await session.commit()
            assert updated is not None  # noqa: S101
            return _user_to_dto(updated)


class ChangeUserRoleUseCase:
    def __init__(self, session_factory: async_sessionmaker[AsyncSession]) -> None:
        self._session_factory = session_factory
        self._repo = AdminUserRepository()

    async def execute(self, *, user_id: str, role: str) -> AuthUserDTO:
        if role not in ALLOWED_ROLES:
            raise ValidationFailedError(f"Unknown role: {role}")
        uid = uuid.UUID(user_id)
        async with self._session_factory() as session:
            current = await self._repo.get_by_id(session, uid)
            if current is None:
                raise NotFoundError("User not found")
            if current.role == role:
                return _user_to_dto(current)
            updated = await self._repo.set_role(session, uid, role=role)
            await session.commit()
            assert updated is not None  # noqa: S101
            return _user_to_dto(updated)
