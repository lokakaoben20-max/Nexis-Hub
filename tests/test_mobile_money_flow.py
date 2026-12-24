"""Parcours Mobile Money du bot contre le vrai backend (fixture live_backend) :
paiement par intention confirmée par l'agrégateur, retrait validé par l'admin."""

import asyncio
from decimal import Decimal

from backend.app import mobile_money
from backend.app.payment_gateway import PENDING, SUCCEEDED, GatewayResult
from messages import get_message
from telegram_bot import admin, dashboard, payment
from tests.test_dispute_flow import (
    ADMIN_ID,
    CLIENT_ID,
    PROVIDER_ID,
    DummyBot,
    DummyCallback,
    DummyMessage,
    DummyMessageObject,
    DummyState,
    _paid_mission,
)


class SlowGateway(mobile_money.get_gateway().__class__):
    """Agrégateur simulé qui répond « en attente » tant qu'on ne lui dit pas
    que le client a validé sur son téléphone."""

    validated = False

    def collection_status(self, intent):
        if not SlowGateway.validated:
            return GatewayResult(PENDING, f"SLOW-{intent.id}")
        return GatewayResult(SUCCEEDED, f"SLOW-{intent.id}", intent.amount, intent.currency, 0)


def _accepted_quote(live):
    """Mission avec devis accepté dans le backend, pas encore payée (même jeu que _paid_mission)."""
    live.grant_admin(ADMIN_ID)
    live.client(CLIENT_ID, first_name="Cliente", phone="0810000100")
    live.provider(PROVIDER_ID, "Prestataire", phone="+243970000200")
    return live.accepted_quote(CLIENT_ID, PROVIDER_ID, amount=100.0, service="service_plomberie")


def test_mobile_money_asks_the_operator_with_the_detected_one_first(monkeypatch, live_backend):
    _, quote_id = _accepted_quote(live_backend)
    callback = DummyCallback(CLIENT_ID, data=f"qpay_mobile_{quote_id}")

    asyncio.run(payment.paiement_mobile_money(callback))

    assert "+243810000100" in callback.message.edited_text  # 0810… normalisé
    assert callback.message.edited_markup.inline_keyboard[0][0].callback_data == f"qpay_op_{quote_id}_mpesa"


def test_a_payment_waits_for_the_phone_then_the_backend_confirms_and_notifies(monkeypatch, live_backend):
    SlowGateway.validated = False
    monkeypatch.setattr(mobile_money, "get_gateway", lambda: SlowGateway())
    mission_id, quote_id = _accepted_quote(live_backend)
    live_backend.sent.clear()

    callback = DummyCallback(CLIENT_ID, data=f"qpay_op_{quote_id}_mpesa")
    asyncio.run(payment.paiement_mobile_money_operateur(callback))
    assert "téléphone" in callback.message.edited_text
    assert live_backend.mission(mission_id).payment_status is None  # rien de payé

    SlowGateway.validated = True  # le client a tapé son code secret
    intent_id = int(callback.message.edited_markup.inline_keyboard[0][0].callback_data.removeprefix("check_mm_"))
    check = DummyCallback(CLIENT_ID, data=f"check_mm_{intent_id}")
    asyncio.run(payment.verifier_paiement_mobile_money(check))

    assert live_backend.mission(mission_id).payment_status == "paid_escrow"
    assert "SLOW-" in check.message.edited_text
    # Le backend a prévenu client et prestataire ; le bot n'envoie rien en double.
    assert {chat_id for chat_id, _ in live_backend.sent} == {CLIENT_ID, PROVIDER_ID}
    assert check.bot.messages == []


def test_only_the_client_can_check_their_payment(monkeypatch, live_backend):
    SlowGateway.validated = False
    monkeypatch.setattr(mobile_money, "get_gateway", lambda: SlowGateway())
    _, quote_id = _accepted_quote(live_backend)
    callback = DummyCallback(CLIENT_ID, data=f"qpay_op_{quote_id}_mpesa")
    asyncio.run(payment.paiement_mobile_money_operateur(callback))
    intent_id = int(callback.message.edited_markup.inline_keyboard[0][0].callback_data.removeprefix("check_mm_"))

    # Refusé par le backend : pour un autre, ce paiement n'existe pas.
    for intruder_id in (PROVIDER_ID, 555):
        intruder = DummyCallback(intruder_id, data=f"check_mm_{intent_id}")
        asyncio.run(payment.verifier_paiement_mobile_money(intruder))
        assert intruder.answered == get_message("money_error_intent_not_found", "fr")
        assert intruder.message.edited_text is None

    # L'admin (999, nommé par _accepted_quote) peut relire le paiement.
    admin = DummyCallback(999, data=f"check_mm_{intent_id}")
    asyncio.run(payment.verifier_paiement_mobile_money(admin))
    assert admin.answered != get_message("money_error_intent_not_found", "fr")
    assert admin.message.edited_text


