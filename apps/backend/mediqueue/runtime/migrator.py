"""migrator: одноразовый процесс, прогоняющий Alembic миграции и выходящий."""

from __future__ import annotations

import sys
from typing import TYPE_CHECKING

from alembic import command
from alembic.config import Config

from mediqueue.common.logging import get_logger

if TYPE_CHECKING:
    from mediqueue.config import Settings

log = get_logger("mediqueue.migrator")


def run(settings: Settings) -> None:
    log.info("migrator_start", database=settings.postgres_db)
    cfg = Config("alembic.ini")
    # Переопределяем URL из настроек (Alembic берёт sync-вариант)
    cfg.set_main_option("sqlalchemy.url", settings.database_url_sync)

    try:
        command.upgrade(cfg, "head")
    except Exception:
        log.exception("migrator_failed")
        sys.exit(1)

    log.info("migrator_done")
    sys.exit(0)
