"""Notifications fiables : boîte d'envoi en base (étape 3 du plan WhatsApp,
docs/ARCHITECTURE_WHATSAPP.md, « Routage des notifications »).

Pourquoi une table
------------------
Avant, chaque message partait directement vers Telegram après l'événement
(bot ou tâche planifiée). Un processus arrêté entre la validation de
l'événement et l'envoi perdait le message, en silence. Ici :

1. **Création** (`enqueue`) : la notification est ajoutée à la session de
   l'événement, **sans valider**. L'appelant valide l'événement et la
   notification ensemble ; si l'événement est annulé, elle disparaît avec lui.
   Une seule notification par événement et par destinataire (contrainte
   d'unicité) : un événement rejoué n'en crée pas une seconde.
2. **Envoi** (`send_due`) : chaque canal visé a sa ligne d'envoi
   (table `notification_deliveries`, une par notification et par canal).
   Un expéditeur prend les envois dus sous verrou de ligne
   (`FOR UPDATE SKIP LOCKED` : deux expéditeurs ne prennent jamais le même),
   les note `sending` et valide **avant** d'appeler Telegram ou Meta, puis
   note ce qu'il a appris.
3. **Cloche de l'app** (backend/app/cloche.py) : les notifications d'une
   personne y sont lues directement, qu'un envoi soit parti ou non.

États d'un envoi
----------------
- `pending` : à envoyer (au plus tôt à `next_attempt_at`) ;
- `sending` : requête partie ou sur le point de partir ;
- `sent` : acceptée par le fournisseur (identifiant de message gardé) ;
- `uncertain` : requête partie sans réponse (délai dépassé, connexion coupée,
  ou expéditeur arrêté pendant l'envoi). On ne sait pas si le message est
  arrivé : **une seule** nouvelle tentative, après 15 minutes. Sur WhatsApp,
  un statut de Meta qui porte l'identifiant de l'envoi
  (`biz_opaque_callback_data`, backend/app/notify_whatsapp.py) le passe à
  `sent` sans renvoi ;
- `failed` : refus explicite du fournisseur (personne qui a bloqué le bot,
  numéro invalide), 3 échecs, ou seconde incertitude. L'admin est prévenu.

Les états, les essais et les erreurs sont ceux de l'envoi, jamais de la
notification : une même notification pourra partir par plusieurs canaux.

WhatsApp seulement : Meta accepte d'abord un message (wamid), puis peut dire
plus tard, par un statut, qu'il ne l'a pas remis. `sent` peut donc encore
devenir `failed` (alerte admin), ou redevenir `pending` avec
`template_required` quand le refus est la fenêtre de 24 h fermée : rien n'est
arrivé, le modèle validé part à la place.

Un doublon à l'arrivée reste possible dans le cas rare d'une incertitude
suivie d'un renvoi ; il est sans conséquence : les textes nomment la mission
et l'état, jamais une instruction, et aucune notification ne porte d'action
d'argent (l'argent est décidé avant elle). La personne retrouve toujours
l'état exact par « Mes missions » ou « Mon solde ».

Canaux (décision de Ben du 11/12/2026 : l'app d'abord, le bot en secours)
-------------------------------------------------------------------------
Choisis à la création, ceux du destinataire, jamais celui de l'événement :
un client WhatsApp reçoit sur WhatsApp le devis d'un prestataire Telegram.

- La personne a des téléphones qui peuvent recevoir un push (jeton valide,
  service configuré, backend/app/push.py) : un envoi push par téléphone
  (FCM ou APNs, backend/app/notify_push.py), aucun envoi par bot.
- Sinon, elle a un bot (Telegram, sinon WhatsApp, `recipient_channel`) : un
  envoi par ce bot.
- Pas de bot, mais un téléphone actif dans l'app : aucun envoi ; la
  notification est dans la cloche de l'app. Pas d'alerte admin.
- Ni bot ni téléphone actif (ou alerte admin sans bot) : personne ne peut la
  voir, l'admin est prévenu (`no_channel`).

Secours par le bot (`_push_fallback`) : aucun push de la notification n'est
parti (tous en échec : jeton refusé, téléphone déconnecté...), ou une alerte
de mission n'est peut-être pas arrivée (push incertain, aucun autre accepté) :
la notification part par le bot de la personne, si elle en a un. Un push en
échec ne prévient pas l'admin : la notification reste dans la cloche.

Alertes de l'équipe : toujours par le bot, jamais de push. Pièces jointes qui
suivent une demande (sans texte de cloche) : pas de push ; par le bot
seulement si la personne ne reçoit pas de push. Code de liaison WhatsApp :
toujours par Telegram (`cloche.BOT_ALWAYS`).

Un canal dont l'expéditeur n'est pas configuré (jeton absent) n'est pas
tenté : ses envois attendent, sans compter d'essai.

Contenu
-------
Clé de traduction + paramètres, rédigés à l'envoi dans la langue du
destinataire et au format de son canal (`render`). Un paramètre est une
valeur simple (échappée pour le HTML de Telegram) ou une valeur typée :

- ``{"$service": clé}`` : nom du service dans la langue du destinataire ;
- ``{"$services": [clés]}`` : plusieurs services, séparés par des virgules ;
- ``{"$specialty": [service, code]}`` : nom de la spécialité dans la langue du
  destinataire ;
- ``{"$yes_no": bool}`` : Oui / Non ;
- ``{"$message": clé}`` : un autre texte traduit ;
- ``{"$html": texte}`` : texte déjà sûr, écrit par le backend (alertes admin) ;
- ``{"$trust": {...}}`` : ligne de confiance d'un prestataire ;
- ``{"$quote_lines": {"currency": devise, "lines": [...]}}`` : lignes d'un
  devis (description, quantity, unit_price, line_total, montants en texte),
  mises en forme par `lignes_devis`.

Boutons : lignes de ``{"label": clé de traduction, "action": identifiant}``.
L'identifiant sert de `callback_data` Telegram et d'identifiant de bouton
WhatsApp.

Aucun texte de message n'est écrit dans les journaux (seulement les
identifiants de notification et les erreurs).
"""

