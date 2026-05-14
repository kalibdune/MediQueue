"""gRPC presentation для UserService."""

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
from mediqueue.contracts.grpc_gen import user_pb2, user_pb2_grpc
from mediqueue.modules.users.application.use_cases import (
    CreateDoctorUseCase,
    CreatePatientUseCase,
    CreateSpecialtyUseCase,
    DoctorDTO,
    DoctorListDTO,
    GetDoctorUseCase,
    GetPatientUseCase,
    ListDoctorsUseCase,
    ListSpecialtiesUseCase,
    PatientDTO,
    SpecialtyDTO,
    UpdatePatientUseCase,
)

if TYPE_CHECKING:
    from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker


T = TypeVar("T")

log = get_logger("mediqueue.users.grpc")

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
        log.info("users_grpc_domain_error", method=method, code=e.code, msg=e.message)
        await context.abort(code, e.message)
        raise
    except Exception:  # noqa: BLE001
        log.exception("users_grpc_unhandled", method=method)
        await context.abort(grpc.StatusCode.INTERNAL, "Internal error")
        raise


# ---------- Proto converters ----------


def _specialty_to_proto(dto: SpecialtyDTO) -> user_pb2.Specialty:
    return user_pb2.Specialty(id=dto.id, name=dto.name, description=dto.description)


def _patient_to_proto(dto: PatientDTO) -> user_pb2.PatientProfile:
    return user_pb2.PatientProfile(
        id=dto.id,
        user_id=dto.user_id,
        phone=dto.phone,
        birth_date=dto.birth_date,
        created_at=dto.created_at,
    )


def _doctor_to_proto(dto: DoctorDTO) -> user_pb2.DoctorProfile:
    return user_pb2.DoctorProfile(
        id=dto.id,
        user_id=dto.user_id,
        specialty_id=dto.specialty_id,
        specialty_name=dto.specialty_name,
        bio=dto.bio,
        created_at=dto.created_at,
    )


def _doctor_list_to_proto(dto: DoctorListDTO) -> user_pb2.ListDoctorsResponse:
    return user_pb2.ListDoctorsResponse(
        doctors=[_doctor_to_proto(d) for d in dto.doctors],
        total=dto.total,
    )


# ---------- Servicer ----------


class UserServicer(user_pb2_grpc.UserServiceServicer):
    def __init__(self, *, session_factory: async_sessionmaker[AsyncSession]) -> None:
        self._create_patient = CreatePatientUseCase(session_factory)
        self._get_patient = GetPatientUseCase(session_factory)
        self._update_patient = UpdatePatientUseCase(session_factory)
        self._create_specialty = CreateSpecialtyUseCase(session_factory)
        self._list_specialties = ListSpecialtiesUseCase(session_factory)
        self._create_doctor = CreateDoctorUseCase(session_factory)
        self._get_doctor = GetDoctorUseCase(session_factory)
        self._list_doctors = ListDoctorsUseCase(session_factory)

    async def CreatePatient(  # noqa: N802
        self,
        request: user_pb2.CreatePatientRequest,
        context: grpc.aio.ServicerContext,
    ) -> user_pb2.PatientProfile:
        dto = await _run_or_abort(
            context,
            "CreatePatient",
            self._create_patient.execute(
                user_id=request.user_id,
                phone=request.phone,
                birth_date=request.birth_date,
            ),
        )
        return _patient_to_proto(dto)

    async def GetPatient(  # noqa: N802
        self,
        request: user_pb2.GetPatientRequest,
        context: grpc.aio.ServicerContext,
    ) -> user_pb2.PatientProfile:
        dto = await _run_or_abort(
            context,
            "GetPatient",
            self._get_patient.execute(user_id=request.user_id),
        )
        return _patient_to_proto(dto)

    async def UpdatePatient(  # noqa: N802
        self,
        request: user_pb2.UpdatePatientRequest,
        context: grpc.aio.ServicerContext,
    ) -> user_pb2.PatientProfile:
        dto = await _run_or_abort(
            context,
            "UpdatePatient",
            self._update_patient.execute(
                user_id=request.user_id,
                phone=request.phone or None,
                birth_date=request.birth_date or None,
            ),
        )
        return _patient_to_proto(dto)

    async def CreateSpecialty(  # noqa: N802
        self,
        request: user_pb2.CreateSpecialtyRequest,
        context: grpc.aio.ServicerContext,
    ) -> user_pb2.Specialty:
        dto = await _run_or_abort(
            context,
            "CreateSpecialty",
            self._create_specialty.execute(
                name=request.name,
                description=request.description,
            ),
        )
        return _specialty_to_proto(dto)

    async def ListSpecialties(  # noqa: N802
        self,
        request: user_pb2.ListSpecialtiesRequest,
        context: grpc.aio.ServicerContext,
    ) -> user_pb2.ListSpecialtiesResponse:
        specialties = await _run_or_abort(
            context,
            "ListSpecialties",
            self._list_specialties.execute(),
        )
        return user_pb2.ListSpecialtiesResponse(
            specialties=[_specialty_to_proto(s) for s in specialties]
        )

    async def CreateDoctor(  # noqa: N802
        self,
        request: user_pb2.CreateDoctorRequest,
        context: grpc.aio.ServicerContext,
    ) -> user_pb2.DoctorProfile:
        dto = await _run_or_abort(
            context,
            "CreateDoctor",
            self._create_doctor.execute(
                user_id=request.user_id,
                specialty_id=request.specialty_id,
                bio=request.bio,
            ),
        )
        return _doctor_to_proto(dto)

    async def GetDoctor(  # noqa: N802
        self,
        request: user_pb2.GetDoctorRequest,
        context: grpc.aio.ServicerContext,
    ) -> user_pb2.DoctorProfile:
        dto = await _run_or_abort(
            context,
            "GetDoctor",
            self._get_doctor.execute(user_id=request.user_id),
        )
        return _doctor_to_proto(dto)

    async def ListDoctors(  # noqa: N802
        self,
        request: user_pb2.ListDoctorsRequest,
        context: grpc.aio.ServicerContext,
    ) -> user_pb2.ListDoctorsResponse:
        dto = await _run_or_abort(
            context,
            "ListDoctors",
            self._list_doctors.execute(
                specialty_id=request.specialty_id,
                limit=request.limit,
                offset=request.offset,
            ),
        )
        return _doctor_list_to_proto(dto)


def add_to_server(
    server: grpc.aio.Server,
    *,
    session_factory: async_sessionmaker[AsyncSession],
) -> str:
    """Зарегистрировать UserService в gRPC-сервере. Возвращает full service name."""
    servicer = UserServicer(session_factory=session_factory)
    user_pb2_grpc.add_UserServiceServicer_to_server(servicer, server)
    return user_pb2.DESCRIPTOR.services_by_name["UserService"].full_name
