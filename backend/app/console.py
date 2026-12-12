"""Console d'équipe NexisHub : connexion par le téléphone et décisions
d'argent confirmées sur le téléphone (décision de Ben du 12/12/2026).

Connexion, sans mot de passe :

1. L'ordinateur ouvre une connexion (`start_login`) et affiche un code à
   scanner. Il garde seul le secret du navigateur, qui relève la session.
2. L'admin scanne le code avec l'app NexisHub (`look_login`), voit quel
   navigateur demande, puis confirme avec Face ID ou l'empreinte
   (`approve_login`) : demande signée par la clé de son téléphone, rôle admin
   relu en base, téléphone vérifié par Apple ou Google et sorti de son délai.
3. L'ordinateur relève sa session (`finish_login`) : 8 heures au plus,
   coupée après une heure sans activité, ou depuis le téléphone.

Décision d'argent (`MONEY_ACTIONS` de backend/app/equipe.py) :

1. La console la prépare (`ask_confirmation`) : le serveur tire un nombre de
   10 à 99 que l'ordinateur affiche, et deux autres pour le téléphone.
2. Le téléphone relit la décision en base (`pending_for_phone`), l'admin
   choisit le nombre vu sur l'ordinateur et confirme avec Face ID
   (`confirm`). Un faux site qui recopierait la console ne connaît pas le
   nombre : il ne peut pas faire valider à sa place.
3. Un nombre faux, ou « Ce n'est pas moi » (`refuse`), coupe la session de
   l'ordinateur.
"""

from __future__ import annotations

import hashlib
import logging
import secrets
from dataclasses import dataclass
from datetime import datetime, timedelta

from sqlalchemy.orm import Session

from backend.app import admins, app_sessions, equipe, ledger, notifications
from backend.app.app_auth import AuthError
from backend.app.models import ConsoleConfirmation, ConsoleLogin, ConsoleSession, Device

logger = logging.getLogger(__name__)

LOGIN_TTL = timedelta(minutes=2)
SESSION_TTL = timedelta(hours=8)
SESSION_IDLE = timedelta(hours=1)
CONFIRMATION_TTL = timedelta(minutes=2)
# Connexions ouvertes par une même adresse en 10 minutes, au plus.
MAX_LOGINS_PER_ADDRESS = 20
LOGIN_WINDOW = timedelta(minutes=10)
MAX_USER_AGENT = 200
QR_SCHEME = "nexishub://console"


def _utcnow() -> datetime:
    return datetime.utcnow()


def _hash(value: str) -> str:
    return hashlib.sha256((value or "").encode()).hexdigest()


def _same(stored_hash: str, value: str | None) -> bool:
    return secrets.compare_digest(stored_hash, _hash(value or ""))


# --- Connexion ------------------------------------------------------------------


@dataclass(frozen=True)
class LoginStarted:
    public_id: str
    browser_secret: str
    qr_payload: str
    expires_at: datetime


def start_login(db: Session, *, user_agent: str, ip_hash: str, now: datetime | None = None) -> LoginStarted:
    now = now or _utcnow()
    recent = (
        db.query(ConsoleLogin)
        .filter(ConsoleLogin.ip_hash == ip_hash, ConsoleLogin.created_at > now - LOGIN_WINDOW)
        .count()
    )
    if recent >= MAX_LOGINS_PER_ADDRESS:
        raise AuthError("too_many_requests", 429)
    public_id, browser_secret, phone_code = (
        secrets.token_urlsafe(16),
        secrets.token_urlsafe(32),
        secrets.token_urlsafe(16),
    )
    login = ConsoleLogin(
        public_id=public_id,
        browser_secret_hash=_hash(browser_secret),
        phone_code_hash=_hash(phone_code),
        user_agent=(user_agent or "")[:MAX_USER_AGENT],
        ip_hash=ip_hash,
        created_at=now,
        expires_at=now + LOGIN_TTL,
    )
    db.add(login)
    db.commit()
    return LoginStarted(public_id, browser_secret, f"{QR_SCHEME}?l={public_id}&c={phone_code}", login.expires_at)


def _login_for_phone(db: Session, public_id: str, code: str, now: datetime) -> ConsoleLogin:
    login = db.query(ConsoleLogin).filter(ConsoleLogin.public_id == (public_id or "")).with_for_update().one_or_none()
    if login is None or not _same(login.phone_code_hash, code):
        raise AuthError("console_login_not_found", 404)
    if login.expires_at <= now or login.approved_at is not None or login.refused_at is not None:
        raise AuthError("console_login_expired", 410)
    return login


