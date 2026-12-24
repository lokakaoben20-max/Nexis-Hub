"""Interrupteur `service` : le mode maintenance (backend/app/maintenance.py)

Ajoute `service` aux noms permis des interrupteurs et de leur journal, et
crée sa ligne, ouverte : rien ne change tant qu'un admin ne l'a pas coupé.
La ligne existe dès le départ pour que les délais qui se déclenchent la
tiennent en partage (`maintenance.hold_running`).

Descente refusée si le service a déjà été coupé une fois : son journal ne
s'efface jamais.

Revision ID: b8c9d0e1f2a3
Revises: a7b8c9d0e1f2
Create Date: 2026-12-23
"""
from datetime import datetime, timezone
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op


revision: str = "b8c9d0e1f2a3"
down_revision: Union[str, Sequence[str], None] = "a7b8c9d0e1f2"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

NAMES = "name IN ('collections', 'payouts', 'service')"
OLD_NAMES = "name IN ('collections', 'payouts')"
CONSTRAINTS = (("money_switches", "ck_money_switches_name"), ("money_switch_events", "ck_money_switch_events_name"))


def _names(names: str) -> None:
    for table, constraint in CONSTRAINTS:
        with op.batch_alter_table(table) as batch:
            batch.drop_constraint(constraint, type_="check")
            batch.create_check_constraint(constraint, names)


def upgrade() -> None:
    _names(NAMES)
    op.execute(
        sa.text(
            "INSERT INTO money_switches (name, is_open, changed_at, reason)"
            " VALUES ('service', true, :now, 'Interrupteur créé ouvert')"
        ).bindparams(now=datetime.now(timezone.utc).replace(tzinfo=None))
    )


def downgrade() -> None:
    connection = op.get_bind()
    used = connection.execute(sa.text("SELECT count(*) FROM money_switch_events WHERE name = 'service'")).scalar_one()
    if used:
        raise RuntimeError(f"{used} changement(s) du mode maintenance au journal, jamais effacé(s) ; descente refusée")
    op.execute(sa.text("DELETE FROM money_switches WHERE name = 'service'"))
    _names(OLD_NAMES)
