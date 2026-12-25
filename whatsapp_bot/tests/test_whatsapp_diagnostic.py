"""Diagnostic avant devis depuis WhatsApp : voir les propositions, choisir,
payer, écarter, annuler ou ne pas poursuivre.

Banc d'essai : whatsapp_bot/tests/conftest.py (vrai backend, faux Meta, vrai
Redis). Chaque test qui touche à l'argent vérifie le portefeuille et le
nombre de paiements enregistrés.
"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from decimal import Decimal

import pytest
from sqlalchemy import select

from backend.tests.test_mobile_money import FakeGateway
from messages import get_message
from whatsapp_bot import devis, diagnostic, meta, paiement, suivi
from whatsapp_bot.fake_meta import DEFAULT_BSUID
from whatsapp_bot.tests.conftest import TELEGRAM_KEY, WHATSAPP_KEY, publish_terms, run
from whatsapp_bot.tests.test_whatsapp_specialites import _choices, _publish, _specialist

pytestmark = pytest.mark.conditions_reelles

FINDINGS = "Joint du siphon usé : à remplacer, avec un nouveau collier."
OTHER_BSUID = "CD.2000000000000000002"


@pytest.fixture
def gateway(backend_main, monkeypatch):
    from backend.app import mobile_money

    fake = FakeGateway()
    fake.fee = Decimal("0.20")
    monkeypatch.setattr(mobile_money, "get_gateway", lambda: fake)
    return fake


@pytest.fixture
def plumbing(bench):
    _publish(bench.main, "fuites", ["sur_place", "a_distance"])
    for telegram_id in (7, 8):
        _specialist(bench.main, telegram_id, [("fuites", ["sur_place", "a_distance"], ["house"])])
    return bench


def _api(main, method, path, telegram_id=7, **kwargs):
    from fastapi.testclient import TestClient

    headers = {"X-API-Key": TELEGRAM_KEY, "X-Actor-Channel": "telegram", "X-Actor-Id": str(telegram_id)}
    with TestClient(main.app) as api:
        response = api.request(method, path, headers=headers, **kwargs)
    assert response.status_code == 200, response.text
    return response.json()


def _ask(main, mode="sur_place") -> int:
    """Demande du client WhatsApp, comme l'envoie demande.py."""
    from fastapi.testclient import TestClient

    body = {"creation_key": "demande-diagnostic", "service": "service_plomberie", "commune": "Gombe", "specialty_code": "fuites", "mode": mode}
    if mode == "sur_place":
        body |= {"place_type": "house", "destination": {"latitude": -4.3076, "longitude": 15.3125, "landmark": "Portail bleu"}}
    headers = {"X-API-Key": WHATSAPP_KEY, "X-Actor-Channel": "whatsapp", "X-Actor-Id": DEFAULT_BSUID, "Idempotency-Key": "wamid.demande"}
    with TestClient(main.app) as api:
        response = api.post("/api/bot/missions", json=body, headers=headers)
    assert response.status_code == 200, response.text
    return response.json()["mission"]["mission_id"]


def _offer(main, mission_id, telegram_id=7, fee=None) -> int:
    choice = {"choice": "offered"} if fee is None else {"choice": "paid", "fee_usd": fee}
    _api(main, "PUT", "/api/me/provider-profile/diagnostic", telegram_id, json=choice)
    return _api(main, "POST", f"/api/bot/missions/{mission_id}/diagnostic-offers", telegram_id)["offer"]["id"]


def _quote(main, mission_id, telegram_id=7, findings=FINDINGS):
    body = {
        "mission_id": mission_id, "lines": [{"description": "Réparation", "unit_price": 40}], "currency": "USD",
        "delay_hours": 4, "findings": findings,
    }  # fmt: skip
    return _api(main, "POST", "/api/bot/quotes", telegram_id, json=body)["quote"]["id"]


def _mission(main, mission_id):
    from backend.app.models import BotMission

    with main.database.SessionLocal() as db:
        return db.get(BotMission, mission_id)


