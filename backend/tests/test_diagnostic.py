"""Diagnostic avant devis, offert (décisions de Ben du 11/12 et du 23/12/2026).

- spécialité « requis » : aucun devis avant le diagnostic ; « selon le
  besoin » : diagnostic ou devis direct ; « sans » : pas de diagnostic ;
- le prestataire choisit offert ou payant (5 $ minimum), journalisé ; le
  payant est payé avant (test_diagnostic_payant.py) ;
- les prestataires prévenus répondent par une offre, le client en choisit une ;
- sur place : la présence confirme le diagnostic, le devis porte le constat,
  le paiement du devis démarre le travail ; à distance : le diagnostic écrit
  (constat + devis) fait le diagnostic ;
- sans diagnostic 24 heures après le choix, la demande est close ; sur place,
  le client annule tant que le prestataire n'a pas dit « je suis arrivé ».

Chaque refus est vérifié avec son code : un garde trop large laisserait un
prestataire chiffrer sans diagnostic, ou un autre que celui choisi.
"""

import importlib
import itertools
from datetime import timedelta
from decimal import Decimal

import pytest
from fastapi.testclient import TestClient

from backend.app import diagnostic, ledger, notifications, presence, specialties
from backend.app.models import (
    BotMission,
    BotQuote,
    DiagnosticOffer,
    MissionDiagnostic,
    ProviderDiagnosticChange,
)
from backend.tests import profils_de_test

TELEGRAM_KEY = "test-telegram-service-key-not-a-secret-0001"
WHATSAPP_KEY = "test-whatsapp-service-key-not-a-secret-0002"
ADMIN = 900
CLIENT = 42
_KEYS = itertools.count(1)
GOMBE_POINT = {"latitude": -4.3076, "longitude": 15.3125, "landmark": "Portail bleu après la poste"}
SPECIALTIES = "/api/admin/services/service_plomberie/specialties/"
FINDINGS = "Joint du robinet usé, fuite sous l'évier"
LINES = [{"description": "Remplacement du joint", "unit_price": "25.00"}]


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
    # Les tâches lisent la base du test (SessionLocal importée au chargement).
    importlib.reload(importlib.import_module("backend.app.tasks"))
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


def wa_client(bsuid):
    return {"X-API-Key": WHATSAPP_KEY, "X-Actor-Channel": "whatsapp", "X-Actor-Id": bsuid}


def code(response):
    return response.json()["detail"]["code"]


def publish(api, key, modes, diagnostic_value):
    response = api.put(SPECIALTIES + key, headers=tg(ADMIN), json={
        "names": {"fr": key, "ln": key, "en": key}, "position": 1, "is_active": True,
        "modes": modes, "diagnostic": diagnostic_value,
    })
    assert response.status_code == 200, response.text


def provider(api, telegram_id, specialties_chosen, choice="offered"):
    choices = [
        {"service_key": "service_plomberie", "specialty_code": key, "modes": modes, "place_types": places}
        for key, modes, places in specialties_chosen
    ]
    saved = api.put("/api/me/provider-profile", headers=tg(telegram_id), json={
        "full_name": f"Prestataire {telegram_id}", "phone_number": f"+2438100000{telegram_id:02d}",
        "services": ["service_plomberie"], "communes": ["Gombe"], "specialties": choices,
    })
    assert saved.status_code == 200, saved.text
    account_id = api.get("/api/me/profile", headers=tg(telegram_id)).json()["account_id"]
    with importlib.import_module("backend.app.database").SessionLocal() as db:
        profils_de_test.identite_acceptee(db, account_id)
        db.commit()
    assert api.post(f"/api/admin/providers/{account_id}/verify", headers=tg(ADMIN)).status_code == 200
    assert api.patch("/api/me/provider-profile/status", json={"status": "available"}, headers=tg(telegram_id)).status_code == 200
    if choice is not None:
        chosen = api.put("/api/me/provider-profile/diagnostic", headers=tg(telegram_id), json={"choice": choice})
        assert chosen.status_code == 200, chosen.text
    return account_id


