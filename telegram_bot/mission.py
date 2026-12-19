"""Flow mission / devis (Phase 3, second flow extrait — voir V5_MIGRATION_PLAN.md).

Couvre la création d'une demande par le client (choix du service jusqu'à la
confirmation et la diffusion aux prestataires matchés) et la réponse du prestataire
(acceptation, saisie du devis, envoi au client, ou passage). **S'arrête à l'envoi du
devis** : acceptation du devis, paiement, lifecycle et notation restent dans `main.py`
— la partie argent mérite son propre commit, séparé de celui-ci.

Missions et devis vivent dans le backend, seule mémoire (CONCEPTION_MISSIONS.md) :
le bot les crée et les lit par l'API, sans copie locale. Backend injoignable :
rien n'est créé, aucun prestataire n'est prévenu, la personne réessaie.

`bot` n'est pas importé depuis `main.py` (ça réexécuterait tout le module) : aiogram 3
expose l'instance sur chaque événement via `message.bot` / `callback.bot`, ce qui est
aussi le pattern correct pour un handler vivant dans un router séparé.
"""

import hashlib
import html
import json
import uuid
from decimal import Decimal, InvalidOperation

from aiogram import F, Router
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import CallbackQuery, KeyboardButton, Message, ReplyKeyboardMarkup, ReplyKeyboardRemove

from messages import get_message
from telegram_bot import backend_client, catalogue
from telegram_bot.backend_client import (
    BackendUnavailable,
    MoneyRefused,
    money_failure_text,
    get_language,
    get_state_language,
)
from telegram_bot.keyboards import (
    CURRENCIES,
    CURRENCY_CALLBACKS,
    SERVICES,
    clavier_client,
    clavier_communes,
    clavier_devises,
    clavier_devises_devis,
    clavier_fiche_specialite,
    clavier_fiches_specialites,
    clavier_disponibilite,
    clavier_fin_explication,
    clavier_modes,
    clavier_prestataire,
    clavier_recapitulatif,
    clavier_retour_services,
    clavier_services,
    clavier_specialites,
    clavier_types_lieu,
    clavier_urgence,
    sheet_message,
)

router = Router()


class MissionRequest(StatesGroup):
    location = State()
    landmark = State()
    description = State()


# Repère du lieu exact : mêmes bornes que le backend (crud.MIN_LANDMARK_LENGTH,
# crud.MAX_LANDMARK_LENGTH), qui reste seul juge à la création. Les vérifier
# ici évite seulement de laisser la personne aller jusqu'au récapitulatif
# avec un repère que le backend refusera.
MIN_LANDMARK_LENGTH = 3
MAX_LANDMARK_LENGTH = 300
# Refus du backend qui portent sur le lieu : la personne renvoie le lieu,
# le reste de la demande est gardé.
DESTINATION_REFUSALS = {"destination_outside_service_area", "invalid_destination"}
# Refus du backend qui portent sur la spécialité (publiée, retirée ou
# changée depuis la lecture du catalogue) : le bot relit le catalogue et la
# personne choisit de nouveau, le reste de la demande est gardé.
SPECIALTY_REFUSALS = {"specialty_required", "invalid_specialty", "mode_not_offered", "sheet_version_outdated"}


class ClientNeed(StatesGroup):
    description = State()
    # Spécialité absente de la liste d'un service : son nom, puis le besoin.
    specialty_name = State()
    specialty_description = State()


# Mêmes bornes que le backend (ClientRequestPayload.requested_specialty).
MIN_SPECIALTY_NAME_LENGTH = 2
MAX_SPECIALTY_NAME_LENGTH = 100


# Mêmes bornes que le backend (crud.MIN_CLIENT_REQUEST_LENGTH / MAX_…).
MIN_CLIENT_NEED_LENGTH = 10
MAX_CLIENT_NEED_LENGTH = 1000


class QuoteCreation(StatesGroup):
    amount = State()
    currency = State()
    delay = State()
    message = State()


BADGE_LABELS = {
    "partner": "🏆 Partenaire",
    "expert": "🥇 Expert",
    "premium": "⭐ Premium",
    "verified": "✅ Vérifié",
}

# Oui/Non par langue — utilisé dans le récapitulatif client et dans l'alerte
# envoyée au prestataire, qui doivent parler la même langue que leur destinataire.
YES_NO_LABELS = {"fr": ("Oui", "Non"), "ln": ("Iyo", "Te"), "en": ("Yes", "No")}


def yes_no_label(lang: str, value: bool) -> str:
    yes_label, no_label = YES_NO_LABELS.get(lang, YES_NO_LABELS["fr"])
    return yes_label if value else no_label


def media_list(data: dict, key: str) -> list[str]:
    value = data.get(key)
    if not value:
        return []
    if isinstance(value, list):
        return value
    try:
        loaded = json.loads(value)
        return loaded if isinstance(loaded, list) else [value]
    except (TypeError, json.JSONDecodeError):
        return [value]


