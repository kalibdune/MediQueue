# MediQueue Backend — Roadmap (Phases 0–12)

Каждая фаза — один атомарный коммит (или группа коммитов) с чёткой границей.
Ветка разработки: `phase-4-auth-grpc` → планируется merge в `main` после Phase 12.

---

## Готово

### Phase 0 — Bootstrap ✅
Скелет репозитория: `pyproject.toml`, `Dockerfile`, `docker-compose.yml`,
`mediqueue/main.py` (диспетчер ролей по `SERVICE_ROLE`), `common/` (db, redis,
logging, errors, security, middleware, lifecycle), `config/settings.py`,
`runtime/` — заглушки для всех ролей.

### Phase 1 — Foundation HTTP ✅
`api-gateway`: FastAPI app, CORS, RequestID middleware, `/healthz` + `/readyz`,
`_health.py`, `_granian.py`. Все gRPC-роли запускаются через `run_grpc_role`.
`notification_service.py` — минимальный HTTP на ws_port.

### Phase 2 — Documentation ✅
`docs/adr/` (0001 modular-monolith, 0002 sidecar-deferred, 0003 tech-choices),
`docs/12factor.md`, `plans/mermaid-diagrams.md`. Ветки `main` и `mvp-coursework`
зафиксированы как точки отсчёта.

### Phase 3 — Database ✅
`alembic/versions/0001_initial_schema.py`: 7 PostgreSQL-схем (auth, users,
schedule, appointments, notifications, audit, events), все таблицы, индексы,
CHECK-constraints, partial UNIQUE index для anti-double-booking.
ORM-модели во всех `modules/*/infrastructure/models.py`.
`contracts/outbox_model.py`, `contracts/audit_model.py`.

### Phase 4 — gRPC AuthService ✅
`proto/auth.proto` — контракт (Register/Login/Refresh/Logout/ValidateToken/GetMe).
`scripts/gen_proto.py` — генератор stubs.
`modules/auth/{infrastructure/repository, application/use_cases, presentation/grpc_servicer}`.
`runtime/auth_service.py` подключает AuthServicer.
`common/grpc_utils/` — `build_grpc_server`, `enable_reflection`.

### Phase 5 — gRPC Domain Services + api-gateway + Notifications ✅

#### 5.1 UserService
`proto/user.proto` — PatientProfile, DoctorProfile, Specialty (8 методов).
`modules/users/{infrastructure/repository, application/use_cases, presentation/grpc_servicer}`.

#### 5.2 ScheduleService
`proto/schedule.proto` — Cabinet, MedicalService, Schedule, TimeSlot (11 методов).
`ReserveSlot` / `ReleaseSlot` — критичные методы для бронирования.

#### 5.3 AppointmentService
`proto/appointment.proto` — жизненный цикл записи (7 методов).
Anti-double-booking: `SELECT FOR UPDATE` + partial UNIQUE index в одной PG-транзакции.
`idempotency_key` для безопасного retry.

#### 5.4 api-gateway gRPC clients
`common/grpc_clients/` — AuthClient, UserClient, ScheduleClient, AppointmentClient, deps.py.
4 REST-роутера: `/api/auth`, `/api/users`, `/api/schedule`, `/api/appointments`.
`api_gateway.py` — lifespan открывает/закрывает каналы через `app.state`.

#### 5.5 Notifications (Outbox → Redis Pub/Sub → WebSocket)
`OutboxRepository` (FOR UPDATE SKIP LOCKED). Запись в outbox при
`BookAppointment` / `CancelAppointment`.
`worker.py` — OutboxProcessor (batch 100, poll 5 сек).
`notification_service.py` — WebSocket `/ws/notifications?token=JWT`.

### Phase 6 — AdminService + create_admin + seed ✅
`proto/admin.proto` — AdminService:
- Specialty: `UpdateSpecialty`, `DeleteSpecialty`
- Cabinet: `UpdateCabinet`, `DeleteCabinet`
- MedicalService: `UpdateMedicalService`, `DeleteMedicalService`
- User: `ListUsers` (фильтр по role/query), `SetUserActive`, `ChangeUserRole`

`modules/admin/{infrastructure/repository, application/use_cases, presentation/grpc_servicer, presentation/router}`.
`runtime/admin_service.py` подключает `AdminServicer`.
`runtime/create_admin.py` — идемпотентный upsert администратора
(`INITIAL_ADMIN_EMAIL` + argon2id-хеш, повторный запуск не перетирает данные).
`runtime/seed.py` — идемпотентная загрузка фикстур: 5 специальностей,
3 кабинета, 3 услуги, 2 врача (auth_users + doctors), расписания на 7
рабочих дней вперёд со слотами по 30 минут (Пн-Пт 09:00–13:00).

