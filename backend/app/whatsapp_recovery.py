"""Réception et vérification des demandes de récupération WhatsApp."""

from dataclasses import dataclass
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal
import hmac
import json
import re
import unicodedata
from zoneinfo import ZoneInfo

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from backend.app import app_auth, ledger, notifications, whatsapp_links
from backend.app.models import BotMission, MoneyOperation, ProviderProfile, WhatsAppRecovery

KINSHASA = ZoneInfo("Africa/Kinshasa")
WINDOW = timedelta(days=1)
MAX_ATTEMPTS = 3
MAX_MISSIONS = 20


def _now() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None)


def _normalized(text: str) -> str:
    normalized = unicodedata.normalize("NFKD", text.casefold())
    return " ".join("".join(char for char in normalized if not unicodedata.combining(char)).split())


@dataclass(frozen=True)
class Answers:
    previous_phone: str
    paid_on: date
    total: Decimal
    currency: str
    commune: str
    provider: str

    @classmethod
    def parse(cls, previous_phone: str, paid_on: str, amount: str, commune: str, provider: str):
        try:
            previous_phone = app_auth.normalize_phone(previous_phone)
            if not re.fullmatch(r"[0-9]{2}/[0-9]{2}/[0-9]{4}", paid_on.strip()):
                raise ValueError
            payment_date = datetime.strptime(paid_on.strip(), "%d/%m/%Y").date()
            payment = re.fullmatch(r"([0-9]{1,12}(?:[.,][0-9]{1,2})?)\s+(CDF|USD)", amount.strip().upper())
            if payment is None:
                raise ValueError
            total = Decimal(payment[1].replace(",", ".")).quantize(Decimal("0.01"))
        except (ValueError, app_auth.AuthError) as error:
            raise ValueError("invalid_recovery_format") from error
        commune, provider = _normalized(commune), _normalized(provider)
        if total <= 0 or not commune or not provider:
            raise ValueError("invalid_recovery_format")
        return cls(previous_phone, payment_date, total, payment[2], commune, provider)


def _digest(purpose: str, value: str) -> str:
    return hmac.digest(app_auth._code_key(), f"wa-recovery:{purpose}:{value}".encode(), "sha256").hex()


def idempotency_fingerprint(bsuid: str, phone: str | None, fields: tuple[str, ...]) -> str:
    return _digest("submission", json.dumps((bsuid, phone, *fields), ensure_ascii=False))


def _rate_exceeded(db: Session, column, digest: str, now: datetime) -> bool:
    count = db.scalar(select(func.count()).select_from(WhatsAppRecovery).where(
        column == digest, WhatsAppRecovery.created_at > now - WINDOW,
    ))
    return count >= MAX_ATTEMPTS


def _matches(db: Session, account_id: int, answers: Answers) -> bool:
    # Le jour est celui du paiement inscrit au registre, en heure de Kinshasa.
    # Toutes les réponses doivent provenir de la même mission.
    rows = db.execute(select(
        MoneyOperation.created_at, MoneyOperation.details, BotMission.commune, ProviderProfile.full_name,
    ).join(BotMission, BotMission.mission_id == MoneyOperation.mission_id)
      .outerjoin(ProviderProfile, ProviderProfile.account_id == BotMission.provider_account_id)
      .where(BotMission.client_account_id == account_id, MoneyOperation.phase == ledger.FUNDING)
      .order_by(MoneyOperation.created_at.desc(), MoneyOperation.id.desc()).limit(MAX_MISSIONS))
    for paid_at, details, commune, provider in rows:
        if (
            paid_at.replace(tzinfo=timezone.utc).astimezone(KINSHASA).date() == answers.paid_on
            and details.get("currency") == answers.currency
            and details.get("total") == str(answers.total)
            and _normalized(commune) == answers.commune
            and provider is not None and _normalized(provider) == answers.provider
        ):
            return True
    return False


def submit(db: Session, bsuid: str, new_phone: str | None, answers: Answers) -> None:
    # Les clés des deux quotas sont indépendantes. L'ordre fixe protège aussi
    # les demandes concurrentes du même expéditeur vers des comptes différents.
    sender = _digest("sender", bsuid)
    previous = _digest("previous", answers.previous_phone)
    for bucket in sorted((sender, previous)):
        app_auth._lock_phone(db, f"wa-recovery:{bucket}")
    now = _now()
    if _rate_exceeded(db, WhatsAppRecovery.sender_digest, sender, now) or _rate_exceeded(
        db, WhatsAppRecovery.previous_phone_digest, previous, now,
    ):
        return

    target, _ = whatsapp_links._target(db, answers.previous_phone)
    try:
        normalized = app_auth.normalize_phone(new_phone)
    except app_auth.AuthError:
        normalized = None
    identity = ledger.channel_identity(db, ledger.WHATSAPP, bsuid)
    holder = app_auth.account_with_proven_phone(db, normalized) if normalized is not None else None
    confirmed = (
        target is not None and normalized is not None and identity is None
        and (holder is None or holder.id == target.id)
        and whatsapp_links._active_telegram(db, target.id) is not None
        and _matches(db, target.id, answers)
    )
    new_digest = _digest("new", normalized) if normalized is not None else None
    if confirmed and db.scalar(select(WhatsAppRecovery.id).where(
        WhatsAppRecovery.account_id == target.id,
        WhatsAppRecovery.sender_digest == sender,
        WhatsAppRecovery.previous_phone_digest == previous,
        WhatsAppRecovery.new_phone_digest == new_digest,
        WhatsAppRecovery.evidence_matches.is_(True),
        WhatsAppRecovery.created_at > now - WINDOW,
    ).limit(1)) is not None:
        return

    case = WhatsAppRecovery(
        account_id=target.id if target is not None else None,
        sender_digest=sender, previous_phone_digest=previous,
        new_phone_digest=new_digest, evidence_matches=confirmed, created_at=now,
    )
    db.add(case)
    db.flush()
    app_auth.record_event(db, "wa_recovery_submitted", "matched" if confirmed else "unmatched", account_id=case.account_id)
    if confirmed:
        notifications.enqueue_admins(
            db, event_key=f"admin_wa_recovery:{case.id}", message_key="admin_wa_recovery",
            params={"recovery_id": case.id},
        )


def review_details(db: Session, case_id: int) -> dict | None:
    case = db.get(WhatsAppRecovery, case_id)
    if case is None or not case.evidence_matches:
        return None
    return {"id": case.id, "account_id": case.account_id, "created_at": case.created_at}
