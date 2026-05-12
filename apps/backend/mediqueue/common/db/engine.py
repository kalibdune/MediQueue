"""Создание async engine и sessionmaker для SQLAlchemy 2.x + asyncpg."""

from __future__ import annotations

from typing import TYPE_CHECKING

from sqlalchemy.ext.asyncio import (
    AsyncEngine,
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)

if TYPE_CHECKING:
    from mediqueue.config import Settings


def create_engine(settings: Settings) -> AsyncEngine:
    """Async engine с пулом соединений и READ COMMITTED по умолчанию."""
    return create_async_engine(
        settings.database_url,
        echo=False,
        pool_size=10,
        max_overflow=10,
        pool_pre_ping=True,
        pool_recycle=1800,
        # READ COMMITTED — дефолт PostgreSQL, фиксируем явно
        isolation_level="READ COMMITTED",
    )


def create_session_factory(engine: AsyncEngine) -> async_sessionmaker[AsyncSession]:
    """Фабрика сессий. Каждый use case открывает свою сессию."""
    return async_sessionmaker(
        bind=engine,
        autoflush=False,
        autocommit=False,
        expire_on_commit=False,
        class_=AsyncSession,
    )


async def dispose_engine(engine: AsyncEngine) -> None:
    """Закрыть пул соединений (вызывается при graceful shutdown)."""
    await engine.dispose()
