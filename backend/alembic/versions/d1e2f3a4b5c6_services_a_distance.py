"""Les 6 services à distance (réseaux sociaux et publicité, assistance
virtuelle et saisie de données, traduction, comptabilité, cours en ligne,
plans et dessin technique), avant « Autre service ».

Choix de Ben du 2027-01-02. Les valeurs sont figées dans
`backend/app/catalogue_services_a_distance.py`, que `database.init_db()`
applique aussi aux bases de test.
"""

from alembic import op

from backend.app import catalogue_services_a_distance

revision = "d1e2f3a4b5c6"
down_revision = "a7c8d9e0f1b2"
branch_labels = None
depends_on = None


def upgrade() -> None:
    catalogue_services_a_distance.appliquer(op.get_bind())


def downgrade() -> None:
    # Refuse avant toute écriture si un service ajouté sert déjà.
    catalogue_services_a_distance.revenir(op.get_bind())
