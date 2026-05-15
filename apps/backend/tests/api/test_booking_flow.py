"""Полный сценарий записи к врачу через HTTP API.

Пациент:
1. Получает список специальностей и врачей (без auth);
2. Просматривает свободные слоты конкретного врача;
3. Бронирует слот (POST /api/appointments с JWT);
4. Видит свою запись в /api/appointments/mine;
5. Отменяет её через /api/appointments/{id}/cancel.

Все вызовы во внутренние сервисы замоканы — проверяется HTTP-слой
api-gateway: маршрутизация, валидация, JWT-роли, формат ответов.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest

from mediqueue.common.errors import AuthorizationError, ConflictError

if TYPE_CHECKING:
    from unittest.mock import AsyncMock

    from httpx import AsyncClient


pytestmark = [pytest.mark.api, pytest.mark.asyncio]


SPECIALTY_ID = "55555555-5555-5555-5555-555555555555"
DOCTOR_ID = "66666666-6666-6666-6666-666666666666"
DOCTOR_USER_ID = "77777777-7777-7777-7777-777777777777"
PATIENT_ID = "88888888-8888-8888-8888-888888888888"
SLOT_ID = "99999999-9999-9999-9999-999999999999"
APPOINTMENT_ID = "aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa"


# ---------- Pre-auth lookups ----------


async def test_list_specialties_anonymous(
    http: AsyncClient, user_client_mock: AsyncMock
) -> None:
    from mediqueue.contracts.grpc_gen import user_pb2

    user_client_mock.list_specialties.return_value = user_pb2.ListSpecialtiesResponse(
        specialties=[
            user_pb2.Specialty(id=SPECIALTY_ID, name="Терапевт", description="ОВП"),
        ]
    )

    resp = await http.get("/api/users/specialties")

    assert resp.status_code == 200
    assert resp.json() == [
        {"id": SPECIALTY_ID, "name": "Терапевт", "description": "ОВП"}
    ]


async def test_list_doctors_filtered_by_specialty(
    http: AsyncClient, user_client_mock: AsyncMock
) -> None:
    from mediqueue.contracts.grpc_gen import user_pb2

    user_client_mock.list_doctors.return_value = user_pb2.ListDoctorsResponse(
        doctors=[
            user_pb2.DoctorProfile(
                id=DOCTOR_ID,
                user_id=DOCTOR_USER_ID,
                specialty_id=SPECIALTY_ID,
                specialty_name="Терапевт",
                bio="",
                created_at="2026-05-15T10:00:00Z",
            )
        ],
        total=1,
    )

    resp = await http.get(f"/api/users/doctors?specialty_id={SPECIALTY_ID}")

    assert resp.status_code == 200
    body = resp.json()
    assert body["total"] == 1
    assert body["items"][0]["id"] == DOCTOR_ID
    user_client_mock.list_doctors.assert_awaited_once_with(
        specialty_id=SPECIALTY_ID, limit=20, offset=0
    )


async def test_list_available_slots(
    http: AsyncClient, schedule_client_mock: AsyncMock
) -> None:
    from mediqueue.contracts.grpc_gen import schedule_pb2

    schedule_client_mock.list_available_slots.return_value = (
        schedule_pb2.ListAvailableSlotsResponse(
            slots=[
                schedule_pb2.TimeSlot(
                    id=SLOT_ID,
                    schedule_id="schedule-1",
                    starts_at="2026-05-16T09:00:00Z",
                    ends_at="2026-05-16T09:30:00Z",
                    is_reserved=False,
                )
            ]
        )
    )

    resp = await http.get(
        f"/api/schedule/doctors/{DOCTOR_ID}/slots"
        "?date_from=2026-05-16&date_to=2026-05-22"
    )

    assert resp.status_code == 200
    slots = resp.json()
    assert len(slots) == 1
    assert slots[0]["id"] == SLOT_ID
    assert slots[0]["is_reserved"] is False
    schedule_client_mock.list_available_slots.assert_awaited_once_with(
        doctor_id=DOCTOR_ID, date_from="2026-05-16", date_to="2026-05-22"
    )


# ---------- Booking ----------


def _appointment(status: str = "created") -> object:
    from mediqueue.contracts.grpc_gen import appointment_pb2

    return appointment_pb2.AppointmentInfo(
        id=APPOINTMENT_ID,
        patient_id=PATIENT_ID,
        doctor_id=DOCTOR_ID,
        slot_id=SLOT_ID,
        service_id="",
        starts_at="2026-05-16T09:00:00Z",
        ends_at="2026-05-16T09:30:00Z",
        status=status,
        notes="первый визит",
        idempotency_key="idem-1",
        created_at="2026-05-15T12:00:00Z",
        updated_at="2026-05-15T12:00:00Z",
    )


def _patient_profile() -> object:
    from mediqueue.contracts.grpc_gen import user_pb2

    return user_pb2.PatientProfile(
        id=PATIENT_ID,
        user_id="11111111-1111-1111-1111-111111111111",
        phone="+79000000000",
        birth_date="1990-01-01",
        created_at="2026-05-15T10:00:00Z",
    )


def _doctor_profile() -> object:
    from mediqueue.contracts.grpc_gen import user_pb2

    return user_pb2.DoctorProfile(
        id=DOCTOR_ID,
        user_id=DOCTOR_USER_ID,
        specialty_id=SPECIALTY_ID,
        specialty_name="Терапевт",
        bio="",
        created_at="2026-05-15T10:00:00Z",
    )


async def test_book_appointment_requires_patient_role(
    http: AsyncClient, admin_token: str
) -> None:
    """Бронирование разрешено только пациентам — не админам/врачам."""
    resp = await http.post(
        "/api/appointments",
        json={
            "slot_id": SLOT_ID,
            "doctor_user_id": DOCTOR_USER_ID,
            "idempotency_key": "x",
        },
        headers={"Authorization": f"Bearer {admin_token}"},
    )
    assert resp.status_code == 403
    assert resp.json()["error"]["code"] == "forbidden"


async def test_book_appointment_without_token_401(http: AsyncClient) -> None:
    resp = await http.post(
        "/api/appointments",
        json={"slot_id": SLOT_ID, "doctor_user_id": DOCTOR_USER_ID},
    )
    assert resp.status_code == 401


async def test_book_appointment_full_flow(
    http: AsyncClient,
    patient_token: str,
    user_client_mock: AsyncMock,
    appointment_client_mock: AsyncMock,
) -> None:
    user_client_mock.get_patient.return_value = _patient_profile()
    user_client_mock.get_doctor.return_value = _doctor_profile()
    appointment_client_mock.book.return_value = _appointment(status="created")

    resp = await http.post(
        "/api/appointments",
        json={
            "slot_id": SLOT_ID,
            "doctor_user_id": DOCTOR_USER_ID,
            "notes": "первый визит",
            "idempotency_key": "idem-1",
        },
        headers={"Authorization": f"Bearer {patient_token}"},
    )

    assert resp.status_code == 201
    body = resp.json()
    assert body["id"] == APPOINTMENT_ID
    assert body["status"] == "created"
    assert body["patient_id"] == PATIENT_ID

    # Резолв пациента по JWT-sub, резолв врача по user_id из body.
    user_client_mock.get_patient.assert_awaited_once_with(
        user_id="11111111-1111-1111-1111-111111111111"
    )
    user_client_mock.get_doctor.assert_awaited_once_with(user_id=DOCTOR_USER_ID)

    # В book() передаются доменные id, не user_id.
    appointment_client_mock.book.assert_awaited_once_with(
        patient_id=PATIENT_ID,
        doctor_id=DOCTOR_ID,
        slot_id=SLOT_ID,
        service_id="",
        notes="первый визит",
        idempotency_key="idem-1",
    )


async def test_book_appointment_slot_taken_returns_409(
    http: AsyncClient,
    patient_token: str,
    user_client_mock: AsyncMock,
    appointment_client_mock: AsyncMock,
) -> None:
    """Если AppointmentService отдал ConflictError (двойное бронирование) — 409."""
    user_client_mock.get_patient.return_value = _patient_profile()
    user_client_mock.get_doctor.return_value = _doctor_profile()
    appointment_client_mock.book.side_effect = ConflictError("Slot already booked")

    resp = await http.post(
        "/api/appointments",
        json={"slot_id": SLOT_ID, "doctor_user_id": DOCTOR_USER_ID},
        headers={"Authorization": f"Bearer {patient_token}"},
    )

    assert resp.status_code == 409
    assert resp.json()["error"]["code"] == "conflict"


# ---------- My appointments + cancel ----------


async def test_list_my_appointments(
    http: AsyncClient,
    patient_token: str,
    user_client_mock: AsyncMock,
    appointment_client_mock: AsyncMock,
) -> None:
    from mediqueue.contracts.grpc_gen import appointment_pb2

    user_client_mock.get_patient.return_value = _patient_profile()
    appointment_client_mock.list_patient.return_value = (
        appointment_pb2.AppointmentListResponse(
            appointments=[_appointment(status="created")], total=1
        )
    )

    resp = await http.get(
        "/api/appointments/mine",
        headers={"Authorization": f"Bearer {patient_token}"},
    )

    assert resp.status_code == 200
    body = resp.json()
    assert body["total"] == 1
    assert body["items"][0]["id"] == APPOINTMENT_ID
    appointment_client_mock.list_patient.assert_awaited_once_with(
        patient_id=PATIENT_ID, status="", limit=20, offset=0
    )


async def test_cancel_appointment_patient_reason(
    http: AsyncClient,
    patient_token: str,
    appointment_client_mock: AsyncMock,
) -> None:
    """Reason должен резолвиться из роли вызывающего: patient → 'patient'."""
    appointment_client_mock.cancel.return_value = _appointment(
        status="cancelled_by_patient"
    )

    resp = await http.post(
        f"/api/appointments/{APPOINTMENT_ID}/cancel",
        headers={"Authorization": f"Bearer {patient_token}"},
    )

    assert resp.status_code == 200
    assert resp.json()["status"] == "cancelled_by_patient"
    appointment_client_mock.cancel.assert_awaited_once_with(
        appointment_id=APPOINTMENT_ID, reason="patient"
    )


async def test_cancel_appointment_admin_reason(
    http: AsyncClient,
    admin_token: str,
    appointment_client_mock: AsyncMock,
) -> None:
    """Не пациент → reason = 'clinic'."""
    appointment_client_mock.cancel.return_value = _appointment(
        status="cancelled_by_clinic"
    )

    resp = await http.post(
        f"/api/appointments/{APPOINTMENT_ID}/cancel",
        headers={"Authorization": f"Bearer {admin_token}"},
    )

    assert resp.status_code == 200
    appointment_client_mock.cancel.assert_awaited_once_with(
        appointment_id=APPOINTMENT_ID, reason="clinic"
    )


# ---------- Admin guard ----------


async def test_admin_endpoint_forbids_patient(
    http: AsyncClient, patient_token: str, admin_client_mock: AsyncMock
) -> None:
    """PATCH /api/admin/specialties требует роль admin."""
    admin_client_mock.update_specialty.side_effect = AuthorizationError(
        "should not be reached"
    )

    resp = await http.patch(
        f"/api/admin/specialties/{SPECIALTY_ID}",
        json={"name": "X"},
        headers={"Authorization": f"Bearer {patient_token}"},
    )

    assert resp.status_code == 403
    admin_client_mock.update_specialty.assert_not_called()