def _client_wallet(main, mission_id) -> Decimal:
    from backend.app import ledger

    with main.database.SessionLocal() as db:
        return ledger.balance(db, ledger.WALLET, _mission(main, mission_id).client_account_id, "USD")


def _credit(main, mission_id, amount):
    from backend.app import ledger

    with main.database.SessionLocal() as db:
        ledger.record_opening_balance(db, _mission(main, mission_id).client_account_id, "USD", amount)
        db.commit()


def _operations(main) -> list[str]:
    """Opérations d'argent de diagnostic, dans l'ordre."""
    from backend.app.ledger import MoneyOperation

    with main.database.SessionLocal() as db:
        rows = db.execute(select(MoneyOperation).order_by(MoneyOperation.id)).scalars()
        return [row.kind for row in rows if row.kind.startswith("diag_")]


def _arrive(main, mission_id, telegram_id=7):
    _api(main, "POST", f"/api/bot/missions/{mission_id}/presence/arrived", telegram_id)


def test_the_client_compares_then_chooses_a_free_diagnostic(plumbing):
    async def scenario():
        async with plumbing:
            await plumbing.register()
            mission_id = _ask(plumbing.main)
            empty = await plumbing.tap(f"mis:{mission_id}")
            assert empty[1].text == get_message("wa_diag_no_offers_yet", "fr")
            free = _offer(plumbing.main, mission_id, 7)
            paid = _offer(plumbing.main, mission_id, 8, fee="8.00")
            shown = await plumbing.tap(f"mis:{mission_id}")
            cards = [message for message in shown if message.kind == "button"]
            assert [_choices([card]) for card in cards] == [
                [f"diagnostic_accept_{number}", f"diagnostic_reject_{number}"] for number in (free, paid)
            ]
            assert "Prestataire 7" in cards[0].text and "offert" in cards[0].text
            assert "Prestataire 8" in cards[1].text and "8.00 USD" in cards[1].text

            chosen = await plumbing.tap(f"diagnostic_accept_{free}")
            assert "Prestataire 7" in chosen[0].text and "NXH-0001" in chosen[0].text
            again = await plumbing.tap(f"diagnostic_accept_{free}")
            assert again[0].text == chosen[0].text
            assert _mission(plumbing.main, mission_id).status == "diagnostic_booked"
            # L'autre proposition est fermée : la demande est remontrée.
            late = await plumbing.tap(f"diagnostic_accept_{paid}")
            assert late[-1].kind == "list" and _operations(plumbing.main) == []
            assert late[0].text == get_message("wa_diag_closed", "fr")
            assert get_message("wa_status_diagnostic_booked", "fr") in late[1].text
            assert f"{diagnostic.END}{mission_id}" in _choices(late)
            assert "code de présence" in late[-2].text

    run(scenario)


def test_the_client_declines_a_proposal(plumbing):
    async def scenario():
        async with plumbing:
            await plumbing.register()
            mission_id = _ask(plumbing.main)
            offer_id = _offer(plumbing.main, mission_id)
            for _ in range(2):
                rejected = await plumbing.tap(f"diagnostic_reject_{offer_id}")
                assert rejected[0].text == get_message("wa_diag_rejected", "fr", reference="NXH-0001")
            shown = await plumbing.tap(f"mis:{mission_id}")
            assert not [message for message in shown if message.kind == "button"]

    run(scenario)


