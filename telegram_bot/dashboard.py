"""Flow missions/wallet (Phase 3, dernier groupe — voir AGENTS.md/V5_MIGRATION_PLAN.md).

Même contrat que `telegram_bot/registration.py`, `telegram_bot/mission.py`,
`telegram_bot/payment.py` et `telegram_bot/admin.py` : Router aiogram dédié,
`callback.bot`/`message.bot` plutôt que l'instance globale `bot`.

Couvre : services du prestataire (affichage, proposition de service
manquant), missions/wallet client et prestataire, historique, aide.

Les missions sont lues dans le backend (`/api/me/missions`), seule mémoire des
missions : backend injoignable, l'écran le dit (aucune copie locale).
"""

import html
from datetime import datetime, timezone

from aiogram import F, Router
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.utils.keyboard import InlineKeyboardBuilder
from aiogram.types import (
    CallbackQuery,
    InputRichBlockDetails,
    InputRichBlockParagraph,
    InputRichBlockTable,
    InputRichMessage,
    Message,
)

from messages import MESSAGES, get_message
from telegram_bot import backend_client, catalogue
from telegram_bot.backend_client import (
    BackendUnavailable,
    MoneyRefused,
    add_payout_destination,
    detect_operator,
    fetch_wallets,
    get_language,
    list_payout_destinations,
    normalize_phone,
    money_failure_text,
    request_payout,
    wallet_balance,
)
from telegram_bot.keyboards import (
    OPERATOR_LABELS,
    SERVICES,
    _rich_cell,
    clavier_client,
    clavier_destinations_retrait,
    clavier_devises_retrait,
    clavier_mes_numeros,
    clavier_numero_profil,
    clavier_operateurs,
    clavier_prestataire,
    clavier_services_actions,
    clavier_wallet,
)

router = Router()


class WithdrawFlow(StatesGroup):
    amount = State()
    destination = State()


class DestinationFlow(StatesGroup):
    phone = State()
    operator = State()


class ProviderServiceRequest(StatesGroup):
    service_name = State()
    description = State()


STATUS_LABELS = {
    "pending": "En attente",
    "diagnostic_booked": "Diagnostic prévu",
    "diagnosing": "Diagnostic en cours",
    "quoted": "Devis reçu",
    "confirmed": "Confirmée",
    "in_progress": "En cours",
    "awaiting_confirmation": "En attente confirmation client",
    "completed": "Terminée",
    "cancelled": "Annulée",
    "disputed": "Litige",
}

PAYMENT_STATUS_LABELS = {
    "unpaid": "Non payé",
    "paid_escrow": "Sécurisé en escrow",
    "released": "Libéré",
    "refunded": "Remboursé",
}


async def fetch_my_missions(telegram_id: int, role: str) -> list[dict] | None:
    """Missions de la personne, lues dans le backend (seule mémoire des
    missions). None si le backend ne répond pas : l'écran le dit, il n'y a
    pas de copie locale à montrer."""
    try:
        return await backend_client.list_my_missions(telegram_id, role)
    except (BackendUnavailable, MoneyRefused):
        return None


def mission_value(mission, key: str, default=None):
    """Champ d'une mission du backend, avec une valeur par défaut."""
    try:
        value = mission[key]
    except (KeyError, IndexError, TypeError):
        return default
    return default if value is None else value


def mission_id(mission) -> int:
    return int(mission_value(mission, "id", mission_value(mission, "mission_id", 0)))


def format_mission_client(mission) -> str:
    service_key = mission_value(mission, "service", "")
    status_key = mission_value(mission, "status", "")
    payment_key = mission_value(mission, "payment_status", "")
    service = SERVICES.get(service_key, service_key)
    status = STATUS_LABELS.get(status_key, status_key)
    payment_status = PAYMENT_STATUS_LABELS.get(payment_key, payment_key)
    provider = mission_value(mission, "provider_name", "Non attribué")
    return (
        f"NXH-{mission_id(mission):04d} | {service}\n"
        f"Commune : {mission_value(mission, 'commune', '')} | Statut : {status}\n"
        f"Paiement : {payment_status} | Prestataire : {provider}"
    )


