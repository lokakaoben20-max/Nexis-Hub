"""Migration e9f0a1b2c3d4 (décisions d'argent des admins rattachées au
compte) sur un vrai Postgres.

Comme test_references_mobile_money_migration.py : ne s'exécute que si
`NEXIS_TEST_POSTGRES_URL` désigne une base Postgres jetable dont le nom finit
par `_test` (son schéma `public` est entièrement effacé).
"""

import pytest
from sqlalchemy import inspect, text

from backend.tests.test_app_devices_migration import alembic
from backend.tests.test_references_mobile_money_migration import URL, _insert_account, engine  # noqa: F401 (fixture)

REVISION = "e9f0a1b2c3d4"
PREVIOUS = "d8e9f0a1b2c3"
ADMIN_TELEGRAM_ID = 555000111
UNKNOWN_TELEGRAM_ID = 555000999

pytestmark = pytest.mark.skipif(not URL, reason="NEXIS_TEST_POSTGRES_URL absent : pas de Postgres de test")


def _insert_mission(connection, client_account_id):
    return connection.execute(
        text(
            "INSERT INTO bot_missions (telegram_id, client_account_id, service, commune, currency, description, urgent,"
            " status, commission_amount, tola_fee, aggregator_fee, total_client, net_provider, created_at,"
            " status_changed_at, reminder_sent_10min, reminder_sent_20min)"
            " VALUES (42, :client, 'service_plomberie', 'Gombe', 'USD', '', false, 'in_progress', 0, 0, 0, 0, 0,"
            " now(), now(), false, false) RETURNING mission_id"
        ),
        {"client": client_account_id},
    ).scalar_one()


def _insert_intent(connection, mission_id, account_id, status):
    connection.execute(
        text(
            "INSERT INTO payment_intents (reference, mission_id, account_id, gateway, operator, phone, amount, currency,"
            " funding_request, status, expires_at, created_at, updated_at)"
            " VALUES ('NXI' || md5(random()::text), :mission, :account, 'simulation', 'mpesa', '+243810000000', 100,"
            " 'USD', '{}', :status, now(), now(), now())"
        ),
        {"mission": mission_id, "account": account_id, "status": status},
    )


def _insert_payout(connection, account_id, status):
    return connection.execute(
        text(
            "INSERT INTO payouts (reference, account_id, gateway, operator, phone, amount, fee, currency, status,"
            " send_count, created_at, updated_at)"
            " VALUES ('NXO' || md5(random()::text), :account, 'simulation', 'airtel', '+243810000000', 50, 1, 'USD',"
            " :status, 0, now(), now()) RETURNING id"
        ),
        {"account": account_id, "status": status},
    ).scalar_one()


def _telegram_identity(connection, account_id, telegram_id):
    connection.execute(
        text(
            "INSERT INTO channel_identities (account_id, channel, external_id, verified_at, created_at)"
            " VALUES (:account, 'telegram', :external, now(), now())"
        ),
        {"account": account_id, "external": str(telegram_id)},
    )


def test_decisions_taken_from_the_bot_get_the_admin_account(engine):
    alembic("upgrade", PREVIOUS)
    with engine.begin() as connection:
        admin = _insert_account(connection)
        _telegram_identity(connection, admin, ADMIN_TELEGRAM_ID)
        client = _insert_account(connection)
        mission = _insert_mission(connection, client)
        _insert_intent(connection, mission, client, "mismatch_credited")
        known = _insert_payout(connection, client, "succeeded")
        unknown = _insert_payout(connection, client, "rejected")
        waiting = _insert_payout(connection, client, "awaiting_approval")
        connection.execute(text("UPDATE payment_intents SET resolved_by_telegram_id = :t"), {"t": ADMIN_TELEGRAM_ID})
        connection.execute(text("UPDATE payouts SET decided_by_telegram_id = :t WHERE id = :id"), {"t": ADMIN_TELEGRAM_ID, "id": known})
        connection.execute(
            text("UPDATE payouts SET decided_by_telegram_id = :t WHERE id = :id"), {"t": UNKNOWN_TELEGRAM_ID, "id": unknown}
        )
        connection.execute(
            text(
                "INSERT INTO money_switches (name, is_open, changed_at, changed_by_telegram_id, reason)"
                " VALUES ('payouts', false, now(), :t, 'panne')"
            ),
            {"t": ADMIN_TELEGRAM_ID},
        )
        connection.execute(
            text(
                "INSERT INTO money_switch_events (name, is_open, at, by_telegram_id, source, reason)"
                " VALUES ('payouts', false, now(), :t, 'bot', 'panne'), ('payouts', true, now(), NULL, 'cli', 'ok')"
            ),
            {"t": ADMIN_TELEGRAM_ID},
        )

    alembic("upgrade", REVISION)

    with engine.begin() as connection:
        payouts = dict(connection.execute(text("SELECT id, decided_by_account_id FROM payouts")).all())
        intent = connection.execute(text("SELECT resolved_by_account_id FROM payment_intents")).scalar_one()
        switch = connection.execute(text("SELECT changed_by_account_id FROM money_switches")).scalar_one()
        events = connection.execute(text("SELECT source, by_account_id FROM money_switch_events ORDER BY id")).all()
    assert payouts == {known: admin, unknown: None, waiting: None}, "jamais un compte deviné"
    assert intent == admin and switch == admin
    assert [tuple(event) for event in events] == [("bot", admin), ("cli", None)]


def test_a_downgrade_never_loses_the_author_of_a_decision_taken_in_the_app(engine):
    alembic("upgrade", REVISION)
    with engine.begin() as connection:
        admin = _insert_account(connection)
        connection.execute(
            text(
                "INSERT INTO money_switch_events (name, is_open, at, by_account_id, source, reason)"
                " VALUES ('collections', false, now(), :admin, 'app', 'fraude')"
            ),
            {"admin": admin},
        )

    with pytest.raises(RuntimeError, match="perdraient leur auteur"):
        alembic("downgrade", PREVIOUS)
    assert "by_account_id" in {c["name"] for c in inspect(engine).get_columns("money_switch_events")}

    with engine.begin() as connection:
        connection.execute(text("DELETE FROM money_switch_events"))
    alembic("downgrade", PREVIOUS)
    assert "by_account_id" not in {c["name"] for c in inspect(engine).get_columns("money_switch_events")}
    alembic("upgrade", REVISION)
    assert "decided_by_account_id" in {c["name"] for c in inspect(engine).get_columns("payouts")}
