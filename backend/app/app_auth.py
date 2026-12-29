"""Codes de connexion de l'application mobile (étape 1, PR 2).

Plan : app-mobile/plan-etape1-connexion-api-2026-11-07.md, sections 5.1 à 5.4.

Ce module est la seule source des règles de connexion par code :

- **où part le code** : décidé ici à partir du numéro, jamais par l'app ;
- **numéro prouvé** : seul un numéro prouvé (contact Telegram de
  l'expéditeur, numéro donné par Meta avec un message WhatsApp) remplit `accounts.phone_e164` ;
  un numéro déjà prouvé sur un autre compte n'est jamais déplacé ;
- **code** : 6 chiffres tirés par `secrets`, haché avec une clé serveur
  (HMAC-SHA256, lié à la demande), valable 10 minutes, usage unique,
  5 essais au plus, et seulement pour la clé d'appareil qui l'a demandé ;
- **limites** : par numéro, par appareil et par adresse réseau, lues dans
  `login_challenges` (la base, une seule source), sous verrou par numéro
  sur Postgres pour que deux demandes simultanées ne dépassent pas la limite.

En cas de doute (clé de hachage absente, canal d'envoi pas encore branché),
on refuse : aucune demande n'est créée.

L'API de l'app l'appelle (backend/app/public.py) ; le bot Telegram par
`/api/bot/app-login/telegram-contact`, le service WhatsApp par
`/api/whatsapp/app-login`.

Par Telegram comme par WhatsApp, c'est la personne qui écrit au bot depuis
le lien de l'app (jeton de démarrage à usage unique, lié à la demande, jamais
le code) : le bot sait alors quel compte Telegram ou quelle identité WhatsApp
écrit, et avec quel numéro. Le code ne part qu'à elle, et seulement si ce
numéro est celui tapé dans l'app et qu'il n'est pas prouvé par un autre
compte. Par WhatsApp (étape 8 du plan WhatsApp), le numéro est celui que
Meta donne avec le message ; un numéro masqué ne prouve rien. Un numéro
réattribué par l'opérateur n'ouvre donc pas le compte de l'ancien titulaire.

Codes faux : 5 essais par demande, et 5 codes faux en 10 minutes pour un
numéro, tous canaux confondus, bloquent ce numéro 15 minutes (ni nouvelle
demande, ni vérification). Une nouvelle demande pour un numéro attend 60 s.

Entrée par lien (décision de Ben du 28/12/2026). Par Telegram et WhatsApp,
l'app ne demande plus le numéro : le bot le tient du canal, et répond avec un
lien au lieu d'un code (`proof = 'link'`). Règles :

- le lien ne vaut que pour le téléphone qui a fait la demande : il faut la
  signature de sa clé. Transféré, intercepté ou ouvert ailleurs, il n'ouvre
  rien ;
- l'arrivée du message dans le bot n'ouvre jamais rien toute seule : une
  personne piégée qui envoie le message d'un inconnu reçoit le lien chez elle,
  et l'inconnu n'a rien ;
- le jeton est placé après le `#` de l'adresse : ni le serveur, ni ses
  journaux, ni les aperçus de liens de WhatsApp et Telegram ne le voient, et
  ouvrir la page ne consomme rien. Seule la demande signée de l'app le
  consomme, une fois ;
- la base ne garde que son empreinte ; valable 10 minutes, 5 essais.

Les versions de l'app qui tapent encore un code continuent sans changement.

Code par SMS (`backend/app/sms.py`) : proposé seulement si un fournisseur est
branché. Le numéro est tapé, le code prouve qu'on le détient. Un numéro
réattribué ne doit pas ouvrir le compte de l'ancien titulaire : un compte
relié à Telegram ou WhatsApp ne s'ouvre donc jamais par SMS (la personne
reçoit un SMS qui lui dit d'utiliser sa messagerie).
"""

from __future__ import annotations

import hashlib
import hmac
import logging
import os
import re
import secrets
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from urllib.parse import urlparse

from sqlalchemy import func, text
from sqlalchemy.orm import Session

import nexis_config
from backend.app import ledger, sms, transactions
from backend.app.models import (
    LOGIN_PROOFS,
    MAX_CODE_ATTEMPTS,
    AuthEvent,
    ChannelIdentity,
    LoginChallenge,
    LoginFailure,
    NexisAccount,
)
from messages import get_message

logger = logging.getLogger("nexis.connexion")

