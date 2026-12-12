"""Conserve le canal ayant autorisé un code et les sessions qui en dérivent."""

import sqlalchemy as sa
from alembic import op

revision = "d7e8f9a0b1c2"
down_revision = "c6d7e8f9a0b1"
branch_labels = None
depends_on = None

TABLES = ("login_challenges", "app_sessions")


def upgrade() -> None:
    op.add_column("channel_identities", sa.Column("suspended_at", sa.DateTime(), nullable=True))
    for table in TABLES:
        with op.batch_alter_table(table) as batch:
            batch.add_column(sa.Column("source_identity_id", sa.Integer(), nullable=True))
            batch.create_foreign_key(
                f"fk_{table}_source_identity", "channel_identities", ["source_identity_id"], ["id"]
            )
            batch.create_index(f"ix_{table}_source_identity_id", ["source_identity_id"])


def downgrade() -> None:
    connection = op.get_bind()
    suspended = connection.execute(sa.text(
        "SELECT 1 FROM channel_identities WHERE suspended_at IS NOT NULL LIMIT 1"
    )).first()
    if suspended:
        raise RuntimeError("Impossible de retirer la suspension d'identités de canal.")
    for table in reversed(TABLES):
        with op.batch_alter_table(table) as batch:
            batch.drop_index(f"ix_{table}_source_identity_id")
            batch.drop_constraint(f"fk_{table}_source_identity", type_="foreignkey")
            batch.drop_column("source_identity_id")
    op.drop_column("channel_identities", "suspended_at")
