"""Diagnostic avant devis dans le bot Telegram (backend/app/diagnostic.py).

Prestataire : son réglage (diagnostic offert, ou payant à un prix en
dollars), et sa réponse à une alerte qui demande un diagnostic (obligatoire,
ou au choix avec un devis direct). Le constat et le devis qui suivent le
diagnostic passent par le parcours du devis (telegram_bot/mission.py).

Client : choisir une proposition de diagnostic (offerte, ou payée par le
portefeuille ou par Mobile Money), l'écarter, et suivre le diagnostic
réservé : l'annuler sur place avant l'arrivée du prestataire, ou ne pas
poursuivre une fois le diagnostic fait.

Le bot n'envoie jamais un prix de diagnostic : le serveur le lit dans le
réglage du prestataire, le fige dans l'offre et refait chaque contrôle. Le
bot ne garde aucune copie : il affiche ce que le serveur répond.
"""

import html
from decimal import Decimal, InvalidOperation

from aiogram import F, Router
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import CallbackQuery, Message
from aiogram.utils.keyboard import InlineKeyboardBuilder

import lignes_devis
from messages import get_message
from telegram_bot import backend_client
from telegram_bot.backend_client import (
    BackendUnavailable,
    MoneyRefused,
    detect_operator,
    fetch_wallets,
    get_language,
    money_failure_text,
    wallet_balance,
)
from telegram_bot.keyboards import button_label, clavier_client, clavier_operateurs, clavier_prestataire
from telegram_bot.payment import _client_phone, _show_mobile_money_status

router = Router()

# Politiques d'une mission (backend/app/diagnostic.py : REQUIRED, OPTIONAL).
REQUIRED = "required"
OPTIONAL = "optional"
OFFERED = "offered"
PAID = "paid"
# Longueur du constat : mêmes bornes que le serveur (MIN_FINDINGS,
# MAX_FINDINGS), qui reste seul juge.
MIN_FINDINGS = 10
MAX_FINDINGS = 2000


class DiagnosticSetting(StatesGroup):
    fee = State()


# --- Textes communs ----------------------------------------------------------


def fee_text(fee, currency: str, offered: bool, lang: str) -> str:
    """« offert », ou le prix figé de l'offre dans sa monnaie."""
    if offered:
        return get_message("diagnostic_fee_offered", lang)
    amount, shown_currency = lignes_devis.amount_text(fee, currency)
    return f"{amount} {shown_currency}"


def choice_text(choice: dict, lang: str) -> str:
    if choice.get("choice") == OFFERED:
        return get_message("diagnostic_setting_offered", lang)
    if choice.get("choice") == PAID:
        return get_message("diagnostic_setting_paid", lang, fee=choice.get("fee_usd"))
    return get_message("diagnostic_setting_none", lang)


def parse_fee_usd(raw: str | None) -> str | None:
    """« 8 », « 7,50 » ou « 7.50 $ » → « 7.50 » (texte décimal au centime).
    None si la saisie n'est pas un prix. Le minimum est vérifié par le
    serveur, qui répond par un refus traduit."""
    text = (raw or "").replace("$", "").replace(" ", "").replace(",", ".").strip()
    if not text or text.count(".") > 1 or not text.replace(".", "").isdigit():
        return None
    try:
        value = Decimal(text)
    except InvalidOperation:
        return None
    if value != value.quantize(Decimal("0.01")):
        return None
    return str(value.quantize(Decimal("0.01")))


# --- Prestataire : réglage offert / payant -----------------------------------


def clavier_reglage(lang: str):
    builder = InlineKeyboardBuilder()
    builder.button(text=get_message("button_diagnostic_set_offered", lang), callback_data="diag_set_offered")
    builder.button(text=get_message("button_diagnostic_set_paid", lang), callback_data="diag_set_paid")
    builder.button(text=button_label("back", lang), callback_data="profil_prestataire")
    builder.adjust(1)
    return builder.as_markup()


