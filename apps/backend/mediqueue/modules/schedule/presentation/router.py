"""REST-роутер ScheduleService — расписания и свободные слоты."""

from __future__ import annotations

from datetime import date, timedelta
from typing import Annotated, Any

from fastapi import APIRouter, Depends, Query

from mediqueue.common.grpc_clients.deps import get_schedule_client
from mediqueue.common.grpc_clients.schedule import ScheduleClient

router = APIRouter(tags=["schedule"])


@router.get("/services")
async def list_medical_services(
    client: Annotated[ScheduleClient, Depends(get_schedule_client)],
) -> Any:
    resp = await client.list_medical_services()
    return [
        {
            "id": s.id,
            "name": s.name,
            "duration_minutes": s.duration_minutes,
            "price_cents": s.price_cents,
            "description": s.description,
        }
        for s in resp.services
    ]


@router.get("/doctors/{doctor_id}/slots")
async def list_available_slots(
    doctor_id: str,
    client: Annotated[ScheduleClient, Depends(get_schedule_client)],
    date_from: date = Query(default_factory=date.today),
    date_to: date | None = Query(default=None),
) -> Any:
    df = date_from.isoformat()
    dt = (date_to or date_from + timedelta(days=6)).isoformat()
    resp = await client.list_available_slots(
        doctor_id=doctor_id, date_from=df, date_to=dt
    )
    return [
        {
            "id": s.id,
            "schedule_id": s.schedule_id,
            "starts_at": s.starts_at,
            "ends_at": s.ends_at,
            "is_reserved": s.is_reserved,
        }
        for s in resp.slots
    ]


@router.get("/doctors/{doctor_id}/schedules")
async def list_doctor_schedules(
    doctor_id: str,
    client: Annotated[ScheduleClient, Depends(get_schedule_client)],
    date_from: str = Query(default=""),
    date_to: str = Query(default=""),
    limit: int = Query(default=20, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
) -> Any:
    resp = await client.list_schedules(
        doctor_id=doctor_id,
        date_from=date_from,
        date_to=date_to,
        limit=limit,
        offset=offset,
    )
    return {
        "total": resp.total,
        "items": [
            {
                "id": s.id,
                "doctor_id": s.doctor_id,
                "work_date": s.work_date,
                "starts_at": s.starts_at,
                "ends_at": s.ends_at,
                "cabinet_id": s.cabinet_id,
                "slot_count": s.slot_count,
            }
            for s in resp.schedules
        ],
    }