`common/grpc_clients/admin.py` + REST-роутер `/api/admin/*`
(`require_admin` на все маршруты).

### Phase 7 — Envoy configuration ✅

`infra/envoy/internal.yaml` — шесть listeners (50051–50056) для всех gRPC-ролей:
HTTP/2, retry_policy на `cancelled,deadline-exceeded,internal,resource-exhausted,
unavailable` с двумя попытками, timeout 10 сек на route, outlier detection
`consecutive_5xx=5 / interval=10s / base_ejection_time=30s`, circuit breakers
на auth_cluster (max_connections=1024, max_requests=4096).

`infra/envoy/edge.yaml` — `/api/` → `api_gateway_cluster` (retry на 5xx + reset
+ connect-failure, per_try_timeout 10 сек), `/ws/` → `notification_ws_cluster`
с `upgrade_configs: websocket` и `timeout: 0s`, `/` → `frontend_cluster`.
CORS с явным списком методов/заголовков, health-чеки на `/healthz` всех
кластеров, JSON access-логи с `%REQ(X-REQUEST-ID)%`. Добавлен
`envoy.filters.http.compressor` (gzip, min_content_length=256, фильтр по
content-type: json/html/css/svg).

`x-request-id` propagation end-to-end:
- Envoy edge генерирует UUID v4 (`UuidRequestIdConfig`)
- `RequestIDMiddleware` в api-gateway подхватывает заголовок или генерирует
  новый, кладёт в contextvar
- `ClientRequestIdInterceptor` в gRPC-каналах api-gateway автоматически
  добавляет `x-request-id` в metadata всех unary/streaming вызовов
- `RequestIDInterceptor` server-side читает metadata и связывает контекст
- structlog подставляет `request_id` во все записи

### Phase 8 — Integration tests ✅

Инструмент: `pytest` + `pytest-asyncio` + `testcontainers-python`
(extras: postgres, redis).

`tests/conftest.py` — session-scoped fixtures: PostgreSQL и Redis в
testcontainers, `DATABASE_URL` / `REDIS_URL` экспортируются в env до
инициализации Settings, Alembic программно прогоняет миграции на тестовой БД,
autouse `_clean_db` делает `TRUNCATE ... RESTART IDENTITY CASCADE` по всем
семи схемам между тестами (быстрее, чем перезапуск миграций).

`tests/integration/conftest.py` — `booking_setup` fixture создаёт связку:
specialty + cabinet + service + doctor (auth_user) + patient (auth_user) +
schedule на завтра + 3 слота по 30 минут.

`tests/integration/test_book_appointment.py`:
- полный flow: book → slot.is_reserved=True, appointment.status=created,
  outbox row appointment.booked с user_id пациента
- идемпотентность: повторный вызов с тем же ключом возвращает тот же id
  и не плодит outbox
- конфликт: попытка занять уже зарезервированный слот → ConflictError
- NotFoundError на неизвестный slot_id
- cancel: слот освобождается, outbox получает appointment.cancelled
- двойная отмена → ConflictError

`tests/integration/test_anti_double_booking.py` (помечен `slow`):
- параметризованный тест 5/20 параллельных корутин на один слот:
  ровно одна успешная бронь, остальные ConflictError
- проверка, что в БД только одна активная запись на слот
- конкурентные брони на разные слоты не мешают друг другу
- после отмены slot снова доступен — partial UNIQUE INDEX это позволяет

`tests/integration/test_outbox_processor.py`:
- `_process_batch` из worker.py публикует JSON в Redis Pub/Sub
  `mediqueue:notifications:{user_id}`, payload содержит event_type/aggregate_id
- повторный запуск не публикует повторно — `processed_at IS NOT NULL` фильтрует
- событие без user_id в payload не публикуется, но всё равно помечается
  обработанным (чтобы не зависало в outbox навсегда)

---

### Phase 9 — Unit tests ✅

`tests/unit/conftest.py` — переопределяет родительские autouse-фикстуры,
чтобы unit-тесты не поднимали testcontainers. `session_factory`-stub через
`asynccontextmanager`; репозитории заменяются `AsyncMock` прямо в тесте.

Покрытие по `application/`:

| Модуль | Coverage |
|--------|----------|
| auth | 100 % |
| schedule | 100 % |
| users | 100 % |
| appointments | 98 % |
| admin | 90 % |

Итого 114 тестов, 0.75 с, без Docker/PG/Redis.

- `tests/unit/test_auth_use_cases.py` — Register, Login (пароль/disabled),
  RefreshTokens (rotation, expired, revoked, malformed), Logout (idempotency),
  ValidateToken (stateless), GetMe
- `tests/unit/test_users_use_cases.py` — CreateSpecialty/List, Patient CRUD,
  Doctor (specialty not found, conflict)
