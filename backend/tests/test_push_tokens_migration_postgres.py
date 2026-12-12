"""Migration d8e9f0a1b2c3 (jetons de push) sur un vrai Postgres.

Aller : table des jetons, envois par téléphone (un push par téléphone, un
seul envoi par bot et par canal). Retour : refusé tant qu'un push attend ou part ; sinon
les push déjà réglés sont effacés, les envois par bot restent intacts et
l'ancienne règle « un envoi par canal » revient. Ne s'exécute que si
`NEXIS_TEST_POSTGRES_URL` désigne un serveur Postgres de test (base neuve
créée pour le test).
"""

import os
from datetime import datetime

import pytest
from sqlalchemy import create_engine, inspect, text
from sqlalchemy.exc import IntegrityError

from backend.tests.test_app_devices_migration import alembic

URL = os.getenv("NEXIS_TEST_POSTGRES_URL", "")
REVISION = "d8e9f0a1b2c3"
PREVIOUS = "c7d8e9f0a1b2"

pytestmark = pytest.mark.skipif(not URL, reason="NEXIS_TEST_POSTGRES_URL absent : pas de Postgres de test")


@pytest.fixture
def engine(monkeypatch, postgres_db_url):
    monkeypatch.setenv("DATABASE_URL", postgres_db_url)
    engine = create_engine(postgres_db_url, future=True)
    yield engine
    engine.dispose()


def _notification_with_phones(connection, phones=2):
    account_id = connection.execute(
        text("INSERT INTO accounts (roles, language, created_at) VALUES ('[]', 'fr', now()) RETURNING id")
    ).scalar_one()
    devices = [
        connection.execute(
            text(
                "INSERT INTO devices (account_id, platform, public_key, key_thumbprint, attestation, app_version, money_unlocked_at, created_at)"
                " VALUES (:account, 'android', 'cle', :thumbprint, 'unverified', '1.0', now(), now()) RETURNING id"
            ),
            {"account": account_id, "thumbprint": f"{number:064d}"},
        ).scalar_one()
        for number in range(phones)
    ]
    notification_id = connection.execute(
        text(
            "INSERT INTO notifications (event_key, recipient_account_id, message_key, params, buttons, created_at)"
            " VALUES ('quote_received:1', :account, 'new_quote_received_client', '{}', '[]', now()) RETURNING id"
        ),
        {"account": account_id},
    ).scalar_one()
    return notification_id, devices


def _delivery(connection, notification_id, channel, status, device_id=None):
    connection.execute(
        text(
            "INSERT INTO notification_deliveries (notification_id, channel, device_id, status, attempts, uncertain_count,"
            " created_at, sent_at) VALUES (:notification, :channel, :device, :status, 0, 0, now(),"
            " :sent_at)"
        ),
        {
            "notification": notification_id, "channel": channel, "device": device_id, "status": status,
            "sent_at": datetime(2026, 12, 11, 9, 0) if status == "sent" else None,
        },
    )


def test_one_push_per_phone_one_bot_send_and_a_clean_way_back(engine):
    alembic("upgrade", REVISION)
    with engine.begin() as connection:
        notification_id, (first, second) = _notification_with_phones(connection)
        _delivery(connection, notification_id, "fcm", "failed", first)
        _delivery(connection, notification_id, "fcm", "sent", second)
        _delivery(connection, notification_id, "telegram", "sent")
    # Un deuxième envoi par le même bot, ou un deuxième push au même
    # téléphone : refusés.
    for channel, device in (("telegram", None), ("fcm", first)):
        with pytest.raises(IntegrityError), engine.begin() as connection:
            _delivery(connection, notification_id, channel, "pending", device)
    # Un push sans téléphone, ou un bot avec téléphone : refusés.
    for channel, device in (("apns", None), ("telegram", first)):
        with pytest.raises(IntegrityError), engine.begin() as connection:
            _delivery(connection, notification_id, channel, "pending", device)

    alembic("downgrade", PREVIOUS)

    assert "device_push_tokens" not in inspect(engine).get_table_names()
    with engine.begin() as connection:
        rows = connection.execute(text("SELECT channel, status FROM notification_deliveries")).all()
    assert rows == [("telegram", "sent")]
    with pytest.raises(IntegrityError), engine.begin() as connection:
        connection.execute(
            text(
                "INSERT INTO notification_deliveries (notification_id, channel, status, attempts, uncertain_count, created_at)"
                " VALUES (:notification, 'telegram', 'pending', 0, 0, now())"
            ),
            {"notification": notification_id},
        )

    alembic("upgrade", REVISION)


@pytest.mark.parametrize("status", ["pending", "sending", "uncertain"])
def test_the_way_back_waits_for_a_push_in_progress(engine, status):
    alembic("upgrade", REVISION)
    with engine.begin() as connection:
        notification_id, (phone,) = _notification_with_phones(connection, phones=1)
        _delivery(connection, notification_id, "apns", status, phone)

    with pytest.raises(RuntimeError, match="un push attend ou part"):
        alembic("downgrade", PREVIOUS)
    with engine.begin() as connection:
        assert connection.execute(text("SELECT count(*) FROM notification_deliveries")).scalar_one() == 1
