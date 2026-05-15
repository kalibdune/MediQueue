"""Conftest для API-тестов api-gateway.

Не поднимает testcontainers и реальные gRPC-каналы. Вместо этого
конструирует FastAPI-приложение через create_app() и подменяет gRPC-клиенты
моками через app.dependency_overrides.

JWT минтуется реальным encode_access_token с тем же JWT_SECRET, что и
у создаваемого приложения, — поэтому реальный decode_jwt в зависимостях
успешно валидирует токен.
"""

from __future__ import annotations

import os
from typing import TYPE_CHECKING, AsyncIterator
from unittest.mock import AsyncMock

import pytest
import pytest_asyncio

# Окружение надо выставить до первого импорта config/Settings.
os.environ.setdefault("JWT_SECRET", "api-test-secret-not-for-prod-1234")
os.environ.setdefault("APP_ENV", "test")
os.environ.setdefault("DATABASE_URL", "postgresql+asyncpg://test:test@127.0.0.1:1/test")
os.environ.setdefault("REDIS_URL", "redis://127.0.0.1:1/0")
os.environ.setdefault("AUTH_SERVICE_GRPC_URL", "127.0.0.1:0")
os.environ.setdefault("USER_SERVICE_GRPC_URL", "127.0.0.1:0")
os.environ.setdefault("SCHEDULE_SERVICE_GRPC_URL", "127.0.0.1:0")
os.environ.setdefault("APPOINTMENT_SERVICE_GRPC_URL", "127.0.0.1:0")
os.environ.setdefault("ADMIN_SERVICE_GRPC_URL", "127.0.0.1:0")

if TYPE_CHECKING:
    from fastapi import FastAPI
    from httpx import AsyncClient


# ---------- Отключаем родительские autouse-фикстуры (testcontainers) ----------


@pytest.fixture(scope="session", autouse=True)
def _settings_env() -> None:  # type: ignore[override]
    return None


@pytest.fixture(scope="session")
def _migrated() -> None:  # type: ignore[override]
    return None


@pytest.fixture(autouse=True)
def _clean_db() -> None:  # type: ignore[override]
    return None


# ---------- App + dependency overrides ----------


@pytest.fixture
def auth_client_mock() -> AsyncMock:
    from mediqueue.common.grpc_clients.auth import AuthClient

    return AsyncMock(spec=AuthClient)


@pytest.fixture
def user_client_mock() -> AsyncMock:
    from mediqueue.common.grpc_clients.users import UserClient

    return AsyncMock(spec=UserClient)


@pytest.fixture
def schedule_client_mock() -> AsyncMock:
    from mediqueue.common.grpc_clients.schedule import ScheduleClient

    return AsyncMock(spec=ScheduleClient)


@pytest.fixture
def appointment_client_mock() -> AsyncMock:
    from mediqueue.common.grpc_clients.appointments import AppointmentClient

    return AsyncMock(spec=AppointmentClient)


@pytest.fixture
def admin_client_mock() -> AsyncMock:
    from mediqueue.common.grpc_clients.admin import AdminClient

    return AsyncMock(spec=AdminClient)


@pytest.fixture
def app(
    auth_client_mock: AsyncMock,
    user_client_mock: AsyncMock,
    schedule_client_mock: AsyncMock,
    appointment_client_mock: AsyncMock,
    admin_client_mock: AsyncMock,
) -> FastAPI:
    from mediqueue.common.grpc_clients.deps import (
        get_admin_client,
        get_appointment_client,
        get_auth_client,
        get_schedule_client,
        get_user_client,
    )
    from mediqueue.config import get_settings
    from mediqueue.runtime.api_gateway import create_app

    get_settings.cache_clear()
    application = create_app(get_settings())

    application.dependency_overrides[get_auth_client] = lambda: auth_client_mock
    application.dependency_overrides[get_user_client] = lambda: user_client_mock
    application.dependency_overrides[get_schedule_client] = lambda: schedule_client_mock
    application.dependency_overrides[get_appointment_client] = lambda: appointment_client_mock
    application.dependency_overrides[get_admin_client] = lambda: admin_client_mock

    return application


@pytest_asyncio.fixture
async def http(app: FastAPI) -> AsyncIterator[AsyncClient]:
    from httpx import ASGITransport, AsyncClient

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://testserver") as client:
        yield client


# ---------- JWT helpers ----------


@pytest.fixture
def make_token() -> callable:
    """Фабрика валидных access-токенов для аутентифицированных тестов."""
    from mediqueue.common.security.jwt import encode_access_token
    from mediqueue.config import get_settings

    def _factory(*, user_id: str, role: str = "patient") -> str:
        token, _, _ = encode_access_token(
            settings=get_settings(), user_id=user_id, role=role
        )
        return token

    return _factory


@pytest.fixture
def patient_token(make_token) -> str:
    return make_token(user_id="11111111-1111-1111-1111-111111111111", role="patient")


@pytest.fixture
def admin_token(make_token) -> str:
    return make_token(user_id="22222222-2222-2222-2222-222222222222", role="admin")


@pytest.fixture
def doctor_token(make_token) -> str:
    return make_token(user_id="33333333-3333-3333-3333-333333333333", role="doctor")
