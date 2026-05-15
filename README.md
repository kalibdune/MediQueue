# MediQueue Clinic Platform

Клиент-серверная cloud-native платформа управления онлайн-записями пациентов
в поликлинике. Архитектурный стиль — **модульный монолит с микросервисным
способом развёртывания** (modular monolith with service-mode deployment).

Один Docker-образ backend собирается один раз и запускается в разных ролях:
`api-gateway`, `auth-service`, `user-service`, `schedule-service`,
`appointment-service`, `notification-service`, `admin-service`,
`worker`, `migrator`, `seed`, `create-admin`. Между ролями — gRPC,
наружу — REST и WebSocket, сетевой слой — Envoy Proxy.

> Подробности и обоснования: [docs/architecture.md](docs/architecture.md),
> [docs/12factor.md](docs/12factor.md),
> ADR в [docs/adr/](docs/adr).

## Технологический стек

| Слой | Технологии |
|---|---|
| Backend | Python 3.12, FastAPI 0.115, Granian, SQLAlchemy 2.x async, asyncpg, Alembic, Pydantic v2, structlog, grpcio.aio, PyJWT, argon2-cffi |
| Frontend | React 18 + TypeScript, Vite, React Router, TanStack Query, axios, React Hook Form + Zod, Ant Design |
| Базы данных | PostgreSQL 17 (7 schemas), Redis 7 (Pub/Sub + кеш refresh-токенов) |
| Сетевой слой | Envoy Proxy 1.31 (edge + internal centralized), gRPC health checking |
| Observability | Prometheus метрики (`/metrics`), structlog JSON, `trace_id` сквозь весь стек |
| Контейнеризация | Podman 5.x / Docker Compose v2, единый image |
| Тесты | pytest, pytest-asyncio, testcontainers, httpx ASGITransport |

## Структура репозитория

```
.
├── apps/
│   ├── backend/                # Единое backend-приложение (один image)
│   │   ├── mediqueue/
│   │   │   ├── config/         # Pydantic Settings
│   │   │   ├── common/         # logging, middleware, db, redis, security, metrics, grpc_utils
│   │   │   ├── runtime/        # точки входа на роль (api-gateway, auth-service, worker, ...)
│   │   │   ├── contracts/      # доменные события и общие схемы
│   │   │   └── modules/        # bounded contexts
│   │   │       ├── auth/{domain,application,infrastructure,presentation}
│   │   │       ├── users/...
│   │   │       ├── schedule/...
│   │   │       ├── appointments/...
│   │   │       ├── notifications/...
│   │   │       └── admin/...
│   │   ├── alembic/            # Один Alembic на все schemas
│   │   ├── proto/              # .proto-контракты gRPC (auth, user, schedule, appointment, admin)
│   │   ├── scripts/            # gen_proto.py, grpc_healthcheck.py, worker_healthcheck.py
│   │   ├── tests/{unit,integration,contract,api}
│   │   ├── pyproject.toml
│   │   └── Dockerfile
│   └── frontend/               # React + AntD + Vite
│       ├── src/
│       ├── package.json
│       └── Dockerfile
├── infra/
│   └── envoy/                  # edge.yaml, internal.yaml
├── docs/                       # architecture, 12factor, ADR
├── docker-compose.yml          # локальный полный стек
├── docker-compose.scale.yml    # override для масштабирования ролей
└── .env.example
```

## Быстрый старт (Podman)

Требования: **Podman 5.x** (или Docker) и **git**.

```bash
git clone <repo-url> mediqueue
cd mediqueue
cp .env.example .env          # отредактировать JWT_SECRET и пароли
# подъём всего стека (миграция запускается автоматически)
podman compose up --build
```

После того как все сервисы перейдут в `healthy`:

```bash
# Загрузка тестовых данных и создание администратора (одноразово)
podman compose run --rm seed
podman compose run --rm create-admin
```

Доступные адреса:

| Точка входа | URL |
|---|---|
| Frontend | <http://localhost> |
| REST API | <http://localhost/api> |
| API docs (Swagger) | <http://localhost/api/docs> |
| WebSocket | `ws://localhost/ws/notifications?token=<JWT>` |
| Prometheus метрики | <http://localhost/api/metrics> (api-gateway) |
| Envoy edge admin | <http://localhost:9901> |
| Envoy internal admin | <http://localhost:9902> |

