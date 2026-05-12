"""Graceful shutdown: обработка SIGTERM/SIGINT с таймаутом."""

from __future__ import annotations

import asyncio
import signal
from collections.abc import Awaitable, Callable

from mediqueue.common.logging import get_logger

log = get_logger("mediqueue.lifecycle")


class ShutdownEvent:
    """Wrapper над asyncio.Event, который выставляется по SIGTERM/SIGINT."""

    def __init__(self) -> None:
        self._event = asyncio.Event()

    def set(self) -> None:
        self._event.set()

    def is_set(self) -> bool:
        return self._event.is_set()

    async def wait(self) -> None:
        await self._event.wait()


def install_signal_handlers(shutdown: ShutdownEvent) -> None:
    """Поставить обработчики SIGTERM и SIGINT, которые выставляют событие."""
    loop = asyncio.get_running_loop()

    def _handler(signum: int) -> None:
        log.info("shutdown_signal_received", signum=signum)
        shutdown.set()

    for sig in (signal.SIGTERM, signal.SIGINT):
        try:
            loop.add_signal_handler(sig, _handler, int(sig))
        except NotImplementedError:
            # Windows / some environments don't support add_signal_handler
            pass


async def run_with_graceful_shutdown(
    *,
    serve: Callable[[ShutdownEvent], Awaitable[None]],
    cleanup: Callable[[], Awaitable[None]] | None = None,
    shutdown_timeout: float = 15.0,
) -> None:
    """Запустить serve() и дождаться корректного завершения.

    serve должен сам слушать shutdown.wait() и завершаться по нему.
    cleanup вызывается после serve (закрыть engine, redis, и т.п.).
    """
    shutdown = ShutdownEvent()
    install_signal_handlers(shutdown)

    try:
        await serve(shutdown)
    finally:
        if cleanup is not None:
            try:
                await asyncio.wait_for(cleanup(), timeout=shutdown_timeout)
            except asyncio.TimeoutError:
                log.warning("cleanup_timeout", timeout=shutdown_timeout)