def test_a_paid_diagnostic_is_chosen_by_paying_once_from_the_wallet(plumbing):
    async def scenario():
        async with plumbing:
            await plumbing.register()
            mission_id = _ask(plumbing.main)
            offer_id = _offer(plumbing.main, mission_id, fee="8.00")
            card = (await plumbing.tap(f"diagnostic_accept_{offer_id}"))[0]
            assert "8.00 USD" in card.text
            assert _choices([card]) == [f"diag:mm:{offer_id}", f"mis:{mission_id}"]
            assert _mission(plumbing.main, mission_id).status == "pending"  # rien de réservé sans argent
            poor = await plumbing.tap(f"diag:wallet:{offer_id}")
            assert poor[0].text == get_message("wa_pay_insufficient", "fr")

            _credit(plumbing.main, mission_id, 20)
            card = (await plumbing.tap(f"diagnostic_accept_{offer_id}"))[0]
            assert _choices([card]) == [f"diag:mm:{offer_id}", f"diag:wallet:{offer_id}", f"mis:{mission_id}"]
            # Réponse perdue, puis message rejoué : un seul paiement.
            payload = plumbing.fake.choice_message(f"diag:wallet:{offer_id}")
            plumbing.fake.fail_next("server")
            assert (await plumbing.post(payload)).status_code == 500
            assert (await plumbing.post(payload)).status_code == 200
            assert plumbing.fake.sent[-2].text == get_message("wa_diag_paid", "fr", reference="NXH-0001", fee="8.00 USD")
            again = await plumbing.tap(f"diag:wallet:{offer_id}")
            assert again[0].text == get_message("wa_diag_paid", "fr", reference="NXH-0001", fee="8.00 USD")
            assert _operations(plumbing.main) == ["diag_fund_wallet"]
            assert _client_wallet(plumbing.main, mission_id) == Decimal("12.00")
            wallet = await plumbing.tap("menu:wallet")
            assert get_message("wa_history_diag_fund_wallet", "fr") in wallet[0].text

    run(scenario)


def test_mobile_money_chooses_the_provider_only_when_the_money_arrives(plumbing, gateway):
    gateway.collection = "pending"

    async def scenario():
        async with plumbing:
            await plumbing.register()
            mission_id = _ask(plumbing.main)
            offer_id = _offer(plumbing.main, mission_id, fee="8.00")
            operators = await plumbing.tap(f"diag:mm:{offer_id}")
            assert "8.00 USD" in operators[0].text and "+243810000001" in operators[0].text
            assert _choices(operators) == [f"diag:op:{offer_id}:{name}" for name in ("mpesa", "airtel", "orange")]
            waiting = await plumbing.tap(f"diag:op:{offer_id}:mpesa")
            (check,) = _choices(waiting)
            assert check.startswith(paiement.PAY_CHECK)
            assert _mission(plumbing.main, mission_id).status == "pending"

            from backend.app import mobile_money

            gateway.collection = "succeeded"
            with plumbing.main.database.SessionLocal() as db:
                mobile_money.refresh_intent(db, int(check.removeprefix(paiement.PAY_CHECK)))
            done = await plumbing.tap(check)
            assert done[0].text == get_message("wa_diag_paid", "fr", reference="NXH-0001", fee="8.00 USD")
            assert _operations(plumbing.main) == ["diag_fund_mobile_money"]
            assert _mission(plumbing.main, mission_id).status == "diagnostic_booked"

    run(scenario)


def test_money_arriving_after_another_choice_goes_to_the_wallet(plumbing, gateway):
    gateway.collection = "pending"

    async def scenario():
        async with plumbing:
            await plumbing.register()
            mission_id = _ask(plumbing.main)
            paid = _offer(plumbing.main, mission_id, 7, fee="8.00")
            free = _offer(plumbing.main, mission_id, 8)
            (check,) = _choices(await plumbing.tap(f"diag:op:{paid}:mpesa"))
            await plumbing.tap(f"diagnostic_accept_{free}")

            from backend.app import mobile_money

            gateway.collection = "succeeded"
            with plumbing.main.database.SessionLocal() as db:
                mobile_money.refresh_intent(db, int(check.removeprefix(paiement.PAY_CHECK)))
            told = await plumbing.tap(check)
            assert told[0].text == get_message("wa_diag_pay_overpaid", "fr", reference="NXH-0001", amount="8.00", currency="USD")
            assert _client_wallet(plumbing.main, mission_id) == Decimal("8.00")

    run(scenario)


