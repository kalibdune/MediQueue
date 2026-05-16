"""Unit-тесты schedule use cases: cabinet, service, schedule, time slots."""

from __future__ import annotations

import uuid
from datetime import date, datetime, timedelta, timezone
from unittest.mock import AsyncMock, MagicMock

import pytest

from mediqueue.common.errors import ConflictError, NotFoundError, ValidationFailedError
from mediqueue.modules.schedule.application.use_cases import (
    CreateCabinetUseCase,
    CreateMedicalServiceUseCase,
    CreateScheduleUseCase,
    GenerateSlotsUseCase,
    GetScheduleUseCase,
    ListAvailableSlotsUseCase,
    ListCabinetsUseCase,
    ListMedicalServicesUseCase,
    ListSchedulesUseCase,
    ReleaseSlotUseCase,
    ReserveSlotUseCase,
)

pytestmark = pytest.mark.unit

_TZ = timezone.utc


def _cabinet(number: str = "101", floor: int = 1) -> MagicMock:
    c = MagicMock()
    c.id = uuid.uuid4()
    c.number = number
    c.floor = floor
    c.description = ""
    return c


def _service(name: str = "ECG", duration: int = 30) -> MagicMock:
    s = MagicMock()
    s.id = uuid.uuid4()
    s.name = name
    s.duration_minutes = duration
    s.price_cents = 0
    s.description = ""
    return s


def _schedule(
    doctor_id: uuid.UUID | None = None,
    starts: datetime | None = None,
    ends: datetime | None = None,
) -> MagicMock:
    sc = MagicMock()
    sc.id = uuid.uuid4()
    sc.doctor_id = doctor_id or uuid.uuid4()
    base = starts or datetime(2026, 1, 10, 9, 0, tzinfo=_TZ)
    sc.starts_at = base
    sc.ends_at = ends or base + timedelta(hours=4)
    sc.work_date = MagicMock()
    sc.work_date.date.return_value = date(2026, 1, 10)
    sc.cabinet_id = None
    return sc


def _slot(
    schedule_id: uuid.UUID | None = None,
    is_reserved: bool = False,
    starts: datetime | None = None,
) -> MagicMock:
    sl = MagicMock()
    sl.id = uuid.uuid4()
    sl.schedule_id = schedule_id or uuid.uuid4()
    sl.starts_at = starts or datetime(2026, 1, 10, 9, 0, tzinfo=_TZ)
    sl.ends_at = sl.starts_at + timedelta(minutes=30)
    sl.is_reserved = is_reserved
    return sl


# ---------- Cabinet ----------


class TestCreateCabinetUseCase:
    @pytest.mark.asyncio
    async def test_creates_cabinet(self, session_factory, session) -> None:
        cab = _cabinet()
        uc = CreateCabinetUseCase(session_factory)
        uc._repo = MagicMock(
            get_by_number=AsyncMock(return_value=None),
            create=AsyncMock(return_value=cab),
        )

        dto = await uc.execute(number="101", floor=1)

        uc._repo.create.assert_awaited_once()
        assert dto.number == "101"
        session.commit.assert_awaited_once()

    @pytest.mark.asyncio
    async def test_rejects_empty_number(self, session_factory) -> None:
        uc = CreateCabinetUseCase(session_factory)
        uc._repo = MagicMock(get_by_number=AsyncMock())

        with pytest.raises(ValidationFailedError):
            await uc.execute(number="  ")

        uc._repo.get_by_number.assert_not_called()

    @pytest.mark.asyncio
    async def test_conflict_on_duplicate(self, session_factory) -> None:
        uc = CreateCabinetUseCase(session_factory)
        uc._repo = MagicMock(
            get_by_number=AsyncMock(return_value=_cabinet()),
            create=AsyncMock(),
        )

        with pytest.raises(ConflictError):
            await uc.execute(number="101")

        uc._repo.create.assert_not_called()


class TestListCabinetsUseCase:
    @pytest.mark.asyncio
    async def test_returns_all(self, session_factory) -> None:
        uc = ListCabinetsUseCase(session_factory)
        uc._repo = MagicMock(list_all=AsyncMock(return_value=[_cabinet("A"), _cabinet("B")]))

        result = await uc.execute()
        assert len(result) == 2


# ---------- MedicalService ----------


