"""Photos de profil : une par personne, vérifiée pour un prestataire.

- `stored_files.purpose` accepte `profile_photo` (coffre des photos).
- Table neuve `profile_photos` : une ligne par photo envoyée (règles dans
  backend/app/photos_profil.py). Au plus une photo acceptée vivante et une
  photo pas encore acceptée vivante par personne (index partiels).
- Décision de Ben du 27/12/2026 : à l'arrivée, le client voit la photo du
  prestataire acceptée par un vérificateur, comparée à la pièce. Un
  prestataire n'est activé qu'avec elle : un profil activé sans photo
  acceptée (toutes les bases existantes, la table étant neuve) repasse « à
  vérifier », sans badge. Un profil suspendu n'est pas touché : son
  rétablissement l'exige déjà.

Descente : refusée dès qu'une photo de profil existe (elle serait perdue).
L'ancienne activation ne se reconstruit pas.

Revision ID: b4d5e6f7a8c9
Revises: a9c8e7d6b5f4
Create Date: 2026-12-27
"""

from datetime import datetime
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "b4d5e6f7a8c9"
down_revision: Union[str, None] = "a9c8e7d6b5f4"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

OLD_PURPOSES = "('service_photo', 'identity_recto', 'identity_verso', 'identity_video')"
NEW_PURPOSES = "('service_photo', 'identity_recto', 'identity_verso', 'identity_video', 'profile_photo')"


def upgrade() -> None:
    with op.batch_alter_table("stored_files") as batch:
        batch.drop_constraint("ck_stored_files_purpose", type_="check")
        batch.create_check_constraint("ck_stored_files_purpose", f"purpose IN {NEW_PURPOSES}")

    op.create_table(
        "profile_photos",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("account_id", sa.Integer(), nullable=False),
        sa.Column("file_id", sa.String(length=32), nullable=False),
        sa.Column("status", sa.String(length=12), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("decided_by_account_id", sa.Integer(), nullable=True),
        sa.Column("decided_at", sa.DateTime(), nullable=True),
        sa.Column("reason_code", sa.String(length=20), nullable=True),
        sa.Column("ended_at", sa.DateTime(), nullable=True),
        sa.Column("end_reason", sa.String(length=20), nullable=True),
        sa.CheckConstraint("status IN ('unchecked', 'pending', 'approved', 'rejected')", name="ck_profile_photos_status"),
        sa.CheckConstraint(
            "end_reason IS NULL OR end_reason IN ('replaced', 'removed', 'rejected', 'identity_revoked')",
            name="ck_profile_photos_end_reason",
        ),
        sa.CheckConstraint("(ended_at IS NULL) = (end_reason IS NULL)", name="ck_profile_photos_ended"),
        sa.CheckConstraint(
            "reason_code IS NULL OR reason_code IN ('face_mismatch', 'not_a_face', 'unclear', 'other')",
            name="ck_profile_photos_reason_code",
        ),
        sa.CheckConstraint(
            "(status IN ('approved', 'rejected')) = (decided_by_account_id IS NOT NULL)"
            " AND (decided_by_account_id IS NULL) = (decided_at IS NULL)",
            name="ck_profile_photos_decision",
        ),
        sa.CheckConstraint(
            "(status = 'rejected') = (reason_code IS NOT NULL)"
            " AND (status <> 'rejected' OR end_reason = 'rejected')",
            name="ck_profile_photos_rejected",
        ),
        sa.ForeignKeyConstraint(["account_id"], ["accounts.id"]),
        sa.ForeignKeyConstraint(["file_id"], ["stored_files.id"]),
        sa.ForeignKeyConstraint(["decided_by_account_id"], ["accounts.id"]),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("file_id"),
    )
    op.create_index("ix_profile_photos_account_id", "profile_photos", ["account_id"])
    op.create_index("ix_profile_photos_status_created", "profile_photos", ["status", "created_at"])
    op.create_index(
        "uq_profile_photos_one_approved", "profile_photos", ["account_id"], unique=True,
        postgresql_where=sa.text("ended_at IS NULL AND status = 'approved'"),
        sqlite_where=sa.text("ended_at IS NULL AND status = 'approved'"),
    )
    op.create_index(
        "uq_profile_photos_one_new", "profile_photos", ["account_id"], unique=True,
        postgresql_where=sa.text("ended_at IS NULL AND status IN ('unchecked', 'pending')"),
        sqlite_where=sa.text("ended_at IS NULL AND status IN ('unchecked', 'pending')"),
    )

    # Table neuve : aucun prestataire n'a encore de photo acceptée.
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
            """
        ),
        {"now": datetime.utcnow(), "faux": False},
    )


def downgrade() -> None:
    bind = op.get_bind()
    if bind.execute(sa.text("SELECT COUNT(*) FROM profile_photos")).scalar():
        raise RuntimeError("Descente refusée : des photos de profil existent et seraient perdues.")
    op.drop_index("uq_profile_photos_one_new", table_name="profile_photos")
    op.drop_index("uq_profile_photos_one_approved", table_name="profile_photos")
    op.drop_index("ix_profile_photos_status_created", table_name="profile_photos")
    op.drop_index("ix_profile_photos_account_id", table_name="profile_photos")
    op.drop_table("profile_photos")
    with op.batch_alter_table("stored_files") as batch:
        batch.drop_constraint("ck_stored_files_purpose", type_="check")
        batch.create_check_constraint("ck_stored_files_purpose", f"purpose IN {OLD_PURPOSES}")
