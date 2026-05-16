"""gRPC presentation для ScheduleService."""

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
from mediqueue.contracts.grpc_gen import schedule_pb2, schedule_pb2_grpc
from mediqueue.modules.schedule.application.use_cases import (
    CabinetDTO,
    CreateCabinetUseCase,
    CreateMedicalServiceUseCase,
    CreateScheduleUseCase,
    GenerateSlotsUseCase,
    GetScheduleUseCase,
    ListAvailableSlotsUseCase,
    ListCabinetsUseCase,
    ListMedicalServicesUseCase,
    ListSchedulesUseCase,
    MedicalServiceDTO,
    ReleaseSlotUseCase,
    ReserveSlotUseCase,
    ScheduleDTO,
    TimeSlotDTO,
)

if TYPE_CHECKING:
    from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker


T = TypeVar("T")

log = get_logger("mediqueue.schedule.grpc")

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
        log.info("schedule_grpc_domain_error", method=method, code=e.code, msg=e.message)
        await context.abort(code, e.message)
        raise
    except Exception:  # noqa: BLE001
        log.exception("schedule_grpc_unhandled", method=method)
        await context.abort(grpc.StatusCode.INTERNAL, "Internal error")
        raise


# ---------- Proto converters ----------


def _cabinet_to_proto(dto: CabinetDTO) -> schedule_pb2.Cabinet:
    return schedule_pb2.Cabinet(
        id=dto.id, number=dto.number, floor=dto.floor, description=dto.description
    )


def _service_to_proto(dto: MedicalServiceDTO) -> schedule_pb2.MedicalService:
    return schedule_pb2.MedicalService(
        id=dto.id,
        name=dto.name,
        duration_minutes=dto.duration_minutes,
        price_cents=dto.price_cents,
        currency=dto.currency,
        description=dto.description,
    )


def _schedule_to_proto(dto: ScheduleDTO) -> schedule_pb2.ScheduleInfo:
    return schedule_pb2.ScheduleInfo(
        id=dto.id,
        doctor_id=dto.doctor_id,
        work_date_ts=dto.work_date_ts,
        starts_at_ts=dto.starts_at_ts,
        ends_at_ts=dto.ends_at_ts,
        cabinet_id=dto.cabinet_id,
        slot_count=dto.slot_count,
    )


def _slot_to_proto(dto: TimeSlotDTO) -> schedule_pb2.TimeSlot:
    return schedule_pb2.TimeSlot(
        id=dto.id,
        schedule_id=dto.schedule_id,
        starts_at_ts=dto.starts_at_ts,
        ends_at_ts=dto.ends_at_ts,
        is_reserved=dto.is_reserved,
    )


# ---------- Servicer ----------


