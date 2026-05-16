"""Pydantic Settings: единое описание всей конфигурации backend."""

from __future__ import annotations

from functools import lru_cache
from typing import Literal

from pydantic import Field, PostgresDsn, computed_field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

ServiceRole = Literal[
    "api-gateway",
    "auth-service",
    "user-service",
    "schedule-service",
    "appointment-service",
    "notification-service",
    "admin-service",
    "worker",
    "migrator",
    "seed",
    "create-admin",
]

AppEnv = Literal["dev", "staging", "prod", "test"]


class Settings(BaseSettings):
    """Все настройки backend.

    Переменные окружения имеют приоритет. .env файл используется только в dev/test.
    """

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    # ----- Общие -----
    app_name: str = Field(default="mediqueue")
    app_env: AppEnv = Field(default="dev")
    app_version: str = Field(default="0.1.0")
    log_level: str = Field(default="INFO")
    service_role: ServiceRole = Field(default="api-gateway")

    # ----- Порты -----
    http_port: int = Field(default=8000)
    grpc_port: int = Field(default=50051)
    ws_port: int = Field(default=8001)
    # Прометей-эндпоинт для gRPC-ролей и worker'а; api-gateway отдаёт
    # /metrics в составе своего HTTP-сервера и игнорирует это поле.
    metrics_port: int = Field(default=9100)

    # ----- Granian -----
    granian_workers: int = Field(default=2)

    # ----- PostgreSQL (компонентами) -----
    postgres_host: str = Field(default="postgres")
    postgres_port: int = Field(default=5432)
    postgres_db: str = Field(default="mediqueue")
    postgres_user: str = Field(default="mediqueue")
    postgres_password: str = Field(default="mediqueue_dev_password")

    # Явное переопределение URL, если хочется (например, для testcontainers).
    database_url_override: str | None = Field(default=None, alias="DATABASE_URL")

    # ----- Redis -----
    redis_host: str = Field(default="redis")
    redis_port: int = Field(default=6379)
    redis_db: int = Field(default=0)
    redis_url_override: str | None = Field(default=None, alias="REDIS_URL")

    # ----- Security / JWT -----
    jwt_secret: str = Field(default="change-me")
    jwt_algorithm: str = Field(default="HS256")
    jwt_access_ttl_seconds: int = Field(default=900)
    jwt_refresh_ttl_seconds: int = Field(default=1209600)
    password_hasher: Literal["argon2", "bcrypt"] = Field(default="argon2")

    # ----- CORS -----
    cors_allowed_origins: str = Field(
        default="http://localhost,http://127.0.0.1",
    )

    # ----- gRPC адреса -----
    auth_service_grpc_url: str = Field(default="envoy-internal:50051")
    user_service_grpc_url: str = Field(default="envoy-internal:50052")
    schedule_service_grpc_url: str = Field(default="envoy-internal:50053")
    appointment_service_grpc_url: str = Field(default="envoy-internal:50054")
    notification_service_grpc_url: str = Field(default="envoy-internal:50055")
    admin_service_grpc_url: str = Field(default="envoy-internal:50056")

    # ----- Initial admin -----
    # .local — reserved TLD; pydantic[email] (email-validator) её отклоняет
    # с сообщением "special-use or reserved name". Поэтому дефолт на ровном
    # домене из RFC 2606 — admin@example.com.
    initial_admin_email: str = Field(default="admin@example.com")
    initial_admin_password: str = Field(default="ChangeMeAdmin123!")
    initial_admin_first_name: str = Field(default="System")
    initial_admin_last_name: str = Field(default="Administrator")

    # ----- Misc -----
    shutdown_timeout_seconds: int = Field(default=15)

    @field_validator("jwt_secret")
    @classmethod
    def _validate_jwt_secret(cls, v: str) -> str:
        if not v or len(v) < 8:
            raise ValueError("JWT_SECRET must be at least 8 characters")
        return v

    @computed_field  # type: ignore[prop-decorator]
    @property
    def database_url(self) -> str:
        """SQLAlchemy URL для asyncpg.

        Если задан DATABASE_URL — берём его. Иначе собираем из частей.
        """
        if self.database_url_override:
            return self.database_url_override
        dsn = PostgresDsn.build(
            scheme="postgresql+asyncpg",
            username=self.postgres_user,
            password=self.postgres_password,
            host=self.postgres_host,
            port=self.postgres_port,
            path=self.postgres_db,
        )
        return str(dsn)

    @computed_field  # type: ignore[prop-decorator]
    @property
    def database_url_sync(self) -> str:
        """Sync вариант для Alembic (использует psycopg/psycopg2-style URL)."""
        if self.database_url_override:
            return self.database_url_override.replace("+asyncpg", "")
        return (
            f"postgresql://{self.postgres_user}:{self.postgres_password}"
            f"@{self.postgres_host}:{self.postgres_port}/{self.postgres_db}"
        )

    @computed_field  # type: ignore[prop-decorator]
    @property
    def redis_url(self) -> str:
        if self.redis_url_override:
            return self.redis_url_override
        return f"redis://{self.redis_host}:{self.redis_port}/{self.redis_db}"

    @computed_field  # type: ignore[prop-decorator]
    @property
    def cors_origins_list(self) -> list[str]:
        return [o.strip() for o in self.cors_allowed_origins.split(",") if o.strip()]


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Singleton-доступ к настройкам. Перечитать можно через get_settings.cache_clear()."""
    return Settings()
