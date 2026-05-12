"""Хелпер для построения gRPC aio сервера с health checking и reflection."""

from __future__ import annotations

import grpc
from grpc.aio import Server
from grpc_health.v1 import health, health_pb2, health_pb2_grpc
from grpc_reflection.v1alpha import reflection

from mediqueue.common.grpc_utils.interceptors import (
    LoggingInterceptor,
    RequestIDInterceptor,
)


def build_grpc_server(
    *,
    port: int,
    service_names: list[str] | None = None,
) -> tuple[Server, health.HealthServicer]:
    """Построить gRPC aio server со стандартными interceptor-ами,
    зарегистрировать health-сервис и reflection.

    Возвращает (server, health_servicer). Health_servicer можно использовать
    для перевода сервисов в SERVING / NOT_SERVING.
    """
    server = grpc.aio.server(
        interceptors=[
            RequestIDInterceptor(),
            LoggingInterceptor(),
        ]
    )

    health_servicer = health.HealthServicer()
    health_pb2_grpc.add_HealthServicer_to_server(health_servicer, server)

    # Reflection — облегчает отладку через grpcurl/Postman
    reflection_services = [reflection.SERVICE_NAME, health_pb2.DESCRIPTOR.services_by_name["Health"].full_name]
    if service_names:
        reflection_services.extend(service_names)
    reflection.enable_server_reflection(reflection_services, server)

    server.add_insecure_port(f"0.0.0.0:{port}")
    return server, health_servicer


async def mark_serving(health_servicer: health.HealthServicer, service_name: str = "") -> None:
    """Перевести сервис в статус SERVING (для readiness check)."""
    await health_servicer.set(service_name, health_pb2.HealthCheckResponse.SERVING)


async def mark_not_serving(health_servicer: health.HealthServicer, service_name: str = "") -> None:
    """Перевести в NOT_SERVING (например, при graceful shutdown)."""
    await health_servicer.set(service_name, health_pb2.HealthCheckResponse.NOT_SERVING)
