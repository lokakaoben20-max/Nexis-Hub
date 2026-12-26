"""Créer une mission en conversation, pas à pas (étape 5 WhatsApp).

Mêmes questions, dans le même ordre, que le bot Telegram
(telegram_bot/mission.py), pour que les mêmes réponses donnent la même
mission en base :

1. service (liste, par pages de 10 lignes au plus) ;
1b. pour un service qui a des spécialités publiées : la spécialité (ou « pas
   dans la liste », qui envoie le besoin à l'équipe, sans mission ni
   paiement), puis sur place ou à distance, puis le type de lieu ;
2. urgence (Oui / Non) ;
3. commune (liste), sur place seulement ;
4. lieu exact : bouton « Envoyer la position » de WhatsApp (ou 📎 →
   Position), puis repère écrit (pas de lieu pour une demande à distance) ;
5. devise (USD / CDF) ;
6. description, en un message écrit (les photos et vocaux ne sont pas
   encore pris en charge sur WhatsApp) ;
7. récapitulatif : Confirmer, Modifier (tout recommencer) ou Annuler.

Chaque question a « Retour » (la question d'avant) ; « Annuler » ou le mot
« menu » arrêtent tout, sans rien envoyer. Rien n'est créé avant
« Confirmer ».

Le backend décide de tout : catalogue et communes (`/api/services`), lieu
dans Kinshasa, prestataires prévenus. La demande en cours (brouillon) reste
dans l'étape de la conversation (Redis, 24 h), jamais ailleurs.

Doublons : le brouillon reçoit une `creation_key` en arrivant au
récapitulatif, la même pour chaque essai de cette demande. Un double appui
sur « Confirmer » (deux messages) ne crée donc qu'une mission, et le même
message rejoué par Meta rend la même réponse (clé d'idempotence = wamid).
"""

from __future__ import annotations

import logging
import uuid

from messages import get_message
from whatsapp_bot import meta
from whatsapp_bot.backend import Refused

logger = logging.getLogger(__name__)

# Étapes (gardées dans Redis avec le brouillon).
PREFIX = "mission:"
SERVICE = PREFIX + "service"
URGENT = PREFIX + "urgent"
COMMUNE = PREFIX + "commune"
LOCATION = PREFIX + "location"
LANDMARK = PREFIX + "landmark"
CURRENCY = PREFIX + "currency"
DESCRIPTION = PREFIX + "description"
RECAP = PREFIX + "recap"
TERMS = PREFIX + "terms"
SPECIALTY = PREFIX + "specialty"
MODE = PREFIX + "mode"
PLACE = PREFIX + "place"
MISSING_NAME = PREFIX + "missing_name"
MISSING_DESCRIPTION = PREFIX + "missing_description"
SHEETS = PREFIX + "sheets"
SHEET = PREFIX + "sheet"
# « Retour » mène à la question d'avant (`_previous` pour celles qui
# dépendent de la spécialité choisie).
PREVIOUS = {
    SPECIALTY: SERVICE, MODE: SPECIALTY, COMMUNE: URGENT, LOCATION: COMMUNE, LANDMARK: LOCATION,
    DESCRIPTION: CURRENCY, MISSING_NAME: SPECIALTY, MISSING_DESCRIPTION: MISSING_NAME,
    SHEETS: SPECIALTY, SHEET: SHEETS,
}

# Identifiants des boutons et lignes.
SERVICE_ROW = "svc:"
COMMUNE_ROW = "com:"
PAGE_ROW = "page:"
SPECIALTY_ROW = "spc:"
PLACE_ROW = "plc:"
MISSING_ROW = "m:spc_missing"
SHEETS_ROW = "m:sheets"
SHEET_ROW = "inf:"
MODE_BUTTON = "m:mode:"
URGENT_YES = "m:urgent:yes"
URGENT_NO = "m:urgent:no"
CURRENCY_BUTTON = "m:cur:"
BACK = "m:back"
CANCEL = "m:cancel"
CONFIRM = "m:confirm"
EDIT = "m:edit"
TERMS_ACCEPT = "m:terms:accept"
TERMS_DECLINE = "m:terms:decline"