def format_mission_provider(mission) -> str:
    service_key = mission_value(mission, "service", "")
    status_key = mission_value(mission, "status", "")
    payment_key = mission_value(mission, "payment_status", "")
    service = SERVICES.get(service_key, service_key)
    status = STATUS_LABELS.get(status_key, status_key)
    payment_status = PAYMENT_STATUS_LABELS.get(payment_key, payment_key)
    client = mission_value(mission, "client_name", "Client")
    return (
        f"NXH-{mission_id(mission):04d} | {service}\n"
        f"Client : {client} | Commune : {mission_value(mission, 'commune', '')}\n"
        f"Statut : {status} | Paiement : {payment_status}"
    )


async def _my_profile(callback: CallbackQuery) -> dict | None:
    """Profil de la personne, ou None après lui avoir dit que le service ne
    répond pas."""
    me = await backend_client.my_profile(callback.from_user.id)
    if me is None:
        lang = backend_client.telegram_language(callback.from_user)
        await callback.answer(get_message("service_unavailable", lang), show_alert=True)
    return me


@router.callback_query(F.data == "prest_services")
async def afficher_services_prestataire(callback: CallbackQuery):
    me = await _my_profile(callback)
    if me is None:
        return
    lang = me["language"]
    if me["provider"] is None:
        await callback.answer(get_message("provider_profile_required", lang), show_alert=True)
        return
    try:
        requests = await backend_client.my_service_requests(callback.from_user.id)
    except (BackendUnavailable, MoneyRefused) as error:
        await callback.answer(money_failure_text(0, error, lang, "service_unavailable"), show_alert=True)
        return

    service_labels = [catalogue.service_label(service, lang) for service in me["provider"]["services"]]
    request_lines = [
        f"SRV-{request['id']:04d} | {html.escape(request['service_name'])} | {request['status']}"
        for request in requests
    ]

    text = (
        get_message("provider_services_title", lang)
        + "\n\n"
        + get_message("provider_active_services", lang)
        + "\n"
        + ("\n".join(f"• {label}" for label in service_labels) if service_labels else get_message("provider_no_services", lang))
    )
    if request_lines:
        text += "\n\n" + get_message("provider_suggested_services", lang) + "\n" + "\n".join(request_lines)

    await callback.message.edit_text(
        text,
        parse_mode="HTML",
        reply_markup=clavier_services_actions(lang),
    )
    await callback.answer()


@router.callback_query(F.data == "prest_missing_service")
async def proposer_service_manquant(callback: CallbackQuery, state: FSMContext):
    me = await _my_profile(callback)
    if me is None:
        return
    lang = me["language"]
    if me["provider"] is None:
        await callback.answer(get_message("provider_profile_required", lang), show_alert=True)
        return

    await state.clear()
    await state.set_state(ProviderServiceRequest.service_name)
    await callback.message.edit_text(
        get_message("provider_missing_service_prompt", lang),
        parse_mode="HTML",
    )
    await callback.answer()


@router.message(ProviderServiceRequest.service_name)
async def recevoir_nom_service_manquant(message: Message, state: FSMContext):
    service_name = (message.text or "").strip()
    lang = await get_language(message.from_user)
    if len(service_name) < 3:
        await message.answer(get_message("provider_missing_service_name_invalid", lang))
        return

    await state.update_data(missing_service_name=service_name)
    await state.set_state(ProviderServiceRequest.description)
    await message.answer(
        get_message("provider_missing_service_description_prompt", lang)
    )