def ask(api, specialty, mode="sur_place", client=CLIENT):
    api.put("/api/me/client-profile", json={"first_name": "Client"}, headers=tg(client))
    body = {"creation_key": f"demande-{next(_KEYS)}", "service": "service_plomberie", "commune": "Gombe",
            "specialty_code": specialty, "mode": mode}
    if mode == "sur_place":
        body |= {"place_type": "house", "destination": GOMBE_POINT}
    created = api.post("/api/bot/missions", json=body, headers=tg(client))
    assert created.status_code == 200, created.text
    return created.json()["mission"]["mission_id"]


def offer(api, mission_id, provider_tg):
    return api.post(f"/api/bot/missions/{mission_id}/diagnostic-offers", headers=tg(provider_tg))


def quote(api, mission_id, provider_tg, findings=None):
    body = {"mission_id": mission_id, "lines": LINES, "currency": "USD", "delay_hours": 4}
    if findings is not None:
        body["findings"] = findings
    return api.post("/api/bot/quotes", json=body, headers=tg(provider_tg))


def accept(api, offer_id, client=CLIENT):
    return api.post(f"/api/bot/diagnostic-offers/{offer_id}/accept", headers=tg(client))


def mission_view(api, mission_id, actor=CLIENT):
    response = api.get(f"/api/bot/missions/{mission_id}", headers=tg(actor))
    assert response.status_code == 200, response.text
    return response.json()


def notice(db, event_key, account_id):
    return db.query(notifications.Notification).filter_by(event_key=event_key, recipient_account_id=account_id).one()


def actions(row):
    return [[button["action"] for button in line] for line in row.buttons]


@pytest.fixture
def catalogue(api):
    """« fuites » : diagnostic obligatoire, sur place ou à distance ;
    « robinets » : au choix du prestataire ; « sanitaires » : sans."""
    publish(api, "fuites", ["sur_place", "a_distance"], "requis")
    publish(api, "robinets", ["sur_place"], "selon_besoin")
    publish(api, "sanitaires", ["sur_place"], "sans")


ALL = [("fuites", ["sur_place", "a_distance"], ["house"]), ("robinets", ["sur_place"], ["house"]), ("sanitaires", ["sur_place"], ["house"])]


# --- Catalogue ----------------------------------------------------------------------


def test_policy_follows_the_specialty_and_the_mode():
    assert specialties.diagnostic_policy("requis", "sur_place") == "required"
    assert specialties.diagnostic_policy("requis", "a_distance") == "required"
    assert specialties.diagnostic_policy("selon_besoin", "a_distance") == "optional"
    assert specialties.diagnostic_policy("si_panne", "sur_place") == "optional"
    assert specialties.diagnostic_policy("selon_besoin_sur_place", "sur_place") == "optional"
    assert specialties.diagnostic_policy("selon_besoin_sur_place", "a_distance") == "none"
    assert specialties.diagnostic_policy("sans", "sur_place") == "none"
    assert specialties.diagnostic_policy("devis_direct", "sur_place") == "none"


def test_a_remote_only_specialty_can_now_require_or_offer_a_diagnostic():
    assert specialties.intervention(["a_distance"], "requis") == (["a_distance"], "requis")
    assert specialties.intervention(["a_distance"], "selon_besoin") == (["a_distance"], "selon_besoin")
    for refused in ("devis_direct", "si_panne"):
        with pytest.raises(specialties.SpecialtyError) as error:
            specialties.intervention(["a_distance"], refused)
        assert error.value.code == "specialty_diagnostic_requires_on_site"


# --- Réglage du prestataire ------------------------------------------------------------


