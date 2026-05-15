"""Worker health check — проверяет соединение с PG и доступность events.outbox.

Выход 0 — OK, выход 1 — ошибка соединения или таблица недоступна.
"""

from __future__ import annotations

import asyncio
import os
import sys


async def _check() -> None:
    import asyncpg

    conn = await asyncpg.connect(
        host=os.environ.get("POSTGRES_HOST", "postgres"),
        port=int(os.environ.get("POSTGRES_PORT", "5432")),
        database=os.environ.get("POSTGRES_DB", "mediqueue"),
        user=os.environ.get("POSTGRES_USER", "mediqueue"),
        password=os.environ.get("POSTGRES_PASSWORD", "mediqueue_dev_password"),
        timeout=3,
    )
    try:
        await conn.fetchval("SELECT 1 FROM events.outbox LIMIT 1")
    finally:
        await conn.close()


if __name__ == "__main__":
    try:
        asyncio.run(_check())
        sys.exit(0)
    except Exception as exc:
        print(f"health check failed: {exc}", file=sys.stderr)
        sys.exit(1)
