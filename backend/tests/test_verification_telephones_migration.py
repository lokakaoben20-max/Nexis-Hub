"""Migration f0a1b2c3d4e5 (vérification des téléphones par Apple ou Google)
sur un vrai Postgres.

Comme test_references_mobile_money_migration.py : ne s'exécute que si
`NEXIS_TEST_POSTGRES_URL` désigne une base Postgres jetable dont le nom finit
par `_test` (son schéma `public` est entièrement effacé).
"""

import pytest
from sqlalchemy import exc, text

from backend.tests.test_app_devices_migration import alembic
from backend.tests.test_references_mobile_money_migration import URL, _insert_account, engine  # noqa: F401 (fixture)

REVISION = "f0a1b2c3d4e5"
PREVIOUS = "e9f0a1b2c3d4"

pytestmark = pytest.mark.skipif(not URL, reason="NEXIS_TEST_POSTGRES_URL absent : pas de Postgres de test")


def _insert_device(connection, account_id, thumbprint, attestation, **proof):
    columns = ", ".join(proof)
    values = ", ".join(f":{name}" for name in proof)
    return connection.execute(
        text(
            "INSERT INTO devices (account_id, platform, public_key, key_thumbprint, attestation, app_version,"
            f" money_unlocked_at, created_at{', ' + columns if proof else ''})"
            " VALUES (:account, 'android', 'cle', :thumbprint, :attestation, '1.0.0', now(), now()"
            f"{', ' + values if proof else ''}) RETURNING id"
        ),
        {"account": account_id, "thumbprint": thumbprint, "attestation": attestation, **proof},
    ).scalar_one()


def _attestation(connection, device_id):
    return connection.execute(
        text("SELECT attestation, attested_at, attestation_source FROM devices WHERE id = :id"), {"id": device_id}
    ).one()


def test_a_device_marked_verified_without_proof_becomes_unverified(engine):
    alembic("upgrade", PREVIOUS)
    with engine.begin() as connection:
        account = _insert_account(connection)
        device = _insert_device(connection, account, "a" * 64, "verified")

    alembic("upgrade", REVISION)

    with engine.begin() as connection:
        assert tuple(_attestation(connection, device)) == ("unverified", None, None)
        assert connection.execute(text("SELECT count(*) FROM device_attestation_challenges")).scalar_one() == 0


def test_the_database_refuses_a_verified_device_without_a_dated_proof(engine):
    alembic("upgrade", REVISION)
    with engine.begin() as connection:
        account = _insert_account(connection)
    for index, (attestation, proof) in enumerate(
        [
            ("verified", {}),
            ("verified", {"attested_at": "2026-12-12"}),
            ("unverified", {"attested_at": "2026-12-12", "attestation_source": "apple_app_attest"}),
            ("verified", {"attested_at": "2026-12-12", "attestation_source": "selfie"}),
        ]
    ):
        with pytest.raises(exc.IntegrityError), engine.begin() as connection:
            _insert_device(connection, account, f"{index}" * 64, attestation, **proof)


def test_downgrade_turns_verified_phones_back_to_unverified(engine):
    alembic("upgrade", REVISION)
    with engine.begin() as connection:
        account = _insert_account(connection)
        device = _insert_device(
            connection, account, "b" * 64, "verified", attested_at="2026-12-12", attestation_source="google_play_integrity"
        )

    alembic("downgrade", PREVIOUS)

    with engine.begin() as connection:
        assert connection.execute(text("SELECT attestation FROM devices WHERE id = :id"), {"id": device}).scalar_one() == "unverified"
    alembic("upgrade", REVISION)
