"""v5 user-facing quality

Revision ID: 0003_v5_quality
Revises: 0002_v4_core
Create Date: 2026-04-15
"""

from alembic import op
import sqlalchemy as sa

revision = '0003_v5_quality'
down_revision = '0002_v4_core'
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column('projects', sa.Column('style_preset', sa.String(length=80), nullable=False, server_default=''))
    op.add_column('runs', sa.Column('result_summary', sa.Text(), nullable=False, server_default=''))

    op.add_column('assets', sa.Column('original_filename', sa.String(length=255), nullable=False, server_default=''))
    op.add_column('assets', sa.Column('source_channel', sa.String(length=40), nullable=False, server_default='mobile'))
    op.add_column('assets', sa.Column('source_url', sa.String(length=1000), nullable=False, server_default=''))
    op.add_column('assets', sa.Column('width', sa.Integer(), nullable=False, server_default='0'))
    op.add_column('assets', sa.Column('height', sa.Integer(), nullable=False, server_default='0'))
    op.add_column('assets', sa.Column('duration_ms', sa.Integer(), nullable=False, server_default='0'))
    op.add_column('assets', sa.Column('binding_group', sa.String(length=120), nullable=False, server_default=''))
    op.add_column('assets', sa.Column('description', sa.Text(), nullable=False, server_default=''))
    op.add_column('assets', sa.Column('revision', sa.Integer(), nullable=False, server_default='1'))


def downgrade() -> None:
    op.drop_column('assets', 'revision')
    op.drop_column('assets', 'description')
    op.drop_column('assets', 'binding_group')
    op.drop_column('assets', 'duration_ms')
    op.drop_column('assets', 'height')
    op.drop_column('assets', 'width')
    op.drop_column('assets', 'source_url')
    op.drop_column('assets', 'source_channel')
    op.drop_column('assets', 'original_filename')
    op.drop_column('runs', 'result_summary')
    op.drop_column('projects', 'style_preset')
