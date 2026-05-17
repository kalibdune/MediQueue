"""gRPC presentation для AppointmentService."""

from __future__ import annotations

from datetime import datetime
from typing import TYPE_CHECKING, Awaitable, TypeVar

import grpc

from mediqueue.common.errors import (
    AuthorizationError,
    ConflictError,
    DomainError,
    NotFoundError,
    ValidationFailedError,
)
from mediqueue.common.logging import get_logger
from mediqueue.contracts.grpc_gen import appointment_pb2, appointment_pb2_grpc
from mediqueue.modules.appointments.application.use_cases import (
    AppointmentDTO,
    AppointmentListDTO,
    BookAppointmentUseCase,
    CancelAppointmentUseCase,
    CompleteAppointmentUseCase,
    ConfirmAppointmentUseCase,
    GetAppointmentUseCase,
    ListDoctorAppointmentsUseCase,
    ListPatientAppointmentsUseCase,
)

if TYPE_CHECKING:
    from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker


T = TypeVar("T")

log = get_logger("mediqueue.appointments.grpc")

_DOMAIN_TO_GRPC: dict[type[DomainError], grpc.StatusCode] = {
    NotFoundError: grpc.StatusCode.NOT_FOUND,
    ConflictError: grpc.StatusCode.ALREADY_EXISTS,
    ValidationFailedError: grpc.StatusCode.INVALID_ARGUMENT,
    AuthorizationError: grpc.StatusCode.PERMISSION_DENIED,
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
        log.info("appointments_grpc_domain_error", method=method, code=e.code, msg=e.message)
        await context.abort(code, e.message)
        raise
    except Exception:  # noqa: BLE001
        log.exception("appointments_grpc_unhandled", method=method)
        await context.abort(grpc.StatusCode.INTERNAL, "Internal error")
        raise


def _to_proto(dto: AppointmentDTO) -> appointment_pb2.AppointmentInfo:
    return appointment_pb2.AppointmentInfo(
        id=dto.id,
        patient_id=dto.patient_id,
        doctor_id=dto.doctor_id,
        slot_id=dto.slot_id,
        service_id=dto.service_id,
        # DTO держит ISO 8601; proto-контракт — int64 unix seconds.
        starts_at_ts=int(datetime.fromisoformat(dto.starts_at).timestamp()),
        ends_at_ts=int(datetime.fromisoformat(dto.ends_at).timestamp()),
        status=dto.status,
        notes=dto.notes,
        idempotency_key=dto.idempotency_key,
        created_at=dto.created_at,
        updated_at=dto.updated_at,
    )


def _list_to_proto(dto: AppointmentListDTO) -> appointment_pb2.AppointmentListResponse:
    return appointment_pb2.AppointmentListResponse(
        appointments=[_to_proto(a) for a in dto.appointments],
        total=dto.total,
    )


class AppointmentServicer(appointment_pb2_grpc.AppointmentServiceServicer):
    def __init__(self, *, session_factory: async_sessionmaker[AsyncSession]) -> None:
        self._book = BookAppointmentUseCase(session_factory)
        self._get = GetAppointmentUseCase(session_factory)
        self._cancel = CancelAppointmentUseCase(session_factory)
        self._confirm = ConfirmAppointmentUseCase(session_factory)
        self._complete = CompleteAppointmentUseCase(session_factory)
        self._list_patient = ListPatientAppointmentsUseCase(session_factory)
        self._list_doctor = ListDoctorAppointmentsUseCase(session_factory)

    async def BookAppointment(  # noqa: N802
        self,
        request: appointment_pb2.BookAppointmentRequest,
        context: grpc.aio.ServicerContext,
    ) -> appointment_pb2.AppointmentInfo:
        dto = await _run_or_abort(
            context,
            "BookAppointment",
            self._book.execute(
                patient_id=request.patient_id,
                doctor_id=request.doctor_id,
                slot_id=request.slot_id,
                service_id=request.service_id,
                notes=request.notes,
                idempotency_key=request.idempotency_key,
            ),
        )
        return _to_proto(dto)

    async def GetAppointment(  # noqa: N802
        self,
        request: appointment_pb2.GetAppointmentRequest,
        context: grpc.aio.ServicerContext,
    ) -> appointment_pb2.AppointmentInfo:
        dto = await _run_or_abort(
            context,
            "GetAppointment",
            self._get.execute(appointment_id=request.appointment_id),
        )
        return _to_proto(dto)

    async def CancelAppointment(  # noqa: N802
        self,
        request: appointment_pb2.CancelAppointmentRequest,
        context: grpc.aio.ServicerContext,
    ) -> appointment_pb2.AppointmentInfo:
        dto = await _run_or_abort(
            context,
            "CancelAppointment",
            self._cancel.execute(
                appointment_id=request.appointment_id,
                reason=request.reason or "patient",
            ),
        )
        return _to_proto(dto)

    async def ConfirmAppointment(  # noqa: N802
        self,
        request: appointment_pb2.ConfirmAppointmentRequest,
        context: grpc.aio.ServicerContext,
    ) -> appointment_pb2.AppointmentInfo:
        dto = await _run_or_abort(
            context,
            "ConfirmAppointment",
            self._confirm.execute(appointment_id=request.appointment_id),
        )
        return _to_proto(dto)

    async def CompleteAppointment(  # noqa: N802
        self,
        request: appointment_pb2.CompleteAppointmentRequest,
        context: grpc.aio.ServicerContext,
    ) -> appointment_pb2.AppointmentInfo:
        dto = await _run_or_abort(
            context,
            "CompleteAppointment",
            self._complete.execute(appointment_id=request.appointment_id),
        )
        return _to_proto(dto)

    async def ListPatientAppointments(  # noqa: N802
        self,
        request: appointment_pb2.ListPatientAppointmentsRequest,
        context: grpc.aio.ServicerContext,
    ) -> appointment_pb2.AppointmentListResponse:
        result = await _run_or_abort(
            context,
            "ListPatientAppointments",
            self._list_patient.execute(
                patient_id=request.patient_id,
                status=request.status,
                limit=request.limit,
                offset=request.offset,
            ),
        )
        return _list_to_proto(result)

    async def ListDoctorAppointments(  # noqa: N802
        self,
        request: appointment_pb2.ListDoctorAppointmentsRequest,
        context: grpc.aio.ServicerContext,
    ) -> appointment_pb2.AppointmentListResponse:
        result = await _run_or_abort(
            context,
            "ListDoctorAppointments",
            self._list_doctor.execute(
                doctor_id=request.doctor_id,
                date_from=request.date_from,
                date_to=request.date_to,
                status=request.status,
                limit=request.limit,
                offset=request.offset,
            ),
        )
        return _list_to_proto(result)


def add_to_server(
    server: grpc.aio.Server,
    *,
    session_factory: async_sessionmaker[AsyncSession],
) -> str:
    servicer = AppointmentServicer(session_factory=session_factory)
    appointment_pb2_grpc.add_AppointmentServiceServicer_to_server(servicer, server)
    return appointment_pb2.DESCRIPTOR.services_by_name["AppointmentService"].full_name