def test_cancelling_before_the_arrival_refunds_and_after_it_is_refused(plumbing):
    async def scenario():
        async with plumbing:
            await plumbing.register()
            mission_id = _ask(plumbing.main)
            offer_id = _offer(plumbing.main, mission_id, fee="8.00")
            _credit(plumbing.main, mission_id, 20)
            await plumbing.tap(f"diag:wallet:{offer_id}")
            ask = await plumbing.tap(f"diag:end:{mission_id}")
            assert ask[0].text == get_message("wa_diag_cancel_paid_confirm", "fr", reference="NXH-0001")
            assert _choices(ask) == [f"diag:endok:cancel:{mission_id}", f"mis:{mission_id}"]
            assert _operations(plumbing.main) == ["diag_fund_wallet"]  # rien avant la confirmation
            for _ in range(2):
                ended = await plumbing.tap(f"diag:endok:cancel:{mission_id}")
                assert ended[0].text == get_message("wa_diag_cancelled_paid", "fr", reference="NXH-0001")
            assert _operations(plumbing.main) == ["diag_fund_wallet", "diag_refund"]
            assert _client_wallet(plumbing.main, mission_id) == Decimal("20.00")
            assert _mission(plumbing.main, mission_id).status == "cancelled"

    run(scenario)


def test_no_cancellation_once_the_provider_has_arrived(plumbing):
    async def scenario():
        async with plumbing:
            await plumbing.register()
            mission_id = _ask(plumbing.main)
            await plumbing.tap(f"diagnostic_accept_{_offer(plumbing.main, mission_id)}")
            _arrive(plumbing.main, mission_id)
            for choice in (f"diag:end:{mission_id}", f"diag:endok:cancel:{mission_id}"):
                refused = await plumbing.tap(choice)
                assert refused[0].text == get_message("wa_diag_not_cancellable", "fr")
            assert f"{suivi.PRESENCE_YES}{mission_id}" in _choices(refused)
            assert _mission(plumbing.main, mission_id).status == "diagnostic_booked"

    run(scenario)


def test_from_the_arrival_to_the_paid_quote_on_site(plumbing):
    async def scenario():
        async with plumbing:
            await plumbing.register()
            mission_id = _ask(plumbing.main)
            offer_id = _offer(plumbing.main, mission_id, fee="8.00")
            _credit(plumbing.main, mission_id, 100)
            await plumbing.tap(f"diag:wallet:{offer_id}")
            _arrive(plumbing.main, mission_id)
            started = await plumbing.tap(f"{suivi.PRESENCE_YES}{mission_id}")
            assert started[0].text == get_message("wa_diag_started", "fr", reference="NXH-0001")
            assert _operations(plumbing.main) == ["diag_fund_wallet", "diag_payout"]
            quote_id = _quote(plumbing.main, mission_id)
            shown = await plumbing.tap(f"mis:{mission_id}")
            assert any(FINDINGS in message.text for message in shown)
            assert f"{devis.QUOTE_ACCEPT}{quote_id}" in _choices(shown) and f"diag:end:{mission_id}" in _choices(shown)
            await plumbing.tap(f"{devis.QUOTE_ACCEPT}{quote_id}")
            paid = await plumbing.tap(f"{paiement.PAY_WALLET}{quote_id}")
            # Déjà sur place : le paiement démarre le travail.
            assert "commence le travail" in paid[0].text and "peut venir" not in paid[0].text
            assert _mission(plumbing.main, mission_id).status == "in_progress"
            assert _client_wallet(plumbing.main, mission_id) == Decimal("52.00")  # diagnostic ajouté au devis

    run(scenario)


def test_not_continuing_after_the_findings_keeps_the_provider_paid(plumbing):
    long_findings = "Tuyau percé derrière le mur. " * 60

    async def scenario():
        async with plumbing:
            await plumbing.register()
            mission_id = _ask(plumbing.main, mode="a_distance")
            offer_id = _offer(plumbing.main, mission_id, fee="8.00")
            _credit(plumbing.main, mission_id, 20)
            await plumbing.tap(f"diag:wallet:{offer_id}")
            # À distance, rien à annuler ni à confirmer avant le constat.
            booked = await plumbing.tap(f"mis:{mission_id}")
            assert not [message for message in booked if message.kind == "button"]
            _quote(plumbing.main, mission_id, findings=long_findings)
            shown = await plumbing.tap(f"mis:{mission_id}")
            whole = [message for message in shown if long_findings.strip() in message.text]
            assert len(whole) == 1 and whole[0].kind == "text"  # entier, hors carte
            assert all(len(message.text) <= meta.MAX_INTERACTIVE_BODY for message in shown if message.kind == "button")
            ask = await plumbing.tap(f"diag:end:{mission_id}")
            assert ask[0].text == get_message("wa_diag_stop_confirm", "fr", reference="NXH-0001")
            ended = await plumbing.tap(f"diag:endok:stop:{mission_id}")
            assert ended[0].text == get_message("wa_diag_stopped_paid", "fr", reference="NXH-0001")
            assert _operations(plumbing.main) == ["diag_fund_wallet", "diag_payout"]
            assert _client_wallet(plumbing.main, mission_id) == Decimal("12.00")

    run(scenario)


