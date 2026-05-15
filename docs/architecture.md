# Архитектура MediQueue Clinic Platform

## 1. Краткая формула

> Один репозиторий, один backend-образ, много runtime-ролей. Envoy Proxy как
> edge и internal service layer, PostgreSQL и Redis как attached resources,
> frontend как клиент. REST/WebSocket наружу, gRPC внутри.

## 2. Архитектурный стиль

**Modular monolith with service-mode deployment** — модульный монолит с
микросервисным способом развёртывания.

- кодовая база одна;
- доменная логика разделена на bounded contexts;
- backend собирается в один Docker-образ;
- при запуске контейнер получает переменную `SERVICE_ROLE` или команду
  запуска и поднимает только нужные адаптеры (REST/gRPC/WebSocket/worker);
- один image масштабируется по ролям независимо;
- Envoy Proxy выполняет routing, load balancing, retries, timeouts,
  health checks и observability.

### Почему так, а не «чистые микросервисы»

Чистые микросервисы требуют отдельных репозиториев, релизных циклов,
команд и эксплуатационной зрелости. Для учебного проекта это избыточно.
Модульный монолит с runtime-ролями сохраняет:

- единую кодовую базу и общий домен;
- единый build/release pipeline;
- одинаковую конфигурацию через env;
- неизменяемый артефакт (один image tag);

и при этом демонстрирует:

- независимое масштабирование ролей;
- межсервисное взаимодействие по gRPC через Envoy;
- 12-factor deployment;
- готовность к выделению настоящих микросервисов в будущем.

### Почему не sidecar Envoy сразу

Sidecar-модель (один Envoy на каждый app-контейнер) даёт классический
service mesh, но усложняет docker-compose без существенного выигрыша
для учебной цели. Centralized Envoy выбран как первый этап. Sidecar
зафиксирован как возможное развитие в
[adr/0002-grpc-sidecar-deferred.md](adr/0002-grpc-sidecar-deferred.md).

## 3. Runtime-роли

| Роль | Назначение | Протоколы |
|---|---|---|
| `api-gateway` | Публичный REST API, авторизация, агрегация | HTTP/REST вход, gRPC выход |
| `auth-service` | Регистрация, логин, refresh, валидация JWT, RBAC | gRPC вход |
| `user-service` | Пациенты, врачи, специальности | gRPC вход |
| `schedule-service` | Расписания, слоты, кабинеты, услуги | gRPC вход |
| `appointment-service` | Создание/отмена/перенос записей, защита от двойного бронирования | gRPC вход |
| `notification-service` | WebSocket-соединения, fan-out из Redis Pub/Sub | WebSocket + gRPC вход |
| `admin-service` | Административные CRUD-операции | gRPC вход |
| `worker` | Outbox-процессор, отложенные задачи, очистка | фоновые задачи |
| `migrator` | One-off: `alembic upgrade head` | exit 0 |
| `seed` | One-off: загрузка фикстур | exit 0 |
| `create-admin` | One-off: идемпотентное создание администратора | exit 0 |

## 4. Архитектура верхнего уровня

```mermaid
flowchart LR
    Client[Web client]
    EdgeEnvoy[Envoy edge]
    InternalEnvoy[Envoy internal]
    Nginx[Nginx static]

    APIGW[api-gateway]
    Auth[auth-service]
    Users[user-service]
    Schedule[schedule-service]
    Appointments[appointment-service]
    Notifications[notification-service]
    Admin[admin-service]
    Worker[worker]

    Postgres[(PostgreSQL)]
    Redis[(Redis)]

    Client --> EdgeEnvoy
    EdgeEnvoy --> Nginx
    EdgeEnvoy --> APIGW
    EdgeEnvoy --> Notifications

    APIGW --> InternalEnvoy
    InternalEnvoy --> Auth
    InternalEnvoy --> Users
    InternalEnvoy --> Schedule
    InternalEnvoy --> Appointments
    InternalEnvoy --> Admin
    Appointments --> InternalEnvoy
    InternalEnvoy --> Notifications
    Worker --> InternalEnvoy

    Auth --> Postgres
    Users --> Postgres
    Schedule --> Postgres
    Appointments --> Postgres
    Admin --> Postgres
    Worker --> Postgres

    Auth --> Redis
    Notifications --> Redis
    Appointments --> Redis
    Worker --> Redis
```

## 5. Clean Architecture внутри модуля

Каждый bounded context построен одинаково:

