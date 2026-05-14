# ADR 0003: Технологические решения

- Статус: принято
- Дата: 2026-05-12

## Backend

| Решение | Альтернативы | Обоснование |
|---|---|---|
| Python 3.12 | 3.11, 3.13 | Стабильно, совместимо с grpcio и asyncpg, async-ускорения. |
| Poetry | uv, pip-tools | Зрелый менеджер, привычный, lock-файл удобный. |
| FastAPI | Starlette, Litestar | Pydantic v2 интеграция, автогенерация OpenAPI. |
| Granian | uvicorn, hypercorn | Rust-based, HTTP/2 + WS из коробки, без Gunicorn. |
| SQLAlchemy 2.x async | tortoise, raw asyncpg | Зрелый ORM, миграции через Alembic, async stack. |
| asyncpg | psycopg3 | Самый быстрый драйвер для async PostgreSQL. |
| Alembic | yoyo, dbmate | Стандарт для SQLAlchemy, поддерживает schemas. |
| structlog | loguru | Лёгкая интеграция со stdlib logging, JSON renderer. |
| PyJWT | python-jose, authlib | Минимальный API, нет лишних зависимостей. |
| argon2-cffi | bcrypt | Современный KDF, выигрывает PHC. |
| grpcio.aio | grpc-asyncio | Официальный async stack, совместим с Envoy. |

## Frontend

| Решение | Альтернативы | Обоснование |
|---|---|---|
| React 18 + TypeScript | Vue, Svelte | Самый стандартный стек для React-роли в курсовой. |
| Vite | CRA, Next.js | Быстрый dev-сервер, без SSR-усложнений. |
| React Router v6 | TanStack Router | De facto стандарт. |
| TanStack Query v5 | SWR, RTK Query | Сильный кэш, optimistic updates, отличная DX. |
| axios | fetch wrapper | Стандарт, interceptors для авторизации. |
| React Hook Form + Zod | Formik, RHF + Yup | Производительность + типобезопасность. |
| Ant Design | MUI, Chakra | Стандарт для CRUD UI, готовые таблицы и формы. |

## Инфраструктура

| Решение | Альтернативы | Обоснование |
|---|---|---|
| Podman локально | Docker, Lima | Open-source, rootless по умолчанию. |
| Docker в CI/проде | Podman | Docker — стандарт в GitHub Actions runners. |
| PostgreSQL 16 | MySQL | SQL standard, schemas, лучше для DDD. |
| Redis 7 | KeyDB, Dragonfly | Стандарт для cache + Pub/Sub + Streams. |
| Envoy 1.31 | nginx, HAProxy, traefik | Полноценный gRPC routing, retries, observability. |
| nginx (frontend static) | caddy | Стандарт, минимальный, проксирование легко. |
| GitHub Actions | GitLab CI, CircleCI | Бесплатно для public/private с лимитом. |
| GitHub Container Registry | Docker Hub | Часть GitHub, лимиты лучше. |
