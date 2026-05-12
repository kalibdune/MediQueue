"""user-service: gRPC сервер для работы с пользователями (пациенты/врачи)."""

from __future__ import annotations

from typing import TYPE_CHECKING

from mediqueue.runtime._grpc_role import run_grpc_role

if TYPE_CHECKING:
    from grpc.aio import Server
    from sqlalchemy.ext.asyncio import async_sessionmaker

    from mediqueue.config import Settings


async def _register(
    _server: Server,
    _settings: Settings,
    _session_factory: async_sessionmaker,
) -> list[str]:
    # TODO Phase 4: UserServiceServicer.
    return []


def run(settings: Settings) -> None:
    run_grpc_role(
        settings=settings,
        role_name="user-service",
        register_services=_register,
    )
