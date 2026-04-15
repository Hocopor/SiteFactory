# Cloudflared

v2 генерирует итоговый ingress-конфиг в `infra/cloudflared/generated/config.yml`.

Логика такая:
- один Tunnel на весь сервер;
- один API service получает запросы и раздаёт нужный preview/prod сайт по `Host`;
- DNS CNAME для доменов проекта направляется на tunnel hostname;
- `cloudflared` просто маршрутизирует все project hostnames в `http://api:8000`.
