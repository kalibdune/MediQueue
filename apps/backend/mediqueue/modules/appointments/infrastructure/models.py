"""ORM-модели схемы appointments: запись пациента к врачу.

Защита от двойного бронирования (см. docs/architecture.md §8):
    1. application-слой берёт SELECT ... FOR UPDATE по time_slot
       в транзакции READ COMMITTED;
    2. на этом уровне — partial UNIQUE index, который запрещает
       наличие более одной активной записи на один и тот же slot_id.
"""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    String,
    Text,
)
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column
from sqlalchemy.sql import func

from mediqueue.common.db import Base

if TYPE_CHECKING:
    pass


# Возможные статусы записи. Дублируем как Python-константы для domain-логики
# и как CHECK-constraint в БД.
APPOINTMENT_STATUSES = (
    "created",
    "confirmed",
    "cancelled_by_patient",
    "cancelled_by_clinic",
    "completed",
    "no_show",
)

ACTIVE_APPOINTMENT_STATUSES = (
    "created",
    "confirmed",
    "completed",
)


class Appointment(Base):
    __tablename__ = "appointments"
    __table_args__ = (
        CheckConstraint(
            f"status IN ({', '.join(repr(s) for s in APPOINTMENT_STATUSES)})",
            name="appointments_status_check",
        ),
        # Главный защитный пояс от двойного бронирования: одна активная
        # запись на один slot_id.
        Index(
            "uq_active_appointment_per_slot",
            "slot_id",
            unique=True,
            postgresql_where=(
                "status NOT IN ('cancelled_by_patient', 'cancelled_by_clinic', 'no_show')"
            ),
        ),
        Index("ix_appointments_patient", "patient_id"),
        Index("ix_appointments_doctor", "doctor_id"),
        Index("ix_appointments_starts_at", "starts_at"),
        {"schema": "appointments"},
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    patient_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.patients.id", ondelete="RESTRICT"),
        nullable=False,
    )
    doctor_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.doctors.id", ondelete="RESTRICT"),
        nullable=False,
    )
    slot_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("schedule.time_slots.id", ondelete="RESTRICT"),
        nullable=False,
    )
    service_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("schedule.medical_services.id", ondelete="SET NULL"),
        nullable=True,
    )
    starts_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    ends_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="created")
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    idempotency_key: Mapped[str | None] = mapped_column(String(96), nullable=True, index=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
        nullable=False,
    )
