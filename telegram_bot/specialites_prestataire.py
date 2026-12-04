"""Choix des spécialités d'un prestataire dans le bot Telegram (Ben, 04/12).

Un écran par service qui a des spécialités publiées : le prestataire coche
ses spécialités, puis comment il travaille (sur place, à distance) et, sur
place, dans quels types de lieu. Il ne reçoit ensuite que les demandes qui
correspondent (backend, profils.eligible_providers).

Ce module ne fait que les calculs et l'affichage ; les étapes (inscription,
modification) sont dans `registration.py`. Le backend reste seul juge
(profils.set_provider_specialties) : ce qui est vérifié ici évite seulement
d'envoyer un choix qu'il refusera.
"""

from aiogram.utils.keyboard import InlineKeyboardBuilder

from messages import get_message
from telegram_bot import catalogue

SPECIALTY = "pspec:"
MODE = "pmode:"
PLACE = "pplace:"
DONE = "pspec_done"
# Fiches « i » : la liste des spécialités qui en ont, une fiche, le retour.
INFO = "pspec_info"
SHEET = "psheet:"
BACK = "pspec_back"

# Erreurs du backend sur les spécialités envoyées : le catalogue a changé
# depuis sa lecture, le prestataire revoit ses choix.
REFUSALS = {
    "provider_specialty_required",
    "provider_specialty_unavailable",
    "provider_specialty_modes_invalid",
    "provider_specialty_places_invalid",
    "provider_specialty_invalid_selection",
}

MODE_BUTTONS = {catalogue.ON_SITE: "button_mode_on_site", catalogue.REMOTE: "button_mode_remote"}


def services_with_specialties(services) -> list[str]:
    """Services du prestataire, dans l'ordre du catalogue, qui ont des
    spécialités publiées : un écran pour chacun."""
    chosen = set(services)
    return [key for key in catalogue.SERVICES if key in chosen and catalogue.specialties_of(key)]


def empty_choice() -> dict:
    return {"codes": [], "modes": [], "places": []}


def from_saved(saved: list[dict], services) -> dict[str, dict]:
    """Choix déjà enregistrés (profil du backend), pour les montrer cochés.
    Une spécialité retirée du catalogue n'est pas reprise."""
    choices = {}
    for service in services_with_specialties(services):
        rows = [
            row for row in saved
            if row["service_key"] == service and catalogue.specialty(service, row["specialty_code"]) is not None
        ]
        modes = {mode for row in rows for mode in row["modes"]}
        places = {place for row in rows for place in row["place_types"]}
        choices[service] = {
            "codes": [row["specialty_code"] for row in rows],
            "modes": [mode for mode in catalogue.MODES if mode in modes],
            "places": [place for place in catalogue.PROVIDER_PLACE_TYPES if place in places],
        }
    return choices


def kept(choices: dict, services) -> dict[str, dict]:
    """Choix en cours, sans ce que le catalogue relu ne propose plus."""
    result = {}
    for service in services_with_specialties(services):
        choice = choices.get(service) or empty_choice()
        result[service] = {
            "codes": [code for code in choice["codes"] if catalogue.specialty(service, code) is not None],
            "modes": list(choice["modes"]),
            "places": list(choice["places"]),
        }
    return result


def toggle(service: str, choice: dict, data: str) -> dict | None:
    """Coche ou décoche un bouton ; None pour un bouton qui ne vaut plus
    (ancien message, spécialité retirée)."""
    if data.startswith(SPECIALTY):
        key, value = "codes", data.removeprefix(SPECIALTY)
        if catalogue.specialty(service, value) is None:
            return None
    elif data.startswith(MODE):
        key, value = "modes", data.removeprefix(MODE)
        if value not in catalogue.MODES:
            return None
    elif data.startswith(PLACE):
        key, value = "places", data.removeprefix(PLACE)
        if value not in catalogue.PROVIDER_PLACE_TYPES or catalogue.ON_SITE not in choice["modes"]:
            return None
    else:
        return None
    values = [item for item in choice[key] if item != value] if value in choice[key] else [*choice[key], value]
    updated = {**choice, key: values}
    if key == "modes" and catalogue.ON_SITE not in values:
        # Sans « sur place », aucun lieu n'est gardé.
        updated["places"] = []
    return updated


