"""Vérification d'identité d'une personne : pièce et vidéo du visage revues
par l'équipe (décisions de Ben du 25/12/2026, backend/app/identite.py).

- `stored_files` accepte les usages `identity_recto`, `identity_verso`,
  `identity_video` et le type `video/mp4` ; gagne `duration_ms` (durée d'une
  vidéo lue par le serveur) ; `sha256` devient vide pour un fichier effacé.
  Les lignes existantes sont des photos : aucune donnée à reprendre.
- `identity_submissions` : un dossier par envoi ; au plus un en attente et un
  accepté par compte.
- `identity_submission_events` : journal des dossiers, jamais modifié.
- `identity_file_reads` : chaque ouverture d'un fichier par l'équipe.
- `identity_reviewers` : le rôle dédié de vérificateur d'identité.

Descente : refuse de tourner s'il existe un fichier d'identité, un dossier
ou un vérificateur (elle ne détruit jamais une donnée).

Revision ID: f1e2d3c4b5a6
Revises: f3a4b5c6d7e8
Create Date: 2026-12-25
"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "f1e2d3c4b5a6"
down_revision: Union[str, Sequence[str], None] = "f3a4b5c6d7e8"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

OLD_PURPOSES = "('service_photo')"
NEW_PURPOSES = "('service_photo', 'identity_recto', 'identity_verso', 'identity_video')"
OLD_TYPES = "('image/jpeg', 'image/png', 'image/webp')"
NEW_TYPES = "('image/jpeg', 'image/png', 'image/webp', 'video/mp4')"


def upgrade() -> None:
    with op.batch_alter_table("stored_files") as batch:
        batch.add_column(sa.Column("duration_ms", sa.Integer(), nullable=True))
        batch.alter_column("sha256", existing_type=sa.String(length=64), nullable=True)
        batch.drop_constraint("ck_stored_files_purpose", type_="check")
        batch.create_check_constraint("ck_stored_files_purpose", f"purpose IN {NEW_PURPOSES}")
        batch.drop_constraint("ck_stored_files_content_type", type_="check")
        batch.create_check_constraint("ck_stored_files_content_type", f"content_type IN {NEW_TYPES}")
        batch.create_check_constraint("ck_stored_files_duration", "(content_type = 'video/mp4') = (duration_ms IS NOT NULL)")
        batch.create_check_constraint(
            "ck_stored_files_video_purpose", "(content_type = 'video/mp4') = (purpose = 'identity_video')"
        )
        batch.create_check_constraint("ck_stored_files_sha256", "sha256 IS NOT NULL OR deleted_at IS NOT NULL")

    op.create_table(
        "identity_submissions",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("account_id", sa.Integer(), nullable=False),
        sa.Column("document_type", sa.String(length=20), nullable=False),
        sa.Column("recto_file_id", sa.String(length=32), nullable=False),
        sa.Column("verso_file_id", sa.String(length=32), nullable=True),
        sa.Column("video_file_id", sa.String(length=32), nullable=False),
        sa.Column("head_turns", sa.String(length=12), nullable=False),
        sa.Column("video_duration_ms", sa.Integer(), nullable=False),
        sa.Column("device_id", sa.Integer(), nullable=False),
        sa.Column("platform", sa.String(length=10), nullable=False),
        sa.Column("app_version", sa.String(length=20), nullable=False),
        sa.Column("attestation_source", sa.String(length=40), nullable=False),
        sa.Column("status", sa.String(length=12), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("superseded_at", sa.DateTime(), nullable=True),
        sa.Column("decided_by_account_id", sa.Integer(), nullable=True),
        sa.Column("decided_at", sa.DateTime(), nullable=True),
        sa.Column("reason_code", sa.String(length=20), nullable=True),
        sa.Column("reason_text", sa.Text(), nullable=True),
        sa.Column("legal_hold_reason", sa.Text(), nullable=True),
        sa.Column("legal_hold_at", sa.DateTime(), nullable=True),
        sa.Column("legal_hold_by_account_id", sa.Integer(), nullable=True),
        sa.CheckConstraint(
            "document_type IN ('voter_card', 'driving_licence', 'passport')",
            name="ck_identity_submissions_document_type",
        ),
        sa.CheckConstraint(
            "status IN ('submitted', 'approved', 'rejected', 'superseded', 'revoked')",
            name="ck_identity_submissions_status",
        ),
        sa.CheckConstraint("head_turns IN ('left,right', 'right,left')", name="ck_identity_submissions_head_turns"),
        sa.CheckConstraint(
            "reason_code IS NULL OR reason_code IN ('unreadable', 'document_expired', 'face_mismatch',"
            " 'video_incomplete', 'name_mismatch', 'other')",
            name="ck_identity_submissions_reason_code",
        ),
        sa.CheckConstraint("(document_type = 'passport') = (verso_file_id IS NULL)", name="ck_identity_submissions_verso"),
        sa.CheckConstraint("video_duration_ms > 0", name="ck_identity_submissions_video_duration"),
        sa.CheckConstraint(
            "(status IN ('submitted', 'superseded') AND decided_by_account_id IS NULL AND decided_at IS NULL)"
            " OR (status IN ('approved', 'rejected', 'revoked') AND decided_by_account_id IS NOT NULL AND decided_at IS NOT NULL)",
            name="ck_identity_submissions_decision",
        ),
        sa.CheckConstraint("(status IN ('rejected', 'revoked')) = (reason_code IS NOT NULL)", name="ck_identity_submissions_reason"),
        sa.CheckConstraint("(status = 'superseded') = (superseded_at IS NOT NULL)", name="ck_identity_submissions_superseded"),
        sa.CheckConstraint(
            "(legal_hold_reason IS NULL) = (legal_hold_at IS NULL)"
            " AND (legal_hold_reason IS NULL) = (legal_hold_by_account_id IS NULL)",
            name="ck_identity_submissions_legal_hold",
        ),
        sa.ForeignKeyConstraint(["account_id"], ["accounts.id"]),
        sa.ForeignKeyConstraint(["recto_file_id"], ["stored_files.id"]),
        sa.ForeignKeyConstraint(["verso_file_id"], ["stored_files.id"]),
        sa.ForeignKeyConstraint(["video_file_id"], ["stored_files.id"]),
        sa.ForeignKeyConstraint(["device_id"], ["devices.id"]),
        sa.ForeignKeyConstraint(["decided_by_account_id"], ["accounts.id"]),
        sa.ForeignKeyConstraint(["legal_hold_by_account_id"], ["accounts.id"]),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("recto_file_id"),
        sa.UniqueConstraint("verso_file_id"),
        sa.UniqueConstraint("video_file_id"),
    )
    op.create_index(
        "uq_identity_submissions_one_pending", "identity_submissions", ["account_id"], unique=True,
        postgresql_where=sa.text("status = 'submitted'"), sqlite_where=sa.text("status = 'submitted'"),
    )
    op.create_index(
        "uq_identity_submissions_one_approved", "identity_submissions", ["account_id"], unique=True,
        postgresql_where=sa.text("status = 'approved'"), sqlite_where=sa.text("status = 'approved'"),
    )
    op.create_index("ix_identity_submissions_status_created", "identity_submissions", ["status", "created_at"])
    op.create_index("ix_identity_submissions_account_created", "identity_submissions", ["account_id", "created_at"])

    op.create_table(
        "identity_submission_events",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("submission_id", sa.Integer(), nullable=False),
        sa.Column("action", sa.String(length=20), nullable=False),
        sa.Column("actor_account_id", sa.Integer(), nullable=True),
        sa.Column("detail", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.CheckConstraint(
            "action IN ('submitted', 'superseded', 'approved', 'rejected', 'revoked', 'hold_set', 'hold_cleared', 'purged')",
            name="ck_identity_submission_events_action",
        ),
        sa.ForeignKeyConstraint(["submission_id"], ["identity_submissions.id"]),
        sa.ForeignKeyConstraint(["actor_account_id"], ["accounts.id"]),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_identity_submission_events_submission", "identity_submission_events", ["submission_id", "id"])

    op.create_table(
        "identity_file_reads",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("submission_id", sa.Integer(), nullable=False),
        sa.Column("file_id", sa.String(length=32), nullable=False),
        sa.Column("reader_account_id", sa.Integer(), nullable=False),
        sa.Column("channel", sa.String(length=12), nullable=False),
        sa.Column("read_at", sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(["submission_id"], ["identity_submissions.id"]),
        sa.ForeignKeyConstraint(["file_id"], ["stored_files.id"]),
        sa.ForeignKeyConstraint(["reader_account_id"], ["accounts.id"]),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_identity_file_reads_submission", "identity_file_reads", ["submission_id", "read_at"])
    op.create_index("ix_identity_file_reads_reader", "identity_file_reads", ["reader_account_id", "read_at"])

    op.create_table(
        "identity_reviewers",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("account_id", sa.Integer(), nullable=False),
        sa.Column("granted_at", sa.DateTime(), nullable=False),
        sa.Column("granted_reason", sa.Text(), nullable=False),
        sa.Column("revoked_at", sa.DateTime(), nullable=True),
        sa.Column("revoked_reason", sa.Text(), nullable=True),
        sa.ForeignKeyConstraint(["account_id"], ["accounts.id"]),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_identity_reviewers_account_id", "identity_reviewers", ["account_id"])
    op.create_index(
        "uq_identity_reviewers_active_account", "identity_reviewers", ["account_id"], unique=True,
        postgresql_where=sa.text("revoked_at IS NULL"), sqlite_where=sa.text("revoked_at IS NULL"),
    )


def downgrade() -> None:
    bind = op.get_bind()
    used = (
        bind.execute(sa.text("SELECT COUNT(*) FROM identity_submissions")).scalar()
        + bind.execute(sa.text("SELECT COUNT(*) FROM identity_reviewers")).scalar()
        + bind.execute(sa.text("SELECT COUNT(*) FROM stored_files WHERE purpose <> 'service_photo'")).scalar()
    )
    if used:
        raise RuntimeError("Descente refusée : des dossiers d'identité, leurs fichiers ou des vérificateurs existent.")
    op.drop_table("identity_reviewers")
    op.drop_table("identity_file_reads")
    op.drop_table("identity_submission_events")
    op.drop_table("identity_submissions")
    with op.batch_alter_table("stored_files") as batch:
        batch.drop_constraint("ck_stored_files_sha256", type_="check")
        batch.drop_constraint("ck_stored_files_video_purpose", type_="check")
        batch.drop_constraint("ck_stored_files_duration", type_="check")
        batch.drop_constraint("ck_stored_files_content_type", type_="check")
        batch.create_check_constraint("ck_stored_files_content_type", f"content_type IN {OLD_TYPES}")
        batch.drop_constraint("ck_stored_files_purpose", type_="check")
        batch.create_check_constraint("ck_stored_files_purpose", f"purpose IN {OLD_PURPOSES}")
        batch.alter_column("sha256", existing_type=sa.String(length=64), nullable=False)
        batch.drop_column("duration_ms")
