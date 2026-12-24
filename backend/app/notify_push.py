"""Expéditeurs push des notifications : FCM (Android) et APNs (iPhone).

Plan « Notifications NexisHub », PR 2. Comme les expéditeurs des bots
(backend/app/notify.py, notify_whatsapp.py), ce module ne fait qu'envoyer un
envoi déjà enregistré (`notification_deliveries`, canal `fcm` ou `apns`, un
par téléphone) et dire ce que Google ou Apple ont répondu, sans jamais
décider seul d'un renvoi.

Contenu
-------
Le titre et la phrase de la cloche (backend/app/cloche.py), dans la langue de
la personne : **jamais un montant ni un numéro**. Les données jointes
(`notification_id`, `kind`, `mission_id`) servent à l'app pour ouvrir le bon
écran ; elle relit l'état exact au serveur. Une alerte de mission part en
priorité haute (Android) et « sensible au temps » (iPhone).

Android : catégorie système `missions` (« Missions et argent »), créée par
l'app (PR 4).

FCM (HTTP v1)
-------------
Compte de service Google (`FCM_CREDENTIALS_FILE` : fichier JSON hors du
dépôt, un par environnement). Le backend signe lui-même le jeton d'accès
(JWT RS256 avec `cryptography`), le garde en mémoire jusqu'à 5 minutes avant
son expiration, puis appelle
`https://fcm.googleapis.com/v1/projects/<projet>/messages:send`.

APNs
----
Clé d'authentification Apple (.p8, `APNS_KEY_FILE`, `APNS_KEY_ID`,
`APNS_TEAM_ID`) et identifiant de l'app (`APNS_TOPIC`). Jeton du fournisseur
(JWT ES256) renouvelé toutes les 50 minutes. HTTP/2 obligatoire. Hôte selon
l'environnement du jeton : `api.sandbox.push.apple.com` (test) ou
`api.push.apple.com` (production).

Réponses, sans jamais décider seul d'un renvoi :

- acceptée : envoyée (identifiant du message gardé) ;
- connexion impossible avant l'envoi, trop de demandes, erreur du service :
  on pourra réessayer ;
- délai dépassé ou connexion coupée une fois la requête partie : incertaine ;
- jeton mort (appli désinstallée, jeton périmé) : le jeton est désactivé,
  plus jamais essayé, échec de cet envoi (le bot prend le relais,
  backend/app/notifications.py) ;
- jeton d'un autre projet ou d'une autre app (souvent un réglage du serveur,
  pas le téléphone) : échec de cet envoi, le jeton n'est pas désactivé ;
- clé ou compte refusés par Google ou Apple : le service est mis en pause
  15 minutes (`configured()` faux), les admins sont prévenus une fois par
  jour, et les push en attente partent par les bots
  (`notifications.send_due`) ;
- téléphone coupé ou déconnecté depuis : envoi devenu inutile.

Aucun texte de message ni aucun jeton n'est écrit dans les journaux (le jeton
d'un iPhone, dans l'adresse d'APNs que httpx journalise, est masqué par
nexis_logs). Les adresses de Google et d'Apple sont fixes : le jeton d'accès
et le jeton du fournisseur ne partent jamais ailleurs.
"""

from __future__ import annotations

import base64
import html
import json
import logging
import os
import re
import threading
import time
from datetime import timedelta
from pathlib import Path

import httpx
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import ec, padding, rsa
from cryptography.hazmat.primitives.asymmetric.utils import decode_dss_signature
from dotenv import load_dotenv
from sqlalchemy.orm import Session

from backend.app import cloche, notifications, push
from backend.app.models import Notification, NotificationDelivery

load_dotenv()

TIMEOUT = httpx.Timeout(10.0, connect=5.0)
FCM_API = "https://fcm.googleapis.com"
FCM_SCOPE = "https://www.googleapis.com/auth/firebase.messaging"
GOOGLE_TOKEN_URI = "https://oauth2.googleapis.com/token"
APNS_HOSTS = {push.TEST: "https://api.sandbox.push.apple.com", push.PRODUCTION: "https://api.push.apple.com"}
ANDROID_CHANNEL = "missions"
# Un push qui n'a pas pu être remis dans la journée ne sert plus.
TIME_TO_LIVE = 86400
APNS_JWT_LIFETIME = 50 * 60
# Apple refuse un jeton du fournisseur renouvelé plus d'une fois en 20 minutes.
APNS_JWT_MIN_RENEWAL = 20 * 60
ACCESS_TOKEN_MARGIN = 5 * 60
# Clé ou compte refusés : pause du service avant de réessayer.
AUTH_PAUSE = 15 * 60
# Identifiant de projet Google Cloud (va dans l'adresse de FCM).
_PROJECT_ID = re.compile(r"[a-z][a-z0-9-]{4,28}[a-z0-9]")

