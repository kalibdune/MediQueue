"""ORM-модели схемы users: пациенты, врачи, специальности."""

from __future__ import annotations

import uuid
from datetime import date, datetime

from sqlalchemy import Date, DateTime, ForeignKey, String, Text
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship
from sqlalchemy.sql import func

from mediqueue.common.db import Base
from mediqueue.modules.auth.infrastructure.models import AuthUser


class Specialty(Base):
    """Медицинская специальность врача."""

    __tablename__ = "specialties"
    __table_args__ = {"schema": "users"}

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    name: Mapped[str] = mapped_column(String(128), unique=True, nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)

    doctors: Mapped[list[Doctor]] = relationship("Doctor", back_populates="specialty")


class Patient(Base):
    """Пациент. Связан 1:1 с auth.auth_users через user_id."""

    __tablename__ = "patients"
    __table_args__ = {"schema": "users"}

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("auth.auth_users.id", ondelete="CASCADE"),
        unique=True,
        nullable=False,
    )
    phone: Mapped[str | None] = mapped_column(String(32), nullable=True)
    birth_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )


class Doctor(Base):
    """Врач. Связан 1:1 с auth.auth_users и N:1 со specialty."""

    __tablename__ = "doctors"
    __table_args__ = {"schema": "users"}

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("auth.auth_users.id", ondelete="CASCADE"),
        unique=True,
        nullable=False,
    )
    specialty_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.specialties.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    bio: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )

    specialty: Mapped[Specialty] = relationship("Specialty", back_populates="doctors")
    # FK Doctor.user_id → auth.auth_users.id. Связь нужна, чтобы выдавать
    # first_name/last_name врача через JOIN, не дублируя их в users.doctors.
    auth_user: Mapped[AuthUser] = relationship(
        "AuthUser",
        primaryjoin="Doctor.user_id == foreign(AuthUser.id)",
        viewonly=True,
        lazy="select",
    )