@router.message(ProviderServiceRequest.description)
async def recevoir_description_service_manquant(message: Message, state: FSMContext):
    description = (message.text or "").strip()
    lang = await get_language(message.from_user)
    if len(description) < 10:
        await message.answer(get_message("provider_missing_service_description_invalid", lang))
        return

    data = await state.get_data()
    try:
        request = await backend_client.propose_service(message.from_user.id, data["missing_service_name"], description)
    except BackendUnavailable as error:
        # Rien n'est enregistré : l'étape reste ouverte, la personne renvoie
        # sa description.
        await message.answer(money_failure_text(0, error, lang, "service_unavailable"))
        return
    except MoneyRefused as error:
        await state.clear()
        await message.answer(money_failure_text(0, error, lang), reply_markup=clavier_prestataire(lang))
        return
    await state.clear()
    await message.answer(
        get_message(
            "provider_missing_service_created",
            lang,
            reference=f"SRV-{request['id']:04d}",
            service=html.escape(request["service_name"]),
        ),
        parse_mode="HTML",
        reply_markup=clavier_prestataire(lang),
    )


async def wallet_text(telegram_id: int, title_key: str, lang: str) -> str:
    """Écran wallet : soldes lus dans le registre du backend, seule source de
    vérité. Backend injoignable = « solde indisponible », jamais un chiffre
    local (il n'y en a plus)."""
    wallets = await fetch_wallets(telegram_id)
    usd = wallet_balance(wallets, "USD")
    cdf = wallet_balance(wallets, "CDF")
    if usd is None or cdf is None:
        return get_message("wallet_unavailable", lang)
    return get_message(title_key, lang, usd=usd, cdf=cdf)


@router.callback_query(F.data == "client_missions")
async def afficher_missions_client(callback: CallbackQuery):
    lang = await get_language(callback.from_user)
    missions = await fetch_my_missions(callback.from_user.id, "client")
    if missions is None:
        await callback.answer(get_message("service_unavailable", lang), show_alert=True)
        return

    if not missions:
        await callback.message.edit_text(
            get_message("missions_empty", lang),
            parse_mode="HTML",
            reply_markup=clavier_client(lang),
        )
        await callback.answer()
        return

    text = get_message("missions_title", lang) + "\n\n" + "\n\n".join(
        html.escape(format_mission_client(mission)) for mission in missions
    )
    await callback.message.edit_text(
        text,
        parse_mode="HTML",
        reply_markup=clavier_missions_client(missions, lang),
    )
    await callback.answer()


# Demandes dont le diagnostic peut encore se suivre : avant lui, pendant, ou
# devis reçu après lui (le client peut alors ne pas poursuivre).
DIAGNOSTIC_FOLLOWED_STATUSES = ("diagnostic_booked", "diagnosing", "quoted")


def clavier_missions_client(missions: list, lang: str):
    """Menu client, précédé d'un bouton par diagnostic à suivre."""
    builder = InlineKeyboardBuilder()
    for mission in missions:
        if mission_value(mission, "diagnostic_booked") and mission_value(mission, "status") in DIAGNOSTIC_FOLLOWED_STATUSES:
            builder.button(
                text=get_message("button_my_diagnostic", lang, mission_id=mission_id(mission)),
                callback_data=f"diag_view_{mission_id(mission)}",
            )
    builder.adjust(1)
    builder.attach(InlineKeyboardBuilder.from_markup(clavier_client(lang)))
    return builder.as_markup()


@router.callback_query(F.data == "client_wallet")
async def afficher_wallet_client(callback: CallbackQuery):
    lang = await get_language(callback.from_user)
    await callback.message.edit_text(
        await wallet_text(callback.from_user.id, "wallet_title", lang),
        parse_mode="HTML",
        reply_markup=clavier_wallet("profil_client", lang),
    )
    await callback.answer()


