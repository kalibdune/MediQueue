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
| Backend | Python 3.12, FastAPI, Granian, SQLAlchemy 2.x async, asyncpg, Alembic, Pydantic v2, structlog, grpcio.aio, PyJWT, argon2-cffi |
| Frontend | React 18 + TypeScript, Vite, React Router, TanStack Query, axios, React Hook Form + Zod, Ant Design |
| Базы данных | PostgreSQL 16 (schemas), Redis 7 (cache, pub/sub) |
| Сетевой слой | Envoy Proxy 1.31 (edge + internal centralized) |
| Контейнеризация | Podman (локально), Docker (CI/деплой), Docker Compose v2 |
| CI/CD | GitHub Actions, GitHub Container Registry |
| Тесты | pytest, pytest-asyncio, hypothesis, schemathesis, testcontainers |

## Структура репозитория

```
.
├── apps/
│   ├── backend/                # Единое backend-приложение (один image)
│   │   ├── mediqueue/
│   │   │   ├── config/         # Pydantic Settings
│   │   │   ├── common/         # logging, middleware, db, redis, security, ...
│   │   │   ├── cli/            # migrate, seed, create-admin
│   │   │   ├── runtime/        # точки входа на роль (api-gateway, auth-service, ...)
│   │   │   ├── contracts/      # доменные события и общие схемы
│   │   │   └── modules/        # bounded contexts
│   │   │       ├── auth/{domain,application,infrastructure,presentation}
│   │   │       ├── users/...
│   │   │       ├── schedule/...
│   │   │       ├── appointments/...
│   │   │       ├── notifications/...
│   │   │       └── admin/...
│   │   ├── alembic/            # Один Alembic на все schemas
│   │   ├── tests/{unit,integration,contract,api}
│   │   ├── pyproject.toml
│   │   └── Dockerfile
│   └── frontend/               # React + AntD + Vite
│       ├── src/
│       ├── package.json
│       └── Dockerfile
├── libs/proto/                 # .proto-контракты gRPC
├── infra/
│   ├── envoy/                  # edge.yaml, internal.yaml
│   ├── nginx/                  # nginx для отдачи статики frontend
│   ├── compose/                # docker-compose.prod.yml
│   └── scripts/                # deploy.sh и пр.
├── docs/                       # architecture, 12factor, ADR, диаграммы
├── docker-compose.yml          # локальный полный стек
├── docker-compose.scale.yml    # сценарии масштабирования ролей
├── .env.example
└── .github/workflows/ci.yml
```

## Быстрый старт (локальная разработка)

Требования на хосте: **podman 5.x** (или docker) и **git**. Всё остальное
(Python, Node.js, Poetry, npm) запускается внутри контейнеров.

```bash
git clone <repo-url> mediqueue
cd mediqueue
cp .env.example .env

# Сборка и запуск всего стека
podman compose up --build

# В отдельном терминале — миграции и сиды (one-off контейнеры)
podman compose run --rm migrator
podman compose run --rm seed
podman compose run --rm create-admin
```

После этого:

- Frontend: <http://localhost> (через Envoy edge → nginx)
- REST API: <http://localhost/api>
- WebSocket: ws://localhost/ws/notifications
- Envoy admin: <http://localhost:9901>

## Демо-сценарий

1. Открыть фронтенд, зарегистрироваться как пациент.
2. Войти под админом (email/пароль из `.env`), создать врача и расписание.
3. Под пациентом выбрать врача, забронировать слот.
4. Получить WebSocket-уведомление в шапке UI без перезагрузки.
5. Открыть второй браузер с пользователем-врачом, увидеть новую запись.

## Масштабирование ролей

```bash
podman compose up --scale backend-appointment-service=3 \
                  --scale backend-notification-service=2
```

Envoy балансирует трафик. Подробнее — [docs/architecture.md](docs/architecture.md).

## Один image — много ролей

```bash
# Тот же образ, разные SERVICE_ROLE:
podman run -e SERVICE_ROLE=api-gateway   mediqueue/backend:latest
podman run -e SERVICE_ROLE=migrator      mediqueue/backend:latest
podman run -e SERVICE_ROLE=create-admin  mediqueue/backend:latest
```

## Производственный деплой

См. [infra/compose/docker-compose.prod.yml](infra/compose/docker-compose.prod.yml)
и [infra/scripts/deploy.sh](infra/scripts/deploy.sh). На сервере достаточно
`docker` + `docker compose`.

## Документация

- [docs/architecture.md](docs/architecture.md) — обзор архитектуры, C4-диаграммы,
  обоснование модульного монолита с runtime-ролями.
- [docs/12factor.md](docs/12factor.md) — соответствие 12-factor methodology.
- [docs/adr/](docs/adr/) — Architecture Decision Records.
- [docs/diagrams/](docs/diagrams/) — UML, ERD, sequence-диаграммы.

## Лицензия

Учебный проект. Все права принадлежат авторам.
