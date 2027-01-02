"""Cloche de l'application : les notifications d'une personne, lues dans l'app.

Plan « Notifications NexisHub » (11/12/2026), PR 1. La cloche est lue
directement dans la table `notifications` : une notification y est, qu'un
envoi par un bot soit parti ou non (backend/app/notifications.py). C'est la
référence pour la personne : un message de bot perdu ou reçu deux fois n'y
change rien.

Textes
------
Les textes des bots sont longs, en HTML de Telegram, avec montants, codes et
boutons. La cloche montre à la place un texte court dédié, par clé de
message : un titre et une phrase, en français, lingala et anglais
(`app_notification_<texte>_title` et `_body` dans translations/). Ces textes
ne portent **aucun montant ni numéro** : seulement la référence de la mission
(`{mission}`, NXH-0042) et le nom d'un service du catalogue (`{service}`).
L'app relit l'état exact au serveur (mission, solde) quand la personne
l'ouvre. Les mêmes textes serviront au push (PR 2).

Chaque clé de message envoyée à une personne a son entrée dans `APP_TEXTS`
(vérifié à l'écriture de la notification, `check_message_key`). `None` : la
notification n'est pas montrée dans la cloche (pièces jointes envoyées à la
suite d'une demande, code de liaison WhatsApp destiné à Telegram seul).

Les alertes de l'équipe (`audience` admin) ne sont jamais dans la cloche.

Le push (backend/app/notify_push.py) montre le même titre et la même phrase
(`push_content`), avec l'identifiant de la notification et de la mission pour
ouvrir le bon écran.
"""

from __future__ import annotations

from datetime import datetime

from sqlalchemy import func
from sqlalchemy.orm import Session

from backend.app import notifications, profils
from backend.app.models import Notification, Service
from messages import get_message

