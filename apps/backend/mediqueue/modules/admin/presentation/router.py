"""REST-роутер AdminService — справочники (update/delete) + управление пользователями.

Все маршруты требуют JWT с ролью `admin` (через `require_admin`).
"""

from __future__ import annotations

from typing import Annotated, Any

from fastapi import APIRouter, Depends, Query, status
from pydantic import BaseModel, Field

from mediqueue.common.enums import Currency, UserRole
from mediqueue.common.grpc_clients.admin import AdminClient
from mediqueue.common.grpc_clients.deps import get_admin_client, require_admin
from mediqueue.common.security.jwt import JWTPayload

router = APIRouter(tags=["admin"])


# ---------- Schemas ----------


class UpdateSpecialtyRequest(BaseModel):
    name: str = ""
    description: str = ""
    clear_description: bool = False


class UpdateCabinetRequest(BaseModel):
    number: str = ""
    floor: int = 0
    clear_floor: bool = False
    description: str = ""
    clear_description: bool = False


class UpdateMedicalServiceRequest(BaseModel):
    name: str = ""
    duration_minutes: int = 0
    # -1 = "не менять", >=0 — установить новую цену в минорных единицах
    price_cents: int = Field(default=-1, ge=-1)
    currency: Currency | None = Field(
        default=None,
        description="Валюта услуги (RUB/USD/EUR). None — не менять.",
    )
    description: str = ""
    clear_description: bool = False


class SetUserActiveRequest(BaseModel):
    is_active: bool


class ChangeUserRoleRequest(BaseModel):
    role: UserRole


# ---------- Specialties ----------


@router.patch("/specialties/{specialty_id}")
async def update_specialty(
    specialty_id: str,
    body: UpdateSpecialtyRequest,
    _: Annotated[JWTPayload, Depends(require_admin)],
    client: Annotated[AdminClient, Depends(get_admin_client)],
) -> Any:
    s = await client.update_specialty(
        id=specialty_id,
        name=body.name,
        description=body.description,
        clear_description=body.clear_description,
    )
    return {"id": s.id, "name": s.name, "description": s.description}


@router.delete(
    "/specialties/{specialty_id}", status_code=status.HTTP_204_NO_CONTENT, response_model=None
)
async def delete_specialty(
    specialty_id: str,
    _: Annotated[JWTPayload, Depends(require_admin)],
    client: Annotated[AdminClient, Depends(get_admin_client)],
) -> None:
    await client.delete_specialty(id=specialty_id)


# ---------- Cabinets ----------


@router.patch("/cabinets/{cabinet_id}")
async def update_cabinet(
    cabinet_id: str,
    body: UpdateCabinetRequest,
    _: Annotated[JWTPayload, Depends(require_admin)],
    client: Annotated[AdminClient, Depends(get_admin_client)],
) -> Any:
    c = await client.update_cabinet(
        id=cabinet_id,
        number=body.number,
        floor=body.floor,
        clear_floor=body.clear_floor,
        description=body.description,
        clear_description=body.clear_description,
    )
    return {
        "id": c.id,
        "number": c.number,
        "floor": c.floor,
        "description": c.description,
    }


@router.delete(
    "/cabinets/{cabinet_id}", status_code=status.HTTP_204_NO_CONTENT, response_model=None
)
async def delete_cabinet(
    cabinet_id: str,
    _: Annotated[JWTPayload, Depends(require_admin)],
    client: Annotated[AdminClient, Depends(get_admin_client)],
) -> None:
    await client.delete_cabinet(id=cabinet_id)


# ---------- Medical services ----------


@router.patch("/services/{service_id}")
async def update_medical_service(
    service_id: str,
    body: UpdateMedicalServiceRequest,
    _: Annotated[JWTPayload, Depends(require_admin)],
    client: Annotated[AdminClient, Depends(get_admin_client)],
) -> Any:
    s = await client.update_medical_service(
        id=service_id,
        name=body.name,
        duration_minutes=body.duration_minutes,
        price_cents=body.price_cents,
        currency=body.currency.value if body.currency else "",
        description=body.description,
        clear_description=body.clear_description,
    )
    return {
        "id": s.id,
        "name": s.name,
        "duration_minutes": s.duration_minutes,
        "price_cents": s.price_cents,
        "currency": s.currency,
        "description": s.description,
    }


@router.delete(
    "/services/{service_id}", status_code=status.HTTP_204_NO_CONTENT, response_model=None
)
async def delete_medical_service(
    service_id: str,
    _: Annotated[JWTPayload, Depends(require_admin)],
    client: Annotated[AdminClient, Depends(get_admin_client)],
) -> None:
    await client.delete_medical_service(id=service_id)


# ---------- Users ----------


@router.get("/users")
async def list_users(
    _: Annotated[JWTPayload, Depends(require_admin)],
    client: Annotated[AdminClient, Depends(get_admin_client)],
    role: UserRole | None = Query(
        default=None,
        description="Фильтр по роли (patient/doctor/admin); None — все.",
    ),
    query: str = Query(default="", alias="q"),
    limit: int = Query(default=20, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
) -> Any:
    resp = await client.list_users(
        role=role.value if role else "", query=query, limit=limit, offset=offset
    )
    return {
        "total": resp.total,
        "items": [
            {
                "id": u.id,
                "email": u.email,
                "first_name": u.first_name,
                "last_name": u.last_name,
                "role": u.role,
                "is_active": u.is_active,
                "created_at": u.created_at,
            }
            for u in resp.users
        ],
    }


@router.patch("/users/{user_id}/active")
async def set_user_active(
    user_id: str,
    body: SetUserActiveRequest,
    _: Annotated[JWTPayload, Depends(require_admin)],
    client: Annotated[AdminClient, Depends(get_admin_client)],
) -> Any:
    u = await client.set_user_active(user_id=user_id, is_active=body.is_active)
    return {
        "id": u.id,
        "email": u.email,
        "first_name": u.first_name,
        "last_name": u.last_name,
        "role": u.role,
        "is_active": u.is_active,
        "created_at": u.created_at,
    }


@router.patch("/users/{user_id}/role")
async def change_user_role(
    user_id: str,
    body: ChangeUserRoleRequest,
    _: Annotated[JWTPayload, Depends(require_admin)],
    client: Annotated[AdminClient, Depends(get_admin_client)],
) -> Any:
    u = await client.change_user_role(user_id=user_id, role=body.role.value)
    return {
        "id": u.id,
        "email": u.email,
        "first_name": u.first_name,
        "last_name": u.last_name,
        "role": u.role,
        "is_active": u.is_active,
        "created_at": u.created_at,
    }