CODE_TTL = timedelta(minutes=10)
CODE_DIGITS = 6
# Le lien vaut 10 minutes à partir du moment où le bot l'envoie.
LINK_TTL = timedelta(minutes=10)
TELEGRAM_START_PREFIX = "app_"

# Limites de demandes de code (section 5.4 du plan).
PHONE_PER_HOUR = 3
PHONE_PER_DAY = 10
DEVICE_PER_HOUR = 5
IP_PER_HOUR = 20
# Demandes de lien : rien à deviner et rien à payer, donc un peu plus larges
# (revenir de WhatsApp sans avoir envoyé le message refait une demande).
LINK_DEVICE_PER_HOUR = 10
LINK_PER_PHONE_HOUR = 10
LINK_PER_PHONE_DAY = 30
# SMS partis en 24 h, tous numéros confondus : borne la dépense.
SMS_PER_DAY_ENV = "NEXIS_SMS_DAILY_LIMIT"
DEFAULT_SMS_PER_DAY = 300
# Renvoi d'un code : 60 s au moins entre deux demandes pour un numéro.
RESEND_AFTER = timedelta(seconds=60)
# Blocage d'un numéro après des codes faux, tous canaux confondus.
PHONE_MAX_FAILURES = 5
PHONE_FAILURE_WINDOW = CODE_TTL
PHONE_LOCK = timedelta(minutes=15)

# Canaux des codes. Telegram : toujours (le bot affiche le code). WhatsApp :
# seulement quand le backend peut répondre sur WhatsApp
# (backend/app/notify_whatsapp.py) et connaît le numéro de NexisHub. SMS :
# seulement avec un fournisseur branché (backend/app/sms.py).
ALL_DELIVERIES = ("telegram", "whatsapp", "sms")
# Canaux où un bot répond : eux seuls peuvent envoyer un lien.
BOT_DELIVERIES = ("telegram", "whatsapp")
# Numéro WhatsApp de NexisHub (chiffres, indicatif compris) : le lien de
# l'app ouvre la conversation avec lui (wa.me).
WHATSAPP_NUMBER_ENV = "NEXIS_WHATSAPP_NUMBER"

# Adresse publique (https) du serveur de l'app, où s'ouvre le lien du bot
# (page /entrer, backend/app/entree_web.py). Sans elle, aucun lien : l'app
# demande alors un code, comme avant.
LINK_URL_ENV = "NEXIS_APP_LINK_URL"
LINK_PATH = "/entrer"

_E164 = re.compile(r"^\+[1-9]\d{7,14}$")
# Mobiles de la RDC : les seuls à qui un SMS (payant) peut partir.
_DRC_MOBILE = re.compile(r"^\+243[89]\d{8}$")
_START_TOKEN = re.compile(r"^[A-Za-z0-9_-]{32}$")


class AuthError(Exception):
    """Refus d'une étape de connexion. `code` est stable et traduit par les
    canaux ; `http_status` sert aux routes."""

    def __init__(self, code: str, http_status: int = 400):
        super().__init__(code)
        self.code = code
        self.http_status = http_status


@dataclass(frozen=True)
class ChallengeCreated:
    public_id: str
    delivery: str
    expires_at: datetime
    # Jeton du lien qui ouvre le bot (Telegram ou WhatsApp) ; aucun par SMS.
    # Le jeton en clair n'est rendu qu'ici : la base n'en garde que l'empreinte.
    start_token: str | None = field(repr=False)
    proof: str = "code"
    # Par SMS seulement : ce qui doit partir au numéro tapé, une fois la
    # demande validée (`send_sms`).
    sms_key: str | None = None
    sms_code: str | None = field(default=None, repr=False)


@dataclass(frozen=True)
class Issued:
    """Ce que le bot remet à la personne : un code à taper, ou le jeton d'un
    lien (`login_link`). Jamais les deux."""

    expires_at: datetime
    code: str | None = field(default=None, repr=False)
    link_token: str | None = field(default=None, repr=False)


@dataclass(frozen=True)
class VerifiedChallenge:
    """Code ou lien juste : le compte à qui ouvrir une session (PR 3), et si ce
    compte existait déjà (délai de 72 h sur l'argent sortant pour un appareil
    ajouté à un compte existant). `phone` : le numéro prouvé, que l'app n'a pas
    vu passer quand la personne est entrée par un lien."""

    account_id: int
    existing_account: bool
    source_identity_id: int | None = None
    phone: str | None = field(default=None, repr=False)


