"""Les 24 communes de Kinshasa pour tous les canaux (« Autre commune » est
supprimée), et le nom et la commune du profil client (demandés par l'app
à l'inscription).

Décision de Ben du 2026-12-04. Les valeurs sont figées dans
`backend/app/catalogue_communes_kinshasa.py`, que `database.init_db()`
applique aussi aux bases de test.
"""

from alembic import op
import sqlalchemy as sa

from backend.app import catalogue_communes_kinshasa

revision = "5e1c0a9d7b21"
down_revision = "b1c2d3e5f6a7"
branch_labels = None
depends_on = None


def upgrade() -> None:
    catalogue_communes_kinshasa.appliquer(op.get_bind())
    # Colonnes vides permises : les clients Telegram et WhatsApp déjà
    # inscrits n'ont donné ni nom ni commune.
    op.add_column("client_profiles", sa.Column("last_name", sa.String(255), nullable=True))
    op.add_column("client_profiles", sa.Column("commune", sa.String(64), nullable=True))
    op.create_foreign_key(
        "fk_client_profiles_commune_communes", "client_profiles", "communes", ["commune"], ["name"]
    )


def downgrade() -> None:
    # Refuse avant toute écriture si une commune ajoutée sert déjà.
    catalogue_communes_kinshasa.revenir(op.get_bind())
    op.drop_constraint("fk_client_profiles_commune_communes", "client_profiles", type_="foreignkey")
    op.drop_column("client_profiles", "commune")
    op.drop_column("client_profiles", "last_name")
