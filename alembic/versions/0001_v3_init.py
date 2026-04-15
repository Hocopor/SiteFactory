"""v3 init

Revision ID: 0001_v3_init
Revises:
Create Date: 2026-04-14
"""

from alembic import op
import sqlalchemy as sa

revision = '0001_v3_init'
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        'projects',
        sa.Column('id', sa.Integer(), primary_key=True),
        sa.Column('slug', sa.String(length=120), nullable=False),
        sa.Column('title', sa.String(length=255), nullable=False),
        sa.Column('description', sa.Text(), nullable=False, server_default=''),
        sa.Column('status', sa.String(length=50), nullable=False, server_default='active'),
        sa.Column('primary_domain', sa.String(length=255), nullable=False, server_default=''),
        sa.Column('preview_domain', sa.String(length=255), nullable=False, server_default=''),
        sa.Column('provider_default', sa.String(length=50), nullable=False, server_default='stub'),
        sa.Column('repo_full_name', sa.String(length=255), nullable=False, server_default=''),
        sa.Column('repo_url', sa.String(length=500), nullable=False, server_default=''),
        sa.Column('github_repository_id', sa.String(length=120), nullable=False, server_default=''),
        sa.Column('last_error', sa.Text(), nullable=False, server_default=''),
        sa.Column('current_preview_url', sa.String(length=500), nullable=False, server_default=''),
        sa.Column('current_production_url', sa.String(length=500), nullable=False, server_default=''),
        sa.Column('created_at', sa.DateTime(), nullable=False),
        sa.Column('updated_at', sa.DateTime(), nullable=False),
    )
    op.create_index('ix_projects_slug', 'projects', ['slug'], unique=True)

    op.create_table(
        'runs',
        sa.Column('id', sa.Integer(), primary_key=True),
        sa.Column('project_id', sa.Integer(), sa.ForeignKey('projects.id'), nullable=False),
        sa.Column('type', sa.String(length=20), nullable=False, server_default='edit'),
        sa.Column('source_channel', sa.String(length=20), nullable=False, server_default='mobile'),
        sa.Column('status', sa.String(length=40), nullable=False, server_default='RECEIVED'),
        sa.Column('provider_selected', sa.String(length=50), nullable=False, server_default='stub'),
        sa.Column('prompt', sa.Text(), nullable=False, server_default=''),
        sa.Column('attempt_count', sa.Integer(), nullable=False, server_default='0'),
        sa.Column('requires_approval', sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column('approved', sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column('error_summary', sa.Text(), nullable=False, server_default=''),
        sa.Column('spec_markdown', sa.Text(), nullable=False, server_default=''),
        sa.Column('plan_markdown', sa.Text(), nullable=False, server_default=''),
        sa.Column('schema_json', sa.Text(), nullable=False, server_default='{}'),
        sa.Column('preview_url', sa.String(length=500), nullable=False, server_default=''),
        sa.Column('production_url', sa.String(length=500), nullable=False, server_default=''),
        sa.Column('branch_name', sa.String(length=120), nullable=False, server_default=''),
        sa.Column('git_sha', sa.String(length=120), nullable=False, server_default=''),
        sa.Column('started_at', sa.DateTime(), nullable=True),
        sa.Column('completed_at', sa.DateTime(), nullable=True),
        sa.Column('created_at', sa.DateTime(), nullable=False),
        sa.Column('updated_at', sa.DateTime(), nullable=False),
    )
    op.create_index('ix_runs_project_id', 'runs', ['project_id'])
    op.create_index('ix_runs_status', 'runs', ['status'])

    op.create_table(
        'messages',
        sa.Column('id', sa.Integer(), primary_key=True),
        sa.Column('project_id', sa.Integer(), sa.ForeignKey('projects.id'), nullable=False),
        sa.Column('run_id', sa.Integer(), sa.ForeignKey('runs.id'), nullable=True),
        sa.Column('role', sa.String(length=20), nullable=False, server_default='user'),
        sa.Column('channel', sa.String(length=20), nullable=False, server_default='mobile'),
        sa.Column('text', sa.Text(), nullable=False, server_default=''),
        sa.Column('created_at', sa.DateTime(), nullable=False),
    )
    op.create_index('ix_messages_project_id', 'messages', ['project_id'])

    op.create_table(
        'assets',
        sa.Column('id', sa.Integer(), primary_key=True),
        sa.Column('project_id', sa.Integer(), sa.ForeignKey('projects.id'), nullable=False),
        sa.Column('run_id', sa.Integer(), sa.ForeignKey('runs.id'), nullable=True),
        sa.Column('type', sa.String(length=20), nullable=False, server_default='image'),
        sa.Column('original_path', sa.String(length=500), nullable=False),
        sa.Column('preview_path', sa.String(length=500), nullable=False, server_default=''),
        sa.Column('mime', sa.String(length=120), nullable=False, server_default='application/octet-stream'),
        sa.Column('size', sa.Integer(), nullable=False, server_default='0'),
        sa.Column('transcript_text', sa.Text(), nullable=False, server_default=''),
        sa.Column('slot_name', sa.String(length=120), nullable=False, server_default=''),
        sa.Column('created_at', sa.DateTime(), nullable=False),
    )
    op.create_index('ix_assets_project_id', 'assets', ['project_id'])

    op.create_table(
        'deployments',
        sa.Column('id', sa.Integer(), primary_key=True),
        sa.Column('project_id', sa.Integer(), sa.ForeignKey('projects.id'), nullable=False),
        sa.Column('run_id', sa.Integer(), sa.ForeignKey('runs.id'), nullable=False),
        sa.Column('environment', sa.String(length=20), nullable=False),
        sa.Column('url', sa.String(length=500), nullable=False, server_default=''),
        sa.Column('artifact_path', sa.String(length=500), nullable=False, server_default=''),
        sa.Column('git_ref', sa.String(length=120), nullable=False, server_default=''),
        sa.Column('status', sa.String(length=30), nullable=False, server_default='created'),
        sa.Column('created_at', sa.DateTime(), nullable=False),
    )
    op.create_index('ix_deployments_project_id', 'deployments', ['project_id'])
    op.create_index('ix_deployments_run_id', 'deployments', ['run_id'])
    op.create_index('ix_deployments_environment', 'deployments', ['environment'])

    op.create_table(
        'run_events',
        sa.Column('id', sa.Integer(), primary_key=True),
        sa.Column('run_id', sa.Integer(), sa.ForeignKey('runs.id'), nullable=False),
        sa.Column('project_id', sa.Integer(), sa.ForeignKey('projects.id'), nullable=False),
        sa.Column('event_type', sa.String(length=40), nullable=False, server_default='status'),
        sa.Column('status', sa.String(length=40), nullable=False, server_default='RECEIVED'),
        sa.Column('message', sa.Text(), nullable=False, server_default=''),
        sa.Column('payload_json', sa.Text(), nullable=False, server_default='{}'),
        sa.Column('created_at', sa.DateTime(), nullable=False),
    )
    op.create_index('ix_run_events_run_id', 'run_events', ['run_id'])
    op.create_index('ix_run_events_project_id', 'run_events', ['project_id'])
    op.create_index('ix_run_events_status', 'run_events', ['status'])
    op.create_index('ix_run_events_created_at', 'run_events', ['created_at'])


def downgrade() -> None:
    op.drop_index('ix_run_events_created_at', table_name='run_events')
    op.drop_index('ix_run_events_status', table_name='run_events')
    op.drop_index('ix_run_events_project_id', table_name='run_events')
    op.drop_index('ix_run_events_run_id', table_name='run_events')
    op.drop_table('run_events')
    op.drop_index('ix_deployments_environment', table_name='deployments')
    op.drop_index('ix_deployments_run_id', table_name='deployments')
    op.drop_index('ix_deployments_project_id', table_name='deployments')
    op.drop_table('deployments')
    op.drop_index('ix_assets_project_id', table_name='assets')
    op.drop_table('assets')
    op.drop_index('ix_messages_project_id', table_name='messages')
    op.drop_table('messages')
    op.drop_index('ix_runs_status', table_name='runs')
    op.drop_index('ix_runs_project_id', table_name='runs')
    op.drop_table('runs')
    op.drop_index('ix_projects_slug', table_name='projects')
    op.drop_table('projects')
