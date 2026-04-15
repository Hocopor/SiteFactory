# Release Checklist

- [ ] `.env` заполнен и проверен
- [ ] `python scripts/release_check.py` зелёный
- [ ] backup создан
- [ ] миграции применены
- [ ] `/health` зелёный
- [ ] `/ready` зелёный
- [ ] `/metrics` без warn по backlog/failed
- [ ] web-admin открывается
- [ ] mobile login работает
- [ ] STT отвечает
- [ ] preview deploy работает
- [ ] production deploy работает
- [ ] rollback проверен
- [ ] beta scenarios пройдены
