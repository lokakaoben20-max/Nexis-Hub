"""Diagnostic avant devis dans le bot Telegram, contre le vrai backend.

Prestataire : réglage offert ou payant, réponse à une alerte qui demande un
diagnostic (obligatoire, ou au choix), constat puis devis après le
diagnostic. Client : choisir une proposition offerte, payer une proposition
payante (portefeuille ou Mobile Money), l'écarter, annuler avant l'arrivée
ou ne pas poursuivre. Chaque argent est vérifié dans le registre du backend.
"""

import asyncio
from decimal import Decimal

import pytest
from fastapi.testclient import TestClient

from messages import get_message
from telegram_bot import backend_client, dashboard, mission, payment
from telegram_bot import diagnostic as flow
from tests.conftest import TEST_BACKEND_API_KEY

ADMIN = 990
CLIENT = 410
PROVIDER = 420
OTHER_PROVIDER = 421
GOMBE_POINT = {"latitude": -4.3076, "longitude": 15.3125, "landmark": "Portail bleu après la poste"}
FINDINGS = "Joint du robinet usé, fuite sous l'évier"


# --- Faux objets Telegram ------------------------------------------------------------


class User:
    def __init__(self, telegram_id):
        self.id = telegram_id
        self.first_name = "Test"
        self.language_code = "fr"


class Screen:
    """Message du bot : ce qu'il affiche, ses boutons et ses réponses."""

    def __init__(self):
        self.texts = []
        self.markups = []
        self.markup_removed = False

    async def edit_text(self, text, parse_mode=None, reply_markup=None):
        self.texts.append(text)
        self.markups.append(reply_markup)

    async def answer(self, text, parse_mode=None, reply_markup=None):
        self.texts.append(text)
        self.markups.append(reply_markup)

    async def edit_reply_markup(self, reply_markup=None):
        self.markup_removed = reply_markup is None


class Callback:
    def __init__(self, telegram_id, data):
        self.from_user = User(telegram_id)
        self.data = data
        self.message = Screen()
        self.alert = None

    async def answer(self, text=None, show_alert=False):
        self.alert = text


class Typed(Screen):
    def __init__(self, telegram_id, text):
        super().__init__()
        self.from_user = User(telegram_id)
        self.text = text


class State:
    def __init__(self):
        self.data = {}
        self.state = None

    async def get_data(self):
        return dict(self.data)

    async def update_data(self, **kwargs):
        self.data.update(kwargs)

    async def set_state(self, state):
        self.state = state

    async def clear(self):
        self.data, self.state = {}, None


def tap(handler, telegram_id, data, state=None):
    callback = Callback(telegram_id, data)
    asyncio.run(handler(callback, state) if state is not None else handler(callback))
    return callback


def typed(handler, telegram_id, text, state):
    message = Typed(telegram_id, text)
    asyncio.run(handler(message, state))
    return message


def buttons(markup):
    return [button.callback_data for row in markup.inline_keyboard for button in row if button.callback_data]


# --- Le monde du test : catalogue, prestataires, client ---------------------------------


def headers(telegram_id):
    return {"X-API-Key": TEST_BACKEND_API_KEY, "X-Actor-Channel": "telegram", "X-Actor-Id": str(telegram_id)}


@pytest.fixture
def api(live_backend):
    from backend.app import main

    live_backend.grant_admin(ADMIN)
    with TestClient(main.app) as client:
        for key, modes, policy in (
            ("fuites", ["sur_place", "a_distance"], "requis"),
            ("robinets", ["sur_place"], "selon_besoin"),
        ):
            published = client.put(
                f"/api/admin/services/service_plomberie/specialties/{key}",
                headers=headers(ADMIN),
                json={"names": {"fr": key, "ln": key, "en": key}, "position": 1, "is_active": True, "modes": modes, "diagnostic": policy},
            )
            assert published.status_code == 200, published.text
        yield client