def _require_admin(db: Session, account_id: int) -> None:
    if not admins.is_admin_account(db, account_id):
        raise AuthError("not_admin", 403)


def look_login(db: Session, principal: app_sessions.AppPrincipal, *, public_id: str, code: str, now: datetime | None = None) -> ConsoleLogin:
    """Le téléphone a scanné le code : l'ordinateur affiche « Confirmez sur
    votre téléphone ». Rien n'est accordé ici."""
    now = now or _utcnow()
    _require_admin(db, principal.account_id)
    login = _login_for_phone(db, public_id, code, now)
    login.scanned_at = login.scanned_at or now
    db.commit()
    return login


def approve_login(db: Session, principal: app_sessions.AppPrincipal, *, public_id: str, code: str, now: datetime | None = None) -> ConsoleLogin:
    """L'admin confirme sur son téléphone. Celui-ci recevra les confirmations
    des décisions d'argent : il doit pouvoir faire bouger de l'argent."""
    now = now or _utcnow()
    _require_admin(db, principal.account_id)
    app_sessions.require_money_device(db, principal, now=now)
    login = _login_for_phone(db, public_id, code, now)
    login.scanned_at = login.scanned_at or now
    login.approved_at, login.approved_by_account_id, login.approved_device_id = now, principal.account_id, principal.device_id
    db.commit()
    return login


def refuse_login(db: Session, principal: app_sessions.AppPrincipal, *, public_id: str, code: str, now: datetime | None = None) -> None:
    now = now or _utcnow()
    _require_admin(db, principal.account_id)
    login = _login_for_phone(db, public_id, code, now)
    login.refused_at = now
    db.commit()


@dataclass(frozen=True)
class LoginState:
    status: str  # waiting, scanned, approved, refused, expired
    session_token: str | None = None
    session: ConsoleSession | None = None


def finish_login(db: Session, *, public_id: str, browser_secret: str, now: datetime | None = None) -> LoginState:
    """Ce que voit l'ordinateur. Approuvée : la session naît, une seule fois."""
    now = now or _utcnow()
    login = db.query(ConsoleLogin).filter(ConsoleLogin.public_id == (public_id or "")).with_for_update().one_or_none()
    if login is None or not _same(login.browser_secret_hash, browser_secret):
        db.rollback()
        raise AuthError("console_login_not_found", 404)
    if login.refused_at is not None:
        db.rollback()
        return LoginState("refused")
    if login.approved_at is None:
        db.rollback()
        if login.expires_at <= now:
            return LoginState("expired")
        return LoginState("scanned" if login.scanned_at is not None else "waiting")
    if login.used_at is not None:
        db.rollback()
        return LoginState("expired")
    token = secrets.token_urlsafe(32)
    session = ConsoleSession(
        token_hash=_hash(token),
        account_id=login.approved_by_account_id,
        device_id=login.approved_device_id,
        login_id=login.id,
        user_agent=login.user_agent,
        created_at=now,
        expires_at=now + SESSION_TTL,
        last_seen_at=now,
    )
    login.used_at = now
    db.add(session)
    db.commit()
    return LoginState("approved", token, session)


# --- Session ---------------------------------------------------------------------


def authenticate(db: Session, token: str | None, *, now: datetime | None = None, touch: bool = True) -> ConsoleSession:
    """La session de la console, si elle vaut encore : pas coupée, ni trop
    vieille, ni inactive, son téléphone toujours actif et la personne
    toujours admin. Sinon `unauthorized`."""
    now = now or _utcnow()
    if not token:
        raise AuthError("unauthorized", 401)
    session = db.query(ConsoleSession).filter(ConsoleSession.token_hash == _hash(token)).one_or_none()
    if session is None or session.revoked_at is not None:
        raise AuthError("unauthorized", 401)
    reason = None
    if session.expires_at <= now:
        reason = "expired"
    elif now - session.last_seen_at > SESSION_IDLE:
        reason = "idle"
    else:
        device = db.get(Device, session.device_id)
        if device is None or device.revoked_at is not None:
            reason = "phone_revoked"
        elif not admins.is_admin_account(db, session.account_id):
            reason = "not_admin"
    if reason is not None:
        _revoke(session, reason, now)
        db.commit()
        raise AuthError("unauthorized", 401)
    if touch:
        session.last_seen_at = now
        db.commit()
    return session


def _revoke(session: ConsoleSession, reason: str, now: datetime) -> None:
    if session.revoked_at is None:
        session.revoked_at, session.revoked_reason = now, reason[:30]
        for confirmation in session_confirmations_pending(session):
            confirmation.status, confirmation.decided_at, confirmation.result_code = "cancelled", now, "session_closed"


