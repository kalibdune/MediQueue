"""REST-роутер ScheduleService — расписания и свободные слоты.

Все времена на границе REST API — unix-seconds (int64, UTC). Так контракт
не зависит от tz-парсинга на клиенте и от ISO-форматирования на сервере;
клиент сам приводит к нужному виду.
"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Annotated, Any

from fastapi import APIRouter, Depends, Query

from mediqueue.common.grpc_clients.deps import get_schedule_client
from mediqueue.common.grpc_clients.schedule import ScheduleClient

router = APIRouter(tags=["schedule"])


def _today_utc_midnight_ts() -> int:
    now = datetime.now(tz=timezone.utc)
    midnight = datetime(now.year, now.month, now.day, tzinfo=timezone.utc)
    return int(midnight.timestamp())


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
            "currency": s.currency,
            "description": s.description,
        }
        for s in resp.services
    ]


@router.get("/doctors/{doctor_id}/slots")
async def list_available_slots(
    doctor_id: str,
    client: Annotated[ScheduleClient, Depends(get_schedule_client)],
    date_from_ts: int = Query(
        default=0,
        ge=0,
        description="Unix-seconds (UTC). 0 → сегодня 00:00 UTC.",
    ),
    date_to_ts: int = Query(
        default=0,
        ge=0,
        description="Unix-seconds (UTC). 0 → date_from_ts + 7 дней.",
    ),
) -> Any:
    df_ts = date_from_ts or _today_utc_midnight_ts()
    if date_to_ts:
        dt_ts = date_to_ts
    else:
        dt_ts = int(
            (datetime.fromtimestamp(df_ts, tz=timezone.utc) + timedelta(days=7)).timestamp()
        )
    resp = await client.list_available_slots(
        doctor_id=doctor_id, date_from_ts=df_ts, date_to_ts=dt_ts
    )
    return [
        {
            "id": s.id,
            "schedule_id": s.schedule_id,
            "starts_at_ts": s.starts_at_ts,
            "ends_at_ts": s.ends_at_ts,
            "is_reserved": s.is_reserved,
        }
        for s in resp.slots
    ]


@router.get("/doctors/{doctor_id}/schedules")
async def list_doctor_schedules(
    doctor_id: str,
    client: Annotated[ScheduleClient, Depends(get_schedule_client)],
    date_from_ts: int = Query(
        default=0,
        ge=0,
        description="Unix-seconds (UTC). 0 → без нижней границы.",
    ),
    date_to_ts: int = Query(
        default=0,
        ge=0,
        description="Unix-seconds (UTC). 0 → без верхней границы.",
    ),
    limit: int = Query(default=20, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
) -> Any:
    resp = await client.list_schedules(
        doctor_id=doctor_id,
        date_from_ts=date_from_ts,
        date_to_ts=date_to_ts,
        limit=limit,
        offset=offset,
    )
    return {
        "total": resp.total,
        "items": [
            {
                "id": s.id,
                "doctor_id": s.doctor_id,
                "work_date_ts": s.work_date_ts,
                "starts_at_ts": s.starts_at_ts,
                "ends_at_ts": s.ends_at_ts,
                "cabinet_id": s.cabinet_id,
                "slot_count": s.slot_count,
            }
            for s in resp.schedules
        ],
    }
