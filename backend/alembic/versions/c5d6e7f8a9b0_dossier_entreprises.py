"""Dossier des entreprises : documents légaux, décision de l'équipe,
conditions des entreprises acceptées au nom de l'entreprise.

- stored_files : nouvel usage `organization_document` (RCCM, IDNAT, NIF,
  pouvoir), dans le coffre général ;
- legal_document_versions : nouveau document `conditions_entreprises` ;
- legal_acceptances : rôle `organization` (acceptation au nom d'une
  entreprise) et `accepted_by_account_id`, la personne qui a coché ;
- organization_submissions, organization_submission_files,
  organization_file_reads : dossiers, leurs documents, et le journal de
  chaque ouverture d'un document par l'équipe.

Revision ID: c5d6e7f8a9b0
Revises: b4d5e6f7a8c9
Create Date: 2026-12-27
"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "c5d6e7f8a9b0"
down_revision: Union[str, None] = "b4d5e6f7a8c9"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

OLD_PURPOSES = "('service_photo', 'identity_recto', 'identity_verso', 'identity_video', 'profile_photo')"
NEW_PURPOSES = "('service_photo', 'identity_recto', 'identity_verso', 'identity_video', 'profile_photo', 'organization_document')"
OLD_DOCUMENTS = "('cgu', 'conditions_prestataires')"
NEW_DOCUMENTS = "('cgu', 'conditions_prestataires', 'conditions_entreprises')"
OLD_ROLES = "('client', 'provider')"
NEW_ROLES = "('client', 'provider', 'organization')"
REASONS = (
    "('unreadable_document', 'document_mismatch', 'name_mismatch', 'missing_mandate',"
    " 'invalid_number', 'suspected_fraud', 'other')"
)


def upgrade() -> None:
    with op.batch_alter_table("stored_files") as batch:
        batch.drop_constraint("ck_stored_files_purpose", type_="check")
        batch.create_check_constraint("ck_stored_files_purpose", f"purpose IN {NEW_PURPOSES}")
    with op.batch_alter_table("legal_document_versions") as batch:
        batch.drop_constraint("ck_legal_document_versions_key", type_="check")
        batch.create_check_constraint("ck_legal_document_versions_key", f"document_key IN {NEW_DOCUMENTS}")
    with op.batch_alter_table("legal_acceptances") as batch:
        batch.add_column(sa.Column("accepted_by_account_id", sa.Integer(), nullable=True))
        batch.alter_column("role", existing_type=sa.String(length=10), type_=sa.String(length=12), existing_nullable=False)
        batch.create_foreign_key("fk_legal_acceptances_accepted_by", "accounts", ["accepted_by_account_id"], ["id"])
        batch.drop_constraint("ck_legal_acceptances_role", type_="check")
        batch.create_check_constraint("ck_legal_acceptances_role", f"role IN {NEW_ROLES}")
        batch.create_check_constraint(
            "ck_legal_acceptances_accepted_by", "(role = 'organization') = (accepted_by_account_id IS NOT NULL)"
        )

    op.create_table(
        "organization_submissions",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("organization_account_id", sa.Integer(), nullable=False),
        sa.Column("status", sa.String(length=24), nullable=False),
        sa.Column("submitted_by_account_id", sa.Integer(), nullable=False),
        sa.Column("submitted_at", sa.DateTime(), nullable=False),
        sa.Column("representative_is_manager", sa.Boolean(), nullable=False),
        sa.Column("decided_by_account_id", sa.Integer(), nullable=True),
        sa.Column("decided_at", sa.DateTime(), nullable=True),
        sa.Column("reason_code", sa.String(length=30), nullable=True),
        sa.Column("message", sa.Text(), nullable=True),
        sa.CheckConstraint(
            "status IN ('submitted', 'approved', 'correction_requested', 'rejected')",
            name="ck_organization_submissions_status",
        ),
        sa.CheckConstraint(
            f"reason_code IS NULL OR reason_code IN {REASONS}", name="ck_organization_submissions_reason_code"
        ),
        sa.CheckConstraint(
            "(status = 'submitted' AND decided_at IS NULL AND decided_by_account_id IS NULL AND reason_code IS NULL)"
            " OR (status = 'approved' AND decided_at IS NOT NULL AND decided_by_account_id IS NOT NULL"
            " AND reason_code IS NULL)"
            " OR (status IN ('correction_requested', 'rejected') AND decided_at IS NOT NULL"
            " AND decided_by_account_id IS NOT NULL AND reason_code IS NOT NULL)",
            name="ck_organization_submissions_decision",
        ),
        sa.ForeignKeyConstraint(["organization_account_id"], ["organizations.account_id"]),
        sa.ForeignKeyConstraint(["submitted_by_account_id"], ["accounts.id"]),
        sa.ForeignKeyConstraint(["decided_by_account_id"], ["accounts.id"]),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        op.f("ix_organization_submissions_organization_account_id"),
        "organization_submissions",
        ["organization_account_id"],
        unique=False,
    )
    op.create_index(
        "ix_organization_submissions_status", "organization_submissions", ["status", "submitted_at"], unique=False
    )
    op.create_index(
        "uq_organization_submissions_pending",
        "organization_submissions",
        ["organization_account_id"],
        unique=True,
        postgresql_where=sa.text("status = 'submitted'"),
        sqlite_where=sa.text("status = 'submitted'"),
    )
    op.create_table(
        "organization_submission_files",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("submission_id", sa.Integer(), nullable=False),
        sa.Column("kind", sa.String(length=12), nullable=False),
        sa.Column("file_id", sa.String(length=32), nullable=False),
        sa.CheckConstraint(
            "kind IN ('rccm', 'idnat', 'nif', 'mandate')", name="ck_organization_submission_files_kind"
        ),
        sa.ForeignKeyConstraint(["submission_id"], ["organization_submissions.id"]),
        sa.ForeignKeyConstraint(["file_id"], ["stored_files.id"]),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("submission_id", "kind", name="uq_organization_submission_files_kind"),
        sa.UniqueConstraint("file_id", name="uq_organization_submission_files_file"),
    )
    op.create_table(
        "organization_file_reads",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("submission_id", sa.Integer(), nullable=False),
        sa.Column("file_id", sa.String(length=32), nullable=False),
        sa.Column("reader_account_id", sa.Integer(), nullable=False),
        sa.Column("read_at", sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(["submission_id"], ["organization_submissions.id"]),
        sa.ForeignKeyConstraint(["file_id"], ["stored_files.id"]),
        sa.ForeignKeyConstraint(["reader_account_id"], ["accounts.id"]),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_organization_file_reads_submission", "organization_file_reads", ["submission_id", "read_at"], unique=False
    )
    op.create_index(
        op.f("ix_organization_file_reads_reader_account_id"),
        "organization_file_reads",
        ["reader_account_id"],
        unique=False,
    )


def downgrade() -> None:
    bind = op.get_bind()
    if bind.execute(sa.text("SELECT COUNT(*) FROM organization_submissions")).scalar():
        raise RuntimeError("Descente refusée : des dossiers d'entreprise existent et seraient perdus.")
    if bind.execute(
        sa.text(
            "SELECT COUNT(*) FROM stored_files WHERE purpose = 'organization_document'"
        )
    ).scalar():
        raise RuntimeError("Descente refusée : des documents d'entreprise existent et seraient perdus.")
    if bind.execute(
        sa.text(
            "SELECT COUNT(*) FROM legal_document_versions WHERE document_key = 'conditions_entreprises'"
        )
    ).scalar():
        raise RuntimeError("Descente refusée : les conditions des entreprises sont publiées.")
    op.drop_index(op.f("ix_organization_file_reads_reader_account_id"), table_name="organization_file_reads")
    op.drop_index("ix_organization_file_reads_submission", table_name="organization_file_reads")
    op.drop_table("organization_file_reads")
    op.drop_table("organization_submission_files")
    op.drop_index("uq_organization_submissions_pending", table_name="organization_submissions")
    op.drop_index("ix_organization_submissions_status", table_name="organization_submissions")
    op.drop_index(
        op.f("ix_organization_submissions_organization_account_id"), table_name="organization_submissions"
    )
    op.drop_table("organization_submissions")
    with op.batch_alter_table("legal_acceptances") as batch:
        batch.drop_constraint("ck_legal_acceptances_accepted_by", type_="check")
        batch.drop_constraint("ck_legal_acceptances_role", type_="check")
        batch.create_check_constraint("ck_legal_acceptances_role", f"role IN {OLD_ROLES}")
        batch.drop_constraint("fk_legal_acceptances_accepted_by", type_="foreignkey")
        batch.drop_column("accepted_by_account_id")
        batch.alter_column("role", existing_type=sa.String(length=12), type_=sa.String(length=10), existing_nullable=False)
    with op.batch_alter_table("legal_document_versions") as batch:
        batch.drop_constraint("ck_legal_document_versions_key", type_="check")
        batch.create_check_constraint("ck_legal_document_versions_key", f"document_key IN {OLD_DOCUMENTS}")
    with op.batch_alter_table("stored_files") as batch:
        batch.drop_constraint("ck_stored_files_purpose", type_="check")
        batch.create_check_constraint("ck_stored_files_purpose", f"purpose IN {OLD_PURPOSES}")
