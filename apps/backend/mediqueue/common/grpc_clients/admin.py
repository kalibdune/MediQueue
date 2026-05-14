"""gRPC клиент для AdminService."""

from __future__ import annotations

import grpc.aio

from mediqueue.common.grpc_clients._base import GrpcClientBase, remap_grpc_error
from mediqueue.contracts.grpc_gen import admin_pb2, admin_pb2_grpc


class AdminClient(GrpcClientBase):
    def __init__(self, url: str) -> None:
        super().__init__(url)
        self._stub = admin_pb2_grpc.AdminServiceStub(self._channel)

    # ---------- Specialty ----------

    async def update_specialty(
        self,
        *,
        id: str,
        name: str = "",
        description: str = "",
        clear_description: bool = False,
    ) -> admin_pb2.Specialty:
        try:
            return await self._stub.UpdateSpecialty(
                admin_pb2.UpdateSpecialtyRequest(
                    id=id,
                    name=name,
                    description=description,
                    clear_description=clear_description,
                )
            )
        except grpc.aio.AioRpcError as e:
            raise remap_grpc_error(e) from e

    async def delete_specialty(self, *, id: str) -> None:
        try:
            await self._stub.DeleteSpecialty(admin_pb2.DeleteSpecialtyRequest(id=id))
        except grpc.aio.AioRpcError as e:
            raise remap_grpc_error(e) from e

    # ---------- Cabinet ----------

    async def update_cabinet(
        self,
        *,
        id: str,
        number: str = "",
        floor: int = 0,
        clear_floor: bool = False,
        description: str = "",
        clear_description: bool = False,
    ) -> admin_pb2.Cabinet:
        try:
            return await self._stub.UpdateCabinet(
                admin_pb2.UpdateCabinetRequest(
                    id=id,
                    number=number,
                    floor=floor,
                    clear_floor=clear_floor,
                    description=description,
                    clear_description=clear_description,
                )
            )
        except grpc.aio.AioRpcError as e:
            raise remap_grpc_error(e) from e

    async def delete_cabinet(self, *, id: str) -> None:
        try:
            await self._stub.DeleteCabinet(admin_pb2.DeleteCabinetRequest(id=id))
        except grpc.aio.AioRpcError as e:
            raise remap_grpc_error(e) from e

    # ---------- Medical service ----------

    async def update_medical_service(
        self,
        *,
        id: str,
        name: str = "",
        duration_minutes: int = 0,
        price_cents: int = -1,
        description: str = "",
        clear_description: bool = False,
    ) -> admin_pb2.MedicalService:
        try:
            return await self._stub.UpdateMedicalService(
                admin_pb2.UpdateMedicalServiceRequest(
                    id=id,
                    name=name,
                    duration_minutes=duration_minutes,
                    price_cents=price_cents,
                    description=description,
                    clear_description=clear_description,
                )
            )
        except grpc.aio.AioRpcError as e:
            raise remap_grpc_error(e) from e

    async def delete_medical_service(self, *, id: str) -> None:
        try:
            await self._stub.DeleteMedicalService(
                admin_pb2.DeleteMedicalServiceRequest(id=id)
            )
        except grpc.aio.AioRpcError as e:
            raise remap_grpc_error(e) from e

    # ---------- Users ----------

    async def list_users(
        self,
        *,
        role: str = "",
        query: str = "",
        limit: int = 20,
        offset: int = 0,
    ) -> admin_pb2.ListUsersResponse:
        try:
            return await self._stub.ListUsers(
                admin_pb2.ListUsersRequest(
                    role=role, query=query, limit=limit, offset=offset
                )
            )
        except grpc.aio.AioRpcError as e:
            raise remap_grpc_error(e) from e

    async def set_user_active(
        self, *, user_id: str, is_active: bool
    ) -> admin_pb2.AuthUser:
        try:
            return await self._stub.SetUserActive(
                admin_pb2.SetUserActiveRequest(user_id=user_id, is_active=is_active)
            )
        except grpc.aio.AioRpcError as e:
            raise remap_grpc_error(e) from e

    async def change_user_role(
        self, *, user_id: str, role: str
    ) -> admin_pb2.AuthUser:
        try:
            return await self._stub.ChangeUserRole(
                admin_pb2.ChangeUserRoleRequest(user_id=user_id, role=role)
            )
        except grpc.aio.AioRpcError as e:
            raise remap_grpc_error(e) from e
