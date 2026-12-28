"""Devis : ce qui est figé à l'envoi pour le PDF.

`bot_quotes.document_facts` garde, avec chaque devis, le nom de qui l'émet,
le service, la spécialité, la commune, la date de validité promise et les versions des conditions que le
prestataire avait acceptées (backend/app/devis_pdf.py). Le PDF ne lit que
cela : un changement de nom ensuite ne change aucun devis envoyé.

Devis existants : remplis avec les noms connus au moment de la migration, et
aucune version de conditions (`terms` vide) : elle n'avait pas été
enregistrée, on ne l'invente pas.

Descente : refusée s'il existe un devis qui porte ses versions de conditions,
elles seraient perdues.

Revision ID: f3a4b5c6d7e8
Revises: e2f3a4b5c6d7
Create Date: 2026-12-25
"""

import json
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "f3a4b5c6d7e8"
down_revision: Union[str, Sequence[str], None] = "e2f3a4b5c6d7"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

quotes = sa.table("bot_quotes", sa.column("id", sa.Integer), sa.column("document_facts", sa.JSON))

EXISTING = """
    SELECT q.id, p.full_name, m.service, m.commune, s.name_fr, s.name_ln, s.name_en, sp.names, q.valid_until
    FROM bot_quotes q
    JOIN bot_missions m ON m.mission_id = q.mission_id
    LEFT JOIN provider_profiles p ON p.account_id = q.provider_account_id
    LEFT JOIN services s ON s.key = m.service
    LEFT JOIN specialties sp ON sp.service_key = m.service AND sp.code = m.specialty_code
    ORDER BY q.id
"""


def upgrade() -> None:
    with op.batch_alter_table("bot_quotes") as batch:
        batch.add_column(sa.Column("document_facts", sa.JSON(), nullable=True))
    bind = op.get_bind()
    for quote_id, name, service, commune, fr, ln, en, specialty, valid_until in bind.execute(sa.text(EXISTING)).fetchall():
        # SQLite rend le JSON en texte, Postgres en objet.
        specialty = json.loads(specialty) if isinstance(specialty, str) else specialty
        facts = {
            "issuer": {"kind": "individual", "name": name or ""},
            "service": {"fr": fr or service, "ln": ln or service, "en": en or service},
            "specialty": specialty,
            "commune": commune or None,
            "valid_until": valid_until if isinstance(valid_until, str) else valid_until.isoformat(),
            "terms": [],
        }
        bind.execute(quotes.update().where(quotes.c.id == quote_id).values(document_facts=facts))
    with op.batch_alter_table("bot_quotes") as batch:
        batch.alter_column("document_facts", existing_type=sa.JSON(), nullable=False)


def downgrade() -> None:
    for (facts,) in op.get_bind().execute(sa.select(quotes.c.document_facts)):
        if facts["terms"]:
            raise RuntimeError("Descente refusée : des devis portent les versions des conditions acceptées.")
    with op.batch_alter_table("bot_quotes") as batch:
        batch.drop_column("document_facts")
