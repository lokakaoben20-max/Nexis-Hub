"""Fiches de service versionnées et copie dans la demande."""

import sqlalchemy as sa
from alembic import op

revision = "d7e8f9a0b1c3"
down_revision = "c6d7e8f9a0b1"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "service_scopes",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("service_key", sa.String(64), sa.ForeignKey("services.key"), nullable=False),
        sa.Column("version", sa.String(30), nullable=False),
        sa.Column("content", sa.JSON(), nullable=False),
        sa.Column("published_at", sa.DateTime(), nullable=False),
        sa.UniqueConstraint("service_key", "version", name="uq_service_scopes_service_version"),
    )
    op.create_index("ix_service_scopes_service_latest", "service_scopes", ["service_key", "id"])
    op.add_column("bot_missions", sa.Column("service_scope", sa.JSON(), nullable=True))


def downgrade() -> None:
    if op.get_bind().execute(sa.text(
        "SELECT 1 FROM service_scopes LIMIT 1"
    )).first():
        raise RuntimeError("Impossible de retirer des fiches de service publiées.")
    op.drop_column("bot_missions", "service_scope")
    op.drop_table("service_scopes")
