"""Diagnostic payant : l'argent (décisions de Ben du 11/12, du 23/12 et du
24/12/2026).

- le client choisit une offre payante en la payant, avant le diagnostic :
  portefeuille (tout de suite) ou Mobile Money (à l'arrivée de l'argent) ;
- l'argent attend dans un séquestre à part, sans commission NexisHub ;
- versé au prestataire au code de présence (sur place) ou à l'envoi du
  diagnostic écrit (à distance) ;
- remboursé au client s'il annule avant « je suis arrivé », ou si rien
  n'est fait dans les 24 heures ;
- « Ce n'est pas lui » : l'argent reste bloqué, l'équipe tranche depuis la
  console (confirmation au téléphone) ;
- prix en francs : prix en dollars x taux de l'équipe, arrondi à la
  centaine au-dessus, figé dans l'offre ; sans taux, pas de prix en francs.

Chaque test vérifie aussi que le registre reste juste (partie double,
rapprochement) : un franc de trop ou de moins est un bug d'argent.
"""

import importlib
from datetime import timedelta
from decimal import Decimal

import pytest
from sqlalchemy import func

from backend.app import diagnostic, equipe, ledger, mobile_money, presence, reconciliation, taux
from backend.app.models import BotMission, DiagnosticOffer, LedgerEntry, MissionDiagnostic, PaymentIntent
from backend.tests.test_diagnostic import (  # noqa: F401 (fixtures)
    ADMIN,
    ALL,
    CLIENT,
    FINDINGS,
    accept,
    api,
    ask,
    backend,
    catalogue,
    code,
    notice,
    offer,
    provider,
    quote,
    tg,
)
from backend.tests.test_mobile_money import FakeGateway

FEE = "8.00"


@pytest.fixture
def gateway(monkeypatch):
    fake = FakeGateway()
    fake.fee = Decimal("0.20")  # 2,5 % de 8 $ : ce que le rapprochement attend
    monkeypatch.setattr(mobile_money, "get_gateway", lambda: fake)
    return fake


def paid_provider(api, telegram_id, fee=FEE):
    account = provider(api, telegram_id, ALL)
    chosen = api.put("/api/me/provider-profile/diagnostic", headers=tg(telegram_id), json={"choice": "paid", "fee_usd": fee})
    assert chosen.status_code == 200, chosen.text
    return account


def account_of(db, telegram_id):
    return ledger.account_id_for(db, ledger.TELEGRAM, telegram_id, create=True)


def top_up(backend, telegram_id, amount, currency="USD"):
    with backend.database.SessionLocal() as db:
        ledger.record_opening_balance(db, account_of(db, telegram_id), currency, amount)
        db.commit()


def wallet(db, telegram_id, currency="USD"):
    return ledger.balance(db, ledger.WALLET, account_of(db, telegram_id), currency)


def escrow(db, mission_id, currency="USD"):
    return ledger.balance(db, ledger.DIAGNOSTIC_ESCROW, mission_id, currency)


def pay(api, offer_id, client=CLIENT):
    return api.post(f"/api/bot/diagnostic-offers/{offer_id}/pay", headers=tg(client), json={"method": "wallet"})


def pay_mobile(api, offer_id, client=CLIENT):
    return api.post(
        f"/api/bot/diagnostic-offers/{offer_id}/payment-intents",
        headers=tg(client),
        json={"phone": "+243810000001", "operator": "mpesa"},
    )


def books_are_right(db):
    """Partie double et rapprochement : aucune anomalie."""
    totals = db.query(LedgerEntry.operation_id, func.sum(LedgerEntry.amount)).group_by(LedgerEntry.operation_id).all()
    assert all(Decimal(total) == 0 for _, total in totals), totals
    report = reconciliation.reconcile(db)
    assert report.anomalies == []


def booked_paid(api, backend, mode="sur_place", top=Decimal("10.00")):
    """Un prestataire à 8 $, une demande « fuites », le client paie depuis son
    portefeuille."""
    provider_account = paid_provider(api, 11)
    mission_id = ask(api, "fuites", mode=mode)
    offer_id = offer(api, mission_id, 11).json()["offer"]["id"]
    top_up(backend, CLIENT, top)
    paid = pay(api, offer_id)
    assert paid.status_code == 200, paid.text
    return mission_id, offer_id, provider_account


# --- Choisir en payant ----------------------------------------------------------------


