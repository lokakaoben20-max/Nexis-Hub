"""Enregistre l'examen des contestations WhatsApp et la date de réauthentification."""

from alembic import op
import sqlalchemy as sa

revision = "a0b1c2d3e5f6"
down_revision = "f9a0b1c2d3e5"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("channel_identities", sa.Column("reauthenticate_after", sa.DateTime(), nullable=True))
    with op.batch_alter_table("whatsapp_links") as batch:
        batch.add_column(sa.Column("contested_at", sa.DateTime(), nullable=True))
        batch.add_column(sa.Column("decided_at", sa.DateTime(), nullable=True))
        batch.add_column(sa.Column("decided_by", sa.Integer(), nullable=True))
        batch.add_column(sa.Column("decision", sa.String(12), nullable=True))
        batch.add_column(sa.Column("decision_reason", sa.String(500), nullable=True))
        batch.create_foreign_key("fk_whatsapp_links_decided_by", "accounts", ["decided_by"], ["id"])
        batch.create_check_constraint("ck_whatsapp_links_contest", "contested_at IS NULL OR linked_at IS NOT NULL")
        batch.create_check_constraint(
            "ck_whatsapp_links_decision",
            "(decision IS NULL AND decided_at IS NULL AND decided_by IS NULL AND decision_reason IS NULL) OR "
            "(decision IS NOT NULL AND decision IN ('confirmed', 'rejected') AND contested_at IS NOT NULL "
            "AND decided_at IS NOT NULL AND decided_by IS NOT NULL AND decision_reason IS NOT NULL "
            "AND length(trim(decision_reason)) BETWEEN 1 AND 500)",
        )
    # Jusqu'ici, seules la contestation et la confirmation d'un remplacement
    # suspendaient ces identités. Un remplacement confirmé désigne la précédente.
    op.execute("""
        UPDATE whatsapp_links
        SET contested_at = (
            SELECT suspended_at FROM channel_identities WHERE id = whatsapp_links.linked_identity_id
        )
        WHERE linked_at IS NOT NULL AND NOT EXISTS (
            SELECT 1 FROM whatsapp_links AS replacement
            WHERE replacement.previous_identity_id = whatsapp_links.linked_identity_id
            AND replacement.linked_at IS NOT NULL
        )
    """)


def downgrade() -> None:
    if op.get_bind().execute(sa.text("SELECT 1 FROM whatsapp_links WHERE decision IS NOT NULL LIMIT 1")).first():
        raise RuntimeError("Impossible de supprimer les décisions et de réactiver d'anciens identifiants de connexion.")
    with op.batch_alter_table("whatsapp_links") as batch:
        batch.drop_constraint("ck_whatsapp_links_decision", type_="check")
        batch.drop_constraint("ck_whatsapp_links_contest", type_="check")
        batch.drop_constraint("fk_whatsapp_links_decided_by", type_="foreignkey")
        for column in ("decision_reason", "decision", "decided_by", "decided_at", "contested_at"):
            batch.drop_column(column)
    with op.batch_alter_table("channel_identities") as batch:
        batch.drop_column("reauthenticate_after")