CURRENCIES = ("USD", "CDF")
# Façons d'intervenir (backend, models.MISSION_MODES) et types de bâtiment :
# le client les voit tous, site industriel compris (Ben, 04/12).
ON_SITE = "sur_place"
REMOTE = "a_distance"
MODES = (ON_SITE, REMOTE)
CLIENT_PLACE_TYPES = ("house", "apartment", "office", "shop", "industrial_site")
# Mêmes bornes que le backend (ClientRequestPayload, crud.MIN_CLIENT_REQUEST_LENGTH).
MIN_SPECIALTY_NAME_LENGTH = 2
MAX_SPECIALTY_NAME_LENGTH = 100
MIN_NEED_LENGTH = 10
MAX_NEED_LENGTH = 1000
# Mêmes bornes que le backend (crud.MIN_LANDMARK_LENGTH / MAX_…, et la
# description de MissionCreatePayload), qui reste seul juge.
MIN_LANDMARK_LENGTH = 3
MAX_LANDMARK_LENGTH = 300
MIN_DESCRIPTION_LENGTH = 3
MAX_DESCRIPTION_LENGTH = 4000
# Mot qui arrête la demande en cours, à n'importe quelle étape.
STOP_WORDS = frozenset({"menu", "annuler", "cancel", "kanga"})

# Refus du backend à la confirmation.
DESTINATION_REFUSALS = frozenset({"destination_outside_service_area", "invalid_destination"})
CATALOGUE_REFUSALS = frozenset({"invalid_mission", "service_not_requestable"})
TERMS_REFUSALS = frozenset({"terms_not_accepted", "terms_version_outdated", "terms_version_not_found"})
# La spécialité choisie n'est plus (ou pas encore) celle du catalogue publié :
# la personne choisit de nouveau, le reste de sa demande est gardé.
SPECIALTY_REFUSALS = frozenset({"specialty_required", "invalid_specialty", "mode_not_offered", "sheet_version_outdated"})


def text(key: str, lang: str, **values) -> str:
    return get_message(key, lang, **values)


def is_mission_step(state: dict) -> bool:
    return str(state.get("step") or "").startswith(PREFIX)


def _cut(value: str, limit: int) -> str:
    return value if len(value) <= limit else value[: limit - 1] + "…"


