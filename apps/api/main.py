import asyncio
import json
import mimetypes
import re
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Optional

import httpx
from fastapi import Depends, FastAPI, File, Form, Header, HTTPException, Request, UploadFile
from fastapi.encoders import jsonable_encoder
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse, RedirectResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field
from sqlalchemy import inspect as sa_inspect, or_
from sqlalchemy.orm import Session
from starlette.middleware.trustedhost import TrustedHostMiddleware

from packages.core.sitefactory_core.audit import actor_from_identity, log_audit
from packages.core.sitefactory_core.auth import authenticate_user, create_session, get_user_by_token, revoke_session, seed_default_user
from packages.core.sitefactory_core.cloudflare import CloudflareService
from packages.core.sitefactory_core.config import get_settings
from packages.core.sitefactory_core.db import SessionLocal, init_db
from packages.core.sitefactory_core.deployments import perform_rollback
from packages.core.sitefactory_core.events import emit_run_event, set_run_status
from packages.core.sitefactory_core.github_app import GitHubService
from packages.core.sitefactory_core.media import create_preview_copy, describe_asset, file_metadata, infer_asset_type, make_project_asset_path, sanitize_filename
from packages.core.sitefactory_core.middleware import SecurityHeadersMiddleware
from packages.core.sitefactory_core.models import Asset, AuditLog, Deployment, Message, Project, Run, RunEvent, RunJob
from packages.core.sitefactory_core.ops import check_database, collect_metrics, list_backups, load_runbook_docs
from packages.core.sitefactory_core.queue import enqueue_run, get_active_job_for_run
from packages.core.sitefactory_core.storage import ensure_project_dirs
from packages.core.sitefactory_core.vk import VKAttachment, parse_vk_message, validate_vk_payload


class LoginRequest(BaseModel):
    username: str
    password: str


class ProjectCreate(BaseModel):
    title: str
    slug: str
    description: str = ''
    primary_domain: str = ''
    preview_domain: str = ''
    provider_default: str = 'stub'
    style_preset: str = ''


class MessageCreate(BaseModel):
    text: str = ''
    channel: str = 'mobile'
    role: str = 'user'


class RunCreate(BaseModel):
    type: str = 'edit'
    channel: str = 'mobile'
    provider: str | None = None
    prompt: str = ''
    requires_approval: bool = True
    asset_ids: list[int] = Field(default_factory=list)


class AssetBind(BaseModel):
    slot_name: str
    binding_group: str = ''
    description: str = ''


SLOT_SUGGESTIONS = [
    'hero.primary',
    'hero.background',
    'gallery.1',
    'gallery.2',
    'gallery.3',
    'services.card_1.image',
    'services.card_2.image',
    'testimonials.video_1',
]


def _orm_to_dict(obj):
    if obj is None:
        return None
    mapper = sa_inspect(obj).mapper
    data = {}
    for attr in mapper.column_attrs:
        data[attr.key] = getattr(obj, attr.key)
    return jsonable_encoder(data)


def _orm_list(items):
    return [_orm_to_dict(item) for item in items]


def _run_payload(run: Run) -> dict:
    return {
        'id': run.id,
        'project_id': run.project_id,
        'type': run.type,
        'source_channel': run.source_channel,
        'status': run.status,
        'provider_selected': run.provider_selected,
        'prompt': run.prompt,
        'attempt_count': run.attempt_count,
        'requires_approval': run.requires_approval,
        'approved': run.approved,
        'error_summary': run.error_summary,
        'result_summary': run.result_summary,
        'preview_url': run.preview_url,
        'production_url': run.production_url,
        'branch_name': run.branch_name,
        'git_sha': run.git_sha,
        'merge_commit_sha': run.merge_commit_sha,
        'created_at': run.created_at,
        'updated_at': run.updated_at,
    }


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def _extract_bearer(authorization: Optional[str]) -> str:
    if not authorization:
        return ''
    parts = authorization.split(' ', 1)
    if len(parts) != 2 or parts[0].lower() != 'bearer':
        return ''
    return parts[1].strip()


