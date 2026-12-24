"""Mode maintenance dans la Mini App (backend/app/maintenance.py) : NexisHub
en maintenance, aucune demande de la page ne part au backend, elle reçoit le
code `maintenance` et l'écrit dans la langue de la personne ; la page et les
contrôles de santé restent servis."""

import re
from pathlib import Path

from backend.app import interrupteurs
from telegram_bot import backend_client
from tests.test_mini_app import CLIENT_ID, _auth, _register, client  # noqa: F401


def _switch(live_backend, open_):
    with live_backend.database.SessionLocal() as db:
        interrupteurs.switch(db, interrupteurs.SERVICE, open=open_, reason="test", source="cli")
    backend_client._service_status.update(at=None)


def test_every_page_request_answers_maintenance_and_nothing_changes(client, live_backend):  # noqa: F811
    _switch(live_backend, False)

    for response in (
        client.get(f"/api/profile/{CLIENT_ID}", headers=_auth()),
        _register(client),
    ):
        assert response.status_code == 503
        assert response.headers["X-Nexis-Code"] == "maintenance"
    assert client.get("/").status_code == 200
    assert client.get("/health/live").status_code == 200

    _switch(live_backend, True)
    assert client.get(f"/api/profile/{CLIENT_ID}", headers=_auth()).status_code == 200
    assert live_backend.profile(CLIENT_ID)["provider"] is None, "rien n'est enregistré"


def test_maintenance_starting_after_the_check_still_reads_as_maintenance(client, live_backend):  # noqa: F811
    _switch(live_backend, True)
    assert client.get(f"/api/profile/{CLIENT_ID}", headers=_auth()).status_code == 200  # lu ouvert, gardé 10 s
    with live_backend.database.SessionLocal() as db:
        interrupteurs.switch(db, interrupteurs.SERVICE, open=False, reason="test", source="cli")

    response = _register(client)
    assert response.status_code == 503
    assert response.headers["X-Nexis-Code"] == "maintenance"


def test_the_page_has_the_maintenance_text_in_its_three_languages():
    texts = (Path(__file__).resolve().parents[1] / "mini_app" / "static" / "i18n.js").read_text(encoding="utf-8")
    found = re.findall(r'^\s+maintenance: "([^"]+)",$', texts, re.MULTILINE)
    assert len(found) == 3
    assert found[0].startswith("NexisHub est en maintenance")
    assert found[2].startswith("NexisHub is under maintenance")
