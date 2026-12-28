"""Claviers et libellés utilisés par le flow inscription/profil (Phase 3, pilote).

Déplacés depuis `main.py` par nécessité technique, pas par choix de design : un
`from main import ...` dans `telegram_bot/registration.py` casserait le bot lancé via
`python main.py` (le module s'exécute alors sous le nom `__main__`, jamais enregistré
comme `main` dans `sys.modules` — l'import réexécuterait tout `main.py` une seconde
fois, recréant un second `Bot`/`Dispatcher`). `main.py` importe donc SERVICES, COMMUNES,
MINI_APP_URL, button_label et les claviers ci-dessous depuis ce module au lieu de les
définir localement — rien ne change pour les handlers hors scope qui les utilisent.
"""

import html
import os

from aiogram.types import (
    InlineKeyboardMarkup,
    InputRichBlockParagraph,
    InputRichBlockTable,
    InputRichMessage,
    KeyboardButton,
    ReplyKeyboardMarkup,
    RichBlockTableCell,
    WebAppInfo,
)
from aiogram.utils.keyboard import InlineKeyboardBuilder
from dotenv import load_dotenv

from messages import get_message
from telegram_bot import catalogue

load_dotenv()
MINI_APP_URL = os.getenv("MINI_APP_URL")

# Catalogue lu dans le backend au démarrage du bot (telegram_bot/catalogue.py).
SERVICES = catalogue.SERVICES
COMMUNES = catalogue.COMMUNES

CURRENCIES = {
    "currency_usd": "USD",
    "currency_cdf": "CDF",
}
CURRENCY_CALLBACKS = list(CURRENCIES.keys())

BUTTON_LABELS = {
    "fr": {
        "client": "👤 Client",
        "provider": "🔧 Prestataire",
        "request_service": "🔍 Demander un service",
        "my_missions": "📋 Mes missions en cours",
        "history": "📜 Historique",
        "wallet": "👛 Mon Wallet",
        "profile": "👤 Mon profil",
        "help": "❓ Aide",
        "open_mini_app": "🚀 Ouvrir Nexis Hub",
        "dashboard": "📊 Mon tableau de bord",
        "provider_missions": "📋 Mes missions",
        "provider_wallet": "💰 Mon portefeuille",
        "availability": "⚙️ Disponibilité",
        "my_services": "🧰 Mes services",
        "missing_service": "➕ Service manquant",
        "support": "❓ Support",
        "urgent_yes": "🚨 Oui, c'est urgent",
        "urgent_no": "📅 Non, pas urgent",
        "back_services": "⬅️ Retour aux services",
        "back": "⬅️ Retour",
        "back_communes": "⬅️ Retour aux communes",
        "confirm_request": "✅ Envoyer ma demande",
        "edit": "✏️ Modifier",
        "cancel": "❌ Annuler",
        "skip_photo": "➡️ Continuer sans photo",
        "finish_explanation": "✅ Terminer l'explication",
        "skip_rating": "➡️ Ne pas noter",
        "skip_comment": "➡️ Envoyer sans commentaire",
        "settings": "✏️ Modifier",
        "change_language": "🌐 Changer de langue",
        "change_name": "✏️ Modifier mon nom",
    },
    "ln": {
        "client": "👤 Mosombi",
        "provider": "🔧 Mosali",
        "request_service": "🔍 Kosenga mosala",
        "my_missions": "📋 Misala na ngai",
        "history": "📜 Makambo ya kala",
        "wallet": "👛 Esika na ngai ya mbongo",
        "profile": "👤 Makambo na ngai",
        "help": "❓ Lisungi",
        "open_mini_app": "🚀 Kofungola Nexis Hub",
        "dashboard": "📊 Tableau na ngai",
        "provider_missions": "📋 Misala na ngai",
        "provider_wallet": "💰 Esika na ngai ya mbongo",
        "availability": "⚙️ Ezalela",
        "my_services": "🧰 Misala nakoki kosala",
        "missing_service": "➕ Mosala ezangi",
        "support": "❓ Lisungi",
        "urgent_yes": "🚨 Ee, ezali urgent",
        "urgent_no": "📅 Te, urgent te",
        "back_services": "⬅️ Zonga na misala",
        "back": "⬅️ Zonga",
        "back_communes": "⬅️ Zonga na bakomine",
        "confirm_request": "✅ Tinda bosengi na ngai",
        "edit": "✏️ Kobongisa",
        "cancel": "❌ Kolongola",
        "skip_photo": "➡️ Kokoba kozanga elilingi",
        "finish_explanation": "✅ Nasilisi kolimbola",
        "skip_rating": "➡️ Kopesa motuya te",
        "skip_comment": "➡️ Kotinda sans commentaire",
        "settings": "✏️ Kobongisa",
        "change_language": "🌐 Kobongola monoko",
        "change_name": "✏️ Kobongola kombo",
    },
    "en": {
        "client": "👤 Client",
        "provider": "🔧 Provider",
        "request_service": "🔍 Request a service",
        "my_missions": "📋 My active missions",
        "history": "📜 History",
        "wallet": "👛 My Wallet",
        "profile": "👤 My profile",
        "help": "❓ Help",
        "open_mini_app": "🚀 Open Nexis Hub",
        "dashboard": "📊 Dashboard",
        "provider_missions": "📋 My missions",
        "provider_wallet": "💰 My wallet",
        "availability": "⚙️ Availability",
        "my_services": "🧰 My services",
        "missing_service": "➕ Missing service",
        "support": "❓ Support",
        "urgent_yes": "🚨 Yes, urgent",
        "urgent_no": "📅 No, not urgent",
        "back_services": "⬅️ Back to services",
        "back": "⬅️ Back",
        "back_communes": "⬅️ Back to communes",
        "confirm_request": "✅ Send my request",
        "edit": "✏️ Edit",
        "cancel": "❌ Cancel",
        "skip_photo": "➡️ Continue without photo",
        "finish_explanation": "✅ Finish explanation",
        "skip_rating": "➡️ Skip rating",
        "skip_comment": "➡️ Send without comment",
        "settings": "✏️ Edit",
        "change_language": "🌐 Change language",
        "change_name": "✏️ Edit my name",
    },
}


