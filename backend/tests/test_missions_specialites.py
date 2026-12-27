"""Demande avec spécialité, mode et type de lieu (Ben, 04/12) : seuls les
prestataires qui ont choisi cette spécialité, ce mode et ce lieu sont
prévenus ; une mission à distance n'a pas de lieu et démarre au paiement
(« comme Upwork ») ; « Mission terminée » ouvre les 48 h du client.

Chaque refus est vérifié, et chaque prestataire qui ne doit PAS être prévenu
l'est aussi : un filtre trop large enverrait la demande à n'importe qui.
"""

import importlib
from datetime import datetime, timedelta
from decimal import Decimal
import itertools

import pytest
from fastapi.testclient import TestClient

from backend.app import crud, ledger, notifications, presence
from backend.tests import profils_de_test

TELEGRAM_KEY = "test-telegram-service-key-not-a-secret-0001"
WHATSAPP_KEY = "test-whatsapp-service-key-not-a-secret-0002"
ADMIN = 900
CLIENT = 42
_KEYS = itertools.count(1)
GOMBE_POINT = {"latitude": -4.3076, "longitude": 15.3125, "landmark": "Portail bleu après la poste"}
SPECIALTIES = "/api/admin/services/service_plomberie/specialties/"


@pytest.fixture
def backend(backend_db_url, monkeypatch):
    importlib.import_module("backend.app.main")
    monkeypatch.setenv("DATABASE_URL", backend_db_url)
    monkeypatch.setenv("BACKEND_API_KEY_TELEGRAM", TELEGRAM_KEY)
    monkeypatch.setenv("BACKEND_API_KEY_WHATSAPP", WHATSAPP_KEY)
    monkeypatch.setenv("PRESENCE_CODE_KEY", "test-presence-key-not-a-secret-0000000000")
    database = importlib.reload(importlib.import_module("backend.app.database"))
    importlib.reload(importlib.import_module("backend.app.models"))
    main = importlib.reload(importlib.import_module("backend.app.main"))
    database.init_db()
    with database.SessionLocal() as db:
        profils_de_test.admin(db, ADMIN)
    main.database = database
    return main


@pytest.fixture
def api(backend):
    with TestClient(backend.app) as test_client:
        yield test_client


def tg(telegram_id):
    return {"X-API-Key": TELEGRAM_KEY, "X-Actor-Channel": "telegram", "X-Actor-Id": str(telegram_id)}


def code(response):
    return response.json()["detail"]["code"]


def publish(api, key, modes, diagnostic="requis", names=None):
    names = names or {"fr": key, "ln": key, "en": key}
    response = api.put(SPECIALTIES + key, headers=tg(ADMIN), json={
        "names": names, "position": 1, "is_active": True, "modes": modes, "diagnostic": diagnostic,
    })
    assert response.status_code == 200, response.text


def provider(api, telegram_id, specialties, communes=("Gombe",)):
    """Prestataire de plomberie vérifié et disponible, avec ces choix
    (code, modes, types de lieu)."""
    choices = [
        {"service_key": "service_plomberie", "specialty_code": key, "modes": modes, "place_types": places}
        for key, modes, places in specialties
    ]
    saved = api.put("/api/me/provider-profile", headers=tg(telegram_id), json={
        "full_name": f"Prestataire {telegram_id}", "phone_number": f"+2438100000{telegram_id:02d}",
        "services": ["service_plomberie"], "communes": list(communes), "specialties": choices,
    })
    assert saved.status_code == 200, saved.text
    account_id = api.get("/api/me/profile", headers=tg(telegram_id)).json()["account_id"]
    with importlib.import_module("backend.app.database").SessionLocal() as db:
        profils_de_test.identite_acceptee(db, account_id)
        db.commit()
    assert api.post(f"/api/admin/providers/{account_id}/verify", headers=tg(ADMIN)).status_code == 200
    assert api.patch("/api/me/provider-profile/status", json={"status": "available"}, headers=tg(telegram_id)).status_code == 200
    return account_id


def ask(api, client=CLIENT, key=None, **fields):
    api.put("/api/me/client-profile", json={"first_name": "Client"}, headers=tg(client))
    body = {
        "creation_key": key or f"demande-{next(_KEYS)}",
        "service": "service_plomberie",
        "commune": "Gombe",
        **fields,
    }
    return api.post("/api/bot/missions", json=body, headers=tg(client))


def alerted(response):
    assert response.status_code == 200, response.text
    return sorted(response.json()["alerted_provider_telegram_ids"])


@pytest.fixture
def catalogue(api):
    """Deux spécialités de plomberie : « fuites » sur place ou à distance,
    « debouchage » sur place seulement."""
    publish(api, "fuites", ["sur_place", "a_distance"])
    publish(api, "debouchage", ["sur_place"])