def session_confirmations_pending(session: ConsoleSession) -> list[ConsoleConfirmation]:
    from sqlalchemy.orm import object_session

    db = object_session(session)
    if db is None:
        return []
    return (
        db.query(ConsoleConfirmation)
        .filter(ConsoleConfirmation.session_id == session.id, ConsoleConfirmation.status == "pending")
        .all()
    )


def sign_out(db: Session, session: ConsoleSession, *, now: datetime | None = None) -> None:
    _revoke(session, "signed_out", now or _utcnow())
    db.commit()


def sessions_of(db: Session, account_id: int, *, now: datetime | None = None) -> list[ConsoleSession]:
    """Les ordinateurs connectés d'un admin, pour son téléphone."""
    now = now or _utcnow()
    return (
        db.query(ConsoleSession)
        .filter(
            ConsoleSession.account_id == account_id,
            ConsoleSession.revoked_at.is_(None),
            ConsoleSession.expires_at > now,
        )
        .order_by(ConsoleSession.id.desc())
        .all()
    )


def revoke_from_phone(db: Session, principal: app_sessions.AppPrincipal, session_id: int, *, now: datetime | None = None) -> None:
    now = now or _utcnow()
    _require_admin(db, principal.account_id)
    session = db.get(ConsoleSession, session_id)
    if session is None or session.account_id != principal.account_id:
        raise AuthError("console_session_not_found", 404)
    _revoke(session, "revoked_by_phone", now)
    db.commit()


# --- Confirmations ------------------------------------------------------------------


def _numbers() -> tuple[int, list[int]]:
    """Le nombre de l'ordinateur et les trois choix du téléphone, mélangés."""
    picked: list[int] = []
    while len(picked) < 3:
        value = 10 + secrets.randbelow(90)
        if value not in picked:
            picked.append(value)
    number = picked[0]
    choices = sorted(picked)
    return number, choices


def ask_confirmation(
    db: Session, session: ConsoleSession, *, action: str, target: str, params: dict, now: datetime | None = None
) -> ConsoleConfirmation:
    """Prépare une décision d'argent ; une seule en attente par session."""
    now = now or _utcnow()
    if action not in equipe.MONEY_ACTIONS:
        raise equipe.DecisionRefused("unknown_action", 422)
    params = equipe.check_params(action, params)
    equipe.describe(db, action, str(target), params, session.account_id)
    for pending in session_confirmations_pending(session):
        pending.status, pending.decided_at, pending.result_code = "cancelled", now, "replaced"
    number, choices = _numbers()
    confirmation = ConsoleConfirmation(
        public_id=secrets.token_urlsafe(16),
        session_id=session.id,
        account_id=session.account_id,
        device_id=session.device_id,
        action=action,
        target=str(target),
        params=params,
        number=number,
        choices=choices,
        status="pending",
        created_at=now,
        expires_at=now + CONFIRMATION_TTL,
    )
    db.add(confirmation)
    db.flush()
    # Le téléphone est prévenu (push, sinon bot) : le texte ne dit ni
    # montant ni nombre, seulement qu'une décision attend l'Espace équipe.
    notifications.enqueue(
        db,
        event_key=f"console_confirmation:{confirmation.public_id}",
        account_id=session.account_id,
        message_key="console_confirmation_waiting",
        now=now,
    )
    db.commit()
    return confirmation


def _expire(confirmation: ConsoleConfirmation, now: datetime) -> None:
    if confirmation.status == "pending" and confirmation.expires_at <= now:
        confirmation.status, confirmation.decided_at = "expired", now


def confirmation_for_console(db: Session, session: ConsoleSession, public_id: str, *, now: datetime | None = None) -> ConsoleConfirmation:
    now = now or _utcnow()
    confirmation = (
        db.query(ConsoleConfirmation)
        .filter(ConsoleConfirmation.public_id == (public_id or ""), ConsoleConfirmation.session_id == session.id)
        .one_or_none()
    )
    if confirmation is None:
        raise AuthError("confirmation_not_found", 404)
    _expire(confirmation, now)
    db.commit()
    return confirmation


def cancel_from_console(db: Session, session: ConsoleSession, public_id: str, *, now: datetime | None = None) -> ConsoleConfirmation:
    now = now or _utcnow()
    confirmation = confirmation_for_console(db, session, public_id, now=now)
    if confirmation.status == "pending":
        confirmation.status, confirmation.decided_at, confirmation.result_code = "cancelled", now, "cancelled_on_computer"
        db.commit()
    return confirmation


