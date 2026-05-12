# mediqueue-frontend

React + TypeScript + Vite + AntD + TanStack Query.

## Локальная разработка через контейнеры

```bash
# Из корня репозитория
podman compose up frontend
# Откроется на http://localhost (через Envoy edge)
```

## Локальная разработка с hot reload (если установлен Node 20)

```bash
cd apps/frontend
npm install
npm run dev
# http://localhost:5173 (vite proxy на /api и /ws → http://localhost)
```

## Скрипты

| Команда | Назначение |
|---|---|
| `npm run dev` | dev-сервер с hot reload |
| `npm run build` | production build → `dist/` |
| `npm run preview` | предпросмотр собранного build |
| `npm run typecheck` | `tsc --noEmit` |
| `npm run lint` | eslint |
| `npm run format` | prettier |

## Архитектура

- `src/api/` — клиенты REST (axios-инстанс, типизированные функции).
- `src/ws/` — WebSocket-клиент с reconnect и backoff.
- `src/pages/` — страницы (auth, doctors, booking, my-appointments,
  doctor-cabinet, admin).
- `src/components/` — переиспользуемые компоненты.
- `src/hooks/` — TanStack Query-хуки и общие хуки.
- `src/routes/` — конфигурация роутера и guard-ы по ролям.
- `src/store/` — клиентский state (auth context, минимум).
- `src/types/` — общие типы.
- `src/utils/` — утилиты.