def test_a_service_with_published_specialties_needs_a_valid_choice(api, catalogue):
    on_site = {"specialty_code": "fuites", "mode": "sur_place", "place_type": "house", "destination": GOMBE_POINT}
    cases = [
        ({"destination": GOMBE_POINT, "place_type": "house"}, "specialty_required"),
        ({**on_site, "specialty_code": "inconnue"}, "invalid_specialty"),
        ({**on_site, "mode": None}, "invalid_specialty"),
        ({**on_site, "specialty_code": "debouchage", "mode": "a_distance", "place_type": None, "destination": None}, "mode_not_offered"),
        ({**on_site, "place_type": None}, "place_type_required"),
        ({**on_site, "destination": None}, "invalid_destination"),
        ({**on_site, "mode": "a_distance"}, "remote_mission_has_no_place"),
        ({**on_site, "mode": "a_distance", "place_type": None}, "remote_mission_has_no_place"),
        ({**on_site, "mode": "a_distance", "destination": None}, "remote_mission_has_no_place"),
    ]
    for fields, expected in cases:
        refused = ask(api, **fields)
        assert (refused.status_code, code(refused)) == (400, expected), fields
    assert ask(api, **on_site).status_code == 200


def test_a_service_without_published_specialty_refuses_one(api, catalogue):
    refused = ask(api, service="service_nettoyage", specialty_code="fuites", mode="sur_place",
                  place_type="house", destination=GOMBE_POINT)
    assert (refused.status_code, code(refused)) == (400, "invalid_specialty")
    assert ask(api, service="service_nettoyage", destination=GOMBE_POINT).status_code == 200


def test_an_archived_specialty_is_no_longer_requestable(api, catalogue):
    response = api.put(SPECIALTIES + "debouchage", headers=tg(ADMIN), json={
        "names": {"fr": "d", "ln": "d", "en": "d"}, "position": 1, "is_active": False,
        "modes": ["sur_place"], "diagnostic": "requis",
    })
    assert response.status_code == 200, response.text
    refused = ask(api, specialty_code="debouchage", mode="sur_place", place_type="house", destination=GOMBE_POINT)
    assert (refused.status_code, code(refused)) == (400, "invalid_specialty")


def test_only_providers_who_chose_this_specialty_mode_and_place_are_alerted(api, catalogue):
    provider(api, 11, [("fuites", ["sur_place"], ["house"])])
    provider(api, 12, [("fuites", ["sur_place"], ["office"])])                  # autre lieu
    provider(api, 13, [("debouchage", ["sur_place"], ["house"])])               # autre spécialité
    provider(api, 14, [("fuites", ["sur_place"], ["house"])], communes=("Limete",))  # autre commune
    provider(api, 15, [("fuites", ["a_distance"], [])], communes=("Limete",))   # à distance seulement
    provider(api, 16, [("fuites", ["sur_place", "a_distance"], ["house"]), ("debouchage", ["sur_place"], ["office"])])

    on_site = ask(api, specialty_code="fuites", mode="sur_place", place_type="house", destination=GOMBE_POINT)
    assert alerted(on_site) == [11, 16]
    assert on_site.json()["mission"]["specialty_code"] == "fuites"
    assert on_site.json()["mission"]["mode"] == "sur_place"

    # À distance, personne ne se déplace : la commune ne compte plus, le lieu non plus.
    remote = ask(api, specialty_code="fuites", mode="a_distance")
    assert alerted(remote) == [15, 16]
    mission = remote.json()["mission"]
    assert (mission["mode"], mission["place_type"]) == ("a_distance", None)

    # Une spécialité choisie pour un autre type de lieu ne vaut pas pour celui-ci.
    office = ask(api, specialty_code="debouchage", mode="sur_place", place_type="office", destination=GOMBE_POINT)
    assert alerted(office) == [16]


def test_the_same_creation_key_with_another_specialty_is_refused(api, catalogue):
    fields = {"specialty_code": "fuites", "mode": "sur_place", "place_type": "house", "destination": GOMBE_POINT}
    first = ask(api, key="meme-demande", **fields)
    assert first.status_code == 200
    again = ask(api, key="meme-demande", **fields)
    assert again.status_code == 200 and again.json()["created"] is False
    assert again.json()["mission"]["mission_id"] == first.json()["mission"]["mission_id"]
    other = ask(api, key="meme-demande", **{**fields, "specialty_code": "debouchage"})
    assert (other.status_code, code(other)) == (409, "creation_key_reused")


def _accepted_quote(db, mission_id, provider_account_id, amount=40.0):
    quote = crud.BotQuote(
        mission_id=mission_id, provider_account_id=provider_account_id, amount=Decimal(str(amount)),
        currency="USD", delay_hours=24, status="accepted", quote_number=1,
        valid_until=datetime.utcnow() + timedelta(hours=72),
        document_facts=profils_de_test.quote_facts(),
    )
    db.add(quote)
    db.commit()
    return quote.id