def test_the_provider_choice_is_checked_and_journaled(api, backend, catalogue):
    account = provider(api, 11, ALL, choice=None)
    assert api.get("/api/me/provider-profile/diagnostic", headers=tg(11)).json()["diagnostic"] == {
        "choice": None, "fee_usd": None, "min_fee_usd": "5.00",
    }
    url = "/api/me/provider-profile/diagnostic"
    for body, status, expected in (
        ({"choice": "paid", "fee_usd": "4.99"}, 422, "diagnostic_fee_below_minimum"),
        ({"choice": "paid", "fee_usd": "5.001"}, 422, "diagnostic_fee_invalid"),
        ({"choice": "paid", "fee_usd": "cinq"}, 422, "diagnostic_fee_invalid"),
        ({"choice": "paid"}, 422, "diagnostic_fee_invalid"),
        ({"choice": "offered", "fee_usd": "5.00"}, 422, "diagnostic_fee_not_allowed"),
    ):
        refused = api.put(url, headers=tg(11), json=body)
        assert (refused.status_code, code(refused)) == (status, expected), body
    assert api.put(url, headers=tg(11), json={"choice": "gratuit"}).status_code == 422

    for _ in range(2):  # rejoué : un seul changement journalisé
        saved = api.put(url, headers=tg(11), json={"choice": "offered"})
        assert saved.status_code == 200
        assert saved.json()["diagnostic"]["choice"] == "offered"
    paid = api.put(url, headers=tg(11), json={"choice": "paid", "fee_usd": "8.00"})
    assert paid.status_code == 200
    assert paid.json()["diagnostic"] == {"choice": "paid", "fee_usd": "8.00", "min_fee_usd": "5.00"}
    assert api.put(url, headers=tg(11), json={"choice": "offered"}).status_code == 200
    with backend.database.SessionLocal() as db:
        changes = db.query(ProviderDiagnosticChange).filter_by(account_id=account).order_by(ProviderDiagnosticChange.id).all()
        assert [(row.choice, row.fee_usd and str(row.fee_usd)) for row in changes] == [
            ("offered", None), ("paid", "8.00"), ("offered", None),
        ]
    assert api.get("/api/me/profile", headers=tg(11)).json()["provider"]["diagnostic"]["choice"] == "offered"


def test_a_provider_must_choose_before_offering(api, catalogue):
    provider(api, 11, ALL, choice=None)
    mission_id = ask(api, "fuites")
    refused = offer(api, mission_id, 11)
    assert (refused.status_code, code(refused)) == (409, "diagnostic_choice_required")


# --- Qui répond comment ---------------------------------------------------------------


def test_a_required_diagnostic_refuses_any_direct_quote(api, catalogue):
    provider(api, 11, ALL)
    mission_id = ask(api, "fuites")
    refused = quote(api, mission_id, 11)
    assert (refused.status_code, code(refused)) == (409, "diagnostic_required")


def test_an_optional_diagnostic_lets_the_provider_quote_directly_or_offer(api, catalogue):
    provider(api, 11, ALL)
    provider(api, 12, ALL)
    mission_id = ask(api, "robinets")
    refused = quote(api, mission_id, 11, findings=FINDINGS)
    assert (refused.status_code, code(refused)) == (422, "diagnostic_findings_not_expected")
    assert quote(api, mission_id, 11).status_code == 200
    assert offer(api, mission_id, 12).status_code == 200
    # Une réponse par prestataire, devis ou offre.
    assert code(offer(api, mission_id, 11)) == "already_responded"
    assert code(quote(api, mission_id, 12)) == "already_responded"
    assert code(api.post(f"/api/bot/missions/{mission_id}/decline", headers=tg(12))) == "already_responded"


def test_no_diagnostic_for_a_specialty_without_one(api, catalogue):
    provider(api, 11, ALL)
    mission_id = ask(api, "sanitaires")
    refused = offer(api, mission_id, 11)
    assert (refused.status_code, code(refused)) == (409, "diagnostic_not_offered_for_mission")
    assert quote(api, mission_id, 11).status_code == 200


def test_only_an_alerted_provider_offers(api, catalogue):
    provider(api, 11, ALL)
    provider(api, 13, [("robinets", ["sur_place"], ["house"])])  # pas prévenu : autre spécialité
    mission_id = ask(api, "fuites")
    refused = offer(api, mission_id, 13)
    assert (refused.status_code, code(refused)) == (403, "provider_not_alerted")


# --- Diagnostic sur place, de bout en bout -------------------------------------------


