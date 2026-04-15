from datetime import datetime
from sqlalchemy import Boolean, DateTime, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column
from .db import Base


class User(Base):
    __tablename__ = 'users'
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    username: Mapped[str] = mapped_column(String(120), unique=True, index=True)
    password_hash: Mapped[str] = mapped_column(String(255), default='')
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)


class SessionToken(Base):
    __tablename__ = 'session_tokens'
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey('users.id'), index=True)
    token: Mapped[str] = mapped_column(String(255), unique=True, index=True)
    user_agent: Mapped[str] = mapped_column(String(500), default='')
    ip_address: Mapped[str] = mapped_column(String(120), default='')
    revoked: Mapped[bool] = mapped_column(Boolean, default=False)
    expires_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)


class Project(Base):
    __tablename__ = 'projects'
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    slug: Mapped[str] = mapped_column(String(120), unique=True, index=True)
    title: Mapped[str] = mapped_column(String(255))
    description: Mapped[str] = mapped_column(Text, default='')
    status: Mapped[str] = mapped_column(String(50), default='active')
    primary_domain: Mapped[str] = mapped_column(String(255), default='')
    preview_domain: Mapped[str] = mapped_column(String(255), default='')
    provider_default: Mapped[str] = mapped_column(String(50), default='stub')
    style_preset: Mapped[str] = mapped_column(String(80), default='')
    repo_full_name: Mapped[str] = mapped_column(String(255), default='')
    repo_url: Mapped[str] = mapped_column(String(500), default='')
    github_repository_id: Mapped[str] = mapped_column(String(120), default='')
    default_branch: Mapped[str] = mapped_column(String(120), default='main')
    last_error: Mapped[str] = mapped_column(Text, default='')
    current_preview_url: Mapped[str] = mapped_column(String(500), default='')
    current_production_url: Mapped[str] = mapped_column(String(500), default='')
    last_preview_deployment_id: Mapped[int | None] = mapped_column(Integer, nullable=True)
    last_production_deployment_id: Mapped[int | None] = mapped_column(Integer, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)


class Run(Base):
    __tablename__ = 'runs'
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    project_id: Mapped[int] = mapped_column(ForeignKey('projects.id'), index=True)
    type: Mapped[str] = mapped_column(String(20), default='edit')
    source_channel: Mapped[str] = mapped_column(String(20), default='mobile')
    status: Mapped[str] = mapped_column(String(40), default='RECEIVED', index=True)
    provider_selected: Mapped[str] = mapped_column(String(50), default='stub')
    prompt: Mapped[str] = mapped_column(Text, default='')
    attempt_count: Mapped[int] = mapped_column(Integer, default=0)
    requires_approval: Mapped[bool] = mapped_column(Boolean, default=True)
    approved: Mapped[bool] = mapped_column(Boolean, default=False)
    error_summary: Mapped[str] = mapped_column(Text, default='')
    result_summary: Mapped[str] = mapped_column(Text, default='')
    spec_markdown: Mapped[str] = mapped_column(Text, default='')
    plan_markdown: Mapped[str] = mapped_column(Text, default='')
    schema_json: Mapped[str] = mapped_column(Text, default='{}')
    preview_url: Mapped[str] = mapped_column(String(500), default='')
    production_url: Mapped[str] = mapped_column(String(500), default='')
    branch_name: Mapped[str] = mapped_column(String(120), default='')
    git_sha: Mapped[str] = mapped_column(String(120), default='')
    merge_commit_sha: Mapped[str] = mapped_column(String(120), default='')
    started_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)


class Message(Base):
    __tablename__ = 'messages'
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    project_id: Mapped[int] = mapped_column(ForeignKey('projects.id'), index=True)
    run_id: Mapped[int | None] = mapped_column(ForeignKey('runs.id'), nullable=True)
    role: Mapped[str] = mapped_column(String(20), default='user')
    channel: Mapped[str] = mapped_column(String(20), default='mobile')
    text: Mapped[str] = mapped_column(Text, default='')
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)


