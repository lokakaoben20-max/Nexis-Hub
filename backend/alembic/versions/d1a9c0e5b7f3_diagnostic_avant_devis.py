"""Diagnostic avant devis, offert (PR 1) : réglage du prestataire, offres et
réservations.

Décisions de Ben du 11/12/2026 et du 23/12/2026 :

- `provider_profiles` gagne `diagnostic_choice` (NULL tant que le prestataire
  n'a rien choisi, `offered` ou `paid`) et `diagnostic_fee_usd` (prix en
  dollars d'un diagnostic payant, 5 $ minimum). Colonnes nulles : les profils
  existants n'ont rien choisi.
- `provider_diagnostic_changes` : journal des choix.
- `diagnostic_offers` : réponse d'un prestataire prévenu, au prix copié de
  son réglage ; une offre choisie au plus par mission.
- `mission_diagnostics` : la réservation (offre choisie), son échéance de
  24 heures et ce qui l'a faite ou close.

Aucune donnée existante n'est modifiée. Descente : refuse de tourner s'il
existe une offre, une réservation ou un choix enregistré (elle ne détruit
jamais une donnée).

Revision ID: d1a9c0e5b7f3
Revises: a7b8c9d0e1f2
Create Date: 2026-12-23
"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "d1a9c0e5b7f3"
down_revision: Union[str, Sequence[str], None] = "a7b8c9d0e1f2"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    with op.batch_alter_table("provider_profiles") as batch:
        batch.add_column(sa.Column("diagnostic_choice", sa.String(length=16), nullable=True))
        batch.add_column(sa.Column("diagnostic_fee_usd", sa.Numeric(10, 2), nullable=True))
        batch.create_check_constraint(
            "ck_provider_profiles_diagnostic",
            "(diagnostic_choice IS NULL AND diagnostic_fee_usd IS NULL)"
            " OR (diagnostic_choice = 'offered' AND diagnostic_fee_usd IS NULL)"
            " OR (diagnostic_choice = 'paid' AND diagnostic_fee_usd >= 5.00)",
        )

    op.create_table(
        "provider_diagnostic_changes",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("account_id", sa.Integer(), nullable=False),
        sa.Column("choice", sa.String(length=16), nullable=False),
        sa.Column("fee_usd", sa.Numeric(10, 2), nullable=True),
        sa.Column("changed_at", sa.DateTime(), nullable=False),
        sa.CheckConstraint(
            "(choice = 'offered' AND fee_usd IS NULL) OR (choice = 'paid' AND fee_usd >= 5.00)",
            name="ck_provider_diagnostic_changes_choice",
        ),
        sa.ForeignKeyConstraint(["account_id"], ["provider_profiles.account_id"]),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        op.f("ix_provider_diagnostic_changes_account_id"), "provider_diagnostic_changes", ["account_id"], unique=False
    )

    op.create_table(
        "diagnostic_offers",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("mission_id", sa.Integer(), nullable=False),
        sa.Column("provider_account_id", sa.Integer(), nullable=False),
        sa.Column("fee", sa.Numeric(14, 2), nullable=False),
        sa.Column("currency", sa.String(length=3), nullable=False),
        sa.Column("status", sa.String(length=20), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("valid_until", sa.DateTime(), nullable=False),
        sa.CheckConstraint(
            "status IN ('pending', 'accepted', 'rejected', 'expired')", name="ck_diagnostic_offers_status"
        ),
        sa.CheckConstraint("fee >= 0", name="ck_diagnostic_offers_fee"),
        sa.CheckConstraint("currency IN ('USD', 'CDF')", name="ck_diagnostic_offers_currency"),
        sa.ForeignKeyConstraint(["mission_id"], ["bot_missions.mission_id"]),
        sa.ForeignKeyConstraint(["provider_account_id"], ["accounts.id"]),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("mission_id", "provider_account_id", name="uq_diagnostic_offers_mission_provider"),
    )
    op.create_index(op.f("ix_diagnostic_offers_mission_id"), "diagnostic_offers", ["mission_id"], unique=False)
    op.create_index(
        op.f("ix_diagnostic_offers_provider_account_id"), "diagnostic_offers", ["provider_account_id"], unique=False
    )
    op.create_index(
        "uq_diagnostic_offers_one_accepted",
        "diagnostic_offers",
        ["mission_id"],
        unique=True,
        postgresql_where=sa.text("status = 'accepted'"),
        sqlite_where=sa.text("status = 'accepted'"),
    )

    op.create_table(
        "mission_diagnostics",
        sa.Column("mission_id", sa.Integer(), autoincrement=False, nullable=False),
        sa.Column("offer_id", sa.Integer(), nullable=False),
        sa.Column("provider_account_id", sa.Integer(), nullable=False),
        sa.Column("fee", sa.Numeric(14, 2), nullable=False),
        sa.Column("currency", sa.String(length=3), nullable=False),
        sa.Column("mode", sa.String(length=16), nullable=False),
        sa.Column("booked_at", sa.DateTime(), nullable=False),
        sa.Column("deadline_at", sa.DateTime(), nullable=False),
        sa.Column("started_at", sa.DateTime(), nullable=True),
        sa.Column("reported_at", sa.DateTime(), nullable=True),
        sa.Column("findings", sa.Text(), nullable=True),
        sa.Column("ended_at", sa.DateTime(), nullable=True),
        sa.Column("end_reason", sa.String(length=20), nullable=True),
        sa.CheckConstraint("fee >= 0", name="ck_mission_diagnostics_fee"),
        sa.CheckConstraint("mode IN ('sur_place', 'a_distance')", name="ck_mission_diagnostics_mode"),
        sa.CheckConstraint(
            "(ended_at IS NULL AND end_reason IS NULL) OR (ended_at IS NOT NULL AND end_reason IS NOT NULL)",
            name="ck_mission_diagnostics_end_complete",
        ),
        sa.CheckConstraint(
            "end_reason IS NULL OR end_reason IN ('client_cancelled', 'client_stopped', 'lapsed', 'wrong_person')",
            name="ck_mission_diagnostics_end_reason",
        ),
        sa.CheckConstraint(
            "(ended_at IS NULL OR end_reason = 'client_stopped' OR (started_at IS NULL AND reported_at IS NULL))"
            " AND (end_reason IS NULL OR end_reason <> 'client_stopped' OR started_at IS NOT NULL OR reported_at IS NOT NULL)",
            name="ck_mission_diagnostics_end_before_done",
        ),
        sa.CheckConstraint("mode = 'sur_place' OR started_at IS NULL", name="ck_mission_diagnostics_remote_no_presence"),
        sa.CheckConstraint(
            "(reported_at IS NULL AND findings IS NULL) OR (reported_at IS NOT NULL AND findings IS NOT NULL)",
            name="ck_mission_diagnostics_report_complete",
        ),
        sa.ForeignKeyConstraint(["mission_id"], ["bot_missions.mission_id"]),
        sa.ForeignKeyConstraint(["offer_id"], ["diagnostic_offers.id"]),
        sa.ForeignKeyConstraint(["provider_account_id"], ["accounts.id"]),
        sa.PrimaryKeyConstraint("mission_id"),
        sa.UniqueConstraint("offer_id", name="uq_mission_diagnostics_offer"),
    )
    op.create_index(op.f("ix_mission_diagnostics_deadline_at"), "mission_diagnostics", ["deadline_at"], unique=False)
    op.create_index(
        op.f("ix_mission_diagnostics_provider_account_id"), "mission_diagnostics", ["provider_account_id"], unique=False
    )


def downgrade() -> None:
    bind = op.get_bind()
    for table, message in (
        ("diagnostic_offers", "Des offres de diagnostic existent"),
        ("mission_diagnostics", "Des diagnostics sont réservés"),
        ("provider_diagnostic_changes", "Des prestataires ont choisi leur diagnostic"),
    ):
        if bind.execute(sa.text(f"SELECT 1 FROM {table} LIMIT 1")).first() is not None:
            raise RuntimeError(f"{message} : la descente les détruirait. Rien n'a été modifié.")
    op.drop_index(op.f("ix_mission_diagnostics_provider_account_id"), table_name="mission_diagnostics")
    op.drop_index(op.f("ix_mission_diagnostics_deadline_at"), table_name="mission_diagnostics")
    op.drop_table("mission_diagnostics")
    op.drop_index("uq_diagnostic_offers_one_accepted", table_name="diagnostic_offers")
    op.drop_index(op.f("ix_diagnostic_offers_provider_account_id"), table_name="diagnostic_offers")
    op.drop_index(op.f("ix_diagnostic_offers_mission_id"), table_name="diagnostic_offers")
    op.drop_table("diagnostic_offers")
    op.drop_index(op.f("ix_provider_diagnostic_changes_account_id"), table_name="provider_diagnostic_changes")
    op.drop_table("provider_diagnostic_changes")
    with op.batch_alter_table("provider_profiles") as batch:
        batch.drop_constraint("ck_provider_profiles_diagnostic", type_="check")
        batch.drop_column("diagnostic_fee_usd")
        batch.drop_column("diagnostic_choice")
