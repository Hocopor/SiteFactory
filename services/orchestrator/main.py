import json
import shutil
import time
from pathlib import Path

from sqlalchemy.orm import Session

from packages.core.sitefactory_core.cloudflare import CloudflareService
from packages.core.sitefactory_core.config import get_settings
from packages.core.sitefactory_core.db import SessionLocal, init_db
from packages.core.sitefactory_core.deployments import write_deployment_manifest
from packages.core.sitefactory_core.events import emit_run_event, set_run_status
from packages.core.sitefactory_core.github_app import GitHubService
from packages.core.sitefactory_core.logging import log_json
from packages.core.sitefactory_core.gitops import commit_all, create_worktree, ensure_repo_initialized, merge_branch_to_main, push_branch, remove_worktree
from packages.core.sitefactory_core.models import Asset, Deployment, Project, Run
from packages.core.sitefactory_core.providers import get_provider
from packages.core.sitefactory_core.qa import run_basic_qa
from packages.core.sitefactory_core.queue import claim_next_job, enqueue_run, mark_job_done, mark_job_failed, mark_job_retry
from packages.core.sitefactory_core.renderer import render_site
from packages.core.sitefactory_core.storage import ensure_project_dirs


def sync_edge(projects: list[Project]) -> None:
    cf = CloudflareService()
    if cf.enabled():
        cf.write_generated_config(projects)



def mark_failed(run: Run, db: Session, reason: str) -> None:
    try:
        set_run_status(db, run, 'FAILED_NEEDS_OPERATOR', reason)
    except Exception:
        run.status = 'FAILED_NEEDS_OPERATOR'
        run.error_summary = reason[:4000]
        db.commit()
        emit_run_event(db, run, 'failure', reason)



def collect_media_context(project: Project, db: Session) -> dict:
    assets = db.query(Asset).filter_by(project_id=project.id).order_by(Asset.id.desc()).all()
    hero = None
    gallery = []
    videos = []
    for asset in assets:
        ref = {
            'id': asset.id,
            'type': asset.type,
            'kind': asset.type,
            'path': asset.original_path,
            'source_url': asset.source_url,
            'filename': asset.original_filename or Path(asset.original_path or asset.source_url or 'media.bin').name,
            'description': asset.description or asset.transcript_text,
            'slot_name': asset.slot_name,
        }
        if asset.slot_name.startswith('hero.') and not hero and asset.type in {'image', 'video'}:
            hero = ref
        elif asset.slot_name.startswith('gallery') and asset.type == 'image' and len(gallery) < 6:
            gallery.append(ref)
        elif asset.slot_name.startswith('testimonials.video') and asset.type in {'video', 'voice'} and len(videos) < 2:
            videos.append(ref)
    if not hero:
        for asset in assets:
            if asset.type in {'image', 'video'}:
                hero = {
                    'id': asset.id,
                    'type': asset.type,
                    'kind': asset.type,
                    'path': asset.original_path,
                    'source_url': asset.source_url,
                    'filename': asset.original_filename or Path(asset.original_path or asset.source_url or 'media.bin').name,
                    'description': asset.description or asset.transcript_text,
                    'slot_name': asset.slot_name,
                }
                break
    if len(gallery) < 6:
        for asset in assets:
            if asset.type == 'image' and all(existing['id'] != asset.id for existing in gallery):
                gallery.append({
                    'id': asset.id,
                    'type': asset.type,
                    'kind': asset.type,
                    'path': asset.original_path,
                    'source_url': asset.source_url,
                    'filename': asset.original_filename or Path(asset.original_path or asset.source_url or 'media.bin').name,
                    'description': asset.description or asset.transcript_text,
                    'slot_name': asset.slot_name,
                })
                if len(gallery) >= 6:
                    break
    if not videos:
        for asset in assets:
            if asset.type == 'video':
                videos.append({
                    'id': asset.id,
                    'type': asset.type,
                    'kind': asset.type,
                    'path': asset.original_path,
                    'source_url': asset.source_url,
                    'filename': asset.original_filename or Path(asset.original_path or asset.source_url or 'media.bin').name,
                    'description': asset.description or asset.transcript_text,
                    'slot_name': asset.slot_name,
                })
                break
    return {'hero': hero or {}, 'gallery': gallery, 'videos': videos}



def summarize_result(schema: dict, report: dict) -> str:
    section_count = len(schema.get('sections', []))
    tone = schema.get('style', {}).get('tone', 'landing')
    visual = report.get('visual_score', 0)
    return f'Готов preview: стиль {tone}, секций {section_count}, visual score {visual}.'



