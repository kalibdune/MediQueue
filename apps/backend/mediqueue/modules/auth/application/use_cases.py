"""Use cases AuthService: регистрация, логин, refresh-rotation, logout, me, validate."""

from __future__ import annotations

import hashlib
import time
import uuid
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import TYPE_CHECKING

from mediqueue.common.errors import (
    AuthenticationError,
    ConflictError,
    NotFoundError,
    ValidationFailedError,
)
from mediqueue.common.security.jwt import (
    decode_jwt,
    encode_access_token,
    encode_refresh_token,
)
from mediqueue.common.security.passwords import hash_password, verify_password
from mediqueue.modules.auth.infrastructure.repository import (
    RefreshSessionRepository,
    UserRepository,
)

if TYPE_CHECKING:
    from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

    from mediqueue.config import Settings
    from mediqueue.modules.auth.infrastructure.models import AuthUser


ALLOWED_ROLES = frozenset({"patient", "doctor", "admin"})


@dataclass(frozen=True, slots=True)
class UserDTO:
    id: str
    email: str
    first_name: str
    last_name: str
    role: str
    is_active: bool


@dataclass(frozen=True, slots=True)
class TokenPairDTO:
    access_token: str
    refresh_token: str
    access_expires_at: int
    refresh_expires_at: int


@dataclass(frozen=True, slots=True)
class AuthResultDTO:
    tokens: TokenPairDTO
    user: UserDTO


@dataclass(frozen=True, slots=True)
class TokenInfoDTO:
    user_id: str
    role: str
    exp: int