def make_provider(api, telegram_id, choice=None, fee_usd=None):
    specialties = [
        {"service_key": "service_plomberie", "specialty_code": "fuites", "modes": ["sur_place", "a_distance"], "place_types": ["house"]},
        {"service_key": "service_plomberie", "specialty_code": "robinets", "modes": ["sur_place"], "place_types": ["house"]},
    ]
    saved = api.put("/api/me/provider-profile", headers=headers(telegram_id), json={
        "full_name": f"Prestataire {telegram_id}", "phone_number": f"+243810000{telegram_id:03d}",
        "services": ["service_plomberie"], "communes": ["Gombe"], "specialties": specialties,
    })
    assert saved.status_code == 200, saved.text
    account_id = api.get("/api/me/profile", headers=headers(telegram_id)).json()["account_id"]
    from backend.app import database
    from backend.tests import profils_de_test

    with database.SessionLocal() as session:
        profils_de_test.identite_acceptee(session, account_id)
        session.commit()
    assert api.post(f"/api/admin/providers/{account_id}/verify", headers=headers(ADMIN)).status_code == 200
    assert api.patch("/api/me/provider-profile/status", json={"status": "available"}, headers=headers(telegram_id)).status_code == 200
    if choice is not None:
        body = {"choice": choice} if fee_usd is None else {"choice": choice, "fee_usd": fee_usd}
        assert api.put("/api/me/provider-profile/diagnostic", headers=headers(telegram_id), json=body).status_code == 200


def ask(api, specialty="fuites", mode="sur_place"):
    api.put("/api/me/client-profile", json={"first_name": "Cliente", "phone_number": "+243810000410"}, headers=headers(CLIENT))
    body = {"creation_key": f"demande-{specialty}-{mode}", "service": "service_plomberie", "commune": "Gombe",
            "specialty_code": specialty, "mode": mode}
    if mode == "sur_place":
        body |= {"place_type": "house", "destination": GOMBE_POINT}
    created = api.post("/api/bot/missions", json=body, headers=headers(CLIENT))
    assert created.status_code == 200, created.text
    return created.json()["mission"]["mission_id"]


def offer_id_from_notice(live_backend):
    """Bouton « Choisir ce prestataire » de la proposition reçue par le client."""
    for chat_id, markup in reversed(live_backend.markups):
        if chat_id == CLIENT and markup:
            for row in markup["inline_keyboard"]:
                for button in row:
                    if button["callback_data"].startswith("diagnostic_accept_"):
                        return int(button["callback_data"].removeprefix("diagnostic_accept_"))
    raise AssertionError("aucune proposition reçue par le client")


def offered_by_bot(live_backend, mission_id, provider=PROVIDER):
    proposed = tap(flow.proposer_diagnostic, provider, f"diag_offer_{mission_id}", State())
    assert proposed.alert is None, proposed.alert
    return offer_id_from_notice(live_backend)


def booking(api, mission_id):
    return api.get(f"/api/bot/missions/{mission_id}", headers=headers(CLIENT)).json()["diagnostic"]["booking"]


# --- Prestataire : réglage -----------------------------------------------------------


def test_the_provider_sets_a_paid_diagnostic_in_dollars(api):
    make_provider(api, PROVIDER)
    state = State()

    screen = tap(flow.reglage_diagnostic, PROVIDER, "prest_diagnostic", state)
    assert "pas encore choisi" in screen.message.texts[0]
    assert buttons(screen.message.markups[0]) == ["diag_set_offered", "diag_set_paid", "profil_prestataire"]

    tap(flow.reglage_payant, PROVIDER, "diag_set_paid", state)
    assert state.state == flow.DiagnosticSetting.fee

    unreadable = typed(flow.reglage_prix_recu, PROVIDER, "huit dollars", state)
    assert unreadable.texts == [get_message("diagnostic_fee_unreadable", "fr")]
    too_low = typed(flow.reglage_prix_recu, PROVIDER, "4,99", state)
    assert too_low.texts == [get_message("money_error_diagnostic_fee_below_minimum", "fr")]
    assert state.state == flow.DiagnosticSetting.fee, "il retape un prix"

    saved = typed(flow.reglage_prix_recu, PROVIDER, "7,50 $", state)
    assert "payant, 7.50 $" in saved.texts[0]
    assert state.state is None
    assert api.get("/api/me/provider-profile/diagnostic", headers=headers(PROVIDER)).json()["diagnostic"]["fee_usd"] == "7.50"