def test_reporting_the_wrong_person_closes_the_request_and_holds_the_money(plumbing):
    async def scenario():
        async with plumbing:
            await plumbing.register()
            mission_id = _ask(plumbing.main)
            offer_id = _offer(plumbing.main, mission_id, fee="8.00")
            _credit(plumbing.main, mission_id, 20)
            await plumbing.tap(f"diag:wallet:{offer_id}")
            _arrive(plumbing.main, mission_id)
            ask = await plumbing.tap(f"{suivi.PRESENCE_WRONG}{mission_id}")
            assert ask[0].text == get_message("wa_diag_wrong_confirm", "fr", reference="NXH-0001")
            done = await plumbing.tap(f"{suivi.PRESENCE_WRONG_OK}{mission_id}")
            assert done[0].text == get_message("wa_diag_wrong_done", "fr", reference="NXH-0001")
            assert _operations(plumbing.main) == ["diag_fund_wallet"]
            shown = await plumbing.tap(f"mis:{mission_id}")
            assert any(get_message("wa_diag_state_held", "fr") in message.text for message in shown)

    run(scenario)


def test_new_terms_are_accepted_before_choosing(plumbing):
    async def scenario():
        async with plumbing:
            await plumbing.register()
            mission_id = _ask(plumbing.main)
            offer_id = _offer(plumbing.main, mission_id)
            now = datetime.now(timezone.utc).replace(tzinfo=None)
            publish_terms(plumbing.main, "2027-01-01", at=now - timedelta(seconds=1), documents=("cgu",))
            asked = await plumbing.tap(f"diagnostic_accept_{offer_id}")
            assert _choices(asked) == [devis.TERMS_ACCEPT, devis.TERMS_DECLINE]
            shown = await plumbing.tap(devis.TERMS_ACCEPT)
            assert f"diagnostic_accept_{offer_id}" in _choices(shown)
            assert _mission(plumbing.main, mission_id).status == "pending"  # un nouvel appui décide
            await plumbing.tap(f"diagnostic_accept_{offer_id}")
            assert _mission(plumbing.main, mission_id).status == "diagnostic_booked"

    run(scenario)


def test_another_client_or_a_broken_button_learns_and_changes_nothing(plumbing):
    async def scenario():
        async with plumbing:
            await plumbing.register()
            mission_id = _ask(plumbing.main)
            offer_id = _offer(plumbing.main, mission_id, fee="8.00")
            other = {"bsuid": OTHER_BSUID, "phone": "243810000002"}
            await plumbing.register(name="Jean", **other)
            unknown = get_message("wa_diag_unknown", "fr")
            for choice in (
                f"diagnostic_accept_{offer_id}", f"diagnostic_reject_{offer_id}", f"diag:wallet:{offer_id}", f"diag:mm:{offer_id}",
                f"diag:op:{offer_id}:mpesa", f"diag:end:{mission_id}", f"diag:endok:cancel:{mission_id}",
                f"diag:endok:{mission_id}", f"diag:endok:autre:{mission_id}", "diag:wallet:²",
                "diag:wallet:abc", "diag:end:", "diag:op:", "diag:rien", "diagnostic_accept_x",
            ):  # fmt: skip
                assert (await plumbing.tap(choice, **other))[0].text == unknown, choice
            assert _mission(plumbing.main, mission_id).status == "pending"
            assert _operations(plumbing.main) == []

    run(scenario)


