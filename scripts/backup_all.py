from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import tarfile
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlparse

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from packages.core.sitefactory_core.config import get_settings


def backup_sqlite(db_url: str, target: Path) -> None:
    if db_url.startswith('sqlite:///'):
        source = Path(db_url.replace('sqlite:///', '', 1))
    elif db_url.startswith('sqlite:////'):
        source = Path('/' + db_url.replace('sqlite:////', '', 1))
    else:
        raise RuntimeError('unsupported sqlite url')
    if source.exists():
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(source, target)


def backup_postgres(db_url: str, target: Path) -> None:
    parsed = urlparse(db_url.replace('+psycopg2', ''))
    env = os.environ.copy()
    if parsed.password:
        env['PGPASSWORD'] = parsed.password
    cmd = [
        'pg_dump',
        '-h', parsed.hostname or 'localhost',
        '-p', str(parsed.port or 5432),
        '-U', parsed.username or 'postgres',
        '-d', parsed.path.lstrip('/'),
        '-f', str(target),
    ]
    subprocess.run(cmd, check=True, env=env)


def main() -> None:
    settings = get_settings()
    timestamp = datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ')
    backup_dir = settings.backup_path / f'backup_{timestamp}'
    backup_dir.mkdir(parents=True, exist_ok=True)

    db_target = backup_dir / ('database.sql' if 'postgresql' in settings.database_url else 'sitefactory.db')
    if settings.database_url.startswith('sqlite'):
        backup_sqlite(settings.database_url, db_target)
    else:
        backup_postgres(settings.database_url, db_target)

    storage_archive = backup_dir / 'storage.tar.gz'
    with tarfile.open(storage_archive, 'w:gz') as tar:
        tar.add(settings.storage_path, arcname='storage')

    manifest = {
        'created_at': timestamp,
        'backup_dir': str(backup_dir),
        'database_backup': str(db_target),
        'storage_archive': str(storage_archive),
        'database_url_driver': settings.database_url.split(':', 1)[0],
    }
    manifest_path = settings.backup_path / f'backup_{timestamp}.json'
    manifest_path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding='utf-8')
    print(json.dumps({'ok': True, **manifest}, ensure_ascii=False))


if __name__ == '__main__':
    main()
