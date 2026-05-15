# syntax=docker/dockerfile:1.7
# =============================================================================
# MediQueue backend — единый image для всех runtime-ролей.
# Запускается с разным SERVICE_ROLE / argv.
# =============================================================================

# ----- 1) Builder: установка зависимостей через Poetry -----
FROM python:3.12-slim AS builder

ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1 \
    POETRY_VERSION=1.8.3 \
    POETRY_HOME=/opt/poetry \
    POETRY_NO_INTERACTION=1 \
    POETRY_VIRTUALENVS_IN_PROJECT=1 \
    PATH="/opt/poetry/bin:$PATH"

# Системные зависимости для сборки asyncpg / argon2-cffi / grpcio
RUN apt-get update && apt-get install -y --no-install-recommends \
        build-essential \
        curl \
        libpq-dev \
        libffi-dev \
        tini \
    && rm -rf /var/lib/apt/lists/*

RUN curl -sSL https://install.python-poetry.org | python3 -

WORKDIR /build

# Слой с зависимостями кешируется отдельно от кода
COPY pyproject.toml poetry.lock* ./
RUN poetry install --without dev --no-root --no-ansi

# Копируем код и устанавливаем сам пакет
COPY mediqueue ./mediqueue
COPY alembic ./alembic
COPY alembic.ini ./
COPY proto ./proto
COPY scripts ./scripts

# Генерируем gRPC stubs. grpcio-tools должен совпадать по версии с runtime grpcio,
# иначе сгенерированный код упадёт при импорте на встроенной version-check.
RUN poetry run pip install --no-cache-dir "grpcio-tools~=1.62.0" \
    && poetry run python scripts/gen_proto.py \
    && poetry run pip uninstall -y grpcio-tools

RUN poetry install --only-root --no-ansi

# ----- 2) Runtime: slim image без сборочных зависимостей -----
FROM python:3.12-slim AS runtime

ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    APP_HOME=/app \
    PATH="/app/.venv/bin:$PATH"

# tini как PID 1 + libpq для asyncpg
RUN apt-get update && apt-get install -y --no-install-recommends \
        tini \
        libpq5 \
    && rm -rf /var/lib/apt/lists/* \
    && groupadd --system --gid 1000 mediqueue \
    && useradd --system --uid 1000 --gid 1000 --home-dir /app mediqueue

WORKDIR $APP_HOME

# Виртуальное окружение и код из builder
COPY --from=builder --chown=mediqueue:mediqueue /build/.venv /app/.venv
COPY --from=builder --chown=mediqueue:mediqueue /build/mediqueue /app/mediqueue
COPY --from=builder --chown=mediqueue:mediqueue /build/alembic /app/alembic
COPY --from=builder --chown=mediqueue:mediqueue /build/alembic.ini /app/alembic.ini
COPY --from=builder --chown=mediqueue:mediqueue /build/scripts /app/scripts

USER mediqueue

# Default healthcheck for HTTP roles (api-gateway, notification-service).
# gRPC roles and worker override this in docker-compose.yml.
HEALTHCHECK --interval=10s --timeout=5s --start-period=20s --retries=3 \
    CMD python -c "import os,sys,urllib.request as u; \
        port=os.environ.get('HTTP_PORT','8000'); \
        u.urlopen(f'http://127.0.0.1:{port}/healthz', timeout=3).read(); \
        sys.exit(0)" || exit 1

ENTRYPOINT ["/usr/bin/tini", "--", "python", "-m", "mediqueue.main"]
# По умолчанию роль читается из SERVICE_ROLE; можно переопределить аргументом:
#   podman run -e SERVICE_ROLE=migrator mediqueue/backend
#   podman run mediqueue/backend migrator
CMD []
