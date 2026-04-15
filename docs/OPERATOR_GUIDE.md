# Operator Guide

Основные команды:
- `docker compose logs -f api orchestrator stt`
- `docker compose --profile ops run --rm diagnostics`
- `docker compose --profile ops run --rm backup`
- `python scripts/restore_backup.py <manifest>`

Основные точки API:
- `/metrics`
- `/ops/diagnostics`
- `/ops/backups`
- `/ops/audit-logs`
- `/ops/runbooks`

Если run застрял:
1. Посмотреть `/runs/{id}/events`.
2. Посмотреть `/ops/diagnostics`.
3. Если run terminal и исправлен — вызвать retry.
4. Если production сломан — выполнить rollback.

Если Cloudflare не обновился:
1. Проверить generated config.
2. Проверить токены в `.env`.
3. Перезапустить `cloudflared` profile.