def test_a_fee_is_read_to_the_cent_only():
    assert flow.parse_fee_usd("8") == "8.00"
    assert flow.parse_fee_usd("7,5") == "7.50"
    assert flow.parse_fee_usd(" 12.25 $") == "12.25"
    for unreadable in ("", "7,505", "1.2.3", "-5", "cinq", "5e2"):
        assert flow.parse_fee_usd(unreadable) is None, unreadable


# --- Prestataire : alerte -------------------------------------------------------------


def test_a_required_diagnostic_offers_no_direct_quote(api, live_backend):
    make_provider(api, PROVIDER, "offered")
    mission_id = ask(api, "fuites")
    state = State()

    accepted = tap(mission.accepter_mission_prestataire, PROVIDER, f"provider_accept_{mission_id}", state)

    assert accepted.message.texts == [
        get_message("diagnostic_required_prompt", "fr", mission_id=mission_id, current=get_message("diagnostic_setting_offered", "fr"))
    ]
    assert buttons(accepted.message.markups[0]) == [f"diag_offer_{mission_id}", "profil_prestataire"]
    assert state.state is None, "pas de devis commencé"


def test_an_optional_diagnostic_lets_the_provider_quote_directly(api, live_backend):
    make_provider(api, PROVIDER, "offered")
    mission_id = ask(api, "robinets")

    accepted = tap(mission.accepter_mission_prestataire, PROVIDER, f"provider_accept_{mission_id}", State())
    assert buttons(accepted.message.markups[0]) == [f"diag_offer_{mission_id}", f"quote_direct_{mission_id}", "profil_prestataire"]

    state = State()
    direct = tap(mission.devis_direct, PROVIDER, f"quote_direct_{mission_id}", state)
    assert direct.message.texts == [get_message("quote_start_prompt", "fr", mission_id=mission_id)]
    assert state.state == mission.QuoteCreation.currency


def test_a_provider_without_a_setting_chooses_then_offers(api, live_backend):
    make_provider(api, PROVIDER)
    mission_id = ask(api, "fuites")
    state = State()

    asked = tap(flow.proposer_diagnostic, PROVIDER, f"diag_offer_{mission_id}", state)
    assert asked.message.texts[0] == get_message("diagnostic_choice_needed", "fr", mission_id=mission_id)
    assert state.data == {"diag_pending_mission": mission_id}

    chosen = tap(flow.reglage_offert, PROVIDER, "diag_set_offered", state)
    assert buttons(chosen.message.markups[-1]) == [f"diag_offer_{mission_id}", "profil_prestataire"], "il propose tout de suite"

    proposed = tap(flow.proposer_diagnostic, PROVIDER, f"diag_offer_{mission_id}", State())
    assert proposed.message.texts == [
        get_message("diagnostic_offer_sent", "fr", mission_id=mission_id, fee=get_message("diagnostic_fee_offered", "fr"))
    ]
    assert offer_id_from_notice(live_backend)


# --- Client : choisir ------------------------------------------------------------------


def test_the_client_chooses_a_free_diagnostic(api, live_backend):
    make_provider(api, PROVIDER, "offered")
    mission_id = ask(api, "fuites")
    offer_id = offered_by_bot(live_backend, mission_id)

    chosen = tap(flow.client_choisit_diagnostic, CLIENT, f"diagnostic_accept_{offer_id}")

    assert chosen.alert is None, chosen.alert
    assert "Prestataire 420" in chosen.message.texts[0]
    assert buttons(chosen.message.markups[0]) == [f"diag_view_{mission_id}", "profil_client"]
    assert live_backend.mission(mission_id).status == "diagnostic_booked"
    again = tap(flow.client_choisit_diagnostic, CLIENT, f"diagnostic_accept_{offer_id}")
    assert again.alert == get_message("money_error_diagnostic_offer_not_open", "fr")


