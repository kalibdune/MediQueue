# Соответствие 12-factor methodology

Документ описывает, как MediQueue Clinic Platform закрывает каждый из
двенадцати факторов из <https://12factor.net/>.

| # | Фактор | Реализация в проекте |
|---|---|---|
| I  | **Codebase** — одна кодовая база на приложение, много deploys | Один git-репозиторий `mediqueue`. Все backend-роли живут в `apps/backend`. Один frontend в `apps/frontend`. |
| II | **Dependencies** — явно декларировать и изолировать зависимости | Backend: `apps/backend/pyproject.toml` + `poetry.lock`. Frontend: `apps/frontend/package.json` + `package-lock.json`. Сборка через multi-stage Dockerfile, итоговый образ не зависит от хоста. |
| III | **Config** — конфигурация в окружении | Все настройки читаются из env (`mediqueue/config/settings.py`). `.env.example` в репо, `.env` — нет. Один image работает в dev/staging/prod без пересборки. |
| IV | **Backing services** — БД, кэш, очереди как attached resources | PostgreSQL и Redis подключаются по URL из env. Замена managed-варианта на контейнер требует только изменения `DATABASE_URL` / `REDIS_URL`. |
| V  | **Build, release, run** — строгое разделение этапов | Build: `make build` вызывает `docker compose build`, результат — иммутабельный backend-образ. Release: образ + env-файл (`.env`). Run: `docker compose up` запускает release. Образ ни разу не пересобирается на стадии release/run. Deploy-скрипт для продакшена — `infra/scripts/deploy.sh`. |
| VI | **Processes** — приложение как один или больше stateless-процессов | Каждая runtime-роль stateless. Состояние хранится в PostgreSQL и Redis. WebSocket-соединения держит notification-service, но событийная модель через Redis Pub/Sub позволяет независимым инстансам обслуживать любых клиентов. |
| VII | **Port binding** — экспорт сервисов через port binding | Каждая роль слушает порт из env (`HTTP_PORT`, `GRPC_PORT`). Сервисы не зависят от внешнего веб-сервера — Envoy подключается извне. |
| VIII | **Concurrency** — масштабирование процессной моделью | `podman compose up --scale backend-appointment-service=3` запускает три инстанса одной роли. Envoy балансирует. Worker, notification, api-gateway масштабируются независимо. |
| IX | **Disposability** — быстрый старт и корректное завершение | Graceful shutdown: api-gateway и gRPC-сервисы перестают принимать новые запросы по SIGTERM, дожидаются обработки текущих, закрывают соединения с БД и Redis. Cold start < 3 секунд для всех ролей. |
| X  | **Dev/prod parity** — минимизировать различия между средами | Одинаковые версии PostgreSQL 16, Redis 7, Envoy 1.31 в dev/staging/prod. Один и тот же image. Различаются только env-переменные. |
| XI | **Logs** — логи как event streams | Все процессы пишут JSON-логи в stdout/stderr через structlog. Никаких файлов внутри контейнера. Сбор логов — задача оркестратора или агрегатора. |
| XII | **Admin processes** — администраторские задачи как одноразовые процессы | `SERVICE_ROLE=migrator`, `seed`, `create-admin` запускаются как one-off контейнеры из того же образа: `podman compose run --rm migrator`. Не нужно `exec` внутрь работающего контейнера. |

## Карта файлов

| Фактор | Где смотреть |
|---|---|
| I | `.git/`, корень репозитория |
| II | [apps/backend/pyproject.toml](../apps/backend/pyproject.toml), [apps/frontend/package.json](../apps/frontend/package.json), [apps/backend/Dockerfile](../apps/backend/Dockerfile) |
| III | [.env.example](../.env.example), [apps/backend/mediqueue/config/settings.py](../apps/backend/mediqueue/config/settings.py) |
| IV | [docker-compose.yml](../docker-compose.yml) — секции `postgres`, `redis` |
| V | [Makefile](../Makefile) (`make build`), [infra/scripts/deploy.sh](../infra/scripts/deploy.sh) |
| VI | [apps/backend/mediqueue/runtime/](../apps/backend/mediqueue/runtime/) |
| VII | [apps/backend/mediqueue/config/settings.py](../apps/backend/mediqueue/config/settings.py), `HTTP_PORT`/`GRPC_PORT` |
| VIII | [docker-compose.scale.yml](../docker-compose.scale.yml) |
| IX | [apps/backend/mediqueue/common/lifecycle.py](../apps/backend/mediqueue/common/lifecycle.py) |
| X | [docker-compose.yml](../docker-compose.yml) — зафиксированы версии образов (`postgres:16-alpine`, `redis:7-alpine`, `envoyproxy/envoy:v1.31-latest`); те же теги используются в dev, staging и prod через один и тот же `.env`-файл. |
| XI | [apps/backend/mediqueue/common/logging/](../apps/backend/mediqueue/common/logging/) |
| XII | [apps/backend/mediqueue/runtime/](../apps/backend/mediqueue/runtime/) (`migrator.py`, `seed.py`, `create_admin.py`), [Makefile](../Makefile) (`make migrate`, `make seed`, `make create-admin`) |
