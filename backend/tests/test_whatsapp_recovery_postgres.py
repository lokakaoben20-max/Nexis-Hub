# ruff: noqa: F811  (fixtures pytest importées de test_whatsapp_recovery)
"""Récupération de compte WhatsApp sur un vrai Postgres : quota partagé sous concurrence.

Ne s'exécute que si `NEXIS_TEST_POSTGRES_URL` désigne un serveur Postgres de
test : chaque test y reçoit sa propre base, quel que soit
`NEXIS_TEST_BACKEND_DB`. En CI, il tourne donc dans les deux jobs sans jamais
être sauté.
"""

import os

import pytest

from backend.app import whatsapp_recovery
from backend.tests.test_whatsapp_recovery import (  # noqa: F401
    RECEIVED,
    _paid_mission,
    _submit,
    api,
    backend,
)

pytestmark = pytest.mark.skipif(
    not os.getenv("NEXIS_TEST_POSTGRES_URL"), reason="NEXIS_TEST_POSTGRES_URL absent : pas de Postgres de test"
)


@pytest.fixture
def backend_db_url(postgres_db_url):
    """Ces tests vérifient les verrous de Postgres : jamais SQLite."""
    return postgres_db_url


def test_concurrent_recovery_submissions_share_the_old_number_quota(api, backend, monkeypatch):
    from concurrent.futures import ThreadPoolExecutor
    from threading import Barrier

    from backend.app.models import WhatsAppRecovery

    _, answers = _paid_mission(api, backend, monkeypatch)
    ready = Barrier(4)

    def send(index):
        ready.wait(timeout=10)
        return _submit(api, {**answers, "amount": "1 USD"}, sender=f"CD.123987{index}").json()

    with ThreadPoolExecutor(max_workers=4) as executor:
        assert list(executor.map(send, range(4), timeout=30)) == [RECEIVED] * 4
    with backend.database.SessionLocal() as db:
        assert db.query(WhatsAppRecovery).count() == whatsapp_recovery.MAX_ATTEMPTS