class TestCreateMedicalServiceUseCase:
    @pytest.mark.asyncio
    async def test_creates_service(self, session_factory, session) -> None:
        svc = _service()
        uc = CreateMedicalServiceUseCase(session_factory)
        uc._repo = MagicMock(
            get_by_name=AsyncMock(return_value=None),
            create=AsyncMock(return_value=svc),
        )

        dto = await uc.execute(name="ECG", duration_minutes=30, price_cents=500)

        assert dto.name == "ECG"
        session.commit.assert_awaited_once()

    @pytest.mark.asyncio
    async def test_rejects_empty_name(self, session_factory) -> None:
        uc = CreateMedicalServiceUseCase(session_factory)
        uc._repo = MagicMock(get_by_name=AsyncMock())

        with pytest.raises(ValidationFailedError):
            await uc.execute(name="", duration_minutes=30)

    @pytest.mark.asyncio
    async def test_rejects_non_positive_duration(self, session_factory) -> None:
        uc = CreateMedicalServiceUseCase(session_factory)
        uc._repo = MagicMock(get_by_name=AsyncMock())

        with pytest.raises(ValidationFailedError):
            await uc.execute(name="ECG", duration_minutes=0)

    @pytest.mark.asyncio
    async def test_rejects_negative_price(self, session_factory) -> None:
        uc = CreateMedicalServiceUseCase(session_factory)
        uc._repo = MagicMock(get_by_name=AsyncMock())

        with pytest.raises(ValidationFailedError):
            await uc.execute(name="ECG", duration_minutes=30, price_cents=-1)

    @pytest.mark.asyncio
    async def test_conflict_on_duplicate(self, session_factory) -> None:
        uc = CreateMedicalServiceUseCase(session_factory)
        uc._repo = MagicMock(
            get_by_name=AsyncMock(return_value=_service()),
            create=AsyncMock(),
        )

        with pytest.raises(ConflictError):
            await uc.execute(name="ECG", duration_minutes=30)


class TestListMedicalServicesUseCase:
    @pytest.mark.asyncio
    async def test_returns_all(self, session_factory) -> None:
        uc = ListMedicalServicesUseCase(session_factory)
        uc._repo = MagicMock(list_all=AsyncMock(return_value=[_service("A"), _service("B")]))

        result = await uc.execute()
        assert len(result) == 2


# ---------- Schedule ----------


class TestCreateScheduleUseCase:
    @pytest.mark.asyncio
    async def test_creates_schedule(self, session_factory, session) -> None:
        sch = _schedule()
        uc = CreateScheduleUseCase(session_factory)
        uc._repo = MagicMock(
            get_by_doctor_date=AsyncMock(return_value=None),
            create=AsyncMock(return_value=sch),
        )

        _wd_ts = int(datetime(2026, 1, 10, 0, 0, tzinfo=_TZ).timestamp())
        _sa_ts = int(datetime(2026, 1, 10, 9, 0, tzinfo=_TZ).timestamp())
        _ea_ts = int(datetime(2026, 1, 10, 13, 0, tzinfo=_TZ).timestamp())

        dto = await uc.execute(
            doctor_id=str(sch.doctor_id),
            work_date_ts=_wd_ts,
            starts_at_ts=_sa_ts,
            ends_at_ts=_ea_ts,
        )

        assert dto.doctor_id == str(sch.doctor_id)
        session.commit.assert_awaited_once()

    @pytest.mark.asyncio
    async def test_rejects_inverted_time_range(self, session_factory) -> None:
        uc = CreateScheduleUseCase(session_factory)
        uc._repo = MagicMock(get_by_doctor_date=AsyncMock())
        _wd_ts = int(datetime(2026, 1, 10, 0, 0, tzinfo=_TZ).timestamp())
        _sa_ts = int(datetime(2026, 1, 10, 9, 0, tzinfo=_TZ).timestamp())
        _ea_ts = int(datetime(2026, 1, 10, 13, 0, tzinfo=_TZ).timestamp())

        with pytest.raises(ValidationFailedError):
            await uc.execute(
                doctor_id=str(uuid.uuid4()),
                work_date_ts=_wd_ts,
                starts_at_ts=_ea_ts,
                ends_at_ts=_sa_ts,
            )

    @pytest.mark.asyncio
    async def test_conflict_on_existing_schedule(self, session_factory) -> None:
        sch = _schedule()
        uc = CreateScheduleUseCase(session_factory)
        uc._repo = MagicMock(
            get_by_doctor_date=AsyncMock(return_value=sch),
            create=AsyncMock(),
        )
        _wd_ts = int(datetime(2026, 1, 10, 0, 0, tzinfo=_TZ).timestamp())
        _sa_ts = int(datetime(2026, 1, 10, 9, 0, tzinfo=_TZ).timestamp())
        _ea_ts = int(datetime(2026, 1, 10, 13, 0, tzinfo=_TZ).timestamp())

        with pytest.raises(ConflictError):
            await uc.execute(
                doctor_id=str(sch.doctor_id),
                work_date_ts=_wd_ts,
                starts_at_ts=_sa_ts,
                ends_at_ts=_ea_ts,
            )