def refusal(service: str, choice: dict, lang: str) -> str | None:
    """Pourquoi ce choix ne peut pas être envoyé, ou None."""
    if not choice["codes"]:
        return get_message("provider_specialty_choose_one", lang)
    if not choice["modes"]:
        return get_message("provider_mode_choose_one", lang)
    if catalogue.ON_SITE in choice["modes"] and not choice["places"]:
        return get_message("provider_place_choose_one", lang)
    for code in choice["codes"]:
        if not set(catalogue.specialty(service, code)["modes"]) & set(choice["modes"]):
            return get_message(
                "provider_specialty_mode_mismatch", lang, specialty=catalogue.specialty_label(service, code, lang),
            )
    return None


def selections(choices: dict) -> list[dict]:
    """Ce que le backend enregistre : pour chaque spécialité, les façons de
    travailler qu'elle permet parmi celles cochées, et les lieux s'il se
    déplace."""
    result = []
    for service, choice in choices.items():
        for code in choice["codes"]:
            offered = catalogue.specialty(service, code)["modes"]
            modes = [mode for mode in catalogue.MODES if mode in choice["modes"] and mode in offered]
            places = list(choice["places"]) if catalogue.ON_SITE in modes else []
            result.append({"service_key": service, "specialty_code": code, "modes": modes, "place_types": places})
    return result


def _box(checked: bool) -> str:
    return "✅" if checked else "▫️"


def screen(service: str, choice: dict, lang: str, position: int, total: int):
    """Texte et clavier de l'écran d'un service."""
    text = get_message(
        "provider_choose_specialties", lang,
        service=catalogue.service_label(service, lang), position=position, total=total,
    )
    builder = InlineKeyboardBuilder()
    rows = []
    for item in catalogue.specialties_of(service):
        builder.button(
            text=f"{_box(item['code'] in choice['codes'])} {catalogue.specialty_label(service, item['code'], lang)}",
            callback_data=f"{SPECIALTY}{item['code']}",
        )
        rows.append(1)
    for mode in catalogue.MODES:
        builder.button(text=f"{_box(mode in choice['modes'])} {get_message(MODE_BUTTONS[mode], lang)}", callback_data=f"{MODE}{mode}")
    rows.append(2)
    if catalogue.ON_SITE in choice["modes"]:
        for place in catalogue.PROVIDER_PLACE_TYPES:
            builder.button(
                text=f"{_box(place in choice['places'])} {get_message(f'button_place_{place}', lang)}",
                callback_data=f"{PLACE}{place}",
            )
        rows.extend([2, 2])
    if any(item["sheet"] for item in catalogue.specialties_of(service)):
        builder.button(text=get_message("button_specialty_info", lang), callback_data=INFO)
        rows.append(1)
    builder.button(text=get_message("button_specialties_continue", lang), callback_data=DONE)
    rows.append(1)
    builder.adjust(*rows)
    return text, builder.as_markup()


def sheets_list(service: str, lang: str):
    """Spécialités du service qui ont une fiche « i »."""
    builder = InlineKeyboardBuilder()
    for item in catalogue.specialties_of(service):
        if item["sheet"]:
            builder.button(
                text=f"ℹ️ {catalogue.specialty_label(service, item['code'], lang)}",
                callback_data=f"{SHEET}{item['code']}",
            )
    builder.button(text=get_message("button_back_to_specialties", lang), callback_data=BACK)
    builder.adjust(1)
    return get_message("specialty_info_choose", lang), builder.as_markup()


def back_only(lang: str):
    builder = InlineKeyboardBuilder()
    builder.button(text=get_message("button_back_to_specialties", lang), callback_data=BACK)
    return builder.as_markup()
