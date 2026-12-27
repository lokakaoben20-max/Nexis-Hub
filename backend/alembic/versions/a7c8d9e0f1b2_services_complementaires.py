"""Les 8 services qui manquaient pour publier les 68 spécialités
(peinture, déménagement, électroménager, montage et petites réparations,
bureautique, rédaction et correction, création web, montage vidéo et
sous-titrage), avant « Autre service ».

Demande de Ben du 2026-12-27. Les valeurs sont figées dans
`backend/app/catalogue_services_complementaires.py`, que
`database.init_db()` applique aussi aux bases de test.
"""

from alembic import op

from backend.app import catalogue_services_complementaires

revision = "a7c8d9e0f1b2"
down_revision = "b4d5e6f7a8c9"
branch_labels = None
depends_on = None


def upgrade() -> None:
    catalogue_services_complementaires.appliquer(op.get_bind())


def downgrade() -> None:
    # Refuse avant toute écriture si un service ajouté sert déjà.
    catalogue_services_complementaires.revenir(op.get_bind())
