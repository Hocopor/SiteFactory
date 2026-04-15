from __future__ import annotations

import json
from pathlib import Path

REQUIRED = [
    'README.md',
    '.env.example',
    'apps/api/main.py',
    'services/orchestrator/main.py',
    'scripts/bootstrap.sh',
    'scripts/backup_all.py',
    'scripts/restore_backup.py',
    'scripts/server_diagnostics.py',
    'docs/INSTALL.md',
    'docs/UPGRADE.md',
    'docs/OPERATOR_GUIDE.md',
    'docs/USER_GUIDE.md',
    'docs/BETA_SCENARIOS.md',
    'docs/RELEASE_CHECKLIST.md',
]


def main() -> None:
    root = Path(__file__).resolve().parents[1]
    results = {}
    for item in REQUIRED:
        results[item] = (root / item).exists()
    print(json.dumps(results, ensure_ascii=False, indent=2))
    if not all(results.values()):
        raise SystemExit(1)


if __name__ == '__main__':
    main()
