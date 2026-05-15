"""Unit-тесты users use cases: specialty, patient, doctor."""

from __future__ import annotations

import uuid
from datetime import date, datetime, timezone
from unittest.mock import AsyncMock, MagicMock

import pytest

from mediqueue.common.errors import ConflictError, NotFoundError, ValidationFailedError
from mediqueue.modules.users.application.use_cases import (
    CreateDoctorUseCase,
    CreatePatientUseCase,
    CreateSpecialtyUseCase,
    GetDoctorUseCase,
    GetPatientUseCase,
    ListDoctorsUseCase,
    ListSpecialtiesUseCase,
    UpdatePatientUseCase,
)

pytestmark = pytest.mark.unit


def _specialty(name: str = "Cardiology", description: str = "Heart") -> MagicMock:
    s = MagicMock()
    s.id = uuid.uuid4()
    s.name = name
    s.description = description
    return s


def _patient(
    user_id: uuid.UUID | None = None,
    phone: str = "+79001234567",
    birth_date: date | None = None,
) -> MagicMock:
    p = MagicMock()
    p.id = uuid.uuid4()
    p.user_id = user_id or uuid.uuid4()
    p.phone = phone
    p.birth_date = birth_date or date(1990, 1, 1)
    p.created_at = datetime.now(timezone.utc)
    return p


def _doctor(
    user_id: uuid.UUID | None = None,
    specialty: MagicMock | None = None,
) -> MagicMock:
    spec = specialty or _specialty()
    d = MagicMock()
    d.id = uuid.uuid4()
    d.user_id = user_id or uuid.uuid4()
    d.specialty_id = spec.id
    d.specialty = spec
    d.bio = "Experienced"
    d.created_at = datetime.now(timezone.utc)
    return d


# ---------- Specialty ----------


class TestCreateSpecialtyUseCase:
    @pytest.mark.asyncio
    async def test_creates_specialty(self, session_factory, session) -> None:
        spec = _specialty()
        uc = CreateSpecialtyUseCase(session_factory)
        uc._repo = MagicMock(
            get_by_name=AsyncMock(return_value=None),
            create=AsyncMock(return_value=spec),
        )

        dto = await uc.execute(name="Cardiology", description="Heart")

        uc._repo.create.assert_awaited_once()
        assert dto.name == spec.name
        session.commit.assert_awaited_once()

    @pytest.mark.asyncio
    async def test_rejects_empty_name(self, session_factory) -> None:
        uc = CreateSpecialtyUseCase(session_factory)
        uc._repo = MagicMock(get_by_name=AsyncMock())

        with pytest.raises(ValidationFailedError):
            await uc.execute(name="   ")

        uc._repo.get_by_name.assert_not_called()

    @pytest.mark.asyncio
    async def test_conflict_on_duplicate(self, session_factory) -> None:
        uc = CreateSpecialtyUseCase(session_factory)
        uc._repo = MagicMock(
            get_by_name=AsyncMock(return_value=_specialty()),
            create=AsyncMock(),
        )

        with pytest.raises(ConflictError):
            await uc.execute(name="Cardiology")

        uc._repo.create.assert_not_called()


class TestListSpecialtiesUseCase:
    @pytest.mark.asyncio
    async def test_returns_all(self, session_factory) -> None:
        specs = [_specialty("A"), _specialty("B")]
        uc = ListSpecialtiesUseCase(session_factory)
        uc._repo = MagicMock(list_all=AsyncMock(return_value=specs))

        result = await uc.execute()
        assert len(result) == 2
        assert result[0].name == "A"


# ---------- Patient ----------


class TestCreatePatientUseCase:
    @pytest.mark.asyncio
    async def test_creates_patient(self, session_factory, session) -> None:
        uid = uuid.uuid4()
        patient = _patient(user_id=uid)
        uc = CreatePatientUseCase(session_factory)
        uc._repo = MagicMock(
            get_by_user_id=AsyncMock(return_value=None),
            create=AsyncMock(return_value=patient),
        )

        dto = await uc.execute(user_id=str(uid), phone="+79001234567")

        uc._repo.create.assert_awaited_once()
        assert dto.user_id == str(uid)
        session.commit.assert_awaited_once()

    @pytest.mark.asyncio
    async def test_conflict_when_profile_exists(self, session_factory) -> None:
        uid = uuid.uuid4()
        uc = CreatePatientUseCase(session_factory)
        uc._repo = MagicMock(
            get_by_user_id=AsyncMock(return_value=_patient(user_id=uid)),
            create=AsyncMock(),
        )

        with pytest.raises(ConflictError):
            await uc.execute(user_id=str(uid))

        uc._repo.create.assert_not_called()