# Clé de message (texte du bot) -> texte court de la cloche, ou None (pas
# dans la cloche).
APP_TEXTS: dict[str, str | None] = {
    # Demandes et devis
    "new_mission_alert": "mission_alert",
    "new_mission_alert_specialty": "mission_alert",
    "new_mission_alert_specialty_remote": "mission_alert",
    "mission_photo_caption": None,
    "mission_voice_caption": None,
    "mission_video_note_caption": None,
    "mission_reminder_10min_provider": "mission_reminder",
    "mission_reminder_10min_provider_remote": "mission_reminder",
    "mission_reminder_20min_provider": "mission_last_reminder",
    "mission_reminder_20min_provider_remote": "mission_last_reminder",
    "provider_specialties_published_notice": "specialties_published",
    "new_quote_received_client": "quote_received",
    "quote_revised_client": "quote_revised",
    "quote_accept_provider_notify": "quote_accepted",
    "quote_rejected_provider_notify": "quote_rejected",
    # Diagnostic avant devis (backend/app/diagnostic.py)
    "diagnostic_offer_received_client": "diagnostic_offer_received",
    "diagnostic_booked_provider": "diagnostic_booked",
    "diagnostic_booked_provider_remote": "diagnostic_booked",
    "diagnostic_offer_rejected_provider": "diagnostic_offer_rejected",
    "diagnostic_cancelled_provider": "diagnostic_cancelled",
    "diagnostic_stopped_provider": "diagnostic_stopped",
    "diagnostic_lapsed_client": "diagnostic_lapsed",
    "diagnostic_paid_provider": "diagnostic_paid",
    "diagnostic_refunded_client": "diagnostic_refunded",
    "diagnostic_team_paid_client": "diagnostic_team_decided",
    "diagnostic_team_refunded_provider": "diagnostic_team_decided",
    "diagnostic_lapsed_provider": "diagnostic_lapsed",
    "presence_confirmed_diagnostic_client": "diagnostic_started",
    "presence_confirmed_diagnostic_provider": "diagnostic_started",
    "diagnostic_wrong_person_provider": "diagnostic_wrong",
    # Paiement
    "payment_confirmed_provider_notify": "mission_funded",
    "payment_confirmed_provider_notify_diagnosed": "mission_funded",
    "payment_wallet_confirmed_provider_notify_diagnosed": "mission_funded",
    "payment_confirmed_provider_notify_remote": "mission_funded",
    "payment_wallet_confirmed_provider_notify": "mission_funded",
    "payment_wallet_confirmed_provider_notify_remote": "mission_funded",
    "payment_mobile_confirmed_client": "payment_confirmed",
    "payment_mobile_confirmed_diagnostic_client": "diagnostic_payment_confirmed",
    "payment_mobile_failed_client": "payment_failed",
    "payment_overpaid_client": "payment_overpaid",
    "payment_overpaid_diagnostic_client": "diagnostic_payment_credited",
    "payment_mismatch_client": "payment_mismatch",
    "payment_mismatch_credited_client": "payment_mismatch_credited",
    "payment_mismatch_paid_client": "payment_mismatch_paid",
    # Retraits
    "payout_processing": "payout_processing",
    "payout_succeeded": "payout_succeeded",
    "payout_returned": "payout_returned",
    "payout_destination_added": "payout_destination_added",
    "payout_destination_added_delayed": "payout_destination_added",
    # Déroulement de la mission
    "mission_finished_client": "mission_finished",
    "payment_released_client": "payment_released_client",
    "payment_released_provider": "payment_released_provider",
    "presence_question_client": "presence_question",
    "presence_confirmed_client": "presence_confirmed",
    "presence_confirmed_provider": "presence_confirmed",
    "presence_not_yet_provider": "presence_not_yet",
    "presence_wrong_provider": "presence_wrong",
    "presence_code_locked_client": "presence_code_locked",
    # Litiges et accords
    "dispute_opened_provider_notify": "dispute_opened",
    "dispute_decision_client": "dispute_decision",
    "dispute_decision_provider": "dispute_decision",
    "dispute_contested_notify_client": "dispute_contested",
    "dispute_contested_notify_provider": "dispute_contested",
    "dispute_resolved_refund_client": "dispute_resolved",
    "dispute_resolved_release_client": "dispute_resolved",
    "dispute_resolved_split_client": "dispute_resolved",
    "dispute_resolved_refund_provider": "dispute_resolved",
    "dispute_resolved_release_provider": "dispute_resolved",
    "dispute_resolved_split_provider": "dispute_resolved",
    "dispute_offer_received_redo": "offer_received",
    "dispute_offer_received_release": "offer_received",
    "dispute_offer_received_refund": "offer_received",
    "dispute_offer_received_split": "offer_received",
    "dispute_offer_accepted_client": "offer_accepted",
    "dispute_offer_accepted_client_redo": "offer_accepted_redo",
    "dispute_offer_declined_client": "offer_declined",
    "dispute_offer_expired_client": "offer_expired",
    # Compte, prestataire, demandes à l'équipe
    "app_new_device_alert": "new_device",
    "provider_verified_and_active": "provider_verified",
    "provider_registration_rejected": "provider_rejected",
    "provider_suspended_notice": "provider_suspended",
    "provider_unsuspended_notice": "provider_unsuspended",
    "identity_verified": "identity_verified",
    "identity_rejected": "identity_rejected",
    "identity_revoked": "identity_revoked",
    "organization_verified": "organization_verified",
    "organization_correction_requested": "organization_correction_requested",
    "organization_rejected": "organization_rejected",
    "profile_photo_approved": "profile_photo_approved",
    "profile_photo_rejected": "profile_photo_rejected",
    "client_need_accepted": "need_accepted",
    "client_need_rejected": "need_rejected",
    "service_request_accepted_provider": "service_proposal_accepted",
    "service_request_rejected_provider": "service_proposal_rejected",
    "service_addition_approved": "service_added",
    "service_addition_rejected": "service_not_added",
    "service_addition_rejected_note": "service_not_added",
    # Liaison WhatsApp (backend/app/whatsapp_links.py)
    "wa_link_telegram_code": None,
    "wa_link_telegram_confirmed": "whatsapp_linked",
    "wa_link_review_restored": "whatsapp_restored",
    "wa_link_review_suspended": "whatsapp_suspended",
    # Équipe : décision d'argent préparée sur l'ordinateur (backend/app/console.py)
    "console_confirmation_waiting": "team_confirmation",
}

SHOWN_MESSAGE_KEYS = tuple(sorted(key for key, text in APP_TEXTS.items() if text is not None))
# Toujours par le bot, jamais par push : le code de liaison WhatsApp est fait
# pour être lu dans Telegram (backend/app/whatsapp_links.py).
BOT_ALWAYS = frozenset({"wa_link_telegram_code"})
DEFAULT_PAGE = 20
MAX_PAGE = 50


def text_keys(text_id: str) -> tuple[str, str]:
    return f"app_notification_{text_id}_title", f"app_notification_{text_id}_body"