from __future__ import annotations

import contextvars
import html
import logging
import re
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from typing import Protocol

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from backend.app import database, push
from backend.app.models import (
    AdminRole,
    ChannelIdentity,
    Device,
    NexisAccount,
    Notification,
    NotificationDelivery,
    Service,
    Specialty,
)
import lignes_devis
from messages import get_message

logger = logging.getLogger("nexis.notifications")

TELEGRAM = "telegram"
WHATSAPP = "whatsapp"
CHANNELS = (TELEGRAM, WHATSAPP)  # bots
FCM, APNS = "fcm", "apns"
PUSH_CHANNELS = (FCM, APNS)
# Alertes de mission : si le push n'est peut-être pas arrivé, le bot prend le relais.
MISSION_ALERT_KEYS = ("new_mission_alert", "new_mission_alert_specialty", "new_mission_alert_specialty_remote")
LANGUAGES = ("fr", "ln", "en")
# Pour qui : la personne concernée (dans la cloche de l'app) ou l'équipe.
PERSON, ADMIN = "person", "admin"

PENDING, SENDING, SENT, UNCERTAIN, FAILED = "pending", "sending", "sent", "uncertain", "failed"

MAX_ATTEMPTS = 3
# Délai avant le seul renvoi d'une notification incertaine.
UNCERTAIN_RETRY_AFTER = timedelta(minutes=15)
# Un envoi noté `sending` depuis plus longtemps a été interrompu
# (expéditeur arrêté) : il devient incertain. Bien plus long que le délai
# d'un appel (10 s).
SENDING_STALE_AFTER = timedelta(minutes=2)
# Attente avant un nouvel essai après un échec sûr (requête refusée avant
# d'être acceptée) : 1 min, puis 5 min.
RETRY_DELAYS = (timedelta(minutes=1), timedelta(minutes=5))
BATCH_SIZE = 100

# Événement d'une alerte « notification non envoyée » : jamais d'alerte sur
# l'échec d'une de ces alertes (pas de boucle).
FAILURE_ALERT_PREFIX = "notification_failed:"

_EVENT_KEY = re.compile(r"[a-z0-9_]+(:[A-Za-z0-9_.-]+)*")
_ACTION = re.compile(r"[A-Za-z0-9_:.-]{1,64}")
MEDIA_KINDS = ("photo", "voice", "video_note")
# Pièce jointe gardée par NexisHub lui-même (`stored_files`, une photo de
# profil acceptée) : chaque expéditeur la dépose chez son canal à l'envoi.
STORED = "nexis"
MEDIA_SOURCES = CHANNELS + (STORED,)


def _utcnow() -> datetime:
    return datetime.utcnow()


def stored_photo(db: Session, file_id: str) -> bytes | None:
    """Contenu d'une pièce jointe gardée par NexisHub (`STORED`), ou None si
    elle n'existe plus (photo remplacée et effacée entre-temps) ou ne se lit
    pas. Chaque expéditeur la dépose ensuite chez son canal."""
    from backend.app import fichiers
    from backend.app.models import StoredFile

    stored = db.get(StoredFile, file_id)
    if stored is None or stored.deleted_at is not None or stored.content_type != "image/jpeg":
        return None
    try:
        return fichiers.read(stored)
    except (fichiers.FileRefused, fichiers.StorageNotConfigured) as error:
        logger.error("Photo %s illisible pour un envoi : %s", file_id, error)
        return None


# --- Création ------------------------------------------------------------------


