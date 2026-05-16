"""gRPC presentation для AdminService."""

from __future__ import annotations

from typing import TYPE_CHECKING, Awaitable, TypeVar

import grpc

from mediqueue.common.errors import (
    ConflictError,
    DomainError,
    NotFoundError,
    ValidationFailedError,
)
from mediqueue.common.logging import get_logger
from mediqueue.contracts.grpc_gen import admin_pb2, admin_pb2_grpc
from mediqueue.modules.admin.application.use_cases import (
    AuthUserDTO,
    AuthUserListDTO,
    CabinetDTO,
    ChangeUserRoleUseCase,
    DeleteCabinetUseCase,
    DeleteMedicalServiceUseCase,
    DeleteSpecialtyUseCase,
    ListUsersUseCase,
    MedicalServiceDTO,
    SetUserActiveUseCase,
    SpecialtyDTO,
    UpdateCabinetUseCase,
    UpdateMedicalServiceUseCase,
    UpdateSpecialtyUseCase,
)

if TYPE_CHECKING:
    from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker


T = TypeVar("T")

log = get_logger("mediqueue.admin.grpc")

_DOMAIN_TO_GRPC: dict[type[DomainError], grpc.StatusCode] = {
    NotFoundError: grpc.StatusCode.NOT_FOUND,
    ConflictError: grpc.StatusCode.ALREADY_EXISTS,
    ValidationFailedError: grpc.StatusCode.INVALID_ARGUMENT,
}


async def _run_or_abort(
    context: grpc.aio.ServicerContext,
    method: str,
    coro: Awaitable[T],
) -> T:
    try:
        return await coro
    except DomainError as e:
        code = _DOMAIN_TO_GRPC.get(type(e), grpc.StatusCode.INTERNAL)
        log.info("admin_grpc_domain_error", method=method, code=e.code, msg=e.message)
        await context.abort(code, e.message)
        raise
    except Exception:  # noqa: BLE001
        log.exception("admin_grpc_unhandled", method=method)
        await context.abort(grpc.StatusCode.INTERNAL, "Internal error")
        raise


# ---------- Proto converters ----------


def _specialty_to_proto(dto: SpecialtyDTO) -> admin_pb2.Specialty:
    return admin_pb2.Specialty(id=dto.id, name=dto.name, description=dto.description)


def _cabinet_to_proto(dto: CabinetDTO) -> admin_pb2.Cabinet:
    return admin_pb2.Cabinet(
        id=dto.id,
        number=dto.number,
        floor=dto.floor,
        description=dto.description,
    )


def _service_to_proto(dto: MedicalServiceDTO) -> admin_pb2.MedicalService:
    return admin_pb2.MedicalService(
        id=dto.id,
        name=dto.name,
        duration_minutes=dto.duration_minutes,
        price_cents=dto.price_cents,
        currency=dto.currency,
        description=dto.description,
    )


def _user_to_proto(dto: AuthUserDTO) -> admin_pb2.AuthUser:
    return admin_pb2.AuthUser(
        id=dto.id,
        email=dto.email,
        first_name=dto.first_name,
        last_name=dto.last_name,
        role=dto.role,
        is_active=dto.is_active,
        created_at=dto.created_at,
    )


def _user_list_to_proto(dto: AuthUserListDTO) -> admin_pb2.ListUsersResponse:
    return admin_pb2.ListUsersResponse(
        users=[_user_to_proto(u) for u in dto.users],
        total=dto.total,
    )


# ---------- Servicer ----------