def test_a_paid_offer_is_chosen_only_by_paying_it(api, backend, catalogue):
    paid_provider(api, 11)
    mission_id = ask(api, "fuites")
    sent = offer(api, mission_id, 11)
    assert sent.status_code == 200, sent.text
    shown = sent.json()["offer"]
    assert (shown["offered"], shown["fee"], shown["fee_usd"], shown["rate"], shown["currency"]) == (False, FEE, FEE, None, "USD")

    refused = accept(api, shown["id"])
    assert (refused.status_code, code(refused)) == (402, "diagnostic_payment_required")
    # Solde nul : refus, rien n'est écrit, l'offre reste ouverte.
    short = pay(api, shown["id"])
    assert (short.status_code, code(short)) == (409, "insufficient_balance")
    with backend.database.SessionLocal() as db:
        assert db.get(DiagnosticOffer, shown["id"]).status == "pending"
        assert db.get(MissionDiagnostic, mission_id) is None
        assert ledger.diagnostic_funding(db, mission_id) is None


def test_wallet_payment_books_the_diagnostic_once(api, backend, catalogue):
    mission_id, offer_id, provider_account = booked_paid(api, backend)
    again = pay(api, offer_id)  # rejoué : même réservation, aucun second débit
    assert again.status_code == 200, again.text
    assert again.json()["mission"]["status"] == "diagnostic_booked"
    with backend.database.SessionLocal() as db:
        assert wallet(db, CLIENT) == Decimal("2.00")
        assert escrow(db, mission_id) == Decimal("8.00")
        # Aucune commission sur le diagnostic.
        assert ledger.balance(db, ledger.PLATFORM, None, "USD") == Decimal("0.00")
        funding = ledger.diagnostic_funding(db, mission_id)
        assert funding.kind == "diag_fund_wallet"
        assert funding.details["provider_account_id"] == provider_account
        row = db.get(MissionDiagnostic, mission_id)
        assert row.fee == Decimal("8.00") and row.deadline_at - row.booked_at == timedelta(hours=24)
        books_are_right(db)
    money = api.get(f"/api/bot/missions/{mission_id}", headers=tg(CLIENT)).json()["diagnostic"]["booking"]["money"]
    assert money["funding"]["total"] == "8.00" and money["settlement"] is None


def test_a_free_offer_is_never_paid(api, catalogue):
    provider(api, 11, ALL)
    mission_id = ask(api, "fuites")
    offer_id = offer(api, mission_id, 11).json()["offer"]["id"]
    refused = pay(api, offer_id)
    assert code(refused) == "diagnostic_offered"
    refused = pay_mobile(api, offer_id)
    assert code(refused) == "diagnostic_offered"


def test_an_offer_of_another_client_cannot_be_paid(api, backend, catalogue, gateway):
    paid_provider(api, 11)
    mission_id = ask(api, "fuites")
    offer_id = offer(api, mission_id, 11).json()["offer"]["id"]
    ask(api, "fuites", client=77)
    top_up(backend, 77, "20.00")
    assert pay(api, offer_id, client=77).status_code == 404
    assert pay_mobile(api, offer_id, client=77).status_code == 404
    with backend.database.SessionLocal() as db:
        assert wallet(db, 77) == Decimal("20.00")
        assert db.query(PaymentIntent).count() == 0


# --- Versé au diagnostic fait ------------------------------------------------------------


def test_on_site_the_presence_code_pays_the_provider(api, backend, catalogue):
    mission_id, _, provider_account = booked_paid(api, backend)
    with backend.database.SessionLocal() as db:
        presence.declare_arrival(db, mission_id, provider_account)
        presence.confirm_by_code(db, mission_id, provider_account, presence.presence_code(mission_id))
        assert db.get(BotMission, mission_id).status == "diagnosing"
        assert escrow(db, mission_id) == Decimal("0.00")
        assert ledger.balance(db, ledger.WALLET, provider_account, "USD") == Decimal("8.00")
        assert ledger.diagnostic_settlement(db, mission_id).kind == "diag_payout"
        assert notice(db, f"diagnostic_settled:{mission_id}", provider_account).message_key == "diagnostic_paid_provider"
        books_are_right(db)
    # Payé dès le diagnostic commencé, même si le client ne poursuit pas.
    assert quote(api, mission_id, 11, findings=FINDINGS).status_code == 200
    stopped = api.post(f"/api/bot/missions/{mission_id}/diagnostic/cancel", json={"outcome": "stop"}, headers=tg(CLIENT))
    assert stopped.status_code == 200, stopped.text
    with backend.database.SessionLocal() as db:
        assert ledger.balance(db, ledger.WALLET, provider_account, "USD") == Decimal("8.00")
        assert wallet(db, CLIENT) == Decimal("2.00")
        books_are_right(db)


