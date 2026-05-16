"""gRPC presentation для AuthService.

Транслирует proto-сообщения в use case вызовы и обратно. Все доменные
исключения мапятся в соответствующие gRPC status codes.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Awaitable, Callable, TypeVar

import grpc

from mediqueue.common.errors import (
    AuthenticationError,
    ConflictError,
    DomainError,
    NotFoundError,
    ValidationFailedError,
)
from mediqueue.common.logging import get_logger
from mediqueue.contracts.grpc_gen import auth_pb2, auth_pb2_grpc
from mediqueue.modules.auth.application.use_cases import (
    AuthResultDTO,
    GetMeUseCase,
    LoginUseCase,
    LogoutUseCase,
    RefreshTokensUseCase,
    RegisterUseCase,
    TokenInfoDTO,
    UserDTO,
    ValidateTokenUseCase,
)

if TYPE_CHECKING:
    from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

    from mediqueue.config import Settings


T = TypeVar("T")

log = get_logger("mediqueue.auth.grpc")


def _user_to_proto(user: UserDTO) -> auth_pb2.User:
    return auth_pb2.User(
        id=user.id,
        email=user.email,
        first_name=user.first_name,
        last_name=user.last_name,
        role=user.role,
        is_active=user.is_active,
    )


def _result_to_proto(result: AuthResultDTO) -> auth_pb2.AuthResponse:
    tokens = auth_pb2.TokenPair(
        access_token=result.tokens.access_token,
        refresh_token=result.tokens.refresh_token,
        token_type="bearer",
        access_expires_at=result.tokens.access_expires_at,
        refresh_expires_at=result.tokens.refresh_expires_at,
    )
    return auth_pb2.AuthResponse(tokens=tokens, user=_user_to_proto(result.user))


def _token_info_to_proto(info: TokenInfoDTO) -> auth_pb2.ValidateTokenResponse:
    return auth_pb2.ValidateTokenResponse(user_id=info.user_id, role=info.role, exp=info.exp)


_DOMAIN_TO_GRPC: dict[type[DomainError], grpc.StatusCode] = {
    AuthenticationError: grpc.StatusCode.UNAUTHENTICATED,
    NotFoundError: grpc.StatusCode.NOT_FOUND,
    ConflictError: grpc.StatusCode.ALREADY_EXISTS,
    ValidationFailedError: grpc.StatusCode.INVALID_ARGUMENT,
}


async def _run_or_abort(
    context: grpc.aio.ServicerContext,
    method: str,
    coro: Awaitable[T],
) -> T:
    try:
        return await coro
    except DomainError as e:
        code = _DOMAIN_TO_GRPC.get(type(e), grpc.StatusCode.INTERNAL)
        log.info("auth_grpc_domain_error", method=method, code=e.code, msg=e.message)
        await context.abort(code, e.message)
        raise  # for type checker; abort() raises
    except Exception:  # noqa: BLE001
        log.exception("auth_grpc_unhandled", method=method)
        await context.abort(grpc.StatusCode.INTERNAL, "Internal error")
        raise


class AuthServicer(auth_pb2_grpc.AuthServiceServicer):
    def __init__(
        self,
        *,
        session_factory: async_sessionmaker[AsyncSession],
        settings: Settings,
    ) -> None:
        self._register = RegisterUseCase(session_factory, settings)
        self._login = LoginUseCase(session_factory, settings)
        self._refresh = RefreshTokensUseCase(session_factory, settings)
        self._logout = LogoutUseCase(session_factory)
        self._validate = ValidateTokenUseCase(settings)
        self._get_me = GetMeUseCase(session_factory)

    async def Register(  # noqa: N802 — proto-имя
        self,
        request: auth_pb2.RegisterRequest,
        context: grpc.aio.ServicerContext,
    ) -> auth_pb2.AuthResponse:
        result = await _run_or_abort(
            context,
            "Register",
            self._register.execute(
                email=request.email,
                password=request.password,
                first_name=request.first_name,
                last_name=request.last_name,
                role=request.role or "patient",
            ),
        )
        return _result_to_proto(result)

    async def Login(  # noqa: N802
        self,
        request: auth_pb2.LoginRequest,
        context: grpc.aio.ServicerContext,
    ) -> auth_pb2.AuthResponse:
        result = await _run_or_abort(
            context,
            "Login",
            self._login.execute(
                email=request.email,
                password=request.password,
                user_agent=request.user_agent or None,
                ip=request.ip or None,
            ),
        )
        return _result_to_proto(result)

    async def RefreshTokens(  # noqa: N802
        self,
        request: auth_pb2.RefreshRequest,
        context: grpc.aio.ServicerContext,
    ) -> auth_pb2.AuthResponse:
        result = await _run_or_abort(
            context,
            "RefreshTokens",
            self._refresh.execute(
                refresh_token=request.refresh_token,
                user_agent=request.user_agent or None,
                ip=request.ip or None,
            ),
        )
        return _result_to_proto(result)

    async def Logout(  # noqa: N802
        self,
        request: auth_pb2.LogoutRequest,
        context: grpc.aio.ServicerContext,
    ) -> auth_pb2.LogoutResponse:
        await _run_or_abort(
            context,
            "Logout",
            self._logout.execute(refresh_token=request.refresh_token),
        )
        return auth_pb2.LogoutResponse()

    async def ValidateToken(  # noqa: N802
        self,
        request: auth_pb2.ValidateTokenRequest,
        context: grpc.aio.ServicerContext,
    ) -> auth_pb2.ValidateTokenResponse:
        try:
            info = self._validate.execute(access_token=request.access_token)
        except DomainError as e:
            code = _DOMAIN_TO_GRPC.get(type(e), grpc.StatusCode.INTERNAL)
            await context.abort(code, e.message)
            raise  # unreachable
        return _token_info_to_proto(info)

    async def GetMe(  # noqa: N802
        self,
        request: auth_pb2.GetMeRequest,
        context: grpc.aio.ServicerContext,
    ) -> auth_pb2.User:
        user = await _run_or_abort(
            context,
            "GetMe",
            self._get_me.execute(user_id=request.user_id),
        )
        return _user_to_proto(user)


def add_to_server(
    server: grpc.aio.Server,
    *,
    session_factory: async_sessionmaker[AsyncSession],
    settings: Settings,
) -> str:
    """Зарегистрировать AuthService в gRPC-сервере. Возвращает full service name."""
    servicer = AuthServicer(session_factory=session_factory, settings=settings)
    auth_pb2_grpc.add_AuthServiceServicer_to_server(servicer, server)
    return auth_pb2.DESCRIPTOR.services_by_name["AuthService"].full_name
