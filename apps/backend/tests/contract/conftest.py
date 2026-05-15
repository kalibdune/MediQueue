"""Conftest для контрактных тестов.

Не требуют ни БД, ни Redis, ни сети — только чтение .proto и импорт
сгенерированных модулей. Подавляем session-scope autouse-фикстуры из
корневого conftest, которые иначе подняли бы testcontainers.
"""

from __future__ import annotations

import os

import pytest

os.environ.setdefault("JWT_SECRET", "contract-test-secret-not-for-prod")
os.environ.setdefault("APP_ENV", "test")


@pytest.fixture(scope="session", autouse=True)
def _settings_env() -> None:  # type: ignore[override]
    return None


@pytest.fixture(scope="session")
def _migrated() -> None:  # type: ignore[override]
    return None


@pytest.fixture(autouse=True)
def _clean_db() -> None:  # type: ignore[override]
    return None