def process_received_run(run: Run, project: Project, db: Session) -> None:
    settings = get_settings()
    provider = get_provider(run.provider_selected)
    dirs = ensure_project_dirs(project.slug)
    repo_dir = dirs['repo']
    ensure_repo_initialized(repo_dir, project.title)

    github = GitHubService()
    github_info = {}
    if github.enabled() and (not project.repo_full_name or not project.github_repository_id):
        info = github.ensure_repo(project.slug, project.title)
        project.repo_full_name = info.get('full_name', project.repo_full_name)
        project.repo_url = info.get('html_url', project.repo_url)
        project.github_repository_id = info.get('id', project.github_repository_id)
        project.default_branch = info.get('default_branch', project.default_branch)
        project.last_error = info.get('error', '') if info.get('error') else project.last_error
        db.commit()
        github_info = info

    media_context = collect_media_context(project, db)
    emit_run_event(db, run, 'media_context', 'Собран контекст медиа', {'hero': bool(media_context.get('hero')), 'gallery': len(media_context.get('gallery', [])), 'videos': len(media_context.get('videos', []))})

    set_run_status(db, run, 'WRITING_SPEC', 'Пишем ТЗ')
    run.spec_markdown = provider.write_spec(project.title, run.prompt)
    (dirs['state'] / f'run_{run.id}_spec.md').write_text(run.spec_markdown, encoding='utf-8')

    set_run_status(db, run, 'WRITING_PLAN', 'Пишем живой план')
    run.plan_markdown = provider.write_plan(run.prompt)
    (dirs['state'] / f'run_{run.id}_plan.md').write_text(run.plan_markdown, encoding='utf-8')

    set_run_status(db, run, 'IMPLEMENTING', 'Строим и рендерим лендинг')
    schema = provider.generate_schema(project.slug, project.title, run.prompt, media_context=media_context, preferred_style=project.style_preset)
    project.style_preset = schema.style.get('tone', project.style_preset)
    run.schema_json = json.dumps(schema.__dict__, ensure_ascii=False, indent=2)
    (dirs['state'] / f'run_{run.id}_schema.json').write_text(run.schema_json, encoding='utf-8')

    branch = run.branch_name or f'change/{run.id}'
    run.branch_name = branch
    worktree = dirs['worktrees'] / f'change_{run.id}'
    create_worktree(repo_dir, worktree, branch)
    render_site(schema, worktree)
    (worktree / 'sitefactory.run.json').write_text(json.dumps({'run_id': run.id, 'branch': branch, 'provider': provider.name, 'style': schema.style.get('tone')}, ensure_ascii=False, indent=2), encoding='utf-8')
    run.git_sha = commit_all(worktree, f'feat: preview build for run {run.id}')
    emit_run_event(db, run, 'git_commit', 'Подготовлен commit preview-версии', {'branch': branch, 'git_sha': run.git_sha})

    if github.enabled() and github_info.get('clone_url') and github_info.get('token'):
        try:
            push_branch(worktree, github_info['clone_url'], branch, github_info['token'])
            emit_run_event(db, run, 'git_push', 'Ветка preview отправлена в GitHub', {'branch': branch})
        except Exception as exc:
            emit_run_event(db, run, 'git_push_warning', str(exc), {'branch': branch})

    set_run_status(db, run, 'BUILDING', 'Собираем preview артефакт')
    set_run_status(db, run, 'TESTING', 'Запускаем базовый QA')
    previous_prod = dirs['public_production'] if dirs['public_production'].exists() else None
    report = run_basic_qa(worktree, previous_prod)
    (dirs['logs'] / f'run_{run.id}_qa.json').write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding='utf-8')
    emit_run_event(db, run, 'qa_report', 'QA отчёт сохранён', report)
    qa_success = all([report['build_ok'], report['lint_ok'], report['e2e_ok'], report['lighthouse_ok'], report['visual_ok']])
    if not qa_success:
        run.attempt_count += 1
        run.error_summary = 'QA failed'
        if run.attempt_count >= settings.auto_fix_max_attempts:
            mark_failed(run, db, 'QA failed too many times')
        else:
            set_run_status(db, run, 'AUTO_FIXING', 'QA упал, запускаем автофикс')
        return

    set_run_status(db, run, 'PREVIEW_DEPLOYING', 'Деплоим preview')
    if dirs['public_preview'].exists():
        shutil.rmtree(dirs['public_preview'])
    shutil.copytree(worktree, dirs['public_preview'])
    run.preview_url = f"https://{project.preview_domain}/" if project.preview_domain else f"{settings.public_base_url}/site/preview/{project.slug}/index.html"
    project.current_preview_url = run.preview_url
    manifest_path = write_deployment_manifest(project, 'preview', run, dirs['public_preview'], run.git_sha, run.preview_url)
    deployment = Deployment(project_id=project.id, run_id=run.id, environment='preview', url=run.preview_url, artifact_path=str(dirs['public_preview']), git_ref=run.git_sha, manifest_path=str(manifest_path), status='ready')
    db.add(deployment)
    db.commit()
    db.refresh(deployment)
    project.last_preview_deployment_id = deployment.id
    run.result_summary = summarize_result(json.loads(run.schema_json), report)
    (dirs['state'] / f'run_{run.id}_summary.txt').write_text(run.result_summary, encoding='utf-8')
    db.commit()
    sync_edge(db.query(Project).order_by(Project.id.asc()).all())
    if run.requires_approval:
        set_run_status(db, run, 'READY_FOR_APPROVAL', 'Preview готов и ждёт подтверждения')
    else:
        run.approved = True
        set_run_status(db, run, 'PRODUCTION_DEPLOYING', 'Preview готов, approval не требуется')



