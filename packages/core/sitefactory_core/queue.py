from __future__ import annotations

from datetime import datetime, timedelta
from typing import Optional

from sqlalchemy.orm import Session

from .models import ProjectLock, Run, RunJob


LOCK_TTL_MINUTES = 20


def enqueue_run(db: Session, run: Run, queue_name: str = 'orchestrator') -> RunJob:
    job = RunJob(run_id=run.id, project_id=run.project_id, queue_name=queue_name, status='queued', available_at=datetime.utcnow())
    db.add(job)
    db.commit()
    db.refresh(job)
    return job


def get_active_job_for_run(db: Session, run_id: int) -> Optional[RunJob]:
    return db.query(RunJob).filter(RunJob.run_id == run_id, RunJob.status.in_(['queued', 'processing'])).order_by(RunJob.id.desc()).first()


def claim_next_job(db: Session, queue_name: str = 'orchestrator') -> Optional[RunJob]:
    now = datetime.utcnow()
    jobs = db.query(RunJob).filter(
        RunJob.queue_name == queue_name,
        RunJob.status == 'queued',
        RunJob.available_at <= now,
    ).order_by(RunJob.priority.desc(), RunJob.id.asc()).all()
    for job in jobs:
        if not acquire_project_lock(db, job.project_id, f'run:{job.run_id}'):
            continue
        job.status = 'processing'
        job.started_at = now
        job.locked_until = now + timedelta(minutes=LOCK_TTL_MINUTES)
        db.commit()
        db.refresh(job)
        return job
    return None


def mark_job_done(db: Session, job: RunJob) -> None:
    job.status = 'done'
    job.finished_at = datetime.utcnow()
    release_project_lock(db, job.project_id, f'run:{job.run_id}')
    db.commit()


def mark_job_retry(db: Session, job: RunJob, delay_seconds: int = 5) -> None:
    job.status = 'queued'
    job.available_at = datetime.utcnow() + timedelta(seconds=max(delay_seconds, 1))
    job.locked_until = None
    job.started_at = None
    release_project_lock(db, job.project_id, f'run:{job.run_id}')
    db.commit()


def mark_job_failed(db: Session, job: RunJob, error_message: str = '') -> None:
    job.status = 'failed'
    job.error_message = error_message[:4000]
    job.finished_at = datetime.utcnow()
    release_project_lock(db, job.project_id, f'run:{job.run_id}')
    db.commit()


def acquire_project_lock(db: Session, project_id: int, owner: str) -> bool:
    lock = db.query(ProjectLock).filter_by(project_id=project_id).first()
    now = datetime.utcnow()
    expires = now + timedelta(minutes=LOCK_TTL_MINUTES)
    if lock and lock.locked_until and lock.locked_until > now and lock.lock_owner != owner:
        return False
    if not lock:
        lock = ProjectLock(project_id=project_id, lock_owner=owner, locked_until=expires)
        db.add(lock)
    else:
        lock.lock_owner = owner
        lock.locked_until = expires
    db.commit()
    return True


def release_project_lock(db: Session, project_id: int, owner: str | None = None) -> None:
    lock = db.query(ProjectLock).filter_by(project_id=project_id).first()
    if not lock:
        return
    if owner and lock.lock_owner != owner:
        return
    lock.lock_owner = ''
    lock.locked_until = None
    db.commit()
