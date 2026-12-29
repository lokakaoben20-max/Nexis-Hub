"""Migration c6d7e8f9a0b2 (entrée par lien, SMS, pseudo et besoins) sur un vrai
Postgres. Ne s'exécute que si `NEXIS_TEST_POSTGRES_URL` désigne un serveur
Postgres de test."""

import os

import pytest
from sqlalchemy import create_engine, text
from sqlalchemy.exc import IntegrityError

from backend.tests.test_app_devices_migration import alembic

URL = os.getenv("NEXIS_TEST_POSTGRES_URL", "")
REVISION = "c6d7e8f9a0b2"
PREVIOUS = "b4d5e6f7a8c9"

pytestmark = pytest.mark.skipif(not URL, reason="NEXIS_TEST_POSTGRES_URL absent : pas de Postgres de test")


@pytest.fixture
def engine(monkeypatch, postgres_db_url):
    monkeypatch.setenv("DATABASE_URL", postgres_db_url)
    engine = create_engine(postgres_db_url, future=True)
    yield engine
    engine.dispose()


def _challenge(connection, public_id, **values):
    row = {
        "public_id": public_id, "phone_e164": "+243810000001", "purpose": "signup", "delivery": "telegram",
        "device_key_thumbprint": "a" * 64, "created_at": "2026-12-29 10:00", "expires_at": "2026-12-29 10:10", **values,
    }
    names = ", ".join(row)
    connection.execute(
        text(f"INSERT INTO login_challenges ({names}) VALUES ({', '.join(':' + name for name in row)})"), row
    )


def _client(connection):
    account = connection.execute(
        text("INSERT INTO accounts (language, roles, created_at) VALUES ('fr', '[]', now()) RETURNING id")
    ).scalar()
    connection.execute(
        text(
            "INSERT INTO client_profiles (account_id, first_name, created_at, updated_at)"
            " VALUES (:id, 'Grâce', now(), now())"
        ),
        {"id": account},
    )
    return account


def test_existing_requests_stay_codes_and_existing_profiles_stay_empty(engine):
    alembic("upgrade", PREVIOUS)
    with engine.begin() as connection:
        _challenge(connection, "ancienne")
        account = _client(connection)

    alembic("upgrade", REVISION)
    with engine.connect() as connection:
        assert connection.execute(text("SELECT proof, link_hash FROM login_challenges")).one() == ("code", None)
        row = connection.execute(text("SELECT pseudo, needs FROM client_profiles WHERE account_id = :id"), {"id": account})
        assert row.one() == (None, [])


def test_the_database_refuses_impossible_requests(engine):
    alembic("upgrade", REVISION)
    with engine.begin() as connection:
        _challenge(connection, "lien", proof="link", phone_e164=None)
        _challenge(connection, "envoye", proof="link", link_hash="b" * 64)
        _challenge(connection, "sms", delivery="sms", code_hash="c" * 64)
    for number, wrong in enumerate((
        {"phone_e164": None},
        {"proof": "link", "phone_e164": None, "link_hash": "b" * 64},
        {"proof": "link", "code_hash": "c" * 64},
        {"proof": "code", "link_hash": "b" * 64},
        {"proof": "link", "delivery": "sms"},
        {"proof": "autre"},
        {"delivery": "pigeon"},
        {"proof": "link", "consumed_at": "2026-12-29 10:05"},
    )):
        with pytest.raises(IntegrityError), engine.begin() as connection:
            _challenge(connection, f"faux-{number}", **wrong)


def test_downgrade_drops_link_requests_but_never_a_pseudo(engine):
    alembic("upgrade", REVISION)
    with engine.begin() as connection:
        _challenge(connection, "lien", proof="link", phone_e164=None)
        _challenge(connection, "code")
        account = _client(connection)
        connection.execute(text("UPDATE client_profiles SET pseudo = 'Papa Ben' WHERE account_id = :id"), {"id": account})

    with pytest.raises(RuntimeError, match="pseudos"):
        alembic("downgrade", PREVIOUS)

    with engine.begin() as connection:
        connection.execute(text("UPDATE client_profiles SET pseudo = NULL"))
    alembic("downgrade", PREVIOUS)
    with engine.connect() as connection:
        assert connection.execute(text("SELECT public_id FROM login_challenges")).scalars().all() == ["code"]
