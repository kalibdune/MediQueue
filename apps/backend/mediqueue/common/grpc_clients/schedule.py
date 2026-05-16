"""gRPC клиент для ScheduleService."""

from __future__ import annotations

import grpc.aio

from mediqueue.common.grpc_clients._base import GrpcClientBase, remap_grpc_error
from mediqueue.contracts.grpc_gen import schedule_pb2, schedule_pb2_grpc


class ScheduleClient(GrpcClientBase):
    def __init__(self, url: str) -> None:
        super().__init__(url)
        self._stub = schedule_pb2_grpc.ScheduleServiceStub(self._channel)

    async def list_available_slots(
        self, *, doctor_id: str, date_from_ts: int = 0, date_to_ts: int = 0
    ) -> schedule_pb2.ListAvailableSlotsResponse:
        try:
            return await self._stub.ListAvailableSlots(
                schedule_pb2.ListAvailableSlotsRequest(
                    doctor_id=doctor_id,
                    date_from_ts=date_from_ts,
                    date_to_ts=date_to_ts,
                )
            )
        except grpc.aio.AioRpcError as e:
            raise remap_grpc_error(e) from e

    async def list_schedules(
        self,
        *,
        doctor_id: str = "",
        date_from_ts: int = 0,
        date_to_ts: int = 0,
        limit: int = 20,
        offset: int = 0,
    ) -> schedule_pb2.ListSchedulesResponse:
        try:
            return await self._stub.ListSchedules(
                schedule_pb2.ListSchedulesRequest(
                    doctor_id=doctor_id,
                    date_from_ts=date_from_ts,
                    date_to_ts=date_to_ts,
                    limit=limit,
                    offset=offset,
                )
            )
        except grpc.aio.AioRpcError as e:
            raise remap_grpc_error(e) from e

    async def list_medical_services(self) -> schedule_pb2.ListMedicalServicesResponse:
        try:
            return await self._stub.ListMedicalServices(schedule_pb2.ListMedicalServicesRequest())
        except grpc.aio.AioRpcError as e:
            raise remap_grpc_error(e) from e