def test_remote_the_written_diagnostic_pays_the_provider(api, backend, catalogue):
    mission_id, _, provider_account = booked_paid(api, backend, mode="a_distance")
    sent = quote(api, mission_id, 11, findings=FINDINGS)
    assert sent.status_code == 200, sent.text
    with backend.database.SessionLocal() as db:
        assert ledger.balance(db, ledger.WALLET, provider_account, "USD") == Decimal("8.00")
        assert escrow(db, mission_id) == Decimal("0.00")
        books_are_right(db)
    # Le prix du devis n'est pas réduit : le diagnostic s'ajoute.
    quote_id = sent.json()["quote"]["id"]
    assert api.post(f"/api/bot/quotes/{quote_id}/accept", headers=tg(CLIENT)).status_code == 200
    with backend.database.SessionLocal() as db:
        mission = ledger.fund_mission(
            db, mission_id, method="mobile_money", client_account_id=account_of(db, CLIENT), quote_id=quote_id
        )
        assert ledger._funded_amounts(db, mission)["total"] == Decimal("25.00")
        books_are_right(db)


# --- Remboursé -------------------------------------------------------------------------------


def test_cancel_before_arrival_refunds_the_client(api, backend, catalogue):
    mission_id, _, provider_account = booked_paid(api, backend)
    for _ in range(2):  # rejoué : un seul remboursement
        cancelled = api.post(f"/api/bot/missions/{mission_id}/diagnostic/cancel", json={"outcome": "cancel"}, headers=tg(CLIENT))
        assert cancelled.status_code == 200, cancelled.text
    with backend.database.SessionLocal() as db:
        assert wallet(db, CLIENT) == Decimal("10.00")
        assert ledger.balance(db, ledger.WALLET, provider_account, "USD") == Decimal("0.00")
        settlement = ledger.diagnostic_settlement(db, mission_id)
        assert (settlement.kind, settlement.details["reason"]) == ("diag_refund", "client_cancelled")
        assert notice(db, f"diagnostic_settled:{mission_id}", account_of(db, CLIENT)).message_key == "diagnostic_refunded_client"
        books_are_right(db)


def test_nothing_done_in_24_hours_refunds_the_client(api, backend, catalogue):
    mission_id, _, _ = booked_paid(api, backend, mode="a_distance")
    with backend.database.SessionLocal() as db:
        deadline = db.get(MissionDiagnostic, mission_id).deadline_at
    tasks = importlib.import_module("backend.app.tasks")
    assert tasks.close_diagnostic_deadlines(deadline)["diagnostics_lapsed"] == 1
    assert tasks.close_diagnostic_deadlines(deadline + timedelta(hours=1))["diagnostics_lapsed"] == 0
    with backend.database.SessionLocal() as db:
        assert wallet(db, CLIENT) == Decimal("10.00")
        assert ledger.diagnostic_settlement(db, mission_id).details["reason"] == "lapsed"
        books_are_right(db)
    # Trop tard : le diagnostic écrit n'est plus reçu, rien n'est versé.
    assert quote(api, mission_id, 11, findings=FINDINGS).status_code != 200


def test_maintenance_never_refunds_during_the_pause(api, backend, catalogue):
    from backend.app import interrupteurs

    mission_id, _, _ = booked_paid(api, backend)
    with backend.database.SessionLocal() as db:
        deadline = db.get(MissionDiagnostic, mission_id).deadline_at
        interrupteurs.switch(db, interrupteurs.SERVICE, open=False, reason="mise à jour", source="cli")
    tasks = importlib.import_module("backend.app.tasks")
    assert tasks.close_diagnostic_deadlines(deadline + timedelta(days=2))["diagnostics_lapsed"] == 0
    with backend.database.SessionLocal() as db:
        assert ledger.diagnostic_settlement(db, mission_id) is None
        assert escrow(db, mission_id) == Decimal("8.00")


# --- « Ce n'est pas lui » : l'équipe tranche --------------------------------------------------


