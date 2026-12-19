"""Devis détaillés : lignes, montant exact, versions et validité de 72 heures.

Décisions de Ben du 19/12/2026 (conception « Devis détaillés ») : un devis est
une liste de lignes dont le serveur calcule le total au centime ; un devis
envoyé ne change plus, le prestataire le corrige par une nouvelle version ;
un devis est valable 72 heures.

- `bot_quotes.amount` passe de Float à Numeric(14, 2). La montée vérifie
  d'abord que chaque montant existant est positif et tient au centime près ;
  sinon elle s'arrête sans rien écrire (aucun montant n'est arrondi en
  silence).
- `bot_quotes` gagne `quote_number` (numéro du devis dans sa mission),
  `version`, `replaces_quote_id` et `valid_until`. Chaque devis existant
  devient la version 1 d'un devis numéroté dans l'ordre de création de sa
  mission, valable 72 heures après sa création.
- `bot_quote_lines` : chaque devis existant reçoit une ligne « Travail
  complet », quantité 1, prix = son montant.
- Contrôles : statut connu, montant positif, chaîne des versions cohérente,
  un seul devis ouvert par prestataire et par mission (la montée s'arrête si
  des données existantes ne le respectent pas).

Descente : les versions corrigées et les lignes n'ont pas d'équivalent dans
l'ancien schéma. Elle refuse de tourner s'il existe une version 2 ou plus, ou
un devis de plus d'une ligne : la descente ne détruit jamais une donnée.

Revision ID: a7b8c9d0e1f2
Revises: f0b1c2d3e4f5
Create Date: 2026-12-19
"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "a7b8c9d0e1f2"
down_revision: Union[str, Sequence[str], None] = "f0b1c2d3e4f5"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

DEFAULT_LINE = "Travail complet"
STATUSES = "('pending', 'accepted', 'rejected', 'expired', 'replaced')"


def _refuse_if_any(bind, query: str, message: str) -> None:
    rows = bind.execute(sa.text(query)).fetchall()
    if rows:
        ids = ", ".join(str(row[0]) for row in rows[:20])
        raise RuntimeError(f"{message} (devis : {ids}). Rien n'a été modifié.")


def upgrade() -> None:
    bind = op.get_bind()
    _refuse_if_any(
        bind,
        "SELECT id FROM bot_quotes WHERE amount IS NULL OR amount <= 0 "
        "OR amount::numeric <> round(amount::numeric, 2)",
        "Des devis ont un montant nul, négatif ou plus fin que le centime",
    )
    _refuse_if_any(
        bind,
        "SELECT id FROM bot_quotes WHERE status NOT IN ('pending', 'accepted', 'rejected', 'expired')",
        "Des devis ont un statut inconnu",
    )
    _refuse_if_any(
        bind,
        "SELECT min(id) FROM bot_quotes WHERE status = 'pending' "
        "GROUP BY mission_id, provider_account_id HAVING count(*) > 1",
        "Un prestataire a plusieurs devis ouverts sur la même mission",
    )

    op.alter_column(
        "bot_quotes",
        "amount",
        existing_type=sa.Float(),
        type_=sa.Numeric(precision=14, scale=2),
        existing_nullable=False,
        postgresql_using="round(amount::numeric, 2)",
    )
    op.add_column("bot_quotes", sa.Column("quote_number", sa.Integer(), nullable=True))
    op.add_column("bot_quotes", sa.Column("version", sa.Integer(), nullable=False, server_default="1"))
    op.add_column("bot_quotes", sa.Column("replaces_quote_id", sa.Integer(), nullable=True))
    op.add_column("bot_quotes", sa.Column("valid_until", sa.DateTime(), nullable=True))
    bind.execute(
        sa.text(
            "UPDATE bot_quotes SET quote_number = numbered.n FROM ("
            "SELECT id, row_number() OVER (PARTITION BY mission_id ORDER BY id) AS n FROM bot_quotes"
            ") AS numbered WHERE numbered.id = bot_quotes.id"
        )
    )
    bind.execute(sa.text("UPDATE bot_quotes SET valid_until = created_at + interval '72 hours'"))
    op.alter_column("bot_quotes", "quote_number", existing_type=sa.Integer(), nullable=False)
    op.alter_column("bot_quotes", "valid_until", existing_type=sa.DateTime(), nullable=False)
    op.alter_column("bot_quotes", "version", existing_type=sa.Integer(), server_default=None)

    op.create_foreign_key("fk_bot_quotes_replaces", "bot_quotes", "bot_quotes", ["replaces_quote_id"], ["id"])
    op.create_unique_constraint("uq_bot_quotes_replaces", "bot_quotes", ["replaces_quote_id"])
    op.create_unique_constraint(
        "uq_bot_quotes_mission_number_version", "bot_quotes", ["mission_id", "quote_number", "version"]
    )
    op.create_check_constraint("ck_bot_quotes_status", "bot_quotes", f"status IN {STATUSES}")
    op.create_check_constraint("ck_bot_quotes_amount_positive", "bot_quotes", "amount > 0")
    op.create_check_constraint("ck_bot_quotes_version_positive", "bot_quotes", "version >= 1")
    op.create_check_constraint("ck_bot_quotes_number_positive", "bot_quotes", "quote_number >= 1")
    op.create_check_constraint(
        "ck_bot_quotes_version_chain",
        "bot_quotes",
        "(version = 1 AND replaces_quote_id IS NULL) OR (version > 1 AND replaces_quote_id IS NOT NULL)",
    )
    op.create_index(
        "uq_bot_quotes_one_pending_per_provider",
        "bot_quotes",
        ["mission_id", "provider_account_id"],
        unique=True,
        postgresql_where=sa.text("status = 'pending'"),
        sqlite_where=sa.text("status = 'pending'"),
    )

    op.create_table(
        "bot_quote_lines",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("quote_id", sa.Integer(), nullable=False),
        sa.Column("position", sa.Integer(), nullable=False),
        sa.Column("description", sa.String(length=120), nullable=False),
        sa.Column("quantity", sa.Numeric(precision=10, scale=2), nullable=False),
        sa.Column("unit_price", sa.Numeric(precision=14, scale=2), nullable=False),
        sa.Column("line_total", sa.Numeric(precision=14, scale=2), nullable=False),
        sa.CheckConstraint("position >= 1", name="ck_bot_quote_lines_position"),
        sa.CheckConstraint("quantity > 0", name="ck_bot_quote_lines_quantity"),
        sa.CheckConstraint("unit_price > 0", name="ck_bot_quote_lines_unit_price"),
        sa.CheckConstraint("line_total > 0", name="ck_bot_quote_lines_total"),
        sa.ForeignKeyConstraint(["quote_id"], ["bot_quotes.id"]),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("quote_id", "position", name="uq_bot_quote_lines_position"),
    )
    op.create_index(op.f("ix_bot_quote_lines_quote_id"), "bot_quote_lines", ["quote_id"], unique=False)
    bind.execute(
        sa.text(
            "INSERT INTO bot_quote_lines (quote_id, position, description, quantity, unit_price, line_total) "
            "SELECT id, 1, :description, 1, amount, amount FROM bot_quotes"
        ),
        {"description": DEFAULT_LINE},
    )


def downgrade() -> None:
    bind = op.get_bind()
    _refuse_if_any(
        bind,
        "SELECT id FROM bot_quotes WHERE version > 1 OR status = 'replaced' "
        "OR id IN (SELECT quote_id FROM bot_quote_lines GROUP BY quote_id HAVING count(*) > 1)",
        "Des devis ont plusieurs versions ou plusieurs lignes : la descente les perdrait",
    )
    op.drop_index(op.f("ix_bot_quote_lines_quote_id"), table_name="bot_quote_lines")
    op.drop_table("bot_quote_lines")
    op.drop_index("uq_bot_quotes_one_pending_per_provider", table_name="bot_quotes")
    for name in (
        "ck_bot_quotes_version_chain",
        "ck_bot_quotes_number_positive",
        "ck_bot_quotes_version_positive",
        "ck_bot_quotes_amount_positive",
        "ck_bot_quotes_status",
    ):
        op.drop_constraint(name, "bot_quotes", type_="check")
    op.drop_constraint("uq_bot_quotes_mission_number_version", "bot_quotes", type_="unique")
    op.drop_constraint("uq_bot_quotes_replaces", "bot_quotes", type_="unique")
    op.drop_constraint("fk_bot_quotes_replaces", "bot_quotes", type_="foreignkey")
    op.drop_column("bot_quotes", "valid_until")
    op.drop_column("bot_quotes", "replaces_quote_id")
    op.drop_column("bot_quotes", "version")
    op.drop_column("bot_quotes", "quote_number")
    op.alter_column(
        "bot_quotes",
        "amount",
        existing_type=sa.Numeric(precision=14, scale=2),
        type_=sa.Float(),
        existing_nullable=False,
    )