def test_on_site_diagnostic_from_offer_to_work(api, backend, catalogue):
    chosen = provider(api, 11, ALL)
    other = provider(api, 12, ALL)
    mission_id = ask(api, "fuites")
    first = offer(api, mission_id, 11)
    second = offer(api, mission_id, 12)
    assert first.status_code == second.status_code == 200
    assert first.json()["offer"]["offered"] is True and first.json()["offer"]["fee"] == "0.00"

    view = mission_view(api, mission_id)
    assert view["diagnostic"]["policy"] == "required"
    assert [item["status"] for item in view["diagnostic"]["offers"]] == ["pending", "pending"]
    # Un prestataire ne voit pas les offres des autres.
    assert "offers" not in mission_view(api, mission_id, actor=12)["diagnostic"]

    with backend.database.SessionLocal() as db:
        client_account = ledger.account_id_for(db, ledger.TELEGRAM, CLIENT)
        received = notice(db, f"diagnostic_offer:{first.json()['offer']['id']}", client_account)
        assert received.message_key == "diagnostic_offer_received_client"
        assert received.params["fee"] == {"$message": "diagnostic_fee_offered"}
        assert actions(received) == [[f"diagnostic_accept_{first.json()['offer']['id']}"], [f"diagnostic_reject_{first.json()['offer']['id']}"]]

    offer_id = first.json()["offer"]["id"]
    for _ in range(2):  # rejoué : même réservation
        booked = accept(api, offer_id)
        assert booked.status_code == 200, booked.text
        assert booked.json()["mission"]["status"] == "diagnostic_booked"
    refused = accept(api, second.json()["offer"]["id"])
    assert (refused.status_code, code(refused)) == (409, "diagnostic_offer_not_open")

    with backend.database.SessionLocal() as db:
        statuses = {row.provider_account_id: row.status for row in db.query(DiagnosticOffer).filter_by(mission_id=mission_id)}
        assert statuses == {chosen: "accepted", other: "rejected"}
        row = db.get(MissionDiagnostic, mission_id)
        assert row.deadline_at - row.booked_at == timedelta(hours=24)
        told = notice(db, f"diagnostic_booked:{mission_id}", chosen)
        assert told.message_key == "diagnostic_booked_provider"
        assert actions(told) == [[f"presence_arrived_{mission_id}"], [f"presence_code_{mission_id}"], [f"mission_place_{mission_id}"]]

    # Le lieu : au prestataire choisi seulement.
    assert api.get(f"/api/bot/missions/{mission_id}/destination", headers=tg(11)).status_code == 200
    assert api.get(f"/api/bot/missions/{mission_id}/destination", headers=tg(12)).status_code != 200

    # Pas de devis avant le diagnostic, ni d'un autre prestataire.
    assert code(quote(api, mission_id, 11, findings=FINDINGS)) == "diagnostic_not_done"
    assert code(quote(api, mission_id, 12, findings=FINDINGS)) == "mission_not_open"

    with backend.database.SessionLocal() as db:
        presence.declare_arrival(db, mission_id, chosen)
        client_code = presence.presence_code(mission_id)
        result = presence.confirm_by_code(db, mission_id, chosen, client_code)
        assert result.mission.status == "diagnosing"
        assert db.get(MissionDiagnostic, mission_id).started_at is not None
        client_account = ledger.account_id_for(db, ledger.TELEGRAM, CLIENT)
        assert notice(db, f"diagnostic_started:{mission_id}", client_account).message_key == "presence_confirmed_diagnostic_client"
        # Aucun argent n'a bougé : diagnostic offert.
        assert ledger.mission_operation(db, mission_id, ledger.FUNDING) is None

    assert code(quote(api, mission_id, 11)) == "diagnostic_findings_invalid"
    assert code(quote(api, mission_id, 11, findings="court")) == "diagnostic_findings_invalid"
    sent = quote(api, mission_id, 11, findings=FINDINGS)
    assert sent.status_code == 200, sent.text
    quote_id = sent.json()["quote"]["id"]
    assert mission_view(api, mission_id)["diagnostic"]["booking"]["findings"] == FINDINGS

    assert api.post(f"/api/bot/quotes/{quote_id}/accept", headers=tg(CLIENT)).status_code == 200
    with backend.database.SessionLocal() as db:
        client_account = ledger.account_id_for(db, ledger.TELEGRAM, CLIENT)
        mission = ledger.fund_mission(db, mission_id, method="mobile_money", client_account_id=client_account, quote_id=quote_id)
        # Présence déjà prouvée au diagnostic : le paiement démarre le travail.
        assert (mission.status, mission.payment_status) == ("in_progress", "paid_escrow")
        funded = notice(db, f"mission_funded:{mission_id}", chosen)
        assert funded.message_key == "payment_confirmed_provider_notify_diagnosed"
        assert actions(funded) == [[f"mission_finish_{mission_id}"], [f"mission_place_{mission_id}"]]
        # Rien n'est ajouté au prix : le diagnostic était offert.
        assert ledger._funded_amounts(db, mission)["total"] == Decimal("25.00")


