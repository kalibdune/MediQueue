"""REST-роутер AppointmentService — запись, отмена, история."""

from __future__ import annotations

from typing import Annotated, Any

from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel

from mediqueue.common.grpc_clients.appointments import AppointmentClient
from mediqueue.common.grpc_clients.deps import (
    get_appointment_client,
    get_current_user,
    get_user_client,
    require_patient,
)
from mediqueue.common.grpc_clients.users import UserClient
from mediqueue.common.security.jwt import JWTPayload

router = APIRouter(tags=["appointments"])


# ---------- Schemas ----------


class BookRequest(BaseModel):
    slot_id: str
    doctor_user_id: str  # user_id врача (для получения doctor_id из UserService)
    service_id: str = ""
    notes: str = ""
    idempotency_key: str = ""


def _fmt(a: Any) -> dict:
    return {
        "id": a.id,
        "patient_id": a.patient_id,
        "doctor_id": a.doctor_id,
        "slot_id": a.slot_id,
        "service_id": a.service_id,
        "starts_at_ts": a.starts_at_ts,
        "ends_at_ts": a.ends_at_ts,
        "status": a.status,
        "notes": a.notes,
        "idempotency_key": a.idempotency_key,
        "created_at": a.created_at,
        "updated_at": a.updated_at,
    }


# ---------- Endpoints ----------


@router.post("", status_code=201)
async def book_appointment(
    body: BookRequest,
    payload: Annotated[JWTPayload, Depends(require_patient)],
    appt_client: Annotated[AppointmentClient, Depends(get_appointment_client)],
    user_client: Annotated[UserClient, Depends(get_user_client)],
) -> Any:
    # Resolve patient_id from user_id via UserService
    patient = await user_client.get_patient(user_id=payload.sub)
    # Resolve doctor_id from doctor user_id via UserService
    doctor = await user_client.get_doctor(user_id=body.doctor_user_id)

    appt = await appt_client.book(
        patient_id=patient.id,
        doctor_id=doctor.id,
        slot_id=body.slot_id,
        service_id=body.service_id,
        notes=body.notes,
        idempotency_key=body.idempotency_key,
    )
    return _fmt(appt)


@router.get("/mine")
async def list_my_appointments(
    payload: Annotated[JWTPayload, Depends(require_patient)],
    appt_client: Annotated[AppointmentClient, Depends(get_appointment_client)],
    user_client: Annotated[UserClient, Depends(get_user_client)],
    status: str = Query(default=""),
    limit: int = Query(default=20, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
) -> Any:
    patient = await user_client.get_patient(user_id=payload.sub)
    resp = await appt_client.list_patient(
        patient_id=patient.id, status=status, limit=limit, offset=offset
    )
    return {"total": resp.total, "items": [_fmt(a) for a in resp.appointments]}


@router.get("/{appointment_id}")
async def get_appointment(
    appointment_id: str,
    _: Annotated[JWTPayload, Depends(get_current_user)],
    appt_client: Annotated[AppointmentClient, Depends(get_appointment_client)],
) -> Any:
    appt = await appt_client.get(appointment_id=appointment_id)
    return _fmt(appt)


@router.post("/{appointment_id}/cancel")
async def cancel_appointment(
    appointment_id: str,
    payload: Annotated[JWTPayload, Depends(get_current_user)],
    appt_client: Annotated[AppointmentClient, Depends(get_appointment_client)],
) -> Any:
    reason = "patient" if payload.role == "patient" else "clinic"
    appt = await appt_client.cancel(appointment_id=appointment_id, reason=reason)
    return _fmt(appt)