def test_a_remote_mission_starts_at_payment_and_finishes_like_upwork(api, backend, catalogue):
    remote_provider = provider(api, 15, [("fuites", ["a_distance"], [])])
    created = ask(api, specialty_code="fuites", mode="a_distance")
    assert alerted(created) == [15]
    mission_id = created.json()["mission"]["mission_id"]

    with backend.database.SessionLocal() as db:
        client_account = ledger.account_id_for(db, ledger.TELEGRAM, CLIENT)
        quote_id = _accepted_quote(db, mission_id, remote_provider)
        mission = ledger.fund_mission(db, mission_id, method="mobile_money", client_account_id=client_account, quote_id=quote_id)
        # Pas de présence à confirmer : l'argent bloqué lance le travail.
        assert (mission.status, mission.payment_status) == ("in_progress", "paid_escrow")
        notice = db.query(notifications.Notification).filter_by(
            event_key=f"mission_funded:{mission_id}", recipient_account_id=remote_provider,
        ).one()
        assert notice.message_key == "payment_confirmed_provider_notify_remote"
        assert [[button["action"] for button in row] for row in notice.buttons] == [[f"mission_finish_{mission_id}"]]

        # Le parcours sur place (arrivée, code) ne s'applique pas.
        with pytest.raises(ledger.MoneyError) as refused:
            presence.declare_arrival(db, mission_id, remote_provider)
        assert refused.value.code == "invalid_state"
        db.rollback()

        finished = ledger.finish_mission(db, mission_id, remote_provider)
        assert finished.status == "awaiting_confirmation"
        assert finished.release_after - finished.status_changed_at == ledger.AUTO_RELEASE_DELAY


def test_an_on_site_mission_still_waits_for_presence(api, backend, catalogue):
    on_site_provider = provider(api, 11, [("fuites", ["sur_place"], ["house"])])
    created = ask(api, specialty_code="fuites", mode="sur_place", place_type="house", destination=GOMBE_POINT)
    mission_id = created.json()["mission"]["mission_id"]
    with backend.database.SessionLocal() as db:
        client_account = ledger.account_id_for(db, ledger.TELEGRAM, CLIENT)
        quote_id = _accepted_quote(db, mission_id, on_site_provider)
        mission = ledger.fund_mission(db, mission_id, method="mobile_money", client_account_id=client_account, quote_id=quote_id)
        assert mission.status == "confirmed"
        notice = db.query(notifications.Notification).filter_by(
            event_key=f"mission_funded:{mission_id}", recipient_account_id=on_site_provider,
        ).one()
        assert notice.message_key == "payment_confirmed_provider_notify"


def test_the_alert_tells_the_provider_the_specialty_and_how_to_work(api, backend):
    publish(api, "fuites", ["sur_place", "a_distance"], names={"fr": "Fuites d'eau", "ln": "Mai ezali kobima", "en": "Water leaks"})
    on_site_provider = provider(api, 11, [("fuites", ["sur_place"], ["apartment"])])
    remote_provider = provider(api, 15, [("fuites", ["a_distance"], [])])
    on_site = ask(api, specialty_code="fuites", mode="sur_place", place_type="apartment", destination=GOMBE_POINT)
    remote = ask(api, specialty_code="fuites", mode="a_distance")

    def alert(mission_id, account_id, lang):
        with backend.database.SessionLocal() as db:
            notice = db.query(notifications.Notification).filter_by(
                event_key=f"mission_alert:{mission_id}", recipient_account_id=account_id,
            ).one()
            assert notice.message_key == "new_mission_alert_specialty"
            return notifications.render(db, notice, lang).text

    on_site_text = alert(on_site.json()["mission"]["mission_id"], on_site_provider, "fr")
    assert "Spécialité : <b>Fuites d&#x27;eau</b>" in on_site_text
    assert "Intervention : <b>Sur place · appartement</b>" in on_site_text
    remote_text = alert(remote.json()["mission"]["mission_id"], remote_provider, "en")
    assert "Specialty: <b>Water leaks</b>" in remote_text
    assert "How: <b>Remotely</b>" in remote_text


def test_a_mission_without_specialty_keeps_the_usual_alert(api, backend):
    plain_provider = provider(api, 11, [])
    created = ask(api, destination=GOMBE_POINT)
    assert alerted(created) == [11]
    with backend.database.SessionLocal() as db:
        notice = db.query(notifications.Notification).filter_by(
            event_key=f"mission_alert:{created.json()['mission']['mission_id']}", recipient_account_id=plain_provider,
        ).one()
        assert notice.message_key == "new_mission_alert"
        assert "specialty" not in notice.params


def test_providers_are_told_once_when_their_service_gets_specialties(api, backend):
    plumber = provider(api, 11, [])
    cleaner = api.put("/api/me/provider-profile", headers=tg(12), json={
        "full_name": "Nettoyeur", "phone_number": "+243810000012", "services": ["service_nettoyage"], "communes": ["Gombe"],
    })
    assert cleaner.status_code == 200
    publish(api, "fuites", ["sur_place"])
    publish(api, "debouchage", ["sur_place"])

    with backend.database.SessionLocal() as db:
        notices = db.query(notifications.Notification).filter(
            notifications.Notification.message_key == "provider_specialties_published_notice",
        ).all()
        assert [notice.recipient_account_id for notice in notices] == [plumber]
        assert notices[0].buttons == [[{"label": "button_my_specialties", "action": "prest_specialties"}]]
        text = notifications.render(db, notices[0], "fr").text
        assert "Plomberie" in text and "Mes spécialités" in text
