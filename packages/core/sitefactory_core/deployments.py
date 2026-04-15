from __future__ import annotations

import json
import shutil
from datetime import datetime
from pathlib import Path

from sqlalchemy.orm import Session

from .models import Deployment, Project, Run
from .storage import ensure_project_dirs


def write_deployment_manifest(project: Project, environment: str, run: Run, artifact_path: Path, git_ref: str, url: str) -> Path:
    dirs = ensure_project_dirs(project.slug)
    manifest_dir = dirs['state'] / 'deployments'
    manifest_dir.mkdir(parents=True, exist_ok=True)
    manifest_path = manifest_dir / f'{environment}_{run.id}.json'
    manifest = {
        'project_id': project.id,
        'project_slug': project.slug,
        'run_id': run.id,
        'environment': environment,
        'artifact_path': str(artifact_path),
        'git_ref': git_ref,
        'url': url,
        'created_at': datetime.utcnow().isoformat(),
    }
    manifest_path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding='utf-8')
    return manifest_path


def perform_rollback(db: Session, project: Project) -> Deployment | None:
    current_live = db.query(Deployment).filter_by(project_id=project.id, environment='production').order_by(Deployment.id.desc()).first()
    previous = db.query(Deployment).filter(
        Deployment.project_id == project.id,
        Deployment.environment == 'production',
        Deployment.status.in_(['live', 'rolled_back_source'])
    ).order_by(Deployment.id.desc()).offset(1).first()
    if not previous:
        return None
    dirs = ensure_project_dirs(project.slug)
    source = Path(previous.artifact_path)
    target = dirs['public_production']
    if not source.exists():
        return None
    if target.exists():
        shutil.rmtree(target)
    shutil.copytree(source, target)
    rollback = Deployment(
        project_id=project.id,
        run_id=current_live.run_id if current_live else previous.run_id,
        environment='production',
        url=previous.url,
        artifact_path=str(target),
        git_ref=previous.git_ref,
        status='live',
    )
    if current_live:
        current_live.status = 'rolled_back_source'
    project.current_production_url = previous.url
    db.add(rollback)
    db.commit()
    db.refresh(rollback)
    return rollback
