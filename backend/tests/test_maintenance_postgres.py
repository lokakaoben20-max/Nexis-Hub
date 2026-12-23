"""Mode maintenance sous accès simultanés, sur un vrai Postgres : le verrou
partagé de la ligne `service` (backend/app/maintenance.py) n'existe pas sous
SQLite.

Ce qui est prouvé : un délai en train de se déclencher tient la ligne
`service` jusqu'à son commit ; couper le service attend qu'il ait fini, et
la coupure est datée après lui. Un délai échu avant la coupure ne peut donc
jamais être repoussé à moitié, ni déclenché pendant la maintenance.
"""

import os
import threading
from datetime import datetime

import pytest
from sqlalchemy import create_engine, text
from sqlalchemy.orm import sessionmaker

from backend.app import interrupteurs, ledger, maintenance
from backend.app.models import MoneySwitch, MoneySwitchEvent
from backend.tests.test_litiges_postgres import pg_url  # noqa: F401 (fixture)

URL = os.getenv("NEXIS_TEST_POSTGRES_URL", "")

pytestmark = pytest.mark.skipif(not URL, reason="NEXIS_TEST_POSTGRES_URL absent : pas de Postgres de test")


@pytest.fixture
def sessions(pg_url):  # noqa: F811
    engine = create_engine(pg_url, future=True)
    MoneySwitch.metadata.create_all(bind=engine)
    factory = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)
    with factory() as db:
        # Comme la migration b8c9d0e1f2a3 : la ligne existe, ouverte.
        db.add(MoneySwitch(name=interrupteurs.SERVICE, is_open=True, changed_at=datetime.utcnow(), reason="créé"))
        db.commit()
    yield factory
    engine.dispose()


def test_cutting_waits_for_a_deadline_already_firing_and_is_dated_after_it(sessions):
    firing = sessions()
    maintenance.hold_running(firing)  # la libération automatique a commencé

    done = threading.Event()

    def cut():
        with sessions() as db:
            interrupteurs.switch(db, interrupteurs.SERVICE, open=False, reason="mise à jour", source="cli")
        done.set()

    worker = threading.Thread(target=cut)
    worker.start()
    assert not done.wait(0.5)  # la coupure attend la fin du délai

    finished_at = datetime.utcnow()
    firing.commit()
    worker.join(5)
    assert done.is_set()
    firing.close()

    with sessions() as db:
        event = db.query(MoneySwitchEvent).one()
        assert (event.is_open, event.at >= finished_at) == (False, True)
        with pytest.raises(ledger.MoneyError) as refused:
            maintenance.hold_running(db)
        assert refused.value.code == "maintenance"


def test_a_deadline_cannot_fire_while_the_service_is_being_reopened(sessions):
    with sessions() as db:
        interrupteurs.switch(db, interrupteurs.SERVICE, open=False, reason="mise à jour", source="cli")

    reopening = sessions()
    reopening.get(MoneySwitch, interrupteurs.SERVICE, with_for_update=True)  # réouverture en cours

    with sessions() as db:
        db.execute(text("SET LOCAL lock_timeout = '300ms'"))
        with pytest.raises(Exception) as blocked:
            maintenance.hold_running(db)
        assert "lock" in str(blocked.value).lower()
    reopening.rollback()
    reopening.close()