def _utcnow() -> datetime:
    return datetime.utcnow()


def _sha256(value: str) -> str:
    return hashlib.sha256(value.encode()).hexdigest()


def _code_key() -> bytes:
    key = os.getenv("APP_CODE_HMAC_KEY", "")
    if len(key) < 32:
        # Sans clé solide, on ne crée ni ne vérifie aucun code.
        raise AuthError("auth_not_configured", 503)
    return key.encode()


def _code_hash(public_id: str, code: str) -> str:
    return hmac.new(_code_key(), f"{public_id}:{code}".encode(), hashlib.sha256).hexdigest()


def normalize_phone(raw: str | None) -> str:
    """Numéro au format E.164 (`+243812345678`). Telegram envoie parfois le
    numéro sans `+` : il est ajouté. Tout autre format est refusé."""
    if not raw:
        raise AuthError("invalid_phone")
    phone = re.sub(r"[\s\-().]", "", raw)
    if phone.startswith("00"):
        phone = "+" + phone[2:]
    elif not phone.startswith("+"):
        phone = "+" + phone
    if not _E164.match(phone):
        raise AuthError("invalid_phone")
    return phone


def _event(db: Session, type_: str, result: str, *, account_id=None, ip_hash=None, now=None) -> None:
    db.add(AuthEvent(account_id=account_id, type=type_, result=result, ip_hash=ip_hash, created_at=now or _utcnow()))


def record_event(db: Session, type_: str, result: str, *, account_id=None) -> None:
    """Ajoute une ligne au journal d'audit (sans numéro, code ni jeton). Ne
    valide pas la transaction."""
    _event(db, type_, result, account_id=account_id)


def _lock_phone(db: Session, phone: str) -> None:
    """Verrou de transaction par numéro (Postgres) : les comptages de limite
    et la création de la demande se font sans qu'une demande simultanée pour
    le même numéro s'intercale. SQLite n'a qu'un écrivain à la fois."""
    if db.get_bind().dialect.name == "postgresql":
        key = int.from_bytes(hashlib.sha256(f"app-login:{phone}".encode()).digest()[:8], "big", signed=True)
        db.execute(text("SELECT pg_advisory_xact_lock(:key)"), {"key": key})


def _asked_within(db: Session, phone: str, since: datetime) -> bool:
    """Une demande pour ce numéro strictement après `since` (60 s pile
    après la précédente, une nouvelle demande passe)."""
    return (
        db.query(LoginChallenge.id).filter(LoginChallenge.phone_e164 == phone, LoginChallenge.created_at > since).first()
        is not None
    )


def _count_since(db: Session, column, value, since: datetime) -> int:
    return (
        db.query(func.count(LoginChallenge.id))
        .filter(column == value, LoginChallenge.created_at >= since)
        .scalar()
    )


def account_with_proven_phone(db: Session, phone: str) -> NexisAccount | None:
    return (
        db.query(NexisAccount)
        .filter(NexisAccount.phone_e164 == phone, NexisAccount.phone_verified_at.isnot(None))
        .one_or_none()
    )


def prove_phone(db: Session, account_id: int, phone: str, *, now: datetime | None = None) -> bool:
    """Enregistre sur le compte un numéro que le canal a prouvé. Ne valide pas
    la transaction (l'appelant le fait).

    Refus sans rien changer (False) si ce numéro est déjà le numéro prouvé
    d'un autre compte : un numéro ne déplace jamais un compte, ni son argent
    (numéros réattribués, docs/ARCHITECTURE_WHATSAPP.md). L'événement est
    journalisé pour l'admin."""
    now = now or _utcnow()
    phone = normalize_phone(phone)
    holder = account_with_proven_phone(db, phone)
    if holder is not None and holder.id != account_id:
        _event(db, "phone_conflict", "refused", account_id=account_id, now=now)
        return False
    account = db.get(NexisAccount, account_id, with_for_update=True)
    if account is None:
        raise AuthError("account_not_found", 404)
    if account.phone_e164 == phone and account.phone_verified_at is not None:
        return True
    changed = account.phone_verified_at is not None
    account.phone_e164 = phone
    account.phone_verified_at = now
    _event(db, "phone_changed" if changed else "phone_proven", "accepted", account_id=account_id, now=now)
    return True