def require_auth(authorization: Optional[str] = Header(default=None), db: Session = Depends(get_db)):
    settings = get_settings()
    token = _extract_bearer(authorization)
    if settings.admin_api_token.strip() and token == settings.admin_api_token.strip():
        return {'type': 'api_token'}
    if token:
        user = get_user_by_token(db, token)
        if user:
            return {'type': 'session', 'user_id': user.id, 'username': user.username}
    raise HTTPException(status_code=401, detail='unauthorized')


@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db()
    settings = get_settings()
    settings.storage_path.mkdir(parents=True, exist_ok=True)
    settings.backup_path.mkdir(parents=True, exist_ok=True)
    settings.cloudflared_config_path.parent.mkdir(parents=True, exist_ok=True)
    with SessionLocal() as db:
        seed_default_user(db)
    yield


app = FastAPI(title='Site Factory API v6', lifespan=lifespan)
settings_for_app = get_settings()
app.add_middleware(SecurityHeadersMiddleware)
app.add_middleware(TrustedHostMiddleware, allowed_hosts=settings_for_app.trusted_hosts_list)
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings_for_app.cors_allow_origins_list,
    allow_methods=['*'],
    allow_headers=['*'],
    allow_credentials=True,
)


@app.get('/health')
def health(db: Session = Depends(get_db)):
    settings = get_settings()
    return {
        'status': 'ok',
        'version': settings.app_version,
        'database': 'ok' if check_database(db) else 'error',
        'storage_root': str(settings.storage_path),
        'backup_root': str(settings.backup_path),
    }


@app.get('/ready')
def ready(db: Session = Depends(get_db)):
    metrics = collect_metrics(db)
    ready_state = check_database(db) and metrics['storage_free_bytes'] > 0
    return {'status': 'ready' if ready_state else 'degraded', **metrics}


@app.get('/metrics', dependencies=[Depends(require_auth)])
def metrics(db: Session = Depends(get_db)):
    return collect_metrics(db)


@app.get('/ops/diagnostics', dependencies=[Depends(require_auth)])
def diagnostics(db: Session = Depends(get_db)):
    settings = get_settings()
    latest_failed = db.query(Run).filter(Run.status == 'FAILED_NEEDS_OPERATOR').order_by(Run.id.desc()).limit(10).all()
    latest_jobs = db.query(RunJob).order_by(RunJob.id.desc()).limit(20).all()
    root = Path(__file__).resolve().parents[2]
    return {
        'app_version': settings.app_version,
        'database_ok': check_database(db),
        'metrics': collect_metrics(db),
        'latest_failed_runs': [
            {
                'id': r.id,
                'project_id': r.project_id,
                'status': r.status,
                'error_summary': r.error_summary,
                'updated_at': r.updated_at,
            }
            for r in latest_failed
        ],
        'latest_jobs': [
            {
                'id': j.id,
                'run_id': j.run_id,
                'project_id': j.project_id,
                'status': j.status,
                'queue_name': j.queue_name,
                'error_message': j.error_message,
            }
            for j in latest_jobs
        ],
        'docs_available': sorted(load_runbook_docs(root).keys()),
    }


@app.get('/ops/backups', dependencies=[Depends(require_auth)])
def backups():
    return {'items': list_backups()}


@app.get('/ops/audit-logs', dependencies=[Depends(require_auth)])
def audit_logs(limit: int = 100, db: Session = Depends(get_db)):
    limit = max(1, min(limit, 500))
    return JSONResponse(content=_orm_list(db.query(AuditLog).order_by(AuditLog.id.desc()).limit(limit).all()))


@app.get('/ops/runbooks', dependencies=[Depends(require_auth)])
def runbooks():
    root = Path(__file__).resolve().parents[2]
    return load_runbook_docs(root)


@app.post('/auth/login')
def login(payload: LoginRequest, request: Request, db: Session = Depends(get_db)):
    user = authenticate_user(db, payload.username, payload.password)
    if not user:
        raise HTTPException(status_code=401, detail='invalid credentials')
    session = create_session(db, user, user_agent=request.headers.get('user-agent', ''), ip_address=request.client.host if request.client else '')
    log_audit(
        db,
        'auth.login',
        'user',
        user.id,
        actor_type='user',
        actor_id=user.id,
        actor_label=user.username,
        metadata={'ip': request.client.host if request.client else '', 'user_agent': request.headers.get('user-agent', '')},
    )
    return {'access_token': session.token, 'token_type': 'bearer', 'username': user.username}