def test_a_paid_diagnostic_is_chosen_by_paying_it_from_the_wallet(api, live_backend):
    make_provider(api, PROVIDER, "paid", "8.00")
    mission_id = ask(api, "fuites")
    offer_id = offered_by_bot(live_backend, mission_id)

    screen = tap(flow.client_choisit_diagnostic, CLIENT, f"diagnostic_accept_{offer_id}")
    assert "8.00 USD" in screen.message.texts[0]
    assert buttons(screen.message.markups[0]) == [f"diag_paywallet_{offer_id}", f"diag_paymm_{offer_id}", "profil_client"]
    assert live_backend.mission(mission_id).status != "diagnostic_booked", "rien n'est choisi sans l'argent"

    poor = tap(flow.client_paie_diagnostic_portefeuille, CLIENT, f"diag_paywallet_{offer_id}")
    assert poor.alert == get_message("money_error_insufficient_balance", "fr")

    live_backend.credit_wallet(CLIENT, 10.0)
    paid = tap(flow.client_paie_diagnostic_portefeuille, CLIENT, f"diag_paywallet_{offer_id}")
    assert paid.alert is None, paid.alert
    assert get_message("diagnostic_chosen_paid_client", "fr", mission_id=mission_id, prestataire="Prestataire 420", fee="8.00 USD") == paid.message.texts[0]
    assert live_backend.balance(CLIENT) == pytest.approx(2.0)
    assert booking(api, mission_id)["money"]["funding"] is not None

    # Double appui : le serveur rend le même choix, sans payer une seconde fois.
    tap(flow.client_paie_diagnostic_portefeuille, CLIENT, f"diag_paywallet_{offer_id}")
    assert live_backend.balance(CLIENT) == pytest.approx(2.0), "jamais payé deux fois"


def test_a_paid_diagnostic_by_mobile_money_is_chosen_when_the_money_arrives(api, live_backend):
    make_provider(api, PROVIDER, "paid", "8.00")
    mission_id = ask(api, "fuites")
    offer_id = offered_by_bot(live_backend, mission_id)

    operators = tap(flow.client_paie_diagnostic_mobile, CLIENT, f"diag_paymm_{offer_id}")
    assert f"diag_op_{offer_id}_mpesa" in buttons(operators.message.markups[0])

    paid = tap(flow.client_paie_diagnostic_operateur, CLIENT, f"diag_op_{offer_id}_mpesa")

    assert paid.alert is None, paid.alert
    funding = booking(api, mission_id)["money"]["funding"]
    assert paid.message.texts == [get_message(
        "payment_mobile_confirmed_diagnostic_client", "fr",
        mission_id=mission_id, ref=funding["reference"], total=float(funding["total"]), currency="USD",
    )]
    assert live_backend.mission(mission_id).status == "diagnostic_booked"


def test_the_client_declines_a_proposal(api, live_backend):
    make_provider(api, PROVIDER, "offered")
    mission_id = ask(api, "fuites")
    offer_id = offered_by_bot(live_backend, mission_id)

    declined = tap(flow.client_ecarte_diagnostic, CLIENT, f"diagnostic_reject_{offer_id}")

    assert declined.alert == get_message("toast_diagnostic_rejected", "fr")
    assert declined.message.markup_removed
    from backend.app.models import DiagnosticOffer

    with live_backend.database.SessionLocal() as session:
        assert session.get(DiagnosticOffer, offer_id).status == "rejected"


def test_another_client_never_reads_nor_pays_an_offer(api, live_backend):
    make_provider(api, PROVIDER, "paid", "8.00")
    mission_id = ask(api, "fuites")
    offer_id = offered_by_bot(live_backend, mission_id)
    live_backend.client(499, first_name="Autre")
    live_backend.credit_wallet(499, 50.0)

    read = tap(flow.client_choisit_diagnostic, 499, f"diagnostic_accept_{offer_id}")
    paid = tap(flow.client_paie_diagnostic_portefeuille, 499, f"diag_paywallet_{offer_id}")

    assert read.alert == paid.alert == get_message("money_error_diagnostic_offer_not_found", "fr")
    assert live_backend.balance(499) == pytest.approx(50.0)