def pending_for_phone(db: Session, principal: app_sessions.AppPrincipal, *, now: datetime | None = None) -> list[ConsoleConfirmation]:
    now = now or _utcnow()
    _require_admin(db, principal.account_id)
    rows = (
        db.query(ConsoleConfirmation)
        .filter(
            ConsoleConfirmation.device_id == principal.device_id,
            ConsoleConfirmation.account_id == principal.account_id,
            ConsoleConfirmation.status == "pending",
        )
        .order_by(ConsoleConfirmation.id)
        .all()
    )
    for row in rows:
        _expire(row, now)
    db.commit()
    return [row for row in rows if row.status == "pending"]


def _for_phone(db: Session, principal: app_sessions.AppPrincipal, public_id: str, now: datetime) -> ConsoleConfirmation:
    _require_admin(db, principal.account_id)
    confirmation = (
        db.query(ConsoleConfirmation)
        .filter(ConsoleConfirmation.public_id == (public_id or ""))
        .with_for_update()
        .one_or_none()
    )
    if (
        confirmation is None
        or confirmation.device_id != principal.device_id
        or confirmation.account_id != principal.account_id
    ):
        raise AuthError("confirmation_not_found", 404)
    _expire(confirmation, now)
    if confirmation.status != "pending":
        db.commit()
        raise AuthError("confirmation_closed", 409)
    return confirmation


def confirm(
    db: Session, principal: app_sessions.AppPrincipal, public_id: str, *, number: int, now: datetime | None = None
) -> ConsoleConfirmation:
    """L'admin a choisi un nombre et confirmé avec Face ID ou l'empreinte (la
    demande arrive par `verify_money_request`). Le bon nombre : la décision
    est exécutée, une seule fois. Un mauvais : refusée, et la session de
    l'ordinateur est coupée."""
    now = now or _utcnow()
    confirmation = _for_phone(db, principal, public_id, now)
    session = db.get(ConsoleSession, confirmation.session_id)
    if session is None or session.revoked_at is not None:
        confirmation.status, confirmation.decided_at, confirmation.result_code = "cancelled", now, "session_closed"
        db.commit()
        raise AuthError("confirmation_closed", 409)
    if number != confirmation.number:
        confirmation.status, confirmation.decided_at, confirmation.result_code = "refused", now, "wrong_number"
        _revoke(session, "wrong_number", now)
        db.commit()
        logger.warning("Console : nombre faux pour la confirmation %s, session %s coupée", confirmation.id, session.id)
        raise AuthError("wrong_number", 403)
    confirmation.status, confirmation.decided_at = "executing", now
    db.commit()
    action, target, params, account_id, confirmation_id = (
        confirmation.action,
        confirmation.target,
        dict(confirmation.params or {}),
        confirmation.account_id,
        confirmation.id,
    )
    try:
        equipe.execute(db, action, target, params, account_id)
        status, code = "done", None
    except ledger.MoneyError as error:
        db.rollback()
        status, code = "failed", error.code
    except equipe.DecisionRefused as error:
        db.rollback()
        status, code = "failed", error.code
    confirmation = db.get(ConsoleConfirmation, confirmation_id)
    confirmation.status, confirmation.result_code = status, code
    db.commit()
    return confirmation


def refuse(db: Session, principal: app_sessions.AppPrincipal, public_id: str, *, now: datetime | None = None) -> ConsoleConfirmation:
    """« Refuser, ce n'est pas moi » : la décision tombe et l'ordinateur est
    déconnecté."""
    now = now or _utcnow()
    confirmation = _for_phone(db, principal, public_id, now)
    confirmation.status, confirmation.decided_at, confirmation.result_code = "refused", now, "refused_on_phone"
    session = db.get(ConsoleSession, confirmation.session_id)
    if session is not None:
        _revoke(session, "refused_on_phone", now)
    db.commit()
    return confirmation


_BROWSERS = (("Edg/", "Edge"), ("OPR/", "Opera"), ("Firefox/", "Firefox"), ("Chrome/", "Chrome"), ("Safari/", "Safari"))
_SYSTEMS = (("Windows", "Windows"), ("Mac OS X", "macOS"), ("CrOS", "ChromeOS"), ("Android", "Android"), ("iPhone", "iOS"), ("iPad", "iPadOS"), ("Linux", "Linux"))


def browser_label(user_agent: str) -> str:
    """« Chrome · Windows » : ce que le téléphone montre de l'ordinateur qui
    demande à se connecter."""
    browser = next((name for marker, name in _BROWSERS if marker in (user_agent or "")), "Navigateur")
    system = next((name for marker, name in _SYSTEMS if marker in (user_agent or "")), None)
    return f"{browser} · {system}" if system else browser
