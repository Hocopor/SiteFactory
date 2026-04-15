# Monitoring

В v6 добавлен `/metrics` JSON endpoint и `/ops/diagnostics`.

Для внешнего мониторинга можно подключить:
- uptime checks на `/health` и `/ready`
- log shipping из Docker
- опрос `/metrics` для queue backlog и failed runs

Простейший production вариант: Uptime Kuma + Grafana/Prometheus с кастомным JSON exporter.