def recipient_channel(db: Session, account_id: int) -> str | None:
    """Bot par lequel joindre la personne : Telegram si elle y est, sinon
    WhatsApp. None : aucun bot (compte de l'app seule)."""
    channels = {
        channel
        for (channel,) in db.query(ChannelIdentity.channel).filter(
            ChannelIdentity.account_id == account_id,
            ChannelIdentity.channel.in_(CHANNELS),
            ChannelIdentity.suspended_at.is_(None),
        )
    }
    for channel in CHANNELS:
        if channel in channels:
            return channel
    return None


def has_active_device(db: Session, account_id: int) -> bool:
    """La personne a au moins un téléphone non coupé dans l'app : elle y voit
    ses notifications (cloche)."""
    return (
        db.query(Device.id).filter(Device.account_id == account_id, Device.revoked_at.is_(None)).first()
        is not None
    )


def _check_content(event_key: str, message_key: str, params: dict, buttons: list, media: dict | None) -> None:
    """Refus d'une notification mal formée, au moment où elle est écrite
    (bug du code appelant) plutôt qu'à l'envoi."""
    if not _EVENT_KEY.fullmatch(event_key) or len(event_key) > 120:
        raise ValueError(f"Clé d'événement invalide : {event_key!r}")
    if get_message(message_key, "fr").startswith("[Message manquant"):
        raise ValueError(f"Texte inconnu : {message_key}")
    for value in params.values():
        _check_param(value)
    for row in buttons:
        for button in row:
            if set(button) != {"label", "action"} or not _ACTION.fullmatch(button["action"]):
                raise ValueError(f"Bouton invalide : {button!r}")
            if get_message(button["label"], "fr").startswith("[Message manquant"):
                raise ValueError(f"Libellé de bouton inconnu : {button['label']}")
    if media is not None:
        if (
            not set(media) <= {"kind", "channel", "id", "optional"}
            or media.get("kind") not in MEDIA_KINDS
            or media.get("channel") not in MEDIA_SOURCES
            or (media.get("channel") == STORED and media.get("kind") != "photo")
            or not isinstance(media.get("id"), str)
            or not media["id"]
        ):
            raise ValueError(f"Pièce jointe invalide : {media!r}")


_QUOTE_LINE_KEYS = frozenset({"description", "quantity", "unit_price", "line_total"})


def _quote_lines_ok(inner) -> bool:
    if not isinstance(inner, dict) or set(inner) != {"currency", "lines"} or not isinstance(inner["currency"], str):
        return False
    lines = inner["lines"]
    return isinstance(lines, list) and bool(lines) and all(
        isinstance(line, dict) and set(line) == _QUOTE_LINE_KEYS and all(isinstance(value, str) for value in line.values())
        for line in lines
    )


def _check_param(value) -> None:
    if value is None or isinstance(value, (str, int, float, bool)):
        return
    if isinstance(value, dict) and len(value) == 1:
        (kind, inner), = value.items()
        if kind in ("$service", "$message", "$html") and isinstance(inner, str):
            return
        if kind == "$services" and isinstance(inner, list) and all(isinstance(key, str) for key in inner):
            return
        if kind == "$specialty" and isinstance(inner, list) and len(inner) == 2 and all(isinstance(key, str) for key in inner):
            return
        if kind == "$yes_no" and isinstance(inner, bool):
            return
        if kind == "$trust" and isinstance(inner, dict):
            return
        if kind == "$quote_lines" and _quote_lines_ok(inner):
            return
    raise ValueError(f"Paramètre de notification invalide : {value!r}")


@dataclass
class _Pending:
    """Notifications ajoutées pendant la demande HTTP en cours : à envoyer
    juste après la réponse (`backend.app.main`)."""

    added: bool = False


_REQUEST = contextvars.ContextVar("nexis_notifications_request", default=None)


def begin_request() -> tuple[_Pending, contextvars.Token]:
    pending = _Pending()
    return pending, _REQUEST.set(pending)


def send_after_request() -> None:
    """Une notification redevient à envoyer pendant cette demande HTTP
    (statut WhatsApp qui la renvoie en modèle) : l'expéditeur passe juste
    après la réponse."""
    pending = _REQUEST.get()
    if pending is not None:
        pending.added = True


def end_request(token: contextvars.Token) -> None:
    _REQUEST.reset(token)


