"""Настройка structlog + stdlib logging в JSON-формате для stdout/stderr."""

from __future__ import annotations

import logging
import sys
from typing import TYPE_CHECKING, Any

import structlog
from structlog.contextvars import merge_contextvars
from structlog.processors import (
    CallsiteParameter,
    CallsiteParameterAdder,
    ExceptionRenderer,
    JSONRenderer,
    StackInfoRenderer,
    TimeStamper,
    UnicodeDecoder,
    add_log_level,
)
from structlog.stdlib import (
    BoundLogger,
    LoggerFactory,
    add_logger_name,
)
from structlog.tracebacks import ExceptionDictTransformer

from mediqueue.common.logging.context import get_request_id

if TYPE_CHECKING:
    from mediqueue.config import Settings


def _add_trace_id(_: Any, __: str, event_dict: dict[str, Any]) -> dict[str, Any]:
    rid = get_request_id()
    if rid is not None:
        event_dict.setdefault("trace_id", rid)
    return event_dict


def _add_app_context(
    settings: Settings,
) -> Any:
    def _processor(_: Any, __: str, event_dict: dict[str, Any]) -> dict[str, Any]:
        event_dict.setdefault("service_role", settings.service_role)
        event_dict.setdefault("app_env", settings.app_env)
        event_dict.setdefault("app_version", settings.app_version)
        return event_dict

    return _processor


def configure_logging(settings: Settings) -> None:
    """Настроить stdlib logging + structlog для JSON-output в stdout."""
    level = getattr(logging, settings.log_level.upper(), logging.INFO)

    # stdlib logging → один handler в stdout, формат не важен, рендерит structlog
    logging.basicConfig(
        format="%(message)s",
        stream=sys.stdout,
        level=level,
        force=True,
    )

    # Шумные библиотеки
    for noisy in ("uvicorn.access", "asyncio", "sqlalchemy.engine"):
        logging.getLogger(noisy).setLevel(logging.WARNING)

    # sort_keys=True у JSONRenderer даёт стабильный порядок полей в логах —
    # удобно для grep/diff и человекочитаемых дампов.
    # dict_tracebacks превращает exc_info в структурированный список фреймов
    # вместо строки — лучше для JSON-агрегаторов (Loki/Elastic).
    structlog.configure(
        processors=[
            merge_contextvars,
            _add_trace_id,
            _add_app_context(settings),
            add_log_level,
            add_logger_name,
            CallsiteParameterAdder(
                parameters=(
                    CallsiteParameter.MODULE,
                    CallsiteParameter.FUNC_NAME,
                    CallsiteParameter.LINENO,
                ),
            ),
            TimeStamper(fmt="iso", utc=True, key="timestamp"),
            StackInfoRenderer(),
            # show_locals=False — иначе rich.pretty виснет на repr SQLAlchemy/Pydantic
            # моделей и generic-типов (typing.Annotated/Mapped), уводя воркер в 100% CPU.
            ExceptionRenderer(ExceptionDictTransformer(show_locals=False)),
            UnicodeDecoder(),
            JSONRenderer(sort_keys=True),
        ],
        wrapper_class=BoundLogger,
        logger_factory=LoggerFactory(),
        cache_logger_on_first_use=True,
    )


def get_logger(name: str) -> BoundLogger:
    """Получить именованный structlog логгер."""
    return structlog.get_logger(name)