def test_wrong_person_holds_the_money_until_the_team_decides(api, backend, catalogue):
    mission_id, _, provider_account = booked_paid(api, backend)
    with backend.database.SessionLocal() as db:
        client_account = account_of(db, CLIENT)
        presence.declare_arrival(db, mission_id, provider_account)
        result = presence.report_wrong_person(db, mission_id, client_account)
        assert result.mission.status == "cancelled"
        assert db.get(BotMission, mission_id).dispute_opened_at is None
        assert diagnostic.is_held(db, mission_id)
        assert escrow(db, mission_id) == Decimal("8.00")
        admin_account = account_of(db, ADMIN)
        assert [m.mission_id for m in equipe.held_diagnostics(db, 50)] == [mission_id]
        assert equipe.summary(db)["held_diagnostics"] == 1
        view = equipe.describe(db, equipe.DIAGNOSTIC_HELD_DECIDE, str(mission_id), {"decision": "refund"}, admin_account)
        assert (view["diagnostic"]["amount"], view["diagnostic"]["currency"]) == ("8.00", "USD")
        # Le délai de 24 heures ne rembourse pas un diagnostic bloqué.
        deadline = db.get(MissionDiagnostic, mission_id).deadline_at
        assert diagnostic.lapse(db, mission_id, deadline + timedelta(hours=1)) is False
        books_are_right(db)

    with backend.database.SessionLocal() as db:
        # Personne ne tranche sa propre affaire, refusé avant le téléphone.
        for party in (client_account, provider_account):
            with pytest.raises(equipe.DecisionRefused) as refused:
                equipe.describe(db, equipe.DIAGNOSTIC_HELD_DECIDE, str(mission_id), {"decision": "release"}, party)
            assert refused.value.code == "admin_is_party"
        with pytest.raises(equipe.DecisionRefused) as refused:
            equipe.execute(db, equipe.DIAGNOSTIC_HELD_DECIDE, str(mission_id), {"decision": "release"}, client_account)
        assert refused.value.code == "admin_is_party"
        db.rollback()
        for _ in range(2):  # rejoué : un seul versement
            equipe.execute(db, equipe.DIAGNOSTIC_HELD_DECIDE, str(mission_id), {"decision": "release"}, admin_account)
        assert ledger.balance(db, ledger.WALLET, provider_account, "USD") == Decimal("8.00")
        settlement = ledger.diagnostic_settlement(db, mission_id)
        assert (settlement.kind, settlement.details["reason"]) == ("diag_payout", "team_release")
        assert notice(db, f"diagnostic_settled:{mission_id}", provider_account).message_key == "diagnostic_paid_provider"
        assert notice(db, f"diagnostic_team:{mission_id}", client_account).message_key == "diagnostic_team_paid_client"
        with pytest.raises(equipe.DecisionRefused) as refused:
            equipe.execute(db, equipe.DIAGNOSTIC_HELD_DECIDE, str(mission_id), {"decision": "refund"}, admin_account)
        assert refused.value.code == "already_settled"
        db.rollback()
        assert not diagnostic.is_held(db, mission_id)
        assert equipe.held_diagnostics(db, 50) == []
        books_are_right(db)


def test_the_team_can_refund_a_held_diagnostic(api, backend, catalogue):
    mission_id, _, provider_account = booked_paid(api, backend)
    with backend.database.SessionLocal() as db:
        presence.report_wrong_person(db, mission_id, account_of(db, CLIENT))
        equipe.execute(db, equipe.DIAGNOSTIC_HELD_DECIDE, str(mission_id), {"decision": "refund"}, account_of(db, ADMIN))
        assert wallet(db, CLIENT) == Decimal("10.00")
        assert ledger.balance(db, ledger.WALLET, provider_account, "USD") == Decimal("0.00")
        assert notice(db, f"diagnostic_team:{mission_id}", provider_account).message_key == "diagnostic_team_refunded_provider"
        books_are_right(db)
        with pytest.raises(equipe.DecisionRefused) as refused:
            equipe.describe(db, equipe.DIAGNOSTIC_HELD_DECIDE, str(mission_id), {"decision": "refund"}, account_of(db, ADMIN))
        assert refused.value.code == "diagnostic_not_held"


