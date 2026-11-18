"""review transcript setting

Revision ID: d4a1e7c2b9f0
Revises: cde9b3f38baa
Create Date: 2026-11-18 18:00:00

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = 'd4a1e7c2b9f0'
down_revision: Union[str, Sequence[str], None] = 'cde9b3f38baa'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    with op.batch_alter_table('settings', schema=None) as batch_op:
        batch_op.add_column(
            sa.Column('review_transcript', sa.Boolean(), nullable=False, server_default=sa.false())
        )


def downgrade() -> None:
    with op.batch_alter_table('settings', schema=None) as batch_op:
        batch_op.drop_column('review_transcript')