class TestGetScheduleUseCase:
    @pytest.mark.asyncio
    async def test_returns_schedule_with_slot_count(self, session_factory) -> None:
        sch = _schedule()
        uc = GetScheduleUseCase(session_factory)
        uc._schedules = MagicMock(get_by_doctor_date=AsyncMock(return_value=sch))
        uc._slots = MagicMock(count_for_schedule=AsyncMock(return_value=5))

        _wd_ts = int(datetime(2026, 1, 10, 0, 0, tzinfo=_TZ).timestamp())
        dto = await uc.execute(doctor_id=str(sch.doctor_id), work_date_ts=_wd_ts)

        assert dto.slot_count == 5

    @pytest.mark.asyncio
    async def test_raises_not_found(self, session_factory) -> None:
        uc = GetScheduleUseCase(session_factory)
        uc._schedules = MagicMock(get_by_doctor_date=AsyncMock(return_value=None))
        uc._slots = MagicMock()
        _wd_ts = int(datetime(2026, 1, 10, 0, 0, tzinfo=_TZ).timestamp())

        with pytest.raises(NotFoundError):
            await uc.execute(doctor_id=str(uuid.uuid4()), work_date_ts=_wd_ts)


class TestListSchedulesUseCase:
    @pytest.mark.asyncio
    async def test_returns_schedule_list(self, session_factory) -> None:
        schedules = [_schedule(), _schedule()]
        uc = ListSchedulesUseCase(session_factory)
        uc._schedules = MagicMock(list_schedules=AsyncMock(return_value=(schedules, 2)))
        uc._slots = MagicMock(count_for_schedule=AsyncMock(return_value=0))

        result = await uc.execute()
        assert result.total == 2
        assert len(result.schedules) == 2

    @pytest.mark.asyncio
    async def test_clamps_limit_and_offset(self, session_factory) -> None:
        uc = ListSchedulesUseCase(session_factory)
        uc._schedules = MagicMock(list_schedules=AsyncMock(return_value=([], 0)))
        uc._slots = MagicMock(count_for_schedule=AsyncMock(return_value=0))

        await uc.execute(limit=200, offset=-10)

        call = uc._schedules.list_schedules.call_args.kwargs
        assert call["limit"] == 100
        assert call["offset"] == 0


# ---------- GenerateSlots ----------


class TestGenerateSlotsUseCase:
    @pytest.mark.asyncio
    async def test_generates_correct_number_of_slots(self, session_factory, session) -> None:
        sch = _schedule(
            starts=datetime(2026, 1, 10, 9, 0, tzinfo=_TZ),
            ends=datetime(2026, 1, 10, 11, 0, tzinfo=_TZ),
        )
        uc = GenerateSlotsUseCase(session_factory)
        uc._schedules = MagicMock(get_by_id=AsyncMock(return_value=sch))
        uc._slots = MagicMock(
            count_for_schedule=AsyncMock(return_value=0),
            bulk_create=AsyncMock(return_value=[_slot(), _slot(), _slot(), _slot()]),
        )

        result = await uc.execute(schedule_id=str(sch.id), slot_duration_min=30)

        assert result.generated == 4
        call_data = uc._slots.bulk_create.call_args[0][1]
        assert len(call_data) == 4
        session.commit.assert_awaited_once()

    @pytest.mark.asyncio
    async def test_rejects_non_positive_duration(self, session_factory) -> None:
        uc = GenerateSlotsUseCase(session_factory)
        uc._schedules = MagicMock(get_by_id=AsyncMock())

        with pytest.raises(ValidationFailedError):
            await uc.execute(schedule_id=str(uuid.uuid4()), slot_duration_min=0)

    @pytest.mark.asyncio
    async def test_conflict_when_slots_exist(self, session_factory) -> None:
        sch = _schedule()
        uc = GenerateSlotsUseCase(session_factory)
        uc._schedules = MagicMock(get_by_id=AsyncMock(return_value=sch))
        uc._slots = MagicMock(
            count_for_schedule=AsyncMock(return_value=4),
            bulk_create=AsyncMock(),
        )

        with pytest.raises(ConflictError):
            await uc.execute(schedule_id=str(sch.id), slot_duration_min=30)

        uc._slots.bulk_create.assert_not_called()

    @pytest.mark.asyncio
    async def test_raises_when_schedule_not_found(self, session_factory) -> None:
        uc = GenerateSlotsUseCase(session_factory)
        uc._schedules = MagicMock(get_by_id=AsyncMock(return_value=None))
        uc._slots = MagicMock()

        with pytest.raises(NotFoundError):
            await uc.execute(schedule_id=str(uuid.uuid4()), slot_duration_min=30)

    @pytest.mark.asyncio
    async def test_rejects_window_too_short(self, session_factory) -> None:
        sch = _schedule(
            starts=datetime(2026, 1, 10, 9, 0, tzinfo=_TZ),
            ends=datetime(2026, 1, 10, 9, 20, tzinfo=_TZ),
        )
        uc = GenerateSlotsUseCase(session_factory)
        uc._schedules = MagicMock(get_by_id=AsyncMock(return_value=sch))
        uc._slots = MagicMock(count_for_schedule=AsyncMock(return_value=0))

        with pytest.raises(ValidationFailedError):
            await uc.execute(schedule_id=str(sch.id), slot_duration_min=30)


