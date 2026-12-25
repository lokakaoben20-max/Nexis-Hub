"""Comptes entreprises : socle en base.

Une entreprise est un compte `accounts` de type `organization`, avec son
propre portefeuille, géré par des personnes (conception du 27/11/2026,
décisions de Ben du 27 et du 28/11).

- `accounts.kind` : `person` pour toutes les lignes existantes, ou
  `organization`. Unicité (id, kind), cible des clés composées.
- `channel_identities`, `devices`, `admin_roles` : colonne `account_kind`
  figée à `person` et clé composée vers accounts(id, kind). Un compte
  entreprise ne peut ni se connecter (canal, appareil, donc session) ni être
  admin : la base le refuse, même si le code se trompait.
- Tables neuves, vides : `organizations` (nom et numéros légaux normalisés,
  uniques parmi les entreprises ni refusées ni fermées), `organization_members`
  (un seul représentant actif, un seul lien vivant par personne) et
  `organization_events` (journal).

Rien n'est déplacé ; le grand livre n'est pas touché.

Descente : refusée dès qu'un compte entreprise existe, son portefeuille et
son historique seraient perdus.

Revision ID: c0e1a2b3d4f5
Revises: f3a4b5c6d7e8
Create Date: 2026-12-25
"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "c0e1a2b3d4f5"
down_revision: Union[str, Sequence[str], None] = "f3a4b5c6d7e8"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

PERSON_ONLY_TABLES = ("channel_identities", "devices", "admin_roles")
NOT_RELEASED = "status NOT IN ('rejected', 'closed')"
LIVE = "status IN ('invited', 'active')"


def _person_kind() -> sa.Column:
    return sa.Column("account_kind", sa.String(12), nullable=False, server_default="person")


def upgrade() -> None:
    with op.batch_alter_table("accounts") as batch:
        batch.add_column(sa.Column("kind", sa.String(12), nullable=False, server_default="person"))
        batch.create_check_constraint("ck_accounts_kind", "kind IN ('person', 'organization')")
        batch.create_check_constraint(
            "ck_accounts_organization_without_phone",
            "kind = 'person' OR (phone_e164 IS NULL AND phone_verified_at IS NULL)",
        )
        batch.create_unique_constraint("uq_accounts_id_kind", ["id", "kind"])

    for table in PERSON_ONLY_TABLES:
        with op.batch_alter_table(table) as batch:
            batch.add_column(_person_kind())
            batch.create_check_constraint(f"ck_{table}_person_only", "account_kind = 'person'")
            batch.create_foreign_key(
                f"fk_{table}_person_account", "accounts", ["account_id", "account_kind"], ["id", "kind"]
            )

    op.create_table(
        "organizations",
        sa.Column("account_id", sa.Integer(), primary_key=True, autoincrement=False),
        sa.Column("account_kind", sa.String(12), nullable=False, server_default="organization"),
        sa.Column("legal_name", sa.String(200), nullable=False),
        sa.Column("name_key", sa.String(200), nullable=False),
        sa.Column("legal_form", sa.String(20), nullable=False),
        sa.Column("activity", sa.String(10), nullable=False),
        sa.Column("rccm", sa.String(64), nullable=False),
        sa.Column("rccm_key", sa.String(64), nullable=False),
        sa.Column("idnat", sa.String(64), nullable=False),
        sa.Column("idnat_key", sa.String(64), nullable=False),
        sa.Column("nif", sa.String(64), nullable=False),
        sa.Column("nif_key", sa.String(64), nullable=False),
        sa.Column("commune", sa.String(64), sa.ForeignKey("communes.name"), nullable=False),
        sa.Column("email", sa.String(254), nullable=True),
        sa.Column("status", sa.String(24), nullable=False),
        sa.Column("created_by_account_id", sa.Integer(), nullable=False),
        sa.Column("created_by_kind", sa.String(12), nullable=False, server_default="person"),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
        sa.Column("name_locked_at", sa.DateTime(), nullable=True),
        sa.Column("verified_at", sa.DateTime(), nullable=True),
        sa.Column("closed_at", sa.DateTime(), nullable=True),
        sa.CheckConstraint("account_kind = 'organization'", name="ck_organizations_organization_only"),
        sa.ForeignKeyConstraint(
            ["account_id", "account_kind"], ["accounts.id", "accounts.kind"], name="fk_organizations_organization_account"
        ),
        sa.ForeignKeyConstraint(
            ["created_by_account_id", "created_by_kind"],
            ["accounts.id", "accounts.kind"],
            name="fk_organizations_created_by_person",
        ),
        sa.CheckConstraint("created_by_kind = 'person'", name="ck_organizations_created_by_person"),
        sa.CheckConstraint(
            "status IN ('draft', 'pending_verification', 'correction_requested', 'verified', 'rejected',"
            " 'suspended', 'closed')",
            name="ck_organizations_status",
        ),
        sa.CheckConstraint(
            "legal_form IN ('sarl', 'sarlu', 'sa', 'establishment', 'other')", name="ck_organizations_legal_form"
        ),
        sa.CheckConstraint("activity IN ('provides', 'orders', 'both')", name="ck_organizations_activity"),
        sa.CheckConstraint(
            "(verified_at IS NOT NULL AND status IN ('verified', 'suspended'))"
            " OR (verified_at IS NULL AND status NOT IN ('verified', 'suspended'))",
            name="ck_organizations_verified_status",
        ),
        sa.CheckConstraint("verified_at IS NULL OR name_locked_at IS NOT NULL", name="ck_organizations_name_locked"),
        sa.CheckConstraint(
            "(status = 'closed' AND closed_at IS NOT NULL) OR (status <> 'closed' AND closed_at IS NULL)",
            name="ck_organizations_closed",
        ),
        sa.CheckConstraint(
            "length(trim(legal_name)) > 0 AND length(name_key) > 0 AND length(rccm_key) > 0"
            " AND length(idnat_key) > 0 AND length(nif_key) > 0",
            name="ck_organizations_not_blank",
        ),
    )
    for key in ("name_key", "rccm_key", "idnat_key", "nif_key"):
        op.create_index(
            f"uq_organizations_{key}",
            "organizations",
            [key],
            unique=True,
            postgresql_where=sa.text(NOT_RELEASED),
            sqlite_where=sa.text(NOT_RELEASED),
        )
    op.create_index("ix_organizations_status", "organizations", ["status"])
    op.create_index("ix_organizations_created_by_account_id", "organizations", ["created_by_account_id"])

    op.create_table(
        "organization_members",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column(
            "organization_account_id", sa.Integer(), sa.ForeignKey("organizations.account_id"), nullable=False
        ),
        sa.Column("person_account_id", sa.Integer(), nullable=False),
        sa.Column("person_kind", sa.String(12), nullable=False, server_default="person"),
        sa.Column("role", sa.String(20), nullable=False),
        sa.Column("status", sa.String(10), nullable=False),
        sa.Column("rights", sa.JSON(), nullable=True),
        sa.Column("invited_by_account_id", sa.Integer(), sa.ForeignKey("accounts.id"), nullable=True),
        sa.Column("invited_at", sa.DateTime(), nullable=False),
        sa.Column("responded_at", sa.DateTime(), nullable=True),
        sa.Column("revoked_at", sa.DateTime(), nullable=True),
        sa.Column("revoked_by_account_id", sa.Integer(), sa.ForeignKey("accounts.id"), nullable=True),
        sa.Column("revoked_reason", sa.String(200), nullable=True),
        sa.CheckConstraint("person_kind = 'person'", name="ck_organization_members_person_only"),
        sa.ForeignKeyConstraint(
            ["person_account_id", "person_kind"], ["accounts.id", "accounts.kind"], name="fk_organization_members_person"
        ),
        sa.CheckConstraint(
            "role IN ('representative', 'manager', 'accountant', 'worker')", name="ck_organization_members_role"
        ),
        sa.CheckConstraint(
            "status IN ('invited', 'active', 'declined', 'revoked')", name="ck_organization_members_status"
        ),
        sa.CheckConstraint(
            "(status = 'invited' AND responded_at IS NULL AND revoked_at IS NULL)"
            " OR (status IN ('active', 'declined') AND responded_at IS NOT NULL AND revoked_at IS NULL)"
            " OR (status = 'revoked' AND revoked_at IS NOT NULL)",
            name="ck_organization_members_dates",
        ),
        sa.CheckConstraint(
            "(revoked_at IS NULL AND revoked_by_account_id IS NULL AND revoked_reason IS NULL)"
            " OR (revoked_at IS NOT NULL AND revoked_reason IS NOT NULL)",
            name="ck_organization_members_revocation",
        ),
    )
    op.create_index(
        "uq_organization_members_live",
        "organization_members",
        ["organization_account_id", "person_account_id"],
        unique=True,
        postgresql_where=sa.text(LIVE),
        sqlite_where=sa.text(LIVE),
    )
    for status in ("active", "invited"):
        where = f"role = 'representative' AND status = '{status}'"
        op.create_index(
            f"uq_organization_members_{status}_representative",
            "organization_members",
            ["organization_account_id"],
            unique=True,
            postgresql_where=sa.text(where),
            sqlite_where=sa.text(where),
        )
    op.create_index(
        "ix_organization_members_person_status", "organization_members", ["person_account_id", "status"]
    )

    op.create_table(
        "organization_events",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column(
            "organization_account_id", sa.Integer(), sa.ForeignKey("organizations.account_id"), nullable=False
        ),
        sa.Column("actor_account_id", sa.Integer(), sa.ForeignKey("accounts.id"), nullable=True),
        sa.Column("kind", sa.String(40), nullable=False),
        sa.Column("details", sa.JSON(), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
    )
    op.create_index(
        "ix_organization_events_organization_id", "organization_events", ["organization_account_id", "id"]
    )


def downgrade() -> None:
    organizations = (
        op.get_bind().execute(sa.text("SELECT count(*) FROM accounts WHERE kind <> 'person'")).scalar()
    )
    if organizations:
        raise RuntimeError(
            f"{organizations} compte(s) entreprise : retour arrière impossible sans perdre leur portefeuille."
        )
    op.drop_index("ix_organization_events_organization_id", table_name="organization_events")
    op.drop_table("organization_events")
    op.drop_index("ix_organization_members_person_status", table_name="organization_members")
    for status in ("invited", "active"):
        op.drop_index(f"uq_organization_members_{status}_representative", table_name="organization_members")
    op.drop_index("uq_organization_members_live", table_name="organization_members")
    op.drop_table("organization_members")
    op.drop_index("ix_organizations_created_by_account_id", table_name="organizations")
    op.drop_index("ix_organizations_status", table_name="organizations")
    for key in ("nif_key", "idnat_key", "rccm_key", "name_key"):
        op.drop_index(f"uq_organizations_{key}", table_name="organizations")
    op.drop_table("organizations")

    for table in reversed(PERSON_ONLY_TABLES):
        with op.batch_alter_table(table) as batch:
            batch.drop_constraint(f"fk_{table}_person_account", type_="foreignkey")
            batch.drop_constraint(f"ck_{table}_person_only", type_="check")
            batch.drop_column("account_kind")

    with op.batch_alter_table("accounts") as batch:
        batch.drop_constraint("uq_accounts_id_kind", type_="unique")
        batch.drop_constraint("ck_accounts_organization_without_phone", type_="check")
        batch.drop_constraint("ck_accounts_kind", type_="check")
        batch.drop_column("kind")
