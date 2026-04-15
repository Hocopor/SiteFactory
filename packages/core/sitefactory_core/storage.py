from pathlib import Path
from .config import get_settings


def ensure_project_dirs(project_slug: str) -> dict[str, Path]:
    settings = get_settings()
    root = settings.storage_path / 'projects' / project_slug
    paths = {
        'root': root,
        'repo': root / 'repo',
        'assets': root / 'assets',
        'state': root / 'state',
        'worktrees': root / 'worktrees',
        'builds_preview': root / 'builds' / 'preview',
        'builds_production': root / 'builds' / 'production',
        'public_preview': settings.storage_path / 'public' / 'preview' / project_slug,
        'public_production': settings.storage_path / 'public' / 'production' / project_slug,
        'logs': root / 'logs',
    }
    for path in paths.values():
        path.mkdir(parents=True, exist_ok=True)
    return paths