def test_old_buttons_never_say_the_money_is_still_held(plumbing, gateway):
    """Après l'annulation remboursée, rappuyer sur « Portefeuille »,
    « Choisir » ou « Vérifier » montre la demande, pas « argent bloqué »."""
    gateway.collection = "succeeded"

    async def scenario():
        async with plumbing:
            await plumbing.register()
            mission_id = _ask(plumbing.main)
            offer_id = _offer(plumbing.main, mission_id, fee="8.00")
            gateway.collection = "pending"
            (check,) = _choices(await plumbing.tap(f"diag:op:{offer_id}:mpesa"))

            from backend.app import mobile_money

            gateway.collection = "succeeded"
            with plumbing.main.database.SessionLocal() as db:
                mobile_money.refresh_intent(db, int(check.removeprefix(paiement.PAY_CHECK)))
            await plumbing.tap(f"diag:endok:cancel:{mission_id}")
            assert _operations(plumbing.main) == ["diag_fund_mobile_money", "diag_refund"]
            old = await plumbing.tap(check)
            assert old[0].text == get_message("wa_diag_already", "fr")
            assert any(get_message("wa_diag_state_refunded", "fr") in message.text for message in old)
            assert not any("bloqué" in message.text for message in old)
            assert _operations(plumbing.main) == ["diag_fund_mobile_money", "diag_refund"]

    run(scenario)


@pytest.mark.parametrize("fee", [None, "8.00"])
def test_choosing_again_after_the_end_shows_the_request(plumbing, fee):
    async def scenario():
        async with plumbing:
            await plumbing.register()
            mission_id = _ask(plumbing.main)
            offer_id = _offer(plumbing.main, mission_id, fee=fee)
            _credit(plumbing.main, mission_id, 20)
            button = f"diagnostic_accept_{offer_id}" if fee is None else f"diag:wallet:{offer_id}"
            await plumbing.tap(button)
            await plumbing.tap(f"diag:endok:cancel:{mission_id}")
            old = await plumbing.tap(button)
            assert old[0].text == get_message("wa_diag_already", "fr")
            assert _client_wallet(plumbing.main, mission_id) == Decimal("20.00")

    run(scenario)


def test_a_cancellation_never_becomes_a_stop_without_refund(plumbing):
    """« Annuler, remboursé » affiché, puis le diagnostic a lieu : l'ancien
    « Oui » n'écrit rien, la nouvelle question est posée."""

    async def scenario():
        async with plumbing:
            await plumbing.register()
            mission_id = _ask(plumbing.main)
            offer_id = _offer(plumbing.main, mission_id, fee="8.00")
            _credit(plumbing.main, mission_id, 20)
            await plumbing.tap(f"diag:wallet:{offer_id}")
            old_yes = _choices(await plumbing.tap(f"diag:end:{mission_id}"))[0]
            _arrive(plumbing.main, mission_id)
            await plumbing.tap(f"{suivi.PRESENCE_YES}{mission_id}")
            asked = await plumbing.tap(old_yes)
            assert asked[0].text == get_message("money_error_diagnostic_state_changed", "fr")
            assert asked[1].text == get_message("wa_diag_stop_confirm", "fr", reference="NXH-0001")
            assert _mission(plumbing.main, mission_id).status == "diagnosing"
            ended = await plumbing.tap(_choices(asked)[0])
            assert ended[0].text == get_message("wa_diag_stopped_paid", "fr", reference="NXH-0001")
            shown = await plumbing.tap(f"mis:{mission_id}")
            assert any(get_message("wa_diag_state_paid_out", "fr") in message.text for message in shown)

    run(scenario)