def enqueue(
    db: Session,
    *,
    event_key: str,
    account_id: int | None,
    message_key: str,
    params: dict | None = None,
    buttons: list | None = None,
    media: dict | None = None,
    audience: str = PERSON,
    now: datetime | None = None,
) -> bool:
    """Ajoute la notification et ses envois (un push par téléphone qui peut
    le recevoir, sinon le bot de la personne) à la transaction en cours, sans
    valider. Rend False si elle
    existait déjà (événement rejoué) ou s'il n'y a personne à prévenir
    (`account_id` None)."""
    if account_id is None:
        return False
    if audience not in (PERSON, ADMIN):
        raise ValueError(f"Destinataire inconnu : {audience!r}")
    params, buttons = dict(params or {}), [list(row) for row in (buttons or [])]
    _check_content(event_key, message_key, params, buttons, media)
    phones: list[tuple[int, str]] = []
    pushed = False
    from backend.app import cloche

    if audience == PERSON:
        # Une notification d'une personne est toujours lue dans la cloche :
        # son texte court doit exister (refus à l'écriture, comme un texte
        # inconnu).
        cloche.check_message_key(message_key, params)
    now = now or _utcnow()
    if audience == PERSON and message_key not in cloche.BOT_ALWAYS:
        phones = push.push_targets(db, account_id, ready_push_services(), now)
        pushed = cloche.APP_TEXTS[message_key] is not None
    bot = recipient_channel(db, account_id)
    if phones:
        deliveries = [(service, device_id) for device_id, service in phones] if pushed else []
    else:
        deliveries = [(bot, None)] if bot is not None else []
    notification = Notification(
        event_key=event_key,
        recipient_account_id=account_id,
        audience=audience,
        message_key=message_key,
        params=params,
        buttons=buttons,
        media=media,
        created_at=now,
    )
    try:
        # Point de sauvegarde : un doublon n'annule pas l'événement qui l'a
        # causé. La notification et son envoi sont écrits ensemble.
        with db.begin_nested():
            db.add(notification)
            db.flush()
            for channel, device_id in deliveries:
                db.add(_new_delivery(notification.id, channel, device_id, now))
            db.flush()
    except IntegrityError:
        return False
    if not deliveries and not phones and not (audience == PERSON and has_active_device(db, account_id)):
        logger.error("Notification %s : compte %s sans canal joignable", notification.id, account_id)
        _alert_failure(db, notification, "no_channel", now)
    if deliveries:
        pending = _REQUEST.get()
        if pending is not None:
            pending.added = True
    return True


def _new_delivery(notification_id: int, channel: str, device_id: int | None, now: datetime) -> NotificationDelivery:
    return NotificationDelivery(
        notification_id=notification_id,
        channel=channel,
        device_id=device_id,
        status=PENDING,
        attempts=0,
        uncertain_count=0,
        created_at=now,
        next_attempt_at=now,
    )


def withdraw(db: Session, event_key: str) -> int:
    """Annule les envois d'un événement qui n'ont pas encore été tentés et ne
    servent plus (ex. alerte « Nouvel appareil » d'un téléphone déjà coupé).
    Un envoi déjà parti ou peut-être parti reste. La notification, elle,
    reste toujours dans la cloche de l'app : couper un téléphone n'efface
    jamais la trace de sa connexion. Dans la transaction de l'appelant ; rend
    le nombre d'envois annulés."""
    notification_ids = select(Notification.id).where(Notification.event_key == event_key)
    # Verrou d'abord : un expéditeur qui vient de prendre l'envoi l'a passé
    # à `sending`, et le DELETE ci-dessous ne le touche plus.
    pending = (
        db.query(NotificationDelivery.id)
        .filter(NotificationDelivery.notification_id.in_(notification_ids), NotificationDelivery.status == PENDING)
        .with_for_update(skip_locked=True)
        .all()
    )
    if not pending:
        return 0
    return (
        db.query(NotificationDelivery)
        .filter(NotificationDelivery.id.in_([delivery_id for (delivery_id,) in pending]), NotificationDelivery.status == PENDING)
        .delete(synchronize_session=False)
    )


def admin_account_ids(db: Session) -> list[int]:
    rows = (
        db.query(AdminRole.account_id)
        .filter(AdminRole.revoked_at.is_(None))
        .order_by(AdminRole.granted_at, AdminRole.id)
        .all()
    )
    return [account_id for (account_id,) in rows]


def enqueue_admins(
    db: Session,
    *,
    event_key: str,
    message_key: str = "admin_alert",
    params: dict | None = None,
    buttons: list | None = None,
    media: dict | None = None,
    except_account_id: int | None = None,
    now: datetime | None = None,
) -> int:
    """Même notification pour chaque admin actif. Rend le nombre d'admins
    visés ; sans admin enregistré, l'erreur est journalisée (personne ne
    serait prévenu)."""
    recipients = [account_id for account_id in admin_account_ids(db) if account_id != except_account_id]
    if not recipients and except_account_id is None:
        logger.error("Alerte admin %s non enregistrée : aucun admin (python -m backend.app.admins)", event_key)
    for account_id in recipients:
        enqueue(
            db, event_key=event_key, account_id=account_id, message_key=message_key,
            params=params, buttons=buttons, media=media, audience=ADMIN, now=now,
        )
    return len(recipients)


