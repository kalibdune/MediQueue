COMPOSE      := podman compose
COMPOSE_SCALE := $(COMPOSE) -f docker-compose.yml -f docker-compose.scale.yml
BACKEND_DIR  := apps/backend
POETRY       := $(HOME)/.local/bin/poetry

.DEFAULT_GOAL := help

.PHONY: help
help:
	@awk 'BEGIN{FS=":.*##"} /^[a-zA-Z_-]+:.*##/{printf "  \033[36m%-22s\033[0m %s\n",$$1,$$2}' $(MAKEFILE_LIST)

# =============================================================================
# Стек
# =============================================================================

.PHONY: up
up: ## Поднять весь стек (сборка при необходимости)
	$(COMPOSE) up --build

.PHONY: up-d
up-d: ## Поднять весь стек в фоне
	$(COMPOSE) up --build -d

.PHONY: down
down: ## Остановить стек (данные сохраняются)
	$(COMPOSE) down

.PHONY: down-v
down-v: ## Остановить стек и удалить тома (сброс данных)
	$(COMPOSE) down -v

.PHONY: restart
restart: ## Перезапустить все сервисы
	$(COMPOSE) restart

.PHONY: scale
scale: ## Поднять стек с масштабированием (api×2, appointment×3, notification×2, worker×2)
	$(COMPOSE_SCALE) up --build -d

.PHONY: build
build: ## Пересобрать образ backend (без запуска)
	$(COMPOSE) build backend-api-gateway

# =============================================================================
# Одноразовые задачи (запускаются после up)
# =============================================================================

.PHONY: migrate
migrate: ## Применить миграции Alembic (alembic upgrade head)
	$(COMPOSE) run --rm backend-migrator

.PHONY: seed
seed: ## Загрузить тестовые фикстуры
	$(COMPOSE) run --rm seed

.PHONY: create-admin
create-admin: ## Создать администратора (из INITIAL_ADMIN_* в .env)
	$(COMPOSE) run --rm create-admin

.PHONY: setup
setup: seed create-admin ## Сиды + создание администратора за один шаг

# =============================================================================
# Логи
# =============================================================================

.PHONY: logs
logs: ## Логи всех сервисов (follow)
	$(COMPOSE) logs -f

.PHONY: logs-gw
logs-gw: ## Логи api-gateway
	$(COMPOSE) logs -f backend-api-gateway

.PHONY: logs-appt
logs-appt: ## Логи appointment-service
	$(COMPOSE) logs -f backend-appointment-service

.PHONY: logs-worker
logs-worker: ## Логи worker
	$(COMPOSE) logs -f backend-worker

# =============================================================================
# Тесты
# =============================================================================

.PHONY: test
test: ## Все тесты (unit + integration + api + contract)
	cd $(BACKEND_DIR) && PATH="$(HOME)/.local/bin:$$PATH" $(POETRY) run pytest

.PHONY: test-unit
test-unit: ## Unit-тесты (без Docker, ~0.75 с)
	cd $(BACKEND_DIR) && PATH="$(HOME)/.local/bin:$$PATH" $(POETRY) run pytest -m unit -v

.PHONY: test-integration
test-integration: ## Integration-тесты (testcontainers PG + Redis)
	cd $(BACKEND_DIR) && PATH="$(HOME)/.local/bin:$$PATH" $(POETRY) run pytest -m integration -v

.PHONY: test-api
test-api: ## API-тесты (httpx ASGITransport, без сети)
	cd $(BACKEND_DIR) && PATH="$(HOME)/.local/bin:$$PATH" $(POETRY) run pytest tests/api -v

.PHONY: test-contract
test-contract: ## Контрактные тесты (proto ↔ stubs ↔ клиенты)
	cd $(BACKEND_DIR) && PATH="$(HOME)/.local/bin:$$PATH" $(POETRY) run pytest tests/contract -v

.PHONY: test-cov
test-cov: ## Unit-тесты с отчётом coverage
	cd $(BACKEND_DIR) && PATH="$(HOME)/.local/bin:$$PATH" $(POETRY) run pytest -m unit \
		--cov=mediqueue/modules \
		--cov-report=term-missing \
		--cov-report=html:coverage_html

# =============================================================================
# Разработка
# =============================================================================

.PHONY: gen-proto
gen-proto: ## Сгенерировать gRPC stubs из .proto файлов
	cd $(BACKEND_DIR) && PATH="$(HOME)/.local/bin:$$PATH" $(POETRY) run pip install --quiet "grpcio-tools~=1.62.0" \
		&& $(POETRY) run python scripts/gen_proto.py \
		&& $(POETRY) run pip uninstall -yq grpcio-tools

.PHONY: lint
lint: ## Запустить ruff + mypy
	cd $(BACKEND_DIR) && PATH="$(HOME)/.local/bin:$$PATH" $(POETRY) run ruff check mediqueue \
		&& $(POETRY) run mypy mediqueue

.PHONY: fmt
fmt: ## Отформатировать код (ruff format)
	cd $(BACKEND_DIR) && PATH="$(HOME)/.local/bin:$$PATH" $(POETRY) run ruff format mediqueue tests

.PHONY: install
install: ## Установить зависимости Python (poetry install)
	cd $(BACKEND_DIR) && PATH="$(HOME)/.local/bin:$$PATH" $(POETRY) install

# =============================================================================
# Утилиты
# =============================================================================

.PHONY: ps
ps: ## Статус контейнеров
	$(COMPOSE) ps

.PHONY: shell
shell: ## Bash внутри api-gateway контейнера
	$(COMPOSE) exec backend-api-gateway bash

.PHONY: psql
psql: ## Подключиться к PostgreSQL
	$(COMPOSE) exec postgres psql -U mediqueue -d mediqueue

.PHONY: redis-cli
redis-cli: ## Открыть redis-cli
	$(COMPOSE) exec redis redis-cli

.PHONY: grafana
grafana: ## Открыть Grafana в браузере
	open http://localhost:3000

.PHONY: prometheus
prometheus: ## Открыть Prometheus в браузере
	open http://localhost:9090
