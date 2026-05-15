"""Unit-тесты admin use cases: specialty/cabinet/service/user admin ops."""

from __future__ import annotations

import uuid
from datetime import datetime, timezone
from unittest.mock import AsyncMock, MagicMock

import pytest
from sqlalchemy.exc import IntegrityError

from mediqueue.common.errors import ConflictError, NotFoundError, ValidationFailedError
from mediqueue.modules.admin.application.use_cases import (
    ChangeUserRoleUseCase,
    DeleteCabinetUseCase,
    DeleteMedicalServiceUseCase,
    DeleteSpecialtyUseCase,
    ListUsersUseCase,
    SetUserActiveUseCase,
    UpdateCabinetUseCase,
    UpdateMedicalServiceUseCase,
    UpdateSpecialtyUseCase,
)

pytestmark = pytest.mark.unit


def _specialty(name: str = "Cardiology") -> MagicMock:
    s = MagicMock()
    s.id = uuid.uuid4()
    s.name = name
    s.description = ""
    return s


def _cabinet(number: str = "101", floor: int = 1) -> MagicMock:
    c = MagicMock()
    c.id = uuid.uuid4()
    c.number = number
    c.floor = floor
    c.description = ""
    return c


def _service(name: str = "ECG") -> MagicMock:
    s = MagicMock()
    s.id = uuid.uuid4()
    s.name = name
    s.duration_minutes = 30
    s.price_cents = 0
    s.description = ""
    return s


def _user(role: str = "patient", is_active: bool = True) -> MagicMock:
    u = MagicMock()
    u.id = uuid.uuid4()
    u.email = "user@example.com"
    u.full_name = "Test User"
    u.role = role
    u.is_active = is_active
    u.created_at = datetime.now(timezone.utc)
    return u


# ---------- UpdateSpecialtyUseCase ----------


class TestUpdateSpecialtyUseCase:
    @pytest.mark.asyncio
    async def test_updates_name(self, session_factory, session) -> None:
        spec = _specialty("Old")
        updated = _specialty("New")
        uc = UpdateSpecialtyUseCase(session_factory)
        uc._repo = MagicMock(
            get_by_id=AsyncMock(return_value=spec),
            get_by_name=AsyncMock(return_value=None),
            update_fields=AsyncMock(return_value=updated),
        )

        dto = await uc.execute(specialty_id=str(spec.id), name="New")

        assert dto.name == "New"
        session.commit.assert_awaited_once()

    @pytest.mark.asyncio
    async def test_raises_not_found(self, session_factory) -> None:
        uc = UpdateSpecialtyUseCase(session_factory)
        uc._repo = MagicMock(get_by_id=AsyncMock(return_value=None))

        with pytest.raises(NotFoundError):
            await uc.execute(specialty_id=str(uuid.uuid4()), name="X")

    @pytest.mark.asyncio
    async def test_conflict_on_name_clash(self, session_factory) -> None:
        spec = _specialty("A")
        clash = _specialty("B")
        uc = UpdateSpecialtyUseCase(session_factory)
        uc._repo = MagicMock(
            get_by_id=AsyncMock(return_value=spec),
            get_by_name=AsyncMock(return_value=clash),
            update_fields=AsyncMock(),
        )

        with pytest.raises(ConflictError):
            await uc.execute(specialty_id=str(spec.id), name="B")

        uc._repo.update_fields.assert_not_called()


# ---------- DeleteSpecialtyUseCase ----------


class TestDeleteSpecialtyUseCase:
    @pytest.mark.asyncio
    async def test_deletes_specialty(self, session_factory, session) -> None:
        spec = _specialty()
        uc = DeleteSpecialtyUseCase(session_factory)
        uc._repo = MagicMock(
            get_by_id=AsyncMock(return_value=spec),
            delete=AsyncMock(),
        )

        await uc.execute(specialty_id=str(spec.id))

        uc._repo.delete.assert_awaited_once()
        session.commit.assert_awaited_once()

    @pytest.mark.asyncio
    async def test_raises_not_found(self, session_factory) -> None:
        uc = DeleteSpecialtyUseCase(session_factory)
        uc._repo = MagicMock(get_by_id=AsyncMock(return_value=None))

        with pytest.raises(NotFoundError):
            await uc.execute(specialty_id=str(uuid.uuid4()))

    @pytest.mark.asyncio
    async def test_conflict_on_fk_violation(self, session_factory, session) -> None:
        spec = _specialty()
        uc = DeleteSpecialtyUseCase(session_factory)
        uc._repo = MagicMock(
            get_by_id=AsyncMock(return_value=spec),
            delete=AsyncMock(side_effect=IntegrityError(None, None, None)),
        )

        with pytest.raises(ConflictError):
            await uc.execute(specialty_id=str(spec.id))

        session.rollback.assert_awaited_once()


# ---------- UpdateCabinetUseCase ----------


