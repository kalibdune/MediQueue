"""Доменные и инфраструктурные исключения + FastAPI exception handlers."""

from mediqueue.common.errors.exceptions import (
    AuthenticationError,
    AuthorizationError,
    ConflictError,
    DomainError,
    NotFoundError,
    ValidationFailedError,
)
from mediqueue.common.errors.handlers import register_exception_handlers

__all__ = [
    "DomainError",
    "NotFoundError",
    "ConflictError",
    "ValidationFailedError",
    "AuthenticationError",
    "AuthorizationError",
    "register_exception_handlers",
]
