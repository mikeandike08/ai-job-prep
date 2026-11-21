"""repair llm_usage.user_id on databases that missed it

A database migrated by an early draft of 0009 (same revision id, before llm_usage got its
user_id column) is marked as up to date but has no llm_usage.user_id, and the Costs page
fails with "no such column". Add the column only where it's missing.

Revision ID: c5e2f8a9d1b4
Revises: a8d4e1f6c3b2
Create Date: 2026-11-21 16:00:00

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = 'c5e2f8a9d1b4'
down_revision: Union[str, Sequence[str], None] = 'a8d4e1f6c3b2'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    columns = {c["name"] for c in sa.inspect(op.get_bind()).get_columns('llm_usage')}
    if 'user_id' in columns:
        return
    with op.batch_alter_table('llm_usage', schema=None) as batch_op:
        batch_op.add_column(sa.Column('user_id', sa.String(length=36), nullable=True))
        batch_op.create_index(batch_op.f('ix_llm_usage_user_id'), ['user_id'], unique=False)
        batch_op.create_foreign_key(
            'fk_llm_usage_user_id', 'users', ['user_id'], ['id'], ondelete='CASCADE'
        )
    op.execute(
        "UPDATE llm_usage SET user_id = "
        "(SELECT id FROM users ORDER BY created_at LIMIT 1) WHERE user_id IS NULL"
    )


def downgrade() -> None:
    # Nothing to undo: on healthy databases this migration changes nothing.
    pass