@app.get('/auth/me')
def auth_me(identity=Depends(require_auth)):
    return identity


@app.post('/auth/logout')
def logout(authorization: Optional[str] = Header(default=None), db: Session = Depends(get_db), identity=Depends(require_auth)):
    token = _extract_bearer(authorization)
    if identity.get('type') == 'session' and token:
        revoke_session(db, token)
    actor_type, actor_id, actor_label = actor_from_identity(identity)
    log_audit(db, 'auth.logout', 'session', actor_id, actor_type=actor_type, actor_id=actor_id, actor_label=actor_label)
    return {'ok': True}


def _sync_edge(db: Session):
    cf = CloudflareService()
    if cf.enabled():
        cf.write_generated_config(db.query(Project).order_by(Project.id.asc()).all())


@app.post('/projects', dependencies=[Depends(require_auth)])
def create_project(payload: ProjectCreate, db: Session = Depends(get_db), identity=Depends(require_auth)):
    existing = db.query(Project).filter_by(slug=payload.slug).first()
    if existing:
        raise HTTPException(status_code=409, detail='slug exists')
    settings = get_settings()
    project = Project(
        title=payload.title,
        slug=payload.slug,
        description=payload.description,
        primary_domain=payload.primary_domain.strip() or f'{payload.slug}.{settings.production_domain_suffix}',
        preview_domain=payload.preview_domain.strip() or f'{payload.slug}-preview.{settings.preview_domain_suffix}',
        provider_default=payload.provider_default,
        style_preset=payload.style_preset,
    )
    db.add(project)
    db.commit()
    db.refresh(project)
    ensure_project_dirs(project.slug)
    github = GitHubService()
    if github.enabled():
        info = github.ensure_repo(project.slug, project.title)
        project.repo_full_name = info.get('full_name', '')
        project.repo_url = info.get('html_url', '')
        project.github_repository_id = info.get('id', '')
        project.default_branch = info.get('default_branch', 'main')
        project.last_error = info.get('error', '') if info.get('error') else ''
        db.commit()
    cf = CloudflareService()
    if cf.enabled():
        cf.upsert_cname(project.primary_domain)
        cf.upsert_cname(project.preview_domain)
        _sync_edge(db)
    actor_type, actor_id, actor_label = actor_from_identity(identity)
    log_audit(db, 'project.create', 'project', project.id, actor_type=actor_type, actor_id=actor_id, actor_label=actor_label, metadata={'slug': project.slug, 'primary_domain': project.primary_domain, 'preview_domain': project.preview_domain})
    return JSONResponse(content=_orm_to_dict(project))


@app.get('/projects', dependencies=[Depends(require_auth)])
def list_projects(db: Session = Depends(get_db)):
    return JSONResponse(content=_orm_list(db.query(Project).order_by(Project.id.desc()).all()))


@app.get('/projects/{project_id}', dependencies=[Depends(require_auth)])
def get_project(project_id: int, db: Session = Depends(get_db)):
    project = db.get(Project, project_id)
    if not project:
        raise HTTPException(status_code=404, detail='project not found')
    return JSONResponse(content=_orm_to_dict(project))


@app.get('/projects/{project_id}/overview', dependencies=[Depends(require_auth)])
def get_project_overview(project_id: int, db: Session = Depends(get_db)):
    project = db.get(Project, project_id)
    if not project:
        raise HTTPException(status_code=404, detail='project not found')
    latest_run = db.query(Run).filter_by(project_id=project_id).order_by(Run.id.desc()).first()
    deployments = db.query(Deployment).filter_by(project_id=project_id).order_by(Deployment.id.desc()).limit(8).all()
    assets = db.query(Asset).filter_by(project_id=project_id).order_by(Asset.id.desc()).limit(8).all()
    return JSONResponse(content={
        'project': _orm_to_dict(project),
        'latest_run': _orm_to_dict(latest_run),
        'deployments': _orm_list(deployments),
        'recent_assets': _orm_list(assets),
        'queue_depth': db.query(RunJob).filter_by(project_id=project_id).filter(RunJob.status.in_(['queued', 'processing'])).count(),
    })


