# mediqueue-backend

Единое backend-приложение MediQueue. Один Docker-образ запускается в разных
ролях через переменную `SERVICE_ROLE` или argv.

## Локальная разработка

Зависимости устанавливаются и запускаются **внутри контейнеров**. Поэтому
от хоста нужен только `podman` (или `docker`) и `git`.

```bash
# Сборка образа
podman build -t mediqueue/backend:dev apps/backend

# Запуск конкретной роли (нужны живые postgres/redis рядом, см. docker-compose.yml)
podman run --rm \
  --env-file .env \
  -e SERVICE_ROLE=api-gateway \
  -p 8000:8000 \
  mediqueue/backend:dev
```

Если поднята вся compose:

```bash
podman compose up backend-api-gateway
podman compose run --rm migrator
podman compose run --rm seed
podman compose run --rm create-admin
```

## Запуск роли локально (если установлены Python 3.12 и Poetry)

```bash
poetry install
poetry run python -m mediqueue.main api-gateway
# или
SERVICE_ROLE=worker poetry run python -m mediqueue.main
```

## Тесты

```bash
poetry run pytest                       # все
poetry run pytest -m unit               # только unit
poetry run pytest -m integration        # требует PG/Redis (testcontainers)
poetry run pytest --cov=mediqueue       # с покрытием
```

## Линт и тайпчек

```bash
poetry run ruff check .
poetry run ruff format --check .
poetry run mypy mediqueue
poetry run lint-imports                 # проверка границ модулей
```

## Структура

См. [docs/architecture.md](../../docs/architecture.md).