def intervention_label(data: dict, lang: str) -> str:
    """« À distance », ou « Sur place · maison » (type de lieu choisi)."""
    if data.get("mode") == catalogue.REMOTE:
        return get_message("mission_intervention_remote", lang)
    return get_message(f"mission_intervention_{data.get('place_type')}", lang)


def format_recap(data: dict) -> str:
    lang = data.get("language", "fr")
    service = SERVICES.get(data.get("service"), "Service")
    urgence = yes_no_label(lang, bool(data.get("urgent")))
    commune = data.get("commune", "Non précisée")
    currency = data.get("currency", "USD")
    description = html.escape(data.get("description", ""))
    photo_count = len(media_list(data, "photo_file_ids") or media_list(data, "photo_file_id"))
    voice_count = len(media_list(data, "voice_file_ids") or media_list(data, "voice_file_id"))
    photo = str(photo_count)
    voice = str(voice_count)
    video_note = str(len(media_list(data, "video_note_file_ids")))

    if data.get("specialty_code"):
        remote = data.get("mode") == catalogue.REMOTE
        base_summary = get_message(
            "mission_summary_specialty",
            lang,
            service=service,
            specialty=html.escape(catalogue.specialty_label(data["service"], data["specialty_code"], lang)),
            intervention=intervention_label(data, lang),
            urgent=urgence,
            commune=commune,
            landmark_line="" if remote else get_message(
                "mission_summary_landmark_line", lang, landmark=html.escape(data.get("destination_landmark") or ""),
            ),
            currency=currency,
            description=description,
        )
    else:
        base_summary = get_message(
            "mission_summary",
            lang,
            service=service,
            urgent=urgence,
            commune=commune,
            landmark=html.escape(data.get("destination_landmark", "")),
            currency=currency,
            description=description,
        )
    if lang == "en":
        return base_summary.replace(
            f"Currency: <b>{currency}</b>\n",
            f"Currency: <b>{currency}</b>\nPhoto: <b>{photo}</b>\nVoice note: <b>{voice}</b>\nVideo note: <b>{video_note}</b>\n",
        )
    return base_summary.replace(
        f"Devise : <b>{currency}</b>\n",
        f"Devise : <b>{currency}</b>\nPhoto : <b>{photo}</b>\nNote vocale : <b>{voice}</b>\nNote vidéo : <b>{video_note}</b>\n",
    )


def provider_trust_line(provider) -> str:
    if not provider["total_missions"]:
        return "🆕 Nouveau prestataire sur Nexis Hub"

    line = f"⭐ {provider['rating']:.1f}/5 ({provider['total_missions']} missions, {provider['success_rate']:.0f}% de réussite)"
    badge_label = BADGE_LABELS.get(provider["badge"])
    if badge_label:
        line += f" · {badge_label}"
    if provider["is_verified"]:
        line += " · ✅ Vérifié"
    return line


# ── Création de la demande (client) ────────────────────────────────────────


@router.callback_query(F.data == "client_demande")
async def client_demande(callback: CallbackQuery, state: FSMContext):
    data = await state.get_data()
    lang = data.get("language") or await get_language(callback.from_user)
    await state.clear()
    await state.update_data(language=lang)
    # Une spécialité publiée depuis le démarrage du bot apparaît ici.
    await catalogue.refresh()
    await callback.message.edit_text(
        get_message("choose_service", lang),
        parse_mode="HTML",
        reply_markup=clavier_services(lang),
    )
    await callback.answer()


# ── Besoin hors catalogue : envoyé à l'équipe, ni mission ni paiement ──────


async def _ask_client_need(callback: CallbackQuery, state: FSMContext) -> None:
    lang = await get_state_language(state)
    await state.set_state(ClientNeed.description)
    await callback.message.edit_text(
        get_message("client_need_prompt", lang),
        parse_mode="HTML",
        reply_markup=clavier_retour_services(lang),
    )
    await callback.answer()


@router.callback_query(F.data == "client_need")
async def client_need(callback: CallbackQuery, state: FSMContext):
    await _ask_client_need(callback, state)


@router.message(ClientNeed.description)
async def client_need_received(message: Message, state: FSMContext):
    lang = await get_state_language(state)
    description = " ".join((message.text or "").split())
    if not MIN_CLIENT_NEED_LENGTH <= len(description) <= MAX_CLIENT_NEED_LENGTH:
        await message.answer(get_message("client_need_invalid", lang))
        return
    try:
        request = await backend_client.create_client_request(message.from_user.id, description)
    except (BackendUnavailable, MoneyRefused) as error:
        # Rien n'est envoyé : la personne garde l'étape et peut renvoyer.
        await message.answer(money_failure_text(0, error, lang, "service_unavailable"))
        return
    await state.clear()
    await message.answer(
        get_message("client_need_sent", lang, reference=f"BES-{request['id']:04d}"),
        parse_mode="HTML",
        reply_markup=clavier_client(lang),
    )


