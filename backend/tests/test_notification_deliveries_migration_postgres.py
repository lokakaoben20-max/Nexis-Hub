"""Migration c7d8e9f0a1b2 (envois des notifications) sur un vrai Postgres.

Chaque notification qui avait un canal reçoit son envoi avec tout son état
recopié et le même identifiant (les statuts de Meta déjà en route restent
reconnus) ; une notification sans canal n'en a pas ; les alertes de l'équipe
sont marquées `admin`. Au retour, chaque notification retrouve exactement son
ancien état. Ne s'exécute que si `NEXIS_TEST_POSTGRES_URL` désigne un
serveur Postgres de test (base neuve créée pour le test).
"""

import os
from datetime import datetime

import pytest
from sqlalchemy import create_engine, inspect, text
from sqlalchemy.exc import IntegrityError

from backend.tests.test_app_devices_migration import alembic

URL = os.getenv("NEXIS_TEST_POSTGRES_URL", "")
REVISION = "c7d8e9f0a1b2"
PREVIOUS = "b6f1c027a953"
STATE = (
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

pytestmark = pytest.mark.skipif(not URL, reason="NEXIS_TEST_POSTGRES_URL absent : pas de Postgres de test")


@pytest.fixture
def engine(monkeypatch, postgres_db_url):
    monkeypatch.setenv("DATABASE_URL", postgres_db_url)
    engine = create_engine(postgres_db_url, future=True)
    yield engine
    engine.dispose()


T0 = datetime(2026, 12, 10, 9, 0, 0)
T1 = datetime(2026, 12, 10, 9, 1, 0)

# (événement, clé de message, état) : un exemple de chaque état d'envoi.
OLD_ROWS = [
    ("quote_received:1", "new_quote_received_client", dict(channel="telegram", status="pending", attempts=0, uncertain_count=0, next_attempt_at=T0)),
    ("quote_received:2", "new_quote_received_client", dict(channel="telegram", status="sending", attempts=1, uncertain_count=0, next_attempt_at=T0, claimed_at=T1)),
    ("quote_received:3", "new_quote_received_client", dict(channel="whatsapp", status="sent", attempts=2, uncertain_count=1, sent_at=T1, claimed_at=T1, provider_message_id="wamid.ABC", template_required=True)),
    ("quote_received:4", "new_quote_received_client", dict(channel="whatsapp", status="uncertain", attempts=1, uncertain_count=1, next_attempt_at=T1, claimed_at=T0, last_error="transport:ReadTimeout")),
    ("quote_received:5", "new_quote_received_client", dict(channel="telegram", status="failed", attempts=3, uncertain_count=0, last_error="telegram_502")),
    ("new_device:9", "app_new_device_alert", dict(channel=None, status="failed", attempts=0, uncertain_count=0, last_error="no_channel")),
    ("notification_failed:5", "admin_notification_failed", dict(channel="telegram", status="pending", attempts=0, uncertain_count=0, next_attempt_at=T0)),
    # Alerte de l'équipe dont la clé de message ne commence pas par admin_.
    ("admin_daily_analytics:2026-12-10", "daily_analytics_admin_report", dict(channel="telegram", status="sent", attempts=1, uncertain_count=0, sent_at=T1, claimed_at=T1, provider_message_id="77")),
]


def _insert_old(connection, account_id):
    ids = {}
    for event_key, message_key, state in OLD_ROWS:
        values = {column: None for column in STATE} | {"template_required": False} | state
        ids[event_key] = connection.execute(
            text(
                "INSERT INTO notifications (event_key, recipient_account_id, message_key, params, buttons, created_at,"
                f" {', '.join(STATE)}) VALUES (:event_key, :account, :message_key, '{{\"mission_id\": 42}}', '[]', :created,"
                f" {', '.join(':' + column for column in STATE)}) RETURNING id"
            ),
            {"event_key": event_key, "account": account_id, "message_key": message_key, "created": T0, **values},
        ).scalar_one()
    return ids


def _old_state(connection):
    rows = connection.execute(text(f"SELECT id, event_key, {', '.join(STATE)} FROM notifications ORDER BY id")).mappings().all()
    return {row["event_key"]: dict(row) for row in rows}


def test_each_send_state_moves_to_its_delivery_and_comes_back_unchanged(engine):
    alembic("upgrade", PREVIOUS)
    with engine.begin() as connection:
        account_id = connection.execute(
            text("INSERT INTO accounts (roles, language, created_at) VALUES ('[]', 'fr', now()) RETURNING id")
        ).scalar_one()
        ids = _insert_old(connection, account_id)
        before = _old_state(connection)

    alembic("upgrade", REVISION)

    columns = {column["name"] for column in inspect(engine).get_columns("notifications")}
    assert not set(STATE) & columns and {"audience", "read_at"} <= columns
    with engine.begin() as connection:
        deliveries = {
            row["notification_id"]: dict(row)
            for row in connection.execute(text("SELECT * FROM notification_deliveries")).mappings()
        }
        audiences = dict(connection.execute(text("SELECT event_key, audience FROM notifications")).all())
        read = connection.execute(text("SELECT COUNT(*) FROM notifications WHERE read_at IS NOT NULL")).scalar_one()

    # Sans canal : pas d'envoi. Les autres : même identifiant, même état.
    assert set(deliveries) == {notification_id for key, notification_id in ids.items() if key != "new_device:9"}
    for event_key, notification_id in ids.items():
        if event_key == "new_device:9":
            continue
        delivery = deliveries[notification_id]
        assert delivery["id"] == notification_id
        assert {column: delivery[column] for column in STATE} == {column: before[event_key][column] for column in STATE}
    assert audiences == {key: ("admin" if key.startswith(("notification_failed:", "admin_")) else "person") for key in ids}
    assert read == 0

    with engine.begin() as connection:
        # La séquence reprend après les identifiants recopiés.
        new_id = connection.execute(
            text(
                "INSERT INTO notification_deliveries (notification_id, channel, status, attempts, uncertain_count, created_at)"
                " VALUES (:notification, 'whatsapp', 'pending', 0, 0, now()) RETURNING id"
            ),
            {"notification": ids["quote_received:1"]},
        ).scalar_one()
        assert new_id > max(ids.values())
        connection.execute(text("DELETE FROM notification_deliveries WHERE id = :id"), {"id": new_id})
    for statement in (
        # Un seul envoi par canal pour une notification.
        f"INSERT INTO notification_deliveries (notification_id, channel, status, attempts, uncertain_count, created_at)"
        f" VALUES ({ids['quote_received:1']}, 'telegram', 'pending', 0, 0, now())",
        # « Envoyé » sans heure d'envoi.
        f"INSERT INTO notification_deliveries (notification_id, channel, status, attempts, uncertain_count, created_at)"
        f" VALUES ({ids['new_device:9']}, 'telegram', 'sent', 1, 0, now())",
        # Canal inconnu.
        f"INSERT INTO notification_deliveries (notification_id, channel, status, attempts, uncertain_count, created_at)"
        f" VALUES ({ids['new_device:9']}, 'sms', 'pending', 0, 0, now())",
        # Destinataire inconnu.
        f"UPDATE notifications SET audience = 'tous' WHERE id = {ids['new_device:9']}",
    ):
        with pytest.raises(IntegrityError), engine.begin() as connection:
            connection.execute(text(statement))

    alembic("downgrade", PREVIOUS)

    assert "notification_deliveries" not in inspect(engine).get_table_names()
    with engine.begin() as connection:
        assert _old_state(connection) == before

    # Et de nouveau vers la dernière version.
    alembic("upgrade", "head")
    with engine.begin() as connection:
        assert connection.execute(text("SELECT COUNT(*) FROM notification_deliveries")).scalar_one() == len(ids) - 1


def test_the_way_back_is_refused_when_a_notification_has_two_deliveries(engine):
    alembic("upgrade", REVISION)
    with engine.begin() as connection:
        account_id = connection.execute(
            text("INSERT INTO accounts (roles, language, created_at) VALUES ('[]', 'fr', now()) RETURNING id")
        ).scalar_one()
        notification_id = connection.execute(
            text(
                "INSERT INTO notifications (event_key, recipient_account_id, message_key, params, buttons, created_at)"
                " VALUES ('quote_received:1', :account, 'new_quote_received_client', '{}', '[]', now()) RETURNING id"
            ),
            {"account": account_id},
        ).scalar_one()
        for channel in ("telegram", "whatsapp"):
            connection.execute(
                text(
                    "INSERT INTO notification_deliveries (notification_id, channel, status, attempts, uncertain_count, created_at)"
                    " VALUES (:notification, :channel, 'pending', 0, 0, now())"
                ),
                {"notification": notification_id, "channel": channel},
            )

    with pytest.raises(RuntimeError, match="plusieurs envois"):
        alembic("downgrade", PREVIOUS)


def test_the_way_back_waits_for_a_whatsapp_status_of_a_new_delivery(engine):
    """Un envoi WhatsApp créé après la montée, incertain, dont l'identifiant
    diffère de sa notification : son statut viserait une autre notification
    après la descente. La descente attend qu'il soit réglé."""
    alembic("upgrade", REVISION)
    with engine.begin() as connection:
        account_id = connection.execute(
            text("INSERT INTO accounts (roles, language, created_at) VALUES ('[]', 'fr', now()) RETURNING id")
        ).scalar_one()
        first, second = (
            connection.execute(
                text(
                    "INSERT INTO notifications (event_key, recipient_account_id, message_key, params, buttons, created_at)"
                    " VALUES (:event, :account, 'new_quote_received_client', '{}', '[]', now()) RETURNING id"
                ),
                {"event": f"quote_received:{number}", "account": account_id},
            ).scalar_one()
            for number in (1, 2)
        )
        delivery = connection.execute(
            text(
                "INSERT INTO notification_deliveries (notification_id, channel, status, attempts, uncertain_count, created_at,"
                " claimed_at) VALUES (:notification, 'whatsapp', 'uncertain', 1, 1, now(), now()) RETURNING id"
            ),
            {"notification": second},
        ).scalar_one()
    assert delivery != second

    with pytest.raises(RuntimeError, match="attend son statut"):
        alembic("downgrade", PREVIOUS)

    with engine.begin() as connection:
        connection.execute(text("UPDATE notification_deliveries SET status = 'failed' WHERE id = :id"), {"id": delivery})
    alembic("downgrade", PREVIOUS)
    with engine.begin() as connection:
        assert connection.execute(text("SELECT status FROM notifications WHERE id = :id"), {"id": second}).scalar_one() == "failed"
        assert connection.execute(text("SELECT last_error FROM notifications WHERE id = :id"), {"id": first}).scalar_one() == "no_channel"