# --- Client : suivre, annuler, ne pas poursuivre ----------------------------------------


def test_the_client_cancels_a_paid_diagnostic_before_the_arrival(api, live_backend):
    make_provider(api, PROVIDER, "paid", "8.00")
    mission_id = ask(api, "fuites")
    offer_id = offered_by_bot(live_backend, mission_id)
    live_backend.credit_wallet(CLIENT, 8.0)
    tap(flow.client_paie_diagnostic_portefeuille, CLIENT, f"diag_paywallet_{offer_id}")

    listed = tap(dashboard.afficher_missions_client, CLIENT, "client_missions")
    assert f"diag_view_{mission_id}" in buttons(listed.message.markups[0])

    seen = tap(flow.client_voit_diagnostic, CLIENT, f"diag_view_{mission_id}")
    assert buttons(seen.message.markups[0]) == [f"diag_end_{mission_id}", "client_missions"]
    asked = tap(flow.client_demande_arret, CLIENT, f"diag_end_{mission_id}")
    assert asked.message.texts == [get_message("diagnostic_cancel_paid_confirm", "fr", mission_id=mission_id)]
    assert live_backend.balance(CLIENT) == pytest.approx(0.0), "rien ne bouge avant la confirmation"

    done = tap(flow.client_confirme_arret, CLIENT, f"diag_endok_cancel_{mission_id}")

    assert done.message.texts == [get_message("diagnostic_cancelled_paid_client", "fr", mission_id=mission_id)]
    assert live_backend.balance(CLIENT) == pytest.approx(8.0), "remboursé sur le portefeuille"
    again = tap(flow.client_confirme_arret, CLIENT, f"diag_endok_cancel_{mission_id}")
    assert live_backend.balance(CLIENT) == pytest.approx(8.0), again.alert


def test_a_remote_diagnostic_cannot_be_cancelled_by_the_client(api, live_backend):
    make_provider(api, PROVIDER, "offered")
    mission_id = ask(api, "fuites", mode="a_distance")
    offer_id = offered_by_bot(live_backend, mission_id)
    tap(flow.client_choisit_diagnostic, CLIENT, f"diagnostic_accept_{offer_id}")

    seen = tap(flow.client_voit_diagnostic, CLIENT, f"diag_view_{mission_id}")
    assert buttons(seen.message.markups[0]) == ["client_missions"]
    refused = tap(flow.client_demande_arret, CLIENT, f"diag_end_{mission_id}")
    assert refused.alert == get_message("money_error_diagnostic_not_cancellable", "fr")


# --- Prestataire : constat puis devis -----------------------------------------------------


def _quote_lines(state, telegram_id=PROVIDER):
    asyncio.run(mission.devis_devise_recue(Callback(telegram_id, "quote_currency_usd"), state))
    typed(mission.devis_ligne_description, telegram_id, "Remplacement du joint", state)
    typed(mission.devis_ligne_prix, telegram_id, "25", state)
    asyncio.run(mission.devis_lignes_terminees(Callback(telegram_id, "quote_lines_done"), state))
    typed(mission.devis_delai_recu, telegram_id, "4", state)
    return typed(mission.devis_message_recu, telegram_id, "-", state)


