"""Liaison d'une identité WhatsApp neuve à un compte client Telegram."""

from datetime import datetime, timedelta, timezone
import hmac
import secrets

from sqlalchemy import func, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from backend.app import admins, app_auth, ledger, notifications, profils
from backend.app.models import ChannelIdentity, ClientProfile, NexisAccount, WhatsAppLink

CODE_TTL = timedelta(minutes=10)
BLOCK_TIME = timedelta(hours=1)
CONTEST_TIME = timedelta(days=30)
MAX_ATTEMPTS = 5
CODE_NOTIFICATION = "wa_link_telegram_code"
CONTEST_PREFIX = "wa_link_not_me:"


class ReviewError(Exception):
    def __init__(self, code: str, status: int):
        self.code = code
        self.status = status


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


def legacy_phone_accounts(db: Session, normalized: str, *, lock: bool = False) -> list[NexisAccount]:
    """Cherche au plus deux anciens clients Telegram pour distinguer un numéro ambigu."""
    digits = normalized[1:]
    formats = [normalized, digits, "00" + digits]
    if normalized.startswith("+243") and len(digits) == 12:
        formats.append("0" + digits[3:])
    phone = ClientProfile.phone_number
    for separator in " -(). ":
        phone = func.replace(phone, separator, "")
    query = (
        select(NexisAccount)
        .join(ClientProfile, ClientProfile.account_id == NexisAccount.id)
        .join(ChannelIdentity, ChannelIdentity.account_id == NexisAccount.id)
        .where(
            NexisAccount.phone_verified_at.is_(None),
            ChannelIdentity.channel == ledger.TELEGRAM,
            ChannelIdentity.suspended_at.is_(None),
            ChannelIdentity.verified_at.is_not(None),
            phone.in_(formats),
        )
        .order_by(NexisAccount.id)
        .limit(2)
    )
    if lock:
        query = query.with_for_update(of=NexisAccount)
    return list(db.scalars(query))


def _target(db: Session, phone: str | None) -> tuple[NexisAccount | None, str | None]:
    try:
        normalized = app_auth.normalize_phone(phone)
    except app_auth.AuthError:
        return None, None
    app_auth._lock_phone(db, normalized)
    holder = db.scalar(select(NexisAccount).where(
        NexisAccount.phone_e164 == normalized,
        NexisAccount.phone_verified_at.is_not(None),
    ).with_for_update())
    if holder is not None:
        return holder, normalized
    legacy = legacy_phone_accounts(db, normalized, lock=True)
    return (legacy[0] if len(legacy) == 1 else None), normalized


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


def _active_whatsapp(db: Session, account_id: int) -> ChannelIdentity | None:
    return db.scalar(select(ChannelIdentity).where(
        ChannelIdentity.account_id == account_id,
        ChannelIdentity.channel == ledger.WHATSAPP,
        ChannelIdentity.suspended_at.is_(None),
    ).with_for_update())


def _replaceable_whatsapp(db: Session, account: NexisAccount) -> ChannelIdentity | None:
    identity = _active_whatsapp(db, account.id)
    if identity is not None:
        return identity
    # Après confirmation d'une contestation, le client peut relier un nouveau
    # numéro grâce au code Telegram. La liaison frauduleuse reste suspendue.
    link = db.scalar(select(WhatsAppLink).where(
        WhatsAppLink.account_id == account.id, WhatsAppLink.linked_at.is_not(None),
    ).order_by(WhatsAppLink.id.desc()).limit(1))
    if link is None or link.decision != "confirmed" or link.phone_digest != _phone_digest(account.phone_e164):
        return None
    return db.get(ChannelIdentity, link.linked_identity_id, with_for_update=True)


def _new_phone_is_free(db: Session, phone: str) -> bool:
    return app_auth.account_with_proven_phone(db, phone) is None


