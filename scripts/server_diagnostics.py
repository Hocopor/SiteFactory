from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from packages.core.sitefactory_core.config import get_settings
from packages.core.sitefactory_core.db import SessionLocal, init_db
from packages.core.sitefactory_core.ops import check_database, collect_metrics, list_backups, load_runbook_docs


def main() -> None:
    init_db()
    settings = get_settings()
    with SessionLocal() as db:
        payload = {
            'app_version': settings.app_version,
            'database_ok': check_database(db),
            'metrics': collect_metrics(db),
            'backups': list_backups()[:5],
            'docs': sorted(load_runbook_docs(ROOT).keys()),
        }
    print(json.dumps(payload, ensure_ascii=False, indent=2))


if __name__ == '__main__':
    main()
