"""Alembic env: подключает metadata всех модулей и применяет миграции."""

from __future__ import annotations

import asyncio
from logging.config import fileConfig

from alembic import context
from sqlalchemy import pool
from sqlalchemy.engine import Connection
from sqlalchemy.ext.asyncio import async_engine_from_config

# Импортируем metadata + все модели (чтобы они попали в metadata.tables)
from mediqueue.common.db import metadata
from mediqueue.config import get_settings

# Импорты моделей — обязательны, чтобы таблицы попали в metadata.tables.
import mediqueue.modules.auth.infrastructure.models  # noqa: F401, E402
import mediqueue.modules.users.infrastructure.models  # noqa: F401, E402
import mediqueue.modules.schedule.infrastructure.models  # noqa: F401, E402
import mediqueue.modules.appointments.infrastructure.models  # noqa: F401, E402
import mediqueue.modules.notifications.infrastructure.models  # noqa: F401, E402
import mediqueue.contracts.outbox_model  # noqa: F401, E402
import mediqueue.contracts.audit_model  # noqa: F401, E402

config = context.config

if config.config_file_name is not None:
    fileConfig(config.config_file_name)

# Подменяем URL на актуальный из настроек
settings = get_settings()
config.set_main_option("sqlalchemy.url", settings.database_url)

target_metadata = metadata

# Список всех схем, которыми управляет Alembic
SCHEMAS = ["auth", "users", "schedule", "appointments", "notifications", "audit", "events"]


def include_object(obj, _name, _type, _reflected, _compare_to) -> bool:  # type: ignore[no-untyped-def]
    """Учитывать только объекты в наших схемах."""
    if hasattr(obj, "schema") and obj.schema is not None:
        return obj.schema in SCHEMAS
    return True


def run_migrations_offline() -> None:
    url = config.get_main_option("sqlalchemy.url")
    context.configure(
        url=url,
        target_metadata=target_metadata,
        literal_binds=True,
        include_schemas=True,
        include_object=include_object,
        version_table_schema="public",
        dialect_opts={"paramstyle": "named"},
    )
    with context.begin_transaction():
        context.run_migrations()


def do_run_migrations(connection: Connection) -> None:
    context.configure(
        connection=connection,
        target_metadata=target_metadata,
        include_schemas=True,
        include_object=include_object,
        version_table_schema="public",
        compare_type=True,
    )
    with context.begin_transaction():
        context.run_migrations()


async def run_async_migrations() -> None:
    connectable = async_engine_from_config(
        config.get_section(config.config_ini_section, {}),
        prefix="sqlalchemy.",
        poolclass=pool.NullPool,
    )

    async with connectable.connect() as connection:
        await connection.run_sync(do_run_migrations)

    await connectable.dispose()


def run_migrations_online() -> None:
    asyncio.run(run_async_migrations())


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
