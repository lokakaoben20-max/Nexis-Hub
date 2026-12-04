"""Réunit les historiques de migrations et qualifie les spécialités.

Les lignes de brouillon sans modes ne sont pas proposées aux clients.
Aucune spécialité n'est créée ou publiée par cette migration.
"""

import sqlalchemy as sa
from alembic import op

revision = "c2d3e4f6a7b8"
down_revision = ("a0b1c2d3e4f6", "b1c2d3e5f6a7")
branch_labels = None
depends_on = None


def upgrade() -> None:
    with op.batch_alter_table("specialties") as batch:
        batch.add_column(sa.Column("modes", sa.JSON(none_as_null=True), nullable=True))
        batch.add_column(sa.Column("diagnostic", sa.String(32), nullable=True))
        batch.create_check_constraint(
            "ck_specialties_intervention_complete", "(modes IS NULL) = (diagnostic IS NULL)",
        )


def downgrade() -> None:
    if op.get_bind().execute(sa.text("SELECT 1 FROM specialties WHERE modes IS NOT NULL LIMIT 1")).first():
        raise RuntimeError("Les modes publiés doivent être conservés.")
    with op.batch_alter_table("specialties") as batch:
        batch.drop_constraint("ck_specialties_intervention_complete", type_="check")
        batch.drop_column("diagnostic")
        batch.drop_column("modes")