- `tests/unit/test_schedule_use_cases.py` — Cabinet/MedicalService CRUD,
  CreateSchedule (inverted range, conflict), GenerateSlots (все граничные
  случаи: window too short, already exists, schedule not found), Reserve/Release
- `tests/unit/test_appointments_use_cases.py` — BookAppointment (idempotency,
  slot taken, no outbox without user_id), Cancel (state machine, reasons),
  Confirm/Complete (valid/invalid transitions), List (clamp limits)
- `tests/unit/test_admin_use_cases.py` — UpdateSpecialty/Cabinet/Service
  (name clash), Delete (FK violation → ConflictError), ListUsers, SetActive
  (noop if unchanged), ChangeRole (noop + unknown role)

---

### Phase 10 — API / Contract tests ✅
**Цель:** E2E через живой api-gateway + моки gRPC-сервисов.

- `tests/api/conftest.py` — FastAPI app + dependency_overrides для 5 gRPC-клиентов,
  JWT-хелперы, httpx.AsyncClient + ASGITransport (без сети, без контейнеров)
- `tests/api/test_auth_endpoints.py` (11 тестов) — POST /api/auth/register, /login,
  /refresh, /logout, GET /me; 201/200/204/401/409 с корректным error-envelope
- `tests/api/test_booking_flow.py` (11 тестов) — полный сценарий через HTTP:
  specialties → doctors → slots → book → list → cancel; role-guards (patient/admin)
- `tests/contract/test_proto_contracts.py` (19 тестов) — proto RPCs vs EXPECTED_RPCS,
  generated stubs completeness, Python-клиенты публичный API, backward-compat поля
- **Bugfixes (первый раз обнаружены тестами):**
  - FastAPI 0.115.14 + `from __future__ import annotations` → `-> None` с 204
    определяется как `NoneType` (truthy) → `response_model` → AssertionError.
    Фикс: `response_model=None` на POST /logout + три DELETE в admin-роутере.
  - `pydantic[email]` не был установлен (нужен для `EmailStr` в RegisterRequest).
    Фикс: добавлен в основные зависимости.

---

### Phase 11 — Observability ✅
**Цель:** метрики и трассировка для production.

- `mediqueue/common/metrics.py` — глобальный реестр Prometheus-счётчиков
- `prometheus-fastapi-instrumentator` → `GET /metrics` на api-gateway (без `/api/` префикса)
  автоматически: `http_requests_total{handler, method, status_code}` + гистограмма latency
- `PrometheusServerInterceptor` (grpc_utils/interceptors.py) — оборачивает фактический handler,
  пишет `grpc_server_handled_total{grpc_service, grpc_method, grpc_code}` +
  `grpc_server_handling_seconds` histogram; подключён в `build_grpc_server()`
- `OUTBOX_PROCESSED_TOTAL` / `OUTBOX_FAILED_TOTAL` — инкрементируются в worker.py
- structlog: `_add_request_id` → `_add_trace_id`, ключ `request_id` → `trace_id` в JSON-логах;
  все остальные ключи snake_case (было уже корректно)

### Phase 12 — Docker Compose production-ready + документация ✅

**Цель:** запуск всего стека одной командой.

- `scripts/grpc_healthcheck.py` — Python gRPC health probe (`grpc.health.v1.Health/Check`).
  Используется как HEALTHCHECK для всех gRPC-ролей в Compose.
- `scripts/worker_healthcheck.py` — asyncpg-probe: `SELECT 1 FROM events.outbox LIMIT 1`.
- `Dockerfile` — scripts/ копируется в runtime-образ.
- `docker-compose.yml`:
  - `backend-migrator` — `restart: "no"`, все runtime-роли ждут
    `condition: service_completed_successfully`.
  - gRPC-сервисы (auth/user/schedule/appointment/admin) — HEALTHCHECK через
    `grpc_healthcheck.py 127.0.0.1:50051`.
  - `backend-worker` — HEALTHCHECK через `worker_healthcheck.py`.
  - `x-grpc-healthcheck` YAML-якорь для переиспользования.
- `docker-compose.scale.yml` — добавлен `backend-api-gateway: replicas: 2`;
  комментарий про Envoy ROUND_ROBIN балансировку.
- `README.md` — переработан: секция переменных окружения, таблица health checks,
  таблица масштабирования, секция тестов.
- `docs/architecture.md` — добавлены разделы 13 (Prometheus метрики) и 14 (health checks);
  раздел 12 переименован в trace_id.

---

## Вне скоупа (Phase 0–12)

- **Sidecar Envoy** — см. ADR 0002, возможен после Phase 12
- **Kubernetes / Helm** — за пределами курсовой
- **Фронтенд** — отдельное приложение (`apps/frontend/`)
