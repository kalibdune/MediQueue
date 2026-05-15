"""Корневой conftest для интеграционных тестов.

Поднимает один PostgreSQL и один Redis контейнер на всю pytest-сессию,
прогоняет Alembic-миграции и отдаёт async_sessionmaker. Между тестами
вызывается TRUNCATE всех таблиц вместо повторных миграций — это на порядок
быстрее.
"""

from __future__ import annotations

import asyncio
import os
from typing import TYPE_CHECKING, AsyncIterator, Iterator

import pytest
import pytest_asyncio
from sqlalchemy import text
from sqlalchemy.ext.asyncio import (
    AsyncEngine,
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)
from testcontainers.postgres import PostgresContainer
from testcontainers.redis import RedisContainer

if TYPE_CHECKING:
    from redis.asyncio import Redis


SCHEMAS = ["auth", "users", "schedule", "appointments", "notifications", "audit", "events"]


@pytest.fixture(scope="session")
def event_loop() -> Iterator[asyncio.AbstractEventLoop]:
    """Один event loop на всю сессию — необходимо для session-scoped async fixtures."""
    loop = asyncio.new_event_loop()
    yield loop
    loop.close()


@pytest.fixture(scope="session")
def postgres_container() -> Iterator[PostgresContainer]:
    container = PostgresContainer("postgres:16-alpine", driver=None)
    container.start()
    try:
        yield container
    finally:
        container.stop()


@pytest.fixture(scope="session")
def redis_container() -> Iterator[RedisContainer]:
    container = RedisContainer("redis:7-alpine")
    container.start()
    try:
        yield container
    finally:
        container.stop()


@pytest.fixture(scope="session")
def database_url(postgres_container: PostgresContainer) -> str:
    """asyncpg URL для теста."""
    host = postgres_container.get_container_host_ip()
    port = postgres_container.get_exposed_port(5432)
    user = postgres_container.username
    password = postgres_container.password
    db = postgres_container.dbname
    return f"postgresql+asyncpg://{user}:{password}@{host}:{port}/{db}"


@pytest.fixture(scope="session")
def database_url_sync(postgres_container: PostgresContainer) -> str:
    host = postgres_container.get_container_host_ip()
    port = postgres_container.get_exposed_port(5432)
    user = postgres_container.username
    password = postgres_container.password
    db = postgres_container.dbname
    return f"postgresql://{user}:{password}@{host}:{port}/{db}"


@pytest.fixture(scope="session")
def redis_url(redis_container: RedisContainer) -> str:
    host = redis_container.get_container_host_ip()
    port = redis_container.get_exposed_port(6379)
    return f"redis://{host}:{port}/0"


@pytest.fixture(scope="session", autouse=True)
def _settings_env(database_url: str, redis_url: str) -> Iterator[None]:
    """Прокидывает URL контейнеров в Settings до их инициализации."""
    os.environ["DATABASE_URL"] = database_url
    os.environ["REDIS_URL"] = redis_url
    os.environ["JWT_SECRET"] = "test-secret-do-not-use-in-prod-please"
    os.environ["APP_ENV"] = "test"

    from mediqueue.config import get_settings
    get_settings.cache_clear()
    yield
    get_settings.cache_clear()


@pytest.fixture(scope="session")
def _migrated(database_url_sync: str, _settings_env: None) -> None:
    """Один раз прогоняем Alembic-миграции на тестовой БД."""
    from alembic import command
    from alembic.config import Config

    backend_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    cfg = Config(os.path.join(backend_dir, "alembic.ini"))
    cfg.set_main_option("script_location", os.path.join(backend_dir, "alembic"))
    cfg.set_main_option("sqlalchemy.url", database_url_sync)
    command.upgrade(cfg, "head")


@pytest_asyncio.fixture(scope="session")
async def engine(database_url: str, _migrated: None) -> AsyncIterator[AsyncEngine]:
    eng = create_async_engine(database_url, pool_pre_ping=True, isolation_level="READ COMMITTED")
    yield eng
    await eng.dispose()


@pytest_asyncio.fixture(scope="session")
async def session_factory(engine: AsyncEngine) -> async_sessionmaker[AsyncSession]:
    return async_sessionmaker(
        bind=engine,
        autoflush=False,
        autocommit=False,
        expire_on_commit=False,
        class_=AsyncSession,
    )


@pytest_asyncio.fixture(autouse=True)
async def _clean_db(engine: AsyncEngine) -> AsyncIterator[None]:
    """TRUNCATE всех таблиц во всех схемах после каждого теста."""
    yield
    async with engine.begin() as conn:
        for schema in SCHEMAS:
            res = await conn.execute(
                text(
                    "SELECT tablename FROM pg_tables WHERE schemaname = :schema"
                ),
                {"schema": schema},
            )
            tables = [row[0] for row in res.fetchall()]
            if not tables:
                continue
            qualified = ", ".join(f'"{schema}"."{t}"' for t in tables)
            await conn.execute(text(f"TRUNCATE TABLE {qualified} RESTART IDENTITY CASCADE"))


@pytest_asyncio.fixture
async def redis_client(redis_url: str) -> AsyncIterator[Redis]:
    from redis.asyncio import Redis as RedisAsync

    client = RedisAsync.from_url(redis_url, decode_responses=True)
    try:
        await client.flushdb()
        yield client
    finally:
        await client.aclose()