class TestGetPatientUseCase:
    @pytest.mark.asyncio
    async def test_returns_patient(self, session_factory) -> None:
        uid = uuid.uuid4()
        patient = _patient(user_id=uid)
        uc = GetPatientUseCase(session_factory)
        uc._repo = MagicMock(get_by_user_id=AsyncMock(return_value=patient))

        dto = await uc.execute(user_id=str(uid))
        assert dto.user_id == str(uid)

    @pytest.mark.asyncio
    async def test_raises_not_found(self, session_factory) -> None:
        uc = GetPatientUseCase(session_factory)
        uc._repo = MagicMock(get_by_user_id=AsyncMock(return_value=None))

        with pytest.raises(NotFoundError):
            await uc.execute(user_id=str(uuid.uuid4()))


class TestUpdatePatientUseCase:
    @pytest.mark.asyncio
    async def test_updates_phone(self, session_factory, session) -> None:
        uid = uuid.uuid4()
        updated = _patient(user_id=uid, phone="+70000000001")
        uc = UpdatePatientUseCase(session_factory)
        uc._repo = MagicMock(update=AsyncMock(return_value=updated))

        dto = await uc.execute(user_id=str(uid), phone="+70000000001")

        assert dto.phone == "+70000000001"
        session.commit.assert_awaited_once()

    @pytest.mark.asyncio
    async def test_raises_not_found(self, session_factory) -> None:
        uc = UpdatePatientUseCase(session_factory)
        uc._repo = MagicMock(update=AsyncMock(return_value=None))

        with pytest.raises(NotFoundError):
            await uc.execute(user_id=str(uuid.uuid4()), phone="+7")


# ---------- Doctor ----------


class TestCreateDoctorUseCase:
    @pytest.mark.asyncio
    async def test_creates_doctor(self, session_factory, session) -> None:
        uid = uuid.uuid4()
        spec = _specialty()
        doctor = _doctor(user_id=uid, specialty=spec)
        uc = CreateDoctorUseCase(session_factory)
        uc._specialties = MagicMock(
            get_by_id=AsyncMock(return_value=spec)
        )
        uc._doctors = MagicMock(
            get_by_user_id=AsyncMock(return_value=None),
            create=AsyncMock(return_value=doctor),
        )

        dto = await uc.execute(user_id=str(uid), specialty_id=str(spec.id))

        uc._doctors.create.assert_awaited_once()
        assert dto.user_id == str(uid)
        assert dto.specialty_id == str(spec.id)
        session.commit.assert_awaited_once()

    @pytest.mark.asyncio
    async def test_raises_when_specialty_not_found(self, session_factory) -> None:
        uc = CreateDoctorUseCase(session_factory)
        uc._specialties = MagicMock(get_by_id=AsyncMock(return_value=None))
        uc._doctors = MagicMock(
            get_by_user_id=AsyncMock(return_value=None),
            create=AsyncMock(),
        )

        with pytest.raises(NotFoundError):
            await uc.execute(
                user_id=str(uuid.uuid4()), specialty_id=str(uuid.uuid4())
            )
        uc._doctors.create.assert_not_called()

    @pytest.mark.asyncio
    async def test_conflict_when_doctor_exists(self, session_factory) -> None:
        uid = uuid.uuid4()
        spec = _specialty()
        uc = CreateDoctorUseCase(session_factory)
        uc._specialties = MagicMock(get_by_id=AsyncMock(return_value=spec))
        uc._doctors = MagicMock(
            get_by_user_id=AsyncMock(return_value=_doctor(user_id=uid)),
            create=AsyncMock(),
        )

        with pytest.raises(ConflictError):
            await uc.execute(user_id=str(uid), specialty_id=str(spec.id))

        uc._doctors.create.assert_not_called()


class TestGetDoctorUseCase:
    @pytest.mark.asyncio
    async def test_returns_doctor(self, session_factory) -> None:
        uid = uuid.uuid4()
        doctor = _doctor(user_id=uid)
        uc = GetDoctorUseCase(session_factory)
        uc._repo = MagicMock(get_by_user_id=AsyncMock(return_value=doctor))

        dto = await uc.execute(user_id=str(uid))
        assert dto.user_id == str(uid)

    @pytest.mark.asyncio
    async def test_raises_not_found(self, session_factory) -> None:
        uc = GetDoctorUseCase(session_factory)
        uc._repo = MagicMock(get_by_user_id=AsyncMock(return_value=None))

        with pytest.raises(NotFoundError):
            await uc.execute(user_id=str(uuid.uuid4()))


class TestListDoctorsUseCase:
    @pytest.mark.asyncio
    async def test_returns_list(self, session_factory) -> None:
        doctors = [_doctor(), _doctor()]
        uc = ListDoctorsUseCase(session_factory)
        uc._repo = MagicMock(
            list_doctors=AsyncMock(return_value=(doctors, 2))
        )

        result = await uc.execute()
        assert result.total == 2
        assert len(result.doctors) == 2

    @pytest.mark.asyncio
    async def test_clamps_limit(self, session_factory) -> None:
        uc = ListDoctorsUseCase(session_factory)
        uc._repo = MagicMock(list_doctors=AsyncMock(return_value=([], 0)))

        await uc.execute(limit=9999, offset=-5)

        call_args = uc._repo.list_doctors.call_args
        assert call_args.kwargs["limit"] == 100
        assert call_args.kwargs["offset"] == 0