def _earned(live_backend):
    """Le prestataire a gagné 90 USD (mission payée, faite, confirmée)."""
    mission_id = _paid_mission(live_backend)
    # Arrivée confirmée par le client : la mission démarre.
    asyncio.run(payment.client_confirme_presence(DummyCallback(CLIENT_ID, data=f"presence_yes_{mission_id}")))
    asyncio.run(payment.prestataire_termine_mission(DummyCallback(PROVIDER_ID, data=f"mission_finish_{mission_id}")))
    asyncio.run(payment.client_confirme_mission_terminee(DummyCallback(CLIENT_ID, data=f"client_confirm_done_{mission_id}"), DummyState()))
    _add_number()


PAYOUT_NUMBER = "+243890000200"


def _add_number(phone_text="0890000200", state=None):
    """Ajout d'un numéro de retrait par le bot : numéro puis opérateur."""
    state = state or DummyState()
    asyncio.run(dashboard.destination_demander_numero(DummyCallback(PROVIDER_ID, data="wd_dest_add"), state))
    asyncio.run(dashboard.destination_numero_recu(DummyMessage(PROVIDER_ID, text=phone_text), state))
    done = DummyCallback(PROVIDER_ID, data="wd_dop_orange")
    asyncio.run(dashboard.destination_operateur_recu(done, state))
    return done, state


def _withdraw(amount_text="50"):
    state = DummyState()
    asyncio.run(dashboard.retrait_choisir_devise(DummyCallback(PROVIDER_ID, data="wallet_withdraw"), state))
    asyncio.run(dashboard.retrait_demander_montant(DummyCallback(PROVIDER_ID, data="wd_cur_USD"), state))
    message = DummyMessage(PROVIDER_ID, text=amount_text)
    asyncio.run(dashboard.retrait_montant_recu(message, state))
    final = DummyCallback(PROVIDER_ID, data="wd_dest_1")
    asyncio.run(dashboard.retrait_destination_choisie(final, state))
    return message, final, state


def test_a_withdrawal_is_reserved_then_sent_after_admin_approval(monkeypatch, live_backend):
    _earned(live_backend)

    message, final, state = _withdraw("50")
    assert state.cleared
    assert "validation" in final.message.edited_text
    assert live_backend.balance(PROVIDER_ID) == 40.0  # 50 réservés

    listing = DummyCallback(ADMIN_ID, data="admin_payouts")
    asyncio.run(admin.admin_payouts(listing))
    payout_line = listing.message.edited_text
    assert payout_line is not None

    live_backend.sent.clear()
    bot = DummyBot()
    asyncio.run(admin.admin_decider_retrait(DummyCallback(ADMIN_ID, data="admin_payout_ok_1", bot=bot)))
    assert live_backend.balance(PROVIDER_ID) == 40.0
    assert bot.messages == [], "le prestataire est prévenu par le backend"
    # Validé (envoi en cours), puis envoyé : un message par état.
    assert [chat_id for chat_id, _ in live_backend.sent] == [PROVIDER_ID, PROVIDER_ID]
    assert "envoyé" in live_backend.sent[-1][1]


def test_a_rejected_withdrawal_gives_the_money_back(monkeypatch, live_backend):
    _earned(live_backend)
    _withdraw("50")
    live_backend.sent.clear()

    bot = DummyBot()
    asyncio.run(admin.admin_decider_retrait(DummyCallback(ADMIN_ID, data="admin_payout_no_1", bot=bot)))

    assert live_backend.balance(PROVIDER_ID) == 90.0
    [(chat_id, text)] = live_backend.sent
    assert chat_id == PROVIDER_ID and "revenu" in text