def clavier_proposer(mission_id: int, lang: str, direct_quote: bool):
    builder = InlineKeyboardBuilder()
    builder.button(text=get_message("button_diagnostic_offer", lang), callback_data=f"diag_offer_{mission_id}")
    if direct_quote:
        builder.button(text=get_message("button_quote_direct", lang), callback_data=f"quote_direct_{mission_id}")
    builder.button(text=button_label("back", lang), callback_data="profil_prestataire")
    builder.adjust(1)
    return builder.as_markup()


async def _show_settings(target: Message, lang: str, choice: dict, edit: bool) -> None:
    text = get_message(
        "diagnostic_settings_screen", lang, current=choice_text(choice, lang), min_fee=choice.get("min_fee_usd")
    )
    if edit:
        await target.edit_text(text, parse_mode="HTML", reply_markup=clavier_reglage(lang))
    else:
        await target.answer(text, parse_mode="HTML", reply_markup=clavier_reglage(lang))


@router.callback_query(F.data == "prest_diagnostic")
async def reglage_diagnostic(callback: CallbackQuery, state: FSMContext):
    lang = await get_language(callback.from_user)
    try:
        choice = await backend_client.my_diagnostic_choice(callback.from_user.id)
    except (BackendUnavailable, MoneyRefused) as error:
        await callback.answer(money_failure_text(0, error, lang, "service_unavailable"), show_alert=True)
        return
    await state.clear()
    await _show_settings(callback.message, lang, choice, edit=True)
    await callback.answer()


async def _saved(target: Message, state: FSMContext, lang: str, choice: dict) -> None:
    """Réglage enregistré. Venu d'une alerte qui demandait un diagnostic :
    le prestataire peut proposer son diagnostic tout de suite."""
    mission_id = (await state.get_data()).get("diag_pending_mission")
    await state.clear()
    text = get_message("diagnostic_setting_saved", lang, current=choice_text(choice, lang))
    if mission_id is not None:
        markup = clavier_proposer(mission_id, lang, direct_quote=False)
    else:
        markup = clavier_prestataire(lang)
    await target.answer(text, parse_mode="HTML", reply_markup=markup)


@router.callback_query(F.data == "diag_set_offered")
async def reglage_offert(callback: CallbackQuery, state: FSMContext):
    lang = await get_language(callback.from_user)
    try:
        choice = await backend_client.set_my_diagnostic_choice(callback.from_user.id, OFFERED)
    except (BackendUnavailable, MoneyRefused) as error:
        await callback.answer(money_failure_text(0, error, lang, "service_unavailable"), show_alert=True)
        return
    await callback.message.edit_reply_markup(reply_markup=None)
    await _saved(callback.message, state, lang, choice)
    await callback.answer()


@router.callback_query(F.data == "diag_set_paid")
async def reglage_payant(callback: CallbackQuery, state: FSMContext):
    lang = await get_language(callback.from_user)
    try:
        choice = await backend_client.my_diagnostic_choice(callback.from_user.id)
    except (BackendUnavailable, MoneyRefused) as error:
        await callback.answer(money_failure_text(0, error, lang, "service_unavailable"), show_alert=True)
        return
    await state.set_state(DiagnosticSetting.fee)
    await callback.message.edit_text(
        get_message("diagnostic_fee_prompt", lang, min_fee=choice.get("min_fee_usd")), parse_mode="HTML"
    )
    await callback.answer()


@router.message(DiagnosticSetting.fee)
async def reglage_prix_recu(message: Message, state: FSMContext):
    lang = await get_language(message.from_user)
    fee_usd = parse_fee_usd(message.text)
    if fee_usd is None:
        await message.answer(get_message("diagnostic_fee_unreadable", lang))
        return
    try:
        choice = await backend_client.set_my_diagnostic_choice(message.from_user.id, PAID, fee_usd)
    except BackendUnavailable as error:
        await message.answer(money_failure_text(0, error, lang, "service_unavailable"))
        return
    except MoneyRefused as error:
        if error.code in ("diagnostic_fee_below_minimum", "diagnostic_fee_invalid"):
            # Le prestataire retape un prix : l'étape reste ouverte.
            await message.answer(money_failure_text(0, error, lang))
            return
        await state.clear()
        await message.answer(money_failure_text(0, error, lang), reply_markup=clavier_prestataire(lang))
        return
    await _saved(message, state, lang, choice)


# --- Prestataire : alerte qui demande un diagnostic ---------------------------