```
modules/<context>/
    domain/         # entities, value_objects, events, errors — без внешних зависимостей
    application/    # use_cases, ports (Protocol), DTO
    infrastructure/ # repositories (SQLAlchemy), gRPC clients, mappers
    presentation/   # REST routers, gRPC servers, WebSocket handlers
```

Правила:

- `domain` ничего не импортирует кроме stdlib и `mediqueue.common.errors`.
- `application` импортирует только `domain` и общие порты.
- `infrastructure` реализует порты, импортирует `application` и `domain`.
- `presentation` маппит запросы в DTO и зовёт use cases.
- **Запрещено**: модуль A импортирует `infrastructure` / `domain` модуля B.
- Межмодульное взаимодействие — через gRPC, application ports или
  доменные события (outbox).

Контракты проверяются автоматически через `import-linter` в CI.

## 6. PostgreSQL: schemas

В Postgres «schema» — это **namespace внутри одной БД**, аналог папки для
таблиц. Не путать со «схемой» в смысле DDL-структуры. Одна БД `mediqueue`
содержит несколько schemas:

| Schema | Таблицы |
|---|---|
| `auth` | `auth_users`, `refresh_sessions` |
| `users` | `patients`, `doctors`, `specialties` |
| `schedule` | `cabinets`, `medical_services`, `schedules`, `time_slots` |
| `appointments` | `appointments` |
| `notifications` | `notifications` |
| `audit` | `audit_logs` |
| `events` | `outbox` |

Что это даёт:

- логические границы между bounded contexts на уровне БД;
- возможность дать гранулярные права (`GRANT USAGE ON SCHEMA ...`);
- наглядная связь «таблица ↔ модуль» (`appointments.appointments`,
  `schedule.time_slots`);
- одна БД → один `pg_dump` для бэкапа.

Технические детали:

- `search_path` дефолтный, обращаемся всегда полным именем `schema.table`;
- init-миграция Alembic создаёт schemas через `CREATE SCHEMA IF NOT EXISTS`;
- SQLAlchemy: `__table_args__ = {"schema": "appointments"}`;
- JOIN между schemas технически разрешён, но архитектурно запрещён —
  только через свой репозиторий или gRPC.

## 7. Outbox pattern

**Проблема:** атомарность бизнес-операции и публикации события.

Без outbox:

```python
async with session.begin():
    session.add(appointment)
# commit прошёл — appointment в БД
await redis.publish("appointments", event)  # упали тут? событие потеряно
```

С outbox:

```python
async with session.begin():
    session.add(appointment)
    session.add(OutboxEvent(type="AppointmentCreated", payload=...))
# одна транзакция: либо обе записи, либо ни одной
# worker отдельным процессом читает outbox и публикует в Redis Stream
```

**Структура таблицы `events.outbox`:**

```sql
CREATE TABLE events.outbox (
    id              UUID PRIMARY KEY,
    aggregate_type  TEXT NOT NULL,        -- 'Appointment', 'User', ...
    aggregate_id    TEXT NOT NULL,
    event_type      TEXT NOT NULL,        -- 'AppointmentCreated', ...
    payload         JSONB NOT NULL,
    created_at      TIMESTAMPTZ NOT NULL DEFAULT now(),
    processed_at    TIMESTAMPTZ,
    attempts        INT NOT NULL DEFAULT 0,
    last_error      TEXT
);

-- Частичный индекс: только необработанные строки
CREATE INDEX outbox_unprocessed_idx
    ON events.outbox (created_at)
    WHERE processed_at IS NULL;
```

**Почему общая таблица, а не по штуке на модуль:**

- структура одинаковая;
- worker один — ему проще читать из одного источника;
- cross-cutting concern принадлежит ядру, а не конкретному модулю.

**Чтение без гонок:** несколько worker-инстансов читают через
`SELECT ... FOR UPDATE SKIP LOCKED` — параллельные воркеры не блокируют
друг друга и не обрабатывают одно событие дважды.

## 8. Защита от двойного бронирования

**Уровень изоляции:** `READ COMMITTED` (дефолт PG).

**Шаги транзакции:**

1. `BEGIN;`
2. `SELECT * FROM schedule.time_slots WHERE id = :slot_id FOR UPDATE;`
   — берёт row-level exclusive lock; параллельная транзакция ждёт.
3. Проверка `is_reserved = false`; иначе `409 Conflict`.
4. `UPDATE time_slots SET is_reserved = true WHERE id = :slot_id;`
5. `INSERT INTO appointments.appointments (...) ...;`
6. `INSERT INTO events.outbox (...) VALUES ('AppointmentCreated', ...);`
7. `COMMIT;`

**Второй защитный пояс — БД-констрейнт:**

