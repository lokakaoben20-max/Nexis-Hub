"""Migration 021b876f862f (spécialité et mode de la demande) sur un vrai
Postgres : les demandes existantes restent telles quelles, la base refuse
une demande incohérente, le retour arrière ne perd jamais une spécialité.

Même garde-fou que test_app_devices_migration.py : ne s'exécute que si
`NEXIS_TEST_POSTGRES_URL` vise une base Postgres jetable dont le nom finit par
`_test`, dont le schéma `public` est effacé.
"""

# Les fixtures viennent de test_app_devices_migration : leur nom revient en argument.
# ruff: noqa: F811

import pytest
from sqlalchemy import inspect, text
from sqlalchemy.exc import IntegrityError

from test_app_devices_migration import URL, alembic, engine  # noqa: F401

REVISION = "021b876f862f"
PREVIOUS = "e4f6a7b8c9d0"

pytestmark = pytest.mark.skipif(not URL, reason="NEXIS_TEST_POSTGRES_URL absent : pas de Postgres de test")

MISSION = (
    "INSERT INTO bot_missions (client_account_id, service, commune, currency, description, urgent, status,"
    " commission_amount, tola_fee, aggregator_fee, total_client, net_provider, created_at,"
    " status_changed_at, reminder_sent_10min, reminder_sent_20min{columns})"
    " VALUES (:client, 'service_plomberie', 'Gombe', 'USD', '', false, 'pending', 0, 0, 0, 0, 0, now(),"
    " now(), false, false{values}) RETURNING mission_id"
)


def client(connection):
    return connection.execute(
        text("INSERT INTO accounts (roles, language, created_at) VALUES ('[\"client\"]', 'fr', now()) RETURNING id")
    ).scalar_one()


def mission(connection, account_id, **fields):
    columns = "".join(f", {name}" for name in fields)
    values = "".join(f", :{name}" for name in fields)
    return connection.execute(text(MISSION.format(columns=columns, values=values)), {"client": account_id, **fields}).scalar_one()


ON_SITE = {
    "specialty_code": "fuites", "mode": "sur_place", "place_type": "house",
    "destination_latitude": -4.3, "destination_longitude": 15.3, "destination_landmark": "Portail bleu",
}


def test_upgrade_keeps_old_requests_and_the_database_refuses_incoherent_ones(engine):
    alembic("upgrade", PREVIOUS)
    with engine.begin() as connection:
        account_id = client(connection)
        old = mission(connection, account_id)
    alembic("upgrade", REVISION)
    assert {"specialty_code", "mode"} <= {c["name"] for c in inspect(engine).get_columns("bot_missions")}
    with engine.begin() as connection:
        row = connection.execute(text("SELECT specialty_code, mode FROM bot_missions WHERE mission_id = :id"), {"id": old}).one()
        assert tuple(row) == (None, None)
        connection.execute(text(
            "INSERT INTO specialties (service_key, code, names, position, is_active, modes, diagnostic)"
            " VALUES ('service_plomberie', 'fuites', '{\"fr\": \"Fuites\"}', 1, true, '[\"sur_place\", \"a_distance\"]', 'requis')"
        ))
        assert mission(connection, account_id, **ON_SITE)
        assert mission(connection, account_id, specialty_code="fuites", mode="a_distance")

    refused = [
        {**ON_SITE, "specialty_code": "inconnue"},                    # hors catalogue
        {**ON_SITE, "mode": None},                                      # spécialité sans mode
        {"mode": "a_distance"},                                         # mode sans spécialité
        {**ON_SITE, "place_type": None},                                # sur place sans type de lieu
        {"specialty_code": "fuites", "mode": "a_distance", "place_type": "house"},  # à distance avec un lieu
        {**ON_SITE, "mode": "a_distance"},
    ]
    for fields in refused:
        with pytest.raises(IntegrityError), engine.begin() as connection:
            mission(connection, account_id, **fields)


def test_downgrade_refuses_while_a_request_carries_a_specialty(engine):
    alembic("upgrade", REVISION)
    with engine.begin() as connection:
        account_id = client(connection)
        connection.execute(text(
            "INSERT INTO specialties (service_key, code, names, position, is_active, modes, diagnostic)"
            " VALUES ('service_plomberie', 'fuites', '{\"fr\": \"Fuites\"}', 1, true, '[\"sur_place\"]', 'requis')"
        ))
        kept = mission(connection, account_id, **ON_SITE)
    with pytest.raises(Exception, match="spécialités des demandes doivent être conservées"):
        alembic("downgrade", PREVIOUS)
    with engine.begin() as connection:
        connection.execute(text("DELETE FROM bot_missions WHERE mission_id = :id"), {"id": kept})
    alembic("downgrade", PREVIOUS)
    assert "mode" not in {c["name"] for c in inspect(engine).get_columns("bot_missions")}