def test_withdrawal_amount_is_checked_by_the_backend(monkeypatch, live_backend):
    _earned(live_backend)

    _, final, _ = _withdraw("500")
    assert final.message.edited_text == get_message("money_error_insufficient_balance", "fr")
    _, final, _ = _withdraw("2")
    assert final.message.edited_text == get_message("money_error_below_minimum", "fr")
    assert live_backend.balance(PROVIDER_ID) == 90.0


def test_only_the_admin_sees_and_decides_withdrawals(monkeypatch, live_backend):
    _earned(live_backend)
    _withdraw("50")

    callback = DummyCallback(PROVIDER_ID, data="admin_payout_ok_1")
    asyncio.run(admin.admin_decider_retrait(callback))

    assert callback.answered == "Accès admin refusé."
    assert live_backend.balance(PROVIDER_ID) == 40.0


class ReceivedGateway(mobile_money.get_gateway().__class__):
    """Agrégateur simulé qui a encaissé un autre montant que la demande."""

    received = "105.00"

    def collection_status(self, intent):
        return GatewayResult(SUCCEEDED, f"DIFF-{intent.id}", Decimal(ReceivedGateway.received), intent.currency, 0)


class CardsMessage(DummyMessageObject):
    """Garde chaque carte envoyée par l'écran admin, avec ses boutons."""

    def __init__(self):
        super().__init__()
        self.answers = []

    async def answer(self, text, parse_mode=None, reply_markup=None):
        self.answers.append((text, reply_markup))


def _admin_cards():
    listing = DummyCallback(ADMIN_ID, data="admin_mismatches")
    listing.message = CardsMessage()
    asyncio.run(admin.admin_montants_differents(listing))
    return listing.message.answers


def _mismatched_payment(monkeypatch, live_backend, received):
    ReceivedGateway.received = received
    monkeypatch.setattr(mobile_money, "get_gateway", lambda: ReceivedGateway())
    mission_id, quote_id = _accepted_quote(live_backend)
    callback = DummyCallback(CLIENT_ID, data=f"qpay_op_{quote_id}_mpesa")
    asyncio.run(payment.paiement_mobile_money_operateur(callback))
    return mission_id, callback


def test_a_different_amount_tells_the_client_the_money_is_safe_and_alerts_the_admin(monkeypatch, live_backend):
    mission_id, callback = _mismatched_payment(monkeypatch, live_backend, "99.00")

    assert callback.message.edited_text == get_message("payment_mismatch_client", "fr", mission_id=mission_id)
    assert live_backend.mission(mission_id).payment_status is None


def test_the_admin_pays_the_mission_from_a_larger_amount_received(monkeypatch, live_backend):
    mission_id, _ = _mismatched_payment(monkeypatch, live_backend, "105.00")

    card, markup = _admin_cards()[0]
    assert "Demandé : 100.00 USD" in card and "Reçu : 105.00 USD" in card
    buttons = [row[0].callback_data for row in markup.inline_keyboard]
    assert buttons == ["admin_mismatch_pay_1", "admin_mismatch_wallet_1"]

    live_backend.sent.clear()
    decision = DummyCallback(ADMIN_ID, data="admin_mismatch_pay_1")
    asyncio.run(admin.admin_regler_montant_different(decision))

    assert "mission payée" in decision.message.edited_text
    assert live_backend.mission(mission_id).payment_status == "paid_escrow"
    assert live_backend.balance(CLIENT_ID) == 5.0
    assert {chat_id for chat_id, _ in live_backend.sent} == {CLIENT_ID, PROVIDER_ID}

    live_backend.sent.clear()  # double clic : rien de plus, personne n'est re-prévenu
    asyncio.run(admin.admin_regler_montant_different(DummyCallback(ADMIN_ID, data="admin_mismatch_pay_1")))
    assert live_backend.balance(CLIENT_ID) == 5.0
    assert live_backend.sent == []


