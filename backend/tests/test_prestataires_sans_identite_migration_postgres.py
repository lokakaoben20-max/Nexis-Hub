"""Migration a9c8e7d6b5f4 (prestataires activés sans identité) sur un vrai Postgres.

Un prestataire activé avant le 27/12/2026 sans identité acceptée repasse
« à vérifier », sans badge ; celui dont l'identité est acceptée, celui qui
est suspendu et celui qui attend encore ne changent pas. La descente ne
touche à rien. Ne s'exécute que si `NEXIS_TEST_POSTGRES_URL` désigne un
serveur Postgres de test (base neuve créée pour le test).
"""

import os

import pytest
from sqlalchemy import create_engine, text

from backend.tests.test_app_devices_migration import alembic

URL = os.getenv("NEXIS_TEST_POSTGRES_URL", "")
REVISION = "a9c8e7d6b5f4"
PREVIOUS = "c0e1a2b3d4f5"

pytestmark = pytest.mark.skipif(not URL, reason="NEXIS_TEST_POSTGRES_URL absent : pas de Postgres de test")


@pytest.fixture
def engine(monkeypatch, postgres_db_url):
    monkeypatch.setenv("DATABASE_URL", postgres_db_url)
    engine = create_engine(postgres_db_url, future=True)
    yield engine
    engine.dispose()


def _provider(connection, name, *, verified=True, suspended=False):
    account_id = connection.execute(
        text("INSERT INTO accounts (roles, language, created_at) VALUES ('[]', 'fr', now()) RETURNING id")
    ).scalar_one()
    connection.execute(
        text(
            "INSERT INTO provider_profiles (account_id, full_name, status, verified_at, is_suspended, suspended_at, badge,"
            " average_rating, total_reviews, total_missions, success_rate, consecutive_ignored, portfolio_file_ids,"
            " created_at, updated_at) VALUES (:account, :name, :status, :verified_at, :suspended, :suspended_at, :badge,"
            " 0, 0, 0, 0, 0, '[]', now(), now())"
        ),
        {
            "account": account_id, "name": name,
            "status": ("offline" if suspended else "available") if verified else "pending_verification",
            "verified_at": "2026-12-01 10:00" if verified else None,
            "suspended": suspended, "suspended_at": "2026-12-02 10:00" if suspended else None,
            "badge": "verified" if verified else "pending",
        },
    )
    return account_id


def _accepted_identity(connection, account_id):
    device_id = connection.execute(
        text(
            "INSERT INTO devices (account_id, platform, public_key, key_thumbprint, attestation, app_version, money_unlocked_at, created_at)"
            " VALUES (:account, 'android', 'cle', :thumbprint, 'unverified', '1.0', now(), now()) RETURNING id"
        ),
        {"account": account_id, "thumbprint": f"{account_id:064d}"},
    ).scalar_one()
    for file_id, purpose, content_type, duration in (
        (f"recto-{account_id}", "identity_recto", "image/jpeg", None),
        (f"video-{account_id}", "identity_video", "video/mp4", 8000),
    ):
        connection.execute(
            text(
                "INSERT INTO stored_files (id, owner_account_id, purpose, content_type, size_bytes, duration_ms, created_at, deleted_at)"
                " VALUES (:id, :account, :purpose, :type, 1, :duration, now(), now())"
            ),
            {"id": file_id, "account": account_id, "purpose": purpose, "type": content_type, "duration": duration},
        )
    connection.execute(
        text(
            "INSERT INTO identity_submissions (account_id, document_type, recto_file_id, video_file_id, head_turns,"
            " video_duration_ms, device_id, platform, app_version, attestation_source, status, created_at,"
            " decided_by_account_id, decided_at) VALUES (:account, 'passport', :recto, :video, 'left,right', 8000,"
            " :device, 'android', '1.0', 'google_play_integrity', 'approved', now(), :account, now())"
        ),
        {"account": account_id, "recto": f"recto-{account_id}", "video": f"video-{account_id}", "device": device_id},
    )


def _state(connection, account_id):
    return tuple(
        connection.execute(
            text("SELECT status, verified_at IS NOT NULL, is_suspended, badge FROM provider_profiles WHERE account_id = :a"),
            {"a": account_id},
        ).one()
    )


def test_only_providers_activated_without_an_accepted_identity_go_back_to_review(engine):
    alembic("upgrade", PREVIOUS)
    with engine.begin() as connection:
        without = _provider(connection, "Sans identité")
        with_identity = _provider(connection, "Avec identité")
        _accepted_identity(connection, with_identity)
        suspended = _provider(connection, "Suspendu", suspended=True)
        waiting = _provider(connection, "En attente", verified=False)

    alembic("upgrade", REVISION)
    with engine.connect() as connection:
        assert _state(connection, without) == ("pending_verification", False, False, "pending")
        assert _state(connection, with_identity) == ("available", True, False, "verified")
        assert _state(connection, suspended) == ("offline", True, True, "verified")
        assert _state(connection, waiting) == ("pending_verification", False, False, "pending")

    alembic("downgrade", PREVIOUS)
    with engine.connect() as connection:
        assert _state(connection, without) == ("pending_verification", False, False, "pending")
        assert _state(connection, with_identity) == ("available", True, False, "verified")