def button_label(key: str, lang: str = "fr") -> str:
    return BUTTON_LABELS.get(lang, BUTTON_LABELS["fr"]).get(key, BUTTON_LABELS["fr"][key])


def clavier_contact(lang: str = "fr"):
    # « Partager mon numéro » : Telegram envoie le numéro vérifié du compte, pas
    # forcément le numéro WhatsApp — le libellé ne doit pas promettre l'inverse.
    text = {
        "fr": "📱 Partager mon numéro",
        "ln": "📱 Kotinda motango na ngai",
        "en": "📱 Share my number",
    }.get(lang, "📱 Partager mon numéro")
    return ReplyKeyboardMarkup(
        keyboard=[
            [KeyboardButton(text=text, request_contact=True)],
        ],
        resize_keyboard=True,
        one_time_keyboard=True,
    )


def clavier_langue():
    builder = InlineKeyboardBuilder()
    builder.button(text="🇫🇷 Français", callback_data="lang_fr")
    builder.button(text="🇨🇩 Lingala", callback_data="lang_ln")
    builder.button(text="🇬🇧 English", callback_data="lang_en")
    builder.adjust(1)
    return builder.as_markup()


def clavier_profil(lang: str = "fr"):
    builder = InlineKeyboardBuilder()
    builder.button(text=button_label("client", lang), callback_data="profil_client")
    builder.button(text=button_label("provider", lang), callback_data="profil_prestataire")
    builder.adjust(2)
    return builder.as_markup()


def clavier_client(lang: str = "fr"):
    builder = InlineKeyboardBuilder()
    if MINI_APP_URL:
        builder.button(text=button_label("open_mini_app", lang), web_app=WebAppInfo(url=MINI_APP_URL))
    builder.button(text=button_label("request_service", lang), callback_data="client_demande")
    builder.button(text=button_label("my_missions", lang), callback_data="client_missions")
    builder.button(text=button_label("history", lang), callback_data="client_historique")
    builder.button(text=button_label("wallet", lang), callback_data="client_wallet")
    builder.button(text=button_label("profile", lang), callback_data="client_profil")
    builder.button(text=button_label("help", lang), callback_data="client_aide")
    builder.button(text=button_label("settings", lang), callback_data="client_parametres")
    builder.adjust(1)
    return builder.as_markup()


def clavier_parametres_client(lang: str = "fr"):
    builder = InlineKeyboardBuilder()
    builder.button(text=button_label("change_language", lang), callback_data="client_settings_language")
    builder.button(text=button_label("change_name", lang), callback_data="client_settings_name")
    builder.button(text=button_label("back", lang), callback_data="client_menu_from_settings")
    builder.adjust(1)
    return builder.as_markup()


def clavier_langue_parametres(lang: str = "fr"):
    builder = InlineKeyboardBuilder()
    builder.button(text="🇫🇷 Français", callback_data="settings_lang_fr")
    builder.button(text="🇨🇩 Lingala", callback_data="settings_lang_ln")
    builder.button(text="🇬🇧 English", callback_data="settings_lang_en")
    builder.button(text=button_label("back", lang), callback_data="client_parametres")
    builder.adjust(1)
    return builder.as_markup()


