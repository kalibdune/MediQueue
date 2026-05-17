"""REST-роутер UserService — врачи, специальности, профиль пациента."""

from __future__ import annotations

from typing import Annotated, Any

from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel

from mediqueue.common.errors.exceptions import ConflictError
from mediqueue.common.grpc_clients.deps import (
    get_current_user,
    get_user_client,
    require_patient,
)
from mediqueue.common.grpc_clients.users import UserClient
from mediqueue.common.security.jwt import JWTPayload

router = APIRouter(tags=["users"])


# ---------- Schemas ----------


class CreatePatientRequest(BaseModel):
    phone: str = ""
    birth_date: str = ""  # "YYYY-MM-DD"


class UpdatePatientRequest(BaseModel):
    phone: str = ""
    birth_date: str = ""  # "YYYY-MM-DD"


# ---------- Specialties ----------


@router.get("/specialties")
async def list_specialties(
    client: Annotated[UserClient, Depends(get_user_client)],
) -> Any:
    resp = await client.list_specialties()
    return [{"id": s.id, "name": s.name, "description": s.description} for s in resp.specialties]


# ---------- Doctors ----------


@router.get("/doctors")
async def list_doctors(
    client: Annotated[UserClient, Depends(get_user_client)],
    specialty_id: str = Query(default=""),
    limit: int = Query(default=20, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
) -> Any:
    resp = await client.list_doctors(specialty_id=specialty_id, limit=limit, offset=offset)
    return {
        "total": resp.total,
        "items": [
            {
                "id": d.id,
                "user_id": d.user_id,
                "specialty_id": d.specialty_id,
                "specialty_name": d.specialty_name,
                "bio": d.bio,
                "created_at": d.created_at,
            }
            for d in resp.doctors
        ],
    }


@router.get("/doctors/{user_id}")
async def get_doctor(
    user_id: str,
    client: Annotated[UserClient, Depends(get_user_client)],
) -> Any:
    d = await client.get_doctor(user_id=user_id)
    return {
        "id": d.id,
        "user_id": d.user_id,
        "specialty_id": d.specialty_id,
        "specialty_name": d.specialty_name,
        "bio": d.bio,
        "created_at": d.created_at,
    }


# ---------- Patient profile (требует auth) ----------


@router.post("/me/patient", status_code=201)
async def create_my_patient_profile(
    body: CreatePatientRequest,
    payload: Annotated[JWTPayload, Depends(require_patient)],
    client: Annotated[UserClient, Depends(get_user_client)],
) -> Any:
    try:
        p = await client.create_patient(
            user_id=payload.sub, phone=body.phone, birth_date=body.birth_date
        )
    except ConflictError:
        # Профиль уже существует — возвращаем его (идемпотентность)
        p = await client.get_patient(user_id=payload.sub)
    return {
        "id": p.id,
        "user_id": p.user_id,
        "phone": p.phone,
        "birth_date": p.birth_date,
        "created_at": p.created_at,
    }


@router.get("/me/patient")
async def get_my_patient_profile(
    payload: Annotated[JWTPayload, Depends(require_patient)],
    client: Annotated[UserClient, Depends(get_user_client)],
) -> Any:
    p = await client.get_patient(user_id=payload.sub)
    return {
        "id": p.id,
        "user_id": p.user_id,
        "phone": p.phone,
        "birth_date": p.birth_date,
        "created_at": p.created_at,
    }


@router.patch("/me/patient")
async def update_my_patient_profile(
    body: UpdatePatientRequest,
    payload: Annotated[JWTPayload, Depends(require_patient)],
    client: Annotated[UserClient, Depends(get_user_client)],
) -> Any:
    p = await client.update_patient(
        user_id=payload.sub, phone=body.phone, birth_date=body.birth_date
    )
    return {
        "id": p.id,
        "user_id": p.user_id,
        "phone": p.phone,
        "birth_date": p.birth_date,
        "created_at": p.created_at,
    }
