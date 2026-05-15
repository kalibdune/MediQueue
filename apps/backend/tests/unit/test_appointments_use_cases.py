"""Unit-тесты appointments use cases: booking, status transitions, listing."""

from __future__ import annotations

import uuid
from datetime import datetime, timezone
from unittest.mock import AsyncMock, MagicMock

import pytest

from mediqueue.common.errors import ConflictError, NotFoundError, ValidationFailedError
from mediqueue.modules.appointments.application.use_cases import (
    BookAppointmentUseCase,
    CancelAppointmentUseCase,
    CompleteAppointmentUseCase,
    ConfirmAppointmentUseCase,
    GetAppointmentUseCase,
    ListDoctorAppointmentsUseCase,
    ListPatientAppointmentsUseCase,
)

pytestmark = pytest.mark.unit

_NOW = datetime.now(timezone.utc)


def _slot(is_reserved: bool = False) -> MagicMock:
    sl = MagicMock()
    sl.id = uuid.uuid4()
    sl.is_reserved = is_reserved
    sl.starts_at = _NOW
    sl.ends_at = _NOW
    return sl


def _appointment(
    status: str = "created",
    patient_id: uuid.UUID | None = None,
    doctor_id: uuid.UUID | None = None,
    slot_id: uuid.UUID | None = None,
) -> MagicMock:
    a = MagicMock()
    a.id = uuid.uuid4()
    a.patient_id = patient_id or uuid.uuid4()
    a.doctor_id = doctor_id or uuid.uuid4()
    a.slot_id = slot_id or uuid.uuid4()
    a.service_id = None
    a.starts_at = _NOW
    a.ends_at = _NOW
    a.status = status
    a.notes = ""
    a.idempotency_key = ""
    a.created_at = _NOW
    a.updated_at = _NOW
    return a


# ---------- BookAppointmentUseCase ----------


class TestBookAppointmentUseCase:
    @pytest.mark.asyncio
    async def test_books_free_slot(self, session_factory, session) -> None:
        slot = _slot(is_reserved=False)
        appt = _appointment(slot_id=slot.id)
        user_id = uuid.uuid4()

        uc = BookAppointmentUseCase(session_factory)
        uc._repo = MagicMock(
            get_by_idempotency_key=AsyncMock(return_value=None),
            lock_slot_for_update=AsyncMock(return_value=slot),
            mark_slot_reserved=AsyncMock(),
            create=AsyncMock(return_value=appt),
            get_patient_user_id=AsyncMock(return_value=user_id),
        )
        uc._outbox = MagicMock(create=AsyncMock())

        dto = await uc.execute(
            patient_id=str(appt.patient_id),
            doctor_id=str(appt.doctor_id),
            slot_id=str(slot.id),
        )

        uc._repo.mark_slot_reserved.assert_awaited_once()
        uc._repo.create.assert_awaited_once()
        uc._outbox.create.assert_awaited_once()
        session.commit.assert_awaited_once()
        assert dto.slot_id == str(slot.id)

    @pytest.mark.asyncio
    async def test_returns_existing_on_idempotency_hit(
        self, session_factory
    ) -> None:
        existing = _appointment()
        uc = BookAppointmentUseCase(session_factory)
        uc._repo = MagicMock(
            get_by_idempotency_key=AsyncMock(return_value=existing),
            lock_slot_for_update=AsyncMock(),
            create=AsyncMock(),
        )
        uc._outbox = MagicMock(create=AsyncMock())

        dto = await uc.execute(
            patient_id=str(uuid.uuid4()),
            doctor_id=str(uuid.uuid4()),
            slot_id=str(uuid.uuid4()),
            idempotency_key="key-123",
        )

        assert dto.id == str(existing.id)
        uc._repo.lock_slot_for_update.assert_not_called()
        uc._outbox.create.assert_not_called()

    @pytest.mark.asyncio
    async def test_conflict_when_slot_already_reserved(
        self, session_factory
    ) -> None:
        slot = _slot(is_reserved=True)
        uc = BookAppointmentUseCase(session_factory)
        uc._repo = MagicMock(
            get_by_idempotency_key=AsyncMock(return_value=None),
            lock_slot_for_update=AsyncMock(return_value=slot),
            create=AsyncMock(),
        )
        uc._outbox = MagicMock(create=AsyncMock())

        with pytest.raises(ConflictError):
            await uc.execute(
                patient_id=str(uuid.uuid4()),
                doctor_id=str(uuid.uuid4()),
                slot_id=str(slot.id),
            )
        uc._repo.create.assert_not_called()

    @pytest.mark.asyncio
    async def test_raises_when_slot_not_found(self, session_factory) -> None:
        uc = BookAppointmentUseCase(session_factory)
        uc._repo = MagicMock(
            get_by_idempotency_key=AsyncMock(return_value=None),
            lock_slot_for_update=AsyncMock(return_value=None),
            create=AsyncMock(),
        )
        uc._outbox = MagicMock()

        with pytest.raises(NotFoundError):
            await uc.execute(
                patient_id=str(uuid.uuid4()),
                doctor_id=str(uuid.uuid4()),
                slot_id=str(uuid.uuid4()),
            )

    @pytest.mark.asyncio
    async def test_no_outbox_when_user_id_unavailable(
        self, session_factory, session
    ) -> None:
        slot = _slot(is_reserved=False)
        appt = _appointment(slot_id=slot.id)

        uc = BookAppointmentUseCase(session_factory)
        uc._repo = MagicMock(
            get_by_idempotency_key=AsyncMock(return_value=None),
            lock_slot_for_update=AsyncMock(return_value=slot),
            mark_slot_reserved=AsyncMock(),
            create=AsyncMock(return_value=appt),
            get_patient_user_id=AsyncMock(return_value=None),
        )
        uc._outbox = MagicMock(create=AsyncMock())

        await uc.execute(
            patient_id=str(appt.patient_id),
            doctor_id=str(appt.doctor_id),
            slot_id=str(slot.id),
        )

        uc._outbox.create.assert_not_called()