def test_remote_diagnostic_is_the_written_report(api, backend, catalogue):
    chosen = provider(api, 11, ALL)
    mission_id = ask(api, "fuites", mode="a_distance")
    offer_id = offer(api, mission_id, 11).json()["offer"]["id"]
    assert accept(api, offer_id).status_code == 200
    with backend.database.SessionLocal() as db:
        told = notice(db, f"diagnostic_booked:{mission_id}", chosen)
        assert told.message_key == "diagnostic_booked_provider_remote"
        assert actions(told) == [[f"diagnostic_report_{mission_id}"]]
        with pytest.raises(ledger.MoneyError):
            presence.declare_arrival(db, mission_id, chosen)

    assert code(quote(api, mission_id, 11)) == "diagnostic_findings_invalid"
    sent = quote(api, mission_id, 11, findings=FINDINGS)
    assert sent.status_code == 200, sent.text
    with backend.database.SessionLocal() as db:
        row = db.get(MissionDiagnostic, mission_id)
        assert row.reported_at is not None and row.findings == FINDINGS
        # Diagnostic fait : l'échéance ne le close plus.
        assert diagnostic.lapse(db, mission_id, row.deadline_at + timedelta(hours=1)) is False
        assert db.get(BotMission, mission_id).status == "quoted"


def test_whatsapp_client_chooses_an_offer_once_per_key(api, backend, catalogue):
    provider(api, 11, ALL)
    registered = api.post("/api/whatsapp/client", headers=wa_client("CD.555555555555") | {"Idempotency-Key": "wa-inscription-1"},
                          json={"display_name": "Awa", "language": "fr"} | {})
    assert registered.status_code in (200, 201), registered.text
    body = {"creation_key": "wa-demande-1", "service": "service_plomberie", "specialty_code": "fuites",
            "mode": "a_distance"}
    created = api.post("/api/bot/missions", json=body,
                       headers=wa_client("CD.555555555555") | {"Idempotency-Key": "wa-mission-1"})
    assert created.status_code == 200, created.text
    mission_id = created.json()["mission"]["mission_id"]
    offer_id = offer(api, mission_id, 11).json()["offer"]["id"]
    headers = wa_client("CD.555555555555") | {"Idempotency-Key": "wa-choix-1"}
    first = api.post(f"/api/bot/diagnostic-offers/{offer_id}/accept", headers=headers)
    again = api.post(f"/api/bot/diagnostic-offers/{offer_id}/accept", headers=headers)
    assert first.status_code == again.status_code == 200, first.text
    assert first.json() == again.json()
    # Le prestataire n'est jamais nommé par son Telegram à un client WhatsApp.
    assert "provider_telegram_id" not in first.json()["mission"]


# --- Fin sans diagnostic -----------------------------------------------------------------


def _booked(api, specialty="fuites", mode="sur_place"):
    provider_account = provider(api, 11, ALL)
    mission_id = ask(api, specialty, mode=mode)
    offer_id = offer(api, mission_id, 11).json()["offer"]["id"]
    assert accept(api, offer_id).status_code == 200
    return mission_id, provider_account


def test_the_client_cancels_on_site_before_the_arrival_only(api, backend, catalogue):
    mission_id, provider_account = _booked(api)
    assert mission_view(api, mission_id)["diagnostic"]["booking"]["client_can_cancel"] is True
    with backend.database.SessionLocal() as db:
        presence.declare_arrival(db, mission_id, provider_account)
    refused = api.post(f"/api/bot/missions/{mission_id}/diagnostic/cancel", json={"outcome": "cancel"}, headers=tg(CLIENT))
    assert (refused.status_code, code(refused)) == (409, "provider_already_arrived")
    assert mission_view(api, mission_id)["diagnostic"]["booking"]["client_can_cancel"] is False