def admin_text(text: str) -> dict:
    """Paramètre d'alerte admin : texte écrit par le backend, déjà échappé."""
    return {"text": {"$html": text}}


def _alert_failure(
    db: Session, notification: Notification, error: str, now: datetime, delivery: NotificationDelivery | None = None
) -> None:
    """Alerte admin : la personne n'a peut-être rien reçu. Une alerte par
    notification sans canal (`notification_failed:<notification>`) et une
    par envoi en échec (`notification_failed:delivery:<envoi>`) : les deux
    clés ne se confondent jamais."""
    if notification.event_key.startswith(FAILURE_ALERT_PREFIX):
        return
    suffix = f"delivery:{delivery.id}" if delivery is not None else str(notification.id)
    enqueue_admins(
        db,
        event_key=f"{FAILURE_ALERT_PREFIX}{suffix}",
        message_key="admin_notification_failed",
        params={
            "notification_id": notification.id,
            "account_id": notification.recipient_account_id,
            "event": notification.event_key,
            "error": error,
        },
        now=now,
    )


# --- Rédaction -------------------------------------------------------------------


@dataclass(frozen=True)
class Rendered:
    """Message prêt pour un canal : texte (HTML pour Telegram), boutons
    (lignes de (libellé, action)) et pièce jointe éventuelle."""

    text: str
    buttons: list[list[tuple[str, str]]] = field(default_factory=list)
    media: dict | None = None


def language_of(db: Session, account_id: int) -> str:
    account = db.get(NexisAccount, account_id)
    return account.language if account is not None and account.language in LANGUAGES else "fr"


def _service_label(db: Session, key: str, lang: str) -> str:
    service = db.get(Service, key)
    if service is None:
        return key
    name = getattr(service, f"name_{lang}", None) or service.name_fr
    return f"{service.icon_emoji or ''} {name}".strip()


def _specialty_label(db: Session, service: str, code: str, lang: str) -> str:
    specialty = db.get(Specialty, (service, code))
    if specialty is None:
        return code
    names = specialty.names or {}
    return names.get(lang) or names.get("fr") or code


def trust_line(trust: dict, lang: str) -> str:
    """Ligne de confiance d'un prestataire montrée avec son devis (note,
    missions, réussite, badge, vérifié)."""
    if not trust.get("total_missions"):
        return get_message("trust_new_provider", lang)
    line = get_message(
        "trust_line",
        lang,
        rating=f"{float(trust.get('rating') or 0):.1f}",
        missions=int(trust["total_missions"]),
        success=f"{float(trust.get('success_rate') or 0):.0f}",
    )
    badge = trust.get("badge")
    if badge in ("partner", "expert", "premium", "verified"):
        line += f" · {get_message(f'trust_badge_{badge}', lang)}"
    if trust.get("is_verified"):
        line += f" · {get_message('trust_verified', lang)}"
    return line


def _param(db: Session, value, lang: str, escape):
    if isinstance(value, dict):
        (kind, inner), = value.items()
        if kind == "$service":
            return escape(_service_label(db, inner, lang))
        if kind == "$services":
            return escape(", ".join(_service_label(db, key, lang) for key in inner))
        if kind == "$specialty":
            return escape(_specialty_label(db, inner[0], inner[1], lang))
        if kind == "$yes_no":
            return get_message("yes" if inner else "no", lang)
        if kind == "$message":
            return get_message(inner, lang)
        if kind == "$html":
            return inner
        if kind == "$trust":
            return escape(trust_line(inner, lang))
        if kind == "$quote_lines":
            # Descriptions écrites par le prestataire : échappées pour le canal.
            return lignes_devis.lines_text(inner["lines"], inner["currency"], lang, escape=escape)
    if value is None:
        return ""
    if isinstance(value, (bool, int, float)):
        # Les textes formatent eux-mêmes les nombres ({mission_id:04d}, {amount:.2f}).
        return value
    return escape(str(value))


def render(db: Session, notification: Notification, lang: str | None = None, *, escape=html.escape) -> Rendered:
    """Texte de la notification dans la langue du destinataire. `escape` :
    échappement des valeurs pour le format du canal (HTML pour Telegram)."""
    lang = lang or language_of(db, notification.recipient_account_id)
    values = {name: _param(db, value, lang, escape) for name, value in (notification.params or {}).items()}
    text = get_message(notification.message_key, lang, **values)
    buttons = [
        [(get_message(button["label"], lang), button["action"]) for button in row] for row in (notification.buttons or [])
    ]
    return Rendered(text=text, buttons=buttons, media=notification.media)


# --- Envoi -----------------------------------------------------------------------


