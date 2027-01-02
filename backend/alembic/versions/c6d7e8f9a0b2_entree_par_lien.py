"""Entrée dans l'app par un lien du bot, code par SMS, pseudo et besoins.

- `login_challenges.proof` : `code` (toutes les demandes existantes) ou
  `link`. Avec un lien, le numéro n'est pas tapé dans l'app : `phone_e164`
  devient facultatif jusqu'à ce que le canal le prouve, et `link_hash` garde
  l'empreinte du jeton du lien, jamais le lien.
- `login_challenges.delivery` accepte `sms` (code seulement).
- `client_profiles.pseudo` et `client_profiles.needs`, vides pour les profils
  existants.

Descente : refusée dès qu'un pseudo ou des besoins existent (ils seraient
perdus). Les demandes par lien ou par SMS, valables 10 minutes, sont effacées.

Revision ID: c6d7e8f9a0b2
Revises: c5d6e7f8a9b0
Create Date: 2026-12-29
"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "c6d7e8f9a0b2"
down_revision: Union[str, None] = "c5d6e7f8a9b0"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    with op.batch_alter_table("login_challenges") as batch:
        batch.add_column(sa.Column("proof", sa.String(length=4), nullable=False, server_default="code"))
        batch.add_column(sa.Column("link_hash", sa.String(length=64), nullable=True))
        batch.alter_column("phone_e164", existing_type=sa.String(length=32), nullable=True)
        batch.drop_constraint("ck_login_challenges_delivery", type_="check")
        batch.create_check_constraint("ck_login_challenges_delivery", "delivery IN ('whatsapp', 'telegram', 'sms')")
        batch.drop_constraint("ck_login_challenges_consumed_needs_code", type_="check")
        batch.create_check_constraint(
            "ck_login_challenges_consumed_needs_code",
            "consumed_at IS NULL OR code_hash IS NOT NULL OR link_hash IS NOT NULL",
        )
        batch.create_check_constraint("ck_login_challenges_proof", "proof IN ('code', 'link')")
        batch.create_check_constraint(
            "ck_login_challenges_proof_secret",
            "(proof = 'code' AND link_hash IS NULL) OR (proof = 'link' AND code_hash IS NULL AND delivery <> 'sms')",
        )
        batch.create_check_constraint(
            "ck_login_challenges_phone_known", "phone_e164 IS NOT NULL OR (proof = 'link' AND link_hash IS NULL)"
        )
    with op.batch_alter_table("client_profiles") as batch:
        batch.add_column(sa.Column("pseudo", sa.String(length=40), nullable=True))
        batch.add_column(sa.Column("needs", sa.JSON(), nullable=False, server_default="[]"))


def downgrade() -> None:
    bind = op.get_bind()
    kept = "SELECT COUNT(*) FROM client_profiles WHERE pseudo IS NOT NULL OR CAST(needs AS TEXT) <> '[]'"
    if bind.execute(sa.text(kept)).scalar():
        raise RuntimeError("Descente refusée : des pseudos ou des besoins existent et seraient perdus.")
    with op.batch_alter_table("client_profiles") as batch:
        batch.drop_column("needs")
        batch.drop_column("pseudo")
    bind.execute(sa.text("DELETE FROM login_challenges WHERE proof = 'link' OR delivery = 'sms'"))
    with op.batch_alter_table("login_challenges") as batch:
        batch.drop_constraint("ck_login_challenges_phone_known", type_="check")
        batch.drop_constraint("ck_login_challenges_proof_secret", type_="check")
        batch.drop_constraint("ck_login_challenges_proof", type_="check")
        batch.drop_constraint("ck_login_challenges_consumed_needs_code", type_="check")
        batch.create_check_constraint(
            "ck_login_challenges_consumed_needs_code", "consumed_at IS NULL OR code_hash IS NOT NULL"
        )
        batch.drop_constraint("ck_login_challenges_delivery", type_="check")
        batch.create_check_constraint("ck_login_challenges_delivery", "delivery IN ('whatsapp', 'telegram')")
        batch.alter_column("phone_e164", existing_type=sa.String(length=32), nullable=False)
        batch.drop_column("link_hash")
        batch.drop_column("proof")
