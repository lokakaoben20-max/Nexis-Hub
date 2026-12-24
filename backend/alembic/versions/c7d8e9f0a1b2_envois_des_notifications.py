"""Un état d'envoi par canal, et la cloche de l'app (notifications, PR 1).

Avant : la table `notifications` portait à la fois le message et l'état de
son seul envoi (canal, statut, essais...). Une personne pourra être prévenue
par plusieurs canaux (bot, téléphones) : l'état d'envoi passe dans une table
à part, `notification_deliveries`, une ligne par notification et par canal.

Montée :

1. chaque notification qui avait un canal reçoit son envoi, avec **tout**
   son état recopié tel quel (statut, essais, incertitudes, heures,
   identifiant du message, erreur, modèle WhatsApp exigé). L'envoi garde
   l'identifiant de la notification : les statuts de Meta déjà en route
   (`nexis:<id>:<essai>:<signature>`) visent donc toujours le bon envoi ;
2. une notification sans canal (`failed`, `no_channel`, compte de l'app
   seule) n'a pas d'envoi : c'est exactement ce que dit la nouvelle règle
   (l'alerte admin a déjà été écrite à l'époque) ;
3. `audience` : `admin` pour les alertes de l'équipe, reconnues à leur
   événement (`ADMIN_EVENT_PREFIXES` : toutes les alertes écrites par
   `enqueue_admins`, vérifié par backend/tests/test_cloche.py), `person`
   pour les autres ; `read_at` vide (rien n'a encore été lu dans l'app) ;
4. les colonnes d'état sont retirées de `notifications`.

Descente : l'état revient dans `notifications` ; une notification sans envoi
redevient `failed` / `no_channel`, comme avant. `audience` et `read_at`
disparaissent (rien ne les lisait avant). Refusée si une notification a plus
d'un envoi (impossible avec le code de cette version), ou si un envoi
WhatsApp en cours ou incertain a un autre identifiant que sa notification :
le statut de Meta qui l'attend viserait, après la descente, une autre
notification (signature `nexis:<id>:<essai>`). Attendre qu'il soit réglé.

Revision ID: c7d8e9f0a1b2
Revises: b6f1c027a953
Create Date: 2026-12-11
"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "c7d8e9f0a1b2"
down_revision: Union[str, Sequence[str], None] = "b6f1c027a953"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

STATE_COLUMNS = (
    "channel",
    "status",
    "attempts",
    "uncertain_count",
    "next_attempt_at",
    "claimed_at",
    "sent_at",
    "provider_message_id",
    "last_error",
    "template_required",
)
# Événements des alertes de l'équipe (`notifications.enqueue_admins`).
ADMIN_EVENT_PREFIXES = ("admin_", "notification_failed:", "whatsapp_meta:")

OLD_CHECKS = {
    "ck_notifications_status": "status IN ('pending', 'sending', 'sent', 'uncertain', 'failed')",
    "ck_notifications_channel": "channel IS NULL OR channel IN ('telegram', 'whatsapp')",
    "ck_notifications_counters": "attempts >= 0 AND uncertain_count >= 0",
    "ck_notifications_sent_at": "(status = 'sent') = (sent_at IS NOT NULL)",
}


def upgrade() -> None:
    op.create_table(
        "notification_deliveries",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("notification_id", sa.Integer(), nullable=False),
        sa.Column("channel", sa.String(length=16), nullable=False),
        sa.Column("status", sa.String(length=12), nullable=False),
        sa.Column("attempts", sa.Integer(), nullable=False),
        sa.Column("uncertain_count", sa.Integer(), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("next_attempt_at", sa.DateTime(), nullable=True),
        sa.Column("claimed_at", sa.DateTime(), nullable=True),
        sa.Column("sent_at", sa.DateTime(), nullable=True),
        sa.Column("provider_message_id", sa.String(length=200), nullable=True),
        sa.Column("last_error", sa.String(length=200), nullable=True),
        sa.Column("template_required", sa.Boolean(), server_default=sa.text("false"), nullable=False),
        sa.ForeignKeyConstraint(["notification_id"], ["notifications.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("notification_id", "channel", name="uq_notification_deliveries_channel"),
        sa.CheckConstraint(
            "status IN ('pending', 'sending', 'sent', 'uncertain', 'failed')", name="ck_notification_deliveries_status"
        ),
        sa.CheckConstraint("channel IN ('telegram', 'whatsapp')", name="ck_notification_deliveries_channel"),
        sa.CheckConstraint("attempts >= 0 AND uncertain_count >= 0", name="ck_notification_deliveries_counters"),
        sa.CheckConstraint("(status = 'sent') = (sent_at IS NOT NULL)", name="ck_notification_deliveries_sent_at"),
    )
    op.create_index("ix_notification_deliveries_due", "notification_deliveries", ["status", "next_attempt_at"])

    connection = op.get_bind()
    connection.execute(
        sa.text(
            "INSERT INTO notification_deliveries (id, notification_id, channel, status, attempts, uncertain_count,"
            " created_at, next_attempt_at, claimed_at, sent_at, provider_message_id, last_error, template_required)"
            " SELECT id, id, channel, status, attempts, uncertain_count, created_at, next_attempt_at, claimed_at,"
            " sent_at, provider_message_id, last_error, template_required"
            " FROM notifications WHERE channel IS NOT NULL"
        )
    )
    if connection.dialect.name == "postgresql":
        # Identifiants écrits à la main : la séquence reprend après le plus grand.
        connection.execute(
            sa.text(
                "SELECT setval(pg_get_serial_sequence('notification_deliveries', 'id'),"
                " COALESCE((SELECT MAX(id) FROM notification_deliveries), 1),"
                " (SELECT COUNT(*) FROM notification_deliveries) > 0)"
            )
        )

    with op.batch_alter_table("notifications") as batch:
        batch.add_column(sa.Column("audience", sa.String(length=8), server_default=sa.text("'person'"), nullable=False))
        batch.add_column(sa.Column("read_at", sa.DateTime(), nullable=True))
    for prefix in ADMIN_EVENT_PREFIXES:
        connection.execute(
            sa.text("UPDATE notifications SET audience = 'admin' WHERE event_key LIKE :pattern ESCAPE '!'"),
            {"pattern": prefix.replace("!", "!!").replace("_", "!_").replace("%", "!%") + "%"},
        )

    op.drop_index("ix_notifications_due", table_name="notifications")
    with op.batch_alter_table("notifications") as batch:
        for name in OLD_CHECKS:
            batch.drop_constraint(name, type_="check")
        for column in STATE_COLUMNS:
            batch.drop_column(column)
        batch.create_check_constraint("ck_notifications_audience", "audience IN ('person', 'admin')")
    op.create_index("ix_notifications_bell", "notifications", ["recipient_account_id", "audience", "id"])


def downgrade() -> None:
    connection = op.get_bind()
    if connection.execute(
        sa.text("SELECT 1 FROM notification_deliveries GROUP BY notification_id HAVING COUNT(*) > 1 LIMIT 1")
    ).first():
        raise RuntimeError("Retour impossible : une notification a plusieurs envois.")
    if connection.execute(
        sa.text(
            "SELECT 1 FROM notification_deliveries WHERE channel = 'whatsapp' AND id <> notification_id"
            " AND status IN ('sending', 'uncertain') LIMIT 1"
        )
    ).first():
        raise RuntimeError(
            "Retour impossible pour le moment : un envoi WhatsApp attend son statut de Meta. Réessayer quand il est réglé."
        )

    op.drop_index("ix_notifications_bell", table_name="notifications")
    with op.batch_alter_table("notifications") as batch:
        batch.drop_constraint("ck_notifications_audience", type_="check")
        batch.add_column(sa.Column("channel", sa.String(length=16), nullable=True))
        batch.add_column(sa.Column("status", sa.String(length=12), nullable=True))
        batch.add_column(sa.Column("attempts", sa.Integer(), nullable=True))
        batch.add_column(sa.Column("uncertain_count", sa.Integer(), nullable=True))
        batch.add_column(sa.Column("next_attempt_at", sa.DateTime(), nullable=True))
        batch.add_column(sa.Column("claimed_at", sa.DateTime(), nullable=True))
        batch.add_column(sa.Column("sent_at", sa.DateTime(), nullable=True))
        batch.add_column(sa.Column("provider_message_id", sa.String(length=200), nullable=True))
        batch.add_column(sa.Column("last_error", sa.String(length=200), nullable=True))
        batch.add_column(sa.Column("template_required", sa.Boolean(), server_default=sa.text("false"), nullable=False))

    copied = ", ".join(
        f"{column} = (SELECT d.{column} FROM notification_deliveries d WHERE d.notification_id = notifications.id)"
        for column in STATE_COLUMNS
    )
    connection.execute(
        sa.text(
            f"UPDATE notifications SET {copied}"
            " WHERE EXISTS (SELECT 1 FROM notification_deliveries d WHERE d.notification_id = notifications.id)"
        )
    )
    connection.execute(
        sa.text(
            "UPDATE notifications SET status = 'failed', attempts = 0, uncertain_count = 0, last_error = 'no_channel'"
            " WHERE NOT EXISTS (SELECT 1 FROM notification_deliveries d WHERE d.notification_id = notifications.id)"
        )
    )

    with op.batch_alter_table("notifications") as batch:
        batch.alter_column("status", existing_type=sa.String(length=12), nullable=False)
        batch.alter_column("attempts", existing_type=sa.Integer(), nullable=False)
        batch.alter_column("uncertain_count", existing_type=sa.Integer(), nullable=False)
        for name, condition in OLD_CHECKS.items():
            batch.create_check_constraint(name, condition)
        batch.drop_column("read_at")
        batch.drop_column("audience")
    op.create_index("ix_notifications_due", "notifications", ["status", "next_attempt_at"])

    op.drop_index("ix_notification_deliveries_due", table_name="notification_deliveries")
    op.drop_table("notification_deliveries")
