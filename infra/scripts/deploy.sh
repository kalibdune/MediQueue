#!/usr/bin/env bash
# =============================================================================
# Простой скрипт деплоя MediQueue на сервер.
# Предполагает, что на сервере установлен docker + docker compose v2,
# а репозиторий уже склонирован.
#
# Использование:
#   ./infra/scripts/deploy.sh           # обычный деплой
#   ./infra/scripts/deploy.sh --seed    # дополнительно прогнать seed
# =============================================================================
set -euo pipefail

REPO_DIR="${REPO_DIR:-$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)}"
ENV_FILE="${ENV_FILE:-${REPO_DIR}/.env.prod}"
COMPOSE_FILE="${REPO_DIR}/infra/compose/docker-compose.prod.yml"

cd "${REPO_DIR}"

if [[ ! -f "${ENV_FILE}" ]]; then
    echo "ERROR: ${ENV_FILE} не найден. Скопируй .env.example и заполни значения." >&2
    exit 1
fi

echo "==> Pull свежих образов"
docker compose --env-file "${ENV_FILE}" -f "${COMPOSE_FILE}" pull

echo "==> Запуск миграций (one-off)"
docker compose --env-file "${ENV_FILE}" -f "${COMPOSE_FILE}" \
    --profile tools run --rm migrator

if [[ "${1:-}" == "--seed" ]]; then
    echo "==> Сид тестовых данных"
    docker compose --env-file "${ENV_FILE}" -f "${COMPOSE_FILE}" \
        --profile tools run --rm seed
fi

echo "==> Создание/обновление администратора (идемпотентно)"
docker compose --env-file "${ENV_FILE}" -f "${COMPOSE_FILE}" \
    --profile tools run --rm create-admin

echo "==> Обновление основного стека"
docker compose --env-file "${ENV_FILE}" -f "${COMPOSE_FILE}" up -d --remove-orphans

echo "==> Готово. Статус:"
docker compose --env-file "${ENV_FILE}" -f "${COMPOSE_FILE}" ps
