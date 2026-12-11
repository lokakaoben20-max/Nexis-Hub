"""Jetons de push des téléphones de l'app (plan « Notifications NexisHub »,
PR 2).

Un téléphone a au plus un jeton (`device_push_tokens`) : FCM pour Android,
APNs pour iPhone, selon la plateforme du téléphone. L'app l'envoie par une
demande signée (backend/app/public.py) après l'autorisation de la personne,
et chaque fois que le système le change. Le jeton est effacé à la
déconnexion du téléphone et quand il est coupé : un téléphone qui n'est plus
connecté ne reçoit rien.

Environnements : un serveur de production n'accepte que des jetons de
production (APNs de production, projet Firebase de production) ; les autres
serveurs n'acceptent que des jetons de test. Un jeton de test ne reçoit donc
jamais un message de production, et l'inverse.

Qui peut recevoir un push (`push_targets`, `usable_token`) : un téléphone non
coupé et encore connecté (une session ni coupée ni expirée), avec un jeton
valide de l'environnement du serveur, dont le service (FCM ou APNs) est
configuré sur ce serveur. Un service non configuré n'est pas tenté. Le jeton
d'un téléphone dont la session a expiré reste en base mais ne sert plus : il
resservira si la personne se reconnecte sur ce téléphone.
"""

from __future__ import annotations

import re
from datetime import datetime

from sqlalchemy import exists
from sqlalchemy.orm import Session

from backend.app.models import AppSession, Device, DevicePushToken

FCM, APNS = "fcm", "apns"
SERVICE_OF_PLATFORM = {"android": FCM, "ios": APNS}
TEST, PRODUCTION = "test", "production"
MAX_TOKEN = 512
# FCM : lettres, chiffres, « : _ - » ; APNs : hexadécimal.
_TOKEN = re.compile(r"[A-Za-z0-9:_\-]{20,512}")
_APNS_TOKEN = re.compile(r"[0-9a-fA-F]{64,200}")


class PushRefused(Exception):
    def __init__(self, code: str, http_status: int = 400):
        super().__init__(code)
        self.code = code
        self.http_status = http_status


def server_environment() -> str:
    """Environnement des jetons acceptés par ce serveur."""
    import nexis_config

    return PRODUCTION if nexis_config.environnement() == "production" else TEST


def _connected(now: datetime):
    """Le téléphone a une session ni coupée ni expirée."""
    return exists().where(
        AppSession.device_id == Device.id,
        AppSession.revoked_at.is_(None),
        AppSession.refresh_expires_at > now,
    )


def save_token(
    db: Session, device: Device, *, session_id: int, service: str, environment: str, token: str, now: datetime
) -> DevicePushToken:
    """Enregistre (ou remplace) le jeton du téléphone, verrouillé par
    l'appelant. La session de la demande est relue sous ce verrou : une
    déconnexion validée entre la vérification de la demande et ici (elle
    verrouille aussi le téléphone) ne laisse pas de jeton derrière elle. Le
    même jeton déjà connu sur un autre téléphone le quitte (application
    réinstallée). Ne valide pas."""
    session = db.get(AppSession, session_id, populate_existing=True)
    if (
        device.revoked_at is not None
        or session is None
        or session.device_id != device.id
        or session.revoked_at is not None
        or session.refresh_expires_at <= now
    ):
        raise PushRefused("unauthorized", 401)
    if service != SERVICE_OF_PLATFORM.get(device.platform):
        raise PushRefused("push_service_mismatch", 409)
    if environment != server_environment():
        raise PushRefused("push_environment_mismatch", 409)
    pattern = _APNS_TOKEN if service == APNS else _TOKEN
    if not isinstance(token, str) or not pattern.fullmatch(token):
        raise PushRefused("invalid_push_token")
    if service == APNS:
        token = token.lower()
    elsewhere = (
        db.query(DevicePushToken)
        .filter(DevicePushToken.service == service, DevicePushToken.token == token, DevicePushToken.device_id != device.id)
        .with_for_update()
        .all()
    )
    for row in elsewhere:
        db.delete(row)
    db.flush()
    row = db.query(DevicePushToken).filter(DevicePushToken.device_id == device.id).with_for_update().one_or_none()
    if row is None:
        row = DevicePushToken(device_id=device.id, created_at=now)
        db.add(row)
    if row.token != token or row.service != service or row.environment != environment or row.disabled_at is not None:
        row.service, row.environment, row.token = service, environment, token
        row.disabled_at = row.disabled_reason = None
        row.updated_at = now
    db.flush()
    return row


def forget_token(db: Session, device_id: int) -> bool:
    """Efface le jeton du téléphone (déconnexion, téléphone coupé, demande
    de l'app). Ne valide pas. Rend True s'il y en avait un."""
    return bool(db.query(DevicePushToken).filter(DevicePushToken.device_id == device_id).delete(synchronize_session=False))


def disable_token(token: DevicePushToken, reason: str, now: datetime) -> None:
    """Google ou Apple disent que le jeton ne vaut plus : il n'est plus jamais
    essayé (l'app en enverra un nouveau si elle revient)."""
    if token.disabled_at is None:
        token.disabled_at = now
        token.disabled_reason = reason[:60]


def usable_token(db: Session, device_id: int, now: datetime) -> DevicePushToken | None:
    """Jeton du téléphone, s'il peut recevoir un push maintenant."""
    row = (
        db.query(DevicePushToken)
        .join(Device, Device.id == DevicePushToken.device_id)
        .filter(
            DevicePushToken.device_id == device_id,
            DevicePushToken.disabled_at.is_(None),
            DevicePushToken.environment == server_environment(),
            Device.revoked_at.is_(None),
            _connected(now),
        )
        .one_or_none()
    )
    return row


def push_targets(db: Session, account_id: int, ready_services: set[str], now: datetime) -> list[tuple[int, str]]:
    """(téléphone, service) de la personne qui peuvent recevoir un push :
    téléphone non coupé et connecté, jeton valide de l'environnement du
    serveur, service configuré."""
    if not ready_services:
        return []
    rows = (
        db.query(DevicePushToken.device_id, DevicePushToken.service)
        .join(Device, Device.id == DevicePushToken.device_id)
        .filter(
            Device.account_id == account_id,
            Device.revoked_at.is_(None),
            _connected(now),
            DevicePushToken.disabled_at.is_(None),
            DevicePushToken.environment == server_environment(),
            DevicePushToken.service.in_(sorted(ready_services)),
        )
        .order_by(DevicePushToken.device_id)
        .all()
    )
    return [(device_id, service) for device_id, service in rows]
