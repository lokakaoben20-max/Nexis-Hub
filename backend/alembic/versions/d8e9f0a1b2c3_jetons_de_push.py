"""Push des téléphones : jetons et envois par téléphone (notifications, PR 2).

- Nouvelle table `device_push_tokens` : un jeton FCM ou APNs par téléphone,
  séparé par environnement (test, production).
- `notification_deliveries.device_id` : un envoi push vise un téléphone. Les
  canaux `fcm` et `apns` s'ajoutent à `telegram` et `whatsapp`.
- Unicité : au plus un envoi par bot (`notification_id`, `channel`, sans
  téléphone) et un par téléphone (`notification_id`, `device_id`).

Rien n'est recopié à la montée (aucun push n'existait).

Descente : les envois push déjà terminés sont retirés (la notification reste
dans la cloche) ; refusée tant qu'un push attend, part ou est incertain.

Revision ID: d8e9f0a1b2c3
Revises: c7d8e9f0a1b2
Create Date: 2026-12-11
"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "d8e9f0a1b2c3"
down_revision: Union[str, Sequence[str], None] = "c7d8e9f0a1b2"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

CHANNELS = "channel IN ('telegram', 'whatsapp', 'fcm', 'apns')"
OLD_CHANNELS = "channel IN ('telegram', 'whatsapp')"
PUSH_DEVICE = "(channel IN ('fcm', 'apns')) = (device_id IS NOT NULL)"


def upgrade() -> None:
    op.create_table(
        "device_push_tokens",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("device_id", sa.Integer(), nullable=False),
        sa.Column("service", sa.String(length=8), nullable=False),
        sa.Column("environment", sa.String(length=12), nullable=False),
        sa.Column("token", sa.String(length=512), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
        sa.Column("disabled_at", sa.DateTime(), nullable=True),
        sa.Column("disabled_reason", sa.String(length=60), nullable=True),
        sa.ForeignKeyConstraint(["device_id"], ["devices.id"]),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("device_id", name="uq_device_push_tokens_device"),
        sa.UniqueConstraint("service", "token", name="uq_device_push_tokens_token"),
        sa.CheckConstraint("service IN ('fcm', 'apns')", name="ck_device_push_tokens_service"),
        sa.CheckConstraint("environment IN ('test', 'production')", name="ck_device_push_tokens_environment"),
        sa.CheckConstraint(
            "(disabled_at IS NULL AND disabled_reason IS NULL) OR (disabled_at IS NOT NULL AND disabled_reason IS NOT NULL)",
            name="ck_device_push_tokens_disabled_reason",
        ),
    )

    with op.batch_alter_table("notification_deliveries") as batch:
        batch.add_column(sa.Column("device_id", sa.Integer(), nullable=True))
        batch.create_foreign_key("fk_notification_deliveries_device", "devices", ["device_id"], ["id"])
        batch.drop_constraint("uq_notification_deliveries_channel", type_="unique")
        batch.drop_constraint("ck_notification_deliveries_channel", type_="check")
        batch.create_check_constraint("ck_notification_deliveries_channel", CHANNELS)
        batch.create_check_constraint("ck_notification_deliveries_push_device", PUSH_DEVICE)
    op.create_index(op.f("ix_notification_deliveries_device_id"), "notification_deliveries", ["device_id"])
    op.create_index(
        "uq_notification_deliveries_bot", "notification_deliveries", ["notification_id", "channel"], unique=True,
        postgresql_where=sa.text("device_id IS NULL"), sqlite_where=sa.text("device_id IS NULL"),
    )
    op.create_index(
        "uq_notification_deliveries_device", "notification_deliveries", ["notification_id", "device_id"], unique=True,
        postgresql_where=sa.text("device_id IS NOT NULL"), sqlite_where=sa.text("device_id IS NOT NULL"),
    )


def downgrade() -> None:
    """À lancer expéditeurs arrêtés. Sur Postgres, la table des envois est en
    plus verrouillée pendant la vérification et l'effacement des push : un
    expéditeur encore actif ne peut pas en prendre un entre les deux."""
    connection = op.get_bind()
    if connection.dialect.name == "postgresql":
        connection.execute(sa.text("LOCK TABLE notification_deliveries IN EXCLUSIVE MODE"))
    if connection.execute(
        sa.text(
            "SELECT 1 FROM notification_deliveries WHERE device_id IS NOT NULL"
            " AND status IN ('pending', 'sending', 'uncertain') LIMIT 1"
        )
    ).first():
        raise RuntimeError("Retour impossible pour le moment : un push attend ou part. Réessayer quand il est réglé.")
    connection.execute(sa.text("DELETE FROM notification_deliveries WHERE device_id IS NOT NULL"))

    op.drop_index("uq_notification_deliveries_device", table_name="notification_deliveries")
    op.drop_index("uq_notification_deliveries_bot", table_name="notification_deliveries")
    op.drop_index(op.f("ix_notification_deliveries_device_id"), table_name="notification_deliveries")
    with op.batch_alter_table("notification_deliveries") as batch:
        batch.drop_constraint("ck_notification_deliveries_push_device", type_="check")
        batch.drop_constraint("ck_notification_deliveries_channel", type_="check")
        batch.create_check_constraint("ck_notification_deliveries_channel", OLD_CHANNELS)
        batch.create_unique_constraint("uq_notification_deliveries_channel", ["notification_id", "channel"])
        batch.drop_constraint("fk_notification_deliveries_device", type_="foreignkey")
        batch.drop_column("device_id")
    op.drop_table("device_push_tokens")
