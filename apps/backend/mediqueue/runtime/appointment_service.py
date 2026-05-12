"""appointment-service: gRPC сервер для создания/отмены/переноса записей."""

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
    # TODO Phase 5: AppointmentServiceServicer.
    return []


def run(settings: Settings) -> None:
    run_grpc_role(
        settings=settings,
        role_name="appointment-service",
        register_services=_register,
    )