@app.get('/projects/{project_id}/site-summary', dependencies=[Depends(require_auth)])
def project_site_summary(project_id: int, db: Session = Depends(get_db)):
    project = db.get(Project, project_id)
    if not project:
        raise HTTPException(status_code=404, detail='project not found')
    assets = db.query(Asset).filter_by(project_id=project_id).order_by(Asset.id.desc()).all()
    return {
        'project_id': project_id,
        'style_preset': project.style_preset,
        'asset_counts': {
            'images': len([a for a in assets if a.type == 'image']),
            'videos': len([a for a in assets if a.type == 'video']),
            'voices': len([a for a in assets if a.type == 'voice']),
        },
        'slot_coverage': {slot: any(a.slot_name == slot for a in assets) for slot in SLOT_SUGGESTIONS},
        'preview_url': project.current_preview_url,
        'production_url': project.current_production_url,
    }


@app.get('/projects/{project_id}/messages', dependencies=[Depends(require_auth)])
def list_messages(project_id: int, db: Session = Depends(get_db)):
    return JSONResponse(content=_orm_list(db.query(Message).filter_by(project_id=project_id).order_by(Message.id.desc()).limit(120).all()))


@app.post('/projects/{project_id}/messages', dependencies=[Depends(require_auth)])
def create_message(project_id: int, payload: MessageCreate, db: Session = Depends(get_db), identity=Depends(require_auth)):
    project = db.get(Project, project_id)
    if not project:
        raise HTTPException(status_code=404, detail='project not found')
    message = Message(project_id=project_id, text=payload.text, channel=payload.channel, role=payload.role)
    db.add(message)
    db.commit()
    db.refresh(message)
    actor_type, actor_id, actor_label = actor_from_identity(identity)
    log_audit(db, 'message.create', 'message', message.id, actor_type=actor_type, actor_id=actor_id, actor_label=actor_label, metadata={'project_id': project_id, 'channel': payload.channel})
    return JSONResponse(content=_orm_to_dict(message))


def _compose_prompt_with_assets(project: Project, payload: RunCreate, db: Session) -> str:
    prompt = payload.prompt.strip()
    if payload.asset_ids:
        assets = db.query(Asset).filter(Asset.project_id == project.id, Asset.id.in_(payload.asset_ids)).order_by(Asset.id.asc()).all()
    else:
        assets = db.query(Asset).filter_by(project_id=project.id).order_by(Asset.id.desc()).limit(4).all()
    context_lines = []
    for asset in assets:
        desc = describe_asset(asset.type, asset.slot_name, asset.transcript_text, asset.description)
        context_lines.append(f'- asset #{asset.id}: type={asset.type}; slot={asset.slot_name or "auto"}; details={desc}')
    if context_lines:
        prompt += '\n\nПоследние медиа и привязки:\n' + '\n'.join(context_lines)
    return prompt.strip()


def _create_run_record(project: Project, payload: RunCreate, db: Session):
    prompt = _compose_prompt_with_assets(project, payload, db)
    run = Run(
        project_id=project.id,
        type=payload.type,
        source_channel=payload.channel,
        provider_selected=payload.provider or project.provider_default,
        prompt=prompt,
        branch_name='change/pending',
        requires_approval=payload.requires_approval,
    )
    db.add(run)
    db.commit()
    run.branch_name = f'change/{run.id}'
    db.add(Message(project_id=project.id, run_id=run.id, text=payload.prompt or '[empty prompt]', channel=payload.channel, role='user'))
    db.commit()
    db.refresh(run)
    enqueue_run(db, run)
    emit_run_event(db, run, 'run_created', message='Run поставлен в очередь', payload={'channel': payload.channel})
    return run


@app.post('/projects/{project_id}/runs/create', dependencies=[Depends(require_auth)])
@app.post('/projects/{project_id}/runs/edit', dependencies=[Depends(require_auth)])
def create_run(project_id: int, payload: RunCreate, db: Session = Depends(get_db), identity=Depends(require_auth)):
    project = db.get(Project, project_id)
    if not project:
        raise HTTPException(status_code=404, detail='project not found')
    run = _create_run_record(project, payload, db)
    actor_type, actor_id, actor_label = actor_from_identity(identity)
    log_audit(db, 'run.create', 'run', run.id, actor_type=actor_type, actor_id=actor_id, actor_label=actor_label, metadata={'project_id': project.id, 'channel': payload.channel, 'type': payload.type})
    return _run_payload(run)


