"""La demande garde sa spécialité et son mode (sur place ou à distance).

Les deux vont ensemble : une demande d'un service sans spécialités publiées
n'a ni l'une ni l'autre. Une demande sur place a un type de lieu, une demande
à distance n'en a pas. Les demandes existantes restent telles quelles.
"""

import sqlalchemy as sa
from alembic import op

revision = "021b876f862f"
down_revision = "e4f6a7b8c9d0"
branch_labels = None
depends_on = None


def upgrade() -> None:
    with op.batch_alter_table("bot_missions") as batch:
        batch.add_column(sa.Column("specialty_code", sa.String(64), nullable=True))
        batch.add_column(sa.Column("mode", sa.String(16), nullable=True))
        batch.create_foreign_key(
            "fk_bot_missions_specialty", "specialties", ["service", "specialty_code"], ["service_key", "code"],
        )
        batch.create_check_constraint(
            "ck_bot_missions_specialty_mode", "(specialty_code IS NULL) = (mode IS NULL)",
        )
        batch.create_check_constraint(
            "ck_bot_missions_mode",
            "mode IS NULL"
            " OR (mode = 'sur_place' AND place_type IS NOT NULL AND destination_latitude IS NOT NULL)"
            " OR (mode = 'a_distance' AND place_type IS NULL AND destination_latitude IS NULL)",
        )


def downgrade() -> None:
    if op.get_bind().execute(sa.text("SELECT 1 FROM bot_missions WHERE specialty_code IS NOT NULL LIMIT 1")).first():
        raise RuntimeError("Les spécialités des demandes doivent être conservées.")
    with op.batch_alter_table("bot_missions") as batch:
        batch.drop_constraint("ck_bot_missions_mode", type_="check")
        batch.drop_constraint("ck_bot_missions_specialty_mode", type_="check")
        batch.drop_constraint("fk_bot_missions_specialty", type_="foreignkey")
        batch.drop_column("mode")
        batch.drop_column("specialty_code")