# ---------- GetAppointmentUseCase ----------


class TestGetAppointmentUseCase:
    @pytest.mark.asyncio
    async def test_returns_appointment(self, session_factory) -> None:
        appt = _appointment()
        uc = GetAppointmentUseCase(session_factory)
        uc._repo = MagicMock(get_by_id=AsyncMock(return_value=appt))

        dto = await uc.execute(appointment_id=str(appt.id))
        assert dto.id == str(appt.id)

    @pytest.mark.asyncio
    async def test_raises_not_found(self, session_factory) -> None:
        uc = GetAppointmentUseCase(session_factory)
        uc._repo = MagicMock(get_by_id=AsyncMock(return_value=None))

        with pytest.raises(NotFoundError):
            await uc.execute(appointment_id=str(uuid.uuid4()))


# ---------- CancelAppointmentUseCase ----------


class TestCancelAppointmentUseCase:
    @pytest.mark.asyncio
    async def test_cancels_created_appointment(
        self, session_factory, session
    ) -> None:
        appt = _appointment(status="created")
        updated = _appointment(status="cancelled_by_patient")
        user_id = uuid.uuid4()

        uc = CancelAppointmentUseCase(session_factory)
        uc._repo = MagicMock(
            get_by_id=AsyncMock(side_effect=[appt, updated]),
            update_status=AsyncMock(),
            mark_slot_free=AsyncMock(),
            get_patient_user_id=AsyncMock(return_value=user_id),
        )
        uc._outbox = MagicMock(create=AsyncMock())

        dto = await uc.execute(appointment_id=str(appt.id), reason="patient")

        uc._repo.update_status.assert_awaited_once()
        uc._repo.mark_slot_free.assert_awaited_once()
        uc._outbox.create.assert_awaited_once()
        assert dto.status == "cancelled_by_patient"

    @pytest.mark.asyncio
    async def test_rejects_invalid_reason(self, session_factory) -> None:
        uc = CancelAppointmentUseCase(session_factory)
        uc._repo = MagicMock()
        uc._outbox = MagicMock()

        with pytest.raises(ValidationFailedError):
            await uc.execute(
                appointment_id=str(uuid.uuid4()), reason="unknown"
            )

    @pytest.mark.asyncio
    async def test_conflict_on_already_cancelled(self, session_factory) -> None:
        appt = _appointment(status="cancelled_by_patient")
        uc = CancelAppointmentUseCase(session_factory)
        uc._repo = MagicMock(
            get_by_id=AsyncMock(return_value=appt),
            update_status=AsyncMock(),
        )
        uc._outbox = MagicMock()

        with pytest.raises(ConflictError):
            await uc.execute(appointment_id=str(appt.id))

        uc._repo.update_status.assert_not_called()

    @pytest.mark.asyncio
    async def test_conflict_on_completed(self, session_factory) -> None:
        appt = _appointment(status="completed")
        uc = CancelAppointmentUseCase(session_factory)
        uc._repo = MagicMock(
            get_by_id=AsyncMock(return_value=appt),
            update_status=AsyncMock(),
        )
        uc._outbox = MagicMock()

        with pytest.raises(ConflictError):
            await uc.execute(appointment_id=str(appt.id))

    @pytest.mark.asyncio
    async def test_raises_not_found(self, session_factory) -> None:
        uc = CancelAppointmentUseCase(session_factory)
        uc._repo = MagicMock(get_by_id=AsyncMock(return_value=None))
        uc._outbox = MagicMock()

        with pytest.raises(NotFoundError):
            await uc.execute(appointment_id=str(uuid.uuid4()))


# ---------- ConfirmAppointmentUseCase ----------