@router.callback_query(F.data.func(catalogue.is_service_key))
async def service_selectionne(callback: CallbackQuery, state: FSMContext):
    if callback.data in catalogue.CLIENT_EXCLUDED_SERVICES:
        # Ancien bouton « Autre service » : le besoin part à l'équipe.
        await _ask_client_need(callback, state)
        return
    await state.update_data(service=callback.data, specialty_code=None, mode=None, place_type=None, sheet_version=None)
    lang = await get_state_language(state)
    if catalogue.specialties_of(callback.data):
        # Seuls les prestataires de la spécialité choisie seront prévenus.
        await callback.message.edit_text(
            get_message("choose_specialty", lang, service=catalogue.service_label(callback.data, lang)),
            parse_mode="HTML",
            reply_markup=clavier_specialites(callback.data, lang),
        )
        await callback.answer()
        return
    await _ask_urgency(callback, state, lang)


async def _ask_urgency(callback: CallbackQuery, state: FSMContext, lang: str) -> None:
    data = await state.get_data()
    await callback.message.edit_text(
        get_message("is_urgent", lang, service=catalogue.service_label(data["service"], lang)),
        parse_mode="HTML",
        reply_markup=clavier_urgence(lang),
    )
    await callback.answer()


# ── Spécialité, façon d'intervenir et type de lieu ────────────────────────


async def _chosen_specialty(state: FSMContext) -> dict | None:
    data = await state.get_data()
    service, code = data.get("service"), data.get("specialty_code")
    return catalogue.specialty(service, code) if service and code else None


@router.callback_query(F.data.startswith(catalogue.SPECIALTY_PREFIX))
async def specialite_choisie(callback: CallbackQuery, state: FSMContext):
    data = await state.get_data()
    service = data.get("service")
    code = callback.data.removeprefix(catalogue.SPECIALTY_PREFIX)
    item = catalogue.specialty(service, code) if service else None
    if item is None:
        # Ancien bouton : demande terminée, ou spécialité retirée.
        await callback.answer()
        return
    # La version de la fiche « i » part avec la demande : c'est celle que le
    # client a pu lire, la demande en garde la copie.
    await state.update_data(
        specialty_code=code, mode=None, place_type=None,
        sheet_version=item["sheet"]["version"] if item["sheet"] else None,
    )
    lang = await get_state_language(state)
    if len(item["modes"]) > 1:
        await callback.message.edit_text(
            get_message("choose_mode", lang, specialty=html.escape(catalogue.specialty_label(service, code, lang))),
            parse_mode="HTML",
            reply_markup=clavier_modes(lang),
        )
        await callback.answer()
        return
    await _mode_chosen(callback, state, item["modes"][0], lang)


# ── Fiche « i » d'une spécialité : description, Inclus, Non inclus ────────


@router.callback_query(F.data == "req_si_list")
async def fiches_specialites(callback: CallbackQuery, state: FSMContext):
    data = await state.get_data()
    service = data.get("service")
    lang = await get_state_language(state)
    if not catalogue.is_service_key(service) or not any(item["sheet"] for item in catalogue.specialties_of(service)):
        await callback.answer()
        return
    await callback.message.edit_text(
        get_message("specialty_info_choose", lang), parse_mode="HTML",
        reply_markup=clavier_fiches_specialites(service, lang),
    )
    await callback.answer()


@router.callback_query(F.data.startswith(catalogue.SHEET_PREFIX))
async def fiche_specialite(callback: CallbackQuery, state: FSMContext):
    data = await state.get_data()
    service = data.get("service")
    code = callback.data.removeprefix(catalogue.SHEET_PREFIX)
    lang = await get_state_language(state)
    text = sheet_message(service, code, lang) if catalogue.is_service_key(service) else None
    if text is None:
        # Ancien bouton, ou fiche retirée entre-temps.
        await callback.answer()
        return
    await callback.message.edit_text(text, parse_mode="HTML", reply_markup=clavier_fiche_specialite(code, lang))
    await callback.answer()


@router.callback_query(F.data == "req_si_back")
async def retour_specialites(callback: CallbackQuery, state: FSMContext):
    data = await state.get_data()
    service = data.get("service")
    lang = await get_state_language(state)
    if not catalogue.is_service_key(service) or not catalogue.specialties_of(service):
        await callback.answer()
        return
    await callback.message.edit_text(
        get_message("choose_specialty", lang, service=catalogue.service_label(service, lang)),
        parse_mode="HTML",
        reply_markup=clavier_specialites(service, lang),
    )
    await callback.answer()


@router.callback_query(F.data.startswith("req_mode:"))
async def mode_choisi(callback: CallbackQuery, state: FSMContext):
    item = await _chosen_specialty(state)
    mode = callback.data.removeprefix("req_mode:")
    if item is None or mode not in item["modes"]:
        await callback.answer()
        return
    await _mode_chosen(callback, state, mode, await get_state_language(state))