@router.callback_query(F.data == "prest_missions")
async def afficher_missions_prestataire(callback: CallbackQuery):
    lang = await get_language(callback.from_user)
    missions = await fetch_my_missions(callback.from_user.id, "provider")
    if missions is None:
        await callback.answer(get_message("service_unavailable", lang), show_alert=True)
        return
    if not missions:
        await callback.message.edit_text(
            get_message("provider_missions_empty", lang),
            parse_mode="HTML",
            reply_markup=clavier_prestataire(lang),
        )
        await callback.answer()
        return

    text = get_message("provider_missions_title", lang) + "\n\n" + "\n\n".join(
        html.escape(format_mission_provider(mission)) for mission in missions
    )
    await callback.message.edit_text(
        text,
        parse_mode="HTML",
        reply_markup=clavier_prestataire(lang),
    )
    await callback.answer()


@router.callback_query(F.data == "prest_wallet")
async def afficher_wallet_prestataire(callback: CallbackQuery):
    lang = await get_language(callback.from_user)
    await callback.message.edit_text(
        await wallet_text(callback.from_user.id, "provider_wallet_title", lang),
        parse_mode="HTML",
        reply_markup=clavier_wallet("profil_prestataire", lang),
    )
    await callback.answer()


@router.callback_query(F.data == "client_historique")
async def afficher_historique_client(callback: CallbackQuery):
    lang = await get_language(callback.from_user)
    missions = await fetch_my_missions(callback.from_user.id, "client")
    if missions is None:
        await callback.answer(get_message("service_unavailable", lang), show_alert=True)
        return
    terminal_statuses = {"completed", "cancelled", "disputed"}
    history = [
        mission
        for mission in missions
        if mission_value(mission, "status") in terminal_statuses
    ]

    if not history:
        await callback.message.edit_text(
            get_message("mission_history_empty", lang),
            parse_mode="HTML",
            reply_markup=clavier_client(lang),
        )
        await callback.answer()
        return

    try:
        await callback.message.edit_text(
            rich_message=build_history_rich_message(lang, history),
            reply_markup=clavier_client(lang),
        )
    except Exception:
        text = get_message("mission_history_title", lang) + "\n\n" + "\n\n".join(
            html.escape(format_mission_client(mission)) for mission in history
        )
        await callback.message.edit_text(
            text,
            parse_mode="HTML",
            reply_markup=clavier_client(lang),
        )
    await callback.answer()


def build_help_rich_message(lang: str = "fr") -> InputRichMessage:
    faq_items = [
        ("help_faq_1_q", "help_faq_1_a"),
        ("help_faq_2_q", "help_faq_2_a"),
        ("help_faq_3_q", "help_faq_3_a"),
    ]
    blocks = [InputRichBlockParagraph(text=get_message("help_title", lang))]
    for index, (question_key, answer_key) in enumerate(faq_items):
        blocks.append(
            InputRichBlockDetails(
                summary=get_message(question_key, lang),
                blocks=[InputRichBlockParagraph(text=get_message(answer_key, lang))],
                is_open=(index == 0),
            )
        )
    blocks.append(InputRichBlockParagraph(text=get_message("help_contact", lang)))
    return InputRichMessage(blocks=blocks)


def build_history_rich_message(lang: str, missions: list) -> InputRichMessage:
    header = [
        _rich_cell(get_message("table_col_mission", lang), header=True),
        _rich_cell(get_message("table_col_service", lang), header=True),
        _rich_cell(get_message("table_col_status", lang), header=True),
        _rich_cell(get_message("table_col_payment", lang), header=True),
    ]
    rows = []
    for mission in missions:
        rows.append(
            [
                _rich_cell(f"NXH-{mission_id(mission):04d}"),
                _rich_cell(SERVICES.get(mission_value(mission, "service", ""), mission_value(mission, "service", ""))),
                _rich_cell(STATUS_LABELS.get(mission_value(mission, "status", ""), mission_value(mission, "status", ""))),
                _rich_cell(PAYMENT_STATUS_LABELS.get(mission_value(mission, "payment_status", ""), mission_value(mission, "payment_status", ""))),
            ]
        )
    table = InputRichBlockTable(cells=[header, *rows], is_bordered=True, is_striped=True)
    return InputRichMessage(
        blocks=[
            InputRichBlockParagraph(text=get_message("mission_history_title", lang)),
            table,
        ]
    )