```sql
CREATE UNIQUE INDEX uniq_active_appointment_per_slot
    ON appointments.appointments(slot_id)
    WHERE status NOT IN ('cancelled_by_patient', 'cancelled_by_clinic');
```

Даже при гонке через другой код БД не даст создать дубль —
получим `IntegrityError → 409`.

## 9. Refresh tokens — комбинированное хранение

- **Authoritative source:** PostgreSQL `auth.refresh_sessions`
  (id, user_id, token_hash, issued_at, expires_at, revoked_at, ua, ip).
- **Cache:** Redis `refresh:{token_id}` с тем же payload, TTL = время до
  expires_at.

Flow:

- **login** — пишем в БД, дублируем в Redis;
- **refresh** — сначала Redis (hot path), при miss → fallback в БД, прогрев;
- **logout** — `DEL refresh:{id}` + `UPDATE ... SET revoked_at = now()`;
- **массовый revoke** (смена пароля) — обновление БД + флаш Redis-ключей.

## 10. Granian как ASGI-сервер

Granian — HTTP/HTTPS/WS-сервер на Rust для ASGI/WSGI/RSGI приложений.
Используется в ролях, обслуживающих HTTP и WebSocket
(`api-gateway`, `notification-service`, `admin-service`).
gRPC-only роли используют `grpcio.aio.server`.

Преимущества:

- быстрее uvicorn на синтетике (Rust + Tokio);
- HTTP/1.1, HTTP/2, WebSocket из коробки в одном бинаре;
- встроенный process manager без Gunicorn.

Запуск:

```bash
granian --interface asgi \
        --host 0.0.0.0 --port 8000 \
        --workers 2 --runtime-mode mt \
        mediqueue.runtime.api_gateway:app
```

## 11. Envoy Proxy

**Edge Envoy** принимает внешний трафик на 80 (HTTP):

- `/api/*` → cluster `api-gateway`;
- `/ws/*` → cluster `notification-service` с WS upgrade;
- `/` → cluster `frontend-nginx`;
- CORS, JSON access logs, request_id, retries для безопасных методов.

**Internal Envoy** маршрутизирует внутренние gRPC-вызовы между
runtime-ролями:

- service discovery через Docker DNS (`STRICT_DNS`);
- gRPC load balancing;
- retries, timeouts, circuit breakers, outlier detection;
- health checks по `/grpc.health.v1.Health/Check`;
- request_id propagation в gRPC metadata.

## 12. Поток request_id / trace_id

```
client request
    └─> edge envoy:                 set X-Request-ID if absent (UUID v4)
        └─> api-gateway:            extract into contextvar, structlog: trace_id
            └─> internal envoy:     propagate header into gRPC metadata
                └─> appointment-svc: extract metadata → contextvar → structlog
                    └─> internal envoy: propagate to schedule-svc
                        └─> schedule-svc: same
```

Все JSON-логи содержат поле `trace_id`, что позволяет связать полную
цепочку обработки одного клиентского запроса.

## 13. Observability — Prometheus метрики

**api-gateway** экспонирует `/metrics` через `prometheus-fastapi-instrumentator`:

- `http_requests_total{handler, method, status_code}` — счётчик HTTP-запросов;
- `http_request_duration_seconds` — гистограмма latency.

**gRPC-сервисы** оснащены `PrometheusServerInterceptor` (`common/grpc_utils/interceptors.py`):

- `grpc_server_handled_total{grpc_service, grpc_method, grpc_code}` — счётчик RPCs;
- `grpc_server_handling_seconds{grpc_service, grpc_method}` — гистограмма latency.

**worker** инкрементирует:

- `outbox_events_processed_total` — успешно опубликованные события;
- `outbox_events_failed_total` — события, вернувшие ошибку.

Prometheus настраивается на scrape endpoint `http://backend-api-gateway:8000/metrics`.

## 14. Health checks

| Роль | Механизм | Команда |
|---|---|---|
| `api-gateway`, `notification-service` | HTTP GET | `GET /healthz` (Granian) |
| gRPC-сервисы (auth, user, schedule, appointment, admin) | gRPC | `grpc.health.v1.Health/Check` (Python script) |
| `worker` | asyncpg | `SELECT 1 FROM events.outbox LIMIT 1` |
| `postgres` | pg_isready | `pg_isready -U mediqueue` |
| `redis` | redis-cli | `redis-cli ping` |

**backend-migrator** запускается как `restart: "no"`-контейнер до всех runtime-ролей.
`backend-base` зависит от `backend-migrator: condition: service_completed_successfully`,
что гарантирует наличие schema перед стартом сервисов.
