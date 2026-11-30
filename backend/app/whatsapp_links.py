"""Liaison d'une identité WhatsApp neuve à un compte client Telegram."""

from datetime import datetime, timedelta, timezone
import hmac
import secrets

from sqlalchemy import select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from backend.app import app_auth, ledger, notifications, profils
from backend.app.models import ChannelIdentity, NexisAccount, WhatsAppLink

CODE_TTL = timedelta(minutes=10)
BLOCK_TIME = timedelta(hours=1)
CONTEST_TIME = timedelta(days=30)
MAX_ATTEMPTS = 5
CODE_NOTIFICATION = "wa_link_telegram_code"
CONTEST_PREFIX = "wa_link_not_me:"


def _now() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None)


def fingerprint_code(bsuid: str, code: str) -> str:
    # Le code n'entre pas dans la clé d'idempotence sous une empreinte publique.
    return hmac.digest(app_auth._code_key(), f"wa-link-attempt:{bsuid}:{code}".encode(), "sha256").hex()


def _phone_digest(phone: str) -> str:
    return hmac.digest(app_auth._code_key(), f"wa-link-phone:{phone}".encode(), "sha256").hex()


def _code(nonce: str) -> str:
    # Le code est produit en mémoire et envoyé via la boîte de notifications.
    # La ligne de notification contient uniquement la référence de la preuve.
    digest = hmac.digest(app_auth._code_key(), f"wa-link-code:{nonce}".encode(), "sha256")
    return f"{int.from_bytes(digest, 'big') % 1_000_000:06d}"


def _latest(db: Session, column, value) -> WhatsAppLink | None:
    return db.scalar(select(WhatsAppLink).where(column == value).order_by(WhatsAppLink.id.desc()).limit(1))


def _target(db: Session, phone: str | None) -> NexisAccount | None:
    if not phone:
        return None
    try:
        normalized = app_auth.normalize_phone(phone)
    except app_auth.AuthError:
        return None
    app_auth._lock_phone(db, normalized)
    return db.scalar(select(NexisAccount).where(
        NexisAccount.phone_e164 == normalized,
        NexisAccount.phone_verified_at.is_not(None),
    ).with_for_update())


def _active_telegram(db: Session, account_id: int) -> ChannelIdentity | None:
    return db.scalar(select(ChannelIdentity).where(
        ChannelIdentity.account_id == account_id,
        ChannelIdentity.channel == ledger.TELEGRAM,
        ChannelIdentity.suspended_at.is_(None),
        ChannelIdentity.verified_at.is_not(None),
    ))


def _wa_exists(db: Session, account_id: int, bsuid: str) -> bool:
    return ledger.channel_identity(db, ledger.WHATSAPP, bsuid) is not None or db.scalar(
        select(ChannelIdentity.id).where(
            ChannelIdentity.account_id == account_id, ChannelIdentity.channel == ledger.WHATSAPP
        )
    ) is not None


def start(db: Session, bsuid: str, phone: str | None) -> str:
    app_auth._code_key()
    app_auth._lock_phone(db, f"wa-link:{bsuid}")
    target = _target(db, phone)
    if target is None or profils.client_profile(db, target.id) is None or _wa_exists(db, target.id, bsuid):
        return "unavailable"
    telegram = _active_telegram(db, target.id)
    if telegram is None:
        return "unavailable"

    now = _now()
    account_last = _latest(db, WhatsAppLink.account_id, target.id)
    sender_last = _latest(db, WhatsAppLink.wa_bsuid, bsuid)
    for previous in (account_last, sender_last):
        if previous is None:
            continue
        if previous.locked_until is not None and previous.locked_until > now:
            return "locked"
        if previous.nonce is not None and previous.expires_at > now:
            return "sent" if previous.account_id == target.id and previous.wa_bsuid == bsuid else "unavailable"
        # Une preuve expirée est inutilisable et son secret de dérivation est effacé.
        previous.nonce = None

    link = WhatsAppLink(
        account_id=target.id, telegram_identity_id=telegram.id, wa_bsuid=bsuid,
        phone_digest=_phone_digest(target.phone_e164),
        nonce=secrets.token_hex(32), attempts=0, expires_at=now + CODE_TTL,
    )
    db.add(link)
    db.flush()
    notifications.enqueue(
        db, event_key=f"wa_link_code:{link.id}", account_id=target.id,
        message_key=CODE_NOTIFICATION, params={"link_id": link.id},
    )
    app_auth.record_event(db, "wa_link_requested", "accepted", account_id=target.id)
    return "sent"