@router.callback_query(F.data == "client_aide")
async def afficher_aide_client(callback: CallbackQuery):
    lang = await get_language(callback.from_user)
    try:
        await callback.message.edit_text(
            rich_message=build_help_rich_message(lang),
            reply_markup=clavier_client(lang),
        )
    except Exception:
        await callback.message.edit_text(
            get_message("help_content", lang),
            parse_mode="HTML",
            reply_markup=clavier_client(lang),
        )
    await callback.answer()


# --- Retrait vers Mobile Money (CONCEPTION_MOBILE_MONEY.md) ------------------------
# Le backend bloque le montant, puis l'envoie quand l'admin l'a validé (ou
# tout de suite sous le plafond d'automatisation). Le numéro est un de ceux
# que la personne a enregistrés (`backend/app/destinations.py`) : le bot
# n'enregistre que le tout premier, les changements se font dans l'app.


async def _withdraw_language(telegram_id: int) -> str:
    return await get_language(telegram_id)


async def _profile_phone(telegram_id: int) -> str | None:
    """Numéro du profil (prestataire s'il en a un, sinon client), proposé
    pour le premier numéro de retrait ; None s'il n'y en a pas.
    `BackendUnavailable` si le backend ne répond pas."""
    try:
        me = await backend_client.fetch_me(telegram_id)
    except MoneyRefused as error:
        raise BackendUnavailable(error.code) from error
    profile = me.get("provider") or me.get("client")
    return normalize_phone(profile.get("phone_number") if profile else None)


def payout_status_text(payout: dict, lang: str) -> str:
    keys = {
        "awaiting_approval": "payout_awaiting_approval",
        "processing": "payout_processing",
        "succeeded": "payout_succeeded",
    }
    return get_message(
        keys.get(payout["status"], "payout_returned"), lang,
        amount=payout["net"], gross=payout["amount"], currency=payout["currency"],
    )


@router.callback_query(F.data == "wallet_withdraw")
async def retrait_choisir_devise(callback: CallbackQuery, state: FSMContext):
    lang = await _withdraw_language(callback.from_user.id)
    await state.clear()
    await callback.message.edit_text(get_message("withdraw_choose_currency", lang), parse_mode="HTML", reply_markup=clavier_devises_retrait(lang))
    await callback.answer()


@router.callback_query(F.data.startswith("wd_cur_"))
async def retrait_demander_montant(callback: CallbackQuery, state: FSMContext):
    currency = callback.data.removeprefix("wd_cur_")
    lang = await _withdraw_language(callback.from_user.id)
    balance = wallet_balance(await fetch_wallets(callback.from_user.id), currency)
    if balance is None:
        await callback.answer(get_message("service_unavailable", lang), show_alert=True)
        return
    await state.set_state(WithdrawFlow.amount)
    await state.update_data(withdraw_currency=currency)
    await callback.message.edit_text(
        get_message("withdraw_ask_amount", lang, currency=currency, balance=f"{balance:.2f}"), parse_mode="HTML"
    )
    await callback.answer()


@router.message(WithdrawFlow.amount)
async def retrait_montant_recu(message: Message, state: FSMContext):
    lang = await _withdraw_language(message.from_user.id)
    try:
        amount = round(float((message.text or "").strip().replace(",", ".")), 2)
    except ValueError:
        amount = 0
    if amount <= 0:
        await message.answer(get_message("withdraw_invalid_amount", lang), parse_mode="HTML")
        return
    await state.update_data(withdraw_amount=amount)
    await _show_destinations(message, state, lang, message.from_user.id)


