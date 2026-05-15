"""Unit-тесты auth use cases.

Репозитории заменяются на AsyncMock; JWT и argon2 хеширование — настоящие
(они чистые и быстрые). Этого достаточно для проверки бизнес-логики
регистрации, логина, refresh-rotation и logout.
"""

from __future__ import annotations

import uuid
from datetime import datetime, timedelta, timezone
from unittest.mock import AsyncMock, MagicMock

import pytest

from mediqueue.common.errors import (
    AuthenticationError,
    ConflictError,
    NotFoundError,
    ValidationFailedError,
)
from mediqueue.common.security.jwt import encode_refresh_token
from mediqueue.common.security.passwords import hash_password
from mediqueue.modules.auth.application.use_cases import (
    GetMeUseCase,
    LoginUseCase,
    LogoutUseCase,
    RefreshTokensUseCase,
    RegisterUseCase,
    ValidateTokenUseCase,
)

pytestmark = pytest.mark.unit


def _fake_user(
    *,
    user_id: uuid.UUID | None = None,
    email: str = "u@example.com",
    password: str = "secret-password",
    role: str = "patient",
    full_name: str = "John Doe",
    is_active: bool = True,
) -> MagicMock:
    user = MagicMock(name="AuthUser")
    user.id = user_id or uuid.uuid4()
    user.email = email
    user.password_hash = hash_password(password)
    user.role = role
    user.full_name = full_name
    user.is_active = is_active
    return user


# ---------- RegisterUseCase ----------


class TestRegisterUseCase:
    @pytest.mark.asyncio
    async def test_creates_user_and_issues_tokens(
        self, session_factory, session, fake_settings
    ) -> None:
        uc = RegisterUseCase(session_factory, fake_settings)
        created = _fake_user(email="new@example.com")
        uc._users = MagicMock(
            get_by_email=AsyncMock(return_value=None),
            create_user=AsyncMock(return_value=created),
        )
        uc._sessions = MagicMock(create=AsyncMock())

        result = await uc.execute(
            email="new@example.com",
            password="hunter22-strong",
            full_name="New Person",
        )

        assert result.user.email == "new@example.com"
        assert result.user.id == str(created.id)
        assert result.tokens.access_token
        assert result.tokens.refresh_token
        assert result.tokens.access_token != result.tokens.refresh_token
        uc._users.create_user.assert_awaited_once()
        uc._sessions.create.assert_awaited_once()
        session.commit.assert_awaited_once()

    @pytest.mark.asyncio
    async def test_rejects_unknown_role(self, session_factory, fake_settings) -> None:
        uc = RegisterUseCase(session_factory, fake_settings)
        uc._users = MagicMock(get_by_email=AsyncMock())

        with pytest.raises(ValidationFailedError):
            await uc.execute(
                email="x@example.com",
                password="hunter22-strong",
                full_name="X",
                role="superuser",
            )
        uc._users.get_by_email.assert_not_called()

    @pytest.mark.asyncio
    async def test_conflict_when_email_taken(
        self, session_factory, fake_settings
    ) -> None:
        uc = RegisterUseCase(session_factory, fake_settings)
        uc._users = MagicMock(
            get_by_email=AsyncMock(return_value=_fake_user()),
            create_user=AsyncMock(),
        )
        uc._sessions = MagicMock(create=AsyncMock())

        with pytest.raises(ConflictError):
            await uc.execute(
                email="dup@example.com",
                password="hunter22-strong",
                full_name="Dup",
            )
        uc._users.create_user.assert_not_awaited()


# ---------- LoginUseCase ----------