def _needs(text_id: str) -> set[str]:
    """Valeurs que le texte court attend (vérifié sur le français : les trois
    langues ont les mêmes, test_cloche.py)."""
    _title, body = text_keys(text_id)
    template = get_message(body, "fr")
    return {name for name in ("mission", "service") if "{" + name + "}" in template}


def check_message_key(message_key: str, params: dict) -> None:
    """Refuse, à l'écriture, une notification d'une personne que la cloche
    ne saurait pas montrer (bug du code appelant, comme un texte inconnu)."""
    if message_key not in APP_TEXTS:
        raise ValueError(f"Texte de la cloche manquant pour {message_key} (backend/app/cloche.py)")
    text_id = APP_TEXTS[message_key]
    if text_id is None:
        return
    needs = _needs(text_id)
    if "mission" in needs and not isinstance(params.get("mission_id"), int):
        raise ValueError(f"{message_key} : la cloche attend le numéro de mission (mission_id)")
    service = params.get("service")
    if "service" in needs and not (isinstance(service, dict) and isinstance(service.get("$service"), str)):
        raise ValueError(f"{message_key} : la cloche attend un service du catalogue ({{'$service': clé}})")


def _service_name(db: Session, key: str, lang: str) -> str:
    service = db.get(Service, key)
    return profils.service_label(service, lang) if service is not None else key


def _mission_id(notification: Notification) -> int | None:
    value = (notification.params or {}).get("mission_id")
    return value if isinstance(value, int) and not isinstance(value, bool) else None


def view(db: Session, notification: Notification, lang: str) -> dict:
    """Une ligne de la cloche, rédigée dans la langue de la personne."""
    text_id = APP_TEXTS[notification.message_key]
    mission_id = _mission_id(notification)
    values = {}
    if mission_id is not None:
        values["mission"] = f"NXH-{mission_id:04d}"
    service = (notification.params or {}).get("service")
    if isinstance(service, dict) and isinstance(service.get("$service"), str):
        values["service"] = _service_name(db, service["$service"], lang)
    title_key, body_key = text_keys(text_id)
    return {
        "id": notification.id,
        "kind": text_id,
        "title": get_message(title_key, lang, **values),
        "body": get_message(body_key, lang, **values),
        "mission_id": mission_id,
        "created_at": notification.created_at.isoformat(),
        "read": notification.read_at is not None,
    }


def language_of(db: Session, account_id: int) -> str:
    return notifications.language_of(db, account_id)


def push_content(db: Session, notification: Notification) -> dict:
    """Ce que montre un push : le texte de la cloche, dans la langue de la
    personne, et de quoi ouvrir le bon écran (jamais un montant ni un
    numéro)."""
    item = view(db, notification, language_of(db, notification.recipient_account_id))
    return {
        "title": item["title"],
        "body": item["body"],
        "notification_id": item["id"],
        "kind": item["kind"],
        "mission_id": item["mission_id"],
        "mission_alert": notification.message_key in notifications.MISSION_ALERT_KEYS,
    }


def _own(db: Session, account_id: int):
    return db.query(Notification).filter(
        Notification.recipient_account_id == account_id,
        Notification.audience == notifications.PERSON,
        Notification.message_key.in_(SHOWN_MESSAGE_KEYS),
    )


def listing(db: Session, account_id: int, *, limit: int = DEFAULT_PAGE, before: int | None = None) -> dict:
    """Notifications de la personne, les plus récentes d'abord. `before` :
    l'identifiant de la dernière ligne de la page précédente (`next_before`)."""
    limit = max(1, min(limit, MAX_PAGE))
    query = _own(db, account_id)
    if before is not None:
        query = query.filter(Notification.id < before)
    rows = query.order_by(Notification.id.desc()).limit(limit + 1).all()
    page = rows[:limit]
    lang = language_of(db, account_id)
    unread = (
        _own(db, account_id)
        .filter(Notification.read_at.is_(None))
        .with_entities(func.count(Notification.id))
        .scalar()
    )
    return {
        "notifications": [view(db, row, lang) for row in page],
        "next_before": page[-1].id if len(rows) > limit else None,
        "unread_count": int(unread or 0),
    }


def mark_read(db: Session, account_id: int, notification_id: int, now: datetime) -> Notification | None:
    """Marque comme lue une notification de la cloche de la personne. Rend
    None si elle n'est pas à elle (même réponse qu'un numéro inconnu). Déjà
    lue : rien ne change (la première heure de lecture reste). Ne valide
    pas."""
    notification = _own(db, account_id).filter(Notification.id == notification_id).one_or_none()
    if notification is not None and notification.read_at is None:
        notification.read_at = now
    return notification