def test_after_a_remote_diagnostic_the_findings_come_with_the_first_quote(api, live_backend):
    make_provider(api, PROVIDER, "paid", "8.00")
    mission_id = ask(api, "fuites", mode="a_distance")
    offer_id = offered_by_bot(live_backend, mission_id)
    live_backend.credit_wallet(CLIENT, 8.0)
    tap(flow.client_paie_diagnostic_portefeuille, CLIENT, f"diag_paywallet_{offer_id}")
    state = State()

    asked = tap(mission.diagnostic_constat, PROVIDER, f"diagnostic_report_{mission_id}", state)
    assert asked.message.texts == [get_message("diagnostic_findings_prompt", "fr", mission_id=mission_id, min=10, max=2000)]
    assert state.state == mission.QuoteCreation.findings
    short = typed(mission.diagnostic_constat_recu, PROVIDER, "Fuite", state)
    assert short.texts == [get_message("diagnostic_findings_length", "fr", min=10, max=2000)]
    typed(mission.diagnostic_constat_recu, PROVIDER, FINDINGS, state)
    assert state.state == mission.QuoteCreation.currency

    review = _quote_lines(state)
    assert review.texts[0].startswith(get_message("diagnostic_findings_block", "fr", findings="Joint du robinet usé, fuite sous l&#x27;évier"))
    sent = tap(mission.devis_envoyer, PROVIDER, "quote_send", state)

    assert sent.alert is None, sent.message.texts
    assert live_backend.mission(mission_id).status == "quoted"
    assert booking(api, mission_id)["findings"] == FINDINGS
    assert booking(api, mission_id)["money"]["settlement"]["kind"] == "diag_payout", "le diagnostic écrit paie le prestataire"
    assert live_backend.balance(PROVIDER) == pytest.approx(8.0)

    # Un second devis (correction) ne redemande pas le constat.
    again = tap(mission.diagnostic_constat, PROVIDER, f"diagnostic_report_{mission_id}", State())
    assert again.message.texts == [get_message("diagnostic_quote_start", "fr", mission_id=mission_id)]


def test_only_the_booked_provider_reports_the_diagnostic(api, live_backend):
    make_provider(api, PROVIDER, "offered")
    make_provider(api, OTHER_PROVIDER, "offered")
    mission_id = ask(api, "fuites", mode="a_distance")
    offer_id = offered_by_bot(live_backend, mission_id)
    tap(flow.client_choisit_diagnostic, CLIENT, f"diagnostic_accept_{offer_id}")

    other = tap(mission.diagnostic_constat, OTHER_PROVIDER, f"diagnostic_report_{mission_id}", State())

    assert other.alert in (
        get_message("money_error_diagnostic_not_booked", "fr"),
        get_message("provider_mission_not_found", "fr"),
    )


def test_after_the_diagnostic_the_client_can_stop(api, live_backend):
    make_provider(api, PROVIDER, "offered")
    mission_id = ask(api, "fuites", mode="a_distance")
    offer_id = offered_by_bot(live_backend, mission_id)
    tap(flow.client_choisit_diagnostic, CLIENT, f"diagnostic_accept_{offer_id}")
    state = State()
    tap(mission.diagnostic_constat, PROVIDER, f"diagnostic_report_{mission_id}", state)
    typed(mission.diagnostic_constat_recu, PROVIDER, FINDINGS, state)
    _quote_lines(state)
    tap(mission.devis_envoyer, PROVIDER, "quote_send", state)

    seen = tap(flow.client_voit_diagnostic, CLIENT, f"diag_view_{mission_id}")
    assert "Joint du robinet" in seen.message.texts[0]
    assert buttons(seen.message.markups[0]) == [f"diag_end_{mission_id}", "client_missions"]
    asked = tap(flow.client_demande_arret, CLIENT, f"diag_end_{mission_id}")
    assert asked.message.texts == [get_message("diagnostic_stop_confirm", "fr", mission_id=mission_id)]

    done = tap(flow.client_confirme_arret, CLIENT, f"diag_endok_stop_{mission_id}")

    assert done.message.texts == [get_message("diagnostic_stopped_client", "fr", mission_id=mission_id)]
    assert booking(api, mission_id)["end_reason"] == "client_stopped"


