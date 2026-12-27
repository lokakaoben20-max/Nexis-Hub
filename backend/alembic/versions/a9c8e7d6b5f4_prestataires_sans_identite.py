"""Prestataires activés sans identité acceptée : de nouveau « à vérifier ».

Depuis le 27/12/2026 (décision de Ben), un prestataire n'est activé qu'avec
une identité acceptée par un vérificateur (pièce + vidéo dans l'app,
`identite.personne_verifiee`). Un profil activé plus tôt, sur l'ancienne
photo de pièce et le selfie du bot Telegram, ne respecte pas cette règle :
il repasse « à vérifier », sans badge, et ne reçoit plus de demandes tant
que son identité n'est pas acceptée puis le profil revu dans la console.

Un profil suspendu n'est pas touché : son rétablissement exige déjà une
identité acceptée.

Descente : rien à défaire (l'ancienne activation ne se reconstruit pas).

Revision ID: a9c8e7d6b5f4
Revises: c0e1a2b3d4f5
Create Date: 2026-12-27
"""

from datetime import datetime
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "a9c8e7d6b5f4"
down_revision: Union[str, None] = "c0e1a2b3d4f5"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.get_bind().execute(
        sa.text(
            """
            UPDATE provider_profiles
               SET verified_at = NULL,
                   status = 'pending_verification',
                   badge = CASE WHEN badge = 'verified' THEN 'pending' ELSE badge END,
                   updated_at = :now
             WHERE verified_at IS NOT NULL
               AND is_suspended = :faux
               AND NOT EXISTS (
                   SELECT 1 FROM identity_submissions s
                    WHERE s.account_id = provider_profiles.account_id
                      AND s.status = 'approved'
               )
            """
        ),
        {"now": datetime.utcnow(), "faux": False},
    )


def downgrade() -> None:
    pass
