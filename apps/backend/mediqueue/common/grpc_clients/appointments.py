"""gRPC клиент для AppointmentService."""

from __future__ import annotations

import grpc.aio

from mediqueue.common.grpc_clients._base import GrpcClientBase, remap_grpc_error
from mediqueue.contracts.grpc_gen import appointment_pb2, appointment_pb2_grpc


class AppointmentClient(GrpcClientBase):
    def __init__(self, url: str) -> None:
        super().__init__(url)
        self._stub = appointment_pb2_grpc.AppointmentServiceStub(self._channel)

    async def book(
        self,
        *,
        patient_id: str,
        doctor_id: str,
        slot_id: str,
        service_id: str = "",
        notes: str = "",
        idempotency_key: str = "",
    ) -> appointment_pb2.AppointmentInfo:
        try:
            return await self._stub.BookAppointment(
                appointment_pb2.BookAppointmentRequest(
                    patient_id=patient_id,
                    doctor_id=doctor_id,
                    slot_id=slot_id,
                    service_id=service_id,
                    notes=notes,
                    idempotency_key=idempotency_key,
                )
            )
        except grpc.aio.AioRpcError as e:
            raise remap_grpc_error(e) from e

    async def get(self, *, appointment_id: str) -> appointment_pb2.AppointmentInfo:
        try:
            return await self._stub.GetAppointment(
                appointment_pb2.GetAppointmentRequest(appointment_id=appointment_id)
            )
        except grpc.aio.AioRpcError as e:
            raise remap_grpc_error(e) from e

    async def cancel(
        self, *, appointment_id: str, reason: str = "patient"
    ) -> appointment_pb2.AppointmentInfo:
        try:
            return await self._stub.CancelAppointment(
                appointment_pb2.CancelAppointmentRequest(
                    appointment_id=appointment_id, reason=reason
                )
            )
        except grpc.aio.AioRpcError as e:
            raise remap_grpc_error(e) from e

    async def list_patient(
        self,
        *,
        patient_id: str,
        status: str = "",
        limit: int = 20,
        offset: int = 0,
    ) -> appointment_pb2.AppointmentListResponse:
        try:
            return await self._stub.ListPatientAppointments(
                appointment_pb2.ListPatientAppointmentsRequest(
                    patient_id=patient_id, status=status, limit=limit, offset=offset
                )
            )
        except grpc.aio.AioRpcError as e:
            raise remap_grpc_error(e) from e
