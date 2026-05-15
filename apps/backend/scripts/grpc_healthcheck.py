"""gRPC health check — проверяет grpc.health.v1.Health.Check.

Использование:
    python grpc_healthcheck.py [host:port]

По умолчанию: 127.0.0.1:50051
Выход 0 — SERVING, выход 1 — любая ошибка.
"""

from __future__ import annotations

import sys

import grpc
from grpc_health.v1 import health_pb2, health_pb2_grpc


def main() -> None:
    addr = sys.argv[1] if len(sys.argv) > 1 else "127.0.0.1:50051"
    with grpc.insecure_channel(addr) as channel:
        stub = health_pb2_grpc.HealthStub(channel)
        try:
            resp = stub.Check(health_pb2.HealthCheckRequest(), timeout=3)
            if resp.status == health_pb2.HealthCheckResponse.SERVING:
                sys.exit(0)
            print(f"status={resp.status}", file=sys.stderr)
            sys.exit(1)
        except grpc.RpcError as e:
            print(f"grpc error: {e.code()}: {e.details()}", file=sys.stderr)
            sys.exit(1)


if __name__ == "__main__":
    main()