def test_nothing_moves_while_the_backend_is_down(api, live_backend, monkeypatch):
    make_provider(api, PROVIDER, "paid", "8.00")
    mission_id = ask(api, "fuites")
    offer_id = offered_by_bot(live_backend, mission_id)
    live_backend.credit_wallet(CLIENT, 10.0)
    from tests.test_dispute_flow import _go_offline

    _go_offline(monkeypatch)
    paid = tap(flow.client_paie_diagnostic_portefeuille, CLIENT, f"diag_paywallet_{offer_id}")

    assert paid.alert == get_message("money_backend_unavailable", "fr")
    assert live_backend.balance(CLIENT) == pytest.approx(10.0)
    assert Decimal("10.0") == Decimal(str(live_backend.balance(CLIENT)))


def test_an_old_cancellation_never_stops_a_done_diagnostic(api, live_backend):
    """« Annuler » confirmé après que le diagnostic a été fait : rien n'est
    écrit, la question à jour est posée."""
    make_provider(api, PROVIDER, "offered")
    mission_id = ask(api, "fuites", mode="a_distance")
    offer_id = offered_by_bot(live_backend, mission_id)
    tap(flow.client_choisit_diagnostic, CLIENT, f"diagnostic_accept_{offer_id}")
    state = State()
    tap(mission.diagnostic_constat, PROVIDER, f"diagnostic_report_{mission_id}", state)
    typed(mission.diagnostic_constat_recu, PROVIDER, FINDINGS, state)
    _quote_lines(state)
    tap(mission.devis_envoyer, PROVIDER, "quote_send", state)

    old = tap(flow.client_confirme_arret, CLIENT, f"diag_endok_cancel_{mission_id}")

    assert old.alert == get_message("money_error_diagnostic_state_changed", "fr")
    assert old.message.texts == [get_message("diagnostic_stop_confirm", "fr", mission_id=mission_id)]
    assert f"diag_endok_stop_{mission_id}" in buttons(old.message.markups[0])


def test_choosing_again_after_a_refund_does_not_say_the_money_is_held(api, live_backend):
    make_provider(api, PROVIDER, "paid", "8.00")
    mission_id = ask(api, "fuites")
    offer_id = offered_by_bot(live_backend, mission_id)
    live_backend.credit_wallet(CLIENT, 8.0)
    tap(flow.client_paie_diagnostic_portefeuille, CLIENT, f"diag_paywallet_{offer_id}")
    tap(flow.client_confirme_arret, CLIENT, f"diag_endok_cancel_{mission_id}")

    again = tap(flow.client_paie_diagnostic_portefeuille, CLIENT, f"diag_paywallet_{offer_id}")

    assert again.message.texts == [get_message("mission_moved_on_client", "fr", mission_id=mission_id)]
    assert live_backend.balance(CLIENT) == pytest.approx(8.0)


def _arrived(api, live_backend, fee=None):
    make_provider(api, PROVIDER, *(("offered",) if fee is None else ("paid", fee)))
    mission_id = ask(api, "fuites")
    offer_id = offered_by_bot(live_backend, mission_id)
    if fee is None:
        tap(flow.client_choisit_diagnostic, CLIENT, f"diagnostic_accept_{offer_id}")
    else:
        live_backend.credit_wallet(CLIENT, float(fee))
        tap(flow.client_paie_diagnostic_portefeuille, CLIENT, f"diag_paywallet_{offer_id}")
    asyncio.run(backend_client.declare_arrival(mission_id, PROVIDER))
    return mission_id


def test_confirming_the_arrival_says_the_diagnostic_begins(api, live_backend):
    mission_id = _arrived(api, live_backend)
    yes = tap(payment.client_confirme_presence, CLIENT, f"presence_yes_{mission_id}")
    assert get_message("presence_confirmed_diagnostic_client", "fr", mission_id=mission_id) in yes.message.texts


@pytest.mark.parametrize("fee", [None, "8.00"])
def test_reporting_the_wrong_person_during_a_diagnostic_says_it_is_closed(api, live_backend, fee):
    mission_id = _arrived(api, live_backend, fee)
    wrong = tap(payment.client_presence_pas_lui_confirme, CLIENT, f"presence_wrongok_{mission_id}")
    assert get_message("presence_wrong_diagnostic_client", "fr", mission_id=mission_id) in wrong.message.texts
