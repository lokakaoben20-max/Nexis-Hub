"""Réglages communs à tous les tests (tests/ et backend/tests/).

Les bases SQLite ouvertes par SQLAlchemy dans les tests (backend jetable) :

- sans fsync : sous Windows, chaque commit sur disque coûtait ~0,1 s ; on
  coupe la durabilité de ces bases jetables, pas la logique ;
- avec de vrais SAVEPOINT : le pilote sqlite3 gère lui-même ses
  transactions et casse les SAVEPOINT (un RELEASE validait tout). Le registre
  d'argent s'appuie dessus (`begin_nested`) : on applique la correction
  documentée par SQLAlchemy pour que SQLite se comporte comme Postgres.

Enregistré une seule fois ici : deux écouteurs « begin » émettraient BEGIN
deux fois.
"""

import sqlite3

from sqlalchemy import event
from sqlalchemy.engine import Engine


@event.listens_for(Engine, "connect")
def _sqlite_for_tests(dbapi_connection, connection_record):
    if isinstance(dbapi_connection, sqlite3.Connection):
        dbapi_connection.isolation_level = None
        dbapi_connection.execute("PRAGMA synchronous = OFF")
        dbapi_connection.execute("PRAGMA journal_mode = MEMORY")


@event.listens_for(Engine, "begin")
def _sqlite_explicit_begin(connection):
    if connection.dialect.name == "sqlite":
        connection.exec_driver_sql("BEGIN")


# --- Base du backend pour les tests : SQLite par défaut, Postgres en CI --------
#
# `NEXIS_TEST_BACKEND_DB=postgres` fait tourner tous les tests du backend sur
# un vrai Postgres, comme en production : chaque test reçoit une base neuve,
# créée puis supprimée sur le serveur désigné par `NEXIS_TEST_POSTGRES_URL`
# (une base d'administration dont le nom finit par `_test`). Sans cette
# variable, rien ne change : SQLite jetable dans le dossier du test.

import os
import uuid

import pytest
from sqlalchemy import create_engine, text

_TEST_BACKEND_DB = os.getenv("NEXIS_TEST_BACKEND_DB", "sqlite")


def _postgres_admin_url() -> str:
    url = os.getenv("NEXIS_TEST_POSTGRES_URL", "")
    if not url:
        raise RuntimeError("NEXIS_TEST_BACKEND_DB=postgres exige NEXIS_TEST_POSTGRES_URL")
    if not url.rsplit("/", 1)[-1].split("?", 1)[0].endswith("_test"):
        raise RuntimeError("NEXIS_TEST_POSTGRES_URL doit viser une base jetable dont le nom finit par _test")
    return url


def _fresh_postgres_database():
    """Crée une base Postgres vide sur le serveur de test, la donne, puis la supprime."""
    admin_url = _postgres_admin_url()
    name = f"nexis_t_{uuid.uuid4().hex[:16]}"
    admin = create_engine(admin_url, isolation_level="AUTOCOMMIT", future=True)
    try:
        with admin.connect() as conn:
            conn.execute(text(f'CREATE DATABASE "{name}"'))
        yield admin_url.rsplit("/", 1)[0] + "/" + name
    finally:
        with admin.connect() as conn:
            conn.execute(text(f'DROP DATABASE IF EXISTS "{name}" WITH (FORCE)'))
        admin.dispose()


@pytest.fixture
def backend_db_url(tmp_path):
    """URL d'une base vide, propre à ce test."""
    if _TEST_BACKEND_DB == "sqlite":
        yield f"sqlite:///{tmp_path / 'backend.db'}"
        return
    if _TEST_BACKEND_DB != "postgres":
        raise RuntimeError(f"NEXIS_TEST_BACKEND_DB inconnu : {_TEST_BACKEND_DB!r}")
    yield from _fresh_postgres_database()


@pytest.fixture
def postgres_db_url():
    """Base Postgres vide propre à ce test, quel que soit NEXIS_TEST_BACKEND_DB.

    Pour les tests qui n'ont de sens que sur Postgres (verrous de lignes,
    transactions concurrentes) : ils vivent dans un fichier `*_postgres.py`
    marqué `skipif(not NEXIS_TEST_POSTGRES_URL)` et tournent ainsi dans les deux
    jobs de la CI, sans jamais être sautés.
    """
    yield from _fresh_postgres_database()


@pytest.fixture(autouse=True)
def _service_keys_from_tests_only(monkeypatch):
    """Les clés de service viennent des tests, jamais du `.env` du poste
    (que `load_dotenv` charge à l'import) : l'ancienne clé unique ou une
    vraie clé WhatsApp locale changerait le résultat des tests."""
    for variable in ("BACKEND_API_KEY", "BACKEND_API_KEY_WHATSAPP"):
        monkeypatch.delenv(variable, raising=False)


# Clé de test du code de présence (backend.app.presence) : sans elle, le
# backend refuse de donner ou de vérifier un code. Jamais une vraie clé.
TEST_PRESENCE_CODE_KEY = "test-presence-key-not-a-secret-0123456789abcdef"


@pytest.fixture(autouse=True)
def _presence_code_key(monkeypatch):
    monkeypatch.setenv("PRESENCE_CODE_KEY", TEST_PRESENCE_CODE_KEY)


@pytest.fixture(autouse=True)
def _no_real_telegram(monkeypatch):
    """Aucun test n'écrit à Telegram, même avec un vrai BOT_TOKEN dans le .env
    du poste : les messages du backend partent dans le vide (un test qui veut
    les lire remplace backend.app.notify.send_telegram_message)."""
    from backend.app import notify

    monkeypatch.setattr(notify, "BOT_TOKEN", "")


def pytest_configure(config):
    config.addinivalue_line(
        "markers",
        "conditions_reelles: le test garde la vraie exigence des conditions d'utilisation (backend.app.conditions)",
    )


@pytest.fixture(autouse=True)
def _conditions_hors_sujet(request, monkeypatch):
    """La case des conditions d'utilisation est obligatoire en vrai : sans
    version publiée, personne ne s'inscrit ni n'agit. Les tests qui ne
    portent pas sur elle (missions, argent, profils...) partent d'un monde où
    il n'y a rien à cocher. Les tests de la règle elle-même portent la marque
    `conditions_reelles` et gardent la vraie exigence
    (backend/tests/test_conditions*.py, tests/test_conditions_*.py)."""
    if request.node.get_closest_marker("conditions_reelles"):
        return
    from backend.app import conditions

    monkeypatch.setattr(conditions, "required_versions", lambda db, role, now=None: [])
    monkeypatch.setattr(conditions, "organization_versions", lambda db, now=None: [])
