"""split full_name → first_name + last_name; add currency to medical_services

Revision ID: 0002_split_name_and_currency
Revises: 0001_initial
Create Date: 2026-05-16

Изменения:
1. auth.auth_users:
   * добавлены `first_name VARCHAR(128) NOT NULL` и `last_name VARCHAR(128) NOT NULL`;
   * данные перенесены: split_part(full_name, ' ', 1)/substring(... from position).
     Пустой last_name заполняется пробелом (NOT NULL), на всякий случай для
     legacy-строк без пробела вообще.
   * удалён `full_name`.

2. schedule.medical_services:
   * добавлен `currency CHAR(3) NOT NULL DEFAULT 'RUB'` + CHECK для ISO-4217.
"""

from __future__ import annotations

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "0002_split_name_and_currency"
down_revision: Union[str, None] = "0001_initial"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # ----- 1. auth.auth_users: full_name → first_name + last_name -----
    op.add_column(
        "auth_users",
        sa.Column("first_name", sa.String(128), nullable=True),
        schema="auth",
    )
    op.add_column(
        "auth_users",
        sa.Column("last_name", sa.String(128), nullable=True),
        schema="auth",
    )

    # Бэкфилл: split по первому пробелу; если пробела нет — весь full_name в first_name,
    # last_name = '-' (placeholder, NOT NULL).
    op.execute(
        """
        UPDATE auth.auth_users
        SET
            first_name = CASE
                WHEN position(' ' in full_name) > 0
                    THEN split_part(full_name, ' ', 1)
                ELSE full_name
            END,
            last_name = CASE
                WHEN position(' ' in full_name) > 0
                    THEN substring(full_name from position(' ' in full_name) + 1)
                ELSE '-'
            END
        """
    )

    op.alter_column("auth_users", "first_name", nullable=False, schema="auth")
    op.alter_column("auth_users", "last_name", nullable=False, schema="auth")
    op.drop_column("auth_users", "full_name", schema="auth")

    # ----- 2. schedule.medical_services: currency -----
    op.add_column(
        "medical_services",
        sa.Column("currency", sa.String(3), nullable=False, server_default="RUB"),
        schema="schedule",
    )
    op.create_check_constraint(
        "medical_services_currency_check",
        "medical_services",
        "currency IN ('RUB', 'USD', 'EUR')",
        schema="schedule",
    )


def downgrade() -> None:
    # ----- 1. medical_services.currency -----
    op.drop_constraint(
        "medical_services_currency_check",
        "medical_services",
        type_="check",
        schema="schedule",
    )
    op.drop_column("medical_services", "currency", schema="schedule")

    # ----- 2. auth.auth_users.full_name -----
    op.add_column(
        "auth_users",
        sa.Column("full_name", sa.String(255), nullable=True),
        schema="auth",
    )
    op.execute(
        """
        UPDATE auth.auth_users
        SET full_name = trim(first_name || ' ' || last_name)
        """
    )
    op.alter_column("auth_users", "full_name", nullable=False, schema="auth")
    op.drop_column("auth_users", "last_name", schema="auth")
    op.drop_column("auth_users", "first_name", schema="auth")