def clavier_prestataire(lang: str = "fr"):
    builder = InlineKeyboardBuilder()
    if MINI_APP_URL:
        builder.button(text=button_label("open_mini_app", lang), web_app=WebAppInfo(url=MINI_APP_URL))
    builder.button(text=button_label("dashboard", lang), callback_data="prest_dashboard")
    builder.button(text=button_label("provider_missions", lang), callback_data="prest_missions")
    builder.button(text=button_label("provider_wallet", lang), callback_data="prest_wallet")
    builder.button(text=button_label("profile", lang), callback_data="prest_profil")
    builder.button(text=button_label("my_services", lang), callback_data="prest_services")
    builder.button(text=button_label("missing_service", lang), callback_data="prest_missing_service")
    builder.button(text=button_label("availability", lang), callback_data="prest_dispo")
    builder.button(text=get_message("button_diagnostic_settings", lang), callback_data="prest_diagnostic")
    builder.button(text=button_label("support", lang), callback_data="prest_support")
    builder.adjust(1)
    return builder.as_markup()


def clavier_disponibilite(status: str, lang: str = "fr"):
    builder = InlineKeyboardBuilder()
    if status == "available":
        builder.button(text=get_message("button_provider_unavailable", lang), callback_data="provider_status_offline")
    else:
        builder.button(text=get_message("button_provider_available", lang), callback_data="provider_status_available")
    builder.button(text=button_label("back", lang), callback_data="profil_prestataire")
    builder.adjust(1)
    return builder.as_markup()


def clavier_services_prestataire(selected_services=None):
    selected_services = selected_services or []
    builder = InlineKeyboardBuilder()
    for key in catalogue.provider_service_keys(selected_services):
        prefix = "✅" if key in selected_services else "▫️"
        builder.button(text=f"{prefix} {SERVICES[key]}", callback_data=f"provider_service_{key}")
    builder.button(text="➡️ Continuer", callback_data="provider_services_done")
    builder.adjust(1)
    return builder.as_markup()


def clavier_modifier_services(selected_services=None, lang: str = "fr"):
    selected_services = selected_services or []
    builder = InlineKeyboardBuilder()
    for key in catalogue.provider_service_keys(selected_services):
        prefix = "✅" if key in selected_services else "▫️"
        builder.button(text=f"{prefix} {SERVICES[key]}", callback_data=f"edit_service_{key}")
    builder.button(text=get_message("button_save_services", lang), callback_data="edit_services_done")
    builder.button(text=get_message("button_propose_service", lang), callback_data="prest_missing_service")
    builder.button(text=button_label("back", lang), callback_data="profil_prestataire")
    builder.adjust(1)
    return builder.as_markup()


def clavier_services_actions(lang: str = "fr"):
    builder = InlineKeyboardBuilder()
    builder.button(text=get_message("button_edit_services", lang), callback_data="prest_edit_services")
    builder.button(text=get_message("button_my_specialties", lang), callback_data="prest_specialties")
    builder.button(text=get_message("button_propose_service", lang), callback_data="prest_missing_service")
    builder.button(text=button_label("back", lang), callback_data="profil_prestataire")
    builder.adjust(1)
    return builder.as_markup()


