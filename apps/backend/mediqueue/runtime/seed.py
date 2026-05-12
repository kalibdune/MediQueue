"""seed: одноразовая загрузка тестовых данных.

В Фазе 1 — заглушка. Реальная фикстура (специальности, врачи, расписания)
наполняется в Фазе 5.
"""

from __future__ import annotations

import asyncio
import sys
from typing import TYPE_CHECKING

from mediqueue.common.logging import get_logger

if TYPE_CHECKING:
    from mediqueue.config import Settings

log = get_logger("mediqueue.seed")


async def _seed(_settings: Settings) -> None:
    log.info("seed_start")
    # TODO Phase 5: загрузить специальности, врачей, расписание на 2 недели
    log.info("seed_done", note="empty seed in Phase 1")


def run(settings: Settings) -> None:
    try:
        asyncio.run(_seed(settings))
    except Exception:
        log.exception("seed_failed")
        sys.exit(1)
    sys.exit(0)
