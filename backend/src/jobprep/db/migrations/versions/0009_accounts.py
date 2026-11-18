"""accounts for hosted mode

Revision ID: f3c9a2b7d6e1
Revises: e7b2c5d8a1f3
Create Date: 2026-11-18 20:00:00

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = 'f3c9a2b7d6e1'
down_revision: Union[str, Sequence[str], None] = 'e7b2c5d8a1f3'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    with op.batch_alter_table('users', schema=None) as batch_op:
        batch_op.add_column(sa.Column('email', sa.String(length=320), nullable=True))
        batch_op.add_column(sa.Column('password_hash', sa.String(length=255), nullable=True))
        batch_op.create_index(batch_op.f('ix_users_email'), ['email'], unique=True)

    op.create_table(
        'auth_sessions',
        sa.Column('user_id', sa.String(length=36), nullable=False),
        sa.Column('token_hash', sa.String(length=64), nullable=False),
        sa.Column('expires_at', sa.DateTime(timezone=True), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
        sa.Column('id', sa.String(length=36), nullable=False),
        sa.ForeignKeyConstraint(['user_id'], ['users.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id'),
    )
    with op.batch_alter_table('auth_sessions', schema=None) as batch_op:
        batch_op.create_index(batch_op.f('ix_auth_sessions_token_hash'), ['token_hash'], unique=True)
        batch_op.create_index(batch_op.f('ix_auth_sessions_user_id'), ['user_id'], unique=False)

    op.create_table(
        'user_secrets',
        sa.Column('user_id', sa.String(length=36), nullable=False),
        sa.Column('name', sa.String(length=64), nullable=False),
        sa.Column('ciphertext', sa.Text(), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
        sa.Column('id', sa.String(length=36), nullable=False),
        sa.ForeignKeyConstraint(['user_id'], ['users.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id'),
    )
    with op.batch_alter_table('user_secrets', schema=None) as batch_op:
        batch_op.create_index(batch_op.f('ix_user_secrets_user_id'), ['user_id'], unique=False)

    # Usage per user (the costs page and budget were global). Existing rows belong to the
    # single local user.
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
    with op.batch_alter_table('llm_usage', schema=None) as batch_op:
        batch_op.drop_constraint('fk_llm_usage_user_id', type_='foreignkey')
        batch_op.drop_index(batch_op.f('ix_llm_usage_user_id'))
        batch_op.drop_column('user_id')
    op.drop_table('user_secrets')
    op.drop_table('auth_sessions')
    with op.batch_alter_table('users', schema=None) as batch_op:
        batch_op.drop_index(batch_op.f('ix_users_email'))
        batch_op.drop_column('password_hash')
        batch_op.drop_column('email')