async def _mode_chosen(callback: CallbackQuery, state: FSMContext, mode: str, lang: str) -> None:
    await state.update_data(mode=mode)
    if mode == catalogue.ON_SITE:
        await callback.message.edit_text(
            get_message("choose_place_type", lang), parse_mode="HTML", reply_markup=clavier_types_lieu(lang),
        )
        await callback.answer()
        return
    # À distance : personne ne se déplace, aucun lieu n'est demandé ni gardé.
    await state.update_data(
        place_type=None, destination_latitude=None, destination_longitude=None, destination_landmark=None,
    )
    await _after_intervention(callback, state, lang)


@router.callback_query(F.data.startswith("req_place:"))
async def type_lieu_choisi(callback: CallbackQuery, state: FSMContext):
    place = callback.data.removeprefix("req_place:")
    data = await state.get_data()
    if await _chosen_specialty(state) is None or data.get("mode") != catalogue.ON_SITE or place not in catalogue.CLIENT_PLACE_TYPES:
        await callback.answer()
        return
    await state.update_data(place_type=place)
    await _after_intervention(callback, state, await get_state_language(state))


async def _after_intervention(callback: CallbackQuery, state: FSMContext, lang: str) -> None:
    """Suite normale (urgence), ou retour au récapitulatif quand la
    spécialité a été choisie de nouveau après un refus du backend."""
    data = await state.get_data()
    if not data.get("specialty_back_to_recap"):
        await _ask_urgency(callback, state, lang)
        return
    await state.update_data(specialty_back_to_recap=False)
    await _return_to_recap(callback, state, lang)


async def _return_to_recap(callback: CallbackQuery, state: FSMContext, lang: str) -> None:
    data = await state.get_data()
    if data.get("mode") != catalogue.REMOTE and not data.get("destination_landmark"):
        # Devenue sur place : le lieu exact manque encore.
        chosen = intervention_label(data, lang) if data.get("mode") else catalogue.service_label(data["service"], lang)
        await callback.message.edit_text(f"✅ <b>{html.escape(chosen)}</b>", parse_mode="HTML")
        await ask_mission_location(callback.message, state, lang, back_to_recap=True)
    else:
        await callback.message.edit_text(format_recap(data), parse_mode="HTML", reply_markup=clavier_recapitulatif(lang))
    await callback.answer()


# ── Spécialité absente de la liste : envoyée à l'équipe ───────────────────


@router.callback_query(F.data == "req_sp_missing")
async def specialite_manquante(callback: CallbackQuery, state: FSMContext):
    data = await state.get_data()
    if not catalogue.is_service_key(data.get("service")):
        await callback.answer()
        return
    lang = await get_state_language(state)
    await state.update_data(missing_specialty_base_key=uuid.uuid4().hex, specialty_back_to_recap=False)
    await state.set_state(ClientNeed.specialty_name)
    await callback.message.edit_text(
        get_message("missing_specialty_name_prompt", lang),
        parse_mode="HTML",
        reply_markup=clavier_retour_services(lang),
    )
    await callback.answer()


@router.message(ClientNeed.specialty_name)
async def specialite_manquante_nom(message: Message, state: FSMContext):
    lang = await get_state_language(state)
    name = " ".join((message.text or "").split())
    if not MIN_SPECIALTY_NAME_LENGTH <= len(name) <= MAX_SPECIALTY_NAME_LENGTH:
        await message.answer(get_message("missing_specialty_name_invalid", lang))
        return
    await state.update_data(requested_specialty=name)
    await state.set_state(ClientNeed.specialty_description)
    await message.answer(get_message("missing_specialty_description_prompt", lang), parse_mode="HTML")


def missing_specialty_key(base: str, service: str, name: str, description: str) -> str:
    """Le même texte renvoyé après une coupure garde la même clé (le backend
    rend le besoin déjà déposé) ; un texte corrigé est un nouveau besoin."""
    digest = hashlib.sha256(f"{service}\n{name}\n{description}".encode()).hexdigest()[:16]
    return f"{base}-{digest}"


@router.message(ClientNeed.specialty_description)
async def specialite_manquante_besoin(message: Message, state: FSMContext):
    lang = await get_state_language(state)
    description = " ".join((message.text or "").split())
    if not MIN_CLIENT_NEED_LENGTH <= len(description) <= MAX_CLIENT_NEED_LENGTH:
        await message.answer(get_message("client_need_invalid", lang))
        return
    data = await state.get_data()
    service, name = data["service"], data["requested_specialty"]
    try:
        request = await backend_client.report_missing_specialty(
            message.from_user.id, service, name, description,
            missing_specialty_key(data["missing_specialty_base_key"], service, name, description),
        )
    except (BackendUnavailable, MoneyRefused) as error:
        # Rien de perdu : la personne renvoie le même message.
        await message.answer(money_failure_text(0, error, lang, "service_unavailable"))
        return
    await state.clear()
    await message.answer(
        get_message("missing_specialty_sent", lang, reference=f"BES-{request['id']:04d}"),
        parse_mode="HTML",
        reply_markup=clavier_client(lang),
    )