class TestUpdateCabinetUseCase:
    @pytest.mark.asyncio
    async def test_updates_number(self, session_factory, session) -> None:
        cab = _cabinet("101")
        updated = _cabinet("102")
        uc = UpdateCabinetUseCase(session_factory)
        uc._repo = MagicMock(
            get_by_id=AsyncMock(return_value=cab),
            get_by_number=AsyncMock(return_value=None),
            update_fields=AsyncMock(return_value=updated),
        )

        dto = await uc.execute(cabinet_id=str(cab.id), number="102")

        assert dto.number == "102"
        session.commit.assert_awaited_once()

    @pytest.mark.asyncio
    async def test_raises_not_found(self, session_factory) -> None:
        uc = UpdateCabinetUseCase(session_factory)
        uc._repo = MagicMock(get_by_id=AsyncMock(return_value=None))

        with pytest.raises(NotFoundError):
            await uc.execute(cabinet_id=str(uuid.uuid4()), number="999")

    @pytest.mark.asyncio
    async def test_conflict_on_number_clash(self, session_factory) -> None:
        cab = _cabinet("101")
        clash = _cabinet("102")
        uc = UpdateCabinetUseCase(session_factory)
        uc._repo = MagicMock(
            get_by_id=AsyncMock(return_value=cab),
            get_by_number=AsyncMock(return_value=clash),
            update_fields=AsyncMock(),
        )

        with pytest.raises(ConflictError):
            await uc.execute(cabinet_id=str(cab.id), number="102")

        uc._repo.update_fields.assert_not_called()


# ---------- DeleteCabinetUseCase ----------


class TestDeleteCabinetUseCase:
    @pytest.mark.asyncio
    async def test_deletes_cabinet(self, session_factory, session) -> None:
        cab = _cabinet()
        uc = DeleteCabinetUseCase(session_factory)
        uc._repo = MagicMock(
            get_by_id=AsyncMock(return_value=cab),
            delete=AsyncMock(),
        )

        await uc.execute(cabinet_id=str(cab.id))

        uc._repo.delete.assert_awaited_once()
        session.commit.assert_awaited_once()

    @pytest.mark.asyncio
    async def test_raises_not_found(self, session_factory) -> None:
        uc = DeleteCabinetUseCase(session_factory)
        uc._repo = MagicMock(get_by_id=AsyncMock(return_value=None))

        with pytest.raises(NotFoundError):
            await uc.execute(cabinet_id=str(uuid.uuid4()))


# ---------- UpdateMedicalServiceUseCase ----------


class TestUpdateMedicalServiceUseCase:
    @pytest.mark.asyncio
    async def test_updates_fields(self, session_factory, session) -> None:
        svc = _service("Old")
        updated = _service("New")
        updated.duration_minutes = 45
        uc = UpdateMedicalServiceUseCase(session_factory)
        uc._repo = MagicMock(
            get_by_id=AsyncMock(return_value=svc),
            get_by_name=AsyncMock(return_value=None),
            update_fields=AsyncMock(return_value=updated),
        )

        dto = await uc.execute(
            service_id=str(svc.id), name="New", duration_minutes=45
        )

        assert dto.name == "New"
        assert dto.duration_minutes == 45
        session.commit.assert_awaited_once()

    @pytest.mark.asyncio
    async def test_rejects_non_positive_duration(self, session_factory) -> None:
        svc = _service()
        uc = UpdateMedicalServiceUseCase(session_factory)
        uc._repo = MagicMock(get_by_id=AsyncMock(return_value=svc))

        with pytest.raises(ValidationFailedError):
            await uc.execute(service_id=str(svc.id), duration_minutes=0)

    @pytest.mark.asyncio
    async def test_rejects_negative_price(self, session_factory) -> None:
        svc = _service()
        uc = UpdateMedicalServiceUseCase(session_factory)
        uc._repo = MagicMock(get_by_id=AsyncMock(return_value=svc))

        with pytest.raises(ValidationFailedError):
            await uc.execute(service_id=str(svc.id), price_cents=-1)

    @pytest.mark.asyncio
    async def test_raises_not_found(self, session_factory) -> None:
        uc = UpdateMedicalServiceUseCase(session_factory)
        uc._repo = MagicMock(get_by_id=AsyncMock(return_value=None))

        with pytest.raises(NotFoundError):
            await uc.execute(service_id=str(uuid.uuid4()), name="X")


# ---------- DeleteMedicalServiceUseCase ----------


class TestDeleteMedicalServiceUseCase:
    @pytest.mark.asyncio
    async def test_deletes_service(self, session_factory, session) -> None:
        svc = _service()
        uc = DeleteMedicalServiceUseCase(session_factory)
        uc._repo = MagicMock(
            get_by_id=AsyncMock(return_value=svc),
            delete=AsyncMock(),
        )

        await uc.execute(service_id=str(svc.id))

        uc._repo.delete.assert_awaited_once()
        session.commit.assert_awaited_once()

    @pytest.mark.asyncio
    async def test_raises_not_found(self, session_factory) -> None:
        uc = DeleteMedicalServiceUseCase(session_factory)
        uc._repo = MagicMock(get_by_id=AsyncMock(return_value=None))

        with pytest.raises(NotFoundError):
            await uc.execute(service_id=str(uuid.uuid4()))


