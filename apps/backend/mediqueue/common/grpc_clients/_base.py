"""Базовый класс gRPC-клиента с управлением каналом и маппингом ошибок."""

from __future__ import annotations

from typing import Any

import grpc
import grpc.aio

from mediqueue.common.errors import (
    AuthenticationError,
    AuthorizationError,
    ConflictError,
    NotFoundError,
    ValidationFailedError,
)
from mediqueue.common.grpc_utils import ClientRequestIdInterceptor
from mediqueue.common.logging import get_logger

log = get_logger("mediqueue.grpc_clients")

_GRPC_TO_DOMAIN: dict[grpc.StatusCode, type[Exception]] = {
    grpc.StatusCode.NOT_FOUND: NotFoundError,
    grpc.StatusCode.ALREADY_EXISTS: ConflictError,
    grpc.StatusCode.INVALID_ARGUMENT: ValidationFailedError,
    grpc.StatusCode.UNAUTHENTICATED: AuthenticationError,
    grpc.StatusCode.PERMISSION_DENIED: AuthorizationError,
}


def remap_grpc_error(e: grpc.aio.AioRpcError) -> Exception:
    """Перевести gRPC-статус в доменное исключение."""
    exc_class = _GRPC_TO_DOMAIN.get(e.code())
    if exc_class is not None:
        return exc_class(e.details() or str(e.code()))
    return e


class GrpcClientBase:
    def __init__(self, url: str) -> None:
        self._channel = grpc.aio.insecure_channel(
            url,
            interceptors=[ClientRequestIdInterceptor()],
        )

    async def close(self) -> None:
        await self._channel.close()