def available_deliveries() -> tuple[str, ...]:
    from backend.app import notify_whatsapp

    ready = {
        "telegram": True,
        "whatsapp": notify_whatsapp.WhatsAppTransport().configured() and whatsapp_number() is not None,
        "sms": sms.configured(),
    }
    return tuple(delivery for delivery in ALL_DELIVERIES if ready[delivery])


def link_base() -> str | None:
    """Adresse publique du serveur de l'app, sans barre finale. En https
    seulement ; `http://localhost` passe sur le PC de développement."""
    raw = os.getenv(LINK_URL_ENV, "").strip().rstrip("/")
    url = urlparse(raw)
    if not url.hostname or url.query or url.fragment or url.username:
        return None
    local = url.scheme == "http" and url.hostname in ("localhost", "127.0.0.1")
    if url.scheme != "https" and not (local and nexis_config.environnement() == "developpement"):
        return None
    return raw


def link_deliveries() -> tuple[str, ...]:
    """Canaux dont le bot répond avec un lien (`/config`, `link_channels`)."""
    if link_base() is None:
        return ()
    return tuple(delivery for delivery in available_deliveries() if delivery in BOT_DELIVERIES)


def login_link(token: str, language: str = "fr") -> str:
    """Le lien que le bot envoie. Le jeton est après le `#` : le navigateur ne
    l'envoie à aucun serveur."""
    base = link_base()
    if base is None:
        raise AuthError("auth_not_configured", 503)
    return f"{base}{LINK_PATH}?l={language if language in ('fr', 'ln', 'en') else 'fr'}#{token}"


def _sms_per_day() -> int:
    raw = os.getenv(SMS_PER_DAY_ENV, "").strip()
    return int(raw) if raw.isdigit() else DEFAULT_SMS_PER_DAY


def has_messenger(db: Session, account_id: int) -> bool:
    """Ce compte est-il relié à Telegram ou WhatsApp, même suspendu ? Alors
    un SMS ne l'ouvre jamais."""
    return (
        db.query(ChannelIdentity.id)
        .filter(ChannelIdentity.account_id == account_id, ChannelIdentity.channel.in_(BOT_DELIVERIES))
        .first()
        is not None
    )


def whatsapp_number() -> str | None:
    raw = os.getenv(WHATSAPP_NUMBER_ENV, "").strip().lstrip("+")
    return raw if re.fullmatch(r"[1-9]\d{7,14}", raw) else None


def _phone_locked(db: Session, phone: str, now: datetime) -> bool:
    """5 codes faux en 10 minutes pour ce numéro, le dernier il y a moins de
    15 minutes."""
    recent = [
        failed_at
        for (failed_at,) in db.query(LoginFailure.failed_at)
        .filter(LoginFailure.phone_e164 == phone, LoginFailure.failed_at > now - PHONE_LOCK - PHONE_FAILURE_WINDOW)
        .order_by(LoginFailure.failed_at.desc(), LoginFailure.id.desc())
        .limit(PHONE_MAX_FAILURES)
    ]
    if len(recent) < PHONE_MAX_FAILURES or recent[0] <= now - PHONE_LOCK:
        return False
    # Les plus anciens, plus de 10 minutes avant le dernier : pas une série.
    return recent[0] - recent[-1] <= PHONE_FAILURE_WINDOW


LOGIN_FAILURE_RETENTION = timedelta(hours=1)


def purge_login_failures(db: Session, *, now: datetime | None = None) -> int:
    """Efface les codes faux de plus d'une heure (tâche planifiée) : le
    blocage n'en lit que les 25 dernières minutes, et le numéro n'est pas
    gardé plus longtemps que nécessaire."""
    now = now or _utcnow()
    deleted = (
        db.query(LoginFailure)
        .filter(LoginFailure.failed_at < now - LOGIN_FAILURE_RETENTION)
        .delete(synchronize_session=False)
    )
    db.commit()
    return deleted


