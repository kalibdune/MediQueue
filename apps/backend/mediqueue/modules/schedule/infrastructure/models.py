"""ORM-модели схемы schedule: кабинеты, услуги, расписания, слоты."""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship
from sqlalchemy.sql import func

from mediqueue.common.db import Base

if TYPE_CHECKING:
    pass


class Cabinet(Base):
    __tablename__ = "cabinets"
    __table_args__ = {"schema": "schedule"}

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    number: Mapped[str] = mapped_column(String(16), unique=True, nullable=False)
    floor: Mapped[int | None] = mapped_column(Integer, nullable=True)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)


class MedicalService(Base):
    """Медицинская услуга: имя, длительность, цена в минорных единицах + валюта."""

    __tablename__ = "medical_services"
    __table_args__ = (
        CheckConstraint("duration_minutes > 0", name="medical_services_duration_positive"),
        CheckConstraint("price_cents >= 0", name="medical_services_price_nonneg"),
        CheckConstraint(
            "currency IN ('RUB', 'USD', 'EUR')",
            name="medical_services_currency_check",
        ),
        {"schema": "schedule"},
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    name: Mapped[str] = mapped_column(String(255), unique=True, nullable=False)
    duration_minutes: Mapped[int] = mapped_column(Integer, nullable=False)
    price_cents: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    # ISO-4217 валюта: см. mediqueue.common.enums.Currency.
    # Храним как String(3), а не PG ENUM, чтобы добавить новые коды
    # без миграции типа (только обновить CHECK).
    currency: Mapped[str] = mapped_column(String(3), nullable=False, default="RUB")
    description: Mapped[str | None] = mapped_column(Text, nullable=True)


class Schedule(Base):
    """Расписание врача на конкретный день."""

    __tablename__ = "schedules"
    __table_args__ = (
        UniqueConstraint("doctor_id", "work_date", name="schedules_doctor_date_uq"),
        {"schema": "schedule"},
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    doctor_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.doctors.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    work_date: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    starts_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    ends_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    cabinet_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("schedule.cabinets.id", ondelete="SET NULL"),
        nullable=True,
    )

    slots: Mapped[list[TimeSlot]] = relationship(
        "TimeSlot",
        back_populates="schedule",
        cascade="all, delete-orphan",
    )


class TimeSlot(Base):
    """Конкретный 15/30-минутный слот в расписании."""

    __tablename__ = "time_slots"
    __table_args__ = (
        UniqueConstraint("schedule_id", "starts_at", name="time_slots_schedule_start_uq"),
        Index("ix_time_slots_starts_at", "starts_at"),
        {"schema": "schedule"},
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    schedule_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("schedule.schedules.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    starts_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    ends_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    is_reserved: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)

    schedule: Mapped[Schedule] = relationship("Schedule", back_populates="slots")
