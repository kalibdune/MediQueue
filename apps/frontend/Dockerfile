# syntax=docker/dockerfile:1.7
# =============================================================================
# MediQueue frontend — multi-stage build, статика отдаётся nginx.
# =============================================================================

# ----- 1) Build stage -----
FROM node:20-alpine AS builder

WORKDIR /app

# Кешируем установку зависимостей
COPY package.json package-lock.json* ./
RUN npm ci --prefer-offline --no-audit

# Сборка
COPY . .
RUN npm run build

# ----- 2) Runtime: nginx с собранной статикой -----
FROM nginx:1.27-alpine AS runtime

# Конфиг nginx для SPA: history fallback, gzip
COPY nginx.conf /etc/nginx/conf.d/default.conf

# Статика
COPY --from=builder /app/dist /usr/share/nginx/html

# nginx сам слушает 80
EXPOSE 80

HEALTHCHECK --interval=10s --timeout=3s --start-period=5s --retries=3 \
    CMD wget --quiet --spider http://localhost/ || exit 1

CMD ["nginx", "-g", "daemon off;"]
