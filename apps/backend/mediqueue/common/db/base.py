"""DeclarativeBase + naming convention + регистрация metadata модулей.

Все ORM-модели каждого bounded context наследуются от mediqueue.common.db.Base,
поэтому один Alembic видит сразу все таблицы.
"""

from __future__ import annotations

from sqlalchemy import MetaData
from sqlalchemy.orm import DeclarativeBase

# Единое naming convention — обязательное условие, чтобы Alembic мог
# корректно создавать/удалять констрейнты с предсказуемыми именами.
NAMING_CONVENTION = {
    "ix": "ix_%(column_0_label)s",
    "uq": "uq_%(table_name)s_%(column_0_name)s",
    "ck": "ck_%(table_name)s_%(constraint_name)s",
    "fk": "fk_%(table_name)s_%(column_0_name)s_%(referred_table_name)s",
    "pk": "pk_%(table_name)s",
}

metadata = MetaData(naming_convention=NAMING_CONVENTION)


class Base(DeclarativeBase):
    """Базовый класс всех ORM-моделей."""

    metadata = metadata