@router.callback_query(F.data.in_(["urgent_oui", "urgent_non"]))
async def urgence_selectionnee(callback: CallbackQuery, state: FSMContext):
    await state.update_data(urgent=callback.data == "urgent_oui")
    lang = await get_state_language(state)
    await callback.message.edit_text(
        get_message("choose_commune", lang),
        parse_mode="HTML",
        reply_markup=clavier_communes(lang),
    )
    await callback.answer()


@router.callback_query(F.data == "back_communes")
async def retour_communes(callback: CallbackQuery):
    lang = await get_language(callback.from_user)
    await callback.message.edit_text(
        get_message("choose_commune", lang),
        parse_mode="HTML",
        reply_markup=clavier_communes(lang),
    )
    await callback.answer()


@router.callback_query(F.data.startswith("commune_"))
async def commune_selectionnee(callback: CallbackQuery, state: FSMContext):
    commune = catalogue.commune_from_callback(callback.data)
    if commune is None:
        # Bouton d'une commune qui n'est plus au catalogue.
        await callback.answer()
        return
    await state.update_data(commune=commune)
    lang = await get_state_language(state)
    data = await state.get_data()
    await callback.message.edit_text(f"📍 <b>{html.escape(commune)}</b>", parse_mode="HTML")
    if data.get("mode") == catalogue.REMOTE:
        # À distance : pas de lieu exact, on passe à la devise.
        await callback.message.answer(
            get_message("choose_currency", lang), parse_mode="HTML", reply_markup=clavier_devises(lang),
        )
    else:
        await ask_mission_location(callback.message, state, lang)
    await callback.answer()


def clavier_position(lang: str) -> ReplyKeyboardMarkup:
    """Clavier du lieu exact : le bouton de Telegram qui envoie la position
    du téléphone (un autre point se choisit par 📎 → Position), et l'abandon."""
    return ReplyKeyboardMarkup(
        keyboard=[
            [KeyboardButton(text=get_message("button_send_location", lang), request_location=True)],
            [KeyboardButton(text=get_message("button_cancel_request", lang))],
        ],
        resize_keyboard=True,
        one_time_keyboard=True,
    )


async def ask_mission_location(
    message: Message, state: FSMContext, lang: str, intro: str | None = None, back_to_recap: bool = False
) -> None:
    """Demande le lieu exact de l'intervention (point + repère), obligatoire :
    sans lui, le prestataire ne sait pas où aller. `back_to_recap` : le lieu
    est redemandé depuis le récapitulatif (refus du backend) ; une fois le
    repère écrit, on y revient sans refaire devise ni description."""
    await state.update_data(destination_back_to_recap=back_to_recap)
    await state.set_state(MissionRequest.location)
    text = get_message("ask_mission_location", lang)
    await message.answer(f"{intro}\n\n{text}" if intro else text, parse_mode="HTML", reply_markup=clavier_position(lang))


async def _cancel_with_keyboard_removed(message: Message, state: FSMContext, lang: str) -> None:
    await state.clear()
    await message.answer(get_message("request_cancelled", lang), reply_markup=ReplyKeyboardRemove())
    await message.answer(
        get_message("client_menu", lang, prenom=html.escape(message.from_user.first_name or "")),
        parse_mode="HTML",
        reply_markup=clavier_client(lang),
    )


@router.message(MissionRequest.location)
async def position_recue(message: Message, state: FSMContext):
    lang = await get_state_language(state)
    if message.text and message.text == get_message("button_cancel_request", lang):
        await _cancel_with_keyboard_removed(message, state, lang)
        return
    if message.location is None:
        await message.answer(get_message("location_required", lang), reply_markup=clavier_position(lang))
        return
    # Seul le point envoyé compte : si c'est une position en direct, ses mises
    # à jour suivantes ne sont pas suivies (le client n'est jamais localisé
    # en continu).
    await state.update_data(
        destination_latitude=message.location.latitude,
        destination_longitude=message.location.longitude,
    )
    await state.set_state(MissionRequest.landmark)
    await message.answer(get_message("ask_mission_landmark", lang), parse_mode="HTML", reply_markup=ReplyKeyboardRemove())


@router.message(MissionRequest.landmark)
async def repere_recu(message: Message, state: FSMContext):
    lang = await get_state_language(state)
    landmark = " ".join((message.text or "").split())
    if not MIN_LANDMARK_LENGTH <= len(landmark) <= MAX_LANDMARK_LENGTH:
        await message.answer(get_message("landmark_invalid", lang))
        return
    await state.update_data(destination_landmark=landmark)
    await state.set_state(None)
    data = await state.get_data()
    if data.get("destination_back_to_recap"):
        await state.update_data(destination_back_to_recap=False)
        await message.answer(
            format_recap({**data, "destination_back_to_recap": False}),
            parse_mode="HTML",
            reply_markup=clavier_recapitulatif(lang),
        )
        return
    await message.answer(
        get_message("choose_currency", lang),
        parse_mode="HTML",
        reply_markup=clavier_devises(lang),
    )


