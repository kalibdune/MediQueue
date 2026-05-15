"""Хелпер для построения gRPC aio сервера с health checking и reflection."""

from __future__ import annotations

import grpc
from grpc.aio import Server
from grpc_health.v1 import health, health_pb2, health_pb2_grpc
from grpc_reflection.v1alpha import reflection

from mediqueue.common.grpc_utils.interceptors import (
    LoggingInterceptor,
    PrometheusServerInterceptor,
    RequestIDInterceptor,
)


def build_grpc_server(
    *,
    port: int,
) -> tuple[Server, health.HealthServicer]:
    """Построить gRPC aio server со стандартными interceptor-ами и health-сервисом.

    Reflection НЕ включается на этом шаге — её надо вызвать через
    enable_reflection() после регистрации доменных сервисов, чтобы они
    тоже попали в список рефлексии.
    """
    server = grpc.aio.server(
        interceptors=[
            RequestIDInterceptor(),
            LoggingInterceptor(),
            PrometheusServerInterceptor(),
        ]
    )

    health_servicer = health.HealthServicer()
    health_pb2_grpc.add_HealthServicer_to_server(health_servicer, server)

    server.add_insecure_port(f"0.0.0.0:{port}")
    return server, health_servicer


def enable_reflection(server: Server, service_names: list[str] | None = None) -> None:
    """Включить gRPC reflection. Зовётся ПОСЛЕ регистрации доменных сервисов."""
    reflection_services = [
        reflection.SERVICE_NAME,
        health_pb2.DESCRIPTOR.services_by_name["Health"].full_name,
    ]
    if service_names:
        reflection_services.extend(service_names)
    reflection.enable_server_reflection(reflection_services, server)


async def mark_serving(health_servicer: health.HealthServicer, service_name: str = "") -> None:
    """Перевести сервис в статус SERVING (для readiness check)."""
    await health_servicer.set(service_name, health_pb2.HealthCheckResponse.SERVING)


async def mark_not_serving(health_servicer: health.HealthServicer, service_name: str = "") -> None:
    """Перевести в NOT_SERVING (например, при graceful shutdown)."""
    await health_servicer.set(service_name, health_pb2.HealthCheckResponse.NOT_SERVING)
