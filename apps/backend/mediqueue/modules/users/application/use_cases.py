"""Use cases UserService: пациенты, врачи, специальности."""

from __future__ import annotations

import uuid
from dataclasses import dataclass
from typing import TYPE_CHECKING

from mediqueue.common.errors import ConflictError, NotFoundError, ValidationFailedError
from mediqueue.modules.users.infrastructure.repository import (
    DoctorRepository,
    PatientRepository,
    SpecialtyRepository,
)

if TYPE_CHECKING:
    from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

    from mediqueue.modules.users.infrastructure.models import Doctor, Patient, Specialty


# ---------- DTOs ----------


@dataclass(frozen=True, slots=True)
class SpecialtyDTO:
    id: str
    name: str
    description: str


@dataclass(frozen=True, slots=True)
class PatientDTO:
    id: str
    user_id: str
    phone: str
    birth_date: str  # "YYYY-MM-DD" or ""
    created_at: str  # ISO 8601


@dataclass(frozen=True, slots=True)
class DoctorDTO:
    id: str
    user_id: str
    first_name: str  # из связанного auth.auth_users
    last_name: str
    specialty_id: str
    specialty_name: str
    bio: str
    created_at: str


@dataclass(frozen=True, slots=True)
class DoctorListDTO:
    doctors: list[DoctorDTO]
    total: int


# ---------- Converters ----------


def _specialty_to_dto(s: Specialty) -> SpecialtyDTO:
    return SpecialtyDTO(
        id=str(s.id),
        name=s.name,
        description=s.description or "",
    )


def _patient_to_dto(p: Patient) -> PatientDTO:
    return PatientDTO(
        id=str(p.id),
        user_id=str(p.user_id),
        phone=p.phone or "",
        birth_date=p.birth_date.isoformat() if p.birth_date else "",
        created_at=p.created_at.isoformat(),
    )


def _doctor_to_dto(d: Doctor) -> DoctorDTO:
    return DoctorDTO(
        id=str(d.id),
        user_id=str(d.user_id),
        first_name=d.auth_user.first_name if d.auth_user else "",
        last_name=d.auth_user.last_name if d.auth_user else "",
        specialty_id=str(d.specialty_id),
        specialty_name=d.specialty.name if d.specialty else "",
        bio=d.bio or "",
        created_at=d.created_at.isoformat(),
    )


# ---------- Specialty use cases ----------


class CreateSpecialtyUseCase:
    def __init__(self, session_factory: async_sessionmaker[AsyncSession]) -> None:
        self._session_factory = session_factory
        self._repo = SpecialtyRepository()

    async def execute(self, *, name: str, description: str = "") -> SpecialtyDTO:
        if not name.strip():
            raise ValidationFailedError("Specialty name cannot be empty")
        async with self._session_factory() as session:
            existing = await self._repo.get_by_name(session, name)
            if existing is not None:
                raise ConflictError(f"Specialty '{name}' already exists")
            specialty = await self._repo.create(session, name=name, description=description or None)
            await session.commit()
            return _specialty_to_dto(specialty)


class ListSpecialtiesUseCase:
    def __init__(self, session_factory: async_sessionmaker[AsyncSession]) -> None:
        self._session_factory = session_factory
        self._repo = SpecialtyRepository()

    async def execute(self) -> list[SpecialtyDTO]:
        async with self._session_factory() as session:
            specialties = await self._repo.list_all(session)
            return [_specialty_to_dto(s) for s in specialties]


# ---------- Patient use cases ----------


class CreatePatientUseCase:
    def __init__(self, session_factory: async_sessionmaker[AsyncSession]) -> None:
        self._session_factory = session_factory
        self._repo = PatientRepository()

    async def execute(
        self,
        *,
        user_id: str,
        phone: str = "",
        birth_date: str = "",
    ) -> PatientDTO:
        uid = uuid.UUID(user_id)
        async with self._session_factory() as session:
            existing = await self._repo.get_by_user_id(session, uid)
            if existing is not None:
                raise ConflictError("Patient profile already exists for this user")
            patient = await self._repo.create(
                session,
                user_id=uid,
                phone=phone or None,
                birth_date_str=birth_date or None,
            )
            await session.commit()
            return _patient_to_dto(patient)


class GetPatientUseCase:
    def __init__(self, session_factory: async_sessionmaker[AsyncSession]) -> None:
        self._session_factory = session_factory
        self._repo = PatientRepository()

    async def execute(self, *, user_id: str) -> PatientDTO:
        uid = uuid.UUID(user_id)
        async with self._session_factory() as session:
            patient = await self._repo.get_by_user_id(session, uid)
            if patient is None:
                raise NotFoundError("Patient not found")
            return _patient_to_dto(patient)


class UpdatePatientUseCase:
    def __init__(self, session_factory: async_sessionmaker[AsyncSession]) -> None:
        self._session_factory = session_factory
        self._repo = PatientRepository()

    async def execute(
        self,
        *,
        user_id: str,
        phone: str | None = None,
        birth_date: str | None = None,
    ) -> PatientDTO:
        uid = uuid.UUID(user_id)
        async with self._session_factory() as session:
            patient = await self._repo.update(
                session,
                user_id=uid,
                phone=phone,
                birth_date_str=birth_date or None,
            )
            if patient is None:
                raise NotFoundError("Patient not found")
            await session.commit()
            return _patient_to_dto(patient)


# ---------- Doctor use cases ----------


class CreateDoctorUseCase:
    def __init__(self, session_factory: async_sessionmaker[AsyncSession]) -> None:
        self._session_factory = session_factory
        self._doctors = DoctorRepository()
        self._specialties = SpecialtyRepository()

    async def execute(
        self,
        *,
        user_id: str,
        specialty_id: str,
        bio: str = "",
    ) -> DoctorDTO:
        uid = uuid.UUID(user_id)
        sid = uuid.UUID(specialty_id)
        async with self._session_factory() as session:
            if await self._specialties.get_by_id(session, sid) is None:
                raise NotFoundError("Specialty not found")
            existing = await self._doctors.get_by_user_id(session, uid)
            if existing is not None:
                raise ConflictError("Doctor profile already exists for this user")
            doctor = await self._doctors.create(
                session, user_id=uid, specialty_id=sid, bio=bio or None
            )
            await session.commit()
            return _doctor_to_dto(doctor)


class GetDoctorUseCase:
    def __init__(self, session_factory: async_sessionmaker[AsyncSession]) -> None:
        self._session_factory = session_factory
        self._repo = DoctorRepository()

    async def execute(self, *, user_id: str) -> DoctorDTO:
        uid = uuid.UUID(user_id)
        async with self._session_factory() as session:
            doctor = await self._repo.get_by_user_id(session, uid)
            if doctor is None:
                raise NotFoundError("Doctor not found")
            return _doctor_to_dto(doctor)


class ListDoctorsUseCase:
    def __init__(self, session_factory: async_sessionmaker[AsyncSession]) -> None:
        self._session_factory = session_factory
        self._repo = DoctorRepository()

    async def execute(
        self,
        *,
        specialty_id: str = "",
        limit: int = 20,
        offset: int = 0,
    ) -> DoctorListDTO:
        sid = uuid.UUID(specialty_id) if specialty_id else None
        limit = max(1, min(limit or 20, 100))
        offset = max(0, offset)
        async with self._session_factory() as session:
            doctors, total = await self._repo.list_doctors(
                session, specialty_id=sid, limit=limit, offset=offset
            )
            return DoctorListDTO(
                doctors=[_doctor_to_dto(d) for d in doctors],
                total=total,
            )
