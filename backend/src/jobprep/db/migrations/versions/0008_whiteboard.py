"""whiteboard diagrams on turns

Revision ID: e7b2c5d8a1f3
Revises: d4a1e7c2b9f0
Create Date: 2026-11-18 19:00:00

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = 'e7b2c5d8a1f3'
down_revision: Union[str, Sequence[str], None] = 'd4a1e7c2b9f0'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    with op.batch_alter_table('interview_turns', schema=None) as batch_op:
        batch_op.add_column(sa.Column('diagram', sa.JSON(), nullable=True))


def downgrade() -> None:
    with op.batch_alter_table('interview_turns', schema=None) as batch_op:
        batch_op.drop_column('diagram')