def test_a_cancelled_diagnostic_closes_the_request(api, backend, catalogue):
    mission_id, provider_account = _booked(api)
    other = api.post(f"/api/bot/missions/{mission_id}/diagnostic/cancel", json={"outcome": "cancel"}, headers=tg(11))
    assert (other.status_code, code(other)) == (403, "not_mission_client")
    for _ in range(2):  # rejoué : même réponse
        cancelled = api.post(f"/api/bot/missions/{mission_id}/diagnostic/cancel", json={"outcome": "cancel"}, headers=tg(CLIENT))
        assert cancelled.status_code == 200, cancelled.text
        assert cancelled.json()["mission"]["status"] == "cancelled"
    with backend.database.SessionLocal() as db:
        assert db.get(MissionDiagnostic, mission_id).end_reason == "client_cancelled"
        assert notice(db, f"diagnostic_cancelled:{mission_id}", provider_account).message_key == "diagnostic_cancelled_provider"
        with pytest.raises(ledger.MoneyError):
            presence.declare_arrival(db, mission_id, provider_account)
    assert code(quote(api, mission_id, 11, findings=FINDINGS)) == "mission_not_open"


def test_a_remote_diagnostic_is_not_cancellable_by_the_client(api, catalogue):
    mission_id, _ = _booked(api, mode="a_distance")
    refused = api.post(f"/api/bot/missions/{mission_id}/diagnostic/cancel", json={"outcome": "cancel"}, headers=tg(CLIENT))
    assert (refused.status_code, code(refused)) == (409, "diagnostic_not_cancellable")


def test_a_diagnostic_not_done_in_24_hours_lapses_once(api, backend, catalogue):
    mission_id, provider_account = _booked(api)
    with backend.database.SessionLocal() as db:
        deadline = db.get(MissionDiagnostic, mission_id).deadline_at
        assert diagnostic.lapse(db, mission_id, deadline - timedelta(seconds=1)) is False
    tasks = importlib.import_module("backend.app.tasks")
    assert tasks.close_diagnostic_deadlines(deadline)["diagnostics_lapsed"] == 1
    assert tasks.close_diagnostic_deadlines(deadline + timedelta(hours=1))["diagnostics_lapsed"] == 0
    with backend.database.SessionLocal() as db:
        row = db.get(MissionDiagnostic, mission_id)
        assert (row.end_reason, db.get(BotMission, mission_id).status) == ("lapsed", "cancelled")
        client_account = ledger.account_id_for(db, ledger.TELEGRAM, CLIENT)
        assert notice(db, f"diagnostic_lapsed:{mission_id}", client_account).message_key == "diagnostic_lapsed_client"
        assert notice(db, f"diagnostic_lapsed:{mission_id}", provider_account).message_key == "diagnostic_lapsed_provider"


def test_a_started_diagnostic_never_lapses(api, backend, catalogue):
    mission_id, provider_account = _booked(api)
    with backend.database.SessionLocal() as db:
        presence.confirm_by_client(db, mission_id, ledger.account_id_for(db, ledger.TELEGRAM, CLIENT))
        deadline = db.get(MissionDiagnostic, mission_id).deadline_at
        assert diagnostic.lapse(db, mission_id, deadline + timedelta(days=3)) is False
        assert db.get(BotMission, mission_id).status == "diagnosing"
        assert notice(db, f"diagnostic_started:{mission_id}", provider_account).message_key == "presence_confirmed_diagnostic_provider"


def test_wrong_person_at_a_free_diagnostic_closes_it_without_dispute(api, backend, catalogue):
    mission_id, provider_account = _booked(api)
    with backend.database.SessionLocal() as db:
        client_account = ledger.account_id_for(db, ledger.TELEGRAM, CLIENT)
        result = presence.report_wrong_person(db, mission_id, client_account)
        assert result.mission.status == "cancelled"
        assert db.get(MissionDiagnostic, mission_id).end_reason == "wrong_person"
        assert db.get(BotMission, mission_id).dispute_opened_at is None
        assert notice(db, f"presence_wrong:{mission_id}", provider_account).message_key == "diagnostic_wrong_person_provider"
        admin_account = ledger.account_id_for(db, ledger.TELEGRAM, ADMIN)
        assert notice(db, f"admin_presence_wrong:{mission_id}", admin_account) is not None


