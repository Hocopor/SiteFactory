from .db import init_db


def run_migrations() -> None:
    """Minimal migration hook for dev/bootstrap; Alembic scripts are shipped separately."""
    init_db()
