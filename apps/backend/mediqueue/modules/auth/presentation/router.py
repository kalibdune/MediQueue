"""REST-роутер AuthService — Register / Login / Refresh / Logout / Me."""

from __future__ import annotations

from typing import Annotated, Any

from fastapi import APIRouter, Depends, Request
from pydantic import BaseModel, EmailStr, Field

from mediqueue.common.enums import UserRole
from mediqueue.common.grpc_clients.auth import AuthClient
from mediqueue.common.grpc_clients.deps import (
    get_auth_client,
    get_current_user,
)
from mediqueue.common.security.jwt import JWTPayload

router = APIRouter(tags=["auth"])


# ---------- Schemas ----------


class RegisterRequest(BaseModel):
    email: EmailStr
    first_name: str = Field(min_length=1, max_length=128)
    last_name: str = Field(min_length=1, max_length=128)
    password: str = Field(min_length=8, max_length=256)
    role: UserRole = UserRole.PATIENT


class LoginRequest(BaseModel):
    email: EmailStr
    password: str


class RefreshRequest(BaseModel):
    refresh_token: str


class LogoutRequest(BaseModel):
    refresh_token: str


# ---------- Helpers ----------


def _fmt_auth(resp: Any) -> dict:
    return {
        "tokens": {
            "access_token": resp.tokens.access_token,
            "refresh_token": resp.tokens.refresh_token,
            "token_type": resp.tokens.token_type,
            "access_expires_at": resp.tokens.access_expires_at,
            "refresh_expires_at": resp.tokens.refresh_expires_at,
        },
        "user": {
            "id": resp.user.id,
            "email": resp.user.email,
            "first_name": resp.user.first_name,
            "last_name": resp.user.last_name,
            "role": resp.user.role,
            "is_active": resp.user.is_active,
        },
    }


# ---------- Endpoints ----------


@router.post("/register", status_code=201)
async def register(
    body: RegisterRequest,
    client: Annotated[AuthClient, Depends(get_auth_client)],
) -> Any:
    resp = await client.register(
        email=body.email,
        password=body.password,
        first_name=body.first_name,
        last_name=body.last_name,
        role=body.role.value,
    )
    return _fmt_auth(resp)


@router.post("/login")
async def login(
    body: LoginRequest,
    request: Request,
    client: Annotated[AuthClient, Depends(get_auth_client)],
) -> Any:
    ua = request.headers.get("user-agent", "")
    ip = request.client.host if request.client else ""
    resp = await client.login(email=body.email, password=body.password, user_agent=ua, ip=ip)
    return _fmt_auth(resp)


@router.post("/refresh")
async def refresh(
    body: RefreshRequest,
    request: Request,
    client: Annotated[AuthClient, Depends(get_auth_client)],
) -> Any:
    ua = request.headers.get("user-agent", "")
    ip = request.client.host if request.client else ""
    resp = await client.refresh_tokens(refresh_token=body.refresh_token, user_agent=ua, ip=ip)
    return _fmt_auth(resp)


@router.post("/logout", status_code=204, response_model=None)
async def logout(
    body: LogoutRequest,
    client: Annotated[AuthClient, Depends(get_auth_client)],
    _: Annotated[JWTPayload, Depends(get_current_user)],
) -> None:
    await client.logout(refresh_token=body.refresh_token)


@router.get("/me")
async def me(
    payload: Annotated[JWTPayload, Depends(get_current_user)],
    client: Annotated[AuthClient, Depends(get_auth_client)],
) -> Any:
    user = await client.get_me(user_id=payload.sub)
    return {
        "id": user.id,
        "email": user.email,
        "first_name": user.first_name,
        "last_name": user.last_name,
        "role": user.role,
        "is_active": user.is_active,
    }