# --- Expirations ---------------------------------------------------------------------------


def test_an_expired_offer_cannot_be_chosen(api, backend, catalogue):
    provider(api, 11, ALL)
    mission_id = ask(api, "fuites")
    offer_id = offer(api, mission_id, 11).json()["offer"]["id"]
    with backend.database.SessionLocal() as db:
        row = db.get(DiagnosticOffer, offer_id)
        row.valid_until = ledger._utcnow() - timedelta(seconds=1)
        db.commit()
    refused = accept(api, offer_id)
    assert (refused.status_code, code(refused)) == (409, "diagnostic_offer_expired")
    tasks = importlib.import_module("backend.app.tasks")
    assert tasks.close_diagnostic_deadlines()["offers_expired"] == 1
    with backend.database.SessionLocal() as db:
        assert db.get(DiagnosticOffer, offer_id).status == "expired"


def test_after_a_diagnostic_an_expired_quote_waits_for_its_revision(api, backend, catalogue):
    mission_id, provider_account = _booked(api, mode="a_distance")
    quote_id = quote(api, mission_id, 11, findings=FINDINGS).json()["quote"]["id"]
    with backend.database.SessionLocal() as db:
        db.get(BotQuote, quote_id).valid_until = ledger._utcnow() - timedelta(seconds=1)
        db.commit()
    from backend.app import crud
    with backend.database.SessionLocal() as db:
        crud.expire_stale_quotes(db)
        # Pas de retour aux réponses : seul le prestataire du diagnostic chiffre.
        assert db.get(BotMission, mission_id).status == "diagnosing"
    revised = api.post(f"/api/bot/quotes/{quote_id}/revise", headers=tg(11),
                       json={"lines": LINES, "currency": "USD", "delay_hours": 6})
    assert revised.status_code == 200, revised.text
    assert revised.json()["mission"]["status"] == "quoted"


def test_a_rejected_offer_tells_its_provider(api, backend, catalogue):
    account = provider(api, 11, ALL)
    mission_id = ask(api, "fuites")
    offer_id = offer(api, mission_id, 11).json()["offer"]["id"]
    refused_by_other = api.post(f"/api/bot/diagnostic-offers/{offer_id}/reject", headers=tg(77))
    assert refused_by_other.status_code == 403
    for _ in range(2):
        assert api.post(f"/api/bot/diagnostic-offers/{offer_id}/reject", headers=tg(CLIENT)).status_code == 200
    assert code(accept(api, offer_id)) == "diagnostic_offer_not_open"
    with backend.database.SessionLocal() as db:
        assert notice(db, f"diagnostic_offer_rejected:{offer_id}", account).message_key == "diagnostic_offer_rejected_provider"


def test_once_booked_no_other_provider_offers_or_reads_the_findings(api, backend, catalogue):
    provider(api, 11, ALL)
    provider(api, 12, ALL)
    mission_id = ask(api, "fuites", mode="a_distance")
    offer_id = offer(api, mission_id, 11).json()["offer"]["id"]
    assert accept(api, offer_id).status_code == 200
    assert quote(api, mission_id, 11, findings=FINDINGS).status_code == 200
    # Chiffrée (`quoted`), la mission reste au prestataire du diagnostic.
    late = offer(api, mission_id, 12)
    assert (late.status_code, code(late)) == (409, "mission_not_open")
    assert mission_view(api, mission_id, actor=12)["diagnostic"]["booking"] is None
    assert mission_view(api, mission_id, actor=11)["diagnostic"]["booking"]["findings"] == FINDINGS
    assert mission_view(api, mission_id)["diagnostic"]["booking"]["findings"] == FINDINGS


