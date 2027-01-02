"""Les 9 services à domicile (énergie solaire et groupes, soudure,
désinsectisation, TV/antennes/caméras, vitrerie, réparation de téléphones,
mécanique, esthétique et ongles, cuisine à domicile), avant « Autre
service ».

Choix de Ben du 2027-01-02. Les valeurs sont figées dans
`backend/app/catalogue_services_a_domicile.py`, que `database.init_db()`
applique aussi aux bases de test.
"""

from alembic import op

from backend.app import catalogue_services_a_domicile

revision = "b7c8d9e0a1f2"
down_revision = "d1e2f3a4b5c6"
branch_labels = None
depends_on = None


def upgrade() -> None:
    catalogue_services_a_domicile.appliquer(op.get_bind())


def downgrade() -> None:
    # Refuse avant toute écriture si un service ajouté sert déjà.
    catalogue_services_a_domicile.revenir(op.get_bind())