# ---------- Slot reserve/release ----------


class TestReserveSlotUseCase:
    @pytest.mark.asyncio
    async def test_reserves_free_slot(self, session_factory, session) -> None:
        sl = _slot(is_reserved=False)
        updated = _slot(is_reserved=True)
        uc = ReserveSlotUseCase(session_factory)
        uc._repo = MagicMock(
            get_by_id=AsyncMock(return_value=sl),
            set_reserved=AsyncMock(return_value=updated),
        )

        dto = await uc.execute(slot_id=str(sl.id))

        assert dto.is_reserved is True
        session.commit.assert_awaited_once()

    @pytest.mark.asyncio
    async def test_conflict_when_already_reserved(self, session_factory) -> None:
        sl = _slot(is_reserved=True)
        uc = ReserveSlotUseCase(session_factory)
        uc._repo = MagicMock(
            get_by_id=AsyncMock(return_value=sl),
            set_reserved=AsyncMock(),
        )

        with pytest.raises(ConflictError):
            await uc.execute(slot_id=str(sl.id))

        uc._repo.set_reserved.assert_not_called()

    @pytest.mark.asyncio
    async def test_raises_when_slot_not_found(self, session_factory) -> None:
        uc = ReserveSlotUseCase(session_factory)
        uc._repo = MagicMock(get_by_id=AsyncMock(return_value=None))

        with pytest.raises(NotFoundError):
            await uc.execute(slot_id=str(uuid.uuid4()))


class TestListAvailableSlotsUseCase:
    @pytest.mark.asyncio
    async def test_returns_available_slots(self, session_factory) -> None:
        slots = [_slot(), _slot()]
        uc = ListAvailableSlotsUseCase(session_factory)
        uc._repo = MagicMock(list_available=AsyncMock(return_value=slots))

        _df_ts = int(datetime(2026, 1, 10, 0, 0, tzinfo=_TZ).timestamp())
        _dt_ts = int(datetime(2026, 1, 17, 0, 0, tzinfo=_TZ).timestamp())
        result = await uc.execute(
            doctor_id=str(uuid.uuid4()),
            date_from_ts=_df_ts,
            date_to_ts=_dt_ts,
        )

        assert len(result) == 2


class TestReleaseSlotUseCase:
    @pytest.mark.asyncio
    async def test_releases_slot(self, session_factory, session) -> None:
        sl = _slot(is_reserved=True)
        released = _slot(is_reserved=False)
        uc = ReleaseSlotUseCase(session_factory)
        uc._repo = MagicMock(
            get_by_id=AsyncMock(return_value=sl),
            set_reserved=AsyncMock(return_value=released),
        )

        dto = await uc.execute(slot_id=str(sl.id))

        assert dto.is_reserved is False
        uc._repo.set_reserved.assert_awaited_once()
        session.commit.assert_awaited_once()

    @pytest.mark.asyncio
    async def test_raises_when_slot_not_found(self, session_factory) -> None:
        uc = ReleaseSlotUseCase(session_factory)
        uc._repo = MagicMock(get_by_id=AsyncMock(return_value=None))

        with pytest.raises(NotFoundError):
            await uc.execute(slot_id=str(uuid.uuid4()))
