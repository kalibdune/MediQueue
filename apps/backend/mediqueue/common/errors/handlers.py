"""FastAPI exception handlers — единый формат ошибок API."""

from __future__ import annotations

import traceback
from typing import TYPE_CHECKING, Any

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

from mediqueue.common.errors.exceptions import DomainError
from mediqueue.common.logging import get_logger

if TYPE_CHECKING:
    from starlette.exceptions import HTTPException as StarletteHTTPException

log = get_logger("mediqueue.errors")


def _error_envelope(
    *,
    code: str,
    message: str,
    status: int,
    details: dict[str, Any] | None = None,
) -> JSONResponse:
    return JSONResponse(
        status_code=status,
        content={
            "error": {
                "code": code,
                "message": message,
                "details": details or {},
            }
        },
    )


def register_exception_handlers(app: FastAPI) -> None:
    @app.exception_handler(DomainError)
    async def _domain(_: Request, exc: DomainError) -> JSONResponse:
        log.info("domain_error", code=exc.code, message=exc.message, details=exc.details)
        return _error_envelope(
            code=exc.code,
            message=exc.message,
            status=exc.http_status,
            details=exc.details,
        )

    @app.exception_handler(RequestValidationError)
    async def _validation(_: Request, exc: RequestValidationError) -> JSONResponse:
        return _error_envelope(
            code="validation_failed",
            message="Request validation failed",
            status=422,
            details={"errors": exc.errors()},
        )

    @app.exception_handler(Exception)
    async def _unhandled(_: Request, exc: Exception) -> JSONResponse:
        # format_exception с limit ограничивает количество кадров; иначе при
        # RecursionError структурный traceback из миллионов фреймов вешает
        # воркер на walk_tb (см. structlog/tracebacks.py:262).
        tb_text = "".join(traceback.format_exception(type(exc), exc, exc.__traceback__, limit=30))
        log.error(
            "unhandled_exception",
            exc_type=type(exc).__name__,
            exc_message=str(exc),
            traceback=tb_text,
        )
        return _error_envelope(
            code="internal_error",
            message="Internal server error",
            status=500,
        )