class AdminServicer(admin_pb2_grpc.AdminServiceServicer):
    def __init__(self, *, session_factory: async_sessionmaker[AsyncSession]) -> None:
        self._update_specialty = UpdateSpecialtyUseCase(session_factory)
        self._delete_specialty = DeleteSpecialtyUseCase(session_factory)
        self._update_cabinet = UpdateCabinetUseCase(session_factory)
        self._delete_cabinet = DeleteCabinetUseCase(session_factory)
        self._update_service = UpdateMedicalServiceUseCase(session_factory)
        self._delete_service = DeleteMedicalServiceUseCase(session_factory)
        self._list_users = ListUsersUseCase(session_factory)
        self._set_user_active = SetUserActiveUseCase(session_factory)
        self._change_user_role = ChangeUserRoleUseCase(session_factory)

    async def UpdateSpecialty(  # noqa: N802
        self,
        request: admin_pb2.UpdateSpecialtyRequest,
        context: grpc.aio.ServicerContext,
    ) -> admin_pb2.Specialty:
        dto = await _run_or_abort(
            context,
            "UpdateSpecialty",
            self._update_specialty.execute(
                specialty_id=request.id,
                name=request.name or None,
                description=request.description or None,
                clear_description=request.clear_description,
            ),
        )
        return _specialty_to_proto(dto)

    async def DeleteSpecialty(  # noqa: N802
        self,
        request: admin_pb2.DeleteSpecialtyRequest,
        context: grpc.aio.ServicerContext,
    ) -> admin_pb2.Empty:
        await _run_or_abort(
            context,
            "DeleteSpecialty",
            self._delete_specialty.execute(specialty_id=request.id),
        )
        return admin_pb2.Empty()

    async def UpdateCabinet(  # noqa: N802
        self,
        request: admin_pb2.UpdateCabinetRequest,
        context: grpc.aio.ServicerContext,
    ) -> admin_pb2.Cabinet:
        dto = await _run_or_abort(
            context,
            "UpdateCabinet",
            self._update_cabinet.execute(
                cabinet_id=request.id,
                number=request.number or None,
                floor=request.floor or None,
                clear_floor=request.clear_floor,
                description=request.description or None,
                clear_description=request.clear_description,
            ),
        )
        return _cabinet_to_proto(dto)

    async def DeleteCabinet(  # noqa: N802
        self,
        request: admin_pb2.DeleteCabinetRequest,
        context: grpc.aio.ServicerContext,
    ) -> admin_pb2.Empty:
        await _run_or_abort(
            context,
            "DeleteCabinet",
            self._delete_cabinet.execute(cabinet_id=request.id),
        )
        return admin_pb2.Empty()

    async def UpdateMedicalService(  # noqa: N802
        self,
        request: admin_pb2.UpdateMedicalServiceRequest,
        context: grpc.aio.ServicerContext,
    ) -> admin_pb2.MedicalService:
        # price_cents в proto: -1 значит "не менять"; 0 и больше — реальное значение.
        price = request.price_cents if request.price_cents >= 0 else None
        dto = await _run_or_abort(
            context,
            "UpdateMedicalService",
            self._update_service.execute(
                service_id=request.id,
                name=request.name or None,
                duration_minutes=request.duration_minutes or None,
                price_cents=price,
                currency=request.currency or None,
                description=request.description or None,
                clear_description=request.clear_description,
            ),
        )
        return _service_to_proto(dto)

    async def DeleteMedicalService(  # noqa: N802
        self,
        request: admin_pb2.DeleteMedicalServiceRequest,
        context: grpc.aio.ServicerContext,
    ) -> admin_pb2.Empty:
        await _run_or_abort(
            context,
            "DeleteMedicalService",
            self._delete_service.execute(service_id=request.id),
        )
        return admin_pb2.Empty()

    async def ListUsers(  # noqa: N802
        self,
        request: admin_pb2.ListUsersRequest,
        context: grpc.aio.ServicerContext,
    ) -> admin_pb2.ListUsersResponse:
        dto = await _run_or_abort(
            context,
            "ListUsers",
            self._list_users.execute(
                role=request.role,
                query=request.query,
                limit=request.limit,
                offset=request.offset,
            ),
        )
        return _user_list_to_proto(dto)

    async def SetUserActive(  # noqa: N802
        self,
        request: admin_pb2.SetUserActiveRequest,
        context: grpc.aio.ServicerContext,
    ) -> admin_pb2.AuthUser:
        dto = await _run_or_abort(
            context,
            "SetUserActive",
            self._set_user_active.execute(
                user_id=request.user_id,
                is_active=request.is_active,
            ),
        )
        return _user_to_proto(dto)

    async def ChangeUserRole(  # noqa: N802
        self,
        request: admin_pb2.ChangeUserRoleRequest,
        context: grpc.aio.ServicerContext,
    ) -> admin_pb2.AuthUser:
        dto = await _run_or_abort(
            context,
            "ChangeUserRole",
            self._change_user_role.execute(
                user_id=request.user_id,
                role=request.role,
            ),
        )
        return _user_to_proto(dto)


def add_to_server(
    server: grpc.aio.Server,
    *,
    session_factory: async_sessionmaker[AsyncSession],
) -> str:
    """Зарегистрировать AdminService в gRPC-сервере. Возвращает full service name."""
    servicer = AdminServicer(session_factory=session_factory)
    admin_pb2_grpc.add_AdminServiceServicer_to_server(servicer, server)
    return admin_pb2.DESCRIPTOR.services_by_name["AdminService"].full_name