class TestLoginUseCase:
    @pytest.mark.asyncio
    async def test_logs_in_with_correct_credentials(
        self, session_factory, session, fake_settings
    ) -> None:
        uc = LoginUseCase(session_factory, fake_settings)
        user = _fake_user(password="correct-pw-1234")
        uc._users = MagicMock(get_by_email=AsyncMock(return_value=user))
        uc._sessions = MagicMock(create=AsyncMock())

        result = await uc.execute(
            email=user.email,
            password="correct-pw-1234",
            user_agent="pytest",
            ip="127.0.0.1",
        )

        assert result.user.id == str(user.id)
        assert result.tokens.refresh_token
        session.commit.assert_awaited_once()

    @pytest.mark.asyncio
    async def test_rejects_wrong_password(
        self, session_factory, fake_settings
    ) -> None:
        uc = LoginUseCase(session_factory, fake_settings)
        user = _fake_user(password="real-password-1234")
        uc._users = MagicMock(get_by_email=AsyncMock(return_value=user))
        uc._sessions = MagicMock(create=AsyncMock())

        with pytest.raises(AuthenticationError):
            await uc.execute(email=user.email, password="not-the-password")

    @pytest.mark.asyncio
    async def test_rejects_unknown_email(
        self, session_factory, fake_settings
    ) -> None:
        uc = LoginUseCase(session_factory, fake_settings)
        uc._users = MagicMock(get_by_email=AsyncMock(return_value=None))
        uc._sessions = MagicMock(create=AsyncMock())

        with pytest.raises(AuthenticationError):
            await uc.execute(email="ghost@example.com", password="whatever")

    @pytest.mark.asyncio
    async def test_rejects_disabled_user(
        self, session_factory, fake_settings
    ) -> None:
        uc = LoginUseCase(session_factory, fake_settings)
        user = _fake_user(password="pw-1234", is_active=False)
        uc._users = MagicMock(get_by_email=AsyncMock(return_value=user))
        uc._sessions = MagicMock(create=AsyncMock())

        with pytest.raises(AuthenticationError):
            await uc.execute(email=user.email, password="pw-1234")


# ---------- RefreshTokensUseCase ----------


def _make_refresh_token(fake_settings, user_id: uuid.UUID, role: str = "patient") -> str:
    token, _, _ = encode_refresh_token(
        settings=fake_settings, user_id=str(user_id), role=role
    )
    return token


class TestRefreshTokensUseCase:
    @pytest.mark.asyncio
    async def test_rotates_tokens_and_revokes_old(
        self, session_factory, session, fake_settings
    ) -> None:
        user = _fake_user()
        token = _make_refresh_token(fake_settings, user.id)
        stored = MagicMock(name="RefreshSession")
        stored.id = uuid.uuid4()
        stored.expires_at = datetime.now(timezone.utc) + timedelta(days=7)

        uc = RefreshTokensUseCase(session_factory, fake_settings)
        uc._sessions = MagicMock(
            get_active_by_token_hash=AsyncMock(return_value=stored),
            revoke=AsyncMock(),
            create=AsyncMock(),
        )
        uc._users = MagicMock(get_by_id=AsyncMock(return_value=user))

        result = await uc.execute(refresh_token=token)

        uc._sessions.revoke.assert_awaited_once_with(session, stored.id)
        uc._sessions.create.assert_awaited_once()
        assert result.tokens.refresh_token != token
        session.commit.assert_awaited_once()

    @pytest.mark.asyncio
    async def test_rejects_unknown_session(
        self, session_factory, fake_settings
    ) -> None:
        token = _make_refresh_token(fake_settings, uuid.uuid4())
        uc = RefreshTokensUseCase(session_factory, fake_settings)
        uc._sessions = MagicMock(
            get_active_by_token_hash=AsyncMock(return_value=None),
            revoke=AsyncMock(),
        )
        uc._users = MagicMock()

        with pytest.raises(AuthenticationError):
            await uc.execute(refresh_token=token)
        uc._sessions.revoke.assert_not_called()

    @pytest.mark.asyncio
    async def test_rejects_expired_session(
        self, session_factory, fake_settings
    ) -> None:
        user = _fake_user()
        token = _make_refresh_token(fake_settings, user.id)
        stored = MagicMock(expires_at=datetime.now(timezone.utc) - timedelta(seconds=1))

        uc = RefreshTokensUseCase(session_factory, fake_settings)
        uc._sessions = MagicMock(
            get_active_by_token_hash=AsyncMock(return_value=stored),
            revoke=AsyncMock(),
        )
        uc._users = MagicMock(get_by_id=AsyncMock(return_value=user))

        with pytest.raises(AuthenticationError):
            await uc.execute(refresh_token=token)

    @pytest.mark.asyncio
    async def test_rejects_disabled_user(
        self, session_factory, fake_settings
    ) -> None:
        user = _fake_user(is_active=False)
        token = _make_refresh_token(fake_settings, user.id)
        stored = MagicMock(expires_at=datetime.now(timezone.utc) + timedelta(days=1))

        uc = RefreshTokensUseCase(session_factory, fake_settings)
        uc._sessions = MagicMock(
            get_active_by_token_hash=AsyncMock(return_value=stored),
            revoke=AsyncMock(),
        )
        uc._users = MagicMock(get_by_id=AsyncMock(return_value=user))

        with pytest.raises(AuthenticationError):
            await uc.execute(refresh_token=token)

    @pytest.mark.asyncio
    async def test_rejects_malformed_token(
        self, session_factory, fake_settings
    ) -> None:
        uc = RefreshTokensUseCase(session_factory, fake_settings)
        uc._sessions = MagicMock(get_active_by_token_hash=AsyncMock())
        uc._users = MagicMock(get_by_id=AsyncMock())

        with pytest.raises(AuthenticationError):
            await uc.execute(refresh_token="not.a.real.token")


