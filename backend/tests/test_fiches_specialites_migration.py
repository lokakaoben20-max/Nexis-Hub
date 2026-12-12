"""Migration a1b2c3d4e5f7 (fiches « i » des spécialités) sur un vrai
Postgres : une fiche appartient à une spécialité qui existe, une version
n'existe qu'une fois, le retour arrière ne perd jamais une fiche publiée ni
sa copie dans une demande.

Même garde-fou que test_app_devices_migration.py.
"""

# ruff: noqa: F811

import pytest
from sqlalchemy import inspect, text
from sqlalchemy.exc import IntegrityError

from test_app_devices_migration import URL, alembic, engine  # noqa: F401

REVISION = "a1b2c3d4e5f7"
PREVIOUS = "021b876f862f"

pytestmark = pytest.mark.skipif(not URL, reason="NEXIS_TEST_POSTGRES_URL absent : pas de Postgres de test")

SHEET = (
    "INSERT INTO specialty_sheets (service_key, specialty_code, version, content, published_at)"
    " VALUES ('service_plomberie', :code, :version, '{\"fr\": {}}', now())"
)


def specialty(connection):
    connection.execute(text(
        "INSERT INTO specialties (service_key, code, names, position, is_active, modes, diagnostic)"
        " VALUES ('service_plomberie', 'fuites', '{\"fr\": \"Fuites\"}', 1, true, '[\"sur_place\"]', 'requis')"
    ))


def test_a_sheet_belongs_to_one_existing_specialty_and_a_version_is_unique(engine):
    alembic("upgrade", REVISION)
    assert "specialty_sheet" in {c["name"] for c in inspect(engine).get_columns("bot_missions")}
    with engine.begin() as connection:
        specialty(connection)
        connection.execute(text(SHEET), {"code": "fuites", "version": "v1"})
        connection.execute(text(SHEET), {"code": "fuites", "version": "v2"})
    for code, version in (("inconnue", "v1"), ("fuites", "v1")):
        with pytest.raises(IntegrityError), engine.begin() as connection:
            connection.execute(text(SHEET), {"code": code, "version": version})


def test_downgrade_refuses_while_a_sheet_is_published(engine):
    alembic("upgrade", REVISION)
    with engine.begin() as connection:
        specialty(connection)
        connection.execute(text(SHEET), {"code": "fuites", "version": "v1"})
    with pytest.raises(Exception, match="Fiches de spécialités publiées"):
        alembic("downgrade", PREVIOUS)
    with engine.begin() as connection:
        connection.execute(text("DELETE FROM specialty_sheets"))
    alembic("downgrade", PREVIOUS)
    assert "specialty_sheets" not in inspect(engine).get_table_names()
    assert "service_scope" not in {c["name"] for c in inspect(engine).get_columns("bot_missions")}
