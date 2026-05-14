"""Use cases AppointmentService.

Защита от двойного бронирования (два уровня):
  1. SELECT ... FOR UPDATE на schedule.time_slots — сериализует конкурентные попытки
     забронировать один слот внутри одной PG-транзакции.
  2. Partial UNIQUE index на appointments(slot_id) WHERE status NOT IN (cancelled/no_show) —
     страхует от race condition при параллельных транзакциях READ COMMITTED.

Оба барьера находятся в одном сервисе (appointment-service), работающем с той же PG,
поэтому ACID-гарантии сохраняются без распределённых транзакций и саг.
"""

from __future__ import annotations

import uuid
from dataclasses import dataclass
from datetime import date, datetime
from typing import TYPE_CHECKING

from mediqueue.common.errors import (
    AuthorizationError,
    ConflictError,
    NotFoundError,
    ValidationFailedError,
)
from mediqueue.modules.appointments.infrastructure.models import APPOINTMENT_STATUSES
from mediqueue.modules.appointments.infrastructure.repository import (
    AppointmentRepository,
    OutboxRepository,
)

if TYPE_CHECKING:
    from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

    from mediqueue.modules.appointments.infrastructure.models import Appointment


# ---------- DTO ----------

@dataclass(frozen=True, slots=True)
class AppointmentDTO:
    id: str
    patient_id: str
    doctor_id: str
    slot_id: str
    service_id: str
    starts_at: str
    ends_at: str
    status: str
    notes: str
    idempotency_key: str
    created_at: str
    updated_at: str


@dataclass(frozen=True, slots=True)
class AppointmentListDTO:
    appointments: list[AppointmentDTO]
    total: int


# ---------- Converter ----------

def _to_dto(a: Appointment) -> AppointmentDTO:
    return AppointmentDTO(
        id=str(a.id),
        patient_id=str(a.patient_id),
        doctor_id=str(a.doctor_id),
        slot_id=str(a.slot_id),
        service_id=str(a.service_id) if a.service_id else "",
        starts_at=a.starts_at.isoformat(),
        ends_at=a.ends_at.isoformat(),
        status=a.status,
        notes=a.notes or "",
        idempotency_key=a.idempotency_key or "",
        created_at=a.created_at.isoformat(),
        updated_at=a.updated_at.isoformat(),
    )


# ---------- Use cases ----------

class BookAppointmentUseCase:
    def __init__(self, session_factory: async_sessionmaker[AsyncSession]) -> None:
        self._session_factory = session_factory
        self._repo = AppointmentRepository()
        self._outbox = OutboxRepository()

    async def execute(
        self,
        *,
        patient_id: str,
        doctor_id: str,
        slot_id: str,
        service_id: str = "",
        notes: str = "",
        idempotency_key: str = "",
    ) -> AppointmentDTO:
        pid = uuid.UUID(patient_id)
        did = uuid.UUID(doctor_id)
        sid = uuid.UUID(slot_id)
        svc_id = uuid.UUID(service_id) if service_id else None

        async with self._session_factory() as session:
            # Idempotency: если запрос уже обрабатывался — вернуть существующую запись.
            if idempotency_key:
                existing = await self._repo.get_by_idempotency_key(
                    session, idempotency_key
                )
                if existing is not None:
                    return _to_dto(existing)

            # Барьер 1: SELECT FOR UPDATE — захватываем строку слота эксклюзивно.
            slot = await self._repo.lock_slot_for_update(session, sid)
            if slot is None:
                raise NotFoundError("Slot not found")
            if slot.is_reserved:
                raise ConflictError("Slot is already reserved")

            # Обновляем слот и создаём запись в одной транзакции.
            await self._repo.mark_slot_reserved(session, sid)
            appointment = await self._repo.create(
                session,
                patient_id=pid,
                doctor_id=did,
                slot_id=sid,
                service_id=svc_id,
                starts_at=slot.starts_at,
                ends_at=slot.ends_at,
                notes=notes or None,
                idempotency_key=idempotency_key or None,
            )
            # Барьер 2 срабатывает автоматически при INSERT — partial UNIQUE index в PG.

            # Outbox: уведомить пациента об успешной записи.
            user_id = await self._repo.get_patient_user_id(session, pid)
            if user_id is not None:
                await self._outbox.create(
                    session,
                    aggregate_type="appointment",
                    aggregate_id=str(appointment.id),
                    event_type="appointment.booked",
                    payload={
                        "appointment_id": str(appointment.id),
                        "user_id": str(user_id),
                        "doctor_id": str(did),
                        "starts_at": appointment.starts_at.isoformat(),
                        "ends_at": appointment.ends_at.isoformat(),
                    },
                )

            await session.commit()
            return _to_dto(appointment)


class GetAppointmentUseCase:
    def __init__(self, session_factory: async_sessionmaker[AsyncSession]) -> None:
        self._session_factory = session_factory
        self._repo = AppointmentRepository()

    async def execute(self, *, appointment_id: str) -> AppointmentDTO:
        aid = uuid.UUID(appointment_id)
        async with self._session_factory() as session:
            appointment = await self._repo.get_by_id(session, aid)
            if appointment is None:
                raise NotFoundError("Appointment not found")
            return _to_dto(appointment)


