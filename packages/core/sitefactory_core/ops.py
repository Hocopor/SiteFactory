from __future__ import annotations

import json
import os
from pathlib import Path
from sqlalchemy import text

from .config import get_settings
from .models import AuditLog, Deployment, Project, Run, RunJob


def collect_metrics(db) -> dict:
    settings = get_settings()
    project_count = db.query(Project).count()
    run_count = db.query(Run).count()
    jobs_queued = db.query(RunJob).filter(RunJob.status == 'queued').count()
    jobs_processing = db.query(RunJob).filter(RunJob.status == 'processing').count()
    failed_runs = db.query(Run).filter(Run.status == 'FAILED_NEEDS_OPERATOR').count()
    deployments = db.query(Deployment).count()
    latest_audit = db.query(AuditLog).order_by(AuditLog.id.desc()).first()
    storage = settings.storage_path
    stat = os.statvfs(storage)
    free_bytes = stat.f_bavail * stat.f_frsize
    total_bytes = stat.f_blocks * stat.f_frsize
    return {
        'projects': project_count,
        'runs': run_count,
        'jobs_queued': jobs_queued,
        'jobs_processing': jobs_processing,
        'failed_runs': failed_runs,
        'deployments': deployments,
        'storage_total_bytes': total_bytes,
        'storage_free_bytes': free_bytes,
        'latest_audit_at': latest_audit.created_at.isoformat() if latest_audit else None,
        'warn': {
            'queue_backlog': jobs_queued >= settings.queue_backlog_warn_threshold,
            'failed_runs': failed_runs >= settings.failed_runs_warn_threshold,
        },
    }


def check_database(db) -> bool:
    try:
        db.execute(text('select 1'))
        return True
    except Exception:
        return False


def list_backups() -> list[dict]:
    settings = get_settings()
    manifests = sorted(settings.backup_path.glob('backup_*.json'), reverse=True)
    results = []
    for manifest in manifests[:20]:
        try:
            data = json.loads(manifest.read_text(encoding='utf-8'))
            data['manifest_path'] = str(manifest)
            results.append(data)
        except Exception:
            continue
    return results


def load_runbook_docs(root: Path) -> dict[str, str]:
    docs = {}
    docs_dir = root / 'docs'
    for name in ['INSTALL.md', 'UPGRADE.md', 'OPERATOR_GUIDE.md', 'USER_GUIDE.md', 'BETA_SCENARIOS.md', 'RELEASE_CHECKLIST.md']:
        path = docs_dir / name
        if path.exists():
            docs[name] = path.read_text(encoding='utf-8')
    return docs
