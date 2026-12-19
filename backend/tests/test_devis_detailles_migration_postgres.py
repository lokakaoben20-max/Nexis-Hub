"""Migration a7b8c9d0e1f2 (devis détaillés) sur un vrai Postgres.

Chaque devis existant devient la version 1 d'un devis numéroté dans sa
mission, avec une ligne « Travail complet » à son montant, sans qu'aucun
montant ne change ; il est valable 72 heures après sa création. Un montant
plus fin que le centime arrête la montée sans rien écrire. La descente
retrouve l'ancien schéma, et refuse de perdre une version ou une ligne. Ne
s'exécute que si `NEXIS_TEST_POSTGRES_URL` désigne un serveur Postgres de
test (base neuve créée pour le test).
"""

import os
from datetime import datetime, timedelta
from decimal import Decimal

import pytest
from sqlalchemy import create_engine, inspect, text

from backend.tests.test_app_devices_migration import alembic

URL = os.getenv("NEXIS_TEST_POSTGRES_URL", "")
REVISION = "a7b8c9d0e1f2"
PREVIOUS = "f0b1c2d3e4f5"
CREATED = datetime(2026, 12, 18, 9, 0, 0)

pytestmark = pytest.mark.skipif(not URL, reason="NEXIS_TEST_POSTGRES_URL absent : pas de Postgres de test")


@pytest.fixture
def engine(monkeypatch, postgres_db_url):
    monkeypatch.setenv("DATABASE_URL", postgres_db_url)
    engine = create_engine(postgres_db_url, future=True)
    yield engine
    engine.dispose()


def _account(connection):
    return connection.execute(
        text("INSERT INTO accounts (roles, language, created_at) VALUES ('[]', 'fr', now()) RETURNING id")
    ).scalar_one()


def _mission(connection, client):
    return connection.execute(
        text(
            "INSERT INTO bot_missions (service, commune, currency, description, urgent, status, commission_amount,"
            " tola_fee, aggregator_fee, total_client, net_provider, client_account_id)"
            " VALUES ('service_plomberie', 'Gombe', 'USD', 'Fuite', false, 'quoted', 0, 0, 0, 0, 0, :client)"
            " RETURNING mission_id"
        ),
        {"client": client},
    ).scalar_one()


def _old_quote(connection, mission_id, provider, amount, status="pending"):
    return connection.execute(
        text(
            "INSERT INTO bot_quotes (mission_id, provider_account_id, amount, currency, delay_hours, message, status, created_at)"
            " VALUES (:mission, :provider, :amount, 'USD', 2, '', :status, :created) RETURNING id"
        ),
        {"mission": mission_id, "provider": provider, "amount": amount, "status": status, "created": CREATED},
    ).scalar_one()


def test_each_old_quote_becomes_a_one_line_version_one_without_changing_its_amount(engine):
    alembic("upgrade", PREVIOUS)
    with engine.begin() as connection:
        client, first_provider, second_provider = (_account(connection) for _ in range(3))
        first_mission, second_mission = _mission(connection, client), _mission(connection, client)
        quotes = [
            _old_quote(connection, first_mission, first_provider, 40.5),
            _old_quote(connection, first_mission, second_provider, 12.1, status="rejected"),
            _old_quote(connection, second_mission, first_provider, 37.35, status="accepted"),
        ]

    alembic("upgrade", REVISION)

    with engine.begin() as connection:
        rows = connection.execute(
            text("SELECT id, amount, quote_number, version, replaces_quote_id, valid_until FROM bot_quotes ORDER BY id")
        ).all()
        lines = connection.execute(
            text("SELECT quote_id, position, description, quantity, unit_price, line_total FROM bot_quote_lines ORDER BY quote_id")
        ).all()
    assert [(row.id, row.amount, row.quote_number, row.version, row.replaces_quote_id) for row in rows] == [
        (quotes[0], Decimal("40.50"), 1, 1, None),
        (quotes[1], Decimal("12.10"), 2, 1, None),
        (quotes[2], Decimal("37.35"), 1, 1, None),
    ]
    assert {row.valid_until for row in rows} == {CREATED + timedelta(hours=72)}
    assert [tuple(line) for line in lines] == [
        (quotes[0], 1, "Travail complet", Decimal("1.00"), Decimal("40.50"), Decimal("40.50")),
        (quotes[1], 1, "Travail complet", Decimal("1.00"), Decimal("12.10"), Decimal("12.10")),
        (quotes[2], 1, "Travail complet", Decimal("1.00"), Decimal("37.35"), Decimal("37.35")),
    ]

    alembic("downgrade", PREVIOUS)
    assert "bot_quote_lines" not in inspect(engine).get_table_names()
    with engine.begin() as connection:
        amounts = connection.execute(text("SELECT amount FROM bot_quotes ORDER BY id")).scalars().all()
    assert amounts == [40.5, 12.1, 37.35]

    alembic("upgrade", REVISION)


def test_an_amount_finer_than_the_cent_stops_the_upgrade_and_changes_nothing(engine):
    alembic("upgrade", PREVIOUS)
    with engine.begin() as connection:
        client, provider = _account(connection), _account(connection)
        quote_id = _old_quote(connection, _mission(connection, client), provider, 10.005)

    with pytest.raises(RuntimeError, match=str(quote_id)):
        alembic("upgrade", REVISION)
    columns = {column["name"] for column in inspect(engine).get_columns("bot_quotes")}
    assert "quote_number" not in columns
    assert "bot_quote_lines" not in inspect(engine).get_table_names()


def test_the_downgrade_refuses_to_lose_a_second_version_or_a_second_line(engine):
    alembic("upgrade", PREVIOUS)
    with engine.begin() as connection:
        client, provider = _account(connection), _account(connection)
        quote_id = _old_quote(connection, _mission(connection, client), provider, 20)
    alembic("upgrade", REVISION)
    with engine.begin() as connection:
        connection.execute(
            text(
                "INSERT INTO bot_quote_lines (quote_id, position, description, quantity, unit_price, line_total)"
                " VALUES (:quote, 2, 'Robinet', 1, 5, 5)"
            ),
            {"quote": quote_id},
        )
    with pytest.raises(RuntimeError, match="la descente les perdrait"):
        alembic("downgrade", PREVIOUS)
    assert "bot_quote_lines" in inspect(engine).get_table_names()