# ---------- ListUsersUseCase ----------


class TestListUsersUseCase:
    @pytest.mark.asyncio
    async def test_returns_users(self, session_factory) -> None:
        users = [_user("patient"), _user("doctor")]
        uc = ListUsersUseCase(session_factory)
        uc._repo = MagicMock(list_users=AsyncMock(return_value=(users, 2)))

        result = await uc.execute()
        assert result.total == 2
        assert len(result.users) == 2

    @pytest.mark.asyncio
    async def test_rejects_unknown_role(self, session_factory) -> None:
        uc = ListUsersUseCase(session_factory)
        uc._repo = MagicMock()

        with pytest.raises(ValidationFailedError):
            await uc.execute(role="overlord")

    @pytest.mark.asyncio
    async def test_clamps_limit(self, session_factory) -> None:
        uc = ListUsersUseCase(session_factory)
        uc._repo = MagicMock(list_users=AsyncMock(return_value=([], 0)))

        await uc.execute(limit=500, offset=-3)

        call = uc._repo.list_users.call_args.kwargs
        assert call["limit"] == 100
        assert call["offset"] == 0


# ---------- SetUserActiveUseCase ----------


class TestSetUserActiveUseCase:
    @pytest.mark.asyncio
    async def test_deactivates_user(self, session_factory, session) -> None:
        user = _user(is_active=True)
        updated = _user(is_active=False)
        uc = SetUserActiveUseCase(session_factory)
        uc._repo = MagicMock(
            get_by_id=AsyncMock(return_value=user),
            set_active=AsyncMock(return_value=updated),
        )

        dto = await uc.execute(user_id=str(user.id), is_active=False)

        assert dto.is_active is False
        session.commit.assert_awaited_once()

    @pytest.mark.asyncio
    async def test_noop_when_state_unchanged(self, session_factory, session) -> None:
        user = _user(is_active=True)
        uc = SetUserActiveUseCase(session_factory)
        uc._repo = MagicMock(
            get_by_id=AsyncMock(return_value=user),
            set_active=AsyncMock(),
        )

        dto = await uc.execute(user_id=str(user.id), is_active=True)

        assert dto.is_active is True
        uc._repo.set_active.assert_not_called()
        session.commit.assert_not_called()

    @pytest.mark.asyncio
    async def test_raises_not_found(self, session_factory) -> None:
        uc = SetUserActiveUseCase(session_factory)
        uc._repo = MagicMock(get_by_id=AsyncMock(return_value=None))

        with pytest.raises(NotFoundError):
            await uc.execute(user_id=str(uuid.uuid4()), is_active=False)


# ---------- ChangeUserRoleUseCase ----------


class TestChangeUserRoleUseCase:
    @pytest.mark.asyncio
    async def test_changes_role(self, session_factory, session) -> None:
        user = _user(role="patient")
        updated = _user(role="doctor")
        uc = ChangeUserRoleUseCase(session_factory)
        uc._repo = MagicMock(
            get_by_id=AsyncMock(return_value=user),
            set_role=AsyncMock(return_value=updated),
        )

        dto = await uc.execute(user_id=str(user.id), role="doctor")

        assert dto.role == "doctor"
        session.commit.assert_awaited_once()

    @pytest.mark.asyncio
    async def test_noop_when_role_unchanged(self, session_factory, session) -> None:
        user = _user(role="doctor")
        uc = ChangeUserRoleUseCase(session_factory)
        uc._repo = MagicMock(
            get_by_id=AsyncMock(return_value=user),
            set_role=AsyncMock(),
        )

        dto = await uc.execute(user_id=str(user.id), role="doctor")

        assert dto.role == "doctor"
        uc._repo.set_role.assert_not_called()
        session.commit.assert_not_called()

    @pytest.mark.asyncio
    async def test_rejects_unknown_role(self, session_factory) -> None:
        uc = ChangeUserRoleUseCase(session_factory)
        uc._repo = MagicMock(get_by_id=AsyncMock())

        with pytest.raises(ValidationFailedError):
            await uc.execute(user_id=str(uuid.uuid4()), role="superadmin")

        uc._repo.get_by_id.assert_not_called()

    @pytest.mark.asyncio
    async def test_raises_not_found(self, session_factory) -> None:
        uc = ChangeUserRoleUseCase(session_factory)
        uc._repo = MagicMock(get_by_id=AsyncMock(return_value=None))

        with pytest.raises(NotFoundError):
            await uc.execute(user_id=str(uuid.uuid4()), role="doctor")
