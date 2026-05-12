"""initial schema: create all PG schemas and tables

Revision ID: 0001_initial
Revises:
Create Date: 2026-05-12

Создаёт schemas (auth, users, schedule, appointments, notifications, audit,
events) и все таблицы. Включает критичные констрейнты и индексы для
двойного бронирования и outbox.
"""

from __future__ import annotations

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0001_initial"
down_revision: Union[str, None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


SCHEMAS = ["auth", "users", "schedule", "appointments", "notifications", "audit", "events"]


def upgrade() -> None:
    # ----- 1. Schemas -----
    for schema in SCHEMAS:
        op.execute(f'CREATE SCHEMA IF NOT EXISTS "{schema}"')

    # ----- 2. auth.auth_users -----
    op.create_table(
        "auth_users",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("email", sa.String(255), nullable=False, unique=True),
        sa.Column("password_hash", sa.String(512), nullable=False),
        sa.Column("role", sa.String(16), nullable=False),
        sa.Column("full_name", sa.String(255), nullable=False),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.CheckConstraint("role IN ('patient', 'doctor', 'admin')", name="auth_users_role_check"),
        schema="auth",
    )
    op.create_index("ix_auth_auth_users_email", "auth_users", ["email"], schema="auth")

    # ----- 3. auth.refresh_sessions -----
    op.create_table(
        "refresh_sessions",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("user_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("token_hash", sa.String(128), nullable=False),
        sa.Column("issued_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("revoked_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("user_agent", sa.String(512), nullable=True),
        sa.Column("ip", postgresql.INET(), nullable=True),
        sa.ForeignKeyConstraint(
            ["user_id"], ["auth.auth_users.id"], ondelete="CASCADE",
            name="fk_refresh_sessions_user_id_auth_users",
        ),
        schema="auth",
    )
    op.create_index("ix_refresh_sessions_user_id", "refresh_sessions", ["user_id"], schema="auth")
    op.create_index("ix_refresh_sessions_token_hash", "refresh_sessions", ["token_hash"], schema="auth")

    # ----- 4. users.specialties -----
    op.create_table(
        "specialties",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("name", sa.String(128), nullable=False, unique=True),
        sa.Column("description", sa.Text(), nullable=True),
        schema="users",
    )

    # ----- 5. users.patients -----
    op.create_table(
        "patients",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("user_id", postgresql.UUID(as_uuid=True), nullable=False, unique=True),
        sa.Column("phone", sa.String(32), nullable=True),
        sa.Column("birth_date", sa.Date(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.ForeignKeyConstraint(
            ["user_id"], ["auth.auth_users.id"], ondelete="CASCADE",
            name="fk_patients_user_id_auth_users",
        ),
        schema="users",
    )

    # ----- 6. users.doctors -----
    op.create_table(
        "doctors",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("user_id", postgresql.UUID(as_uuid=True), nullable=False, unique=True),
        sa.Column("specialty_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("bio", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.ForeignKeyConstraint(
            ["user_id"], ["auth.auth_users.id"], ondelete="CASCADE",
            name="fk_doctors_user_id_auth_users",
        ),
        sa.ForeignKeyConstraint(
            ["specialty_id"], ["users.specialties.id"], ondelete="RESTRICT",
            name="fk_doctors_specialty_id_specialties",
        ),
        schema="users",
    )
    op.create_index("ix_doctors_specialty_id", "doctors", ["specialty_id"], schema="users")

    # ----- 7. schedule.cabinets -----
    op.create_table(
        "cabinets",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("number", sa.String(16), nullable=False, unique=True),
        sa.Column("floor", sa.Integer(), nullable=True),
        sa.Column("description", sa.Text(), nullable=True),
        schema="schedule",
    )

    # ----- 8. schedule.medical_services -----
    op.create_table(
        "medical_services",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("name", sa.String(255), nullable=False, unique=True),
        sa.Column("duration_minutes", sa.Integer(), nullable=False),
        sa.Column("price_cents", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("description", sa.Text(), nullable=True),
        sa.CheckConstraint("duration_minutes > 0", name="medical_services_duration_positive"),
        sa.CheckConstraint("price_cents >= 0", name="medical_services_price_nonneg"),
        schema="schedule",
    )

    # ----- 9. schedule.schedules -----
    op.create_table(
        "schedules",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("doctor_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("work_date", sa.DateTime(timezone=True), nullable=False),
        sa.Column("starts_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("ends_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("cabinet_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.ForeignKeyConstraint(
            ["doctor_id"], ["users.doctors.id"], ondelete="CASCADE",
            name="fk_schedules_doctor_id_doctors",
        ),
        sa.ForeignKeyConstraint(
            ["cabinet_id"], ["schedule.cabinets.id"], ondelete="SET NULL",
            name="fk_schedules_cabinet_id_cabinets",
        ),
        sa.UniqueConstraint("doctor_id", "work_date", name="schedules_doctor_date_uq"),
        schema="schedule",
    )
    op.create_index("ix_schedules_doctor_id", "schedules", ["doctor_id"], schema="schedule")

    # ----- 10. schedule.time_slots -----
    op.create_table(
        "time_slots",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("schedule_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("starts_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("ends_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("is_reserved", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.ForeignKeyConstraint(
            ["schedule_id"], ["schedule.schedules.id"], ondelete="CASCADE",
            name="fk_time_slots_schedule_id_schedules",
        ),
        sa.UniqueConstraint("schedule_id", "starts_at", name="time_slots_schedule_start_uq"),
        schema="schedule",
    )
    op.create_index("ix_time_slots_schedule_id", "time_slots", ["schedule_id"], schema="schedule")
    op.create_index("ix_time_slots_starts_at", "time_slots", ["starts_at"], schema="schedule")

    # ----- 11. appointments.appointments -----
    statuses = "'created', 'confirmed', 'cancelled_by_patient', 'cancelled_by_clinic', 'completed', 'no_show'"
    op.create_table(
        "appointments",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("patient_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("doctor_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("slot_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("service_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("starts_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("ends_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("status", sa.String(32), nullable=False, server_default="created"),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column("idempotency_key", sa.String(96), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.ForeignKeyConstraint(
            ["patient_id"], ["users.patients.id"], ondelete="RESTRICT",
            name="fk_appointments_patient_id_patients",
        ),
        sa.ForeignKeyConstraint(
            ["doctor_id"], ["users.doctors.id"], ondelete="RESTRICT",
            name="fk_appointments_doctor_id_doctors",
        ),
        sa.ForeignKeyConstraint(
            ["slot_id"], ["schedule.time_slots.id"], ondelete="RESTRICT",
            name="fk_appointments_slot_id_time_slots",
        ),
        sa.ForeignKeyConstraint(
            ["service_id"], ["schedule.medical_services.id"], ondelete="SET NULL",
            name="fk_appointments_service_id_medical_services",
        ),
        sa.CheckConstraint(f"status IN ({statuses})", name="appointments_status_check"),
        schema="appointments",
    )
    op.create_index("ix_appointments_patient", "appointments", ["patient_id"], schema="appointments")
    op.create_index("ix_appointments_doctor", "appointments", ["doctor_id"], schema="appointments")
    op.create_index("ix_appointments_starts_at", "appointments", ["starts_at"], schema="appointments")
    op.create_index("ix_appointments_idempotency_key", "appointments", ["idempotency_key"], schema="appointments")

    # Главный защитный пояс от двойного бронирования.
    op.execute("""
        CREATE UNIQUE INDEX uq_active_appointment_per_slot
            ON appointments.appointments (slot_id)
            WHERE status NOT IN ('cancelled_by_patient', 'cancelled_by_clinic', 'no_show')
    """)

    # ----- 12. notifications.notifications -----
    op.create_table(
        "notifications",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("user_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("notification_type", sa.String(64), nullable=False),
        sa.Column("title", sa.String(255), nullable=False),
        sa.Column("body", sa.String(2048), nullable=True),
        sa.Column("payload", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("is_read", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column("read_at", sa.DateTime(timezone=True), nullable=True),
        schema="notifications",
    )
    op.execute("""
        CREATE INDEX ix_notifications_user_unread
            ON notifications.notifications (user_id)
            WHERE is_read = false
    """)
    op.create_index("ix_notifications_created", "notifications", ["created_at"], schema="notifications")

    # ----- 13. audit.audit_logs -----
    op.create_table(
        "audit_logs",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("user_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("action", sa.String(64), nullable=False),
        sa.Column("resource_type", sa.String(64), nullable=False),
        sa.Column("resource_id", sa.String(64), nullable=True),
        sa.Column("details", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("ip", postgresql.INET(), nullable=True),
        sa.Column("user_agent", sa.String(512), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        schema="audit",
    )
    op.create_index("ix_audit_user", "audit_logs", ["user_id"], schema="audit")
    op.create_index("ix_audit_resource", "audit_logs", ["resource_type", "resource_id"], schema="audit")
    op.create_index("ix_audit_created", "audit_logs", ["created_at"], schema="audit")

    # ----- 14. events.outbox -----
    op.create_table(
        "outbox",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("aggregate_type", sa.String(64), nullable=False),
        sa.Column("aggregate_id", sa.String(64), nullable=False),
        sa.Column("event_type", sa.String(96), nullable=False),
        sa.Column("payload", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column("processed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("attempts", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("last_error", sa.Text(), nullable=True),
        schema="events",
    )
    op.execute("""
        CREATE INDEX ix_outbox_unprocessed
            ON events.outbox (created_at)
            WHERE processed_at IS NULL
    """)
    op.create_index("ix_outbox_aggregate", "outbox", ["aggregate_type", "aggregate_id"], schema="events")


def downgrade() -> None:
    # Полный откат initial migration.
    op.execute("DROP TABLE IF EXISTS events.outbox CASCADE")
    op.execute("DROP TABLE IF EXISTS audit.audit_logs CASCADE")
    op.execute("DROP TABLE IF EXISTS notifications.notifications CASCADE")
    op.execute("DROP INDEX IF EXISTS appointments.uq_active_appointment_per_slot")
    op.execute("DROP TABLE IF EXISTS appointments.appointments CASCADE")
    op.execute("DROP TABLE IF EXISTS schedule.time_slots CASCADE")
    op.execute("DROP TABLE IF EXISTS schedule.schedules CASCADE")
    op.execute("DROP TABLE IF EXISTS schedule.medical_services CASCADE")
    op.execute("DROP TABLE IF EXISTS schedule.cabinets CASCADE")
    op.execute("DROP TABLE IF EXISTS users.doctors CASCADE")
    op.execute("DROP TABLE IF EXISTS users.patients CASCADE")
    op.execute("DROP TABLE IF EXISTS users.specialties CASCADE")
    op.execute("DROP TABLE IF EXISTS auth.refresh_sessions CASCADE")
    op.execute("DROP TABLE IF EXISTS auth.auth_users CASCADE")
    for schema in reversed(SCHEMAS):
        op.execute(f'DROP SCHEMA IF EXISTS "{schema}" CASCADE')