async def show_alert_choice(callback: CallbackQuery, state: FSMContext, lang: str, mission_id: int, view: dict) -> bool:
    """Réponse à « J'accepte » sur une alerte. Diagnostic obligatoire : seul
    « Proposer le diagnostic ». Au choix : diagnostic ou devis direct. False
    si la mission ne demande pas de diagnostic (le devis commence)."""
    policy = (view.get("diagnostic") or {}).get("policy")
    if policy not in (REQUIRED, OPTIONAL):
        return False
    try:
        choice = await backend_client.my_diagnostic_choice(callback.from_user.id)
    except (BackendUnavailable, MoneyRefused) as error:
        await callback.answer(money_failure_text(mission_id, error, lang, "service_unavailable"), show_alert=True)
        return True
    await state.clear()
    key = "diagnostic_required_prompt" if policy == REQUIRED else "diagnostic_optional_prompt"
    await callback.message.edit_text(
        get_message(key, lang, mission_id=mission_id, current=choice_text(choice, lang)),
        parse_mode="HTML",
        reply_markup=clavier_proposer(mission_id, lang, direct_quote=policy == OPTIONAL),
    )
    await callback.answer()
    return True


@router.callback_query(F.data.startswith("diag_offer_"))
async def proposer_diagnostic(callback: CallbackQuery, state: FSMContext):
    mission_id = int(callback.data.removeprefix("diag_offer_"))
    lang = await get_language(callback.from_user)
    try:
        result = await backend_client.create_diagnostic_offer(mission_id, callback.from_user.id)
    except BackendUnavailable as error:
        await callback.answer(money_failure_text(mission_id, error, lang, "service_unavailable"), show_alert=True)
        return
    except MoneyRefused as error:
        if error.code == "diagnostic_choice_required":
            # Pas encore de réglage : il le choisit, puis propose.
            try:
                choice = await backend_client.my_diagnostic_choice(callback.from_user.id)
            except (BackendUnavailable, MoneyRefused) as read_error:
                await callback.answer(money_failure_text(mission_id, read_error, lang, "service_unavailable"), show_alert=True)
                return
            await state.clear()
            await state.update_data(diag_pending_mission=mission_id)
            await callback.message.answer(get_message("diagnostic_choice_needed", lang, mission_id=mission_id), parse_mode="HTML")
            await _show_settings(callback.message, lang, choice, edit=False)
            await callback.answer()
            return
        await callback.answer(money_failure_text(mission_id, error, lang), show_alert=True)
        return
    offer = result["offer"]
    await callback.message.edit_reply_markup(reply_markup=None)
    await callback.message.answer(
        get_message(
            "diagnostic_offer_sent", lang,
            mission_id=mission_id, fee=fee_text(offer["fee"], offer["currency"], offer["offered"], lang),
        ),
        parse_mode="HTML",
        reply_markup=clavier_prestataire(lang),
    )
    await callback.answer()


# --- Client : choisir, payer ou écarter une proposition ----------------------


def _booked_provider_name(view: dict) -> str:
    """Nom du prestataire retenu, lu dans les offres de la réponse."""
    diagnostic = view.get("diagnostic") or {}
    booking = diagnostic.get("booking") or {}
    for offer in diagnostic.get("offers") or []:
        if offer.get("id") == booking.get("offer_id"):
            return (offer.get("provider") or {}).get("name") or "—"
    return "—"


def clavier_paiement_diagnostic(offer_id: int, lang: str):
    builder = InlineKeyboardBuilder()
    builder.button(text=get_message("button_diagnostic_pay_wallet", lang), callback_data=f"diag_paywallet_{offer_id}")
    builder.button(text=get_message("button_diagnostic_pay_mobile", lang), callback_data=f"diag_paymm_{offer_id}")
    builder.button(text=button_label("back", lang), callback_data="profil_client")
    builder.adjust(1)
    return builder.as_markup()


def clavier_suivi(mission_id: int, lang: str):
    builder = InlineKeyboardBuilder()
    builder.button(text=get_message("button_my_diagnostic", lang, mission_id=mission_id), callback_data=f"diag_view_{mission_id}")
    builder.button(text=button_label("back", lang), callback_data="profil_client")
    builder.adjust(1)
    return builder.as_markup()


