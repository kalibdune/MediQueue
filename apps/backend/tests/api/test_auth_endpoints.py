"""API-тесты эндпоинтов /api/auth/* через httpx.AsyncClient + ASGITransport.

Проверяют:
- HTTP-контракт (статус-коды, форма JSON-ответа);
- передачу полей body → gRPC-запрос;
- JWT-аутентификация для защищённых эндпоинтов;
- единый error-envelope из register_exception_handlers.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest

from mediqueue.common.errors import (
    AuthenticationError,
    ConflictError,
    NotFoundError,
)

if TYPE_CHECKING:
    from unittest.mock import AsyncMock

    from httpx import AsyncClient


pytestmark = [pytest.mark.api, pytest.mark.asyncio]


# ---------- Helpers ----------


def _auth_response() -> object:
    from mediqueue.contracts.grpc_gen import auth_pb2

    return auth_pb2.AuthResponse(
        tokens=auth_pb2.TokenPair(
            access_token="access-token-value",
            refresh_token="refresh-token-value",
            token_type="bearer",
            access_expires_at=1_800_000_000,
            refresh_expires_at=1_900_000_000,
        ),
        user=auth_pb2.User(
            id="11111111-1111-1111-1111-111111111111",
            email="patient@example.com",
            first_name="Иван",
            last_name="Иванов",
            role="patient",
            is_active=True,
        ),
    )


# ---------- POST /api/auth/register ----------


async def test_register_success(http: AsyncClient, auth_client_mock: AsyncMock) -> None:
    auth_client_mock.register.return_value = _auth_response()

    resp = await http.post(
        "/api/auth/register",
        json={
            "email": "patient@example.com",
            "password": "Patient12345!",
            "first_name": "Иван",
            "last_name": "Иванов",
            "role": "patient",
        },
    )

    assert resp.status_code == 201
    body = resp.json()
    assert body["user"]["email"] == "patient@example.com"
    assert body["user"]["role"] == "patient"
    assert body["tokens"]["access_token"] == "access-token-value"
    assert body["tokens"]["token_type"] == "bearer"

    auth_client_mock.register.assert_awaited_once()
    kwargs = auth_client_mock.register.await_args.kwargs
    assert kwargs["email"] == "patient@example.com"
    assert kwargs["password"] == "Patient12345!"
    assert kwargs["role"] == "patient"


async def test_register_invalid_email_422(http: AsyncClient) -> None:
    resp = await http.post(
        "/api/auth/register",
        json={"email": "not-an-email", "password": "x", "first_name": "X", "last_name": "X"},
    )
    assert resp.status_code == 422
    assert resp.json()["error"]["code"] == "validation_failed"


async def test_register_conflict_email_taken(
    http: AsyncClient, auth_client_mock: AsyncMock
) -> None:
    auth_client_mock.register.side_effect = ConflictError("Email already taken")

    resp = await http.post(
        "/api/auth/register",
        json={
            "email": "dup@example.com",
            "password": "Patient12345!",
            "first_name": "Дубликат",
            "last_name": "Тест",
        },
    )

    assert resp.status_code == 409
    assert resp.json()["error"]["code"] == "conflict"


# ---------- POST /api/auth/login ----------


async def test_login_success(http: AsyncClient, auth_client_mock: AsyncMock) -> None:
    auth_client_mock.login.return_value = _auth_response()

    resp = await http.post(
        "/api/auth/login",
        json={"email": "patient@example.com", "password": "Patient12345!"},
        headers={"User-Agent": "pytest-agent/1.0"},
    )

    assert resp.status_code == 200
    body = resp.json()
    assert body["tokens"]["access_token"] == "access-token-value"
    auth_client_mock.login.assert_awaited_once()
    # User-Agent должен проброситься в gRPC-вызов.
    assert auth_client_mock.login.await_args.kwargs["user_agent"] == "pytest-agent/1.0"


async def test_login_invalid_credentials_401(
    http: AsyncClient, auth_client_mock: AsyncMock
) -> None:
    auth_client_mock.login.side_effect = AuthenticationError("Invalid credentials")

    resp = await http.post(
        "/api/auth/login",
        json={"email": "patient@example.com", "password": "wrong"},
    )

    assert resp.status_code == 401
    assert resp.json()["error"]["code"] == "unauthenticated"


# ---------- POST /api/auth/refresh ----------


async def test_refresh_tokens_success(http: AsyncClient, auth_client_mock: AsyncMock) -> None:
    auth_client_mock.refresh_tokens.return_value = _auth_response()

    resp = await http.post("/api/auth/refresh", json={"refresh_token": "some-refresh-token"})

    assert resp.status_code == 200
    auth_client_mock.refresh_tokens.assert_awaited_once()
    assert (
        auth_client_mock.refresh_tokens.await_args.kwargs["refresh_token"] == "some-refresh-token"
    )


async def test_refresh_tokens_revoked_401(http: AsyncClient, auth_client_mock: AsyncMock) -> None:
    auth_client_mock.refresh_tokens.side_effect = AuthenticationError("Token revoked")

    resp = await http.post("/api/auth/refresh", json={"refresh_token": "stale-token"})

    assert resp.status_code == 401


# ---------- POST /api/auth/logout ----------


async def test_logout_requires_jwt(http: AsyncClient) -> None:
    resp = await http.post("/api/auth/logout", json={"refresh_token": "x"})
    assert resp.status_code == 401


async def test_logout_success(
    http: AsyncClient, auth_client_mock: AsyncMock, patient_token: str
) -> None:
    auth_client_mock.logout.return_value = None

    resp = await http.post(
        "/api/auth/logout",
        json={"refresh_token": "refresh-token-value"},
        headers={"Authorization": f"Bearer {patient_token}"},
    )

    assert resp.status_code == 204
    auth_client_mock.logout.assert_awaited_once_with(refresh_token="refresh-token-value")


# ---------- GET /api/auth/me ----------


async def test_me_requires_jwt(http: AsyncClient) -> None:
    resp = await http.get("/api/auth/me")
    assert resp.status_code == 401
    assert resp.json()["error"]["code"] == "unauthenticated"


async def test_me_with_invalid_token_401(http: AsyncClient) -> None:
    resp = await http.get("/api/auth/me", headers={"Authorization": "Bearer not-a-jwt"})
    assert resp.status_code == 401


async def test_me_success(
    http: AsyncClient, auth_client_mock: AsyncMock, patient_token: str
) -> None:
    from mediqueue.contracts.grpc_gen import auth_pb2

    auth_client_mock.get_me.return_value = auth_pb2.User(
        id="11111111-1111-1111-1111-111111111111",
        email="patient@example.com",
        first_name="Иван",
        last_name="Иванов",
        role="patient",
        is_active=True,
    )

    resp = await http.get("/api/auth/me", headers={"Authorization": f"Bearer {patient_token}"})

    assert resp.status_code == 200
    body = resp.json()
    assert body["email"] == "patient@example.com"
    assert body["role"] == "patient"
    # user_id из JWT передаётся в gRPC.
    auth_client_mock.get_me.assert_awaited_once_with(user_id="11111111-1111-1111-1111-111111111111")


async def test_me_user_deleted_returns_404(
    http: AsyncClient, auth_client_mock: AsyncMock, patient_token: str
) -> None:
    auth_client_mock.get_me.side_effect = NotFoundError("User not found")

    resp = await http.get("/api/auth/me", headers={"Authorization": f"Bearer {patient_token}"})

    assert resp.status_code == 404
    assert resp.json()["error"]["code"] == "not_found"
