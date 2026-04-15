# Install

1. Подготовить Ubuntu 24, Docker и Docker Compose.
2. Скопировать проект на сервер.
3. Выполнить `bash scripts/bootstrap.sh`.
4. Заполнить `.env`.
5. Поднять базы: `docker compose up -d postgres redis`.
6. Выполнить миграции: `docker compose --profile ops run --rm migrate`.
7. Поднять стек: `docker compose up --build -d`.
8. Проверить `/health`, `/ready`, `/admin`.
9. При необходимости выполнить `docker compose --profile ops run --rm diagnostics`.

Для production желательно сразу заполнить GitHub, Cloudflare и VK секреты.
