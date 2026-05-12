"""create-admin: одноразовое идемпотентное создание администратора.

В Фазе 1 — заглушка. В Фазе 4 будет создавать запись в auth.auth_users
с ролью admin и хешем пароля argon2.
"""

from __future__ import annotations

import asyncio
import sys
from typing import TYPE_CHECKING

from mediqueue.common.logging import get_logger

if TYPE_CHECKING:
    from mediqueue.config import Settings

log = get_logger("mediqueue.create_admin")


async def _create_admin(settings: Settings) -> None:
    log.info(
        "create_admin_start",
        email=settings.initial_admin_email,
        full_name=settings.initial_admin_full_name,
    )
    # TODO Phase 4: проверить наличие, если нет — создать с argon2 хешем
    log.info("create_admin_done", note="stub in Phase 1")


def run(settings: Settings) -> None:
    try:
        asyncio.run(_create_admin(settings))
    except Exception:
        log.exception("create_admin_failed")
        sys.exit(1)
    sys.exit(0)