@router.callback_query(F.data.in_(CURRENCY_CALLBACKS))
async def devise_selectionnee(callback: CallbackQuery, state: FSMContext):
    await state.update_data(currency=CURRENCIES[callback.data])
    lang = await get_state_language(state)
    await state.set_state(MissionRequest.description)
    await state.update_data(description_parts=[], photo_file_ids=[], voice_file_ids=[], video_note_file_ids=[])
    await callback.message.edit_text(
        get_message("describe_problem", lang),
        parse_mode="HTML",
        reply_markup=clavier_fin_explication(lang),
    )
    await callback.answer()


@router.message(MissionRequest.description)
async def description_recue(message: Message, state: FSMContext):
    data = await state.get_data()
    lang = data.get("language", "fr")
    description_parts = data.get("description_parts", [])
    photo_file_ids = data.get("photo_file_ids", [])
    voice_file_ids = data.get("voice_file_ids", [])
    video_note_file_ids = data.get("video_note_file_ids", [])

    if message.voice:
        voice_file_ids.append(message.voice.file_id)
        feedback = get_message("media_voice_added", lang, count=len(voice_file_ids))
    elif message.video_note:
        # Note vidéo ronde de Telegram (vidéo et son) : gardée telle quelle.
        video_note_file_ids.append(message.video_note.file_id)
        feedback = get_message("media_video_note_added", lang, count=len(video_note_file_ids))
    elif message.photo:
        photo_file_ids.append(message.photo[-1].file_id)
        feedback = get_message("media_photo_added", lang, count=len(photo_file_ids))
    elif message.text:
        description_parts.append(message.text.strip())
        feedback = get_message("media_text_added", lang)
    else:
        await message.answer(
            get_message("media_invalid", lang),
            reply_markup=clavier_fin_explication(lang),
        )
        return

    await state.update_data(
        description_parts=description_parts,
        photo_file_ids=photo_file_ids,
        voice_file_ids=voice_file_ids,
        video_note_file_ids=video_note_file_ids,
        description="\n".join(description_parts) if description_parts else "Explication envoyée en média par le client.",
        photo_file_id=json.dumps(photo_file_ids) if photo_file_ids else None,
        voice_file_id=json.dumps(voice_file_ids) if voice_file_ids else None,
    )
    await message.answer(
        f"{feedback}\n\n{get_message('media_more_or_finish', lang)}",
        reply_markup=clavier_fin_explication(lang),
    )


@router.callback_query(MissionRequest.description, F.data == "mission_media_done")
async def explication_terminee(callback: CallbackQuery, state: FSMContext):
    data = await state.get_data()
    description_parts = data.get("description_parts", [])
    photo_file_ids = data.get("photo_file_ids", [])
    voice_file_ids = data.get("voice_file_ids", [])
    video_note_file_ids = data.get("video_note_file_ids", [])

    if not description_parts and not photo_file_ids and not voice_file_ids and not video_note_file_ids:
        await callback.answer(
            get_message("media_required_alert", data.get("language", "fr")),
            show_alert=True,
        )
        return

    await state.update_data(
        description="\n".join(description_parts) if description_parts else "Explication envoyée en média par le client.",
        photo_file_id=json.dumps(photo_file_ids) if photo_file_ids else None,
        voice_file_id=json.dumps(voice_file_ids) if voice_file_ids else None,
    )
    data = await state.get_data()
    await state.clear()
    # Clé de cette demande : la même à chaque nouvel essai de confirmation,
    # le backend ne crée donc la mission qu'une fois.
    data["creation_key"] = uuid.uuid4().hex
    await state.update_data(**data)
    await callback.message.edit_text(
        format_recap(data),
        parse_mode="HTML",
        reply_markup=clavier_recapitulatif(data.get("language", "fr")),
    )
    await callback.answer()


