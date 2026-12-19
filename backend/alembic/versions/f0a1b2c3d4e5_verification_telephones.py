"""Vérification des téléphones par Apple (App Attest) et Google (Play Integrity).

- `devices.attested_at` et `devices.attestation_source` : la dernière
  vérification réussie et qui l'a faite. Une contrainte de base tient les
  trois colonnes ensemble : pas de téléphone « vérifié » sans preuve datée.
- `device_attestation_challenges` : défis à usage unique (empreinte seule).

Montée : aucun téléphone n'a jamais été vérifié (le serveur ne savait pas le
faire) ; un téléphone marqué « vérifié » sans preuve repasse « non vérifié ».

Descente : les téléphones vérifiés repassent « non vérifiés » (l'ancien code
ne saurait pas faire expirer la vérification), puis colonnes et table sont
retirées.

Revision ID: f0a1b2c3d4e5
Revises: e9f0a1b2c3d4
Create Date: 2026-12-12
"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "f0a1b2c3d4e5"
down_revision: Union[str, Sequence[str], None] = "e9f0a1b2c3d4"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

PROOF = (
    "(attestation = 'verified' AND attested_at IS NOT NULL AND attestation_source IS NOT NULL)"
    " OR (attestation = 'unverified' AND attested_at IS NULL AND attestation_source IS NULL)"
)
SOURCES = "attestation_source IN ('apple_app_attest', 'google_play_integrity')"


def upgrade() -> None:
    op.execute(sa.text("UPDATE devices SET attestation = 'unverified' WHERE attestation = 'verified'"))
    with op.batch_alter_table("devices") as batch:
        batch.add_column(sa.Column("attested_at", sa.DateTime(), nullable=True))
        batch.add_column(sa.Column("attestation_source", sa.String(length=24), nullable=True))
        batch.create_check_constraint("ck_devices_attestation_proof", PROOF)
        batch.create_check_constraint("ck_devices_attestation_source", SOURCES)
    op.create_table(
        "device_attestation_challenges",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("device_id", sa.Integer(), nullable=False),
        sa.Column("challenge_hash", sa.String(length=64), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("expires_at", sa.DateTime(), nullable=False),
        sa.Column("used_at", sa.DateTime(), nullable=True),
        sa.CheckConstraint("expires_at > created_at", name="ck_device_attestation_challenges_expiry"),
        sa.ForeignKeyConstraint(["device_id"], ["devices.id"]),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("challenge_hash", name="uq_device_attestation_challenges_hash"),
    )
    op.create_index(
        "ix_device_attestation_challenges_device_id", "device_attestation_challenges", ["device_id"], unique=False
    )


def downgrade() -> None:
    op.drop_index("ix_device_attestation_challenges_device_id", table_name="device_attestation_challenges")
    op.drop_table("device_attestation_challenges")
    op.execute(
        sa.text(
            "UPDATE devices SET attestation = 'unverified', attested_at = NULL, attestation_source = NULL"
            " WHERE attestation = 'verified'"
        )
    )
    with op.batch_alter_table("devices") as batch:
        batch.drop_constraint("ck_devices_attestation_source", type_="check")
        batch.drop_constraint("ck_devices_attestation_proof", type_="check")
        batch.drop_column("attestation_source")
        batch.drop_column("attested_at")