def start(db: Session, bsuid: str, phone: str | None, previous_phone: str | None = None) -> str:
    app_auth._code_key()
    app_auth._lock_phone(db, f"wa-link:{bsuid}")
    previous = None
    previous_digest = None
    if previous_phone is None:
        target, normalized = _target(db, phone)
        if target is None or normalized is None or _wa_exists(db, target.id, bsuid):
            return "unavailable"
    else:
        try:
            normalized = app_auth.normalize_phone(phone)
            old = app_auth.normalize_phone(previous_phone)
        except app_auth.AuthError:
            return "unavailable"
        if old == normalized:
            return "unavailable"
        for number in sorted((old, normalized)):
            app_auth._lock_phone(db, number)
        target, _ = _target(db, old)
        if (
            target is None or target.phone_verified_at is None or target.phone_e164 != old
            or not _new_phone_is_free(db, normalized)
            or ledger.channel_identity(db, ledger.WHATSAPP, bsuid) is not None
        ):
            return "unavailable"
        previous = _replaceable_whatsapp(db, target)
        if previous is None:
            return "unavailable"
        previous_digest = _phone_digest(old)

    if profils.client_profile(db, target.id) is None:
        return "unavailable"
    telegram = _active_telegram(db, target.id)
    if telegram is None:
        return "unavailable"

    now = _now()
    account_last = _latest(db, WhatsAppLink.account_id, target.id)
    sender_last = _latest(db, WhatsAppLink.wa_bsuid, bsuid)
    previous_id = previous.id if previous is not None else None
    for previous in (account_last, sender_last):
        if previous is None:
            continue
        if previous.locked_until is not None and previous.locked_until > now:
            return "locked"
        if previous.nonce is not None and previous.expires_at > now:
            return "sent" if (
                previous.account_id == target.id and previous.wa_bsuid == bsuid
                and hmac.compare_digest(previous.phone_digest, _phone_digest(normalized))
                and previous.previous_phone_digest == previous_digest
            ) else "unavailable"
        # Une preuve expirée est inutilisable et son secret de dérivation est effacé.
        previous.nonce = None

    link = WhatsAppLink(
        account_id=target.id, telegram_identity_id=telegram.id, wa_bsuid=bsuid,
        phone_digest=_phone_digest(normalized), previous_identity_id=previous_id, previous_phone_digest=previous_digest,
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
    # Le défi du BSUID détermine s’il s’agit d’une liaison ou d’un remplacement.
    pending = _latest(db, WhatsAppLink.wa_bsuid, bsuid)
    if pending is None:
        return "unavailable"
    previous = None
    if pending.previous_identity_id is None:
        target, normalized = _target(db, phone)
    else:
        try:
            normalized = app_auth.normalize_phone(phone)
        except app_auth.AuthError:
            return "unavailable"
        app_auth._lock_phone(db, normalized)
        target = db.get(NexisAccount, pending.account_id, with_for_update=True, populate_existing=True)
    if target is None or normalized is None or target.id != pending.account_id or profils.client_profile(db, target.id) is None:
        return "unavailable"
    link = db.get(WhatsAppLink, pending.id, with_for_update=True, populate_existing=True)
    now = _now()
    if link is None or not hmac.compare_digest(link.phone_digest, _phone_digest(normalized)):
        return "unavailable"
    if link.locked_until is not None and link.locked_until > now:
        return "locked"
    if link.nonce is None or link.expires_at <= now:
        link.nonce = None
        return "expired"
    telegram = _active_telegram(db, target.id)
    if telegram is None or telegram.id != link.telegram_identity_id:
        return "unavailable"
    if link.previous_identity_id is None:
        if _wa_exists(db, target.id, bsuid):
            return "unavailable"
    else:
        previous = _replaceable_whatsapp(db, target)
        if (
            previous is None or previous.id != link.previous_identity_id
            or target.phone_verified_at is None
            or not hmac.compare_digest(link.previous_phone_digest or "", _phone_digest(target.phone_e164))
            or not _new_phone_is_free(db, normalized)
            or ledger.channel_identity(db, ledger.WHATSAPP, bsuid) is not None
        ):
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
            if not app_auth.prove_phone(db, target.id, normalized, now=now):
                return "unavailable"
            if previous is not None and previous.suspended_at is None:
                previous.suspended_at = now
                db.flush()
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
    event = "wa_number_changed" if previous is not None else "wa_link_completed"
    app_auth.record_event(db, event, "accepted", account_id=target.id)
    notifications.enqueue(
        db, event_key=f"wa_link_done:{link.id}", account_id=target.id, message_key="wa_link_telegram_confirmed",
        buttons=[[{"label": "wa_link_not_me", "action": f"{CONTEST_PREFIX}{link.id}"}]],
    )
    return "linked"


def contest(db: Session, link_id: int, telegram_id: str) -> bool:
    telegram = ledger.channel_identity(db, ledger.TELEGRAM, telegram_id)
    if telegram is None or telegram.suspended_at is not None:
        return False
    db.get(NexisAccount, telegram.account_id, with_for_update=True)
    link = db.scalar(select(WhatsAppLink).where(
        WhatsAppLink.id == link_id, WhatsAppLink.telegram_identity_id == telegram.id,
        WhatsAppLink.account_id == telegram.account_id,
    ).with_for_update())
    now = _now()
    if link is None or link.linked_at is None or link.decision == "rejected":
        return False
    if link.contested_at is not None:
        return True
    identity = db.get(ChannelIdentity, link.linked_identity_id, with_for_update=True)
    if identity is None or identity.account_id != telegram.account_id:
        return False
    if identity.suspended_at is not None:
        return False
    if now >= link.linked_at + CONTEST_TIME:
        return False

    identity.suspended_at = now
    link.contested_at = now
    app_auth.record_event(db, "wa_link_contested", "suspended", account_id=telegram.account_id)
    notifications.enqueue_admins(
        db, event_key=f"admin_wa_link_contested:{link.id}", message_key="admin_wa_link_contested",
        params={"link_id": link.id, "account_id": telegram.account_id},
    )
    return True


def review_details(db: Session, link_id: int) -> dict:
    link = db.get(WhatsAppLink, link_id)
    if link is None or link.contested_at is None:
        raise ReviewError("contest_not_found", 404)
    return {
        "link_id": link.id, "account_id": link.account_id, "linked_at": link.linked_at,
        "contested_at": link.contested_at, "number_change": link.previous_identity_id is not None,
        "decision": link.decision, "decided_at": link.decided_at, "decided_by": link.decided_by,
        "reason": link.decision_reason,
    }


def decide_contest(db: Session, link_id: int, telegram_id: int, decision: str, reason: str) -> bool:
    admin_id = ledger.account_id_for(db, ledger.TELEGRAM, telegram_id)
    if not admins.is_admin_account(db, admin_id, lock=True):
        raise ReviewError("not_admin", 403)
    reason = reason.strip()
    if not reason or len(reason) > admins.MAX_REASON_LENGTH:
        raise ReviewError("reason_required", 400)
    if decision not in ("confirmed", "rejected"):
        raise ReviewError("invalid_decision", 400)
    pending = db.get(WhatsAppLink, link_id)
    if pending is None:
        raise ReviewError("contest_not_found", 404)
    account = db.get(NexisAccount, pending.account_id, with_for_update=True, populate_existing=True)
    link = db.get(WhatsAppLink, link_id, with_for_update=True, populate_existing=True)
    if link.contested_at is None:
        raise ReviewError("contest_not_found", 404)
    if link.decision is not None:
        if (link.decision, link.decision_reason, link.decided_by) == (decision, reason, admin_id):
            return False
        raise ReviewError("contest_already_decided", 409)

    now = _now()
    if decision == "rejected":
        identity = db.get(ChannelIdentity, link.linked_identity_id, with_for_update=True)
        if (
            identity is None or identity.account_id != account.id or identity.channel != ledger.WHATSAPP
            or identity.suspended_at is None or account.phone_verified_at is None
            or not hmac.compare_digest(link.phone_digest, _phone_digest(account.phone_e164))
            or _active_whatsapp(db, account.id) is not None
        ):
            raise ReviewError("contest_identity_changed", 409)
        identity.reauthenticate_after = now
        identity.suspended_at = None
    link.decision, link.decision_reason = decision, reason
    link.decided_by, link.decided_at = admin_id, now
    app_auth.record_event(db, "wa_link_reviewed", decision, account_id=account.id)
    if decision == "rejected":
        # La résolution doit pouvoir être contestée à son tour via le support.
        message_key = "wa_link_review_restored"
    else:
        message_key = "wa_link_review_suspended"
    notifications.enqueue(
        db, event_key=f"wa_link_reviewed:{link.id}", account_id=account.id, message_key=message_key,
    )
    return True


def purge_expired_codes(db: Session) -> int:
    count = db.execute(update(WhatsAppLink).where(
        WhatsAppLink.nonce.is_not(None), WhatsAppLink.expires_at <= _now()
    ).values(nonce=None)).rowcount
    db.commit()
    return count
