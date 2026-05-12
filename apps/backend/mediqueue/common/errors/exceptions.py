"""Базовые исключения. Маппинг на HTTP-коды — в handlers.py.

В domain/application слоях используем только эти исключения (не HTTPException),
чтобы доменный код не зависел от FastAPI.
"""

from __future__ import annotations

from typing import Any


class DomainError(Exception):
    """Базовый класс для всех доменных ошибок."""

    code: str = "domain_error"
    http_status: int = 400

    def __init__(self, message: str, *, details: dict[str, Any] | None = None) -> None:
        super().__init__(message)
        self.message = message
        self.details = details or {}


class NotFoundError(DomainError):
    code = "not_found"
    http_status = 404


class ConflictError(DomainError):
    """Конфликт состояния — например, двойное бронирование."""

    code = "conflict"
    http_status = 409


class ValidationFailedError(DomainError):
    code = "validation_failed"
    http_status = 422


class AuthenticationError(DomainError):
    code = "unauthenticated"
    http_status = 401


class AuthorizationError(DomainError):
    code = "forbidden"
    http_status = 403


class InfrastructureError(Exception):
    """Технические сбои инфраструктуры (PG, Redis, gRPC). Не для пользователя."""