@app.get('/projects/{project_id}/runs', dependencies=[Depends(require_auth)])
def list_runs(project_id: int, db: Session = Depends(get_db)):
    return JSONResponse(content=_orm_list(db.query(Run).filter_by(project_id=project_id).order_by(Run.id.desc()).all()))


@app.get('/runs/{run_id}', dependencies=[Depends(require_auth)])
def get_run(run_id: int, db: Session = Depends(get_db)):
    run = db.get(Run, run_id)
    if not run:
        raise HTTPException(status_code=404, detail='run not found')
    return JSONResponse(content=_orm_to_dict(run))


@app.get('/runs/{run_id}/events', dependencies=[Depends(require_auth)])
def get_run_events(run_id: int, db: Session = Depends(get_db)):
    if not db.get(Run, run_id):
        raise HTTPException(status_code=404, detail='run not found')
    return JSONResponse(content=_orm_list(db.query(RunEvent).filter_by(run_id=run_id).order_by(RunEvent.id.asc()).all()))


@app.get('/runs/{run_id}/stream', dependencies=[Depends(require_auth)])
async def stream_run_events(run_id: int):
    settings = get_settings()

    async def event_generator():
        last_id = 0
        while True:
            with SessionLocal() as db:
                run = db.get(Run, run_id)
                if not run:
                    yield 'event: error\ndata: {"error":"run not found"}\n\n'
                    break
                events = db.query(RunEvent).filter(RunEvent.run_id == run_id, RunEvent.id > last_id).order_by(RunEvent.id.asc()).all()
                for event in events:
                    payload = {
                        'id': event.id,
                        'type': event.event_type,
                        'status': event.status,
                        'message': event.message,
                        'payload_json': event.payload_json,
                        'created_at': event.created_at.isoformat(),
                    }
                    last_id = event.id
                    yield f"event: run_event\ndata: {json.dumps(payload, ensure_ascii=False)}\n\n"
                if run.status in {'DONE', 'FAILED_NEEDS_OPERATOR', 'ROLLED_BACK'} and not events:
                    yield f"event: terminal\ndata: {json.dumps({'status': run.status}, ensure_ascii=False)}\n\n"
                    break
            await asyncio.sleep(max(settings.event_stream_poll_ms, 250) / 1000)

    return StreamingResponse(event_generator(), media_type='text/event-stream')


@app.post('/runs/{run_id}/approve', dependencies=[Depends(require_auth)])
def approve_run(run_id: int, db: Session = Depends(get_db), identity=Depends(require_auth)):
    run = db.get(Run, run_id)
    if not run:
        raise HTTPException(status_code=404, detail='run not found')
    run.approved = True
    if run.status == 'READY_FOR_APPROVAL':
        set_run_status(db, run, 'PRODUCTION_DEPLOYING', 'Preview утверждён пользователем')
        if not get_active_job_for_run(db, run.id):
            enqueue_run(db, run)
    else:
        db.commit()
        emit_run_event(db, run, 'run_approved', message='Approval сохранён до готовности preview')
    actor_type, actor_id, actor_label = actor_from_identity(identity)
    log_audit(db, 'run.approve', 'run', run.id, actor_type=actor_type, actor_id=actor_id, actor_label=actor_label, metadata={'project_id': run.project_id, 'status': run.status})
    db.refresh(run)
    return _run_payload(run)


@app.post('/runs/{run_id}/reject', dependencies=[Depends(require_auth)])
def reject_run(run_id: int, db: Session = Depends(get_db), identity=Depends(require_auth)):
    run = db.get(Run, run_id)
    if not run:
        raise HTTPException(status_code=404, detail='run not found')
    run.approved = False
    db.commit()
    emit_run_event(db, run, 'run_rejected', message='Preview отклонён пользователем')
    actor_type, actor_id, actor_label = actor_from_identity(identity)
    log_audit(db, 'run.reject', 'run', run.id, actor_type=actor_type, actor_id=actor_id, actor_label=actor_label, metadata={'project_id': run.project_id, 'status': run.status})
    return _run_payload(run)