@router.callback_query(F.data == "mission_confirmer")
async def mission_confirmer(callback: CallbackQuery, state: FSMContext):
    data = await state.get_data()
    client_lang = data.get("language", "fr")
    if not data.get("creation_key"):
        data["creation_key"] = uuid.uuid4().hex
        await state.update_data(creation_key=data["creation_key"])
    data["photo_file_ids"] = media_list(data, "photo_file_ids") or media_list(data, "photo_file_id")
    data["voice_file_ids"] = media_list(data, "voice_file_ids") or media_list(data, "voice_file_id")
    try:
        # Le backend choisit et enregistre lui-même les prestataires prévenus.
        result = await backend_client.create_mission(callback.from_user.id, data, data["creation_key"])
    except MoneyRefused as error:
        if error.code in SPECIALTY_REFUSALS:
            # Rien n'est créé : le catalogue a changé depuis sa lecture. Le
            # client choisit de nouveau (même clé : la demande corrigée n'a
            # jamais été enregistrée), le reste de sa demande est gardé.
            await catalogue.refresh(force=True)
            await state.update_data(
                specialty_code=None, mode=None, place_type=None, sheet_version=None, specialty_back_to_recap=True,
            )
            service = data["service"]
            if catalogue.specialties_of(service):
                await callback.message.edit_text(
                    get_message("choose_specialty", client_lang, service=catalogue.service_label(service, client_lang)),
                    parse_mode="HTML",
                    reply_markup=clavier_specialites(service, client_lang),
                )
                await callback.answer()
                return
            await state.update_data(specialty_back_to_recap=False)
            await _return_to_recap(callback, state, client_lang)
            return
        if error.code in DESTINATION_REFUSALS:
            # Rien n'est créé : le client renvoie le lieu, le reste de sa
            # demande est gardé (la même clé sert, la demande corrigée n'ayant
            # jamais été enregistrée).
            await callback.answer()
            await ask_mission_location(
                callback.message,
                state,
                client_lang,
                intro=get_message("destination_outside_service_area", client_lang),
                back_to_recap=True,
            )
            return
        await callback.answer(money_failure_text(0, error, client_lang, "service_unavailable"), show_alert=True)
        return
    except BackendUnavailable as error:
        # Rien n'est créé : la demande reste à l'écran, le client réessaie
        # (même clé, une seule mission même si le premier essai avait abouti).
        await callback.answer(money_failure_text(0, error, client_lang, "service_unavailable"), show_alert=True)
        return
    mission_id = result["mission"]["mission_id"]
    # Le backend a écrit l'alerte de chaque prestataire prévenu (texte,
    # photos, notes vocales et vidéo) avec la mission : il l'envoie lui-même,
    # dans la langue de chacun, une seule fois même si la demande est rejouée.
    matching_providers = result["alerted_provider_telegram_ids"]

    await state.clear()
    matching_text = (
        get_message("matching_providers_notified", client_lang, count=len(matching_providers))
        if matching_providers
        else get_message("matching_no_providers", client_lang)
    )
    await callback.message.edit_text(
        get_message(
            "mission_saved",
            client_lang,
            mission_id=mission_id,
            matching_text=matching_text,
        ),
        parse_mode="HTML",
        reply_markup=clavier_client(client_lang),
    )
    await callback.answer(get_message("toast_request_confirmed", client_lang))


@router.callback_query(F.data == "mission_annuler")
async def mission_annuler(callback: CallbackQuery, state: FSMContext):
    await state.clear()
    lang = await get_language(callback.from_user)
    await callback.message.edit_text(
        get_message("request_cancelled", lang),
        reply_markup=clavier_client(lang),
    )
    await callback.answer(get_message("toast_request_cancelled", lang))


# ── Réponse du prestataire : devis ─────────────────────────────────────────


@router.callback_query(F.data.startswith("provider_accept_"))
async def accepter_mission_prestataire(callback: CallbackQuery, state: FSMContext):
    mission_id = int(callback.data.replace("provider_accept_", "", 1))
    provider_lang = await get_language(callback.from_user)
    try:
        await backend_client.get_mission(mission_id, callback.from_user.id)
    except MoneyRefused:
        # Inconnue, ou ce prestataire n'en a pas été prévenu.
        await callback.answer(get_message("provider_mission_not_found", provider_lang), show_alert=True)
        return
    except BackendUnavailable as error:
        await callback.answer(money_failure_text(mission_id, error, provider_lang, "service_unavailable"), show_alert=True)
        return

    await state.clear()
    await state.set_state(QuoteCreation.amount)
    await state.update_data(quote_mission_id=mission_id)
    await callback.message.edit_text(
        get_message("quote_amount_prompt", provider_lang, mission_id=mission_id),
        parse_mode="HTML",
    )
    await callback.answer(get_message("toast_mission_accepted", provider_lang))


@router.message(QuoteCreation.amount)
async def devis_montant_recu(message: Message, state: FSMContext):
    lang = await get_language(message.from_user)
    raw_amount = (message.text or "").replace(",", ".").strip()
    try:
        amount = Decimal(raw_amount)
    except InvalidOperation:
        await message.answer(get_message("quote_amount_invalid", lang))
        return
    if not amount.is_finite() or amount != amount.quantize(Decimal("0.01")):
        # Au centime près : le serveur refuse un montant plus fin, jamais arrondi.
        await message.answer(get_message("quote_amount_invalid", lang))
        return

    if amount <= 0:
        await message.answer(get_message("quote_amount_positive", lang))
        return

    # Gardé en texte exact : le devis d'une ligne est envoyé tel quel au serveur.
    await state.update_data(quote_amount=str(amount.quantize(Decimal("0.01"))))
    await state.set_state(QuoteCreation.currency)
    await message.answer(
        get_message("quote_currency_prompt", lang),
        reply_markup=clavier_devises_devis(),
    )


