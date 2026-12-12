"""Conserve les anciennes identités WhatsApp suspendues après un remplacement."""

from alembic import op
import sqlalchemy as sa

revision = "f9a0b1c2d3e5"
down_revision = "e8f9a0b1c2d4"
branch_labels = None
depends_on = None
ACTIVE_CHANNEL = sa.text("channel <> 'whatsapp' OR suspended_at IS NULL")


def upgrade() -> None:
    with op.batch_alter_table("channel_identities") as batch:
        batch.drop_constraint("uq_channel_identities_account_channel", type_="unique")
        batch.create_index(
            "uq_channel_identities_account_channel_active", ["account_id", "channel"], unique=True,
            postgresql_where=ACTIVE_CHANNEL, sqlite_where=ACTIVE_CHANNEL,
        )
    with op.batch_alter_table("whatsapp_links") as batch:
        batch.add_column(sa.Column("previous_identity_id", sa.Integer(), nullable=True))
        batch.add_column(sa.Column("previous_phone_digest", sa.String(64), nullable=True))
        batch.create_foreign_key("fk_whatsapp_links_previous_identity", "channel_identities", ["previous_identity_id"], ["id"])


def downgrade() -> None:
    if op.get_bind().execute(sa.text("SELECT 1 FROM whatsapp_links WHERE previous_identity_id IS NOT NULL LIMIT 1")).first():
        raise RuntimeError("Impossible de supprimer l’historique des changements de numéro WhatsApp.")
    with op.batch_alter_table("whatsapp_links") as batch:
        batch.drop_constraint("fk_whatsapp_links_previous_identity", type_="foreignkey")
        batch.drop_column("previous_phone_digest")
        batch.drop_column("previous_identity_id")
    with op.batch_alter_table("channel_identities") as batch:
        batch.drop_index("uq_channel_identities_account_channel_active")
        batch.create_unique_constraint("uq_channel_identities_account_channel", ["account_id", "channel"])