# ---------- LogoutUseCase ----------


class TestLogoutUseCase:
    @pytest.mark.asyncio
    async def test_revokes_active_session(
        self, session_factory, session
    ) -> None:
        stored = MagicMock()
        stored.id = uuid.uuid4()
        uc = LogoutUseCase(session_factory)
        uc._sessions = MagicMock(
            get_active_by_token_hash=AsyncMock(return_value=stored),
            revoke=AsyncMock(),
        )

        await uc.execute(refresh_token="any-token-value")

        uc._sessions.revoke.assert_awaited_once_with(session, stored.id)
        session.commit.assert_awaited_once()

    @pytest.mark.asyncio
    async def test_is_idempotent_when_session_missing(
        self, session_factory, session
    ) -> None:
        uc = LogoutUseCase(session_factory)
        uc._sessions = MagicMock(
            get_active_by_token_hash=AsyncMock(return_value=None),
            revoke=AsyncMock(),
        )

        await uc.execute(refresh_token="any-token-value")

        uc._sessions.revoke.assert_not_called()
        session.commit.assert_not_called()


# ---------- ValidateTokenUseCase ----------


class TestValidateTokenUseCase:
    def test_returns_payload_for_valid_token(self, fake_settings) -> None:
        from mediqueue.common.security.jwt import encode_access_token

        user_id = str(uuid.uuid4())
        token, _, _ = encode_access_token(
            settings=fake_settings, user_id=user_id, role="doctor"
        )
        uc = ValidateTokenUseCase(fake_settings)
        info = uc.execute(access_token=token)
        assert info.user_id == user_id
        assert info.role == "doctor"
        assert info.exp > 0

    def test_rejects_invalid_token(self, fake_settings) -> None:
        uc = ValidateTokenUseCase(fake_settings)
        with pytest.raises(AuthenticationError):
            uc.execute(access_token="garbage")

    def test_rejects_refresh_token_passed_as_access(self, fake_settings) -> None:
        token = _make_refresh_token(fake_settings, uuid.uuid4())
        uc = ValidateTokenUseCase(fake_settings)
        with pytest.raises(AuthenticationError):
            uc.execute(access_token=token)


# ---------- GetMeUseCase ----------


class TestGetMeUseCase:
    @pytest.mark.asyncio
    async def test_returns_user_dto(self, session_factory) -> None:
        user = _fake_user(email="me@example.com")
        uc = GetMeUseCase(session_factory)
        uc._users = MagicMock(get_by_id=AsyncMock(return_value=user))

        dto = await uc.execute(user_id=str(user.id))
        assert dto.email == "me@example.com"
        assert dto.id == str(user.id)

    @pytest.mark.asyncio
    async def test_raises_when_missing(self, session_factory) -> None:
        uc = GetMeUseCase(session_factory)
        uc._users = MagicMock(get_by_id=AsyncMock(return_value=None))

        with pytest.raises(NotFoundError):
            await uc.execute(user_id=str(uuid.uuid4()))
