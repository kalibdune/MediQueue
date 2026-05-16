"""gRPC клиент для AuthService."""

from __future__ import annotations

import grpc.aio

from mediqueue.common.grpc_clients._base import GrpcClientBase, remap_grpc_error
from mediqueue.contracts.grpc_gen import auth_pb2, auth_pb2_grpc


class AuthClient(GrpcClientBase):
    def __init__(self, url: str) -> None:
        super().__init__(url)
        self._stub = auth_pb2_grpc.AuthServiceStub(self._channel)

    async def register(
        self,
        *,
        email: str,
        password: str,
        first_name: str,
        last_name: str,
        role: str = "patient",
    ) -> auth_pb2.AuthResponse:
        try:
            return await self._stub.Register(
                auth_pb2.RegisterRequest(
                    email=email,
                    password=password,
                    first_name=first_name,
                    last_name=last_name,
                    role=role,
                )
            )
        except grpc.aio.AioRpcError as e:
            raise remap_grpc_error(e) from e

    async def login(
        self,
        *,
        email: str,
        password: str,
        user_agent: str = "",
        ip: str = "",
    ) -> auth_pb2.AuthResponse:
        try:
            return await self._stub.Login(
                auth_pb2.LoginRequest(email=email, password=password, user_agent=user_agent, ip=ip)
            )
        except grpc.aio.AioRpcError as e:
            raise remap_grpc_error(e) from e

    async def refresh_tokens(
        self, *, refresh_token: str, user_agent: str = "", ip: str = ""
    ) -> auth_pb2.AuthResponse:
        try:
            return await self._stub.RefreshTokens(
                auth_pb2.RefreshRequest(refresh_token=refresh_token, user_agent=user_agent, ip=ip)
            )
        except grpc.aio.AioRpcError as e:
            raise remap_grpc_error(e) from e

    async def logout(self, *, refresh_token: str) -> None:
        try:
            await self._stub.Logout(auth_pb2.LogoutRequest(refresh_token=refresh_token))
        except grpc.aio.AioRpcError as e:
            raise remap_grpc_error(e) from e

    async def get_me(self, *, user_id: str) -> auth_pb2.User:
        try:
            return await self._stub.GetMe(auth_pb2.GetMeRequest(user_id=user_id))
        except grpc.aio.AioRpcError as e:
            raise remap_grpc_error(e) from e