## Переменные окружения

Полный список задаётся в `.env` (скопируйте из `.env.example`).
Обязательно измените секретные значения перед деплоем.

| Переменная | По умолчанию | Описание |
|---|---|---|
| `JWT_SECRET` | `change-me-in-production-...` | Секрет подписи JWT — **сменить** |
| `POSTGRES_DB` | `mediqueue` | Имя базы данных |
| `POSTGRES_USER` | `mediqueue` | Пользователь PostgreSQL |
| `POSTGRES_PASSWORD` | `mediqueue_dev_password` | Пароль — **сменить** |
| `INITIAL_ADMIN_EMAIL` | `admin@mediqueue.local` | Email первого администратора |
| `INITIAL_ADMIN_PASSWORD` | `ChangeMeAdmin123!` | Пароль администратора — **сменить** |
| `APP_ENV` | `dev` | Окружение (`dev` / `prod`) |
| `LOG_LEVEL` | `INFO` | Уровень логирования |
| `JWT_ACCESS_TTL_SECONDS` | `900` | TTL access-токена (15 мин) |
| `JWT_REFRESH_TTL_SECONDS` | `1209600` | TTL refresh-токена (14 дней) |
| `CORS_ALLOWED_ORIGINS` | `http://localhost,...` | Список допустимых CORS origins |

## Демо-сценарий

1. Открыть фронтенд, зарегистрироваться как пациент.
2. Войти под админом (email/пароль из `.env`), создать врача и расписание.
3. Под пациентом выбрать врача, забронировать слот.
4. Получить WebSocket-уведомление без перезагрузки страницы.
5. Войти под врачом — увидеть новую запись в расписании.

## Масштабирование ролей

```bash
# Запуск с увеличенным числом реплик (Envoy балансирует ROUND_ROBIN)
podman compose -f docker-compose.yml -f docker-compose.scale.yml up
```

Роли по умолчанию в scale-конфиге:

| Роль | Реплики |
|---|---|
| `backend-api-gateway` | 2 |
| `backend-appointment-service` | 3 |
| `backend-notification-service` | 2 |
| `backend-worker` | 2 |

## Один image — много ролей

```bash
# Тот же образ запускается с разной ролью через SERVICE_ROLE:
podman run -e SERVICE_ROLE=api-gateway    mediqueue/backend:dev
podman run -e SERVICE_ROLE=auth-service   mediqueue/backend:dev
podman run -e SERVICE_ROLE=migrator       mediqueue/backend:dev
podman run -e SERVICE_ROLE=create-admin   mediqueue/backend:dev
```

## Health checks

| Роль | Механизм |
|---|---|
| `api-gateway`, `notification-service` | HTTP GET `/healthz` |
| `auth-service`, `user-service`, `schedule-service`, `appointment-service`, `admin-service` | `grpc.health.v1.Health/Check` (Python script) |
| `worker` | `SELECT 1 FROM events.outbox LIMIT 1` (asyncpg) |
| `postgres` | `pg_isready` |
| `redis` | `redis-cli ping` |

## Тесты

```bash
cd apps/backend
export PATH="$HOME/.local/bin:$PATH"

# Unit (без контейнеров, ~0.75 с)
poetry run pytest -m unit

# Integration (testcontainers PG + Redis)
poetry run pytest -m integration

# API / Contract
poetry run pytest tests/api tests/contract
```

Покрытие по `application/`: auth 100%, schedule 100%, users 100%,
appointments 98%, admin 90%.

## Документация

- [docs/architecture.md](docs/architecture.md) — обзор архитектуры, bounded contexts, outbox, защита от двойного бронирования, Envoy, Prometheus.
- [docs/12factor.md](docs/12factor.md) — соответствие 12-factor methodology.
- [docs/adr/](docs/adr/) — Architecture Decision Records.
- [apps/backend/docs/ROADMAP.md](apps/backend/docs/ROADMAP.md) — статус фаз реализации.

## Лицензия

Учебный проект. Все права принадлежат авторам.
