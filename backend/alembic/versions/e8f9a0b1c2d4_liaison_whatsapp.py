"""Preuve et contestation de la liaison Telegram–WhatsApp."""

from alembic import op
import sqlalchemy as sa

revision = "e8f9a0b1c2d4"
down_revision = "d7e8f9a0b1c2"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "whatsapp_links",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("account_id", sa.Integer(), sa.ForeignKey("accounts.id"), nullable=False),
        sa.Column("telegram_identity_id", sa.Integer(), sa.ForeignKey("channel_identities.id"), nullable=False),
        sa.Column("wa_bsuid", sa.String(160), nullable=False),
        sa.Column("phone_digest", sa.String(64), nullable=False),
        sa.Column("nonce", sa.String(64), nullable=True),
        sa.Column("attempts", sa.Integer(), nullable=False),
        sa.Column("expires_at", sa.DateTime(), nullable=False),
        sa.Column("locked_until", sa.DateTime(), nullable=True),
        sa.Column("linked_at", sa.DateTime(), nullable=True),
        sa.Column("linked_identity_id", sa.Integer(), sa.ForeignKey("channel_identities.id"), nullable=True),
        sa.CheckConstraint("attempts BETWEEN 0 AND 5", name="ck_whatsapp_links_attempts"),
    )
    op.create_index("ix_whatsapp_links_sender_latest", "whatsapp_links", ["wa_bsuid", "id"])
    op.create_index("ix_whatsapp_links_account_latest", "whatsapp_links", ["account_id", "id"])


def downgrade() -> None:
    if op.get_bind().execute(sa.text("SELECT 1 FROM whatsapp_links LIMIT 1")).first():
        raise RuntimeError("Impossible de supprimer des preuves de liaison WhatsApp enregistrées.")
    op.drop_table("whatsapp_links")