class ScheduleServicer(schedule_pb2_grpc.ScheduleServiceServicer):
    def __init__(self, *, session_factory: async_sessionmaker[AsyncSession]) -> None:
        self._create_cabinet = CreateCabinetUseCase(session_factory)
        self._list_cabinets = ListCabinetsUseCase(session_factory)
        self._create_service = CreateMedicalServiceUseCase(session_factory)
        self._list_services = ListMedicalServicesUseCase(session_factory)
        self._create_schedule = CreateScheduleUseCase(session_factory)
        self._get_schedule = GetScheduleUseCase(session_factory)
        self._list_schedules = ListSchedulesUseCase(session_factory)
        self._generate_slots = GenerateSlotsUseCase(session_factory)
        self._list_available = ListAvailableSlotsUseCase(session_factory)
        self._reserve_slot = ReserveSlotUseCase(session_factory)
        self._release_slot = ReleaseSlotUseCase(session_factory)

    async def CreateCabinet(  # noqa: N802
        self,
        request: schedule_pb2.CreateCabinetRequest,
        context: grpc.aio.ServicerContext,
    ) -> schedule_pb2.Cabinet:
        dto = await _run_or_abort(
            context,
            "CreateCabinet",
            self._create_cabinet.execute(
                number=request.number,
                floor=request.floor,
                description=request.description,
            ),
        )
        return _cabinet_to_proto(dto)

    async def ListCabinets(  # noqa: N802
        self,
        request: schedule_pb2.ListCabinetsRequest,
        context: grpc.aio.ServicerContext,
    ) -> schedule_pb2.ListCabinetsResponse:
        cabinets = await _run_or_abort(context, "ListCabinets", self._list_cabinets.execute())
        return schedule_pb2.ListCabinetsResponse(cabinets=[_cabinet_to_proto(c) for c in cabinets])

    async def CreateMedicalService(  # noqa: N802
        self,
        request: schedule_pb2.CreateMedicalServiceRequest,
        context: grpc.aio.ServicerContext,
    ) -> schedule_pb2.MedicalService:
        dto = await _run_or_abort(
            context,
            "CreateMedicalService",
            self._create_service.execute(
                name=request.name,
                duration_minutes=request.duration_minutes,
                price_cents=request.price_cents,
                currency=request.currency,
                description=request.description,
            ),
        )
        return _service_to_proto(dto)

    async def ListMedicalServices(  # noqa: N802
        self,
        request: schedule_pb2.ListMedicalServicesRequest,
        context: grpc.aio.ServicerContext,
    ) -> schedule_pb2.ListMedicalServicesResponse:
        services = await _run_or_abort(
            context, "ListMedicalServices", self._list_services.execute()
        )
        return schedule_pb2.ListMedicalServicesResponse(
            services=[_service_to_proto(s) for s in services]
        )

    async def CreateSchedule(  # noqa: N802
        self,
        request: schedule_pb2.CreateScheduleRequest,
        context: grpc.aio.ServicerContext,
    ) -> schedule_pb2.ScheduleInfo:
        dto = await _run_or_abort(
            context,
            "CreateSchedule",
            self._create_schedule.execute(
                doctor_id=request.doctor_id,
                work_date_ts=request.work_date_ts,
                starts_at_ts=request.starts_at_ts,
                ends_at_ts=request.ends_at_ts,
                cabinet_id=request.cabinet_id,
            ),
        )
        return _schedule_to_proto(dto)

    async def GetSchedule(  # noqa: N802
        self,
        request: schedule_pb2.GetScheduleRequest,
        context: grpc.aio.ServicerContext,
    ) -> schedule_pb2.ScheduleInfo:
        dto = await _run_or_abort(
            context,
            "GetSchedule",
            self._get_schedule.execute(
                doctor_id=request.doctor_id,
                work_date_ts=request.work_date_ts,
            ),
        )
        return _schedule_to_proto(dto)

    async def ListSchedules(  # noqa: N802
        self,
        request: schedule_pb2.ListSchedulesRequest,
        context: grpc.aio.ServicerContext,
    ) -> schedule_pb2.ListSchedulesResponse:
        result = await _run_or_abort(
            context,
            "ListSchedules",
            self._list_schedules.execute(
                doctor_id=request.doctor_id,
                date_from_ts=request.date_from_ts,
                date_to_ts=request.date_to_ts,
                limit=request.limit,
                offset=request.offset,
            ),
        )
        return schedule_pb2.ListSchedulesResponse(
            schedules=[_schedule_to_proto(s) for s in result.schedules],
            total=result.total,
        )

    async def GenerateSlots(  # noqa: N802
        self,
        request: schedule_pb2.GenerateSlotsRequest,
        context: grpc.aio.ServicerContext,
    ) -> schedule_pb2.GenerateSlotsResponse:
        result = await _run_or_abort(
            context,
            "GenerateSlots",
            self._generate_slots.execute(
                schedule_id=request.schedule_id,
                slot_duration_min=request.slot_duration_min,
            ),
        )
        return schedule_pb2.GenerateSlotsResponse(
            slots=[_slot_to_proto(s) for s in result.slots],
            generated=result.generated,
        )

    async def ListAvailableSlots(  # noqa: N802
        self,
        request: schedule_pb2.ListAvailableSlotsRequest,
        context: grpc.aio.ServicerContext,
    ) -> schedule_pb2.ListAvailableSlotsResponse:
        slots = await _run_or_abort(
            context,
            "ListAvailableSlots",
            self._list_available.execute(
                doctor_id=request.doctor_id,
                date_from_ts=request.date_from_ts,
                date_to_ts=request.date_to_ts,
            ),
        )
        return schedule_pb2.ListAvailableSlotsResponse(slots=[_slot_to_proto(s) for s in slots])

    async def ReserveSlot(  # noqa: N802
        self,
        request: schedule_pb2.ReserveSlotRequest,
        context: grpc.aio.ServicerContext,
    ) -> schedule_pb2.TimeSlot:
        dto = await _run_or_abort(
            context,
            "ReserveSlot",
            self._reserve_slot.execute(slot_id=request.slot_id),
        )
        return _slot_to_proto(dto)

    async def ReleaseSlot(  # noqa: N802
        self,
        request: schedule_pb2.ReleaseSlotRequest,
        context: grpc.aio.ServicerContext,
    ) -> schedule_pb2.TimeSlot:
        dto = await _run_or_abort(
            context,
            "ReleaseSlot",
            self._release_slot.execute(slot_id=request.slot_id),
        )
        return _slot_to_proto(dto)


def add_to_server(
    server: grpc.aio.Server,
    *,
    session_factory: async_sessionmaker[AsyncSession],
) -> str:
    servicer = ScheduleServicer(session_factory=session_factory)
    schedule_pb2_grpc.add_ScheduleServiceServicer_to_server(servicer, server)
    return schedule_pb2.DESCRIPTOR.services_by_name["ScheduleService"].full_name