def test_a_smaller_amount_can_only_go_to_the_client_wallet(monkeypatch, live_backend):
    mission_id, _ = _mismatched_payment(monkeypatch, live_backend, "99.00")

    assert [row[0].callback_data for row in _admin_cards()[0][1].inline_keyboard] == ["admin_mismatch_wallet_1"]

    forced = DummyCallback(ADMIN_ID, data="admin_mismatch_pay_1")
    asyncio.run(admin.admin_regler_montant_different(forced))
    assert forced.answered == admin.MISMATCH_REFUSALS["received_amount_too_low"]

    asyncio.run(admin.admin_regler_montant_different(DummyCallback(ADMIN_ID, data="admin_mismatch_wallet_1")))
    assert live_backend.balance(CLIENT_ID) == 99.0
    assert live_backend.mission(mission_id).payment_status is None


def test_only_the_admin_settles_a_different_amount(monkeypatch, live_backend):
    _mismatched_payment(monkeypatch, live_backend, "105.00")

    for handler, data in ((admin.admin_montants_differents, "admin_mismatches"), (admin.admin_regler_montant_different, "admin_mismatch_pay_1")):
        intruder = DummyCallback(CLIENT_ID, data=data)
        asyncio.run(handler(intruder))
        assert intruder.answered == "Accès admin refusé."

    # Le backend revérifie : un bot qui croirait à tort que c'est un admin ne suffit pas.
    monkeypatch.setattr(admin, "admin_status", lambda telegram_id: asyncio.sleep(0, result=True))
    live_backend.revoke_admin(ADMIN_ID)
    refused = DummyCallback(ADMIN_ID, data="admin_mismatch_pay_1")
    asyncio.run(admin.admin_regler_montant_different(refused))
    assert refused.answered == admin.MISMATCH_REFUSALS["not_admin"]
    assert live_backend.balance(CLIENT_ID) == 0.0
    listing = DummyCallback(ADMIN_ID, data="admin_mismatches")
    asyncio.run(admin.admin_montants_differents(listing))
    assert listing.answered == admin.MISMATCH_REFUSALS["not_admin"]  # téléphones des clients


# --- Interrupteurs d'arrêt (backend/app/interrupteurs.py) ---------------------------

SECOND_ADMIN_ID = 9


def test_an_admin_cuts_withdrawals_from_telegram_and_the_other_admins_are_told(monkeypatch, live_backend):
    _earned(live_backend)
    live_backend.grant_admin(SECOND_ADMIN_ID)
    live_backend.sent.clear()
    bot = DummyBot()

    command = DummyMessage(ADMIN_ID, text="/couper versements fraude suspectée", bot=bot)
    asyncio.run(admin.cmd_couper_rouvrir(command))
    assert command.answers == ["⛔ Versements coupés."]
    assert [(chat_id, "fraude suspectée" in text) for chat_id, text in live_backend.sent] == [(SECOND_ADMIN_ID, True)]

    _, final, _ = _withdraw("50")
    assert final.message.edited_text == get_message("money_error_payouts_paused", "fr")
    assert live_backend.balance(PROVIDER_ID) == 90.0  # rien de bloqué

    status = DummyMessage(ADMIN_ID, text="/interrupteurs")
    asyncio.run(admin.cmd_interrupteurs(status))
    assert "Versements : <b>coupés</b>" in status.answers[0] and "Encaissements : ouverts" in status.answers[0]

    again = DummyMessage(ADMIN_ID, text="/rouvrir versements vérifié avec l'agrégateur")
    asyncio.run(admin.cmd_couper_rouvrir(again))
    assert again.answers == ["🟢 Versements rouverts."]
    _, final, _ = _withdraw("50")
    assert "validation" in final.message.edited_text


def test_a_cut_needs_a_known_flow_a_reason_and_an_admin(monkeypatch, live_backend):
    _earned(live_backend)

    for text in ("/couper versements", "/couper wallets panne", "/couper"):
        message = DummyMessage(ADMIN_ID, text=text)
        asyncio.run(admin.cmd_couper_rouvrir(message))
        assert message.answers == [admin.SWITCH_USAGE]

    intruder = DummyMessage(PROVIDER_ID, text="/couper encaissements je bloque tout")
    asyncio.run(admin.cmd_couper_rouvrir(intruder))
    assert intruder.answers == ["Accès admin refusé."]
    _, final, _ = _withdraw("50")
    assert "validation" in final.message.edited_text  # rien n'a été coupé