class MissionFlow:
    """`conversation` : pour le menu et les écrans de conditions, communs au
    reste du service (conversation.Conversation)."""

    def __init__(self, conversation) -> None:
        self.conversation = conversation
        self.backend = conversation.backend

    # --- Entrée ------------------------------------------------------------------

    async def start(self, message: meta.Incoming, lang: str) -> tuple[list, dict]:
        return await self._ask(SERVICE, message.bsuid, lang, {"draft": {}})

    async def handle(self, message: meta.Incoming, state: dict, lang: str, name: str) -> tuple[list, dict]:
        """Message reçu pendant une demande. Rend (messages, étape)."""
        step = state.get("step")
        choice = message.choice if message.kind == meta.CHOICE else None
        typed = " ".join((message.text or "").split()) if message.kind == meta.TEXT else None

        if choice == CANCEL or (typed is not None and typed.lower() in STOP_WORDS):
            return [meta.Text(text("wa_request_cancelled", lang)), self.conversation._menu(lang, name)], {}
        # Reprise des conversations Redis ouvertes avant le correctif.
        if step in (COMMUNE, LOCATION, LANDMARK) and (state.get("draft") or {}).get("mode") == REMOTE:
            return await self._ask(CURRENCY, message.bsuid, lang, _without_location(state))
        if choice == BACK:
            target = _previous(step, state)
            if target is not None:
                return await self._ask(target, message.bsuid, lang, state)

        handler = {
            SERVICE: self._on_service,
            SPECIALTY: self._on_specialty,
            MODE: self._on_mode,
            PLACE: self._on_place,
            SHEETS: self._on_sheets,
            SHEET: self._on_sheet,
            MISSING_NAME: self._on_missing_name,
            MISSING_DESCRIPTION: self._on_missing_description,
            URGENT: self._on_urgent,
            COMMUNE: self._on_commune,
            LOCATION: self._on_location,
            LANDMARK: self._on_landmark,
            CURRENCY: self._on_currency,
            DESCRIPTION: self._on_description,
            RECAP: self._on_recap,
            TERMS: self._on_terms,
        }.get(step)
        if handler is None:
            return await self.start(message, lang)
        answer = await handler(message, state, lang, name, choice, typed)
        if answer is not None:
            return answer
        # Pas une réponse à la question en cours : on la repose.
        intro = []
        if message.kind == meta.MEDIA:
            intro = [meta.Text(text("wa_description_text_only" if step == DESCRIPTION else "wa_media_refused", lang))]
        messages, state = await self._ask(step, message.bsuid, lang, state)
        return intro + messages, state

    # --- Réponses, étape par étape ----------------------------------------------------

    async def _on_service(self, message, state, lang, name, choice, typed):
        if choice and choice.startswith(PAGE_ROW):
            return await self._ask(SERVICE, message.bsuid, lang, state, page=_page(choice))
        if not (choice and choice.startswith(SERVICE_ROW)):
            return None
        catalogue = await self.backend.services(message.bsuid)
        key = choice[len(SERVICE_ROW) :]
        if key not in _requestable(catalogue):
            return await self._catalogue_changed(message, lang)
        draft = {"service": key, "service_name": _service_name(catalogue, key, lang)}
        if _specialties(catalogue, key):
            # Seuls les prestataires de la spécialité choisie seront prévenus.
            return await self._ask(SPECIALTY, message.bsuid, lang, {"draft": draft})
        return await self._ask(URGENT, message.bsuid, lang, {"draft": draft})

    async def _on_specialty(self, message, state, lang, name, choice, typed):
        if choice == MISSING_ROW:
            return await self._ask(MISSING_NAME, message.bsuid, lang, state)
        if choice == SHEETS_ROW:
            return await self._ask(SHEETS, message.bsuid, lang, state)
        if choice and choice.startswith(PAGE_ROW):
            return await self._ask(SPECIALTY, message.bsuid, lang, state, page=_page(choice))
        if not (choice and choice.startswith(SPECIALTY_ROW)):
            return None
        return await self._specialty_chosen(message, state, lang, choice[len(SPECIALTY_ROW) :])

    async def _on_sheets(self, message, state, lang, name, choice, typed):
        if choice and choice.startswith(PAGE_ROW):
            return await self._ask(SHEETS, message.bsuid, lang, state, page=_page(choice))
        if not (choice and choice.startswith(SHEET_ROW)):
            return None
        return await self._ask(SHEET, message.bsuid, lang, {**state, "sheet_code": choice[len(SHEET_ROW) :]})

    async def _on_sheet(self, message, state, lang, name, choice, typed):
        if choice != f"{SPECIALTY_ROW}{state.get('sheet_code')}":
            return None
        return await self._specialty_chosen(message, state, lang, state["sheet_code"])

    async def _specialty_chosen(self, message, state, lang, code):
        draft = state.get("draft") or {}
        catalogue = await self.backend.services(message.bsuid)
        item = _specialty(catalogue, draft.get("service"), code)
        if item is None:
            # Spécialité retirée entre-temps : la liste à jour est remontrée.
            messages, state = await self._ask(SPECIALTY, message.bsuid, lang, state)
            return [meta.Text(text("wa_specialty_changed", lang)), *messages], state
        state = _with(
            state, specialty_code=item["code"], specialty_name=_name(item, lang), specialty_modes=item["modes"],
            mode=None, place_type=None,
            # Version de la fiche « i » que le client a pu lire : la demande
            # en garde la copie.
            sheet_version=(item.get("sheet") or {}).get("version"),
        )
        if len(item["modes"]) > 1:
            return await self._ask(MODE, message.bsuid, lang, state)
        return await self._mode_chosen(message, state, lang, item["modes"][0])

    async def _on_mode(self, message, state, lang, name, choice, typed):
        draft = state.get("draft") or {}
        mode = choice[len(MODE_BUTTON) :] if choice and choice.startswith(MODE_BUTTON) else None
        if mode not in (draft.get("specialty_modes") or ()):
            return None
        return await self._mode_chosen(message, state, lang, mode)

    async def _mode_chosen(self, message, state, lang, mode):
        state = _with(state, mode=mode)
        if mode == ON_SITE:
            return await self._ask(PLACE, message.bsuid, lang, state)
        # À distance : personne ne se déplace, aucun lieu n'est demandé ni gardé.
        return await self._after_intervention(message, _without_location(state), lang)

    async def _on_place(self, message, state, lang, name, choice, typed):
        draft = state.get("draft") or {}
        place = choice[len(PLACE_ROW) :] if choice and choice.startswith(PLACE_ROW) else None
        if place not in CLIENT_PLACE_TYPES or draft.get("mode") != ON_SITE:
            return None
        return await self._after_intervention(message, _with(state, place_type=place), lang)

    async def _after_intervention(self, message, state, lang):
        """Suite normale (urgence), ou retour au récapitulatif quand la
        spécialité a été choisie de nouveau après un refus du backend."""
        if not state.get("specialty_back_to_recap"):
            return await self._ask(URGENT, message.bsuid, lang, state)
        state = {**state, "specialty_back_to_recap": False}
        draft = state.get("draft") or {}
        if draft.get("mode") != REMOTE and not draft.get("commune"):
            return await self._ask(COMMUNE, message.bsuid, lang, {**state, "back_to_recap": True})
        if draft.get("mode") != REMOTE and not draft.get("landmark"):
            return await self._ask(LOCATION, message.bsuid, lang, {**state, "back_to_recap": True})
        return await self._ask(RECAP, message.bsuid, lang, state)

    async def _on_missing_name(self, message, state, lang, name, choice, typed):
        if typed is None:
            return None
        if not MIN_SPECIALTY_NAME_LENGTH <= len(typed) <= MAX_SPECIALTY_NAME_LENGTH:
            return [meta.Text(text("missing_specialty_name_invalid", lang))], state
        return await self._ask(MISSING_DESCRIPTION, message.bsuid, lang, _with(state, requested_specialty=typed))

    async def _on_missing_description(self, message, state, lang, name, choice, typed):
        if typed is None:
            return None
        if not MIN_NEED_LENGTH <= len(typed) <= MAX_NEED_LENGTH:
            return [meta.Text(text("client_need_invalid", lang))], state
        draft = state.get("draft") or {}
        try:
            # Clé = ce message : renvoyé par Meta, il rend le même besoin.
            answer = await self.backend.report_missing_specialty(
                message.bsuid, message.message_id,
                service_key=draft["service"], requested_specialty=draft["requested_specialty"], description=typed,
            )
        except Refused as refusal:
            if refusal.code in TERMS_REFUSALS:
                return await self._show_terms(message, state, lang, back_to=MISSING_DESCRIPTION)
            return self.conversation._refused(refusal, lang, state).as_pair()
        reference = f"BES-{int(answer['client_request']['id']):04d}"
        return [meta.Text(text("wa_missing_specialty_sent", lang, reference=reference)), self.conversation._menu(lang, name)], {}

    async def _on_urgent(self, message, state, lang, name, choice, typed):
        if choice not in (URGENT_YES, URGENT_NO):
            return None
        state = _with(state, urgent=choice == URGENT_YES)
        if state["draft"].get("mode") == REMOTE:
            return await self._ask(CURRENCY, message.bsuid, lang, _without_location(state))
        return await self._ask(COMMUNE, message.bsuid, lang, state)

    async def _on_commune(self, message, state, lang, name, choice, typed):
        if choice and choice.startswith(PAGE_ROW):
            return await self._ask(COMMUNE, message.bsuid, lang, state, page=_page(choice))
        if not (choice and choice.startswith(COMMUNE_ROW)):
            return None
        commune = choice[len(COMMUNE_ROW) :]
        catalogue = await self.backend.services(message.bsuid)
        if commune not in (catalogue.get("communes") or []):
            return await self._catalogue_changed(message, lang)
        state = _with(state, commune=commune)
        return await self._ask(LOCATION, message.bsuid, lang, state)

    async def _on_location(self, message, state, lang, name, choice, typed):
        if message.kind != meta.LOCATION:
            if message.kind in (meta.TEXT, meta.MEDIA):
                return [meta.Text(text("wa_location_required", lang)), *self._location_prompt(lang)], state
            return None
        # Seul le point envoyé compte : une position en direct n'est pas
        # suivie (le client n'est jamais localisé en continu).
        state = _with(state, latitude=message.latitude, longitude=message.longitude)
        return await self._ask(LANDMARK, message.bsuid, lang, state)

    async def _on_landmark(self, message, state, lang, name, choice, typed):
        if typed is None:
            return None
        if not MIN_LANDMARK_LENGTH <= len(typed) <= MAX_LANDMARK_LENGTH:
            return [meta.Text(text("wa_landmark_invalid", lang))], state
        state = _with(state, landmark=typed)
        if state.get("back_to_recap"):
            # Lieu corrigé après un refus : le reste de la demande est gardé.
            return await self._ask(RECAP, message.bsuid, lang, {**state, "back_to_recap": False})
        return await self._ask(CURRENCY, message.bsuid, lang, state)

    async def _on_currency(self, message, state, lang, name, choice, typed):
        if not (choice and choice.startswith(CURRENCY_BUTTON)) or choice[len(CURRENCY_BUTTON) :] not in CURRENCIES:
            return None
        return await self._ask(DESCRIPTION, message.bsuid, lang, _with(state, currency=choice[len(CURRENCY_BUTTON) :]))

    async def _on_description(self, message, state, lang, name, choice, typed):
        if message.kind != meta.TEXT:
            return None
        description = (message.text or "").strip()
        if not MIN_DESCRIPTION_LENGTH <= len(description) <= MAX_DESCRIPTION_LENGTH:
            return [meta.Text(text("wa_description_invalid", lang))], state
        return await self._ask(RECAP, message.bsuid, lang, _with(state, description=description))

    async def _on_recap(self, message, state, lang, name, choice, typed):
        if choice == EDIT:
            return await self.start(message, lang)
        if choice != CONFIRM:
            return None
        return await self._confirm(message, state, lang, name)

    async def _on_terms(self, message, state, lang, name, choice, typed):
        if choice == TERMS_DECLINE:
            return [meta.Text(text("wa_terms_update_declined", lang)), self.conversation._menu(lang, name)], {}
        if choice != TERMS_ACCEPT:
            return None
        try:
            await self.backend.accept_terms(message.bsuid, message.message_id, role="client", documents=state.get("documents") or [])
        except Refused as refusal:
            if refusal.code in TERMS_REFUSALS:
                return await self._show_terms(message, state, lang, changed=True)
            return self.conversation._refused(refusal, lang, state).as_pair()
        # Accepté : la personne relit et confirme sa demande (nouveau message,
        # donc nouvelle clé d'idempotence pour la création), ou renvoie le
        # besoin destiné à l'équipe.
        back_to = state.get("terms_back_to") or RECAP
        kept = {key: value for key, value in state.items() if key not in ("documents", "terms_back_to")}
        return await self._ask(back_to, message.bsuid, lang, kept)

    # --- Confirmation -----------------------------------------------------------------

    async def _confirm(self, message, state, lang, name):
        draft = state.get("draft") or {}
        try:
            request = {
                "creation_key": draft["creation_key"],
                "service": draft["service"],
                "currency": draft["currency"],
                "description": draft["description"],
                "urgent": bool(draft["urgent"]),
            }
            if draft.get("specialty_code"):
                request.update(specialty_code=draft["specialty_code"], mode=draft["mode"])
                if draft.get("sheet_version"):
                    request["sheet_version"] = draft["sheet_version"]
            # À distance, ne jamais envoyer de localisation, même si un ancien
            # brouillon contient encore une commune, un bâtiment ou un repère.
            if draft.get("mode") != REMOTE:
                request["commune"] = draft["commune"]
                if draft.get("place_type"):
                    request["place_type"] = draft["place_type"]
                request["destination"] = {"latitude": draft["latitude"], "longitude": draft["longitude"], "landmark": draft["landmark"]}
        except KeyError:
            # Brouillon incomplet (ancienne version du service) : on recommence.
            return await self.start(message, lang)
        try:
            answer = await self.backend.create_mission(message.bsuid, message.message_id, request)
        except Refused as refusal:
            if refusal.code in DESTINATION_REFUSALS and draft.get("mode") != REMOTE:
                # Rien n'est créé : le client renvoie le lieu, le reste est gardé.
                messages, state = await self._ask(LOCATION, message.bsuid, lang, {**state, "back_to_recap": True})
                return [meta.Text(text("wa_destination_refused", lang)), *messages], state
            if refusal.code in SPECIALTY_REFUSALS:
                return await self._specialty_changed(message, state, lang)
            if refusal.code in CATALOGUE_REFUSALS:
                return await self._catalogue_changed(message, lang)
            if refusal.code in TERMS_REFUSALS:
                return await self._show_terms(message, state, lang)
            return self.conversation._refused(refusal, lang, state).as_pair()
        mission = answer.get("mission") or {}
        count = int(answer.get("alerted_provider_count") or 0)
        matching = text("wa_matching_notified", lang, count=count) if count else text("wa_matching_none", lang)
        saved = text("wa_mission_saved", lang, reference=f"NXH-{int(mission['mission_id']):04d}", matching=matching)
        return [meta.Text(saved), self.conversation._menu(lang, name)], {}

    async def _specialty_changed(self, message, state, lang):
        """Rien n'est créé : le catalogue a changé depuis le choix. La
        personne choisit de nouveau ; la commune, le lieu et la description
        sont gardés (même clé : la demande refusée n'a jamais été enregistrée)."""
        state = {**_with(state, specialty_code=None, specialty_name=None, specialty_modes=None, mode=None, place_type=None,
                         sheet_version=None),
                 "specialty_back_to_recap": True}
        catalogue = await self.backend.services(message.bsuid)
        if _specialties(catalogue, (state.get("draft") or {}).get("service")):
            messages, state = await self._ask(SPECIALTY, message.bsuid, lang, state)
        else:
            messages, state = await self._after_intervention(message, state, lang)
        return [meta.Text(text("wa_specialty_changed", lang)), *messages], state

    async def _show_terms(self, message, state, lang, changed: bool = False, back_to: str = RECAP):
        status = await self.backend.terms(message.bsuid)
        documents = [
            {"document_key": item["document_key"], "version": item["version"]}
            for item in (status.get("by_role", {}).get("client") or [])
        ]
        if not documents:
            return [meta.Text(text("terms_unavailable", lang))], {}
        messages = [meta.Text(text("wa_terms_changed", lang))] if changed else []
        messages += await self.conversation._terms_texts(documents, lang)
        listed = "\n".join(self.conversation._document_line(item, lang) for item in documents)
        messages.append(
            meta.Buttons(
                body=text("wa_terms_update", lang, documents=listed),
                buttons=((TERMS_ACCEPT, text("wa_btn_accept", lang)), (TERMS_DECLINE, text("wa_btn_decline", lang))),
            )
        )
        return messages, {**state, "step": TERMS, "documents": documents, "terms_back_to": back_to}

    async def _catalogue_changed(self, message, lang):
        messages, state = await self.start(message, lang)
        return [meta.Text(text("wa_catalogue_changed", lang)), *messages], state

    # --- Questions --------------------------------------------------------------------

    async def _ask(self, step: str, bsuid: str, lang: str, state: dict, page: int = 0) -> tuple[list, dict]:
        """Pose la question de `step` et rend l'étape à garder."""
        state = {**state, "step": step}
        draft = state.get("draft") or {}
        if step == SERVICE:
            catalogue = await self.backend.services(bsuid)
            rows = [
                (f"{SERVICE_ROW}{item['key']}", _cut(_label(item, lang), meta.MAX_ROW_TITLE), "")
                for item in catalogue.get("services") or []
                if item["key"] in _requestable(catalogue)
            ]
            if not rows:
                return [meta.Text(text("wa_no_services", lang))], {}
            extra = ((CANCEL, text("wa_row_cancel", lang), ""),)
            return [_list(text("wa_choose_service", lang), text("wa_list_services", lang), rows, extra, page, lang)], state
        if step == SPECIALTY:
            catalogue = await self.backend.services(bsuid)
            specialties = _specialties(catalogue, draft.get("service"))
            if not specialties:
                # Le service n'a plus de spécialité : la demande part sans.
                return await self._ask(URGENT, bsuid, lang, _with(state, specialty_code=None, mode=None, place_type=None))
            rows = []
            for item in specialties:
                label = _name(item, lang)
                detail = _cut(label, meta.MAX_ROW_DESCRIPTION) if len(label) > meta.MAX_ROW_TITLE else ""
                rows.append((f"{SPECIALTY_ROW}{item['code']}", _cut(label, meta.MAX_ROW_TITLE), detail))
            extra = ((MISSING_ROW, text("wa_row_missing_specialty", lang), ""), (BACK, text("wa_row_back", lang), ""))
            if any(item.get("sheet") for item in specialties):
                extra = ((SHEETS_ROW, text("wa_row_specialty_info", lang), ""), *extra)
            body = text("wa_choose_specialty", lang, service=draft.get("service_name") or "")
            return [_list(body, text("wa_list_specialties", lang), rows, extra, page, lang)], state
        if step == SHEETS:
            catalogue = await self.backend.services(bsuid)
            rows = []
            for item in _specialties(catalogue, draft.get("service")):
                if item.get("sheet"):
                    label = _name(item, lang)
                    detail = _cut(label, meta.MAX_ROW_DESCRIPTION) if len(label) > meta.MAX_ROW_TITLE else ""
                    rows.append((f"{SHEET_ROW}{item['code']}", _cut(f"ℹ️ {label}", meta.MAX_ROW_TITLE), detail))
            if not rows:
                return await self._ask(SPECIALTY, bsuid, lang, state)
            extra = ((BACK, text("wa_row_back", lang), ""),)
            return [_list(text("wa_specialty_info_choose", lang), text("wa_list_specialty_sheets", lang), rows, extra, page, lang)], state
        if step == SHEET:
            catalogue = await self.backend.services(bsuid)
            item = _specialty(catalogue, draft.get("service"), state.get("sheet_code") or "")
            sheet = _sheet_text(item, lang) if item is not None else None
            if sheet is None:
                # Fiche retirée entre-temps : la liste à jour.
                return await self._ask(SPECIALTY, bsuid, lang, state)
            buttons = ((f"{SPECIALTY_ROW}{item['code']}", text("wa_btn_choose_specialty", lang)), (BACK, text("wa_btn_back", lang)))
            return [meta.Text(sheet), meta.Buttons(body=text("wa_specialty_sheet_actions", lang), buttons=buttons)], state
        if step == MODE:
            buttons = (
                (f"{MODE_BUTTON}{ON_SITE}", text("wa_btn_on_site", lang)),
                (f"{MODE_BUTTON}{REMOTE}", text("wa_btn_remote", lang)),
                (BACK, text("wa_btn_back", lang)),
            )
            return [meta.Buttons(body=text("wa_choose_mode", lang, specialty=draft.get("specialty_name") or ""), buttons=buttons)], state
        if step == PLACE:
            rows = [
                (f"{PLACE_ROW}{place}", text(f"button_place_{place}", lang), text(f"place_example_{place}", lang))
                for place in CLIENT_PLACE_TYPES
            ]
            extra = ((BACK, text("wa_row_back", lang), ""), (CANCEL, text("wa_row_cancel", lang), ""))
            return [_list(text("wa_choose_place", lang), text("wa_list_places", lang), rows, extra, page, lang)], state
        if step == MISSING_NAME:
            return [_with_controls(text("wa_missing_specialty_name", lang), lang)], state
        if step == MISSING_DESCRIPTION:
            return [_with_controls(text("wa_missing_specialty_describe", lang), lang)], state
        if step == URGENT:
            body = text("wa_is_urgent", lang, service=draft.get("service_name") or "")
            buttons = ((URGENT_YES, text("wa_btn_yes", lang)), (URGENT_NO, text("wa_btn_no", lang)), (BACK, text("wa_btn_back", lang)))
            return [meta.Buttons(body=body, buttons=buttons)], state
        if step == COMMUNE:
            catalogue = await self.backend.services(bsuid)
            rows = [(f"{COMMUNE_ROW}{name}", _cut(name, meta.MAX_ROW_TITLE), "") for name in catalogue.get("communes") or []]
            extra = ((BACK, text("wa_row_back", lang), ""),)
            return [_list(text("wa_choose_commune", lang), text("wa_list_communes", lang), rows, extra, page, lang)], state
        if step == LOCATION:
            return self._location_prompt(lang), state
        if step == LANDMARK:
            return [_with_controls(text("wa_ask_landmark", lang), lang)], state
        if step == CURRENCY:
            buttons = tuple((f"{CURRENCY_BUTTON}{code}", code) for code in CURRENCIES) + ((BACK, text("wa_btn_back", lang)),)
            return [meta.Buttons(body=text("wa_choose_currency", lang), buttons=buttons)], state
        if step == DESCRIPTION:
            return [_with_controls(text("wa_describe", lang), lang)], state
        if step == RECAP:
            if not draft.get("creation_key"):
                # La même clé pour chaque essai de cette demande.
                state = _with(state, creation_key=uuid.uuid4().hex)
                draft = state["draft"]
            buttons = ((CONFIRM, text("wa_btn_confirm", lang)), (EDIT, text("wa_btn_edit", lang)), (CANCEL, text("wa_btn_cancel", lang)))
            return [meta.Buttons(body=_summary(draft, lang), buttons=buttons)], state
        raise ValueError(f"Étape inconnue : {step}")

    def _location_prompt(self, lang: str) -> list:
        return [meta.LocationRequest(text("wa_ask_location", lang)), _with_controls(text("wa_step_controls", lang), lang)]