def test_a_held_decision_is_checked():
    for params in ({}, {"decision": "split"}, {"decision": None}):
        with pytest.raises(equipe.DecisionRefused):
            equipe.check_params(equipe.DIAGNOSTIC_HELD_DECIDE, params)
    assert equipe.check_params(equipe.DIAGNOSTIC_HELD_DECIDE, {"decision": "refund", "x": 1}) == {"decision": "refund"}


# --- Prix en francs -------------------------------------------------------------------------


def ask_in_francs(api):
    api.put("/api/me/client-profile", json={"first_name": "Client"}, headers=tg(CLIENT))
    body = {"creation_key": "demande-fc", "service": "service_plomberie", "commune": "Gombe", "specialty_code": "fuites",
            "mode": "a_distance", "currency": "CDF"}
    created = api.post("/api/bot/missions", json=body, headers=tg(CLIENT))
    assert created.status_code == 200, created.text
    return created.json()["mission"]["mission_id"]


def set_rate(backend, rate, reason="taux du marché"):
    with backend.database.SessionLocal() as db:
        params = equipe.check_params(equipe.RATE_SET, {"rate": rate, "reason": reason})
        return equipe.execute(db, equipe.RATE_SET, "CDF", params, account_of(db, ADMIN))


def test_without_a_rate_no_price_in_francs(api, backend, catalogue):
    paid_provider(api, 11, fee="5.55")
    mission_id = ask_in_francs(api)
    refused = offer(api, mission_id, 11)
    assert (refused.status_code, code(refused)) == (503, "diagnostic_rate_unavailable")


def test_the_franc_price_is_rounded_up_and_frozen_in_the_offer(api, backend, catalogue):
    paid_provider(api, 11, fee="5.55")
    mission_id = ask_in_francs(api)
    assert set_rate(backend, "2850.00")["changed"] is True
    assert set_rate(backend, "2850.00")["changed"] is False  # même taux : rien de journalisé
    shown = offer(api, mission_id, 11).json()["offer"]
    # 5,55 x 2 850 = 15 817,50 -> 15 900 FC.
    assert (shown["fee"], shown["fee_usd"], shown["rate"], shown["currency"]) == ("15900.00", "5.55", "2850.00", "CDF")
    set_rate(backend, "3000.00")  # un nouveau taux ne change pas l'offre déjà faite
    top_up(backend, CLIENT, "20000", currency="CDF")
    assert pay(api, shown["id"]).status_code == 200
    with backend.database.SessionLocal() as db:
        assert wallet(db, CLIENT, "CDF") == Decimal("4100.00")
        assert escrow(db, mission_id, "CDF") == Decimal("15900.00")
        assert taux.current(db).rate == Decimal("3000.00")
        assert db.query(taux.ExchangeRate).count() == 2
        books_are_right(db)


@pytest.mark.parametrize(
    "params, expected",
    [
        ({"rate": 2850, "reason": "x"}, "rate_invalid"),  # jamais un nombre flottant
        ({"rate": "2850.001", "reason": "x"}, "rate_invalid"),
        ({"rate": "deux mille", "reason": "x"}, "rate_invalid"),
        ({"rate": "28500.00", "reason": "x"}, "rate_out_of_bounds"),
        ({"rate": "285", "reason": "x"}, "rate_out_of_bounds"),
        ({"rate": "2850", "reason": "  "}, "invalid_request"),
        ({"rate": "2850"}, "invalid_request"),
    ],
)
def test_a_rate_is_checked_before_the_phone(params, expected):
    with pytest.raises(equipe.DecisionRefused) as refused:
        equipe.check_params(equipe.RATE_SET, params)
    assert refused.value.code == expected


def test_francs_round_up_to_the_hundred():
    assert taux.in_francs(Decimal("5.00"), Decimal("2800.00")) == Decimal("14000.00")
    assert taux.in_francs(Decimal("5.01"), Decimal("2800.00")) == Decimal("14100.00")
    assert taux.in_francs(Decimal("7.50"), Decimal("2833.33")) == Decimal("21300.00")


# --- Mobile Money ----------------------------------------------------------------------------


