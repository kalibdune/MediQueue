"""Глобальный реестр Prometheus-метрик.

Все счётчики определены здесь единожды — prometheus_client использует
глобальный default registry, повторная регистрация одного и того же имени
выбросит ValueError. Импортировать отсюда, не создавать Counter вручную.
"""

from __future__ import annotations

from prometheus_client import Counter, Histogram

# ---------- gRPC-сервер ----------

GRPC_HANDLED_TOTAL = Counter(
    "grpc_server_handled_total",
    "Total number of RPCs completed on the server, regardless of success or failure.",
    ["grpc_service", "grpc_method", "grpc_code"],
)

GRPC_DURATION_SECONDS = Histogram(
    "grpc_server_handling_seconds",
    "Histogram of response latency (seconds) of gRPC that had been handled by the server.",
    ["grpc_service", "grpc_method"],
    buckets=(0.005, 0.01, 0.025, 0.05, 0.1, 0.25, 0.5, 1.0, 2.5),
)

# ---------- Outbox worker ----------

OUTBOX_PROCESSED_TOTAL = Counter(
    "outbox_events_processed_total",
    "Total outbox events successfully published to Redis Pub/Sub.",
)

OUTBOX_FAILED_TOTAL = Counter(
    "outbox_events_failed_total",
    "Total outbox events that failed processing (marked as failed in DB).",
)
