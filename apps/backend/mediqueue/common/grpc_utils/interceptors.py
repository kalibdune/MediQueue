"""gRPC interceptors: request_id propagation (server и client) + access-логи."""

from __future__ import annotations

import time
from typing import TYPE_CHECKING, Any

import grpc
from grpc.aio import (
    ClientCallDetails,
    ServerInterceptor,
    UnaryStreamClientInterceptor,
    UnaryUnaryClientInterceptor,
)

from mediqueue.common.logging.context import (
    bind_request_id,
    clear_request_id,
    get_request_id,
)
from mediqueue.common.logging.setup import get_logger

if TYPE_CHECKING:
    from collections.abc import Awaitable, Callable

REQUEST_ID_METADATA_KEY = "x-request-id"

log = get_logger("mediqueue.grpc")


class RequestIDInterceptor(ServerInterceptor):
    """Берёт x-request-id из metadata или генерирует новый, кладёт в contextvar."""

    async def intercept_service(
        self,
        continuation: Callable[[grpc.HandlerCallDetails], Awaitable[grpc.RpcMethodHandler]],
        handler_call_details: grpc.HandlerCallDetails,
    ) -> grpc.RpcMethodHandler:
        metadata = dict(handler_call_details.invocation_metadata or [])
        incoming = metadata.get(REQUEST_ID_METADATA_KEY)
        bind_request_id(incoming)
        try:
            handler = await continuation(handler_call_details)
        finally:
            clear_request_id()
        return handler


class LoggingInterceptor(ServerInterceptor):
    """Пишет access-лог о каждом gRPC-вызове."""

    async def intercept_service(
        self,
        continuation: Callable[[grpc.HandlerCallDetails], Awaitable[grpc.RpcMethodHandler]],
        handler_call_details: grpc.HandlerCallDetails,
    ) -> grpc.RpcMethodHandler:
        start = time.perf_counter()
        method = handler_call_details.method
        try:
            handler = await continuation(handler_call_details)
            return handler
        finally:
            duration_ms = (time.perf_counter() - start) * 1000
            log.info("grpc_call", method=method, duration_ms=round(duration_ms, 2))


def get_metadata_value(
    context: grpc.aio.ServicerContext,
    key: str,
) -> str | None:
    """Достать значение по ключу из gRPC metadata (case-insensitive)."""
    md = context.invocation_metadata() or []
    for k, v in md:
        if k.lower() == key.lower():
            return v if isinstance(v, str) else v.decode("utf-8")
    return None


def add_request_id_to_outgoing(
    metadata: list[tuple[str, Any]] | None = None,
) -> list[tuple[str, Any]]:
    """Добавить x-request-id из contextvar в исходящие gRPC metadata."""
    rid = get_request_id()
    md = list(metadata or [])
    if rid is not None and not any(k.lower() == REQUEST_ID_METADATA_KEY for k, _ in md):
        md.append((REQUEST_ID_METADATA_KEY, rid))
    return md


def _inject_request_id(
    client_call_details: ClientCallDetails,
) -> ClientCallDetails:
    """Вернуть копию ClientCallDetails с добавленным x-request-id из contextvar."""
    rid = get_request_id()
    if rid is None:
        return client_call_details
    md = list(client_call_details.metadata or [])
    if any(k.lower() == REQUEST_ID_METADATA_KEY for k, _ in md):
        return client_call_details
    md.append((REQUEST_ID_METADATA_KEY, rid))
    return ClientCallDetails(
        method=client_call_details.method,
        timeout=client_call_details.timeout,
        metadata=md,
        credentials=client_call_details.credentials,
        wait_for_ready=client_call_details.wait_for_ready,
    )


class ClientRequestIdInterceptor(
    UnaryUnaryClientInterceptor,
    UnaryStreamClientInterceptor,
):
    """Прокидывает x-request-id из contextvar во все исходящие gRPC-вызовы."""

    async def intercept_unary_unary(  # type: ignore[override]
        self,
        continuation: Callable[[ClientCallDetails, Any], Awaitable[Any]],
        client_call_details: ClientCallDetails,
        request: Any,
    ) -> Any:
        return await continuation(_inject_request_id(client_call_details), request)

    async def intercept_unary_stream(  # type: ignore[override]
        self,
        continuation: Callable[[ClientCallDetails, Any], Awaitable[Any]],
        client_call_details: ClientCallDetails,
        request: Any,
    ) -> Any:
        return await continuation(_inject_request_id(client_call_details), request)