@dataclass(frozen=True)
class Outcome:
    """Ce qu'un fournisseur a répondu à un envoi.

    - `sent` : accepté (`message_id` gardé) ;
    - `retry` : refusé avant d'être accepté (fournisseur injoignable avant
      l'envoi, surcharge, erreur du fournisseur) : on peut réessayer ;
    - `uncertain` : requête partie, réponse perdue ;
    - `obsolete` : envoi devenu inutile, arrêté sans alerte admin ;
    - `refused` : refus définitif (personne qui a bloqué le bot...) ;
    - `unconfigured` : l'expéditeur ne peut rien envoyer (jeton absent ou
      refusé, modèle WhatsApp en pause) : la notification attend, sans
      compter d'essai ;
    - `needs_template` (WhatsApp) : message libre refusé, fenêtre de 24 h
      fermée ; rien n'est parti, le modèle validé part tout de suite."""

    kind: str
    message_id: str | None = None
    error: str | None = None
    retry_after: timedelta | None = None


class Transport(Protocol):
    channel: str

    def configured(self) -> bool: ...

    def send(self, db: Session, notification: Notification, delivery: NotificationDelivery) -> Outcome: ...


_TRANSPORTS: dict[str, Transport] = {}


def register_transport(transport: Transport) -> None:
    _TRANSPORTS[transport.channel] = transport


def transport_for(channel: str) -> Transport | None:
    return _TRANSPORTS.get(channel)


def _ready_channels() -> list[str]:
    # Expéditeurs connus : Telegram (backend/app/notify.py), WhatsApp
    # (backend/app/notify_whatsapp.py), push FCM et APNs
    # (backend/app/notify_push.py). Importés ici pour que tout processus qui
    # envoie les ait enregistrés.
    from backend.app import notify, notify_push, notify_whatsapp  # noqa: F401

    return [channel for channel, transport in _TRANSPORTS.items() if transport.configured()]


def ready_push_services() -> set[str]:
    """Services de push configurés sur ce serveur : un service non configuré
    n'est pas tenté (la personne reçoit alors par son bot)."""
    return {channel for channel in _ready_channels() if channel in PUSH_CHANNELS}


@dataclass
class Report:
    sent: int = 0
    retried: int = 0
    uncertain: int = 0
    failed: int = 0
    waiting: int = 0


def notification_of(db: Session, delivery: NotificationDelivery) -> Notification:
    return db.get(Notification, delivery.notification_id)


def recover_interrupted(db: Session, now: datetime) -> int:
    """Envois notés `sending` depuis trop longtemps (expéditeur arrêté
    pendant l'appel) : on ne sait pas si le message est parti, ils deviennent
    incertains. Rend le nombre d'envois repris."""
    stale = (
        db.query(NotificationDelivery)
        .filter(NotificationDelivery.status == SENDING, NotificationDelivery.claimed_at < now - SENDING_STALE_AFTER)
        .with_for_update(skip_locked=True)
        .all()
    )
    for delivery in stale:
        _note_uncertain(db, delivery, "interrupted", now)
        _push_fallback(db, delivery, now)
    db.commit()
    return len(stale)


def _note_uncertain(db: Session, delivery: NotificationDelivery, error: str, now: datetime) -> None:
    delivery.uncertain_count += 1
    delivery.last_error = error[:200]
    if delivery.uncertain_count >= 2:
        _note_failed(db, delivery, error, now)
        return
    delivery.status = UNCERTAIN
    delivery.next_attempt_at = (delivery.claimed_at or now) + UNCERTAIN_RETRY_AFTER


def _note_failed(db: Session, delivery: NotificationDelivery, error: str, now: datetime) -> None:
    delivery.status = FAILED
    delivery.next_attempt_at = None
    delivery.last_error = error[:200]
    if delivery.channel in PUSH_CHANNELS:
        # Pas d'alerte admin : la notification est dans la cloche, et le bot
        # prend le relais si aucun push n'est parti (`_push_fallback`).
        logger.warning("Notification %s : push %s (%s) non parti (%s)", delivery.notification_id, delivery.id, delivery.channel, error)
        return
    logger.error("Notification %s : envoi %s (%s) non parti (%s)", delivery.notification_id, delivery.id, delivery.channel, error)
    _alert_failure(db, notification_of(db, delivery), delivery.last_error, now, delivery)


