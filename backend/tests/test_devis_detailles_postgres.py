# ruff: noqa: F811  (fixtures pytest importées de test_devis_detailles)
"""Devis détaillés sur un vrai Postgres : deux corrections simultanées.

Ne s'exécute que si `NEXIS_TEST_POSTGRES_URL` désigne un serveur Postgres de
test : chaque test y reçoit sa propre base, quel que soit
`NEXIS_TEST_BACKEND_DB`. En CI, il tourne donc dans les deux jobs sans jamais
être sauté.
"""

import os
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier

import pytest

from backend.tests.test_devis_detailles import (  # noqa: F401
    _mission,
    _quote,
    _revise,
    _wa_write,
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


def test_two_simultaneous_corrections_make_a_single_new_version(api, backend):
    from backend.app.models import BotQuote

    mission_id = _mission(api, backend)
    quote_id = _quote(api, mission_id)["id"]
    ready = Barrier(2)

    def correct(_):
        ready.wait(timeout=10)
        return _revise(api, quote_id).status_code

    with ThreadPoolExecutor(max_workers=2) as executor:
        assert sorted(executor.map(correct, range(2), timeout=30)) == [200, 409]
    with backend.database.SessionLocal() as db:
        assert db.query(BotQuote).filter(BotQuote.status == "pending").count() == 1
        assert db.query(BotQuote).filter(BotQuote.status == "replaced").count() == 1


def test_a_correction_and_an_acceptance_at_the_same_time_never_both_win(api, backend):
    """Le client accepte la version 1 pendant que le prestataire la corrige :
    soit l'acceptation passe et la correction est refusée, soit la correction
    passe et l'acceptation est refusée (`quote_replaced`). Jamais les deux."""
    from backend.app.models import BotQuote

    mission_id = _mission(api, backend)
    quote_id = _quote(api, mission_id)["id"]
    ready = Barrier(2)

    def act(which):
        ready.wait(timeout=10)
        if which == "revise":
            return which, _revise(api, quote_id).status_code
        return which, api.post(f"/api/bot/quotes/{quote_id}/accept", headers=_wa_write()).status_code

    with ThreadPoolExecutor(max_workers=2) as executor:
        outcomes = dict(executor.map(act, ("revise", "accept"), timeout=30))
    assert sorted(outcomes.values()) == [200, 409]
    with backend.database.SessionLocal() as db:
        statuses = sorted(quote.status for quote in db.query(BotQuote).all())
    assert statuses in (["accepted"], ["pending", "replaced"])
