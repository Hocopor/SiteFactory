from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from packages.core.sitefactory_core.config import get_settings


def main() -> None:
    settings = get_settings()
    required = {
        'admin_password': bool(settings.admin_password.strip()),
        'database_url': bool(settings.database_url.strip()),
        'storage_root': bool(str(settings.storage_path)),
        'backup_root': bool(str(settings.backup_path)),
    }
    optional_prod = {
        'github': bool(settings.github_pat or (settings.github_app_id and settings.github_installation_id)),
        'cloudflare': bool(settings.cloudflare_api_token and settings.cloudflare_zone_id and settings.cloudflare_tunnel_id),
        'vk': bool(settings.vk_access_token and settings.vk_secret_token),
        'deepseek': bool(settings.deepseek_api_key),
    }
    print(json.dumps({'required': required, 'optional_prod': optional_prod}, ensure_ascii=False, indent=2))
    if not all(required.values()):
        raise SystemExit(1)


if __name__ == '__main__':
    main()
