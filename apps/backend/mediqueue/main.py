"""
Единая точка входа backend-приложения.

Один и тот же image запускается в разных runtime-ролях. Роль определяется
переменной окружения SERVICE_ROLE или первым позиционным аргументом:

    SERVICE_ROLE=api-gateway python -m mediqueue.main
    python -m mediqueue.main api-gateway
    podman run -e SERVICE_ROLE=migrator mediqueue/backend
"""

from __future__ import annotations

import sys
from collections.abc import Callable

from mediqueue.common.logging import configure_logging, get_logger
from mediqueue.config import Settings, get_settings


def _dispatch(role: str) -> Callable[[Settings], None]:
    """Резолвит роль в callable, который умеет её запустить.

    Импорт ленивый, чтобы запуск одной роли не тянул код всех остальных.
    """
    if role == "api-gateway":
        from mediqueue.runtime import api_gateway

        return api_gateway.run
    if role == "auth-service":
        from mediqueue.runtime import auth_service

        return auth_service.run
    if role == "user-service":
        from mediqueue.runtime import user_service

        return user_service.run
    if role == "schedule-service":
        from mediqueue.runtime import schedule_service

        return schedule_service.run
    if role == "appointment-service":
        from mediqueue.runtime import appointment_service

        return appointment_service.run
    if role == "notification-service":
        from mediqueue.runtime import notification_service

        return notification_service.run
    if role == "admin-service":
        from mediqueue.runtime import admin_service

        return admin_service.run
    if role == "worker":
        from mediqueue.runtime import worker

        return worker.run
    if role == "migrator":
        from mediqueue.runtime import migrator

        return migrator.run
    if role == "seed":
        from mediqueue.runtime import seed

        return seed.run
    if role == "create-admin":
        from mediqueue.runtime import create_admin

        return create_admin.run

    raise SystemExit(f"Unknown SERVICE_ROLE: {role!r}. See docs/architecture.md")


def main() -> None:
    settings = get_settings()
    configure_logging(settings)
    log = get_logger("mediqueue.bootstrap")

    role = (sys.argv[1] if len(sys.argv) > 1 else settings.service_role).strip()

    log.info(
        "starting",
        service_role=role,
        app_env=settings.app_env,
        app_version=settings.app_version,
    )

    runner = _dispatch(role)
    runner(settings)


if __name__ == "__main__":
    main()
