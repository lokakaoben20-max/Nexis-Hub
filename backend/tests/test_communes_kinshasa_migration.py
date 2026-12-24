"""Migration 5e1c0a9d7b21 (24 communes de Kinshasa, nom et commune du profil
client) sur un vrai Postgres.

Même garde-fou que test_app_devices_migration.py : ne s'exécute que si
`NEXIS_TEST_POSTGRES_URL` vise une base Postgres jetable dont le nom finit par
`_test`, dont le schéma `public` est effacé.
"""

# Les fixtures viennent de test_app_devices_migration : leur nom revient en argument.
# ruff: noqa: F811

import pytest
from sqlalchemy import inspect, text

from backend.app import catalogue_communes_kinshasa
from test_app_devices_migration import URL, alembic, engine  # noqa: F401

REVISION = "5e1c0a9d7b21"
PREVIOUS = "b1c2d3e5f6a7"

pytestmark = pytest.mark.skipif(not URL, reason="NEXIS_TEST_POSTGRES_URL absent : pas de Postgres de test")


def communes(engine):
    with engine.connect() as connection:
        return list(connection.execute(text("SELECT name FROM communes ORDER BY position")).scalars())


ALL = list(catalogue_communes_kinshasa.COMMUNES)


def columns(engine, table):
    return {column["name"] for column in inspect(engine).get_columns(table)}


def add_client(engine, commune=None):
    with engine.begin() as connection:
        account_id = connection.execute(
            text("INSERT INTO accounts (roles, language, created_at) VALUES ('[\"client\"]', 'fr', now()) RETURNING id")
        ).scalar_one()
        connection.execute(
            text(
                "INSERT INTO client_profiles (account_id, first_name, commune, created_at, updated_at)"
                " VALUES (:id, 'Grâce', :commune, now(), now())"
            ),
            {"id": account_id, "commune": commune},
        )


def test_upgrade_adds_the_communes_and_keeps_existing_clients(engine):
    alembic("upgrade", PREVIOUS)
    assert communes(engine) == list(catalogue_communes_kinshasa.ANCIENNES)
    with engine.begin() as connection:
        connection.execute(
            text("INSERT INTO accounts (roles, language, created_at) VALUES ('[\"client\"]', 'fr', now())")
        )
        connection.execute(
            text(
                "INSERT INTO client_profiles (account_id, first_name, created_at, updated_at)"
                " SELECT id, 'Ancien', now(), now() FROM accounts"
            )
        )

    alembic("upgrade", REVISION)

    assert communes(engine) == ALL
    assert {"last_name", "commune"} <= columns(engine, "client_profiles")
    with engine.connect() as connection:
        row = connection.execute(text("SELECT first_name, last_name, commune FROM client_profiles")).one()
    assert tuple(row) == ("Ancien", None, None)


def test_an_unknown_commune_is_refused_by_the_database(engine):
    alembic("upgrade", REVISION)
    with pytest.raises(Exception, match="fk_client_profiles_commune_communes"):
        add_client(engine, commune="Paris")


def test_downgrade_then_upgrade_again(engine):
    alembic("upgrade", REVISION)
    alembic("downgrade", PREVIOUS)

    assert communes(engine) == list(catalogue_communes_kinshasa.ANCIENNES)
    assert "commune" not in columns(engine, "client_profiles")

    alembic("upgrade", REVISION)
    assert communes(engine) == ALL


def test_downgrade_is_refused_while_an_added_commune_is_used(engine):
    alembic("upgrade", REVISION)
    add_client(engine, commune="Masina")

    with pytest.raises(RuntimeError, match="client_profiles"):
        alembic("downgrade", PREVIOUS)

    assert communes(engine) == ALL


def test_other_commune_is_removed_even_from_a_test_provider(engine):
    """Aucune vraie donnée n'existe encore : un prestataire d'essai qui avait
    « Autre commune » ne garde que ses vraies communes."""
    alembic("upgrade", PREVIOUS)
    with engine.begin() as connection:
        account_id = connection.execute(
            text("INSERT INTO accounts (roles, language, created_at) VALUES ('[\"provider\"]', 'fr', now()) RETURNING id")
        ).scalar_one()
        connection.execute(
            text(
                "INSERT INTO provider_profiles (account_id, full_name, status, is_suspended, badge, average_rating,"
                " total_reviews, total_missions, success_rate, consecutive_ignored, portfolio_file_ids,"
                " created_at, updated_at) VALUES (:id, 'Essai', 'pending_verification', false, :badge, 0, 0, 0, 0, 0, '[]',"
                " now(), now())"
            ),
            {"id": account_id, "badge": "pending"},
        )
        for commune in ("Gombe", "Autre commune"):
            connection.execute(
                text("INSERT INTO provider_communes (account_id, commune) VALUES (:id, :commune)"),
                {"id": account_id, "commune": commune},
            )

    alembic("upgrade", REVISION)

    with engine.connect() as connection:
        kept = list(connection.execute(text("SELECT commune FROM provider_communes")).scalars())
    assert kept == ["Gombe"]
    assert "Autre commune" not in communes(engine)