def test_an_offer_of_another_client_does_not_exist(api, catalogue):
    provider(api, 11, ALL)
    mission_id = ask(api, "fuites")
    offer_id = offer(api, mission_id, 11).json()["offer"]["id"]
    ask(api, "fuites", client=77)  # un autre client, avec sa propre demande
    for path in ("accept", "reject"):
        stranger = api.post(f"/api/bot/diagnostic-offers/{offer_id}/{path}", headers=tg(77))
        missing = api.post(f"/api/bot/diagnostic-offers/{offer_id + 1000}/{path}", headers=tg(77))
        assert stranger.status_code == missing.status_code == 404, (stranger.text, missing.text)
        assert code(stranger) == code(missing)


@pytest.mark.parametrize("mode", ["a_distance", "sur_place"])
def test_after_the_diagnostic_the_client_may_stop(api, backend, catalogue, mode):
    mission_id, provider_account = _booked(api, mode=mode)
    if mode == "sur_place":
        with backend.database.SessionLocal() as db:
            presence.declare_arrival(db, mission_id, provider_account)
            presence.confirm_by_client(db, mission_id, ledger.account_id_for(db, ledger.TELEGRAM, CLIENT))
        assert mission_view(api, mission_id)["mission"]["status"] == "diagnosing"
        assert mission_view(api, mission_id)["diagnostic"]["booking"]["client_can_cancel"] is True
    assert quote(api, mission_id, 11, findings=FINDINGS).status_code == 200
    assert mission_view(api, mission_id)["diagnostic"]["booking"]["client_can_cancel"] is True
    for _ in range(2):  # rejoué : même réponse
        stopped = api.post(f"/api/bot/missions/{mission_id}/diagnostic/cancel", json={"outcome": "stop"}, headers=tg(CLIENT))
        assert stopped.status_code == 200, stopped.text
        assert stopped.json()["mission"]["status"] == "cancelled"
    with backend.database.SessionLocal() as db:
        assert db.get(MissionDiagnostic, mission_id).end_reason == "client_stopped"
        assert {q.status for q in db.query(BotQuote).filter_by(mission_id=mission_id)} == {"rejected"}
        assert notice(db, f"diagnostic_stopped:{mission_id}", provider_account).message_key == "diagnostic_stopped_provider"
        assert ledger.mission_operation(db, mission_id, ledger.FUNDING) is None
    assert api.get(f"/api/bot/missions/{mission_id}/destination", headers=tg(11)).status_code != 200


def test_maintenance_holds_then_pushes_the_diagnostic_deadlines(api, backend, catalogue, monkeypatch):
    from backend.app import interrupteurs

    mission_id, _ = _booked(api)
    provider(api, 12, ALL)
    waiting = ask(api, "fuites")
    pending = offer(api, waiting, 12).json()["offer"]["id"]
    cut_at = ledger._utcnow()
    clock = {"now": cut_at}
    monkeypatch.setattr(interrupteurs, "_utcnow", lambda: clock["now"])
    tasks = importlib.import_module("backend.app.tasks")
    with backend.database.SessionLocal() as db:
        deadline = db.get(MissionDiagnostic, mission_id).deadline_at
        valid_until = db.get(DiagnosticOffer, pending).valid_until
        interrupteurs.switch(db, interrupteurs.SERVICE, open=False, reason="mise à jour", source="cli")
        with pytest.raises(ledger.MoneyError) as refused:
            diagnostic.lapse(db, mission_id, deadline + timedelta(hours=1))
        assert refused.value.code == "maintenance"
        db.rollback()
    late = deadline + timedelta(days=5)
    assert tasks.close_diagnostic_deadlines(late) == {"offers_expired": 0, "diagnostics_lapsed": 0}
    with backend.database.SessionLocal() as db:
        clock["now"] = cut_at + timedelta(hours=3)
        interrupteurs.switch(db, interrupteurs.SERVICE, open=True, reason="fini", source="cli")
        db.expire_all()
        assert db.get(MissionDiagnostic, mission_id).deadline_at == deadline + timedelta(hours=3)
        assert db.get(DiagnosticOffer, pending).valid_until == valid_until + timedelta(hours=3)
        assert db.get(BotMission, mission_id).status == "diagnostic_booked"
