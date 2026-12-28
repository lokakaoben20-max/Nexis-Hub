"""Migration f3a4b5c6d7e8 (faits figés du devis) sur un vrai Postgres.

Un devis existant prend les noms connus à la migration, sans version de
conditions inventée. La descente refuse de perdre une version enregistrée. Ne
s'exécute que si `NEXIS_TEST_POSTGRES_URL` désigne un serveur de test.
"""

import json
from datetime import datetime

import pytest
from sqlalchemy import text

from backend.tests.test_app_devices_migration import alembic
from backend.tests.test_devis_detailles_migration_postgres import _account, _mission, engine, pytestmark  # noqa: F401

REVISION = "f3a4b5c6d7e8"
PREVIOUS = "e2f3a4b5c6d7"


def _quote(connection, mission_id, provider):
    return connection.execute(
        text(
            "INSERT INTO bot_quotes (mission_id, provider_account_id, amount, currency, delay_hours, message, status,"
            " created_at, quote_number, version, valid_until)"
            " VALUES (:mission, :provider, 40, 'USD', 2, '', 'pending', :at, 1, 1, :at) RETURNING id"
        ),
        {"mission": mission_id, "provider": provider, "at": datetime(2026, 12, 24)},
    ).scalar_one()


def test_existing_quotes_get_their_facts_and_the_descent_never_loses_terms(engine):  # noqa: F811
    alembic("upgrade", PREVIOUS)
    with engine.begin() as connection:
        quote_id = _quote(connection, _mission(connection, _account(connection)), _account(connection))

    alembic("upgrade", REVISION)
    read = text("SELECT document_facts FROM bot_quotes WHERE id = :id")
    with engine.begin() as connection:
        facts = connection.execute(read, {"id": quote_id}).scalar_one()
        assert facts["issuer"] == {"kind": "individual", "name": ""}
        assert facts["service"]["fr"] == "Plomberie" and facts["commune"] == "Gombe"
        assert facts["valid_until"] == "2026-12-24T00:00:00"
        assert facts["specialty"] is None and facts["terms"] == []

    alembic("downgrade", PREVIOUS)
    alembic("upgrade", REVISION)
    with engine.begin() as connection:
        assert connection.execute(read, {"id": quote_id}).scalar_one() == facts
        facts["terms"] = [{"document_key": "cgu", "version": "v5"}]
        connection.execute(
            text("UPDATE bot_quotes SET document_facts = CAST(:facts AS json) WHERE id = :id"),
            {"facts": json.dumps(facts), "id": quote_id},
        )
    with pytest.raises(RuntimeError, match="Descente refusée"):
        alembic("downgrade", PREVIOUS)