def _usable_now(destination: dict) -> bool:
    usable_after = destination.get("usable_after")
    return usable_after is None or datetime.fromisoformat(usable_after) <= datetime.now(timezone.utc).replace(tzinfo=None)


def _destination_label(destination: dict) -> str:
    return f"{OPERATOR_LABELS.get(destination['operator'], destination['operator'])} {destination['phone']}"


async def _show_destinations(message: Message, state: FSMContext, lang: str, telegram_id: int) -> None:
    """Numéros enregistrés de la personne : le retrait part vers l'un d'eux,
    jamais vers un numéro tapé pour ce seul retrait (le backend le refuserait).
    Un numéro encore dans son délai de sécurité est montré, sans bouton."""
    try:
        destinations = await list_payout_destinations(telegram_id)
    except (BackendUnavailable, MoneyRefused):
        # Montant gardé : la personne le renvoie quand le service répond.
        await message.answer(get_message("service_unavailable", lang))
        return
    usable = [destination for destination in destinations if _usable_now(destination)]
    waiting = [destination for destination in destinations if not _usable_now(destination)]
    data = await state.get_data()
    if usable:
        text = get_message(
            "withdraw_choose_destination", lang, amount=f"{data['withdraw_amount']:.2f}", currency=data["withdraw_currency"]
        )
    else:
        text = get_message("withdraw_no_destination", lang)
    if waiting:
        text += get_message(
            "withdraw_destinations_waiting", lang, list=", ".join(html.escape(_destination_label(d)) for d in waiting)
        )
    if destinations:
        text += get_message("destinations_change_in_app", lang)
    await state.set_state(WithdrawFlow.destination)
    await message.answer(
        text, parse_mode="HTML", reply_markup=clavier_destinations_retrait(usable, can_add=not destinations, lang=lang)
    )


@router.callback_query(WithdrawFlow.destination, F.data.startswith("wd_dest_") & (F.data != "wd_dest_add"))
async def retrait_destination_choisie(callback: CallbackQuery, state: FSMContext):
    lang = await _withdraw_language(callback.from_user.id)
    data = await state.get_data()
    try:
        destination_id = int(callback.data.removeprefix("wd_dest_"))
    except ValueError:
        await callback.answer()
        return
    try:
        payout = await request_payout(
            callback.from_user.id, data["withdraw_amount"], data["withdraw_currency"], destination_id
        )
    except BackendUnavailable:
        # On garde la saisie : la personne réessaie le même bouton.
        await callback.answer(get_message("service_unavailable", lang), show_alert=True)
        return
    except MoneyRefused as error:
        await state.clear()
        key = f"money_error_{error.code}"
        await callback.message.edit_text(get_message(key if key in MESSAGES["fr"] else "money_error_generic", lang), parse_mode="HTML")
        await callback.answer()
        return
    await state.clear()
    await callback.message.edit_text(payout_status_text(payout, lang), parse_mode="HTML")
    await callback.answer()


# --- Numéros de retrait -------------------------------------------------------------
# Le bot n'enregistre que le tout premier numéro (depuis le portefeuille ou
# pendant un retrait). Ajouter un autre numéro ou en retirer un est une action
# de sécurité, faite dans l'application : le backend la refuse depuis le bot
# (`destination_change_in_app`), le bouton caché n'est qu'un confort.


async def _show_my_numbers(message: Message, lang: str, telegram_id: int, edit: bool) -> None:
    try:
        destinations = await list_payout_destinations(telegram_id)
    except (BackendUnavailable, MoneyRefused):
        await message.answer(get_message("service_unavailable", lang))
        return
    if destinations:
        lines = []
        for destination in destinations:
            line = html.escape(_destination_label(destination))
            if not _usable_now(destination):
                line += " " + get_message("destination_waiting_mark", lang)
            lines.append(f"• {line}")
        text = get_message("my_destinations", lang, list="\n".join(lines))
    else:
        text = get_message("my_destinations_empty", lang)
    markup = clavier_mes_numeros(can_add=not destinations, lang=lang)
    if edit:
        await message.edit_text(text, parse_mode="HTML", reply_markup=markup)
    else:
        await message.answer(text, parse_mode="HTML", reply_markup=markup)