def _push_fallback(db: Session, delivery: NotificationDelivery, now: datetime) -> bool:
    """Après un push en échec (ou incertain pour une alerte de mission) :
    si aucun push de la notification n'est parti ni ne peut encore partir,
    la notification part par le bot de la personne, une seule fois. La ligne
    de la notification est verrouillée : deux expéditeurs qui finissent deux
    push de la même notification ne décident jamais ensemble. Ne valide pas.
    Rend True si un envoi par bot a été ajouté."""
    if delivery.channel not in PUSH_CHANNELS:
        return False
    notification = (
        db.query(Notification).filter(Notification.id == delivery.notification_id).with_for_update().one()
    )
    siblings = db.query(NotificationDelivery).filter(NotificationDelivery.notification_id == notification.id).all()
    if any(row.channel in CHANNELS for row in siblings):
        return False
    pushes = [row for row in siblings if row.channel in PUSH_CHANNELS]
    mission_alert = notification.message_key in MISSION_ALERT_KEYS
    for row in pushes:
        if row.status == SENT or row.status in (PENDING, SENDING):
            return False
        if row.status == UNCERTAIN and not mission_alert:
            return False
    bot = recipient_channel(db, notification.recipient_account_id)
    if bot is None:
        return False
    try:
        with db.begin_nested():
            db.add(_new_delivery(notification.id, bot, None, now))
            db.flush()
    except IntegrityError:
        return False
    uncertain = [row.id for row in pushes if row.status == UNCERTAIN]
    if uncertain:
        # Alerte de mission : le bot l'a prise, le push incertain n'est pas
        # renvoyé (la personne la recevrait trois fois). La condition sur
        # l'état est relue au moment de l'écriture : un renvoi déjà pris par
        # un autre expéditeur n'est pas touché.
        db.query(NotificationDelivery).filter(
            NotificationDelivery.id.in_(uncertain), NotificationDelivery.status == UNCERTAIN
        ).update(
            {"status": FAILED, "next_attempt_at": None, "last_error": "bot_took_over"}, synchronize_session="fetch"
        )
    logger.info("Notification %s : aucun push parti, envoi par le bot (%s)", notification.id, bot)
    return True


def _reroute_paused_pushes(db: Session, ready: list[str], now: datetime, limit: int) -> int:
    """Push en attente d'un service qui ne peut plus envoyer (clé refusée par
    Google ou Apple, réglage retiré) : ils échouent et la notification part
    par le bot (`_push_fallback`), au lieu d'attendre. Rend leur nombre."""
    paused = [channel for channel in PUSH_CHANNELS if channel not in ready]
    rows = (
        db.query(NotificationDelivery)
        .filter(NotificationDelivery.status.in_((PENDING, UNCERTAIN)), NotificationDelivery.channel.in_(paused))
        .order_by(NotificationDelivery.id)
        .limit(limit)
        .with_for_update(skip_locked=True)
        .all()
    )
    for delivery in rows:
        delivery.status = FAILED
        delivery.next_attempt_at = None
        delivery.last_error = "push_service_unavailable"
        db.flush()
        _push_fallback(db, delivery, now)
    db.commit()
    if rows:
        logger.warning("%s push sans service disponible : relais par les bots", len(rows))
    return len(rows)


def _claim(db: Session, now: datetime, channels: list[str], limit: int) -> list[tuple[int, datetime]]:
    """Prend les envois dus sous verrou, les note `sending` et valide avant
    tout appel au fournisseur."""
    rows = (
        db.query(NotificationDelivery)
        .filter(
            NotificationDelivery.status.in_((PENDING, UNCERTAIN)),
            NotificationDelivery.next_attempt_at <= now,
            NotificationDelivery.channel.in_(channels),
        )
        .order_by(NotificationDelivery.id)
        .limit(limit)
        .with_for_update(skip_locked=True)
        .all()
    )
    claimed = []
    for delivery in rows:
        delivery.status = SENDING
        delivery.claimed_at = now
        delivery.attempts += 1
        claimed.append((delivery.id, now))
    db.commit()
    return claimed


def mark_sent(db: Session, delivery: NotificationDelivery, message_id: str | None, now: datetime) -> None:
    delivery.status = SENT
    delivery.sent_at = now
    delivery.next_attempt_at = None
    delivery.provider_message_id = (message_id or "")[:200] or None
    delivery.last_error = None


def _apply(db: Session, delivery: NotificationDelivery, outcome: Outcome, now: datetime, report: Report) -> None:
    if outcome.kind == "sent":
        mark_sent(db, delivery, outcome.message_id, now)
        report.sent += 1
    elif outcome.kind == "uncertain":
        _note_uncertain(db, delivery, outcome.error or "no_response", now)
        if delivery.status == FAILED:
            report.failed += 1
        else:
            report.uncertain += 1
    elif outcome.kind == "obsolete":
        delivery.status = FAILED
        delivery.next_attempt_at = None
        delivery.last_error = outcome.error or "obsolete"
    elif outcome.kind == "refused":
        _note_failed(db, delivery, outcome.error or "refused", now)
        report.failed += 1
    elif outcome.kind == "needs_template":
        require_template(delivery, outcome.error or "needs_template", now)
        report.retried += 1
    elif outcome.kind == "unconfigured":
        # Personne n'est en faute : on rend l'essai et on attend.
        delivery.status = UNCERTAIN if delivery.uncertain_count else PENDING
        delivery.attempts -= 1
        delivery.next_attempt_at = now + RETRY_DELAYS[0]
        delivery.last_error = (outcome.error or "unconfigured")[:200]
        report.waiting += 1
    else:  # retry
        if delivery.attempts >= MAX_ATTEMPTS:
            _note_failed(db, delivery, outcome.error or "retry", now)
            report.failed += 1
            return
        delay = outcome.retry_after or RETRY_DELAYS[min(delivery.attempts, len(RETRY_DELAYS)) - 1]
        delivery.status = UNCERTAIN if delivery.uncertain_count else PENDING
        delivery.next_attempt_at = now + delay
        delivery.last_error = (outcome.error or "retry")[:200]
        report.retried += 1