class TestConfirmAppointmentUseCase:
    @pytest.mark.asyncio
    async def test_confirms_created_appointment(
        self, session_factory, session
    ) -> None:
        appt = _appointment(status="created")
        confirmed = _appointment(status="confirmed")
        uc = ConfirmAppointmentUseCase(session_factory)
        uc._repo = MagicMock(
            get_by_id=AsyncMock(return_value=appt),
            update_status=AsyncMock(return_value=confirmed),
        )

        dto = await uc.execute(appointment_id=str(appt.id))

        assert dto.status == "confirmed"
        session.commit.assert_awaited_once()

    @pytest.mark.asyncio
    async def test_conflict_when_not_created(self, session_factory) -> None:
        for bad_status in ("confirmed", "completed", "cancelled_by_patient"):
            appt = _appointment(status=bad_status)
            uc = ConfirmAppointmentUseCase(session_factory)
            uc._repo = MagicMock(
                get_by_id=AsyncMock(return_value=appt),
                update_status=AsyncMock(),
            )

            with pytest.raises(ConflictError):
                await uc.execute(appointment_id=str(appt.id))

            uc._repo.update_status.assert_not_called()

    @pytest.mark.asyncio
    async def test_raises_not_found(self, session_factory) -> None:
        uc = ConfirmAppointmentUseCase(session_factory)
        uc._repo = MagicMock(get_by_id=AsyncMock(return_value=None))

        with pytest.raises(NotFoundError):
            await uc.execute(appointment_id=str(uuid.uuid4()))


# ---------- CompleteAppointmentUseCase ----------


class TestCompleteAppointmentUseCase:
    @pytest.mark.asyncio
    @pytest.mark.parametrize("status", ["created", "confirmed"])
    async def test_completes_valid_statuses(
        self, session_factory, session, status
    ) -> None:
        appt = _appointment(status=status)
        completed = _appointment(status="completed")
        uc = CompleteAppointmentUseCase(session_factory)
        uc._repo = MagicMock(
            get_by_id=AsyncMock(return_value=appt),
            update_status=AsyncMock(return_value=completed),
        )

        dto = await uc.execute(appointment_id=str(appt.id))

        assert dto.status == "completed"
        session.commit.assert_awaited_once()

    @pytest.mark.asyncio
    async def test_conflict_when_already_done(self, session_factory) -> None:
        appt = _appointment(status="completed")
        uc = CompleteAppointmentUseCase(session_factory)
        uc._repo = MagicMock(
            get_by_id=AsyncMock(return_value=appt),
            update_status=AsyncMock(),
        )

        with pytest.raises(ConflictError):
            await uc.execute(appointment_id=str(appt.id))


# ---------- ListPatientAppointmentsUseCase ----------


class TestListPatientAppointmentsUseCase:
    @pytest.mark.asyncio
    async def test_returns_list(self, session_factory) -> None:
        pid = uuid.uuid4()
        appts = [_appointment(patient_id=pid), _appointment(patient_id=pid)]
        uc = ListPatientAppointmentsUseCase(session_factory)
        uc._repo = MagicMock(
            list_by_patient=AsyncMock(return_value=(appts, 2))
        )

        result = await uc.execute(patient_id=str(pid))

        assert result.total == 2
        assert len(result.appointments) == 2

    @pytest.mark.asyncio
    async def test_rejects_invalid_status(self, session_factory) -> None:
        uc = ListPatientAppointmentsUseCase(session_factory)
        uc._repo = MagicMock()

        with pytest.raises(ValidationFailedError):
            await uc.execute(patient_id=str(uuid.uuid4()), status="ghost_status")

    @pytest.mark.asyncio
    async def test_clamps_limit(self, session_factory) -> None:
        uc = ListPatientAppointmentsUseCase(session_factory)
        uc._repo = MagicMock(list_by_patient=AsyncMock(return_value=([], 0)))

        await uc.execute(patient_id=str(uuid.uuid4()), limit=9999, offset=-1)

        call = uc._repo.list_by_patient.call_args.kwargs
        assert call["limit"] == 100
        assert call["offset"] == 0


# ---------- ListDoctorAppointmentsUseCase ----------


class TestListDoctorAppointmentsUseCase:
    @pytest.mark.asyncio
    async def test_returns_list(self, session_factory) -> None:
        did = uuid.uuid4()
        appts = [_appointment(doctor_id=did)]
        uc = ListDoctorAppointmentsUseCase(session_factory)
        uc._repo = MagicMock(
            list_by_doctor=AsyncMock(return_value=(appts, 1))
        )

        result = await uc.execute(doctor_id=str(did))

        assert result.total == 1

    @pytest.mark.asyncio
    async def test_rejects_invalid_status(self, session_factory) -> None:
        uc = ListDoctorAppointmentsUseCase(session_factory)
        uc._repo = MagicMock()

        with pytest.raises(ValidationFailedError):
            await uc.execute(doctor_id=str(uuid.uuid4()), status="bad")
