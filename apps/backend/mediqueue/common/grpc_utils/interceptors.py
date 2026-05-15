"""gRPC interceptors: request_id propagation (server и client) + access-логи + метрики."""

from __future__ import annotations

import inspect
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


class PrometheusServerInterceptor(ServerInterceptor):
    """Считает grpc_server_handled_total и grpc_server_handling_seconds.

    Оборачивает фактический handler, поэтому метрики отражают время
    выполнения RPC, а не только время поиска хендлера в реестре.
    Поддерживает все четыре RPC-типа (unary/stream × unary/stream).
    """

    async def intercept_service(
        self,
        continuation: Callable[[grpc.HandlerCallDetails], Awaitable[grpc.RpcMethodHandler]],
        handler_call_details: grpc.HandlerCallDetails,
    ) -> grpc.RpcMethodHandler:
        from mediqueue.common.metrics import GRPC_DURATION_SECONDS, GRPC_HANDLED_TOTAL

        # "/mediqueue.auth.v1.AuthService/Register" → ("mediqueue.auth.v1.AuthService", "Register")
        raw = handler_call_details.method
        parts = raw.rsplit("/", 1)
        grpc_service = parts[0].lstrip("/") if len(parts) == 2 else raw
        grpc_method = parts[1] if len(parts) == 2 else raw

        handler = await continuation(handler_call_details)
        if handler is None:
            return handler  # type: ignore[return-value]

        def _wrap(fn: Any) -> Any:
            async def _timed(request: Any, context: Any) -> Any:
                code = "OK"
                start = time.perf_counter()
                try:
                    result = fn(request, context)
                    if inspect.isawaitable(result):
                        return await result
                    return result
                except Exception:
                    code = "INTERNAL"
                    raise
                finally:
                    elapsed = time.perf_counter() - start
                    GRPC_HANDLED_TOTAL.labels(
                        grpc_service=grpc_service,
                        grpc_method=grpc_method,
                        grpc_code=code,
                    ).inc()
                    GRPC_DURATION_SECONDS.labels(
                        grpc_service=grpc_service,
                        grpc_method=grpc_method,
                    ).observe(elapsed)

            return _timed

        if handler.unary_unary:
            return handler._replace(unary_unary=_wrap(handler.unary_unary))
        if handler.unary_stream:
            return handler._replace(unary_stream=_wrap(handler.unary_stream))
        if handler.stream_unary:
            return handler._replace(stream_unary=_wrap(handler.stream_unary))
        if handler.stream_stream:
            return handler._replace(stream_stream=_wrap(handler.stream_stream))
        return handler
