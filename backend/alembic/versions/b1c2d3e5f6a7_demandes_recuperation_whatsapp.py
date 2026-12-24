"""Conserve les demandes de récupération WhatsApp et le résultat des preuves."""

from alembic import op
import sqlalchemy as sa

revision = "b1c2d3e5f6a7"
down_revision = "a0b1c2d3e5f6"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "whatsapp_recoveries",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("account_id", sa.Integer(), sa.ForeignKey("accounts.id"), nullable=True),
        sa.Column("sender_digest", sa.String(64), nullable=False),
        sa.Column("previous_phone_digest", sa.String(64), nullable=False),
        sa.Column("new_phone_digest", sa.String(64), nullable=True),
        sa.Column("evidence_matches", sa.Boolean(), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.CheckConstraint(
            "NOT evidence_matches OR (account_id IS NOT NULL AND new_phone_digest IS NOT NULL)",
            name="ck_whatsapp_recoveries_matched_identity",
        ),
    )
    op.create_index("ix_whatsapp_recoveries_sender_date", "whatsapp_recoveries", ["sender_digest", "created_at"])
    op.create_index("ix_whatsapp_recoveries_previous_date", "whatsapp_recoveries", ["previous_phone_digest", "created_at"])


def downgrade() -> None:
    if op.get_bind().execute(sa.text("SELECT 1 FROM whatsapp_recoveries LIMIT 1")).first():
        raise RuntimeError("Impossible de supprimer le journal des demandes de récupération WhatsApp.")
    op.drop_table("whatsapp_recoveries")