def code_to_deliver(db: Session, link_id: int, account_id: int, chat_id: str) -> str | None:
    link = db.get(WhatsAppLink, link_id)
    if link is None or link.nonce is None or link.expires_at <= _now() or link.account_id != account_id:
        return None
    telegram = _active_telegram(db, account_id)
    if telegram is None or telegram.id != link.telegram_identity_id or telegram.external_id != chat_id:
        return None
    return _code(link.nonce)


def confirm(db: Session, bsuid: str, phone: str | None, code: str) -> str:
    app_auth._lock_phone(db, f"wa-link:{bsuid}")
    target = _target(db, phone)
    if target is None or profils.client_profile(db, target.id) is None:
        return "unavailable"
    link = db.scalar(select(WhatsAppLink).where(
        WhatsAppLink.account_id == target.id, WhatsAppLink.wa_bsuid == bsuid
    ).order_by(WhatsAppLink.id.desc()).limit(1).with_for_update())
    now = _now()
    if link is None or not hmac.compare_digest(link.phone_digest, _phone_digest(target.phone_e164)):
        return "unavailable"
    if link.locked_until is not None and link.locked_until > now:
        return "locked"
    if link.nonce is None or link.expires_at <= now:
        link.nonce = None
        return "expired"
    telegram = _active_telegram(db, target.id)
    if telegram is None or telegram.id != link.telegram_identity_id or _wa_exists(db, target.id, bsuid):
        return "unavailable"

    if not hmac.compare_digest(_code(link.nonce), code):
        link.attempts += 1
        app_auth.record_event(db, "wa_link_code", "refused", account_id=target.id)
        if link.attempts == MAX_ATTEMPTS:
            link.nonce = None
            link.locked_until = now + BLOCK_TIME
            return "locked"
        return "invalid"

    try:
        with db.begin_nested():
            identity = ChannelIdentity(
                account_id=target.id, channel=ledger.WHATSAPP, external_id=bsuid, verified_at=now,
            )
            db.add(identity)
            db.flush()
    except IntegrityError:
        return "unavailable"
    link.linked_identity_id = identity.id
    link.linked_at = now
    link.nonce = None
    app_auth.record_event(db, "wa_link_completed", "accepted", account_id=target.id)
    notifications.enqueue(
        db, event_key=f"wa_link_done:{link.id}", account_id=target.id, message_key="wa_link_telegram_confirmed",
        buttons=[[{"label": "wa_link_not_me", "action": f"{CONTEST_PREFIX}{link.id}"}]],
    )
    return "linked"


def contest(db: Session, link_id: int, telegram_id: str) -> bool:
    telegram = ledger.channel_identity(db, ledger.TELEGRAM, telegram_id)
    if telegram is None or telegram.suspended_at is not None:
        return False
    link = db.scalar(select(WhatsAppLink).where(
        WhatsAppLink.id == link_id, WhatsAppLink.telegram_identity_id == telegram.id,
        WhatsAppLink.account_id == telegram.account_id,
    ).with_for_update())
    now = _now()
    if link is None or link.linked_at is None:
        return False
    identity = db.get(ChannelIdentity, link.linked_identity_id, with_for_update=True)
    if identity is None or identity.account_id != telegram.account_id:
        return False
    if identity.suspended_at is not None:
        return True
    if now >= link.linked_at + CONTEST_TIME:
        return False

    identity.suspended_at = now
    app_auth.record_event(db, "wa_link_contested", "suspended", account_id=telegram.account_id)
    notifications.enqueue_admins(
        db, event_key=f"admin_wa_link_contested:{link.id}", message_key="admin_wa_link_contested",
        params={"link_id": link.id, "account_id": telegram.account_id},
    )
    return True


def purge_expired_codes(db: Session) -> int:
    count = db.execute(update(WhatsAppLink).where(
        WhatsAppLink.nonce.is_not(None), WhatsAppLink.expires_at <= _now()
    ).values(nonce=None)).rowcount
    db.commit()
    return count