# --- Statuts tardifs du fournisseur (WhatsApp) -------------------------------------


def require_template(delivery: NotificationDelivery, error: str, now: datetime) -> None:
    """Message libre refusé parce que la fenêtre de 24 h est fermée : rien
    n'est arrivé chez la personne. L'envoi repart tout de suite, en modèle
    validé."""
    delivery.template_required = True
    delivery.status = PENDING
    delivery.sent_at = None
    delivery.provider_message_id = None
    delivery.next_attempt_at = now
    delivery.last_error = error[:200]


def confirm_delivery(db: Session, delivery: NotificationDelivery, message_id: str, now: datetime) -> bool:
    """Le fournisseur dit avoir pris ou remis le message : un envoi en cours
    ou incertain devient `sent`, sans renvoi. Rend True si l'état a changé."""
    if delivery.status in (SENDING, UNCERTAIN):
        mark_sent(db, delivery, message_id, now)
        return True
    if delivery.status == SENT and not delivery.provider_message_id:
        delivery.provider_message_id = message_id[:200]
        return True
    return False


def delivery_failed(db: Session, delivery: NotificationDelivery, error: str, now: datetime, *, window_closed: bool) -> bool:
    """Le fournisseur dit, après coup, qu'il n'a pas remis le message.
    Fenêtre fermée pour un message libre : on repart en modèle. Sinon :
    échec, l'admin est prévenu. Rend True si l'état a changé."""
    if delivery.status not in (SENDING, UNCERTAIN, SENT):
        return False
    if window_closed and not delivery.template_required:
        require_template(delivery, error, now)
        return True
    delivery.sent_at = None
    _note_failed(db, delivery, error, now)
    return True


def send_due(db: Session | None = None, *, now: datetime | None = None, limit: int = BATCH_SIZE) -> Report:
    """Envoie les envois dus des canaux configurés. Sûr à lancer en même
    temps depuis plusieurs processus (verrous de ligne). Ne lève pas pour un
    envoi : une erreur inattendue de l'expéditeur le rend incertain (on ne
    sait pas si la requête est partie)."""
    own = db is None
    db = db or database.SessionLocal()
    report = Report()
    clock = (lambda: now) if now is not None else _utcnow
    try:
        recover_interrupted(db, clock())
        channels = _ready_channels()
        _reroute_paused_pushes(db, channels, clock(), limit)
        if not channels:
            return report
        for delivery_id, claimed_at in _claim(db, clock(), channels, limit):
            delivery = db.get(NotificationDelivery, delivery_id)
            try:
                outcome = _TRANSPORTS[delivery.channel].send(db, notification_of(db, delivery), delivery)
            except Exception as error:  # noqa: BLE001 - une ligne n'arrête jamais les autres
                logger.exception("Notification %s : erreur de l'expéditeur (envoi %s)", delivery.notification_id, delivery_id)
                db.rollback()
                outcome = Outcome("uncertain", error=f"sender_error:{type(error).__name__}")
            delivery = (
                db.query(NotificationDelivery)
                .filter(NotificationDelivery.id == delivery_id)
                .with_for_update()
                .one_or_none()
            )
            if delivery is None or delivery.status != SENDING or delivery.claimed_at != claimed_at:
                # Reprise par un autre expéditeur entre-temps (envoi jugé
                # interrompu) : son état fait foi. Jamais d'envoi disparu
                # (seul un envoi `pending` est annulé), mais on ne s'arrête
                # pas pour autant.
                db.commit()
                continue
            _apply(db, delivery, outcome, clock(), report)
            _push_fallback(db, delivery, clock())
            db.commit()
        return report
    finally:
        if own:
            db.close()


def send_pending_in_background() -> None:
    """Envoi juste après une demande HTTP qui a créé des notifications. Ne
    lève jamais : la tâche planifiée `envoi-notifications` repasse chaque
    minute."""
    try:
        send_due()
    except Exception:  # noqa: BLE001
        logger.exception("Envoi des notifications après la demande : échec, la tâche planifiée reprendra")
