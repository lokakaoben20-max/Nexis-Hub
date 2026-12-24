"""Fiches « i » des spécialités, versionnées, et copie dans la demande.

Une fiche par spécialité (décision de Ben, 04/12) : description, Inclus,
Non inclus. La demande garde la version que le client a vue.
"""

import sqlalchemy as sa
from alembic import op

revision = "a1b2c3d4e5f7"
down_revision = "021b876f862f"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "specialty_sheets",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("service_key", sa.String(64), nullable=False),
        sa.Column("specialty_code", sa.String(64), nullable=False),
        sa.Column("version", sa.String(30), nullable=False),
        sa.Column("content", sa.JSON(), nullable=False),
        sa.Column("published_at", sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(
            ["service_key", "specialty_code"], ["specialties.service_key", "specialties.code"],
            name="fk_specialty_sheets_specialty",
        ),
        sa.UniqueConstraint("service_key", "specialty_code", "version", name="uq_specialty_sheets_version"),
    )
    op.create_index("ix_specialty_sheets_latest", "specialty_sheets", ["service_key", "specialty_code", "id"])
    op.add_column("bot_missions", sa.Column("specialty_sheet", sa.JSON(), nullable=True))


def downgrade() -> None:
    bind = op.get_bind()
    if bind.execute(sa.text("SELECT 1 FROM specialty_sheets LIMIT 1")).first() or bind.execute(
        sa.text(
            "SELECT 1 FROM bot_missions WHERE specialty_sheet IS NOT NULL"
            " AND CAST(specialty_sheet AS TEXT) <> 'null' LIMIT 1"
        )
    ).first():
        raise RuntimeError(
            "Fiches de spécialités publiées ou copiées dans des demandes : retour arrière impossible sans les perdre."
        )
    op.drop_column("bot_missions", "specialty_sheet")
    op.drop_index("ix_specialty_sheets_latest", table_name="specialty_sheets")
    op.drop_table("specialty_sheets")