def create_challenge(
    db: Session,
    *,
    phone: str | None = None,
    delivery: str,
    device_key_thumbprint: str,
    proof: str = "code",
    ip_hash: str | None = None,
    now: datetime | None = None,
) -> ChallengeCreated:
    """Nouvelle demande de connexion. La réponse ne dit jamais si le numéro
    est connu : pour un compte existant, le code ne partira que si le canal
    choisi est relié à ce compte (vérifié à l'envoi).

    `proof="link"` : sans numéro, le bot le donnera avec le lien. Par SMS, le
    code est tiré ici ; l'appelant l'envoie avec `send_sms` une fois la demande
    enregistrée."""
    now = now or _utcnow()
    _code_key()  # refus immédiat si la clé manque
    if delivery not in ALL_DELIVERIES or proof not in LOGIN_PROOFS:
        raise AuthError("invalid_delivery")
    if delivery not in (link_deliveries() if proof == "link" else available_deliveries()):
        raise AuthError("delivery_unavailable", 503)
    if not re.fullmatch(r"[0-9a-f]{64}", device_key_thumbprint or ""):
        raise AuthError("invalid_device_key")
    phone = normalize_phone(phone) if proof == "code" else None
    if delivery == "sms" and not _DRC_MOBILE.fullmatch(phone):
        raise AuthError("invalid_phone")

    hour_ago, day_ago = now - timedelta(hours=1), now - timedelta(days=1)
    if proof == "link":
        _lock_phone(db, f"device:{device_key_thumbprint}")
        limited = False
        per_device = LINK_DEVICE_PER_HOUR
    else:
        if delivery == "sms":
            # Un seul compteur de dépense pour tous : les demandes par SMS
            # passent une à une.
            _lock_phone(db, "sms-budget")
        _lock_phone(db, phone)
        limited = (
            _phone_locked(db, phone, now)
            or _asked_within(db, phone, now - RESEND_AFTER)
            or _count_since(db, LoginChallenge.phone_e164, phone, hour_ago) >= PHONE_PER_HOUR
            or _count_since(db, LoginChallenge.phone_e164, phone, day_ago) >= PHONE_PER_DAY
        )
        per_device = DEVICE_PER_HOUR
    limited = (
        limited
        or _count_since(db, LoginChallenge.device_key_thumbprint, device_key_thumbprint, hour_ago) >= per_device
        or (ip_hash is not None and _count_since(db, LoginChallenge.ip_hash, ip_hash, hour_ago) >= IP_PER_HOUR)
    )
    if limited:
        _event(db, "challenge_requested", "rate_limited", ip_hash=ip_hash, now=now)
        db.commit()
        raise AuthError("rate_limited", 429)
    if delivery == "sms" and _count_since(db, LoginChallenge.delivery, "sms", day_ago) >= _sms_per_day():
        logger.error("Plafond de SMS de connexion atteint (%s en 24 h) : aucun autre SMS ne part", _sms_per_day())
        _event(db, "challenge_requested", "sms_budget", ip_hash=ip_hash, now=now)
        db.commit()
        raise AuthError("delivery_unavailable", 503)

    holder = account_with_proven_phone(db, phone) if phone is not None else None
    start_token = secrets.token_urlsafe(24) if delivery != "sms" else None
    challenge = LoginChallenge(
        public_id=secrets.token_hex(16),
        phone_e164=phone,
        purpose="login" if holder is not None else "signup",
        delivery=delivery,
        proof=proof,
        account_id=holder.id if holder is not None else None,
        device_key_thumbprint=device_key_thumbprint,
        telegram_start_hash=_sha256(start_token) if start_token is not None else None,
        attempts=0,
        ip_hash=ip_hash,
        created_at=now,
        expires_at=now + CODE_TTL,
    )
    sms_key = sms_code = None
    if delivery == "sms":
        if holder is not None and has_messenger(db, holder.id):
            sms_key = "sms_login_use_messenger"
        else:
            sms_key, sms_code = "sms_login_code", _new_code()
            challenge.code_hash = _code_hash(challenge.public_id, sms_code)
    db.add(challenge)
    _event(db, "challenge_requested", "accepted", account_id=challenge.account_id, ip_hash=ip_hash, now=now)
    db.commit()
    return ChallengeCreated(challenge.public_id, delivery, challenge.expires_at, start_token, proof, sms_key, sms_code)


def _new_code() -> str:
    return f"{secrets.randbelow(10 ** CODE_DIGITS):0{CODE_DIGITS}d}"


def send_sms(db: Session, created: ChallengeCreated, language: str = "fr") -> None:
    """Envoie le SMS d'une demande déjà enregistrée. Échec du fournisseur :
    refus clair (`sms_failed`), la personne peut choisir un autre moyen. La
    demande reste comptée dans les limites : un fournisseur en panne ne fait
    pas repartir les SMS sans fin."""
    challenge = db.query(LoginChallenge).filter(LoginChallenge.public_id == created.public_id).one()
    values = {"code": created.sms_code} if created.sms_code is not None else {}
    sent = sms.send(challenge.phone_e164, get_message(created.sms_key, language, **values))
    _event(db, "code_issued", "sms_sent" if sent else "sms_failed", account_id=challenge.account_id)
    db.commit()
    if not sent:
        raise AuthError("sms_failed", 503)