def test_mobile_money_books_the_diagnostic_when_the_money_arrives(api, backend, catalogue, gateway):
    provider_account = paid_provider(api, 11)
    mission_id = ask(api, "fuites")
    offer_id = offer(api, mission_id, 11).json()["offer"]["id"]
    gateway.collection = "pending"
    opened = pay_mobile(api, offer_id)
    assert opened.status_code == 200, opened.text
    assert opened.json()["intent"]["purpose"] == "diagnostic"
    with backend.database.SessionLocal() as db:
        row = db.query(PaymentIntent).one()
        assert (row.purpose, row.offer_id, str(row.amount), row.currency) == ("diagnostic", offer_id, "8.00", "USD")
        assert db.get(DiagnosticOffer, offer_id).status == "pending"  # pas encore choisie
        intent_id = row.id
    # Un second clic rend la même intention.
    assert pay_mobile(api, offer_id).status_code == 200
    gateway.collection = "succeeded"
    with backend.database.SessionLocal() as db:
        mobile_money.refresh_intent(db, intent_id)
    with backend.database.SessionLocal() as db:
        assert db.get(PaymentIntent, intent_id).status == "succeeded"
        assert db.get(DiagnosticOffer, offer_id).status == "accepted"
        assert db.get(BotMission, mission_id).status == "diagnostic_booked"
        assert ledger.diagnostic_funding(db, mission_id).kind == "diag_fund_mobile_money"
        assert escrow(db, mission_id) == Decimal("8.00")
        told = notice(db, f"payment_confirmed:{intent_id}", account_of(db, CLIENT))
        assert told.message_key == "payment_mobile_confirmed_diagnostic_client"
        books_are_right(db)
        mobile_money.refresh_intent(db, intent_id)  # rejoué : rien de plus
        assert escrow(db, mission_id) == Decimal("8.00")
        assert ledger.diagnostic_funding(db, mission_id).details["provider_account_id"] == provider_account
        reference = ledger.diagnostic_funding(db, mission_id).reference
    # Le canal relit l'argent du diagnostic (pas celui du devis) pour l'écran.
    relu = api.post(f"/api/bot/payment-intents/{intent_id}/refresh", headers=tg(CLIENT)).json()
    assert relu["diagnostic_money"]["funding"]["reference"] == reference
    assert relu["money"]["funding"] is None
    listed = api.get("/api/me/missions?role=client", headers=tg(CLIENT)).json()["missions"]
    assert [m["diagnostic_booked"] for m in listed if m["mission_id"] == mission_id] == [True]


def test_money_arriving_for_an_offer_no_longer_choosable_goes_to_the_wallet(api, backend, catalogue, gateway):
    paid_provider(api, 11)
    paid_provider(api, 12)
    mission_id = ask(api, "fuites")
    first = offer(api, mission_id, 11).json()["offer"]["id"]
    second = offer(api, mission_id, 12).json()["offer"]["id"]
    gateway.collection = "pending"
    assert pay_mobile(api, first).status_code == 200
    # Une seule demande de paiement ouverte par mission.
    busy = pay_mobile(api, second)
    assert (busy.status_code, code(busy)) == (409, "payment_in_progress")
    # Entre-temps, le client choisit l'autre offre depuis son portefeuille.
    top_up(backend, CLIENT, "8.00")
    assert pay(api, second).status_code == 200
    gateway.collection = "succeeded"
    with backend.database.SessionLocal() as db:
        intent_id = db.query(PaymentIntent).one().id
        mobile_money.refresh_intent(db, intent_id)
    with backend.database.SessionLocal() as db:
        intent = db.get(PaymentIntent, intent_id)
        assert intent.status == "overpaid"
        told = notice(db, f"payment_overpaid:{intent_id}", account_of(db, CLIENT))
        assert told.message_key == "payment_overpaid_diagnostic_client"
        assert db.get(DiagnosticOffer, first).status == "rejected"
        # L'argent reçu n'est jamais perdu : il est sur le portefeuille.
        assert wallet(db, CLIENT) == Decimal("8.00")
        assert escrow(db, mission_id) == Decimal("8.00")
        books_are_right(db)


def test_mobile_money_confirmed_after_a_wallet_payment_goes_to_the_wallet(api, backend, catalogue, gateway):
    paid_provider(api, 11)
    mission_id = ask(api, "fuites")
    offer_id = offer(api, mission_id, 11).json()["offer"]["id"]
    gateway.collection = "pending"
    assert pay_mobile(api, offer_id).status_code == 200
    top_up(backend, CLIENT, "8.00")
    assert pay(api, offer_id).status_code == 200  # même offre, payée depuis le portefeuille
    gateway.collection = "succeeded"
    with backend.database.SessionLocal() as db:
        intent_id = db.query(PaymentIntent).one().id
        mobile_money.refresh_intent(db, intent_id)
    with backend.database.SessionLocal() as db:
        assert db.get(PaymentIntent, intent_id).status == "overpaid"
        assert ledger.diagnostic_funding(db, mission_id).kind == "diag_fund_wallet"
        assert wallet(db, CLIENT) == Decimal("8.00")  # rien de perdu, rien payé deux fois
        assert escrow(db, mission_id) == Decimal("8.00")
        books_are_right(db)