def test_an_expired_or_overtaken_proposal_is_no_longer_offered(plumbing):
    from backend.app.models import BotMission, DiagnosticOffer

    async def scenario():
        async with plumbing:
            await plumbing.register()
            mission_id = _ask(plumbing.main)
            offer_id = _offer(plumbing.main, mission_id, fee="8.00")
            with plumbing.main.database.SessionLocal() as db:  # échue, pas encore balayée
                db.get(DiagnosticOffer, offer_id).valid_until = datetime(2020, 1, 1)
                db.commit()
            for shown in (await plumbing.tap(f"mis:{mission_id}"), await plumbing.tap(f"diagnostic_accept_{offer_id}")):
                assert f"diagnostic_accept_{offer_id}" not in _choices(shown)
                assert f"diag:mm:{offer_id}" not in _choices(shown)
            with plumbing.main.database.SessionLocal() as db:  # un devis direct a été retenu
                db.get(DiagnosticOffer, offer_id).valid_until = datetime(2100, 1, 1)
                db.get(BotMission, mission_id).status = "confirmed"
                db.commit()
            closed = await plumbing.tap(f"diagnostic_accept_{offer_id}")
            assert closed[0].text == get_message("wa_diag_closed", "fr")
            assert f"diag:mm:{offer_id}" not in _choices(closed)

    run(scenario)


def test_a_payment_in_progress_is_explained(plumbing, gateway):
    gateway.collection = "pending"

    async def scenario():
        async with plumbing:
            await plumbing.register()
            mission_id = _ask(plumbing.main)
            first = _offer(plumbing.main, mission_id, 7, fee="8.00")
            second = _offer(plumbing.main, mission_id, 8, fee="9.00")
            await plumbing.tap(f"diag:op:{first}:mpesa")
            told = await plumbing.tap(f"diag:op:{second}:mpesa")
            assert told[0].text == get_message("money_error_payment_in_progress", "fr")

    run(scenario)


def test_old_quote_payment_and_arrival_buttons_show_the_request(plumbing):
    """Une fois le devis versé au prestataire, « Portefeuille » et « Oui, il
    est là » n'annoncent plus un argent bloqué."""

    async def scenario():
        async with plumbing:
            await plumbing.register()
            mission_id = _ask(plumbing.main)
            _credit(plumbing.main, mission_id, 100)
            await plumbing.tap(f"diagnostic_accept_{_offer(plumbing.main, mission_id)}")
            _arrive(plumbing.main, mission_id)
            await plumbing.tap(f"{suivi.PRESENCE_YES}{mission_id}")
            quote_id = _quote(plumbing.main, mission_id)
            again = await plumbing.tap(f"{suivi.PRESENCE_YES}{mission_id}")
            assert get_message("wa_presence_confirmed", "fr", reference="NXH-0001") not in [message.text for message in again]
            await plumbing.tap(f"{devis.QUOTE_ACCEPT}{quote_id}")
            await plumbing.tap(f"{paiement.PAY_WALLET}{quote_id}")
            _api(plumbing.main, "POST", f"/api/bot/missions/{mission_id}/finish")
            await plumbing.tap(f"{suivi.DONE_OK}{mission_id}")
            assert _mission(plumbing.main, mission_id).status == "completed"
            old = await plumbing.tap(f"{paiement.PAY_WALLET}{quote_id}")
            assert get_message("wa_status_completed", "fr") in old[0].text
            assert not any("bloqué" in message.text for message in old)
            assert _client_wallet(plumbing.main, mission_id) == Decimal("60.00")

    run(scenario)


def test_reporting_again_after_the_team_refunded_shows_the_refund(plumbing):
    from backend.app import diagnostic as rules

    async def scenario():
        async with plumbing:
            await plumbing.register()
            mission_id = _ask(plumbing.main)
            _credit(plumbing.main, mission_id, 20)
            await plumbing.tap(f"diag:wallet:{_offer(plumbing.main, mission_id, fee='8.00')}")
            _arrive(plumbing.main, mission_id)
            await plumbing.tap(f"{suivi.PRESENCE_WRONG_OK}{mission_id}")
            with plumbing.main.database.SessionLocal() as db:
                from backend.app import ledger

                rules._settle(db, ledger.lock_mission(db, mission_id), "refund", "wrong_person")
                db.commit()
            for button in (suivi.PRESENCE_WRONG_OK, suivi.PRESENCE_WRONG):
                old = await plumbing.tap(f"{button}{mission_id}")
                assert any(get_message("wa_diag_state_refunded", "fr") in message.text for message in old)
                assert not any("bloqué" in message.text for message in old)

    run(scenario)
