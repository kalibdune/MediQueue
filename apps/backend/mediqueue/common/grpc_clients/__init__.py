"""gRPC client pool для api-gateway.

Каждый клиент оборачивает один gRPC-канал + stub и предоставляет
типизированные async-методы. Каналы живут в lifespan приложения.
"""

from mediqueue.common.grpc_clients.admin import AdminClient
from mediqueue.common.grpc_clients.appointments import AppointmentClient
from mediqueue.common.grpc_clients.auth import AuthClient
from mediqueue.common.grpc_clients.schedule import ScheduleClient
from mediqueue.common.grpc_clients.users import UserClient

__all__ = [
    "AuthClient",
    "UserClient",
    "ScheduleClient",
    "AppointmentClient",
    "AdminClient",
]