class CancelAppointmentUseCase:
    def __init__(self, session_factory: async_sessionmaker[AsyncSession]) -> None:
        self._session_factory = session_factory
        self._repo = AppointmentRepository()
        self._outbox = OutboxRepository()

    async def execute(
        self, *, appointment_id: str, reason: str = "patient"
    ) -> AppointmentDTO:
        if reason not in ("patient", "clinic"):
            raise ValidationFailedError("reason must be 'patient' or 'clinic'")
        new_status = (
            "cancelled_by_patient" if reason == "patient" else "cancelled_by_clinic"
        )
        aid = uuid.UUID(appointment_id)

        async with self._session_factory() as session:
            appointment = await self._repo.get_by_id(session, aid)
            if appointment is None:
                raise NotFoundError("Appointment not found")
            if appointment.status in (
                "cancelled_by_patient",
                "cancelled_by_clinic",
                "no_show",
            ):
                raise ConflictError("Appointment is already cancelled")
            if appointment.status == "completed":
                raise ConflictError("Cannot cancel a completed appointment")

            await self._repo.update_status(session, aid, new_status)
            # Освобождаем слот в той же транзакции.
            await self._repo.mark_slot_free(session, appointment.slot_id)
            updated = await self._repo.get_by_id(session, aid)

            # Outbox: уведомить пациента об отмене.
            user_id = await self._repo.get_patient_user_id(session, appointment.patient_id)
            if user_id is not None:
                await self._outbox.create(
                    session,
                    aggregate_type="appointment",
                    aggregate_id=str(aid),
                    event_type="appointment.cancelled",
                    payload={
                        "appointment_id": str(aid),
                        "user_id": str(user_id),
                        "status": new_status,
                        "starts_at": appointment.starts_at.isoformat(),
                    },
                )

            await session.commit()
            return _to_dto(updated)  # type: ignore[arg-type]


class ConfirmAppointmentUseCase:
    def __init__(self, session_factory: async_sessionmaker[AsyncSession]) -> None:
        self._session_factory = session_factory
        self._repo = AppointmentRepository()

    async def execute(self, *, appointment_id: str) -> AppointmentDTO:
        aid = uuid.UUID(appointment_id)
        async with self._session_factory() as session:
            appointment = await self._repo.get_by_id(session, aid)
            if appointment is None:
                raise NotFoundError("Appointment not found")
            if appointment.status != "created":
                raise ConflictError(
                    f"Cannot confirm appointment in status '{appointment.status}'"
                )
            updated = await self._repo.update_status(session, aid, "confirmed")
            await session.commit()
            return _to_dto(updated)  # type: ignore[arg-type]


class CompleteAppointmentUseCase:
    def __init__(self, session_factory: async_sessionmaker[AsyncSession]) -> None:
        self._session_factory = session_factory
        self._repo = AppointmentRepository()

    async def execute(self, *, appointment_id: str) -> AppointmentDTO:
        aid = uuid.UUID(appointment_id)
        async with self._session_factory() as session:
            appointment = await self._repo.get_by_id(session, aid)
            if appointment is None:
                raise NotFoundError("Appointment not found")
            if appointment.status not in ("created", "confirmed"):
                raise ConflictError(
                    f"Cannot complete appointment in status '{appointment.status}'"
                )
            updated = await self._repo.update_status(session, aid, "completed")
            await session.commit()
            return _to_dto(updated)  # type: ignore[arg-type]


class ListPatientAppointmentsUseCase:
    def __init__(self, session_factory: async_sessionmaker[AsyncSession]) -> None:
        self._session_factory = session_factory
        self._repo = AppointmentRepository()

    async def execute(
        self,
        *,
        patient_id: str,
        status: str = "",
        limit: int = 20,
        offset: int = 0,
    ) -> AppointmentListDTO:
        if status and status not in APPOINTMENT_STATUSES:
            raise ValidationFailedError(f"Unknown status: {status}")
        pid = uuid.UUID(patient_id)
        limit = max(1, min(limit or 20, 100))
        offset = max(0, offset)
        async with self._session_factory() as session:
            rows, total = await self._repo.list_by_patient(
                session,
                patient_id=pid,
                status=status or None,
                limit=limit,
                offset=offset,
            )
            return AppointmentListDTO(
                appointments=[_to_dto(a) for a in rows], total=total
            )


class ListDoctorAppointmentsUseCase:
    def __init__(self, session_factory: async_sessionmaker[AsyncSession]) -> None:
        self._session_factory = session_factory
        self._repo = AppointmentRepository()

    async def execute(
        self,
        *,
        doctor_id: str,
        date_from: str = "",
        date_to: str = "",
        status: str = "",
        limit: int = 20,
        offset: int = 0,
    ) -> AppointmentListDTO:
        if status and status not in APPOINTMENT_STATUSES:
            raise ValidationFailedError(f"Unknown status: {status}")
        did = uuid.UUID(doctor_id)
        df = date.fromisoformat(date_from) if date_from else None
        dt = date.fromisoformat(date_to) if date_to else None
        limit = max(1, min(limit or 20, 100))
        offset = max(0, offset)
        async with self._session_factory() as session:
            rows, total = await self._repo.list_by_doctor(
                session,
                doctor_id=did,
                date_from=df,
                date_to=dt,
                status=status or None,
                limit=limit,
                offset=offset,
            )
            return AppointmentListDTO(
                appointments=[_to_dto(a) for a in rows], total=total
            )
