"""schedule-service: gRPC сервер для расписаний, слотов, услуг, кабинетов."""

from __future__ import annotations

from typing import TYPE_CHECKING

from mediqueue.modules.schedule.presentation.grpc_servicer import (
    add_to_server as add_schedule_to_server,
)
from mediqueue.runtime._grpc_role import run_grpc_role

if TYPE_CHECKING:
    from grpc.aio import Server
    from sqlalchemy.ext.asyncio import async_sessionmaker

    from mediqueue.config import Settings


async def _register(
    server: Server,
    _settings: Settings,
    session_factory: async_sessionmaker,
) -> list[str]:
    name = add_schedule_to_server(server, session_factory=session_factory)
    return [name]


def run(settings: Settings) -> None:
    run_grpc_role(
        settings=settings,
        role_name="schedule-service",
        register_services=_register,
    )
