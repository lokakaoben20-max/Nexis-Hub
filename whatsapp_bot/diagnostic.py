"""Diagnostic avant devis, côté client WhatsApp (backend/app/diagnostic.py).

Le client voit les propositions reçues, choisit un prestataire (diagnostic
offert, ou payé par le portefeuille ou par Mobile Money), écarte une
proposition, puis suit le diagnostic réservé : l'annuler sur place avant
l'arrivée du prestataire, ou ne pas poursuivre une fois le diagnostic fait.

Les boutons d'une proposition portent les mêmes identifiants que ceux de la
notification du backend (`evenements.diagnostic_offer_buttons` :
`diagnostic_accept_<n>`, `diagnostic_reject_<n>`).

Le backend décide de tout : le prix est figé dans l'offre, aucun montant
n'est calculé ni envoyé ici. Chaque écriture porte le wamid du message et
part sans lecture préalable : un message rejoué rend la même réponse, sans
rien payer ni réserver de plus.
"""

from __future__ import annotations

from messages import get_message
from whatsapp_bot import meta
from whatsapp_bot.backend import Refused
from whatsapp_bot.devis import MISSION_ROW, TERMS_REFUSALS, amount_text, reference, trust_line

OFFER_ACCEPT = "diagnostic_accept_"
OFFER_REJECT = "diagnostic_reject_"
PAY_MOBILE = "diag:mm:"
PAY_WALLET = "diag:wallet:"
PAY_OPERATOR = "diag:op:"
END = "diag:end:"
END_OK = "diag:endok:"  # suivi de ce qui est confirmé (cancel, stop) et de la demande
OUTCOMES = ("cancel", "stop")
_OFFER_CHOICES = (OFFER_ACCEPT, OFFER_REJECT, PAY_MOBILE, PAY_WALLET, PAY_OPERATOR)
_PREFIXES = (OFFER_ACCEPT, OFFER_REJECT, "diag:")

BOOKED = "diagnostic_booked"
# États où la réservation intéresse encore le client : avant, pendant et
# juste après le diagnostic, ou demande close.
_SHOWN_STATUSES = (BOOKED, "diagnosing", "quoted", "cancelled")

# L'offre ou la demande a bougé depuis l'envoi du bouton.
CLOSED_REFUSALS = frozenset(
    {
        "diagnostic_offer_expired", "diagnostic_offer_not_open", "diagnostic_offered", "mission_not_open",
        "diagnostic_not_offered_for_mission", "already_paid",
    }
)  # fmt: skip
NOT_YOURS = frozenset({"diagnostic_offer_not_found", "mission_not_found", "not_mission_client", "mission_account_missing"})
END_REFUSALS = frozenset({"diagnostic_not_cancellable", "provider_already_arrived", "diagnostic_not_booked"})


def text(key: str, lang: str, **values) -> str:
    return get_message(key, lang, **values)


def handles(choice: str | None) -> bool:
    return bool(choice) and choice.startswith(_PREFIXES)


def _number(value: str) -> int | None:
    return int(value) if value.isdecimal() else None


def _offer_of(choice: str) -> int | None:
    for prefix in _OFFER_CHOICES:
        if choice.startswith(prefix):
            return _number(choice[len(prefix) :].partition(":")[0])
    return None


def fee_text(item: dict, lang: str) -> str:
    """« offert », ou le prix figé dans sa monnaie."""
    if item.get("offered"):
        return text("diagnostic_fee_offered", lang)
    return " ".join(amount_text(item["fee"], item["currency"]))


def _provider(offer: dict) -> str:
    return (offer.get("provider") or {}).get("name") or "—"


def _booked_provider(view: dict) -> str:
    booking = view.get("booking") or {}
    for offer in view.get("offers") or []:
        if offer.get("id") == booking.get("offer_id"):
            return _provider(offer)
    return "—"


