"""Conserve le service et le nom libre d'une spécialité dans la file client."""

import sqlalchemy as sa
from alembic import op

revision = "d3e4f6a7b8c9"
down_revision = "c2d3e4f6a7b8"
branch_labels = None
depends_on = None


def upgrade() -> None:
    with op.batch_alter_table("client_service_requests") as batch:
        batch.add_column(sa.Column("service_key", sa.String(64), nullable=True))
        batch.add_column(sa.Column("requested_specialty", sa.String(100), nullable=True))
        batch.create_foreign_key("fk_client_service_requests_service", "services", ["service_key"], ["key"])
        batch.create_check_constraint(
            "ck_client_service_requests_specialty_context", "(service_key IS NULL) = (requested_specialty IS NULL)",
        )


def downgrade() -> None:
    if op.get_bind().execute(sa.text("SELECT 1 FROM client_service_requests WHERE service_key IS NOT NULL LIMIT 1")).first():
        raise RuntimeError("Les demandes de spécialités libres doivent être conservées.")
    with op.batch_alter_table("client_service_requests") as batch:
        batch.drop_constraint("ck_client_service_requests_specialty_context", type_="check")
        batch.drop_constraint("fk_client_service_requests_service", type_="foreignkey")
        batch.drop_column("requested_specialty")
        batch.drop_column("service_key")