async def _show_chosen(callback: CallbackQuery, view: dict, lang: str) -> None:
    mission_id = view["mission"]["mission_id"]
    booking = (view.get("diagnostic") or {}).get("booking") or {}
    if view["mission"]["status"] != "diagnostic_booked":
        # Ancien bouton, choix déjà fait : l'argent a pu bouger depuis.
        await callback.message.edit_text(
            get_message("mission_moved_on_client", lang, mission_id=mission_id), parse_mode="HTML", reply_markup=clavier_suivi(mission_id, lang)
        )
        return
    key = "diagnostic_chosen_client" if booking.get("offered", True) else "diagnostic_chosen_paid_client"
    await callback.message.edit_text(
        get_message(
            key, lang,
            mission_id=mission_id,
            prestataire=html.escape(_booked_provider_name(view)),
            fee=fee_text(booking.get("fee"), booking.get("currency"), booking.get("offered", True), lang),
        ),
        parse_mode="HTML",
        reply_markup=clavier_suivi(mission_id, lang),
    )


@router.callback_query(F.data.startswith("diagnostic_accept_"))
async def client_choisit_diagnostic(callback: CallbackQuery):
    """Offert : choisi tout de suite. Payant : écran de paiement, le choix
    n'est fait qu'avec l'argent (portefeuille, ou Mobile Money confirmé)."""
    offer_id = int(callback.data.removeprefix("diagnostic_accept_"))
    lang = await get_language(callback.from_user)
    try:
        read = await backend_client.get_diagnostic_offer(offer_id, callback.from_user.id)
    except (BackendUnavailable, MoneyRefused) as error:
        await callback.answer(money_failure_text(0, error, lang), show_alert=True)
        return
    offer = read["offer"]
    if not offer["open"]:
        code = "diagnostic_offer_expired" if offer["status"] == "expired" else "diagnostic_offer_not_open"
        await callback.answer(get_message(f"money_error_{code}", lang), show_alert=True)
        return
    if offer["offered"]:
        try:
            result = await backend_client.accept_diagnostic_offer(offer_id, callback.from_user.id)
        except (BackendUnavailable, MoneyRefused) as error:
            await callback.answer(money_failure_text(offer["mission_id"], error, lang), show_alert=True)
            return
        await _show_chosen(callback, result, lang)
        await callback.answer()
        return
    balance = wallet_balance(await fetch_wallets(callback.from_user.id), offer["currency"])
    if balance is None:
        wallet_line = get_message("diagnostic_wallet_unknown", lang)
    else:
        amount, shown_currency = lignes_devis.amount_text(balance, offer["currency"])
        wallet_line = get_message("diagnostic_wallet_line", lang, balance=amount, currency=shown_currency)
    await callback.message.edit_text(
        get_message(
            "diagnostic_pay_screen", lang,
            mission_id=offer["mission_id"],
            prestataire=html.escape((offer.get("provider") or {}).get("name") or "—"),
            fee=fee_text(offer["fee"], offer["currency"], False, lang),
            wallet_line=wallet_line,
        ),
        parse_mode="HTML",
        reply_markup=clavier_paiement_diagnostic(offer_id, lang),
    )
    await callback.answer()


@router.callback_query(F.data.startswith("diag_paywallet_"))
async def client_paie_diagnostic_portefeuille(callback: CallbackQuery):
    offer_id = int(callback.data.removeprefix("diag_paywallet_"))
    lang = await get_language(callback.from_user)
    try:
        result = await backend_client.pay_diagnostic_offer(offer_id, callback.from_user.id)
    except (BackendUnavailable, MoneyRefused) as error:
        await callback.answer(money_failure_text(0, error, lang), show_alert=True)
        return
    await _show_chosen(callback, result, lang)
    await callback.answer()


