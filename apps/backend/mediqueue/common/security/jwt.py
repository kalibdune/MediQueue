"""JWT access/refresh — encode/decode."""

from __future__ import annotations

import time
import uuid
from dataclasses import dataclass
from typing import TYPE_CHECKING, Any, Literal

import jwt
from jwt.exceptions import InvalidTokenError

from mediqueue.common.errors import AuthenticationError

if TYPE_CHECKING:
    from mediqueue.config import Settings


TokenType = Literal["access", "refresh"]


@dataclass(frozen=True, slots=True)
class JWTPayload:
    sub: str  # user_id
    role: str
    token_type: TokenType
    jti: str  # token id
    iat: int
    exp: int
    raw: dict[str, Any]


def _encode(
    *,
    settings: Settings,
    user_id: str,
    role: str,
    token_type: TokenType,
    ttl_seconds: int,
    extra: dict[str, Any] | None = None,
) -> tuple[str, str, int]:
    """Возвращает (jwt_token, jti, exp_unix)."""
    now = int(time.time())
    exp = now + ttl_seconds
    jti = str(uuid.uuid4())
    payload: dict[str, Any] = {
        "sub": user_id,
        "role": role,
        "type": token_type,
        "jti": jti,
        "iat": now,
        "exp": exp,
    }
    if extra:
        payload.update(extra)
    token = jwt.encode(payload, settings.jwt_secret, algorithm=settings.jwt_algorithm)
    return token, jti, exp


def encode_access_token(
    *, settings: Settings, user_id: str, role: str
) -> tuple[str, str, int]:
    return _encode(
        settings=settings,
        user_id=user_id,
        role=role,
        token_type="access",
        ttl_seconds=settings.jwt_access_ttl_seconds,
    )


def encode_refresh_token(
    *, settings: Settings, user_id: str, role: str
) -> tuple[str, str, int]:
    return _encode(
        settings=settings,
        user_id=user_id,
        role=role,
        token_type="refresh",
        ttl_seconds=settings.jwt_refresh_ttl_seconds,
    )


def decode_jwt(token: str, *, settings: Settings, expected_type: TokenType | None = None) -> JWTPayload:
    """Декодировать и проверить подпись и срок действия.

    Если expected_type задан — проверяет, что type совпадает.
    Бросает AuthenticationError при любой ошибке валидации.
    """
    try:
        raw = jwt.decode(
            token,
            settings.jwt_secret,
            algorithms=[settings.jwt_algorithm],
        )
    except InvalidTokenError as e:
        raise AuthenticationError("Invalid or expired token", details={"reason": str(e)}) from e

    if expected_type and raw.get("type") != expected_type:
        raise AuthenticationError("Wrong token type")

    return JWTPayload(
        sub=raw["sub"],
        role=raw["role"],
        token_type=raw["type"],
        jti=raw["jti"],
        iat=raw["iat"],
        exp=raw["exp"],
        raw=raw,
    )