@router.callback_query(QuoteCreation.currency, F.data.in_(["quote_currency_usd", "quote_currency_cdf"]))
async def devis_devise_recue(callback: CallbackQuery, state: FSMContext):
    lang = await get_language(callback.from_user)
    currency = "USD" if callback.data == "quote_currency_usd" else "CDF"
    await state.update_data(quote_currency=currency)
    await state.set_state(QuoteCreation.delay)
    await callback.message.edit_text(
        get_message("quote_delay_prompt", lang),
        parse_mode="HTML",
    )
    await callback.answer()


@router.message(QuoteCreation.delay)
async def devis_delai_recu(message: Message, state: FSMContext):
    lang = await get_language(message.from_user)
    raw_delay = (message.text or "").strip()
    if not raw_delay.isdigit():
        await message.answer(get_message("quote_delay_invalid", lang))
        return

    delay_hours = int(raw_delay)
    if delay_hours <= 0:
        await message.answer(get_message("quote_delay_positive", lang))
        return

    await state.update_data(quote_delay_hours=delay_hours)
    await state.set_state(QuoteCreation.message)
    await message.answer(
        get_message("quote_message_prompt", lang),
        parse_mode="HTML",
    )


@router.message(QuoteCreation.message)
async def devis_message_recu(message: Message, state: FSMContext):
    data = await state.get_data()
    provider_lang = await get_language(message.from_user)

    quote_message = (message.text or "").strip()
    if quote_message == "-":
        quote_message = ""

    try:
        result = await backend_client.create_quote(
            data["quote_mission_id"],
            message.from_user.id,
            data["quote_amount"],
            data["quote_currency"],
            data["quote_delay_hours"],
            quote_message,
            line_description=get_message("quote_line_default", provider_lang),
        )
    except BackendUnavailable as error:
        # Devis gardé : le prestataire renvoie son message quand le service répond.
        await message.answer(money_failure_text(data["quote_mission_id"], error, provider_lang, "service_unavailable"))
        return
    except MoneyRefused as error:
        await state.clear()
        await message.answer(money_failure_text(data["quote_mission_id"], error, provider_lang), reply_markup=clavier_prestataire(provider_lang))
        return
    quote_id = result["quote"]["id"]
    # Le client reçoit le devis par le backend, écrit avec le devis
    # (backend/app/evenements.py : quote_created).

    await state.clear()
    await message.answer(
        get_message("quote_sent", provider_lang, reference=f"DV-{quote_id:04d}"),
        parse_mode="HTML",
        reply_markup=clavier_prestataire(provider_lang),
    )


@router.callback_query(F.data.startswith("provider_skip_"))
async def passer_mission_prestataire(callback: CallbackQuery):
    """« Pas disponible » : le backend compte le refus (une fois par alerte)
    et met le prestataire en pause au 3e refus d'affilée."""
    mission_id = int(callback.data.replace("provider_skip_", "", 1))
    provider_lang = await get_language(callback.from_user)
    try:
        result = await backend_client.decline_alert(mission_id, callback.from_user.id)
    except (BackendUnavailable, MoneyRefused) as error:
        await callback.answer(money_failure_text(mission_id, error, provider_lang, "service_unavailable"), show_alert=True)
        return
    await callback.message.edit_text(
        get_message("provider_mission_skipped", provider_lang, mission_id=mission_id),
        parse_mode="HTML",
    )
    if result.get("paused_now"):
        await callback.bot.send_message(
            callback.from_user.id,
            get_message("provider_paused_message", provider_lang),
            parse_mode="HTML",
            reply_markup=clavier_disponibilite("paused", provider_lang),
        )

    await callback.answer(get_message("toast_mission_skipped", provider_lang))


# ── Lieu exact de la mission (prestataire payé) ─────────────────────────────


PLACE_REFUSAL_KEYS = {"destination_not_available": "place_not_available", "destination_unknown": "place_unknown"}


@router.callback_query(F.data.startswith("mission_place_"))
async def voir_lieu_mission(callback: CallbackQuery):
    """Montre le lieu exact au prestataire. C'est le backend qui décide s'il
    y a droit (mission payée, à démarrer ou en cours) ; le bot ne garde rien."""
    mission_id = int(callback.data.removeprefix("mission_place_"))
    lang = await get_language(callback.from_user)
    try:
        result = await backend_client.get_mission_destination(mission_id, callback.from_user.id)
    except MoneyRefused as error:
        key = PLACE_REFUSAL_KEYS.get(error.code)
        text = get_message(key, lang) if key else money_failure_text(mission_id, error, lang, "service_unavailable")
        await callback.answer(text, show_alert=True)
        return
    except BackendUnavailable as error:
        await callback.answer(money_failure_text(mission_id, error, lang, "service_unavailable"), show_alert=True)
        return
    destination = result["destination"]
    await callback.bot.send_location(callback.from_user.id, destination["latitude"], destination["longitude"])
    await callback.bot.send_message(
        callback.from_user.id,
        get_message("mission_place", lang, mission_id=mission_id, landmark=html.escape(destination["landmark"])),
        parse_mode="HTML",
    )
    await callback.answer()