def issue_code_for_telegram_contact(
    db: Session,
    *,
    start_token: str,
    telegram_id: int,
    contact_phone: str,
    now: datetime | None = None,
) -> Issued:
    """La personne a ouvert le bot par le lien de l'app et partagé son propre
    contact (le bot l'a vérifié : contact de l'expéditeur). Le backend prouve
    le numéro, rattache la demande au compte de ce Telegram, et rend le code
    ou le jeton du lien que le bot affiche. Un seul par demande."""
    return _issue_code(
        db, start_token=start_token, channel=ledger.TELEGRAM, external_id=telegram_id, phone=contact_phone, now=now
    )


def issue_code_for_whatsapp(
    db: Session,
    *,
    start_token: str,
    bsuid: str,
    phone: str | None,
    now: datetime | None = None,
) -> Issued:
    """La personne a envoyé au bot WhatsApp le message préparé par le lien de
    l'app. `bsuid` et `phone` viennent du webhook signé de Meta (identité qui
    écrit et numéro de son WhatsApp) : rien de ce que la personne tape ne
    prouve un numéro. Numéro masqué : refus (`phone_hidden`). Le code (ou le
    lien) est envoyé par le backend à cette identité (jamais rendu au service)."""
    if not phone:
        _code_key()
        raise AuthError("phone_hidden")
    return _issue_code(db, start_token=start_token, channel=ledger.WHATSAPP, external_id=bsuid, phone=phone, now=now)


def _issue_code(db: Session, *, start_token: str, channel: str, external_id, phone: str, now: datetime | None) -> Issued:
    """Valide par `transactions.commit` : dans la transaction de la clé
    d'idempotence d'un message WhatsApp, tout est écrit en une fois."""
    now = now or _utcnow()
    _code_key()
    event = f"{channel}_contact"
    if not _START_TOKEN.fullmatch(start_token or ""):
        raise AuthError("link_invalid")
    challenge = (
        db.query(LoginChallenge)
        .filter(LoginChallenge.telegram_start_hash == _sha256(start_token))
        .with_for_update()
        .one_or_none()
    )
    if (
        challenge is None
        or challenge.delivery != channel
        or challenge.code_hash is not None
        or challenge.link_hash is not None
        or challenge.consumed_at is not None
        or challenge.expires_at <= now
    ):
        raise AuthError("link_invalid")

    phone = normalize_phone(phone)
    by_link = challenge.proof == "link"
    if by_link:
        # Rien n'a été tapé dans l'app : le numéro du canal est le bon. Des
        # codes faux sur ce numéro ne le bloquent pas ici : un lien ne se
        # devine pas, et personne ne peut ainsi fermer la porte d'un autre.
        if link_base() is None:
            raise AuthError("auth_not_configured", 503)
        _lock_phone(db, phone)
        if (
            _count_since(db, LoginChallenge.phone_e164, phone, now - timedelta(hours=1)) >= LINK_PER_PHONE_HOUR
            or _count_since(db, LoginChallenge.phone_e164, phone, now - timedelta(days=1)) >= LINK_PER_PHONE_DAY
        ):
            raise AuthError("rate_limited", 429)
    else:
        if phone != challenge.phone_e164:
            _event(db, event, "phone_mismatch", account_id=challenge.account_id, now=now)
            transactions.commit(db)
            raise AuthError("phone_mismatch")
        if _phone_locked(db, phone, now):
            raise AuthError("too_many_attempts", 429)

    try:
        channel_account_id = ledger.account_id_for(db, channel, external_id)
    except ledger.ChannelIdentitySuspended as error:
        raise AuthError("channel_identity_suspended", 403) from error
    holder = account_with_proven_phone(db, phone)
    if holder is not None:
        # Numéro déjà prouvé sur un compte : le code ne va qu'au Telegram ou
        # au WhatsApp de ce compte-là, jamais à un autre (numéro réattribué,
        # conflit).
        if channel_account_id != holder.id:
            _event(db, event, "phone_conflict", account_id=channel_account_id, now=now)
            transactions.commit(db)
            # Compte ouvert par SMS : la personne vient de prouver ce numéro,
            # on lui dit par où entrer.
            raise AuthError("phone_conflict" if has_messenger(db, holder.id) else "phone_uses_sms", 409)
        account_id, existing = holder.id, True
    elif channel_account_id is not None:
        if not prove_phone(db, channel_account_id, phone, now=now):  # pragma: no cover - holder vérifié juste au-dessus
            transactions.commit(db)
            raise AuthError("phone_conflict", 409)
        account_id, existing = channel_account_id, True
    else:
        account_id = ledger.account_id_for(db, channel, external_id, create=True)
        if not prove_phone(db, account_id, phone, now=now):  # pragma: no cover
            transactions.commit(db)
            raise AuthError("phone_conflict", 409)
        existing = False

    identity = ledger.channel_identity(db, channel, external_id)
    if identity is None or identity.suspended_at is not None or identity.account_id != account_id:
        raise AuthError("channel_identity_suspended", 403)
    challenge.source_identity_id = identity.id
    challenge.account_id = account_id
    challenge.purpose = "login" if existing else "signup"
    if by_link:
        link_token = secrets.token_urlsafe(24)
        challenge.phone_e164 = phone
        challenge.link_hash = _sha256(link_token)
        challenge.expires_at = now + LINK_TTL
        issued = Issued(challenge.expires_at, link_token=link_token)
    else:
        code = _new_code()
        challenge.code_hash = _code_hash(challenge.public_id, code)
        challenge.expires_at = min(challenge.expires_at, now + CODE_TTL)
        issued = Issued(challenge.expires_at, code=code)
    _event(db, "link_issued" if by_link else "code_issued", "accepted", account_id=account_id, now=now)
    transactions.commit(db)
    return issued


