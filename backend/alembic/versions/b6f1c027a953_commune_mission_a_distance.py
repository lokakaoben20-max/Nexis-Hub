"""Autoriser une mission à distance sans commune, sans réécrire l'historique."""

import sqlalchemy as sa
from alembic import op

revision = "b6f1c027a953"
down_revision = "a1b2c3d4e5f7"
branch_labels = None
depends_on = None

CONSTRAINT = "ck_bot_missions_commune_required_on_site"


def upgrade() -> None:
    with op.batch_alter_table("bot_missions") as table:
        table.alter_column("commune", existing_type=sa.String(255), nullable=True)
        table.create_check_constraint(
            CONSTRAINT, "commune IS NOT NULL OR (mode IS NOT NULL AND mode = 'a_distance')",
        )


def downgrade() -> None:
    if op.get_bind().execute(sa.text("SELECT 1 FROM bot_missions WHERE commune IS NULL LIMIT 1")).first():
        raise RuntimeError("Retour impossible : des missions à distance n'ont pas de commune.")
    with op.batch_alter_table("bot_missions") as table:
        table.drop_constraint(CONSTRAINT, type_="check")
        table.alter_column("commune", existing_type=sa.String(255), nullable=False)