def test_a_refused_mobile_payment_books_nothing(api, backend, catalogue, gateway):
    paid_provider(api, 11)
    mission_id = ask(api, "fuites")
    offer_id = offer(api, mission_id, 11).json()["offer"]["id"]
    gateway.collection = "failed"
    assert pay_mobile(api, offer_id).status_code == 200
    with backend.database.SessionLocal() as db:
        assert db.query(PaymentIntent).one().status == "failed"
        assert db.get(DiagnosticOffer, offer_id).status == "pending"
        assert ledger.diagnostic_funding(db, mission_id) is None
        books_are_right(db)


def test_whatsapp_pays_once_per_key(api, backend, catalogue, gateway):
    from backend.tests.test_diagnostic import wa_client

    paid_provider(api, 11)
    bsuid = "CD.555555555555"
    registered = api.post("/api/whatsapp/client", headers=wa_client(bsuid) | {"Idempotency-Key": "wa-inscription-1"},
                          json={"display_name": "Awa", "language": "fr"})
    assert registered.status_code in (200, 201), registered.text
    body = {"creation_key": "wa-demande-1", "service": "service_plomberie", "specialty_code": "fuites", "mode": "a_distance"}
    created = api.post("/api/bot/missions", json=body, headers=wa_client(bsuid) | {"Idempotency-Key": "wa-mission-1"})
    assert created.status_code == 200, created.text
    mission_id = created.json()["mission"]["mission_id"]
    offer_id = offer(api, mission_id, 11).json()["offer"]["id"]
    url = f"/api/bot/diagnostic-offers/{offer_id}/pay"
    # Sans clé : refusé, rien n'est écrit.
    assert api.post(url, headers=wa_client(bsuid), json={"method": "wallet"}).status_code != 200
    with backend.database.SessionLocal() as db:
        account = ledger.account_id_for(db, ledger.WHATSAPP, bsuid)
        ledger.record_opening_balance(db, account, "USD", "8.00")
        db.commit()
    headers = wa_client(bsuid) | {"Idempotency-Key": "wa-paiement-diag-1"}
    first = api.post(url, headers=headers, json={"method": "wallet"})
    again = api.post(url, headers=headers, json={"method": "wallet"})
    assert first.status_code == again.status_code == 200, first.text
    assert first.json() == again.json() and again.headers.get("Idempotent-Replayed") == "true"
    assert "provider_telegram_id" not in first.json()["mission"]
    # Même clé, autre corps : refusé.
    other = api.post(url, headers=headers, json={"method": "mobile_money"})
    assert other.status_code in (409, 422)
    with backend.database.SessionLocal() as db:
        assert ledger.balance(db, ledger.WALLET, account, "USD") == Decimal("0.00")
        assert escrow(db, mission_id) == Decimal("8.00")
        books_are_right(db)


def test_the_client_reads_an_offer_before_paying_it(api, backend, catalogue):
    paid_provider(api, 11)
    mission_id = ask(api, "fuites")
    offer_id = offer(api, mission_id, 11).json()["offer"]["id"]
    read = api.get(f"/api/bot/diagnostic-offers/{offer_id}", headers=tg(CLIENT))
    assert read.status_code == 200, read.text
    body = read.json()
    assert (body["offer"]["fee"], body["offer"]["status"], body["mission"]["mission_id"]) == (FEE, "pending", mission_id)
    ask(api, "fuites", client=77)
    stranger = api.get(f"/api/bot/diagnostic-offers/{offer_id}", headers=tg(77))
    missing = api.get(f"/api/bot/diagnostic-offers/{offer_id + 1000}", headers=tg(77))
    assert stranger.status_code == missing.status_code == 404
    assert code(stranger) == code(missing) == "diagnostic_offer_not_found"
    assert api.get(f"/api/bot/diagnostic-offers/{offer_id}", headers=tg(11)).status_code == 404
