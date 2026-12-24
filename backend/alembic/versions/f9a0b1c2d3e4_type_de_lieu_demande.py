"""Type de lieu des demandes."""

from alembic import op
import sqlalchemy as sa

revision = "f9a0b1c2d3e4"
down_revision = "e8f9a0b1c2d3"
branch_labels = None
depends_on = None


def upgrade() -> None:
    with op.batch_alter_table("bot_missions") as batch:
        batch.add_column(sa.Column("place_type", sa.String(24), nullable=True))
        batch.create_check_constraint(
            "ck_bot_missions_place_type",
            "place_type IN ('house', 'apartment', 'office', 'shop', 'industrial_site')",
        )


def downgrade() -> None:
    if op.get_bind().execute(sa.text("SELECT 1 FROM bot_missions WHERE place_type IS NOT NULL LIMIT 1")).first():
        raise RuntimeError("Impossible de retirer des types de lieu de demandes enregistrées.")
    with op.batch_alter_table("bot_missions") as batch:
        batch.drop_constraint("ck_bot_missions_place_type", type_="check")
        batch.drop_column("place_type")
