# ADR 0002: Sidecar Envoy — отложено

- Статус: отложено
- Дата: 2026-05-12

## Контекст

В отдельном документе (`mediqueue_sidecar_envoy_transition.md`) рассмотрен
переход на sidecar-модель Envoy: каждый runtime-сервис разворачивается как
пара контейнеров `app + envoy`, и всё межсервисное взаимодействие идёт
через локальный sidecar.

Sidecar-модель приближает архитектуру к service mesh без Kubernetes
и Istio, но усложняет docker-compose: масштабируемые пары контейнеров,
дублирование конфигов на каждый сервис, отдельные listeners на inbound
и outbound.

## Решение

На первом этапе используется **centralized Envoy**:

- `envoy-edge` — внешний трафик (REST, WebSocket, статика);
- `envoy-internal` — gRPC-routing между runtime-ролями.

Sidecar-модель **отложена** как возможное развитие проекта.

## Последствия

- проще docker-compose, понятнее для защиты;
- меньше дублирующих конфигов Envoy;
- сохраняется демонстрация всех ключевых возможностей Envoy
  (routing, balancing, retries, timeouts, health checks, circuit breakers,
  request_id propagation, access logs);
- для перехода на sidecar потребуется изменить только адреса в env
  (`*_SERVICE_GRPC_URL → localhost:15xxx`) и добавить sidecar-контейнеры
  с конфигами `infra/envoy/sidecars/*.yaml` — код приложения не меняется.

## Когда вернуться

- если останется время после Фаз 0–12;
- если для демонстрации потребуется показать mTLS между сервисами;
- если будет переход на Kubernetes.