async def _payable_offer(callback: CallbackQuery, offer_id: int, lang: str) -> dict | None:
    """Offre payante encore ouverte de ce client, ou None (l'alerte est
    faite). Le serveur refait tout au paiement."""
    try:
        offer = (await backend_client.get_diagnostic_offer(offer_id, callback.from_user.id))["offer"]
    except (BackendUnavailable, MoneyRefused) as error:
        await callback.answer(money_failure_text(0, error, lang), show_alert=True)
        return None
    if offer["offered"]:
        await callback.answer(get_message("money_error_diagnostic_offered", lang), show_alert=True)
        return None
    if not offer["open"]:
        code = "diagnostic_offer_expired" if offer["status"] == "expired" else "diagnostic_offer_not_open"
        await callback.answer(get_message(f"money_error_{code}", lang), show_alert=True)
        return None
    return offer


@router.callback_query(F.data.startswith("diag_paymm_"))
async def client_paie_diagnostic_mobile(callback: CallbackQuery):
    """Choix de l'opérateur ; le numéro est celui du profil du client."""
    offer_id = int(callback.data.removeprefix("diag_paymm_"))
    lang = await get_language(callback.from_user)
    offer = await _payable_offer(callback, offer_id, lang)
    if offer is None:
        return
    phone = await _client_phone(callback, lang)
    if phone is None:
        return
    await callback.message.edit_text(
        get_message("choose_operator", lang, total=float(offer["fee"]), currency=offer["currency"], phone=phone),
        parse_mode="HTML",
        reply_markup=clavier_operateurs(f"diag_op_{offer_id}", detect_operator(phone), lang),
    )
    await callback.answer()


@router.callback_query(F.data.startswith("diag_op_"))
async def client_paie_diagnostic_operateur(callback: CallbackQuery):
    """Ouvre le paiement Mobile Money : l'offre n'est choisie que quand
    l'agrégateur confirme l'argent (le serveur le fait et prévient)."""
    offer_part, _, operator = callback.data.removeprefix("diag_op_").rpartition("_")
    lang = await get_language(callback.from_user)
    offer = await _payable_offer(callback, int(offer_part), lang)
    if offer is None:
        return
    phone = await _client_phone(callback, lang)
    if phone is None:
        return
    try:
        result = await backend_client.create_diagnostic_payment_intent(offer["id"], phone, operator, callback.from_user.id)
    except (BackendUnavailable, MoneyRefused) as error:
        await callback.answer(money_failure_text(offer["mission_id"], error, lang), show_alert=True)
        return
    await _show_mobile_money_status(callback, result, lang)


@router.callback_query(F.data.startswith("diagnostic_reject_"))
async def client_ecarte_diagnostic(callback: CallbackQuery):
    offer_id = int(callback.data.removeprefix("diagnostic_reject_"))
    lang = await get_language(callback.from_user)
    try:
        await backend_client.reject_diagnostic_offer(offer_id, callback.from_user.id)
    except (BackendUnavailable, MoneyRefused) as error:
        await callback.answer(money_failure_text(0, error, lang, "service_unavailable"), show_alert=True)
        return
    await callback.message.edit_reply_markup(reply_markup=None)
    await callback.answer(get_message("toast_diagnostic_rejected", lang))


# --- Client : suivre, annuler ou ne pas poursuivre ---------------------------


def _state_text(booking: dict, lang: str) -> str:
    if booking.get("ended_at"):
        return get_message("diagnostic_state_ended", lang)
    if booking.get("done"):
        return get_message("diagnostic_state_done", lang)
    return get_message("diagnostic_state_waiting", lang)


def clavier_diagnostic_client(mission_id: int, booking: dict, lang: str):
    builder = InlineKeyboardBuilder()
    if booking.get("client_can_cancel"):
        key = "button_diagnostic_stop" if booking.get("done") else "button_diagnostic_cancel"
        builder.button(text=get_message(key, lang), callback_data=f"diag_end_{mission_id}")
    builder.button(text=button_label("back", lang), callback_data="client_missions")
    builder.adjust(1)
    return builder.as_markup()


async def _client_booking(callback: CallbackQuery, mission_id: int, lang: str) -> dict | None:
    """Réservation du diagnostic de cette mission, vue par son client, ou
    None (l'alerte est faite)."""
    try:
        view = await backend_client.get_mission(mission_id, callback.from_user.id)
    except (BackendUnavailable, MoneyRefused) as error:
        await callback.answer(money_failure_text(mission_id, error, lang, "service_unavailable"), show_alert=True)
        return None
    booking = (view.get("diagnostic") or {}).get("booking")
    if view.get("viewer_role") != "client" or not booking:
        await callback.answer(get_message("money_error_diagnostic_not_booked", lang), show_alert=True)
        return None
    return {"view": view, "booking": booking}


