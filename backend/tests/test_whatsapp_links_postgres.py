# ruff: noqa: F811  (fixtures pytest importées de test_whatsapp_links)
"""Liaison WhatsApp sur un vrai Postgres : décisions concurrentes de l'équipe.

Ne s'exécute que si `NEXIS_TEST_POSTGRES_URL` désigne un serveur Postgres de
test : chaque test y reçoit sa propre base, quel que soit
`NEXIS_TEST_BACKEND_DB`. En CI, il tourne donc dans les deux jobs sans jamais
être sauté.
"""

import os

import pytest

from backend.tests.test_whatsapp_channel import as_telegram
from backend.tests.test_whatsapp_links import (  # noqa: F401
    _contest_routes,
    _linked_account,
    backend,
    client,
)

pytestmark = pytest.mark.skipif(
    not os.getenv("NEXIS_TEST_POSTGRES_URL"), reason="NEXIS_TEST_POSTGRES_URL absent : pas de Postgres de test"
)


@pytest.fixture
def backend_db_url(postgres_db_url):
    """Ces tests vérifient les verrous de Postgres : jamais SQLite."""
    return postgres_db_url


def test_concurrent_opposite_decisions_commit_only_once(client, backend, monkeypatch):
    from concurrent.futures import ThreadPoolExecutor
    from threading import Barrier

    from backend.app import admins
    from backend.app.models import AuthEvent, Notification

    account_id, _, link_id = _linked_account(client, backend, monkeypatch)
    with backend.database.SessionLocal() as db:
        admins.grant(db, 98, "Examiner les contestations WhatsApp")
    user_url, review_url = _contest_routes(link_id)
    assert client.post(user_url, headers=as_telegram()).status_code == 200

    ready = Barrier(2)

    def decide(admin_id, decision):
        ready.wait(timeout=10)
        return client.post(review_url, headers=as_telegram(admin_id), json={
            "decision": decision, "reason": "Contrôle du dossier",
        })

    with ThreadPoolExecutor(max_workers=2) as executor:
        confirm = executor.submit(decide, 98, "confirmed")
        reject = executor.submit(decide, 99, "rejected")
        assert sorted([confirm.result(timeout=20).status_code, reject.result(timeout=20).status_code]) == [200, 409]

    with backend.database.SessionLocal() as db:
        assert db.query(AuthEvent).filter_by(type="wa_link_reviewed", account_id=account_id).count() == 1
        assert db.query(Notification).filter_by(event_key=f"wa_link_reviewed:{link_id}").count() == 1
