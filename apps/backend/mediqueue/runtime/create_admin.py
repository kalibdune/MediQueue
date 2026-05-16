"""create-admin: одноразовое идемпотентное создание администратора.

Читает initial_admin_* из Settings и создаёт пользователя с ролью admin
и argon2id-хешем пароля. Если пользователь с таким email уже существует —
ничего не делает (роль не повышает, пароль не перетирает) и выходит с 0.

Запуск:
    SERVICE_ROLE=create-admin python -m mediqueue.main
"""

from __future__ import annotations

import asyncio
import sys
from typing import TYPE_CHECKING

from mediqueue.common.db import create_engine, create_session_factory, dispose_engine
from mediqueue.common.logging import get_logger
from mediqueue.common.security.passwords import hash_password
from mediqueue.modules.auth.infrastructure.repository import UserRepository

if TYPE_CHECKING:
    from mediqueue.config import Settings

log = get_logger("mediqueue.create_admin")


async def _create_admin(settings: Settings) -> None:
    log.info(
        "create_admin_start",
        email=settings.initial_admin_email,
        first_name=settings.initial_admin_first_name,
        last_name=settings.initial_admin_last_name,
    )

    engine = create_engine(settings)
    session_factory = create_session_factory(engine)
    users = UserRepository()

    try:
        async with session_factory() as session:
            existing = await users.get_by_email(session, settings.initial_admin_email)
            if existing is not None:
                if existing.role != "admin":
                    log.warning(
                        "create_admin_email_taken",
                        email=settings.initial_admin_email,
                        existing_role=existing.role,
                    )
                else:
                    log.info(
                        "create_admin_already_exists",
                        email=settings.initial_admin_email,
                        user_id=str(existing.id),
                    )
                return

            user = await users.create_user(
                session,
                email=settings.initial_admin_email,
                password_hash=hash_password(settings.initial_admin_password),
                role="admin",
                first_name=settings.initial_admin_first_name,
                last_name=settings.initial_admin_last_name,
            )
            await session.commit()
            log.info(
                "create_admin_created",
                email=user.email,
                user_id=str(user.id),
            )
    finally:
        await dispose_engine(engine)


def run(settings: Settings) -> None:
    try:
        asyncio.run(_create_admin(settings))
    except Exception:
        log.exception("create_admin_failed")
        sys.exit(1)
    sys.exit(0)
