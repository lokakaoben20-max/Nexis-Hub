"""Décisions d'argent des admins rattachées au compte, pas seulement à Telegram.

Les admins décident désormais depuis l'application (demandes signées par le
téléphone), où personne n'a d'identifiant Telegram. Chaque décision garde
donc le compte Nexis de l'admin :

- `payouts.decided_by_account_id` (validation ou refus d'un retrait) ;
- `payment_intents.resolved_by_account_id` (montant reçu différent) ;
- `money_switches.changed_by_account_id` et
  `money_switch_events.by_account_id` (interrupteurs).

Les colonnes `*_telegram_id` restent : elles disent d'où venait la décision
quand c'était le bot. Un changement d'interrupteur peut venir de l'application
(source `app`).

Montée : les décisions déjà prises depuis le bot sont rattachées au compte de
cet identifiant Telegram (table `channel_identities`). Un identifiant sans
compte connu laisse la colonne vide (jamais un compte deviné).

Descente : retire les colonnes. Les décisions prises depuis l'application
perdraient leur auteur : refusée tant qu'il en existe une.

Revision ID: e9f0a1b2c3d4
Revises: d8e9f0a1b2c3
Create Date: 2026-12-12
"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "e9f0a1b2c3d4"
down_revision: Union[str, Sequence[str], None] = "d8e9f0a1b2c3"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

# (table, colonne du compte, colonne Telegram, nom de la clé étrangère)
COLUMNS = (
    ("payouts", "decided_by_account_id", "decided_by_telegram_id", "fk_payouts_decided_by_account"),
    ("payment_intents", "resolved_by_account_id", "resolved_by_telegram_id", "fk_payment_intents_resolved_by_account"),
    ("money_switches", "changed_by_account_id", "changed_by_telegram_id", "fk_money_switches_changed_by_account"),
    ("money_switch_events", "by_account_id", "by_telegram_id", "fk_money_switch_events_by_account"),
)
SOURCES = "source IN ('bot', 'cli', 'app')"
OLD_SOURCES = "source IN ('bot', 'cli')"


def upgrade() -> None:
    for table, column, _telegram, foreign_key in COLUMNS:
        with op.batch_alter_table(table) as batch:
            batch.add_column(sa.Column(column, sa.Integer(), nullable=True))
            batch.create_foreign_key(foreign_key, "accounts", [column], ["id"])
    with op.batch_alter_table("money_switch_events") as batch:
        batch.drop_constraint("ck_money_switch_events_source", type_="check")
        batch.create_check_constraint("ck_money_switch_events_source", SOURCES)
    for table, column, telegram, _foreign_key in COLUMNS:
        op.execute(
            sa.text(
                f"UPDATE {table} SET {column} = ("
                " SELECT identity.account_id FROM channel_identities AS identity"
                f" WHERE identity.channel = 'telegram' AND identity.external_id = CAST({table}.{telegram} AS VARCHAR)"
                f") WHERE {telegram} IS NOT NULL"
            )
        )


def downgrade() -> None:
    connection = op.get_bind()
    for table, column, telegram, _foreign_key in COLUMNS:
        app_only = connection.execute(
            sa.text(f"SELECT COUNT(*) FROM {table} WHERE {column} IS NOT NULL AND {telegram} IS NULL")
        ).scalar_one()
        if app_only:
            raise RuntimeError(
                f"{table} : {app_only} décision(s) prise(s) depuis l'application perdraient leur auteur ; descente refusée"
            )
    with op.batch_alter_table("money_switch_events") as batch:
        batch.drop_constraint("ck_money_switch_events_source", type_="check")
        batch.create_check_constraint("ck_money_switch_events_source", OLD_SOURCES)
    for table, column, _telegram, foreign_key in reversed(COLUMNS):
        with op.batch_alter_table(table) as batch:
            batch.drop_constraint(foreign_key, type_="foreignkey")
            batch.drop_column(column)
