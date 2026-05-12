"""Запуск ASGI-приложения через Granian."""

from __future__ import annotations

from typing import TYPE_CHECKING

from granian import Granian
from granian.constants import Interfaces, Loops

from mediqueue.common.logging import get_logger

if TYPE_CHECKING:
    from mediqueue.config import Settings

log = get_logger("mediqueue.granian")


def serve_asgi(
    *,
    target: str,
    settings: Settings,
    port: int,
) -> None:
    """Запустить Granian с ASGI приложением.

    target — строка вида 'mediqueue.runtime.api_gateway:app'.
    """
    log.info("granian_start", target=target, port=port, workers=settings.granian_workers)
    Granian(
        target=target,
        interface=Interfaces.ASGI,
        address="0.0.0.0",
        port=port,
        workers=settings.granian_workers,
        loop=Loops.auto,
        log_enabled=False,  # логи отдельно через structlog
    ).serve()
