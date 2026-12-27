"""Migration b4d5e6f7a8c9 (photos de profil) sur un vrai Postgres.

Montée : la table `profile_photos` et ses règles existent ; un prestataire
activé (sans photo acceptée, la table étant neuve) repasse « à vérifier »,
sans badge ; un prestataire suspendu ou en attente ne change pas. Descente :
possible sans photo, refusée dès qu'une photo existe. Ne s'exécute que si
`NEXIS_TEST_POSTGRES_URL` désigne un serveur Postgres de test.
"""

import os

import pytest
from sqlalchemy import create_engine, text
from sqlalchemy.exc import IntegrityError

from backend.tests.test_app_devices_migration import alembic
from backend.tests.test_prestataires_sans_identite_migration_postgres import _accepted_identity, _provider, _state

URL = os.getenv("NEXIS_TEST_POSTGRES_URL", "")
REVISION = "b4d5e6f7a8c9"
PREVIOUS = "a9c8e7d6b5f4"

pytestmark = pytest.mark.skipif(not URL, reason="NEXIS_TEST_POSTGRES_URL absent : pas de Postgres de test")


@pytest.fixture
def engine(monkeypatch, postgres_db_url):
    monkeypatch.setenv("DATABASE_URL", postgres_db_url)
    engine = create_engine(postgres_db_url, future=True)
    yield engine
    engine.dispose()


def _photo(connection, account_id, number, status, *, ended=False):
    file_id = f"photo-{account_id}-{number}"
    connection.execute(
        text(
            "INSERT INTO stored_files (id, owner_account_id, purpose, content_type, size_bytes, created_at, deleted_at)"
            " VALUES (:id, :account, 'profile_photo', 'image/jpeg', 1, now(), now())"
        ),
        {"id": file_id, "account": account_id},
    )
    decided = status in ("approved", "rejected")
    connection.execute(
        text(
            "INSERT INTO profile_photos (account_id, file_id, status, created_at, decided_by_account_id, decided_at,"
            " reason_code, ended_at, end_reason) VALUES (:account, :file, :status, now(), :by, :at, :reason, :ended, :end)"
        ),
        {
            "account": account_id, "file": file_id, "status": status,
            "by": account_id if decided else None, "at": "2026-12-27 10:00" if decided else None,
            "reason": "unclear" if status == "rejected" else None,
            "ended": "2026-12-27 11:00" if ended or status == "rejected" else None,
            "end": ("rejected" if status == "rejected" else "replaced") if ended or status == "rejected" else None,
        },
    )


def test_active_providers_go_back_to_review_until_their_photo_is_accepted(engine):
    alembic("upgrade", PREVIOUS)
    with engine.begin() as connection:
        active = _provider(connection, "Activé")
        _accepted_identity(connection, active)
        suspended = _provider(connection, "Suspendu", suspended=True)
        _accepted_identity(connection, suspended)
        waiting = _provider(connection, "En attente", verified=False)

    alembic("upgrade", REVISION)
    with engine.connect() as connection:
        assert _state(connection, active) == ("pending_verification", False, False, "pending")
        assert _state(connection, suspended) == ("offline", True, True, "verified")
        assert _state(connection, waiting) == ("pending_verification", False, False, "pending")

    alembic("downgrade", PREVIOUS)
    with engine.connect() as connection:
        assert not connection.execute(text("SELECT to_regclass('profile_photos')")).scalar()


def test_the_database_keeps_one_accepted_and_one_new_photo_per_person(engine):
    alembic("upgrade", REVISION)
    with engine.begin() as connection:
        person = _provider(connection, "Jean", verified=False)
        _photo(connection, person, 1, "approved")
        _photo(connection, person, 2, "pending")
        _photo(connection, person, 3, "approved", ended=True)
        _photo(connection, person, 4, "rejected")
    for number, status in ((5, "approved"), (6, "unchecked")):
        with pytest.raises(IntegrityError):
            with engine.begin() as connection:
                _photo(connection, person, number, status)
    with pytest.raises(IntegrityError), engine.begin() as connection:
        connection.execute(
            text(
                "INSERT INTO profile_photos (account_id, file_id, status, created_at) VALUES (:a, 'photo-x', 'rejected', now())"
            ),
            {"a": person},
        )

    with pytest.raises(Exception, match="Descente refusée"):
        alembic("downgrade", PREVIOUS)
