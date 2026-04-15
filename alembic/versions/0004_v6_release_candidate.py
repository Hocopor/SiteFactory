"""v6 release candidate

Revision ID: 0004_v6_release_candidate
Revises: 0003_v5_quality
Create Date: 2026-04-15
"""

from alembic import op
import sqlalchemy as sa

revision = '0004_v6_release_candidate'
down_revision = '0003_v5_quality'
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        'audit_logs',
        sa.Column('id', sa.Integer(), primary_key=True),
        sa.Column('actor_type', sa.String(length=40), nullable=False, server_default='system'),
        sa.Column('actor_id', sa.String(length=120), nullable=False, server_default=''),
        sa.Column('actor_label', sa.String(length=255), nullable=False, server_default=''),
        sa.Column('action', sa.String(length=80), nullable=False),
        sa.Column('entity_type', sa.String(length=80), nullable=False, server_default=''),
        sa.Column('entity_id', sa.String(length=120), nullable=False, server_default=''),
        sa.Column('metadata_json', sa.Text(), nullable=False, server_default='{}'),
        sa.Column('created_at', sa.DateTime(), nullable=False, server_default=sa.text('CURRENT_TIMESTAMP')),
    )
    op.create_index('ix_audit_logs_actor_type', 'audit_logs', ['actor_type'])
    op.create_index('ix_audit_logs_action', 'audit_logs', ['action'])
    op.create_index('ix_audit_logs_created_at', 'audit_logs', ['created_at'])


def downgrade() -> None:
    op.drop_index('ix_audit_logs_created_at', table_name='audit_logs')
    op.drop_index('ix_audit_logs_action', table_name='audit_logs')
    op.drop_index('ix_audit_logs_actor_type', table_name='audit_logs')
    op.drop_table('audit_logs')