def verify_code(
    db: Session,
    *,
    public_id: str,
    code: str,
    device_key_thumbprint: str,
    now: datetime | None = None,
    commit: bool = True,
) -> VerifiedChallenge:
    """Vérifie un code. Chaque échec compte un essai, enregistré même quand
    la demande est refusée. Un code juste consomme la demande : il ne sert
    qu'une fois. Les refus ne disent pas pourquoi le code est faux (demande
    inconnue, autre appareil, mauvais chiffres : même réponse).

    `commit=False` : un code juste n'est pas encore validé en base, pour que
    l'appelant consomme le code et ouvre la session dans la même transaction
    (`app_sessions.sign_in`) : jamais de code consommé sans session, ni
    l'inverse. Les échecs, eux, sont toujours enregistrés."""
    now = now or _utcnow()
    _code_key()  # clé requise avant tout
    challenge = (
        db.query(LoginChallenge)
        .filter(LoginChallenge.public_id == (public_id or ""))
        .with_for_update()
        .one_or_none()
    )
    if challenge is None or challenge.consumed_at is not None or challenge.proof != "code":
        raise AuthError("invalid_code")
    if not source_identity_active(db, challenge.source_identity_id, challenge.account_id, challenge.created_at):
        raise AuthError("invalid_code")
    _lock_phone(db, challenge.phone_e164)
    if challenge.attempts >= MAX_CODE_ATTEMPTS or _phone_locked(db, challenge.phone_e164, now):
        raise AuthError("too_many_attempts", 429)
    if challenge.expires_at <= now:
        raise AuthError("code_expired")

    by_sms = challenge.delivery == "sms"
    good = (
        # Par SMS, le compte se crée quand le code est juste, pas avant : une
        # demande pour le numéro d'un autre ne laisse aucun compte vide.
        (challenge.account_id is not None or by_sms)
        and challenge.code_hash is not None
        and re.fullmatch(rf"\d{{{CODE_DIGITS}}}", code or "") is not None
        and hmac.compare_digest(challenge.device_key_thumbprint, device_key_thumbprint or "")
        and hmac.compare_digest(challenge.code_hash, _code_hash(challenge.public_id, code))
    )
    if not good:
        challenge.attempts += 1
        if challenge.code_hash is not None:
            # Seul un code réellement remis compte pour le numéro : une
            # demande sans code (que n'importe qui peut créer) ne bloque pas
            # le numéro d'un autre.
            db.add(LoginFailure(phone_e164=challenge.phone_e164, failed_at=now))
        _event(db, "code_verified", "refused", account_id=challenge.account_id, now=now)
        db.commit()
        if challenge.attempts >= MAX_CODE_ATTEMPTS or _phone_locked(db, challenge.phone_e164, now):
            raise AuthError("too_many_attempts", 429)
        raise AuthError("invalid_code")

    if by_sms:
        challenge.account_id, existing = _account_by_sms(db, challenge.phone_e164, now)
        challenge.purpose = "login" if existing else "signup"
    return _consumed(db, challenge, "code_verified", now, commit)