def process_auto_fixing_run(run: Run, db: Session) -> None:
    settings = get_settings()
    if run.attempt_count >= settings.auto_fix_max_attempts:
        mark_failed(run, db, 'Auto-fix limit reached')
    else:
        emit_run_event(db, run, 'auto_fix_iteration', 'Готовим повторный прогон', {'attempt': run.attempt_count})
        run.prompt += '\n\nАвтофикс: исправь проблемы из QA, сохрани структуру, hero и CTA, не задавай вопросов пользователю.'
        set_run_status(db, run, 'RECEIVED', 'Run возвращён в очередь на автофикс')



def process_production_deploy(run: Run, project: Project, db: Session) -> None:
    settings = get_settings()
    dirs = ensure_project_dirs(project.slug)
    repo_dir = dirs['repo']
    worktree = dirs['worktrees'] / f'change_{run.id}'
    src = dirs['public_preview']
    if not src.exists():
        mark_failed(run, db, 'preview not found')
        return
    emit_run_event(db, run, 'merge_start', 'Мержим ветку в main', {'branch': run.branch_name})
    main_sha = merge_branch_to_main(repo_dir, run.branch_name or f'change/{run.id}')
    run.merge_commit_sha = main_sha

    github = GitHubService()
    if github.enabled() and project.slug:
        info = github.ensure_repo(project.slug, project.title)
        if info.get('clone_url') and info.get('token'):
            try:
                push_branch(repo_dir, info['clone_url'], 'main', info['token'])
                emit_run_event(db, run, 'git_push', 'main отправлен в GitHub', {'branch': 'main', 'git_sha': main_sha})
            except Exception as exc:
                emit_run_event(db, run, 'git_push_warning', str(exc), {'branch': 'main'})

    if dirs['public_production'].exists():
        shutil.rmtree(dirs['public_production'])
    shutil.copytree(src, dirs['public_production'])
    run.production_url = f"https://{project.primary_domain}/" if project.primary_domain else f"{settings.public_base_url}/site/production/{project.slug}/index.html"
    project.current_production_url = run.production_url
    manifest_path = write_deployment_manifest(project, 'production', run, dirs['public_production'], main_sha or run.git_sha, run.production_url)
    deployment = Deployment(project_id=project.id, run_id=run.id, environment='production', url=run.production_url, artifact_path=str(dirs['public_production']), git_ref=main_sha or run.git_sha, manifest_path=str(manifest_path), status='live')
    db.add(deployment)
    db.commit()
    db.refresh(deployment)
    project.last_production_deployment_id = deployment.id
    db.commit()
    sync_edge(db.query(Project).order_by(Project.id.asc()).all())
    try:
        remove_worktree(repo_dir, worktree)
    except Exception as exc:
        emit_run_event(db, run, 'worktree_cleanup_warning', str(exc))
    set_run_status(db, run, 'DONE', 'Production обновлён')



def step_run(run: Run, db: Session) -> None:
    project = db.get(Project, run.project_id)
    if not project:
        mark_failed(run, db, 'project not found')
        return
    if run.status == 'RECEIVED':
        process_received_run(run, project, db)
    elif run.status == 'AUTO_FIXING':
        process_auto_fixing_run(run, db)
    elif run.status == 'PRODUCTION_DEPLOYING' and run.approved:
        process_production_deploy(run, project, db)



def run_forever() -> None:
    settings = get_settings()
    init_db()
    while True:
        try:
            with SessionLocal() as db:
                job = claim_next_job(db)
                if not job:
                    time.sleep(settings.orchestrator_poll_seconds)
                    continue
                run = db.get(Run, job.run_id)
                if not run:
                    mark_job_failed(db, job, 'run not found')
                    continue
                try:
                    log_json('orchestrator.step', run_id=run.id, project_id=run.project_id, status=run.status)
                    step_run(run, db)
                    if run.status in {'RECEIVED', 'AUTO_FIXING', 'PRODUCTION_DEPLOYING'}:
                        mark_job_retry(db, job, delay_seconds=settings.orchestrator_poll_seconds)
                    else:
                        mark_job_done(db, job)
                except Exception as exc:
                    run.error_summary = str(exc)
                    try:
                        mark_failed(run, db, str(exc))
                    except Exception:
                        pass
                    mark_job_failed(db, job, str(exc))
        except KeyboardInterrupt:
            raise
        except Exception as exc:
            log_json('orchestrator.error', error=str(exc))
            time.sleep(settings.orchestrator_poll_seconds)


if __name__ == '__main__':
    run_forever()