def _two_per_row(count: int) -> list[int]:
    """Communes sur deux colonnes (24 communes de Kinshasa et « Autre
    commune ») ; un nombre impair laisse la dernière seule sur sa ligne."""
    return [2] * (count // 2) + [1] * (count % 2)


def clavier_communes_prestataire(selected_communes=None):
    selected_communes = selected_communes or []
    builder = InlineKeyboardBuilder()
    for label, callback_data in COMMUNES:
        prefix = "✅" if label in selected_communes else "▫️"
        builder.button(text=f"{prefix} {label}", callback_data=f"provider_{callback_data}")
    builder.button(text="✅ Terminer l'inscription", callback_data="provider_communes_done")
    builder.adjust(*_two_per_row(len(COMMUNES)), 1)
    return builder.as_markup()


# ── Flow mission / devis (Phase 3, second flow extrait) ────────────────────


def clavier_services(lang: str = "fr"):
    keys = catalogue.client_service_keys()
    builder = InlineKeyboardBuilder()
    for key in keys:
        builder.button(text=SERVICES[key], callback_data=key)
    builder.button(text=get_message("button_client_need", lang), callback_data="client_need")
    builder.button(text=button_label("back", lang), callback_data="profil_client")
    builder.adjust(*([2] * (len(keys) // 2)), *([1] * (len(keys) % 2)), 1, 1)
    return builder.as_markup()


def clavier_retour_services(lang: str = "fr"):
    builder = InlineKeyboardBuilder()
    builder.button(text=button_label("back_services", lang), callback_data="client_demande")
    return builder.as_markup()


def clavier_specialites(service: str, lang: str = "fr"):
    """Spécialités publiées du service, puis « pas dans la liste » (le besoin
    part à l'équipe) et le retour aux services."""
    builder = InlineKeyboardBuilder()
    for item in catalogue.specialties_of(service):
        builder.button(
            text=catalogue.specialty_label(service, item["code"], lang),
            callback_data=f"{catalogue.SPECIALTY_PREFIX}{item['code']}",
        )
    if any(item["sheet"] for item in catalogue.specialties_of(service)):
        builder.button(text=get_message("button_specialty_info", lang), callback_data="req_si_list")
    builder.button(text=get_message("button_missing_specialty", lang), callback_data="req_sp_missing")
    builder.button(text=button_label("back_services", lang), callback_data="client_demande")
    builder.adjust(1)
    return builder.as_markup()


def clavier_fiches_specialites(service: str, lang: str = "fr"):
    """Spécialités qui ont une fiche « i » : en toucher une l'affiche."""
    builder = InlineKeyboardBuilder()
    for item in catalogue.specialties_of(service):
        if item["sheet"]:
            builder.button(
                text=f"ℹ️ {catalogue.specialty_label(service, item['code'], lang)}",
                callback_data=f"{catalogue.SHEET_PREFIX}{item['code']}",
            )
    builder.button(text=get_message("button_back_to_specialties", lang), callback_data="req_si_back")
    builder.adjust(1)
    return builder.as_markup()


def sheet_message(service: str, code: str, lang: str) -> str | None:
    texts = catalogue.sheet_texts(service, code, lang)
    if texts is None:
        return None
    excluded = texts["excluded"]
    return get_message(
        "specialty_sheet", lang,
        name=html.escape(catalogue.specialty_label(service, code, lang)),
        description=html.escape(texts["description"]),
        included="\n".join(f"✔️ {html.escape(entry)}" for entry in texts["included"]),
        excluded_block=get_message(
            "specialty_sheet_excluded", lang, excluded="\n".join(f"✖️ {html.escape(entry)}" for entry in excluded),
        ) if excluded else "",
    )


def clavier_fiche_specialite(code: str, lang: str = "fr"):
    builder = InlineKeyboardBuilder()
    builder.button(text=get_message("button_choose_this_specialty", lang), callback_data=f"{catalogue.SPECIALTY_PREFIX}{code}")
    builder.button(text=get_message("button_back_to_specialties", lang), callback_data="req_si_back")
    builder.adjust(1)
    return builder.as_markup()


def clavier_modes(lang: str = "fr"):
    builder = InlineKeyboardBuilder()
    builder.button(text=get_message("button_mode_on_site", lang), callback_data=f"req_mode:{catalogue.ON_SITE}")
    builder.button(text=get_message("button_mode_remote", lang), callback_data=f"req_mode:{catalogue.REMOTE}")
    builder.button(text=button_label("back_services", lang), callback_data="client_demande")
    builder.adjust(1)
    return builder.as_markup()


def clavier_types_lieu(lang: str = "fr"):
    builder = InlineKeyboardBuilder()
    for place in catalogue.CLIENT_PLACE_TYPES:
        builder.button(text=get_message(f"button_place_{place}", lang), callback_data=f"req_place:{place}")
    builder.button(text=button_label("back_services", lang), callback_data="client_demande")
    builder.adjust(2, 2, 1, 1)
    return builder.as_markup()


def clavier_urgence(lang: str = "fr"):
    builder = InlineKeyboardBuilder()
    builder.button(text=button_label("urgent_yes", lang), callback_data="urgent_oui")
    builder.button(text=button_label("urgent_no", lang), callback_data="urgent_non")
    builder.button(text=button_label("back_services", lang), callback_data="client_demande")
    builder.adjust(1)
    return builder.as_markup()


def clavier_communes(lang: str = "fr"):
    builder = InlineKeyboardBuilder()
    for label, callback_data in COMMUNES:
        builder.button(text=label, callback_data=callback_data)
    builder.button(text=button_label("back", lang), callback_data="client_demande")
    builder.adjust(*_two_per_row(len(COMMUNES)), 1)
    return builder.as_markup()


def clavier_devises(lang: str = "fr"):
    builder = InlineKeyboardBuilder()
    builder.button(text="💵 USD", callback_data="currency_usd")
    builder.button(text="🇨🇩 CDF", callback_data="currency_cdf")
    builder.button(text=button_label("back_communes", lang), callback_data="back_communes")
    builder.adjust(2, 1)
    return builder.as_markup()


def clavier_devises_devis():
    builder = InlineKeyboardBuilder()
    builder.button(text="💵 USD", callback_data="quote_currency_usd")
    builder.button(text="🇨🇩 CDF", callback_data="quote_currency_cdf")
    builder.adjust(2)
    return builder.as_markup()


def clavier_lignes_devis(lang: str, can_add: bool):
    builder = InlineKeyboardBuilder()
    if can_add:
        builder.button(text=get_message("quote_btn_add_line", lang), callback_data="quote_line_add")
    builder.button(text=get_message("quote_btn_remove_last", lang), callback_data="quote_line_remove")
    builder.button(text=get_message("quote_btn_lines_done", lang), callback_data="quote_lines_done")
    builder.adjust(1)
    return builder.as_markup()


def clavier_verification_devis(lang: str):
    builder = InlineKeyboardBuilder()
    builder.button(text=get_message("quote_btn_send", lang), callback_data="quote_send")
    builder.button(text=get_message("quote_btn_restart", lang), callback_data="quote_restart")
    builder.button(text=get_message("quote_btn_cancel", lang), callback_data="quote_cancel")
    builder.adjust(1)
    return builder.as_markup()


def clavier_corriger_devis(quote_id: int, lang: str):
    """« Corriger ce devis », son PDF, puis le menu du prestataire."""
    builder = InlineKeyboardBuilder()
    builder.button(text=get_message("quote_btn_revise", lang), callback_data=f"quote_revise_{quote_id}")
    builder.button(text=get_message("button_quote_pdf", lang), callback_data=f"quote_pdf_{quote_id}")
    builder.adjust(1)
    menu = clavier_prestataire(lang)
    return InlineKeyboardMarkup(inline_keyboard=builder.as_markup().inline_keyboard + menu.inline_keyboard)


def clavier_recapitulatif(lang: str = "fr"):
    builder = InlineKeyboardBuilder()
    builder.button(text=button_label("confirm_request", lang), callback_data="mission_confirmer")
    builder.button(text=button_label("edit", lang), callback_data="client_demande")
    builder.button(text=button_label("cancel", lang), callback_data="mission_annuler")
    builder.adjust(1)
    return builder.as_markup()


def clavier_photo_optionnelle(lang: str = "fr"):
    builder = InlineKeyboardBuilder()
    builder.button(text=button_label("skip_photo", lang), callback_data="mission_skip_photo")
    builder.adjust(1)
    return builder.as_markup()


def clavier_fin_explication(lang: str = "fr"):
    builder = InlineKeyboardBuilder()
    builder.button(text=button_label("finish_explanation", lang), callback_data="mission_media_done")
    builder.button(text=button_label("cancel", lang), callback_data="mission_annuler")
    builder.adjust(1)
    return builder.as_markup()


def clavier_alerte_mission(mission_id: int):
    builder = InlineKeyboardBuilder()
    builder.button(text="✅ Accepter", callback_data=f"provider_accept_{mission_id}")
    builder.button(text="❌ Passer", callback_data=f"provider_skip_{mission_id}")
    builder.adjust(2)
    return builder.as_markup()


# Devis et paiement : numéros du backend, seule mémoire des devis. Les anciens
# boutons (`client_accept_quote_`, `pay_mobile_`…) portaient des numéros de
# l'ancien db.py : ils sont répondus « bouton plus actif » (payment.OLD_QUOTE_PREFIXES).


def clavier_devis_client(quote_id: int):
    builder = InlineKeyboardBuilder()
    builder.button(text="✅ Accepter ce devis", callback_data=f"quote_accept_{quote_id}")
    builder.button(text="❌ Refuser", callback_data=f"quote_reject_{quote_id}")
    builder.adjust(1)
    return builder.as_markup()


# ── Vérification prestataire (V5_MIGRATION_PLAN.md) ─────────────────────────


def clavier_portfolio_prestataire(lang: str = "fr"):
    builder = InlineKeyboardBuilder()
    builder.button(text=get_message("provider_portfolio_done_button", lang), callback_data="provider_portfolio_done")
    builder.adjust(1)
    return builder.as_markup()


# ── Flow paiement / lifecycle / notation (Phase 3, flow 3) ─────────────────


def clavier_paiement(quote_id: int, lang: str = "fr"):
    builder = InlineKeyboardBuilder()
    builder.button(text="📱 Payer via Mobile Money", callback_data=f"qpay_mobile_{quote_id}")
    builder.button(text="👛 Payer avec Wallet", callback_data=f"qpay_wallet_{quote_id}")
    builder.button(text=get_message("button_quote_pdf", lang), callback_data=f"quote_pdf_{quote_id}")
    builder.button(text="⬅️ Plus tard", callback_data="profil_client")
    builder.adjust(1)
    return builder.as_markup()


OPERATOR_LABELS = {"mpesa": "M-Pesa", "airtel": "Airtel Money", "orange": "Orange Money"}


def clavier_operateurs(prefix: str, detected: str | None, lang: str = "fr"):
    """Choix de l'opérateur Mobile Money ; celui déduit du numéro est en tête."""
    builder = InlineKeyboardBuilder()
    for operator in sorted(OPERATOR_LABELS, key=lambda op: op != detected):
        mark = "✅ " if operator == detected else ""
        builder.button(text=f"{mark}{OPERATOR_LABELS[operator]}", callback_data=f"{prefix}_{operator}")
    builder.button(text=button_label("back", lang), callback_data="profil_client")
    builder.adjust(1)
    return builder.as_markup()


def clavier_wallet(back_callback: str, lang: str = "fr"):
    builder = InlineKeyboardBuilder()
    builder.button(text=get_message("button_withdraw", lang), callback_data="wallet_withdraw")
    builder.button(text=get_message("button_my_destinations", lang), callback_data="wallet_numbers")
    builder.button(text=button_label("back", lang), callback_data=back_callback)
    builder.adjust(1)
    return builder.as_markup()


def clavier_devises_retrait(lang: str = "fr"):
    builder = InlineKeyboardBuilder()
    builder.button(text="USD", callback_data="wd_cur_USD")
    builder.button(text="CDF", callback_data="wd_cur_CDF")
    builder.adjust(2)
    return builder.as_markup()


def clavier_destinations_retrait(destinations: list[dict], can_add: bool = False, lang: str = "fr"):
    """Numéros enregistrés vers lesquels retirer maintenant ; l'ajout
    seulement pour le tout premier numéro (les changements : dans l'app)."""
    builder = InlineKeyboardBuilder()
    for destination in destinations:
        label = OPERATOR_LABELS.get(destination["operator"], destination["operator"])
        builder.button(text=f"{label} {destination['phone']}", callback_data=f"wd_dest_{destination['id']}")
    if can_add:
        builder.button(text=get_message("button_add_destination", lang), callback_data="wd_dest_add")
    builder.button(text=button_label("back", lang), callback_data="profil_client")
    builder.adjust(1)
    return builder.as_markup()


def clavier_mes_numeros(can_add: bool, lang: str = "fr"):
    """Écran « Mes numéros » du bot : ajout du tout premier numéro seulement."""
    builder = InlineKeyboardBuilder()
    if can_add:
        builder.button(text=get_message("button_add_destination", lang), callback_data="wd_dest_add")
    builder.button(text=button_label("back", lang), callback_data="profil_client")
    builder.adjust(1)
    return builder.as_markup()


def clavier_numero_profil(phone: str, lang: str = "fr"):
    builder = InlineKeyboardBuilder()
    builder.button(text=get_message("button_use_my_number", lang, phone=phone), callback_data="wd_dest_profile_phone")
    builder.adjust(1)
    return builder.as_markup()


def clavier_admin_payout(payout_id: int):
    builder = InlineKeyboardBuilder()
    builder.button(text="✅ Valider et envoyer", callback_data=f"admin_payout_ok_{payout_id}")
    builder.button(text="❌ Refuser", callback_data=f"admin_payout_no_{payout_id}")
    builder.adjust(2)
    return builder.as_markup()


def clavier_admin_mismatch(intent_id: int, can_pay_mission: bool):
    builder = InlineKeyboardBuilder()
    if can_pay_mission:
        builder.button(text="✅ Payer la mission", callback_data=f"admin_mismatch_pay_{intent_id}")
    builder.button(text="👛 Créditer le wallet du client", callback_data=f"admin_mismatch_wallet_{intent_id}")
    builder.adjust(1)
    return builder.as_markup()


def clavier_verifier_paiement(intent_id: int, lang: str = "fr"):
    builder = InlineKeyboardBuilder()
    builder.button(text=get_message("button_check_payment", lang), callback_data=f"check_mm_{intent_id}")
    builder.adjust(1)
    return builder.as_markup()


def clavier_mission_prestataire(mission_id: int, action: str, lang: str = "fr"):
    builder = InlineKeyboardBuilder()
    if action == "start":
        # Plus de « Démarrer » : la mission démarre quand l'arrivée est
        # confirmée par le client, ou par son code de présence.
        builder.button(text=get_message("button_arrived", lang), callback_data=f"presence_arrived_{mission_id}")
        builder.button(text=get_message("button_presence_enter_code", lang), callback_data=f"presence_code_{mission_id}")
    elif action == "finish":
        builder.button(text=get_message("button_finish_mission", lang), callback_data=f"mission_finish_{mission_id}")
    if action in ("start", "finish"):
        # Le lieu exact, lu dans le backend au moment de l'appui : il ne
        # répond qu'au prestataire d'une mission payée, en cours ou à démarrer.
        builder.button(text=get_message("button_view_place", lang), callback_data=f"mission_place_{mission_id}")
    builder.button(text=get_message("button_provider_menu", lang), callback_data="profil_prestataire")
    builder.adjust(1)
    return builder.as_markup()


def clavier_question_presence(mission_id: int, lang: str = "fr"):
    """Boutons de la question « Votre prestataire est-il arrivé ? » (envoyée
    par le backend, backend.app.presence.notify_client_question)."""
    builder = InlineKeyboardBuilder()
    builder.button(text=get_message("button_presence_yes", lang), callback_data=f"presence_yes_{mission_id}")
    builder.button(text=get_message("button_presence_not_yet", lang), callback_data=f"presence_notyet_{mission_id}")
    builder.button(text=get_message("button_presence_wrong", lang), callback_data=f"presence_wrong_{mission_id}")
    builder.adjust(1)
    return builder.as_markup()


def clavier_presence_pas_lui(mission_id: int, lang: str = "fr"):
    builder = InlineKeyboardBuilder()
    builder.button(text=get_message("button_presence_wrong_confirm", lang), callback_data=f"presence_wrongok_{mission_id}")
    builder.button(text=get_message("button_presence_back", lang), callback_data=f"presence_back_{mission_id}")
    builder.adjust(1)
    return builder.as_markup()


def clavier_confirmation_client(mission_id: int):
    builder = InlineKeyboardBuilder()
    builder.button(text="✅ Confirmer et libérer le paiement", callback_data=f"client_confirm_done_{mission_id}")
    builder.button(text="⚠️ Signaler un problème", callback_data=f"client_report_issue_{mission_id}")
    builder.adjust(1)
    return builder.as_markup()


def clavier_notation(mission_id: int, lang: str = "fr"):
    builder = InlineKeyboardBuilder()
    for i in range(1, 6):
        builder.button(text="⭐" * i, callback_data=f"rate_star_{mission_id}_{i}")
    builder.button(text=button_label("skip_rating", lang), callback_data=f"rate_skip_{mission_id}")
    builder.adjust(1)
    return builder.as_markup()


def clavier_notation_commentaire(mission_id: int, lang: str = "fr"):
    builder = InlineKeyboardBuilder()
    builder.button(text=button_label("skip_comment", lang), callback_data=f"rate_comment_skip_{mission_id}")
    builder.adjust(1)
    return builder.as_markup()


def _rich_cell(text: str, header: bool = False) -> RichBlockTableCell:
    return RichBlockTableCell(text=text, is_header=header, align="left", valign="middle")


def build_quote_accept_rich_message(
    lang: str,
    mission_id: int,
    prestataire: str,
    devis: float,
    total: float,
    currency: str,
    wallet_balance: float | None,
) -> InputRichMessage:
    rows = [
        (get_message("table_row_provider", lang), prestataire),
        (get_message("table_row_quote", lang), f"{devis:.2f} {currency}"),
        (get_message("table_row_total", lang), f"{total:.2f} {currency}"),
        (
            get_message("table_row_wallet", lang),
            f"{wallet_balance:.2f} {currency}" if wallet_balance is not None else get_message("table_value_unavailable", lang),
        ),
    ]
    table = InputRichBlockTable(
        cells=[
            [
                _rich_cell(get_message("table_col_detail", lang), header=True),
                _rich_cell(get_message("table_col_amount", lang), header=True),
            ],
            *[[_rich_cell(label), _rich_cell(value)] for label, value in rows],
        ],
        is_bordered=True,
        is_striped=True,
    )
    return InputRichMessage(
        blocks=[
            InputRichBlockParagraph(text=get_message("quote_accept_title", lang, mission_id=mission_id)),
            table,
            InputRichBlockParagraph(text=get_message("quote_accept_choose_payment", lang)),
        ]
    )


# ── Flow admin (Phase 3, groupe admin) ──────────────────────────────────────


def clavier_admin_service_request(request_id: int):
    builder = InlineKeyboardBuilder()
    builder.button(text="✅ Accepter", callback_data=f"admin_accept_service_{request_id}")
    builder.button(text="❌ Refuser", callback_data=f"admin_reject_service_{request_id}")
    builder.adjust(2)
    return builder.as_markup()


def clavier_admin_service_addition(addition_id: int):
    """Décision sur une demande d'ajout de service d'un prestataire vérifié."""
    builder = InlineKeyboardBuilder()
    builder.button(text="✅ Approuver", callback_data=f"admin_addition_ok_{addition_id}")
    builder.button(text="❌ Refuser", callback_data=f"admin_addition_no_{addition_id}")
    builder.button(text="✍️ Refuser avec un motif", callback_data=f"admin_addition_why_{addition_id}")
    builder.adjust(2, 1)
    return builder.as_markup()


def clavier_admin_client_request(request_id: int):
    builder = InlineKeyboardBuilder()
    builder.button(text="✅ On s'en occupe", callback_data=f"admin_client_need_ok_{request_id}")
    builder.button(text="❌ Pas encore disponible", callback_data=f"admin_client_need_no_{request_id}")
    builder.adjust(2)
    return builder.as_markup()


def clavier_admin_menu():
    builder = InlineKeyboardBuilder()
    builder.button(text="📊 Statistiques", callback_data="admin_stats")
    builder.button(text="🔧 Prestataires", callback_data="admin_providers")
    builder.button(text="📋 Missions", callback_data="admin_missions")
    builder.button(text="👥 Clients", callback_data="admin_clients")
    builder.button(text="⚠️ Litiges", callback_data="admin_disputes")
    builder.button(text="🆕 Services à valider", callback_data="admin_service_additions")
    builder.button(text="➕ Services proposés", callback_data="admin_service_requests")
    builder.button(text="🙋 Besoins des clients", callback_data="admin_client_requests")
    builder.button(text="💸 Retraits", callback_data="admin_payouts")
    builder.button(text="⚖️ Montants différents", callback_data="admin_mismatches")
    builder.button(text="🛑 Interrupteurs", callback_data="admin_switches")
    builder.adjust(2)
    return builder.as_markup()


def clavier_admin_provider(account_id: int):
    """Boutons de décision sur un prestataire, désigné par son compte Nexis
    (`acc_<compte>`), le seul identifiant que le backend accepte ici."""
    builder = InlineKeyboardBuilder()
    builder.button(text="✅ Vérifier", callback_data=f"admin_verify_provider_acc_{account_id}")
    builder.button(text="❌ Refuser", callback_data=f"admin_reject_provider_acc_{account_id}")
    builder.button(text="⛔ Suspendre", callback_data=f"admin_suspend_provider_acc_{account_id}")
    builder.button(text="♻️ Réactiver", callback_data=f"admin_unsuspend_provider_acc_{account_id}")
    builder.button(text="⬅️ Admin", callback_data="admin_home")
    builder.adjust(1)
    return builder.as_markup()


def clavier_admin_dispute(mission_id: int):
    builder = InlineKeyboardBuilder()
    builder.button(text="💸 Rembourser le client", callback_data=f"admin_dispute_refund_{mission_id}")
    builder.button(text="✅ Payer le prestataire", callback_data=f"admin_dispute_release_{mission_id}")
    builder.button(text="🤝 Partager", callback_data=f"admin_dispute_split_{mission_id}")
    builder.button(text="⬅️ Litiges", callback_data="admin_disputes")
    builder.adjust(1)
    return builder.as_markup()


def clavier_admin_new_provider(account_id: int):
    """Boutons Approuver/Refuser sur la notification admin poussée à l'inscription.

    Mêmes callback_data que clavier_admin_provider : un seul chemin de code
    dans telegram_bot/admin.py, que l'admin approuve depuis ce message ou
    depuis la liste des prestataires.
    """
    builder = InlineKeyboardBuilder()
    builder.button(text="✅ Approuver", callback_data=f"admin_verify_provider_acc_{account_id}")
    builder.button(text="❌ Refuser", callback_data=f"admin_reject_provider_acc_{account_id}")
    builder.adjust(2)
    return builder.as_markup()


# --- Accord amiable sur un litige ------------------------------------------------

# Parts proposées au prestataire dans le bot ; l'API accepte tout pourcentage
# de 0 à 100.
OFFER_SPLIT_PERCENTAGES = (25, 50, 75)


def clavier_proposer_accord(mission_id: int, lang: str = "fr"):
    builder = InlineKeyboardBuilder()
    builder.button(text=get_message("button_propose_agreement", lang), callback_data=f"doffer_new_{mission_id}")
    return builder.as_markup()


def clavier_types_accord(mission_id: int, lang: str = "fr"):
    builder = InlineKeyboardBuilder()
    for kind in ("redo", "release", "refund", "split"):
        builder.button(text=get_message(f"button_offer_{kind}", lang), callback_data=f"doffer_kind_{kind}_{mission_id}")
    builder.button(text=get_message("button_offer_cancel", lang), callback_data=f"doffer_cancel_{mission_id}")
    builder.adjust(1)
    return builder.as_markup()


def clavier_partage_accord(mission_id: int, lang: str = "fr"):
    builder = InlineKeyboardBuilder()
    for percentage in OFFER_SPLIT_PERCENTAGES:
        builder.button(
            text=get_message("button_offer_split_pct", lang, percentage=percentage),
            callback_data=f"doffer_kind_split{percentage}_{mission_id}",
        )
    builder.button(text=get_message("button_offer_cancel", lang), callback_data=f"doffer_cancel_{mission_id}")
    builder.adjust(1)
    return builder.as_markup()


def clavier_envoyer_accord(mission_id: int, choice: str, lang: str = "fr"):
    """`choice` : redo, release, refund ou split<pourcentage>."""
    builder = InlineKeyboardBuilder()
    builder.button(text=get_message("button_offer_send", lang), callback_data=f"doffer_send_{choice}_{mission_id}")
    builder.button(text=get_message("button_offer_cancel", lang), callback_data=f"doffer_cancel_{mission_id}")
    builder.adjust(1)
    return builder.as_markup()


def clavier_confirmer_acceptation(mission_id: int, offer_id: int, lang: str = "fr"):
    builder = InlineKeyboardBuilder()
    builder.button(text=get_message("button_offer_accept_confirm", lang), callback_data=f"doffer_yes_{mission_id}_{offer_id}")
    builder.button(text=get_message("button_offer_cancel", lang), callback_data=f"doffer_back_{mission_id}_{offer_id}")
    builder.adjust(1)
    return builder.as_markup()
