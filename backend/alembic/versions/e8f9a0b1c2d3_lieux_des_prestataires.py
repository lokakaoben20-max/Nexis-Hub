"""Types de lieu déclarés par les prestataires."""

import sqlalchemy as sa
from alembic import op

revision = "e8f9a0b1c2d3"
down_revision = "d7e8f9a0b1c3"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "provider_place_types",
        sa.Column("account_id", sa.Integer(), sa.ForeignKey("provider_profiles.account_id"), primary_key=True),
        sa.Column("place_type", sa.String(24), primary_key=True),
        sa.CheckConstraint(
            "place_type IN ('house', 'apartment', 'office', 'shop', 'industrial_site')",
            name="ck_provider_place_types_type",
        ),
    )


def downgrade() -> None:
    if op.get_bind().execute(sa.text("SELECT 1 FROM provider_place_types LIMIT 1")).first():
        raise RuntimeError("Impossible de retirer des types de lieu enregistrés par les prestataires.")
    op.drop_table("provider_place_types")
