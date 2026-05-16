"""Репозиторий схемы auth: пользователи и refresh-сессии."""

from __future__ import annotations

import uuid
from datetime import datetime, timezone
from typing import TYPE_CHECKING

from sqlalchemy import select, update

from mediqueue.modules.auth.infrastructure.models import AuthUser, RefreshSession

if TYPE_CHECKING:
    from sqlalchemy.ext.asyncio import AsyncSession


class UserRepository:
    async def create_user(
        self,
        session: AsyncSession,
        *,
        email: str,
        password_hash: str,
        role: str,
        first_name: str,
        last_name: str,
    ) -> AuthUser:
        user = AuthUser(
            email=email,
            password_hash=password_hash,
            role=role,
            first_name=first_name,
            last_name=last_name,
        )
        session.add(user)
        await session.flush()
        await session.refresh(user)
        return user

    async def get_by_email(self, session: AsyncSession, email: str) -> AuthUser | None:
        result = await session.execute(select(AuthUser).where(AuthUser.email == email))
        return result.scalar_one_or_none()

    async def get_by_id(self, session: AsyncSession, user_id: uuid.UUID) -> AuthUser | None:
        result = await session.execute(select(AuthUser).where(AuthUser.id == user_id))
        return result.scalar_one_or_none()


class RefreshSessionRepository:
    async def create(
        self,
        session: AsyncSession,
        *,
        user_id: uuid.UUID,
        token_hash: str,
        expires_at: datetime,
        user_agent: str | None = None,
        ip: str | None = None,
    ) -> RefreshSession:
        refresh_session = RefreshSession(
            user_id=user_id,
            token_hash=token_hash,
            expires_at=expires_at,
            user_agent=user_agent,
            ip=ip,
        )
        session.add(refresh_session)
        await session.flush()
        await session.refresh(refresh_session)
        return refresh_session

    async def get_active_by_token_hash(
        self, session: AsyncSession, token_hash: str
    ) -> RefreshSession | None:
        result = await session.execute(
            select(RefreshSession).where(
                RefreshSession.token_hash == token_hash,
                RefreshSession.revoked_at.is_(None),
            )
        )
        return result.scalar_one_or_none()

    async def revoke(self, session: AsyncSession, session_id: uuid.UUID) -> None:
        await session.execute(
            update(RefreshSession)
            .where(RefreshSession.id == session_id)
            .values(revoked_at=datetime.now(timezone.utc))
        )