def _hash_refresh(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def _to_user_dto(user: AuthUser) -> UserDTO:
    return UserDTO(
        id=str(user.id),
        email=user.email,
        first_name=user.first_name,
        last_name=user.last_name,
        role=user.role,
        is_active=user.is_active,
    )


async def _issue_token_pair(
    session: AsyncSession,
    *,
    settings: Settings,
    user: AuthUser,
    user_agent: str | None,
    ip: str | None,
    refresh_sessions: RefreshSessionRepository,
) -> TokenPairDTO:
    access_token, _, access_exp = encode_access_token(
        settings=settings, user_id=str(user.id), role=user.role
    )
    refresh_token, _, refresh_exp = encode_refresh_token(
        settings=settings, user_id=str(user.id), role=user.role
    )
    await refresh_sessions.create(
        session,
        user_id=user.id,
        token_hash=_hash_refresh(refresh_token),
        expires_at=datetime.fromtimestamp(refresh_exp, tz=timezone.utc),
        user_agent=user_agent,
        ip=ip,
    )
    return TokenPairDTO(
        access_token=access_token,
        refresh_token=refresh_token,
        access_expires_at=access_exp,
        refresh_expires_at=refresh_exp,
    )


class RegisterUseCase:
    def __init__(
        self, session_factory: async_sessionmaker[AsyncSession], settings: Settings
    ) -> None:
        self._session_factory = session_factory
        self._settings = settings
        self._users = UserRepository()
        self._sessions = RefreshSessionRepository()

    async def execute(
        self,
        *,
        email: str,
        password: str,
        first_name: str,
        last_name: str,
        role: str = "patient",
    ) -> AuthResultDTO:
        if role not in ALLOWED_ROLES:
            raise ValidationFailedError(f"Unknown role: {role}")

        async with self._session_factory() as session:
            existing = await self._users.get_by_email(session, email)
            if existing is not None:
                raise ConflictError("Email already registered")

            user = await self._users.create_user(
                session,
                email=email,
                password_hash=hash_password(password),
                role=role,
                first_name=first_name,
                last_name=last_name,
            )
            tokens = await _issue_token_pair(
                session,
                settings=self._settings,
                user=user,
                user_agent=None,
                ip=None,
                refresh_sessions=self._sessions,
            )
            await session.commit()
            return AuthResultDTO(tokens=tokens, user=_to_user_dto(user))


class LoginUseCase:
    def __init__(
        self, session_factory: async_sessionmaker[AsyncSession], settings: Settings
    ) -> None:
        self._session_factory = session_factory
        self._settings = settings
        self._users = UserRepository()
        self._sessions = RefreshSessionRepository()

    async def execute(
        self,
        *,
        email: str,
        password: str,
        user_agent: str | None = None,
        ip: str | None = None,
    ) -> AuthResultDTO:
        async with self._session_factory() as session:
            user = await self._users.get_by_email(session, email)
            if user is None or not verify_password(password, user.password_hash):
                raise AuthenticationError("Invalid email or password")
            if not user.is_active:
                raise AuthenticationError("User is disabled")

            tokens = await _issue_token_pair(
                session,
                settings=self._settings,
                user=user,
                user_agent=user_agent,
                ip=ip,
                refresh_sessions=self._sessions,
            )
            await session.commit()
            return AuthResultDTO(tokens=tokens, user=_to_user_dto(user))


class RefreshTokensUseCase:
    """Rotation strategy: каждый refresh выпускает новую пару и отзывает старую сессию."""

    def __init__(
        self, session_factory: async_sessionmaker[AsyncSession], settings: Settings
    ) -> None:
        self._session_factory = session_factory
        self._settings = settings
        self._users = UserRepository()
        self._sessions = RefreshSessionRepository()

    async def execute(
        self,
        *,
        refresh_token: str,
        user_agent: str | None = None,
        ip: str | None = None,
    ) -> AuthResultDTO:
        payload = decode_jwt(refresh_token, settings=self._settings, expected_type="refresh")
        token_hash = _hash_refresh(refresh_token)

        async with self._session_factory() as session:
            stored = await self._sessions.get_active_by_token_hash(session, token_hash)
            if stored is None:
                raise AuthenticationError("Refresh session not found or revoked")
            if stored.expires_at.timestamp() < time.time():
                raise AuthenticationError("Refresh session expired")

            user = await self._users.get_by_id(session, uuid.UUID(payload.sub))
            if user is None or not user.is_active:
                raise AuthenticationError("User not found or disabled")

            await self._sessions.revoke(session, stored.id)
            tokens = await _issue_token_pair(
                session,
                settings=self._settings,
                user=user,
                user_agent=user_agent,
                ip=ip,
                refresh_sessions=self._sessions,
            )
            await session.commit()
            return AuthResultDTO(tokens=tokens, user=_to_user_dto(user))


class LogoutUseCase:
    def __init__(self, session_factory: async_sessionmaker[AsyncSession]) -> None:
        self._session_factory = session_factory
        self._sessions = RefreshSessionRepository()

    async def execute(self, *, refresh_token: str) -> None:
        token_hash = _hash_refresh(refresh_token)
        async with self._session_factory() as session:
            stored = await self._sessions.get_active_by_token_hash(session, token_hash)
            if stored is not None:
                await self._sessions.revoke(session, stored.id)
                await session.commit()


class ValidateTokenUseCase:
    """Stateless-проверка access-токена. БД не трогаем — это hot path."""

    def __init__(self, settings: Settings) -> None:
        self._settings = settings

    def execute(self, *, access_token: str) -> TokenInfoDTO:
        payload = decode_jwt(access_token, settings=self._settings, expected_type="access")
        return TokenInfoDTO(user_id=payload.sub, role=payload.role, exp=payload.exp)


class GetMeUseCase:
    def __init__(self, session_factory: async_sessionmaker[AsyncSession]) -> None:
        self._session_factory = session_factory
        self._users = UserRepository()

    async def execute(self, *, user_id: str) -> UserDTO:
        async with self._session_factory() as session:
            user = await self._users.get_by_id(session, uuid.UUID(user_id))
            if user is None:
                raise NotFoundError("User not found")
            return _to_user_dto(user)
