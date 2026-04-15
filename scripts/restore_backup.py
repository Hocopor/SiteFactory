from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import tarfile
from pathlib import Path
from urllib.parse import urlparse

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from packages.core.sitefactory_core.config import get_settings


def restore_sqlite(target_db: Path, source_backup: Path) -> None:
    target_db.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(source_backup, target_db)


def restore_postgres(db_url: str, source_backup: Path) -> None:
    parsed = urlparse(db_url.replace('+psycopg2', ''))
    env = os.environ.copy()
    if parsed.password:
        env['PGPASSWORD'] = parsed.password
    cmd = [
        'psql',
        '-h', parsed.hostname or 'localhost',
        '-p', str(parsed.port or 5432),
        '-U', parsed.username or 'postgres',
        '-d', parsed.path.lstrip('/'),
        '-f', str(source_backup),
    ]
    subprocess.run(cmd, check=True, env=env)


def main() -> None:
    if len(sys.argv) != 2:
        raise SystemExit('Usage: python scripts/restore_backup.py <backup-manifest.json>')
    manifest_path = Path(sys.argv[1]).resolve()
    manifest = json.loads(manifest_path.read_text(encoding='utf-8'))
    settings = get_settings()

    db_backup = Path(manifest['database_backup'])
    if settings.database_url.startswith('sqlite'):
        db_target = Path(settings.database_url.replace('sqlite:///', '', 1))
        restore_sqlite(db_target, db_backup)
    else:
        restore_postgres(settings.database_url, db_backup)

    storage_archive = Path(manifest['storage_archive'])
    if settings.storage_path.exists():
        shutil.rmtree(settings.storage_path)
    settings.storage_path.mkdir(parents=True, exist_ok=True)
    with tarfile.open(storage_archive, 'r:gz') as tar:
        tar.extractall(settings.storage_path.parent)

    print(json.dumps({'ok': True, 'restored_from': str(manifest_path)}, ensure_ascii=False))


if __name__ == '__main__':
    main()
