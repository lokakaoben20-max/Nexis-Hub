"""Diagnostic payant (PR 2) : prix en francs, taux de l'équipe, intention de
paiement d'une offre de diagnostic.

Décisions de Ben du 11/12/2026 et du 23/12/2026 :

- `diagnostic_offers` gagne `fee_usd` (prix du prestataire en dollars) et
  `rate` (taux appliqué pour une demande en francs). Les offres existantes
  sont toutes offertes (le payant était refusé) : colonnes nulles.
- `exchange_rates` : journal des taux du dollar en francs réglés par
  l'équipe ; le taux en vigueur est la dernière ligne.
- `payment_intents` gagne `purpose` (`mission` pour toutes les intentions
  existantes) et `offer_id` (offre de diagnostic payée par Mobile Money).
- `console_confirmations` accepte deux décisions d'argent de plus :
  `rate_set` (régler le taux) et `diagnostic_held_decide` (trancher l'argent
  d'un diagnostic bloqué après « Ce n'est pas lui »).

Descente : refuse de tourner s'il existe un taux, une offre payante, une
intention de diagnostic ou une confirmation de ces décisions (elle ne
détruit jamais une donnée).

Revision ID: e2f3a4b5c6d7
Revises: d1a9c0e5b7f3
Create Date: 2026-12-24
"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "e2f3a4b5c6d7"
down_revision: Union[str, Sequence[str], None] = "d1a9c0e5b7f3"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

OLD_ACTIONS = "('payout_approve', 'payout_reject', 'dispute_decide', 'mismatch_resolve', 'switch_open')"
NEW_ACTIONS = (
    "('payout_approve', 'payout_reject', 'dispute_decide', 'mismatch_resolve', 'switch_open',"
    " 'rate_set', 'diagnostic_held_decide')"
)


def upgrade() -> None:
    with op.batch_alter_table("diagnostic_offers") as batch:
        batch.add_column(sa.Column("fee_usd", sa.Numeric(10, 2), nullable=True))
        batch.add_column(sa.Column("rate", sa.Numeric(12, 2), nullable=True))
        batch.create_check_constraint(
            "ck_diagnostic_offers_paid",
            "(fee = 0 AND fee_usd IS NULL AND rate IS NULL)"
            " OR (fee > 0 AND fee_usd >= 5.00 AND ((currency = 'USD' AND rate IS NULL AND fee = fee_usd)"
            " OR (currency = 'CDF' AND rate > 0)))",
        )

    op.create_table(
        "exchange_rates",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("currency", sa.String(length=3), nullable=False),
        sa.Column("rate", sa.Numeric(12, 2), nullable=False),
        sa.Column("set_at", sa.DateTime(), nullable=False),
        sa.Column("set_by_account_id", sa.Integer(), nullable=False),
        sa.Column("reason", sa.Text(), nullable=False),
        sa.CheckConstraint("currency = 'CDF'", name="ck_exchange_rates_currency"),
        sa.CheckConstraint("rate > 0", name="ck_exchange_rates_rate"),
        sa.ForeignKeyConstraint(["set_by_account_id"], ["accounts.id"], name="fk_exchange_rates_set_by_account"),
        sa.PrimaryKeyConstraint("id"),
    )

    with op.batch_alter_table("payment_intents") as batch:
        batch.add_column(sa.Column("purpose", sa.String(length=20), nullable=False, server_default="mission"))
        batch.add_column(sa.Column("offer_id", sa.Integer(), nullable=True))
        batch.create_foreign_key("fk_payment_intents_offer", "diagnostic_offers", ["offer_id"], ["id"])
        batch.create_index("ix_payment_intents_offer_id", ["offer_id"])
        batch.create_check_constraint(
            "ck_payment_intents_purpose",
            "(purpose = 'mission' AND offer_id IS NULL) OR (purpose = 'diagnostic' AND offer_id IS NOT NULL)",
        )

    with op.batch_alter_table("console_confirmations") as batch:
        batch.drop_constraint("ck_console_confirmations_action", type_="check")
        batch.create_check_constraint("ck_console_confirmations_action", f"action IN {NEW_ACTIONS}")


def downgrade() -> None:
    bind = op.get_bind()
    used = (
        bind.execute(sa.text("SELECT COUNT(*) FROM exchange_rates")).scalar()
        + bind.execute(sa.text("SELECT COUNT(*) FROM diagnostic_offers WHERE fee > 0")).scalar()
        + bind.execute(sa.text("SELECT COUNT(*) FROM payment_intents WHERE purpose <> 'mission'")).scalar()
        + bind.execute(
            sa.text("SELECT COUNT(*) FROM console_confirmations WHERE action IN ('rate_set', 'diagnostic_held_decide')")
        ).scalar()
    )
    if used:
        raise RuntimeError("Descente refusée : des taux, des diagnostics payants ou leurs paiements existent.")
    with op.batch_alter_table("console_confirmations") as batch:
        batch.drop_constraint("ck_console_confirmations_action", type_="check")
        batch.create_check_constraint("ck_console_confirmations_action", f"action IN {OLD_ACTIONS}")
    with op.batch_alter_table("payment_intents") as batch:
        batch.drop_constraint("ck_payment_intents_purpose", type_="check")
        batch.drop_index("ix_payment_intents_offer_id")
        batch.drop_constraint("fk_payment_intents_offer", type_="foreignkey")
        batch.drop_column("offer_id")
        batch.drop_column("purpose")
    op.drop_table("exchange_rates")
    with op.batch_alter_table("diagnostic_offers") as batch:
        batch.drop_constraint("ck_diagnostic_offers_paid", type_="check")
        batch.drop_column("rate")
        batch.drop_column("fee_usd")