def test_an_admin_cannot_approve_a_withdrawal_while_payouts_are_cut(monkeypatch, live_backend):
    _earned(live_backend)
    _withdraw("50")
    asyncio.run(admin.cmd_couper_rouvrir(DummyMessage(ADMIN_ID, text="/couper versements panne agrégateur")))

    callback = DummyCallback(ADMIN_ID, data="admin_payout_ok_1", bot=DummyBot())
    asyncio.run(admin.admin_decider_retrait(callback))

    assert "Versements coupés" in callback.answered
    assert live_backend.balance(PROVIDER_ID) == 40.0  # toujours bloqués, rien n'est parti


def test_an_admin_is_told_their_own_withdrawal_needs_another_admin(monkeypatch, live_backend):
    _earned(live_backend)
    _withdraw("50")
    live_backend.grant_admin(PROVIDER_ID)

    callback = DummyCallback(PROVIDER_ID, data="admin_payout_ok_1", bot=DummyBot())
    asyncio.run(admin.admin_decider_retrait(callback))

    assert "un autre admin doit le valider" in callback.answered
    assert live_backend.balance(PROVIDER_ID) == 40.0  # toujours bloqués, rien n'est parti


def test_a_client_is_told_payments_are_paused_and_nothing_is_charged(monkeypatch, live_backend):
    _, quote_id = _accepted_quote(live_backend)
    asyncio.run(admin.cmd_couper_rouvrir(DummyMessage(ADMIN_ID, text="/couper encaissements agrégateur en panne")))

    callback = DummyCallback(CLIENT_ID, data=f"qpay_op_{quote_id}_mpesa")
    asyncio.run(payment.paiement_mobile_money_operateur(callback))

    assert callback.answered == get_message("money_error_payments_paused", "fr")


def _finished_mission(live_backend):
    mission_id = _paid_mission(live_backend)
    asyncio.run(payment.client_confirme_presence(DummyCallback(CLIENT_ID, data=f"presence_yes_{mission_id}")))
    asyncio.run(payment.prestataire_termine_mission(DummyCallback(PROVIDER_ID, data=f"mission_finish_{mission_id}")))
    asyncio.run(payment.client_confirme_mission_terminee(DummyCallback(CLIENT_ID, data=f"client_confirm_done_{mission_id}"), DummyState()))


def test_the_first_number_is_saved_during_a_withdrawal_which_then_goes_on(monkeypatch, live_backend):
    _finished_mission(live_backend)
    state = DummyState()
    asyncio.run(dashboard.retrait_demander_montant(DummyCallback(PROVIDER_ID, data="wd_cur_USD"), state))
    message = DummyMessage(PROVIDER_ID, text="50")
    asyncio.run(dashboard.retrait_montant_recu(message, state))
    assert message.answers == [get_message("withdraw_no_destination", "fr")]

    live_backend.sent.clear()
    added, state = _add_number(state=state)
    assert get_message("withdraw_choose_destination", "fr", amount="50.00", currency="USD") in added.message.edited_text
    texts = dict(live_backend.sent)
    assert PAYOUT_NUMBER in texts[PROVIDER_ID], "la personne est prévenue de chaque nouveau numéro"
    assert ADMIN_ID not in texts, "aucune vérification par l'équipe"

    final = DummyCallback(PROVIDER_ID, data="wd_dest_1")
    asyncio.run(dashboard.retrait_destination_choisie(final, state))
    assert live_backend.balance(PROVIDER_ID) == 40.0


def test_changing_numbers_is_done_in_the_app_not_in_the_bot(monkeypatch, live_backend):
    _finished_mission(live_backend)
    _add_number()
    second, _ = _add_number("0890000201")
    assert second.message.edited_text == get_message("money_error_destination_change_in_app", "fr")

    screen = DummyCallback(PROVIDER_ID, data="wallet_numbers")
    asyncio.run(dashboard.afficher_mes_numeros(screen, DummyState()))
    assert PAYOUT_NUMBER in screen.message.edited_text
    buttons = [button.callback_data for row in screen.message.edited_markup.inline_keyboard for button in row]
    assert "wd_dest_add" not in buttons, "plus d'ajout dans le bot après le premier numéro"
    assert "wd_rm_1" not in buttons, "retirer un numéro se fait dans l'app"

    message, _, _ = _withdraw("50")
    assert get_message("destinations_change_in_app", "fr").strip() in message.answers[0]
