"""gRPC клиент для UserService."""

from __future__ import annotations

import grpc.aio

from mediqueue.common.grpc_clients._base import GrpcClientBase, remap_grpc_error
from mediqueue.contracts.grpc_gen import user_pb2, user_pb2_grpc


class UserClient(GrpcClientBase):
    def __init__(self, url: str) -> None:
        super().__init__(url)
        self._stub = user_pb2_grpc.UserServiceStub(self._channel)

    async def list_specialties(self) -> user_pb2.ListSpecialtiesResponse:
        try:
            return await self._stub.ListSpecialties(user_pb2.ListSpecialtiesRequest())
        except grpc.aio.AioRpcError as e:
            raise remap_grpc_error(e) from e

    async def list_doctors(
        self, *, specialty_id: str = "", limit: int = 20, offset: int = 0
    ) -> user_pb2.ListDoctorsResponse:
        try:
            return await self._stub.ListDoctors(
                user_pb2.ListDoctorsRequest(
                    specialty_id=specialty_id, limit=limit, offset=offset
                )
            )
        except grpc.aio.AioRpcError as e:
            raise remap_grpc_error(e) from e

    async def get_doctor(self, *, user_id: str) -> user_pb2.DoctorProfile:
        try:
            return await self._stub.GetDoctor(user_pb2.GetDoctorRequest(user_id=user_id))
        except grpc.aio.AioRpcError as e:
            raise remap_grpc_error(e) from e

    async def get_patient(self, *, user_id: str) -> user_pb2.PatientProfile:
        try:
            return await self._stub.GetPatient(user_pb2.GetPatientRequest(user_id=user_id))
        except grpc.aio.AioRpcError as e:
            raise remap_grpc_error(e) from e

    async def create_patient(
        self, *, user_id: str, phone: str = "", birth_date: str = ""
    ) -> user_pb2.PatientProfile:
        try:
            return await self._stub.CreatePatient(
                user_pb2.CreatePatientRequest(
                    user_id=user_id, phone=phone, birth_date=birth_date
                )
            )
        except grpc.aio.AioRpcError as e:
            raise remap_grpc_error(e) from e

    async def update_patient(
        self, *, user_id: str, phone: str = "", birth_date: str = ""
    ) -> user_pb2.PatientProfile:
        try:
            return await self._stub.UpdatePatient(
                user_pb2.UpdatePatientRequest(
                    user_id=user_id, phone=phone, birth_date=birth_date
                )
            )
        except grpc.aio.AioRpcError as e:
            raise remap_grpc_error(e) from e
