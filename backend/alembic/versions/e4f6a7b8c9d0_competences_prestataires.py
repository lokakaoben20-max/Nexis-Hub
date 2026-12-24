"""Compétences prestataires par service et spécialité."""

import sqlalchemy as sa
from alembic import op

revision = "e4f6a7b8c9d0"
down_revision = "d3e4f6a7b8c9"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "provider_specialties",
        sa.Column("account_id", sa.Integer(), primary_key=True, autoincrement=False),
        sa.Column("service_key", sa.String(64), primary_key=True),
        sa.Column("specialty_code", sa.String(64), primary_key=True),
        sa.Column("modes", sa.JSON(), nullable=False),
        sa.Column("place_types", sa.JSON(), nullable=False),
        sa.ForeignKeyConstraint(
            ["account_id", "service_key"], ["provider_services.account_id", "provider_services.service_key"],
            name="fk_provider_specialties_service", ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["service_key", "specialty_code"], ["specialties.service_key", "specialties.code"],
            name="fk_provider_specialties_catalogue",
        ),
    )
    op.create_index("ix_provider_specialties_lookup", "provider_specialties", ["service_key", "specialty_code"])


def downgrade() -> None:
    if op.get_bind().execute(sa.text("SELECT 1 FROM provider_specialties LIMIT 1")).first():
        raise RuntimeError("Les compétences des prestataires doivent être conservées.")
    op.drop_table("provider_specialties")
