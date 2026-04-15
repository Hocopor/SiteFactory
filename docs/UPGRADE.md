# Upgrade

1. Сделать backup: `docker compose --profile ops run --rm backup`.
2. Остановить только API/orchestrator при необходимости: `docker compose stop api orchestrator`.
3. Обновить код проекта.
4. Прогнать `python scripts/release_check.py`.
5. Выполнить миграции: `docker compose --profile ops run --rm migrate`.
6. Перезапустить сервисы: `docker compose up --build -d api orchestrator stt`.
7. Проверить `docker compose --profile ops run --rm diagnostics`.
8. При проблеме — выполнить restore по последнему backup manifest.
