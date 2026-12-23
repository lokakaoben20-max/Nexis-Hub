"""Publie aussi la politique de confidentialité, document à lire (pas à cocher)."""

from alembic import op
import sqlalchemy as sa

revision = "c9d0e1f2a3b4"
down_revision = "b8c9d0e1f2a3"
branch_labels = None
depends_on = None

_AVANT = "document_key IN ('cgu', 'conditions_prestataires')"
_APRES = "document_key IN ('cgu', 'conditions_prestataires', 'politique_confidentialite')"


def upgrade() -> None:
    with op.batch_alter_table("legal_document_versions") as batch:
        batch.drop_constraint("ck_legal_document_versions_key", type_="check")
        batch.create_check_constraint("ck_legal_document_versions_key", _APRES)


def downgrade() -> None:
    # Une version publiée n'est jamais effacée : on ne revient pas en arrière
    # si la politique a déjà été publiée.
    published = op.get_bind().execute(
        sa.text("SELECT 1 FROM legal_document_versions WHERE document_key = 'politique_confidentialite' LIMIT 1")
    ).first()
    if published:
        raise RuntimeError("Une politique de confidentialité est publiée : elle ne peut pas être effacée.")
    with op.batch_alter_table("legal_document_versions") as batch:
        batch.drop_constraint("ck_legal_document_versions_key", type_="check")
        batch.create_check_constraint("ck_legal_document_versions_key", _AVANT)
