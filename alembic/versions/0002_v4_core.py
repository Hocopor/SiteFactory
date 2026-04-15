"""v4 production core

Revision ID: 0002_v4_core
Revises: 0001_v3_init
Create Date: 2026-04-15
"""

from alembic import op
import sqlalchemy as sa

revision = '0002_v4_core'
down_revision = '0001_v3_init'
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column('projects', sa.Column('default_branch', sa.String(length=120), nullable=False, server_default='main'))
    op.add_column('projects', sa.Column('last_preview_deployment_id', sa.Integer(), nullable=True))
    op.add_column('projects', sa.Column('last_production_deployment_id', sa.Integer(), nullable=True))

    op.add_column('runs', sa.Column('merge_commit_sha', sa.String(length=120), nullable=False, server_default=''))

    op.add_column('deployments', sa.Column('manifest_path', sa.String(length=500), nullable=False, server_default=''))

    op.create_table(
        'users',
        sa.Column('id', sa.Integer(), primary_key=True),
        sa.Column('username', sa.String(length=120), nullable=False),
        sa.Column('password_hash', sa.String(length=255), nullable=False, server_default=''),
        sa.Column('is_active', sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column('created_at', sa.DateTime(), nullable=False),
    )
    op.create_index('ix_users_username', 'users', ['username'], unique=True)

    op.create_table(
        'session_tokens',
        sa.Column('id', sa.Integer(), primary_key=True),
        sa.Column('user_id', sa.Integer(), sa.ForeignKey('users.id'), nullable=False),
        sa.Column('token', sa.String(length=255), nullable=False),
        sa.Column('user_agent', sa.String(length=500), nullable=False, server_default=''),
        sa.Column('ip_address', sa.String(length=120), nullable=False, server_default=''),
        sa.Column('revoked', sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column('expires_at', sa.DateTime(), nullable=True),
        sa.Column('created_at', sa.DateTime(), nullable=False),
    )
    op.create_index('ix_session_tokens_user_id', 'session_tokens', ['user_id'])
    op.create_index('ix_session_tokens_token', 'session_tokens', ['token'], unique=True)

    op.create_table(
        'run_jobs',
        sa.Column('id', sa.Integer(), primary_key=True),
        sa.Column('run_id', sa.Integer(), sa.ForeignKey('runs.id'), nullable=False),
        sa.Column('project_id', sa.Integer(), sa.ForeignKey('projects.id'), nullable=False),
        sa.Column('queue_name', sa.String(length=50), nullable=False, server_default='orchestrator'),
        sa.Column('status', sa.String(length=30), nullable=False, server_default='queued'),
        sa.Column('priority', sa.Integer(), nullable=False, server_default='100'),
        sa.Column('error_message', sa.Text(), nullable=False, server_default=''),
        sa.Column('available_at', sa.DateTime(), nullable=False),
        sa.Column('locked_until', sa.DateTime(), nullable=True),
        sa.Column('started_at', sa.DateTime(), nullable=True),
        sa.Column('finished_at', sa.DateTime(), nullable=True),
        sa.Column('created_at', sa.DateTime(), nullable=False),
    )
    op.create_index('ix_run_jobs_run_id', 'run_jobs', ['run_id'])
    op.create_index('ix_run_jobs_project_id', 'run_jobs', ['project_id'])
    op.create_index('ix_run_jobs_status', 'run_jobs', ['status'])

    op.create_table(
        'project_locks',
        sa.Column('id', sa.Integer(), primary_key=True),
        sa.Column('project_id', sa.Integer(), sa.ForeignKey('projects.id'), nullable=False),
        sa.Column('lock_owner', sa.String(length=120), nullable=False, server_default=''),
        sa.Column('locked_until', sa.DateTime(), nullable=True),
        sa.Column('updated_at', sa.DateTime(), nullable=False),
    )
    op.create_index('ix_project_locks_project_id', 'project_locks', ['project_id'], unique=True)


def downgrade() -> None:
    op.drop_index('ix_project_locks_project_id', table_name='project_locks')
    op.drop_table('project_locks')
    op.drop_index('ix_run_jobs_status', table_name='run_jobs')
    op.drop_index('ix_run_jobs_project_id', table_name='run_jobs')
    op.drop_index('ix_run_jobs_run_id', table_name='run_jobs')
    op.drop_table('run_jobs')
    op.drop_index('ix_session_tokens_token', table_name='session_tokens')
    op.drop_index('ix_session_tokens_user_id', table_name='session_tokens')
    op.drop_table('session_tokens')
    op.drop_index('ix_users_username', table_name='users')
    op.drop_table('users')
    op.drop_column('deployments', 'manifest_path')
    op.drop_column('runs', 'merge_commit_sha')
    op.drop_column('projects', 'last_production_deployment_id')
    op.drop_column('projects', 'last_preview_deployment_id')
    op.drop_column('projects', 'default_branch')
