"""worker: фоновый процесс. Outbox processor, periodic tasks.

В Фазе 1 — minimal loop с логом, чтобы compose видел роль живой.
В Фазе 5 добавится outbox processor (FOR UPDATE SKIP LOCKED).
"""

from __future__ import annotations

import asyncio
from typing import TYPE_CHECKING

from mediqueue.common.lifecycle import ShutdownEvent, run_with_graceful_shutdown
from mediqueue.common.logging import get_logger

if TYPE_CHECKING:
    from mediqueue.config import Settings

log = get_logger("mediqueue.worker")


async def _tick_loop(shutdown: ShutdownEvent) -> None:
    """Простой heartbeat-loop. Заменится outbox processor-ом в Фазе 5."""
    iteration = 0
    log.info("worker_started")
    while not shutdown.is_set():
        iteration += 1
        log.debug("worker_tick", iteration=iteration)
        try:
            await asyncio.wait_for(shutdown.wait(), timeout=30.0)
        except asyncio.TimeoutError:
            pass
    log.info("worker_stopping")


def run(_settings: Settings) -> None:
    asyncio.run(
        run_with_graceful_shutdown(
            serve=_tick_loop,
        )
    )
