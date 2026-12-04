"""Catalogue administrable des spécialités par service."""

import sqlalchemy as sa
from alembic import op

revision = "a0b1c2d3e4f6"
down_revision = "f9a0b1c2d3e4"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "specialties",
        sa.Column("service_key", sa.String(64), sa.ForeignKey("services.key"), primary_key=True),
        sa.Column("code", sa.String(64), primary_key=True),
        sa.Column("names", sa.JSON(), nullable=False),
        sa.Column("position", sa.Integer(), nullable=False),
        sa.Column("is_active", sa.Boolean(), nullable=False),
        sa.CheckConstraint("position >= 0", name="ck_specialties_position"),
    )
    op.create_table(
        "specialty_changes",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("service_key", sa.String(64), nullable=False),
        sa.Column("code", sa.String(64), nullable=False),
        sa.Column("admin_role_id", sa.Integer(), sa.ForeignKey("admin_roles.id"), nullable=False),
        sa.Column("state", sa.JSON(), nullable=False),
        sa.Column("changed_at", sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(["service_key", "code"], ["specialties.service_key", "specialties.code"]),
    )


def downgrade() -> None:
    if op.get_bind().execute(sa.text("SELECT 1 FROM specialties LIMIT 1")).first():
        raise RuntimeError("Impossible de retirer un catalogue de spécialités déjà utilisé.")
    op.drop_table("specialty_changes")
    op.drop_table("specialties")
