"""FastAPI-зависимости для gRPC-клиентов и JWT-аутентификации."""

from __future__ import annotations

from typing import Annotated

from fastapi import Depends, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from mediqueue.common.errors import AuthenticationError, AuthorizationError
from mediqueue.common.grpc_clients.admin import AdminClient
from mediqueue.common.grpc_clients.appointments import AppointmentClient
from mediqueue.common.grpc_clients.auth import AuthClient
from mediqueue.common.grpc_clients.schedule import ScheduleClient
from mediqueue.common.grpc_clients.users import UserClient
from mediqueue.common.security.jwt import JWTPayload, decode_jwt
from mediqueue.config import get_settings

_bearer = HTTPBearer(auto_error=False)


# ---------- Client accessors ----------


def get_auth_client(request: Request) -> AuthClient:
    return request.app.state.auth_client


def get_user_client(request: Request) -> UserClient:
    return request.app.state.user_client


def get_schedule_client(request: Request) -> ScheduleClient:
    return request.app.state.schedule_client


def get_appointment_client(request: Request) -> AppointmentClient:
    return request.app.state.appointment_client


def get_admin_client(request: Request) -> AdminClient:
    return request.app.state.admin_client


# ---------- Auth dependencies ----------


async def get_current_user(
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(_bearer)],
) -> JWTPayload:
    if credentials is None:
        raise AuthenticationError("Authorization header missing")
    return decode_jwt(
        credentials.credentials,
        settings=get_settings(),
        expected_type="access",
    )


async def require_patient(
    payload: Annotated[JWTPayload, Depends(get_current_user)],
) -> JWTPayload:
    if payload.role != "patient":
        raise AuthorizationError("Patient role required")
    return payload


async def require_doctor(
    payload: Annotated[JWTPayload, Depends(get_current_user)],
) -> JWTPayload:
    if payload.role != "doctor":
        raise AuthorizationError("Doctor role required")
    return payload


async def require_admin(
    payload: Annotated[JWTPayload, Depends(get_current_user)],
) -> JWTPayload:
    if payload.role != "admin":
        raise AuthorizationError("Admin role required")
    return payload