# --- Aides ------------------------------------------------------------------------------


def _previous(step: str, state: dict) -> str | None:
    """Question d'avant : elle dépend de la spécialité choisie (sur place ou
    à distance, un ou deux modes)."""
    draft = state.get("draft") or {}
    several_modes = len(draft.get("specialty_modes") or ()) > 1
    if step == COMMUNE and state.get("back_to_recap") and draft.get("specialty_code"):
        return PLACE
    if step == LOCATION and state.get("back_to_recap"):
        return RECAP if draft.get("landmark") else COMMUNE
    if step == URGENT:
        if not draft.get("specialty_code"):
            return SERVICE
        if draft.get("mode") == ON_SITE:
            return PLACE
        return MODE if several_modes else SPECIALTY
    if step == PLACE:
        return MODE if several_modes else SPECIALTY
    if step == CURRENCY:
        return URGENT if draft.get("mode") == REMOTE else LANDMARK
    return PREVIOUS.get(step)


def _specialties(catalogue: dict, service: str | None) -> list[dict]:
    """Spécialités publiées du service. Une spécialité dont le service ne
    connaît pas un mode n'est pas proposée (elle ne pourrait pas être demandée)."""
    item = next((item for item in catalogue.get("services") or [] if item["key"] == service), None)
    if item is None:
        return []
    return [
        {**specialty, "modes": [mode for mode in MODES if mode in specialty["modes"]]}
        for specialty in item.get("specialties") or []
        if specialty.get("modes") and set(specialty["modes"]) <= set(MODES)
    ]