@router.callback_query(F.data.startswith("diag_view_"))
async def client_voit_diagnostic(callback: CallbackQuery):
    mission_id = int(callback.data.removeprefix("diag_view_"))
    lang = await get_language(callback.from_user)
    found = await _client_booking(callback, mission_id, lang)
    if found is None:
        return
    booking = found["booking"]
    findings = booking.get("findings")
    await callback.message.edit_text(
        get_message(
            "diagnostic_client_screen", lang,
            mission_id=mission_id,
            prestataire=html.escape(_booked_provider_name(found["view"])),
            fee=fee_text(booking.get("fee"), booking.get("currency"), booking.get("offered", True), lang),
            state=_state_text(booking, lang),
            findings=get_message("diagnostic_findings_block", lang, findings=html.escape(findings)) if findings else "",
        ),
        parse_mode="HTML",
        reply_markup=clavier_diagnostic_client(mission_id, booking, lang),
    )
    await callback.answer()


@router.callback_query(F.data.startswith("diag_end_"))
async def client_demande_arret(callback: CallbackQuery):
    mission_id = int(callback.data.removeprefix("diag_end_"))
    await _ask_end(callback, mission_id, await get_language(callback.from_user))


async def _ask_end(callback: CallbackQuery, mission_id: int, lang: str, alert: str | None = None) -> None:
    """Confirmation avant d'annuler (avant l'arrivée) ou de ne pas
    poursuivre (diagnostic fait) : la demande est close. Le bouton porte ce
    qui est confirmé, le serveur refuse si la demande a changé depuis."""
    found = await _client_booking(callback, mission_id, lang)
    if found is None:
        return
    booking = found["booking"]
    if not booking.get("client_can_cancel"):
        await callback.answer(get_message("money_error_diagnostic_not_cancellable", lang), show_alert=True)
        return
    outcome = "stop" if booking.get("done") else "cancel"
    if outcome == "stop":
        key = "diagnostic_stop_confirm"
    else:
        key = "diagnostic_cancel_confirm" if booking.get("offered", True) else "diagnostic_cancel_paid_confirm"
    builder = InlineKeyboardBuilder()
    builder.button(text=get_message("button_diagnostic_end_confirm", lang), callback_data=f"diag_endok_{outcome}_{mission_id}")
    builder.button(text=button_label("back", lang), callback_data=f"diag_view_{mission_id}")
    builder.adjust(1)
    await callback.message.edit_text(
        get_message(key, lang, mission_id=mission_id), parse_mode="HTML", reply_markup=builder.as_markup()
    )
    await callback.answer(alert, show_alert=alert is not None)


@router.callback_query(F.data.startswith(("diag_endok_cancel_", "diag_endok_stop_")))
async def client_confirme_arret(callback: CallbackQuery):
    outcome, _, mission_part = callback.data.removeprefix("diag_endok_").partition("_")
    mission_id = int(mission_part)
    lang = await get_language(callback.from_user)
    try:
        result = await backend_client.cancel_diagnostic(mission_id, callback.from_user.id, outcome)
    except (BackendUnavailable, MoneyRefused) as error:
        if isinstance(error, MoneyRefused) and error.code == "diagnostic_state_changed":
            await _ask_end(callback, mission_id, lang, get_message("money_error_diagnostic_state_changed", lang))
            return
        await callback.answer(money_failure_text(mission_id, error, lang, "service_unavailable"), show_alert=True)
        return
    booking = (result.get("diagnostic") or {}).get("booking") or {}
    if booking.get("end_reason") == "client_stopped":
        key = "diagnostic_stopped_client"
    else:
        key = "diagnostic_cancelled_client" if booking.get("offered", True) else "diagnostic_cancelled_paid_client"
    await callback.message.edit_text(
        get_message(key, lang, mission_id=mission_id), parse_mode="HTML", reply_markup=clavier_client(lang)
    )
    await callback.answer()
