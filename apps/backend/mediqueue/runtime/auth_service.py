"""auth-service: gRPC сервер для регистрации/логина/refresh/валидации JWT."""

from __future__ import annotations

from typing import TYPE_CHECKING

from mediqueue.modules.auth.presentation.grpc_servicer import (
    add_to_server as add_auth_to_server,
)
from mediqueue.runtime._grpc_role import run_grpc_role

if TYPE_CHECKING:
    from grpc.aio import Server
    from sqlalchemy.ext.asyncio import async_sessionmaker

    from mediqueue.config import Settings


async def _register(
    server: Server,
    settings: Settings,
    session_factory: async_sessionmaker,
) -> list[str]:
    auth_service_name = add_auth_to_server(
        server, session_factory=session_factory, settings=settings
    )
    return [auth_service_name]


def run(settings: Settings) -> None:
    run_grpc_role(
        settings=settings,
        role_name="auth-service",
        register_services=_register,
    )