def _consumed(db: Session, challenge: LoginChallenge, event: str, now: datetime, commit: bool) -> VerifiedChallenge:
    """Code ou lien juste : la demande ne servira plus."""
    challenge.consumed_at = now
    _event(db, event, "accepted", account_id=challenge.account_id, now=now)
    if commit:
        db.commit()
    return VerifiedChallenge(
        challenge.account_id, existing_account=challenge.purpose == "login",
        source_identity_id=challenge.source_identity_id, phone=challenge.phone_e164,
    )


def _account_by_sms(db: Session, phone: str, now: datetime) -> tuple[int, bool]:
    """(compte, existait déjà) d'un numéro prouvé par SMS. Règle relue ici,
    sous le verrou du numéro : le compte a pu être relié à une messagerie
    depuis l'envoi du code."""
    holder = account_with_proven_phone(db, phone)
    if holder is not None:
        if has_messenger(db, holder.id):
            db.rollback()
            raise AuthError("phone_conflict", 409)
        return holder.id, True
    account = NexisAccount()
    db.add(account)
    db.flush()
    if not prove_phone(db, account.id, phone, now=now):  # pragma: no cover - holder vérifié juste au-dessus
        db.rollback()
        raise AuthError("phone_conflict", 409)
    return account.id, False


def verify_link(
    db: Session,
    *,
    public_id: str,
    link_token: str,
    device_key_thumbprint: str,
    now: datetime | None = None,
    commit: bool = True,
) -> VerifiedChallenge:
    """Vérifie le lien reçu du bot, comme `verify_code` : seulement pour le
    téléphone qui a fait la demande, une seule fois, 10 minutes, 5 essais.
    Même réponse (`login_link_invalid`) pour un lien inconnu, déjà servi ou
    d'un autre téléphone. Un lien faux ne bloque pas le numéro : rien ne se
    devine, et n'importe quelle page peut essayer d'ouvrir l'app."""
    now = now or _utcnow()
    _code_key()
    challenge = (
        db.query(LoginChallenge)
        .filter(LoginChallenge.public_id == (public_id or ""))
        .with_for_update()
        .one_or_none()
    )
    if (
        challenge is None
        or challenge.proof != "link"
        or challenge.consumed_at is not None
        or challenge.attempts >= MAX_CODE_ATTEMPTS
        or not source_identity_active(db, challenge.source_identity_id, challenge.account_id, challenge.created_at)
    ):
        raise AuthError("login_link_invalid")
    if challenge.expires_at <= now:
        raise AuthError("login_link_expired")
    good = (
        challenge.account_id is not None
        and challenge.link_hash is not None
        and _START_TOKEN.fullmatch(link_token or "") is not None
        and hmac.compare_digest(challenge.device_key_thumbprint, device_key_thumbprint or "")
        and hmac.compare_digest(challenge.link_hash, _sha256(link_token))
    )
    if not good:
        challenge.attempts += 1
        _event(db, "link_verified", "refused", account_id=challenge.account_id, now=now)
        db.commit()
        raise AuthError("login_link_invalid")
    return _consumed(db, challenge, "link_verified", now, commit)


def source_identity_active(
    db: Session, identity_id: int | None, account_id: int | None, credential_created_at: datetime
) -> bool:
    """Un code ou une session historique peut ne pas avoir de provenance."""
    if identity_id is None:
        return True
    identity = db.get(ChannelIdentity, identity_id)
    return (
        identity is not None
        and identity.suspended_at is None
        and identity.account_id == account_id
        and (identity.reauthenticate_after is None or credential_created_at > identity.reauthenticate_after)
    )


def telegram_start_payload(token: str) -> str:
    """Paramètre `start` du lien `t.me/<bot>?start=...` (64 caractères au plus,
    lettres, chiffres, `_` et `-`)."""
    return f"{TELEGRAM_START_PREFIX}{token}"


def has_identity(db: Session, account_id: int, channel: str) -> bool:
    return (
        db.query(ChannelIdentity.id)
        .filter(
            ChannelIdentity.account_id == account_id,
            ChannelIdentity.channel == channel,
            ChannelIdentity.suspended_at.is_(None),
        )
        .first()
        is not None
    )