def _sheet_text(item: dict, lang: str) -> str | None:
    """Fiche « i » de la spécialité dans la langue de la personne (français
    tant que la sienne n'est pas publiée), ou None."""
    sheet = item.get("sheet") or {}
    content = sheet.get("content") or {}
    texts = content.get(lang) or content.get("fr")
    if not texts:
        return None
    excluded = texts.get("excluded") or []
    body = text(
        "wa_specialty_sheet", lang,
        name=_name(item, lang),
        description=texts["description"],
        included="\n".join(f"✔️ {entry}" for entry in texts["included"]),
        excluded_block=text(
            "wa_specialty_sheet_excluded", lang, excluded="\n".join(f"✖️ {entry}" for entry in excluded),
        ) if excluded else "",
    )
    return _cut(body, meta.MAX_TEXT_BODY)


def _specialty(catalogue: dict, service: str | None, code: str) -> dict | None:
    return next((item for item in _specialties(catalogue, service) if item["code"] == code), None)


def _name(item: dict, lang: str) -> str:
    names = item.get("names") or {}
    return names.get(lang) or names.get("fr") or item.get("code") or item["key"]


def _with(state: dict, **values) -> dict:
    return {**state, "draft": {**(state.get("draft") or {}), **values}}


def _without_location(state: dict) -> dict:
    return _with(state, commune=None, place_type=None, latitude=None, longitude=None, landmark=None)


