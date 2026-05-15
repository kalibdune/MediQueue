"""Conftest для unit-тестов.

Юнит-тесты гоняют чистые application-use-cases с моками репозиториев —
никаких контейнеров, БД и сети. Поэтому здесь переопределяются session-scope
autouse-фикстуры из родительского conftest, которые иначе стартовали бы
PostgreSQL и Redis через testcontainers.
"""

from __future__ import annotations

from contextlib import asynccontextmanager
from types import SimpleNamespace
from typing import AsyncIterator
from unittest.mock import AsyncMock, MagicMock

import pytest


@pytest.fixture(scope="session", autouse=True)
def _settings_env() -> None:  # type: ignore[override]
    """Отключает родительский autouse, который поднимает testcontainers."""
    return None


@pytest.fixture(scope="session")
def _migrated() -> None:  # type: ignore[override]
    return None


@pytest.fixture(autouse=True)
def _clean_db() -> None:  # type: ignore[override]
    return None


@pytest.fixture
def fake_settings() -> SimpleNamespace:
    """Минимальный stub Settings для JWT-функций."""
    return SimpleNamespace(
        jwt_secret="unit-test-secret-not-for-prod-1234",
        jwt_algorithm="HS256",
        jwt_access_ttl_seconds=900,
        jwt_refresh_ttl_seconds=1209600,
    )


@pytest.fixture
def session() -> MagicMock:
    """Фейковая AsyncSession — она прозрачно прокидывается в моки репо."""
    s = MagicMock(name="AsyncSession")
    s.commit = AsyncMock()
    s.rollback = AsyncMock()
    return s


@pytest.fixture
def session_factory(session: MagicMock) -> MagicMock:
    """async_sessionmaker-stub: `session_factory()` возвращает async-CM с session."""

    @asynccontextmanager
    async def _ctx() -> AsyncIterator[MagicMock]:
        yield session

    factory = MagicMock(name="session_factory", side_effect=lambda: _ctx())
    return factory