@router.callback_query(F.data == "wallet_numbers")
async def afficher_mes_numeros(callback: CallbackQuery, state: FSMContext):
    lang = await _withdraw_language(callback.from_user.id)
    await state.clear()
    await _show_my_numbers(callback.message, lang, callback.from_user.id, edit=True)
    await callback.answer()


@router.callback_query(F.data == "wd_dest_add")
async def destination_demander_numero(callback: CallbackQuery, state: FSMContext):
    lang = await _withdraw_language(callback.from_user.id)
    try:
        phone = await _profile_phone(callback.from_user.id)
    except BackendUnavailable:
        phone = None
    # Ajout pendant un retrait : le montant reste dans l'état, le retrait
    # reprend juste après l'ajout.
    await state.set_state(DestinationFlow.phone)
    await state.update_data(destination_profile_phone=phone)
    await callback.message.edit_text(
        get_message("destination_ask_phone", lang),
        parse_mode="HTML",
        reply_markup=clavier_numero_profil(phone, lang) if phone else None,
    )
    await callback.answer()


async def _ask_operator(message: Message, state: FSMContext, phone: str, lang: str) -> None:
    await state.update_data(destination_phone=phone)
    await state.set_state(DestinationFlow.operator)
    await message.answer(
        get_message("destination_choose_operator", lang, phone=phone),
        parse_mode="HTML",
        reply_markup=clavier_operateurs("wd_dop", detect_operator(phone), lang),
    )


@router.callback_query(DestinationFlow.phone, F.data == "wd_dest_profile_phone")
async def destination_numero_du_profil(callback: CallbackQuery, state: FSMContext):
    lang = await _withdraw_language(callback.from_user.id)
    phone = (await state.get_data()).get("destination_profile_phone")
    if phone is None:
        await callback.answer()
        return
    await _ask_operator(callback.message, state, phone, lang)
    await callback.answer()


@router.message(DestinationFlow.phone)
async def destination_numero_recu(message: Message, state: FSMContext):
    lang = await _withdraw_language(message.from_user.id)
    phone = normalize_phone(message.text)
    if phone is None:
        await message.answer(get_message("money_error_invalid_phone", lang), parse_mode="HTML")
        return
    await _ask_operator(message, state, phone, lang)


@router.callback_query(DestinationFlow.operator, F.data.startswith("wd_dop_"))
async def destination_operateur_recu(callback: CallbackQuery, state: FSMContext):
    lang = await _withdraw_language(callback.from_user.id)
    data = await state.get_data()
    try:
        await add_payout_destination(
            callback.from_user.id, data["destination_phone"], callback.data.removeprefix("wd_dop_")
        )
    except BackendUnavailable:
        # Saisie gardée : la personne réessaie le même bouton.
        await callback.answer(get_message("service_unavailable", lang), show_alert=True)
        return
    except MoneyRefused as error:
        key = f"money_error_{error.code}"
        await state.clear()
        await callback.message.edit_text(
            get_message(key if key in MESSAGES["fr"] else "money_error_generic", lang), parse_mode="HTML"
        )
        await callback.answer()
        return
    # Le détail (et l'avertissement « ce n'est pas vous ? ») arrive par la
    # notification du backend, une seule fois.
    await callback.message.edit_text(get_message("destination_sent", lang), parse_mode="HTML")
    await callback.answer()
    if "withdraw_amount" in data:
        # Ajouté pendant un retrait : on reprend le choix du numéro.
        await _show_destinations(callback.message, state, lang, callback.from_user.id)
    else:
        await state.clear()
        await _show_my_numbers(callback.message, lang, callback.from_user.id, edit=False)