def _page(choice: str) -> int:
    value = choice[len(PAGE_ROW) :]
    return int(value) if value.isdecimal() else 0


def _requestable(catalogue: dict) -> set[str]:
    excluded = set(catalogue.get("client_excluded_services") or [])
    return {item["key"] for item in catalogue.get("services") or []} - excluded


def _label(item: dict, lang: str) -> str:
    names = item.get("names") or {}
    name = names.get(lang) or names.get("fr") or item["key"]
    return f"{item['icon']} {name}" if item.get("icon") else name


def _service_name(catalogue: dict, key: str, lang: str) -> str:
    item = next(item for item in catalogue.get("services") or [] if item["key"] == key)
    names = item.get("names") or {}
    return names.get(lang) or names.get("fr") or key


def _list(body: str, button: str, rows: list, extra: tuple, page: int, lang: str) -> meta.Menu:
    """Liste de 10 lignes au plus : les choix de la page, une ligne « Plus de
    choix » s'il en reste (la dernière page revient à la première), puis
    `extra` (Retour, Annuler)."""
    capacity = meta.MAX_LIST_ROWS - len(extra)
    if len(rows) <= capacity:
        shown = list(rows)
    else:
        per_page = capacity - 1
        pages = -(-len(rows) // per_page)
        page = page % pages
        shown = rows[page * per_page : (page + 1) * per_page]
        shown.append((f"{PAGE_ROW}{(page + 1) % pages}", text("wa_row_more", lang), ""))
    return meta.Menu(body=body, button=button, rows=tuple(shown) + tuple(extra))


def _with_controls(body: str, lang: str) -> meta.Buttons:
    return meta.Buttons(body=body, buttons=((BACK, text("wa_btn_back", lang)), (CANCEL, text("wa_btn_cancel", lang))))


def _summary(draft: dict, lang: str) -> str:
    """Récapitulatif dans la limite d'un message à boutons : la description
    est raccourcie à l'écran si besoin (elle part entière au backend)."""
    yes_no = text("wa_btn_yes" if draft.get("urgent") else "wa_btn_no", lang)

    def render(description: str) -> str:
        if draft.get("specialty_code"):
            remote = draft.get("mode") == REMOTE
            return text(
                "wa_mission_summary_specialty",
                lang,
                service=draft.get("service_name") or "",
                specialty=draft.get("specialty_name") or "",
                intervention=text("mission_intervention_remote" if remote else f"mission_intervention_{draft.get('place_type')}", lang),
                urgent=yes_no,
                commune_line="" if remote else text("wa_summary_commune_line", lang, commune=draft.get("commune") or ""),
                landmark_line="" if remote else text("wa_summary_landmark_line", lang, landmark=draft.get("landmark") or ""),
                currency=draft.get("currency") or "",
                description=description,
            )
        return text(
            "wa_mission_summary",
            lang,
            service=draft.get("service_name") or "",
            urgent=yes_no,
            commune=draft.get("commune") or "",
            landmark=draft.get("landmark") or "",
            currency=draft.get("currency") or "",
            description=description,
        )

    description = draft.get("description") or ""
    room = meta.MAX_INTERACTIVE_BODY - len(render(""))
    return render(description if len(description) <= room else _cut(description, max(room, 1)))
