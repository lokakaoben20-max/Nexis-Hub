"""Console d'équipe : connexion par le téléphone et confirmations.

Décision de Ben du 12/12/2026 : l'équipe travaille dans une console sur
l'ordinateur ; elle s'y connecte en scannant un code avec l'app NexisHub d'un
admin, et chaque décision d'argent est confirmée sur ce téléphone
(backend/app/console.py).

- `console_logins` : connexions en attente du téléphone (2 minutes) ;
- `console_sessions` : sessions des ordinateurs (8 heures au plus) ;
- `console_confirmations` : décisions d'argent en attente du téléphone.

Seules les empreintes des secrets sont gardées. Montée et descente sans
donnée à reprendre : trois tables neuves.

Revision ID: f0b1c2d3e4f5
Revises: f0a1b2c3d4e5
Create Date: 2026-12-12
"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "f0b1c2d3e4f5"
down_revision: Union[str, Sequence[str], None] = "f0a1b2c3d4e5"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table('console_logins',
    sa.Column('id', sa.Integer(), autoincrement=True, nullable=False),
    sa.Column('public_id', sa.String(length=32), nullable=False),
    sa.Column('browser_secret_hash', sa.String(length=64), nullable=False),
    sa.Column('phone_code_hash', sa.String(length=64), nullable=False),
    sa.Column('user_agent', sa.String(length=200), nullable=False),
    sa.Column('ip_hash', sa.String(length=64), nullable=False),
    sa.Column('created_at', sa.DateTime(), nullable=False),
    sa.Column('expires_at', sa.DateTime(), nullable=False),
    sa.Column('scanned_at', sa.DateTime(), nullable=True),
    sa.Column('approved_at', sa.DateTime(), nullable=True),
    sa.Column('approved_by_account_id', sa.Integer(), nullable=True),
    sa.Column('approved_device_id', sa.Integer(), nullable=True),
    sa.Column('refused_at', sa.DateTime(), nullable=True),
    sa.Column('used_at', sa.DateTime(), nullable=True),
    sa.CheckConstraint('(approved_at IS NULL AND approved_by_account_id IS NULL AND approved_device_id IS NULL) OR (approved_at IS NOT NULL AND approved_by_account_id IS NOT NULL AND approved_device_id IS NOT NULL)', name='ck_console_logins_approval'),
    sa.CheckConstraint('approved_at IS NULL OR refused_at IS NULL', name='ck_console_logins_one_answer'),
    sa.CheckConstraint('expires_at > created_at', name='ck_console_logins_expiry'),
    sa.ForeignKeyConstraint(['approved_by_account_id'], ['accounts.id'], ),
    sa.ForeignKeyConstraint(['approved_device_id'], ['devices.id'], ),
    sa.PrimaryKeyConstraint('id'),
    sa.UniqueConstraint('public_id', name='uq_console_logins_public_id')
    )
    op.create_index(op.f('ix_console_logins_ip_hash'), 'console_logins', ['ip_hash'], unique=False)
    op.create_table('console_sessions',
    sa.Column('id', sa.Integer(), autoincrement=True, nullable=False),
    sa.Column('token_hash', sa.String(length=64), nullable=False),
    sa.Column('account_id', sa.Integer(), nullable=False),
    sa.Column('device_id', sa.Integer(), nullable=False),
    sa.Column('login_id', sa.Integer(), nullable=False),
    sa.Column('user_agent', sa.String(length=200), nullable=False),
    sa.Column('created_at', sa.DateTime(), nullable=False),
    sa.Column('expires_at', sa.DateTime(), nullable=False),
    sa.Column('last_seen_at', sa.DateTime(), nullable=False),
    sa.Column('revoked_at', sa.DateTime(), nullable=True),
    sa.Column('revoked_reason', sa.String(length=30), nullable=True),
    sa.CheckConstraint('(revoked_at IS NULL AND revoked_reason IS NULL) OR (revoked_at IS NOT NULL AND revoked_reason IS NOT NULL)', name='ck_console_sessions_revocation_reason'),
    sa.CheckConstraint('expires_at > created_at', name='ck_console_sessions_expiry'),
    sa.ForeignKeyConstraint(['account_id'], ['accounts.id'], ),
    sa.ForeignKeyConstraint(['device_id'], ['devices.id'], ),
    sa.ForeignKeyConstraint(['login_id'], ['console_logins.id'], ),
    sa.PrimaryKeyConstraint('id'),
    sa.UniqueConstraint('token_hash', name='uq_console_sessions_token_hash')
    )
    op.create_index(op.f('ix_console_sessions_account_id'), 'console_sessions', ['account_id'], unique=False)
    op.create_index(op.f('ix_console_sessions_device_id'), 'console_sessions', ['device_id'], unique=False)
    op.create_table('console_confirmations',
    sa.Column('id', sa.Integer(), autoincrement=True, nullable=False),
    sa.Column('public_id', sa.String(length=32), nullable=False),
    sa.Column('session_id', sa.Integer(), nullable=False),
    sa.Column('account_id', sa.Integer(), nullable=False),
    sa.Column('device_id', sa.Integer(), nullable=False),
    sa.Column('action', sa.String(length=24), nullable=False),
    sa.Column('target', sa.String(length=32), nullable=False),
    sa.Column('params', sa.JSON(), nullable=False),
    sa.Column('number', sa.Integer(), nullable=False),
    sa.Column('choices', sa.JSON(), nullable=False),
    sa.Column('status', sa.String(length=12), nullable=False),
    sa.Column('result_code', sa.String(length=40), nullable=True),
    sa.Column('created_at', sa.DateTime(), nullable=False),
    sa.Column('expires_at', sa.DateTime(), nullable=False),
    sa.Column('decided_at', sa.DateTime(), nullable=True),
    sa.CheckConstraint("action IN ('payout_approve', 'payout_reject', 'dispute_decide', 'mismatch_resolve', 'switch_open')", name='ck_console_confirmations_action'),
    sa.CheckConstraint("status IN ('pending', 'executing', 'done', 'failed', 'refused', 'expired', 'cancelled')", name='ck_console_confirmations_status'),
    sa.CheckConstraint('expires_at > created_at', name='ck_console_confirmations_expiry'),
    sa.CheckConstraint('number BETWEEN 10 AND 99', name='ck_console_confirmations_number'),
    sa.ForeignKeyConstraint(['account_id'], ['accounts.id'], ),
    sa.ForeignKeyConstraint(['device_id'], ['devices.id'], ),
    sa.ForeignKeyConstraint(['session_id'], ['console_sessions.id'], ),
    sa.PrimaryKeyConstraint('id'),
    sa.UniqueConstraint('public_id', name='uq_console_confirmations_public_id')
    )
    op.create_index(op.f('ix_console_confirmations_device_id'), 'console_confirmations', ['device_id'], unique=False)
    op.create_index(op.f('ix_console_confirmations_session_id'), 'console_confirmations', ['session_id'], unique=False)


def downgrade() -> None:
    op.drop_index(op.f('ix_console_confirmations_session_id'), table_name='console_confirmations')
    op.drop_index(op.f('ix_console_confirmations_device_id'), table_name='console_confirmations')
    op.drop_table('console_confirmations')
    op.drop_index(op.f('ix_console_sessions_device_id'), table_name='console_sessions')
    op.drop_index(op.f('ix_console_sessions_account_id'), table_name='console_sessions')
    op.drop_table('console_sessions')
    op.drop_index(op.f('ix_console_logins_ip_hash'), table_name='console_logins')
    op.drop_table('console_logins')
