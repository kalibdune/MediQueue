"""Контекстные переменные для проброса request_id через async-вызовы."""

from __future__ import annotations

import uuid
from contextvars import ContextVar

_request_id_ctx: ContextVar[str | None] = ContextVar("request_id", default=None)


def get_request_id() -> str | None:
    return _request_id_ctx.get()


def bind_request_id(request_id: str | None = None) -> str:
    """Положить request_id в contextvar. Если не передан — сгенерировать."""
    rid = request_id or str(uuid.uuid4())
    _request_id_ctx.set(rid)
    return rid


def clear_request_id() -> None:
    _request_id_ctx.set(None)