class Asset(Base):
    __tablename__ = 'assets'
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    project_id: Mapped[int] = mapped_column(ForeignKey('projects.id'), index=True)
    run_id: Mapped[int | None] = mapped_column(ForeignKey('runs.id'), nullable=True)
    type: Mapped[str] = mapped_column(String(20), default='image')
    original_path: Mapped[str] = mapped_column(String(500), default='')
    preview_path: Mapped[str] = mapped_column(String(500), default='')
    original_filename: Mapped[str] = mapped_column(String(255), default='')
    source_channel: Mapped[str] = mapped_column(String(40), default='mobile')
    source_url: Mapped[str] = mapped_column(String(1000), default='')
    mime: Mapped[str] = mapped_column(String(120), default='application/octet-stream')
    size: Mapped[int] = mapped_column(Integer, default=0)
    width: Mapped[int] = mapped_column(Integer, default=0)
    height: Mapped[int] = mapped_column(Integer, default=0)
    duration_ms: Mapped[int] = mapped_column(Integer, default=0)
    transcript_text: Mapped[str] = mapped_column(Text, default='')
    slot_name: Mapped[str] = mapped_column(String(120), default='')
    binding_group: Mapped[str] = mapped_column(String(120), default='')
    description: Mapped[str] = mapped_column(Text, default='')
    revision: Mapped[int] = mapped_column(Integer, default=1)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)


class Deployment(Base):
    __tablename__ = 'deployments'
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    project_id: Mapped[int] = mapped_column(ForeignKey('projects.id'), index=True)
    run_id: Mapped[int] = mapped_column(ForeignKey('runs.id'), index=True)
    environment: Mapped[str] = mapped_column(String(20), index=True)
    url: Mapped[str] = mapped_column(String(500), default='')
    artifact_path: Mapped[str] = mapped_column(String(500), default='')
    git_ref: Mapped[str] = mapped_column(String(120), default='')
    manifest_path: Mapped[str] = mapped_column(String(500), default='')
    status: Mapped[str] = mapped_column(String(30), default='created')
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)


class RunEvent(Base):
    __tablename__ = 'run_events'
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    run_id: Mapped[int] = mapped_column(ForeignKey('runs.id'), index=True)
    project_id: Mapped[int] = mapped_column(ForeignKey('projects.id'), index=True)
    event_type: Mapped[str] = mapped_column(String(40), default='status')
    status: Mapped[str] = mapped_column(String(40), default='RECEIVED', index=True)
    message: Mapped[str] = mapped_column(Text, default='')
    payload_json: Mapped[str] = mapped_column(Text, default='{}')
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, index=True)


class RunJob(Base):
    __tablename__ = 'run_jobs'
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    run_id: Mapped[int] = mapped_column(ForeignKey('runs.id'), index=True)
    project_id: Mapped[int] = mapped_column(ForeignKey('projects.id'), index=True)
    queue_name: Mapped[str] = mapped_column(String(50), default='orchestrator')
    status: Mapped[str] = mapped_column(String(30), default='queued', index=True)
    priority: Mapped[int] = mapped_column(Integer, default=100)
    error_message: Mapped[str] = mapped_column(Text, default='')
    available_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    locked_until: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    started_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    finished_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)


class ProjectLock(Base):
    __tablename__ = 'project_locks'
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    project_id: Mapped[int] = mapped_column(ForeignKey('projects.id'), unique=True, index=True)
    lock_owner: Mapped[str] = mapped_column(String(120), default='')
    locked_until: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)


class AuditLog(Base):
    __tablename__ = 'audit_logs'
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    actor_type: Mapped[str] = mapped_column(String(40), default='system', index=True)
    actor_id: Mapped[str] = mapped_column(String(120), default='')
    actor_label: Mapped[str] = mapped_column(String(255), default='')
    action: Mapped[str] = mapped_column(String(80), index=True)
    entity_type: Mapped[str] = mapped_column(String(80), default='')
    entity_id: Mapped[str] = mapped_column(String(120), default='')
    metadata_json: Mapped[str] = mapped_column(Text, default='{}')
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, index=True)
