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

---

## Предстоит

### Phase 8 — Integration tests
**Цель:** покрыть критичные пути с реальными PG + Redis.

Инструмент: `pytest` + `testcontainers-python`.

- `tests/integration/test_book_appointment.py` — полный booking flow:
  create specialty → create doctor → create schedule → generate slots → book →
  verify outbox row → verify slot reserved
- `tests/integration/test_anti_double_booking.py` — конкурентные запросы
  на один слот: только один должен успешно забронировать
- `tests/integration/test_outbox_processor.py` — worker публикует в Redis,
  mock-subscriber получает сообщение

### Phase 9 — Unit tests
**Цель:** покрыть use cases и domain-логику без БД.

- `tests/unit/test_auth_use_cases.py` — RegisterUseCase, LoginUseCase (mock repo)
- `tests/unit/test_appointment_use_cases.py` — BookAppointment idempotency,
  CancelAppointment state machine
- `tests/unit/test_generate_slots.py` — граничные случаи: расписание короче
  слота, ровно кратно, не кратно
- Покрытие цели: ≥ 70 % по `application/` слоям

### Phase 10 — API / Contract tests
**Цель:** E2E через живой api-gateway + моки gRPC-сервисов.

- `tests/api/test_auth_endpoints.py` — POST /api/auth/register, /login, /me
- `tests/api/test_booking_flow.py` — полный сценарий через HTTP
- `tests/contract/test_proto_contracts.py` — проверка совместимости proto-файлов
  (grpc_reflection или прямая загрузка дескрипторов)

### Phase 11 — Observability
**Цель:** метрики и трассировка для production.

- Prometheus метрики (`prometheus-fastapi-instrumentator`):
  - `http_requests_total{method, endpoint, status}` — api-gateway
  - `grpc_server_handled_total{service, method, code}` — gRPC interceptor
  - `outbox_events_processed_total`, `outbox_events_failed_total` — worker
- `GET /metrics` — эндпоинт для Prometheus scrape (без `/api/` префикса)
- structlog: убедиться что все ключи snake_case, добавить `trace_id` из
  `X-Request-ID` в контекст каждого запроса (уже частично сделано в middleware)

### Phase 12 — Docker Compose production-ready + документация
**Цель:** запуск всего стека одной командой.

- `docker-compose.yml` — health checks для каждой роли:
  - `migrator` → depends_on: postgres (condition: healthy)
  - gRPC-сервисы → `grpc_health_probe` или HTTP /healthz через Envoy
  - `worker` → custom check (SELECT 1 FROM events.outbox LIMIT 1)
- `docker-compose.scale.yml` — горизонтальное масштабирование api-gateway
  и appointment-service (2 реплики), Envoy балансировка ROUND_ROBIN
- `README.md` — пополнить: схема взаимодействия сервисов, переменные окружения,
  инструкция запуска demo-стека
- `docs/architecture.md` — финальное описание: ADL (Architecture Decision Log),
  схема данных, gRPC-контракты, flow бронирования

---

## Вне скоупа (Phase 0–12)

- **Sidecar Envoy** — см. ADR 0002, возможен после Phase 12
- **Kubernetes / Helm** — за пределами курсовой
- **Фронтенд** — отдельное приложение (`apps/frontend/`)
