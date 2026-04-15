# Site Factory v6 Prod / Release Candidate

Site Factory v6 — финальная release-candidate версия персональной платформы для одной пользовательницы: создание и редактирование лендингов через mobile app и VK, preview/prod деплой, один Cloudflare Tunnel и операционный слой для безопасной эксплуатации.

## Что добавлено в v6

- monitoring/ops endpoints:
  - `/metrics`
  - `/ops/diagnostics`
  - `/ops/backups`
  - `/ops/audit-logs`
  - `/ops/runbooks`
- audit log критических действий
- backup / restore scripts и backup manifests
- hardening:
  - trusted hosts
  - security headers
  - backup root
  - env validation
- install/upgrade/operator/user docs
- beta scenarios и release checklist
- docker compose profiles для migrate / backup / diagnostics

## Быстрый запуск

```bash
cp .env.example .env
bash scripts/bootstrap.sh
docker compose up -d postgres redis
docker compose --profile ops run --rm migrate
docker compose up --build -d
docker compose --profile ops run --rm diagnostics
```

## Полезные команды

```bash
python scripts/validate_env.py
python scripts/release_check.py
docker compose --profile ops run --rm backup
python scripts/restore_backup.py data/backups/backup_<timestamp>.json
```

## Ops API

- `GET /health`
- `GET /ready`
- `GET /metrics`
- `GET /ops/diagnostics`
- `GET /ops/backups`
- `GET /ops/audit-logs`
- `GET /ops/runbooks`

## Документация

Смотри папку `docs/`:
- `INSTALL.md`
- `UPGRADE.md`
- `OPERATOR_GUIDE.md`
- `USER_GUIDE.md`
- `BETA_SCENARIOS.md`
- `RELEASE_CHECKLIST.md`

## Статус версии

Это release-candidate / prod-ready foundation под персональное использование. Для реального handoff осталось прогнать beta scenarios на реальных сценариях девушки, заполнить боевые секреты и собрать mobile binaries через Expo EAS.