class DiagnosticFlow:
    def __init__(self, conversation) -> None:
        self.conversation = conversation
        self.backend = conversation.backend

    def _menu(self, lang: str, name: str):
        return self.conversation._menu(lang, name)

    # --- Dans « Mes demandes » -----------------------------------------------------

    async def cards(self, bsuid: str, mission: dict, view: dict, lang: str) -> list:
        """Propositions à choisir, ou diagnostic réservé."""
        booking = view.get("booking")
        if not booking:
            return [self._offer_card(offer, lang) for offer in open_offers(view)]
        if mission.get("status") not in _SHOWN_STATUSES:
            return []
        messages = self._booking_messages(mission, view, booking, lang)
        if mission["status"] == BOOKED and booking.get("mode") == "sur_place":
            presence = (await self.backend.presence(bsuid, mission["mission_id"])).get("presence") or {}
            messages += self.conversation.follow._presence_cards(mission["mission_id"], presence, lang)
        return messages

    def _offer_card(self, offer: dict, lang: str) -> meta.Buttons:
        note = "wa_diag_offer_free_note" if offer.get("offered") else "wa_diag_offer_paid_note"
        body = text(
            "wa_diag_offer",
            lang,
            reference=reference(offer["mission_id"]),
            provider=_provider(offer),
            trust=trust_line(offer.get("provider") or {}, lang),
            fee=fee_text(offer, lang),
            note=text(note, lang),
        )
        buttons = (
            (f"{OFFER_ACCEPT}{offer['id']}", text("wa_btn_diag_choose", lang)),
            (f"{OFFER_REJECT}{offer['id']}", text("wa_btn_diag_reject", lang)),
        )
        return meta.Buttons(body=body, buttons=buttons)

    def _booking_messages(self, mission: dict, view: dict, booking: dict, lang: str) -> list:
        settled = (booking.get("money") or {}).get("settlement") or {}
        if booking.get("held"):
            state = "held"
        elif booking.get("ended_at"):
            state = {"diag_refund": "refunded", "diag_payout": "paid_out"}.get(settled.get("kind"), "ended")
        else:
            state = "done" if booking.get("done") else "waiting"
        body = text(
            "wa_diag_booking",
            lang,
            provider=_booked_provider(view),
            fee=fee_text(booking, lang),
            state=text(f"wa_diag_state_{state}", lang),
        )
        if booking.get("findings"):
            body += "\n\n" + text("wa_diag_findings", lang, findings=booking["findings"])
        if not booking.get("client_can_cancel"):
            return [meta.Text(body)]
        done = bool(booking.get("done"))
        button = ((f"{END}{mission['mission_id']}", text("wa_btn_diag_stop" if done else "wa_btn_diag_cancel", lang)),)
        if len(body) <= meta.MAX_INTERACTIVE_BODY:
            return [meta.Buttons(body=body, buttons=button)]
        # Un constat long ne tient pas dans une carte à boutons : il part
        # entier, juste avant ; rien n'est coupé.
        return [meta.Text(body), meta.Buttons(body=text("wa_diag_stop_offer", lang), buttons=button)]

    # --- Appuis ------------------------------------------------------------------------

    async def handle(self, message: meta.Incoming, lang: str, name: str) -> tuple[list, dict]:
        choice = message.choice
        if choice.startswith((END, END_OK)):
            return await self._ending(message, choice, lang, name)
        offer_id = _offer_of(choice)
        if offer_id is None:
            return self._unknown(lang, name)
        try:
            if choice.startswith(OFFER_ACCEPT):
                return await self._choose(message, offer_id, lang, name)
            if choice.startswith(OFFER_REJECT):
                answer = await self.backend.reject_diagnostic_offer(message.bsuid, message.message_id, offer_id)
                rejected = text("wa_diag_rejected", lang, reference=reference(answer["mission"]["mission_id"]))
                return [meta.Text(rejected), self._menu(lang, name)], {}
            if choice.startswith(PAY_WALLET):
                answer = await self.backend.pay_diagnostic_offer(message.bsuid, message.message_id, offer_id)
                return await self._chosen(message, answer, lang, name)
            if choice.startswith(PAY_MOBILE):
                return await self._operators(message, offer_id, lang, name)
            operator = choice[len(PAY_OPERATOR) :].partition(":")[2]
            return await self._pay_mobile(message, offer_id, operator, lang, name)
        except Refused as refusal:
            return await self._refused(message, refusal, offer_id, lang, name)

    async def _choose(self, message, offer_id, lang, name):
        try:
            answer = await self.backend.accept_diagnostic_offer(message.bsuid, message.message_id, offer_id)
        except Refused as refusal:
            if refusal.code != "diagnostic_payment_required":
                raise
            # Payante : le choix n'est fait qu'avec l'argent.
            return [await self._pay_card(message.bsuid, await self._payable(message.bsuid, offer_id), lang)], {}
        return await self._chosen(message, answer, lang, name)

    async def _payable(self, bsuid: str, offer_id: int) -> dict:
        offer = (await self.backend.diagnostic_offer(bsuid, offer_id))["offer"]
        if not offer.get("open"):
            raise Refused("diagnostic_offer_not_open", 409)
        if offer.get("offered"):
            raise Refused("diagnostic_offered", 409)
        return offer

    async def _pay_card(self, bsuid: str, offer: dict, lang: str) -> meta.Buttons:
        """Le portefeuille n'est proposé que s'il suffit (le backend
        revérifie au paiement)."""
        body = text(
            "wa_diag_pay_choose", lang, reference=reference(offer["mission_id"]), provider=_provider(offer), fee=fee_text(offer, lang)
        )
        buttons = [(f"{PAY_MOBILE}{offer['id']}", text("wa_btn_pay_mobile", lang))]
        balance = await self.conversation.payments._wallet(bsuid, offer["currency"])
        if balance is not None and balance >= float(offer["fee"]):
            shown, currency = amount_text(balance, offer["currency"])
            body += "\n\n" + text("wa_pay_wallet_line", lang, balance=shown, currency=currency)
            buttons.append((f"{PAY_WALLET}{offer['id']}", text("wa_btn_pay_wallet", lang)))
        buttons.append((f"{MISSION_ROW}{offer['mission_id']}", text("wa_btn_back", lang)))
        return meta.Buttons(body=body, buttons=tuple(buttons))

    async def _operators(self, message, offer_id, lang, name):
        offer = await self._payable(message.bsuid, offer_id)
        return self.conversation.payments._operator_screen(
            message, offer["fee"], offer["currency"], f"{PAY_OPERATOR}{offer['id']}:", lang, name
        )

    async def _pay_mobile(self, message, offer_id, operator, lang, name):
        payments = self.conversation.payments
        phone = payments._client_phone(message)
        if phone is None:
            return payments._no_phone(lang, name)
        answer = await self.backend.create_diagnostic_payment_intent(
            message.bsuid, message.message_id, offer_id, phone=phone, operator=operator
        )
        return await payments._status(message, answer, lang, name)

    async def _chosen(self, message, answer: dict, lang: str, name: str) -> tuple[list, dict]:
        if answer["mission"]["status"] != BOOKED:
            return await self.already_chosen(message, answer["mission"]["mission_id"], lang, name)
        view = answer.get("diagnostic") or {}
        booking = view.get("booking") or {}
        mission = reference(answer["mission"]["mission_id"])
        if booking.get("offered"):
            chosen = text("wa_diag_chosen", lang, reference=mission, provider=_booked_provider(view))
        else:
            chosen = text("wa_diag_paid", lang, reference=mission, fee=fee_text(booking, lang))
        return [meta.Text(chosen), self._menu(lang, name)], {}

    async def already_chosen(self, message, mission_id: int, lang: str, name: str) -> tuple[list, dict]:
        """Ancien bouton, choix déjà fait : le diagnostic a eu lieu ou a pris
        fin et l'argent a pu bouger. La demande dit où elle en est."""
        intro = [meta.Text(text("wa_diag_already", lang))]
        return await self.conversation.quotes._mission(message, mission_id, lang, name, intro=intro)

    # --- Annuler, ou ne pas poursuivre ---------------------------------------------------

    async def _ending(self, message, choice, lang, name):
        confirmed = choice.startswith(END_OK)
        outcome, _, number = choice[len(END_OK) :].partition(":") if confirmed else (None, "", choice[len(END) :])
        mission_id = _number(number)
        if mission_id is None or (confirmed and outcome not in OUTCOMES):
            return self._unknown(lang, name)
        try:
            if confirmed:
                return await self._end(message, mission_id, outcome, lang, name)
            return await self._ask_end(message, mission_id, lang)
        except Refused as refusal:
            if refusal.code in NOT_YOURS:
                return self._unknown(lang, name)
            if refusal.code in END_REFUSALS:
                intro = [meta.Text(text("wa_diag_not_cancellable", lang))]
                return await self.conversation.quotes._mission(message, mission_id, lang, name, intro=intro)
            return self.conversation._refused(refusal, lang, {}).as_pair()

    async def _ask_end(self, message, mission_id, lang):
        answer = await self.backend.mission_quotes(message.bsuid, mission_id)
        booking = (answer.get("diagnostic") or {}).get("booking") or {}
        if not booking.get("client_can_cancel"):
            raise Refused("diagnostic_not_cancellable", 409)
        outcome = "stop" if booking.get("done") else "cancel"
        if outcome == "stop":
            key = "wa_diag_stop_confirm"
        else:
            key = "wa_diag_cancel_confirm" if booking.get("offered") else "wa_diag_cancel_paid_confirm"
        card = meta.Buttons(
            body=text(key, lang, reference=reference(mission_id)),
            buttons=(
                (f"{END_OK}{outcome}:{mission_id}", text("wa_btn_diag_end_ok", lang)),
                (f"{MISSION_ROW}{mission_id}", text("wa_btn_back", lang)),
            ),
        )
        return [card], {}

    async def _end(self, message, mission_id, outcome, lang, name):
        try:
            answer = await self.backend.cancel_diagnostic(message.bsuid, message.message_id, mission_id, outcome)
        except Refused as refusal:
            if refusal.code != "diagnostic_state_changed":
                raise
            # Le diagnostic a été fait depuis la question : ce n'est plus la
            # même fin (plus de remboursement), elle se confirme à nouveau.
            cards, state = await self._ask_end(message, mission_id, lang)
            return [meta.Text(text("money_error_diagnostic_state_changed", lang)), *cards], state
        booking = (answer.get("diagnostic") or {}).get("booking") or {}
        if booking.get("end_reason") == "client_stopped":
            key = "wa_diag_stopped" if booking.get("offered") else "wa_diag_stopped_paid"
        else:
            key = "wa_diag_cancelled" if booking.get("offered") else "wa_diag_cancelled_paid"
        return [meta.Text(text(key, lang, reference=reference(mission_id))), self._menu(lang, name)], {}

    # --- Refus -------------------------------------------------------------------------------

    async def _refused(self, message, refusal: Refused, offer_id, lang, name):
        if refusal.code in TERMS_REFUSALS:
            # Nouvelles conditions : acceptées d'abord, puis la demande est
            # remontrée avec ses propositions (devis.py).
            return await self.conversation.quotes._show_terms(message, None, lang, offer_id=offer_id)
        if refusal.code in NOT_YOURS:
            return self._unknown(lang, name)
        if refusal.code in CLOSED_REFUSALS:
            try:
                offer = (await self.backend.diagnostic_offer(message.bsuid, offer_id))["offer"]
            except Refused as unread:
                # Écarter ne demande pas les conditions, lire l'offre si.
                if unread.code not in TERMS_REFUSALS:
                    raise
                return await self.conversation.quotes._show_terms(message, None, lang, offer_id=offer_id)
            intro = [meta.Text(text("wa_diag_closed", lang))]
            return await self.conversation.quotes._mission(message, offer["mission_id"], lang, name, intro=intro)
        return self.conversation.payments._refused(refusal, lang, name)

    def _unknown(self, lang, name):
        return [meta.Text(text("wa_diag_unknown", lang)), self._menu(lang, name)], {}


def open_offers(view: dict) -> list[dict]:
    """Celles que le client peut encore choisir, selon le backend."""
    return [offer for offer in view.get("offers") or [] if offer.get("open")]