logger = logging.getLogger("nexis.notifications.push")


def _setting(name: str) -> str:
    return os.getenv(name, "").strip()


def _http_post(url: str, *, http2: bool = False, **kwargs) -> httpx.Response:
    """Seul appel réseau du module (remplacé par les faux serveurs de Google
    et d'Apple dans les tests). APNs exige HTTP/2."""
    if http2:
        return _http2_client().post(url, **kwargs)
    return httpx.post(url, **kwargs)


_HTTP2: httpx.Client | None = None
_HTTP2_LOCK = threading.Lock()


def _http2_client() -> httpx.Client:
    global _HTTP2
    with _HTTP2_LOCK:
        if _HTTP2 is None:
            _HTTP2 = httpx.Client(http2=True, timeout=TIMEOUT)
        return _HTTP2


def _b64(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode()


def _jwt(header: dict, claims: dict, sign) -> str:
    signing_input = f"{_b64(json.dumps(header, separators=(',', ':')).encode())}.{_b64(json.dumps(claims, separators=(',', ':')).encode())}"
    return f"{signing_input}.{_b64(sign(signing_input.encode()))}"


def _data(content: dict) -> dict[str, str]:
    return {
        "notification_id": str(content["notification_id"]),
        "kind": content["kind"],
        "mission_id": "" if content["mission_id"] is None else str(content["mission_id"]),
    }


def _transport_error(error: Exception) -> notifications.Outcome:
    if isinstance(error, (httpx.ConnectError, httpx.ConnectTimeout, httpx.PoolTimeout)):
        # La requête n'est jamais partie : réessayer est sûr.
        return notifications.Outcome("retry", error=f"connect:{type(error).__name__}")
    # Partie, réponse perdue : peut-être reçue.
    return notifications.Outcome("uncertain", error=f"transport:{type(error).__name__}")


def _retry_after(response: httpx.Response) -> timedelta | None:
    value = response.headers.get("retry-after", "")
    return timedelta(seconds=int(value)) if value.isdigit() and 0 < int(value) <= 3600 else None


class _Pause:
    """Service refusé par Google ou Apple (clé révoquée, compte désactivé) :
    plus essayé pendant `AUTH_PAUSE`, pour que les notifications partent par
    les bots plutôt que d'attendre."""

    def __init__(self) -> None:
        self.until = 0.0

    def start(self) -> None:
        self.until = time.time() + AUTH_PAUSE

    def active(self) -> bool:
        return time.time() < self.until


def _service_refused(db: Session, pause: _Pause, provider: str, error: str) -> notifications.Outcome:
    """Clé ou compte refusés : pause du service, une alerte aux admins par
    jour et par service. L'envoi en cours attend ; il partira par le bot."""
    pause.start()
    logger.error("%s refuse la clé du serveur (%s) : push en pause, les bots prennent le relais", provider, error)
    service = notifications.FCM if provider == "Google" else notifications.APNS
    notifications.enqueue_admins(
        db,
        event_key=f"admin_push_refused:{service}:{notifications._utcnow():%Y-%m-%d}",
        params=notifications.admin_text(
            f"Push {service.upper()} refusé par {provider} ({html.escape(error)}). "
            "Les notifications partent par les bots en attendant. "
            + ("Vérifier le compte de service FCM." if service == notifications.FCM else "Vérifier la clé APNs.")
        ),
    )
    return notifications.Outcome("unconfigured", error=error)


def _usable(db: Session, delivery: NotificationDelivery):
    token = push.usable_token(db, delivery.device_id, notifications._utcnow())
    if token is None or token.service != delivery.channel:
        return None
    return token


# --- FCM (Android) -----------------------------------------------------------------------


class _FcmCredentials:
    """Compte de service lu une fois (le fichier peut changer : il est relu
    si son chemin change)."""

    def __init__(self) -> None:
        self.lock = threading.Lock()
        self.path: str | None = None
        self.account: dict | None = None
        self.key: rsa.RSAPrivateKey | None = None
        self.access_token: str | None = None
        self.expires_at = 0.0
        self.pause = _Pause()

    def load(self) -> bool:
        path = _setting("FCM_CREDENTIALS_FILE")
        with self.lock:
            if path and path == self.path and self.account is not None:
                return True
            self.path, self.account, self.key, self.access_token = path or None, None, None, None
            if not path:
                return False
            try:
                account = json.loads(Path(path).read_text(encoding="utf-8"))
                key = serialization.load_pem_private_key(account["private_key"].encode(), password=None)
            except (OSError, ValueError, KeyError, TypeError):
                logger.error("FCM : fichier du compte de service illisible (FCM_CREDENTIALS_FILE)")
                return False
            project = account.get("project_id")
            if not isinstance(key, rsa.RSAPrivateKey) or not account.get("client_email") or not isinstance(project, str) or not _PROJECT_ID.fullmatch(project):
                logger.error("FCM : compte de service incomplet (FCM_CREDENTIALS_FILE)")
                return False
            if account.get("token_uri", GOOGLE_TOKEN_URI) != GOOGLE_TOKEN_URI:
                # Le jeton d'accès ne part que chez Google.
                logger.error("FCM : adresse de jeton inattendue dans le compte de service")
                return False
            self.account, self.key = account, key
            return True

    def forget_access_token(self) -> None:
        with self.lock:
            self.access_token, self.expires_at = None, 0.0


FCM_CREDENTIALS = _FcmCredentials()


def _fcm_access_token(db: Session) -> str | notifications.Outcome:
    """Jeton d'accès OAuth de Google, gardé jusqu'à 5 minutes avant son
    expiration. Rend une issue d'envoi si on ne peut pas l'obtenir."""
    credentials = FCM_CREDENTIALS
    with credentials.lock:
        if credentials.access_token and time.time() < credentials.expires_at - ACCESS_TOKEN_MARGIN:
            return credentials.access_token
        account, key = credentials.account, credentials.key
    if account is None or key is None:
        return notifications.Outcome("unconfigured", error="fcm_not_configured")
    now = int(time.time())
    assertion = _jwt(
        {"alg": "RS256", "typ": "JWT"},
        {"iss": account["client_email"], "scope": FCM_SCOPE, "aud": GOOGLE_TOKEN_URI, "iat": now, "exp": now + 3600},
        lambda data: key.sign(data, padding.PKCS1v15(), hashes.SHA256()),
    )
    try:
        response = _http_post(
            GOOGLE_TOKEN_URI,
            data={"grant_type": "urn:ietf:params:oauth:grant-type:jwt-bearer", "assertion": assertion},
            timeout=TIMEOUT,
        )
    except httpx.HTTPError as error:
        # Aucun message n'est parti : réessayer est toujours sûr.
        return notifications.Outcome("retry", error=f"fcm_oauth:{type(error).__name__}")
    try:
        answer = response.json()
    except ValueError:
        answer = {}
    if response.status_code == 200 and isinstance(answer, dict) and isinstance(answer.get("access_token"), str):
        lifetime = answer.get("expires_in") if isinstance(answer.get("expires_in"), int) else 3600
        with credentials.lock:
            credentials.access_token = answer["access_token"]
            credentials.expires_at = time.time() + lifetime
        return answer["access_token"]
    if response.status_code >= 500 or response.status_code == 429:
        return notifications.Outcome("retry", error=f"fcm_oauth_{response.status_code}")
    return _service_refused(db, credentials.pause, "Google", f"fcm_oauth_{response.status_code}")


def _fcm_error_code(answer) -> str:
    error = answer.get("error") if isinstance(answer, dict) else None
    for detail in (error.get("details") or []) if isinstance(error, dict) else []:
        if isinstance(detail, dict) and isinstance(detail.get("errorCode"), str):
            return detail["errorCode"]
    status = error.get("status") if isinstance(error, dict) else None
    return status if isinstance(status, str) else ""


class FcmTransport:
    channel = notifications.FCM

    def configured(self) -> bool:
        return FCM_CREDENTIALS.load() and not FCM_CREDENTIALS.pause.active()

    def send(self, db: Session, notification: Notification, delivery: NotificationDelivery) -> notifications.Outcome:
        token = _usable(db, delivery)
        if token is None:
            return notifications.Outcome("obsolete", error="push_token_missing")
        if not self.configured():
            return notifications.Outcome("unconfigured", error="fcm_not_configured")
        access = _fcm_access_token(db)
        if isinstance(access, notifications.Outcome):
            return access
        content = cloche.push_content(db, notification)
        message = {
            "message": {
                "token": token.token,
                "notification": {"title": content["title"], "body": content["body"]},
                "data": _data(content),
                "android": {
                    "priority": "HIGH" if content["mission_alert"] else "NORMAL",
                    "ttl": f"{TIME_TO_LIVE}s",
                    "notification": {"channel_id": ANDROID_CHANNEL},
                },
            }
        }
        project = FCM_CREDENTIALS.account["project_id"]
        url = f"{FCM_API}/v1/projects/{project}/messages:send"
        try:
            response = _http_post(url, json=message, headers={"Authorization": f"Bearer {access}"}, timeout=TIMEOUT)
        except httpx.HTTPError as error:
            return _transport_error(error)
        return self._outcome(db, response, token)

    def _outcome(self, db: Session, response: httpx.Response, token) -> notifications.Outcome:
        try:
            answer = response.json()
        except ValueError:
            answer = {}
        status = response.status_code
        if status == 200:
            name = answer.get("name") if isinstance(answer, dict) else None
            if isinstance(name, str) and name:
                return notifications.Outcome("sent", message_id=name.rsplit("/", 1)[-1])
            return notifications.Outcome("uncertain", error="fcm_unreadable_answer")
        code = _fcm_error_code(answer)
        error = f"fcm_{status}:{code}" if code else f"fcm_{status}"
        if code == "UNREGISTERED":
            # Appli désinstallée ou jeton périmé : seule réponse qui désactive.
            push.disable_token(token, "fcm:UNREGISTERED", notifications._utcnow())
            return notifications.Outcome("refused", error=error)
        if code == "SENDER_ID_MISMATCH":
            # Jeton d'un autre projet Firebase : souvent le mauvais compte de
            # service sur ce serveur. Jamais de désactivation en masse.
            logger.warning("FCM : jeton d'un autre projet Firebase (envoi refusé, jeton gardé)")
            return notifications.Outcome("refused", error=error)
        if status == 429 or code == "QUOTA_EXCEEDED":
            return notifications.Outcome("retry", error=error, retry_after=_retry_after(response))
        if status >= 500 or code in ("UNAVAILABLE", "INTERNAL"):
            return notifications.Outcome("retry", error=error, retry_after=_retry_after(response))
        if status in (401, 403) or code == "THIRD_PARTY_AUTH_ERROR":
            FCM_CREDENTIALS.forget_access_token()
            return _service_refused(db, FCM_CREDENTIALS.pause, "Google", error)
        return notifications.Outcome("refused", error=error)


# --- APNs (iPhone) -----------------------------------------------------------------------


class _ApnsKey:
    def __init__(self) -> None:
        self.lock = threading.Lock()
        self.source: tuple | None = None
        self.key: ec.EllipticCurvePrivateKey | None = None
        self.jwt: str | None = None
        self.issued_at = 0.0
        self.pause = _Pause()

    def load(self) -> bool:
        source = (_setting("APNS_KEY_FILE"), _setting("APNS_KEY_ID"), _setting("APNS_TEAM_ID"), _setting("APNS_TOPIC"))
        with self.lock:
            if source == self.source and self.key is not None:
                return True
            self.source, self.key, self.jwt = source, None, None
            path, key_id, team_id, topic = source
            if not (path and len(key_id) == 10 and len(team_id) == 10 and topic):
                return False
            try:
                key = serialization.load_pem_private_key(Path(path).read_bytes(), password=None)
            except (OSError, ValueError, TypeError):
                logger.error("APNs : clé illisible (APNS_KEY_FILE)")
                return False
            if not isinstance(key, ec.EllipticCurvePrivateKey) or key.curve.name != "secp256r1":
                logger.error("APNs : la clé doit être une clé P-256 d'Apple (.p8)")
                return False
            self.key = key
            return True

    def provider_token(self) -> str:
        with self.lock:
            if self.jwt is None or time.time() - self.issued_at > APNS_JWT_LIFETIME:
                _path, key_id, team_id, _topic = self.source
                key = self.key

                def sign(data: bytes) -> bytes:
                    r, s = decode_dss_signature(key.sign(data, ec.ECDSA(hashes.SHA256())))
                    return r.to_bytes(32, "big") + s.to_bytes(32, "big")

                self.issued_at = time.time()
                self.jwt = _jwt({"alg": "ES256", "kid": key_id}, {"iss": team_id, "iat": int(self.issued_at)}, sign)
            return self.jwt

    def forget_provider_token(self) -> None:
        """Renouvelé au prochain envoi, sauf s'il a moins de 20 minutes
        (Apple refuserait : TooManyProviderTokenUpdates)."""
        with self.lock:
            if time.time() - self.issued_at >= APNS_JWT_MIN_RENEWAL:
                self.jwt = None


APNS_KEY = _ApnsKey()
# Raisons d'Apple qui disent que le jeton ne vaut plus. `DeviceTokenNotForTopic`
# n'en est pas : c'est souvent le mauvais APNS_TOPIC sur ce serveur, et le
# jeton n'est jamais désactivé pour ça.
APNS_DEAD_TOKEN = {"BadDeviceToken", "Unregistered", "ExpiredToken"}
APNS_AUTH = {"ExpiredProviderToken", "InvalidProviderToken", "MissingProviderToken", "BadCertificate", "BadCertificateEnvironment", "Forbidden"}


class ApnsTransport:
    channel = notifications.APNS

    def configured(self) -> bool:
        return APNS_KEY.load() and not APNS_KEY.pause.active()

    def send(self, db: Session, notification: Notification, delivery: NotificationDelivery) -> notifications.Outcome:
        token = _usable(db, delivery)
        if token is None:
            return notifications.Outcome("obsolete", error="push_token_missing")
        if not self.configured():
            return notifications.Outcome("unconfigured", error="apns_not_configured")
        content = cloche.push_content(db, notification)
        mission_alert = content["mission_alert"]
        body = {
            "aps": {
                "alert": {"title": content["title"], "body": content["body"]},
                "sound": "default",
                "interruption-level": "time-sensitive" if mission_alert else "active",
            },
            "nexis": _data(content),
        }
        headers = {
            "authorization": f"bearer {APNS_KEY.provider_token()}",
            "apns-topic": APNS_KEY.source[3],
            "apns-push-type": "alert",
            "apns-priority": "10",
            "apns-expiration": str(int(time.time()) + TIME_TO_LIVE),
        }
        url = f"{APNS_HOSTS[token.environment]}/3/device/{token.token}"
        try:
            response = _http_post(url, http2=True, json=body, headers=headers, timeout=TIMEOUT)
        except httpx.HTTPError as error:
            return _transport_error(error)
        return self._outcome(db, response, token)

    def _outcome(self, db: Session, response: httpx.Response, token) -> notifications.Outcome:
        status = response.status_code
        if status == 200:
            return notifications.Outcome("sent", message_id=response.headers.get("apns-id") or None)
        try:
            answer = response.json()
        except ValueError:
            answer = {}
        reason = answer.get("reason") if isinstance(answer, dict) and isinstance(answer.get("reason"), str) else ""
        error = f"apns_{status}:{reason}" if reason else f"apns_{status}"
        if status == 410 or reason in APNS_DEAD_TOKEN:
            push.disable_token(token, f"apns:{reason or status}", notifications._utcnow())
            return notifications.Outcome("refused", error=error)
        if status == 429 or reason == "TooManyRequests":
            return notifications.Outcome("retry", error=error, retry_after=_retry_after(response))
        if status >= 500:
            return notifications.Outcome("retry", error=error, retry_after=_retry_after(response))
        if status == 403 or reason in APNS_AUTH:
            APNS_KEY.forget_provider_token()
            return _service_refused(db, APNS_KEY.pause, "Apple", error)
        return notifications.Outcome("refused", error=error)


notifications.register_transport(FcmTransport())
notifications.register_transport(ApnsTransport())