@app.post('/runs/{run_id}/retry', dependencies=[Depends(require_auth)])
def retry_run(run_id: int, db: Session = Depends(get_db), identity=Depends(require_auth)):
    run = db.get(Run, run_id)
    if not run:
        raise HTTPException(status_code=404, detail='run not found')
    if run.status not in {'FAILED_NEEDS_OPERATOR', 'DONE', 'ROLLED_BACK'}:
        raise HTTPException(status_code=409, detail='run is not retryable')
    run.error_summary = ''
    set_run_status(db, run, 'RECEIVED', 'Run повторно поставлен в очередь')
    enqueue_run(db, run)
    actor_type, actor_id, actor_label = actor_from_identity(identity)
    log_audit(db, 'run.retry', 'run', run.id, actor_type=actor_type, actor_id=actor_id, actor_label=actor_label, metadata={'project_id': run.project_id})
    return _run_payload(run)


@app.post('/projects/{project_id}/rollback', dependencies=[Depends(require_auth)])
def rollback_project(project_id: int, db: Session = Depends(get_db), identity=Depends(require_auth)):
    project = db.get(Project, project_id)
    if not project:
        raise HTTPException(status_code=404, detail='project not found')
    deployment = perform_rollback(db, project)
    if not deployment:
        raise HTTPException(status_code=409, detail='no previous production deployment to roll back to')
    run = db.get(Run, deployment.run_id)
    if run:
        emit_run_event(db, run, 'rollback', 'Production откатан на предыдущую зелёную версию', {'deployment_id': deployment.id})
        if run.status != 'ROLLED_BACK':
            set_run_status(db, run, 'ROLLED_BACK', 'Выполнен rollback production')
    actor_type, actor_id, actor_label = actor_from_identity(identity)
    log_audit(db, 'project.rollback', 'project', project.id, actor_type=actor_type, actor_id=actor_id, actor_label=actor_label, metadata={'deployment_id': deployment.id, 'production_url': project.current_production_url})
    return JSONResponse(content=_orm_to_dict(deployment))


@app.get('/projects/{project_id}/deployments', dependencies=[Depends(require_auth)])
def list_deployments(project_id: int, db: Session = Depends(get_db)):
    return JSONResponse(content=_orm_list(db.query(Deployment).filter_by(project_id=project_id).order_by(Deployment.id.desc()).all()))


async def _transcribe_audio(name: str, content: bytes, mime: str) -> str:
    try:
        async with httpx.AsyncClient(timeout=180) as client:
            files = {'file': (name, content, mime)}
            resp = await client.post(get_settings().stt_base_url.rstrip('/') + '/transcribe', files=files)
            if resp.status_code == 200:
                return resp.json().get('text', '')
    except Exception:
        pass
    return ''


@app.get('/projects/{project_id}/asset-slots', dependencies=[Depends(require_auth)])
def get_asset_slots(project_id: int, db: Session = Depends(get_db)):
    if not db.get(Project, project_id):
        raise HTTPException(status_code=404, detail='project not found')
    return {'slots': SLOT_SUGGESTIONS}


@app.post('/projects/{project_id}/assets', dependencies=[Depends(require_auth)])
async def upload_asset(
    project_id: int,
    file: UploadFile = File(...),
    slot_name: str = Form(default=''),
    description: str = Form(default=''),
    source_channel: str = Form(default='mobile'),
    db: Session = Depends(get_db),
    identity=Depends(require_auth),
):
    project = db.get(Project, project_id)
    if not project:
        raise HTTPException(status_code=404, detail='project not found')
    name = sanitize_filename(file.filename or 'upload.bin')
    content = await file.read()
    if len(content) > get_settings().max_upload_mb * 1024 * 1024:
        raise HTTPException(status_code=413, detail='file too large')
    mime = file.content_type or mimetypes.guess_type(name)[0] or 'application/octet-stream'
    asset_type = infer_asset_type(mime, name)
    previous = db.query(Asset).filter_by(project_id=project_id, slot_name=slot_name).order_by(Asset.revision.desc()).first() if slot_name else None
    revision = (previous.revision + 1) if previous else 1
    dest = make_project_asset_path(project.slug, name, revision=revision)
    dest.write_bytes(content)
    preview = create_preview_copy(dest)
    transcript = await _transcribe_audio(name, content, mime) if asset_type == 'voice' else ''
    meta = file_metadata(dest, mime)
    binding_group = slot_name.split('.', 1)[0] if slot_name else ''
    asset = Asset(
        project_id=project_id,
        type=asset_type,
        original_path=str(dest),
        preview_path=str(preview),
        original_filename=name,
        source_channel=source_channel,
        source_url='',
        mime=mime,
        size=len(content),
        width=meta['width'],
        height=meta['height'],
        duration_ms=meta['duration_ms'],
        transcript_text=transcript,
        slot_name=slot_name,
        binding_group=binding_group,
        description=description or describe_asset(asset_type, slot_name, transcript, description),
        revision=revision,
    )
    db.add(asset)
    db.commit()
    db.refresh(asset)
    actor_type, actor_id, actor_label = actor_from_identity(identity)
    log_audit(db, 'asset.upload', 'asset', asset.id, actor_type=actor_type, actor_id=actor_id, actor_label=actor_label, metadata={'project_id': project_id, 'slot_name': slot_name, 'type': asset.type, 'revision': asset.revision})
    return JSONResponse(content=_orm_to_dict(asset))


@app.get('/projects/{project_id}/assets', dependencies=[Depends(require_auth)])
def list_assets(project_id: int, db: Session = Depends(get_db)):
    return JSONResponse(content=_orm_list(db.query(Asset).filter_by(project_id=project_id).order_by(Asset.id.desc()).all()))


@app.get('/assets/{asset_id}/download', dependencies=[Depends(require_auth)])
def download_asset(asset_id: int, db: Session = Depends(get_db)):
    asset = db.get(Asset, asset_id)
    if not asset:
        raise HTTPException(status_code=404, detail='asset not found')
    if asset.original_path and Path(asset.original_path).exists():
        return FileResponse(asset.original_path, filename=asset.original_filename or Path(asset.original_path).name)
    if asset.source_url:
        return RedirectResponse(asset.source_url)
    raise HTTPException(status_code=404, detail='asset file not found')


@app.post('/assets/{asset_id}/bind', dependencies=[Depends(require_auth)])
def bind_asset(asset_id: int, payload: AssetBind, db: Session = Depends(get_db), identity=Depends(require_auth)):
    asset = db.get(Asset, asset_id)
    if not asset:
        raise HTTPException(status_code=404, detail='asset not found')
    asset.slot_name = payload.slot_name
    asset.binding_group = payload.binding_group or (payload.slot_name.split('.', 1)[0] if payload.slot_name else '')
    if payload.description:
        asset.description = payload.description
    db.commit()
    db.refresh(asset)
    actor_type, actor_id, actor_label = actor_from_identity(identity)
    log_audit(db, 'asset.bind', 'asset', asset.id, actor_type=actor_type, actor_id=actor_id, actor_label=actor_label, metadata={'project_id': asset.project_id, 'slot_name': asset.slot_name})
    return JSONResponse(content=_orm_to_dict(asset))


def _project_from_vk_text(text: str, db: Session) -> tuple[Project | None, str]:
    match = re.match(r'^\[project:(?P<slug>[a-z0-9\-]+)\]\s*(?P<rest>.*)$', text.strip(), flags=re.IGNORECASE | re.DOTALL)
    if match:
        project = db.query(Project).filter_by(slug=match.group('slug').lower()).first()
        return project, match.group('rest').strip()
    projects = db.query(Project).order_by(Project.id.asc()).all()
    if len(projects) == 1:
        return projects[0], text.strip()
    return None, text.strip()


async def _ingest_vk_attachment(project: Project, attachment: VKAttachment, db: Session) -> Asset:
    asset = Asset(
        project_id=project.id,
        type=attachment.kind if attachment.kind in {'image', 'video', 'voice'} else 'image',
        original_path='',
        preview_path='',
        original_filename=attachment.filename or sanitize_filename(Path(attachment.url).name or 'vk_asset.bin'),
        source_channel='vk',
        source_url=attachment.url,
        mime=attachment.mime or 'application/octet-stream',
        size=0,
        description=attachment.description or 'Медиа из VK',
    )
    if attachment.url.startswith(('http://', 'https://')) and asset.type in {'image', 'voice'}:
        try:
            async with httpx.AsyncClient(timeout=180, follow_redirects=True) as client:
                resp = await client.get(attachment.url)
                if resp.status_code == 200 and resp.content:
                    dest = make_project_asset_path(project.slug, asset.original_filename, revision=1)
                    dest.write_bytes(resp.content)
                    preview = create_preview_copy(dest)
                    asset.original_path = str(dest)
                    asset.preview_path = str(preview)
                    asset.size = len(resp.content)
                    meta = file_metadata(dest, asset.mime)
                    asset.width = meta['width']
                    asset.height = meta['height']
                    asset.duration_ms = meta['duration_ms']
                    if asset.type == 'voice':
                        asset.transcript_text = await _transcribe_audio(asset.original_filename, resp.content, asset.mime)
        except Exception:
            pass
    db.add(asset)
    db.commit()
    db.refresh(asset)
    return JSONResponse(content=_orm_to_dict(asset))


@app.post('/integrations/vk/webhook')
async def vk_webhook(request: Request, db: Session = Depends(get_db)):
    body = await request.json()
    if body.get('type') == 'confirmation':
        return get_settings().vk_confirmation_token or 'VK_CONFIRMATION_TOKEN_NOT_SET'
    if not validate_vk_payload(body):
        raise HTTPException(status_code=401, detail='invalid vk secret')
    incoming = parse_vk_message(body)
    if not incoming:
        return {'status': 'ignored', 'event_type': body.get('type', 'unknown')}
    project, prompt = _project_from_vk_text(incoming.text, db)
    if not project:
        return {'status': 'ignored', 'reason': 'project not resolved; use [project:slug] prefix when multiple projects exist'}
    ingested = []
    for attachment in incoming.attachments:
        asset = await _ingest_vk_attachment(project, attachment, db)
        ingested.append({'asset_id': asset.id, 'type': asset.type})
    payload = RunCreate(type='edit', channel='vk', provider=project.provider_default, prompt=prompt or 'Получена правка из VK')
    run = _create_run_record(project, payload, db)
    if ingested:
        emit_run_event(db, run, 'vk_media_ingested', 'Получены медиа из VK', {'assets': ingested})
    log_audit(db, 'vk.webhook.accepted', 'run', run.id, actor_type='integration', actor_id='vk', actor_label='vk-webhook', metadata={'project_id': project.id, 'assets': ingested, 'message_id': incoming.message_id})
    return {'status': 'accepted', 'project_id': project.id, 'run_id': run.id, 'assets': ingested}


settings = get_settings()
public_dir = settings.storage_path / 'public'
public_dir.mkdir(parents=True, exist_ok=True)
app.mount('/public', StaticFiles(directory=public_dir), name='public')

web_admin_dir = Path(__file__).resolve().parents[2] / 'apps' / 'web-admin'
if web_admin_dir.exists():
    app.mount('/admin', StaticFiles(directory=web_admin_dir, html=True), name='admin')


@app.get('/site/{environment}/{slug}/{path:path}')
def site_path_serve(environment: str, slug: str, path: str = 'index.html'):
    dirs = ensure_project_dirs(slug)
    base = dirs['public_preview'] if environment == 'preview' else dirs['public_production']
    target = base / (path or 'index.html')
    if target.is_dir():
        target = target / 'index.html'
    if not target.exists():
        target = base / 'index.html'
    if not target.exists():
        raise HTTPException(status_code=404, detail='site artifact not found')
    return FileResponse(target)


@app.get('/{full_path:path}')
def host_based_serve(full_path: str, request: Request, db: Session = Depends(get_db)):
    host = (request.headers.get('host') or '').split(':')[0].lower()
    if not host or host in {'localhost', '127.0.0.1'}:
        raise HTTPException(status_code=404, detail='not found')
    project = db.query(Project).filter(or_(Project.primary_domain == host, Project.preview_domain == host)).first()
    if not project:
        raise HTTPException(status_code=404, detail='host not mapped')
    dirs = ensure_project_dirs(project.slug)
    base = dirs['public_preview'] if project.preview_domain == host else dirs['public_production']
    target = base / (full_path or 'index.html')
    if target.is_dir():
        target = target / 'index.html'
    if not target.exists():
        target = base / 'index.html'
    if not target.exists():
        raise HTTPException(status_code=404, detail='site artifact not found')
    return FileResponse(target)
