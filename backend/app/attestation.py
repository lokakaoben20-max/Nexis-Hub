"""Vérification des téléphones par Apple (App Attest) et Google (Play Integrity).

Décision de Ben (2026-11-07, confirmée le 2026-12-12) : aucune action d'argent
sortante, ni décision d'argent d'un admin, depuis un téléphone qu'Apple ou
Google n'a pas reconnu comme une vraie app NexisHub sur un vrai téléphone.

Le parcours, le même sur les deux systèmes :

1. L'app demande un défi (`new_challenge`) : un nombre aléatoire, à usage
   unique, valable 5 minutes, lié à ce téléphone.
2. Elle fait signer par Apple ou Google l'empreinte de
   `nexis-app-attest-v1 \\n défi \\n empreinte de la clé du téléphone`
   (`client_data`). La vérification réussie prouve donc trois choses à la
   fois : l'app est la nôtre, le téléphone est vrai, et c'est bien ce
   téléphone-là (sa clé d'appareil) qui demande.
3. Le serveur vérifie la réponse (`attest`) : le défi est consommé avant toute
   vérification, une réponse ne sert qu'une fois.

Une vérification vaut `ATTESTATION_VALIDITY` (30 jours) : passé ce délai,
l'app la refait d'elle-même. Sans configuration (identifiant de l'app chez
Apple, compte de service Google), le serveur refuse de vérifier : le
téléphone reste « non vérifié », jamais vérifié par défaut.

Apple : https://developer.apple.com/documentation/devicecheck/validating-apps-that-connect-to-your-server
Google : https://developer.android.com/google/play/integrity/verdicts
"""

from __future__ import annotations

import base64
import binascii
import hashlib
import hmac
import json
import logging
import os
import secrets
import threading
import time
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Callable

import httpx
from cryptography import x509
from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import ec, padding, rsa
from sqlalchemy.orm import Session

import nexis_config
from backend.app.app_auth import AuthError
from backend.app.models import AuthEvent, Device, DeviceAttestationChallenge

logger = logging.getLogger(__name__)

ATTESTATION_VALIDITY = timedelta(days=30)
CHALLENGE_TTL = timedelta(minutes=5)
CLIENT_DATA_CONTEXT = "nexis-app-attest-v1"
# Taille au plus d'une réponse d'Apple ou de Google : une attestation App
# Attest pèse environ 5 Ko, un jeton Play Integrity moins de 2 Ko.
MAX_EVIDENCE_BYTES = 16 * 1024

SOURCE_APPLE = "apple_app_attest"
SOURCE_GOOGLE = "google_play_integrity"

# --- Configuration ---------------------------------------------------------------

APPLE_APP_ID_ENV = "APPLE_APP_ATTEST_APP_ID"
APPLE_DEVELOPMENT_ENV = "APPLE_APP_ATTEST_DEVELOPMENT"
GOOGLE_PACKAGE_ENV = "PLAY_INTEGRITY_PACKAGE"
GOOGLE_CERTS_ENV = "PLAY_INTEGRITY_CERT_SHA256"
GOOGLE_CREDENTIALS_ENV = "PLAY_INTEGRITY_CREDENTIALS_FILE"
GOOGLE_ALLOW_UNRECOGNIZED_ENV = "PLAY_INTEGRITY_ALLOW_UNRECOGNIZED"


def _setting(name: str) -> str:
    return os.getenv(name, "").strip()


def _flag(name: str) -> bool:
    return _setting(name).lower() in {"1", "true", "oui", "yes"}


def _production() -> bool:
    return nexis_config.environnement() == "production"


def apple_app_ids() -> list[str]:
    """`ÉQUIPE.com.nexishub.app` : l'identifiant d'équipe Apple, un point, puis
    l'identifiant de l'app. Plusieurs, séparés par des virgules."""
    return [value.strip() for value in _setting(APPLE_APP_ID_ENV).split(",") if value.strip()]


def apple_development_allowed() -> bool:
    """Les clés App Attest de développement (app lancée depuis Xcode) ne sont
    jamais acceptées en production."""
    return _flag(APPLE_DEVELOPMENT_ENV) and not _production()


def google_package() -> str:
    return _setting(GOOGLE_PACKAGE_ENV) or "com.nexishub.app"


def google_cert_digests() -> set[bytes]:
    """Empreintes SHA-256 du certificat de signature de l'app (celui de
    Google Play), en hexadécimal ou en base64 ; séparées par des virgules."""
    digests = set()
    for value in _setting(GOOGLE_CERTS_ENV).split(","):
        cleaned = value.strip().replace(":", "")
        if not cleaned:
            continue
        try:
            digest = bytes.fromhex(cleaned)
        except ValueError:
            digest = _b64any(cleaned)
        if len(digest) == 32:
            digests.add(digest)
    return digests


def google_unrecognized_allowed() -> bool:
    """Apps des testeurs (installées hors de Google Play) : acceptées seulement
    hors production, et seulement si on le demande."""
    return _flag(GOOGLE_ALLOW_UNRECOGNIZED_ENV) and not _production()


# --- Défi -------------------------------------------------------------------------


@dataclass(frozen=True)
class Challenge:
    value: str
    expires_at: datetime
    platform: str


def _sha256_hex(text: str) -> str:
    return hashlib.sha256(text.encode()).hexdigest()


def client_data(challenge: str, device: Device) -> bytes:
    return f"{CLIENT_DATA_CONTEXT}\n{challenge}\n{device.key_thumbprint}".encode()


def client_data_hash(challenge: str, device: Device) -> bytes:
    return hashlib.sha256(client_data(challenge, device)).digest()


def _active_device(db: Session, device_id: int) -> Device:
    device = db.query(Device).filter(Device.id == device_id).with_for_update().one_or_none()
    if device is None or device.revoked_at is not None:
        raise AuthError("unauthorized", 401)
    return device


def new_challenge(db: Session, device_id: int, *, now: datetime | None = None) -> Challenge:
    """Un défi neuf pour ce téléphone ; les défis qu'il n'a pas utilisés
    tombent (un seul en cours à la fois)."""
    now = now or datetime.utcnow()
    device = _active_device(db, device_id)
    db.query(DeviceAttestationChallenge).filter(
        DeviceAttestationChallenge.device_id == device.id, DeviceAttestationChallenge.used_at.is_(None)
    ).update({DeviceAttestationChallenge.used_at: now}, synchronize_session=False)
    value = secrets.token_urlsafe(32)
    row = DeviceAttestationChallenge(
        device_id=device.id, challenge_hash=_sha256_hex(value), created_at=now, expires_at=now + CHALLENGE_TTL
    )
    db.add(row)
    db.commit()
    return Challenge(value=value, expires_at=row.expires_at, platform=device.platform)


# --- Vérification -----------------------------------------------------------------


class AttestationRefused(Exception):
    """La réponse d'Apple ou de Google ne prouve pas ce qu'elle doit prouver.
    `reason` reste dans le journal ; l'app ne reçoit qu'un code général."""

    def __init__(self, reason: str):
        super().__init__(reason)
        self.reason = reason


class AttestationUnavailable(Exception):
    """Vérification impossible maintenant (pas configurée, Google injoignable) :
    l'app réessaiera plus tard ; le téléphone reste non vérifié."""


GoogleDecoder = Callable[[str, str], dict]


def attest(
    db: Session,
    device_id: int,
    *,
    challenge: str,
    apple_key_id: str | None = None,
    apple_attestation: str | None = None,
    google_token: str | None = None,
    now: datetime | None = None,
    apple_root: x509.Certificate | None = None,
    google_decoder: GoogleDecoder | None = None,
) -> Device:
    """Vérifie la réponse d'Apple ou de Google pour ce téléphone. Le défi est
    consommé d'abord, même si la vérification échoue ensuite."""
    now = now or datetime.utcnow()
    device = _active_device(db, device_id)
    row = (
        db.query(DeviceAttestationChallenge)
        .filter(
            DeviceAttestationChallenge.device_id == device.id,
            DeviceAttestationChallenge.challenge_hash == _sha256_hex(challenge or ""),
        )
        .with_for_update()
        .one_or_none()
    )
    if row is None or row.used_at is not None or row.expires_at <= now:
        db.rollback()
        raise AuthError("attestation_challenge_invalid", 400)
    row.used_at = now
    db.commit()
    device = _active_device(db, device_id)

    expected = client_data_hash(challenge, device)
    try:
        if device.platform == "ios":
            if not apple_key_id or not apple_attestation or google_token:
                raise AttestationRefused("wrong_evidence_for_platform")
            verify_apple(
                attestation_b64=apple_attestation,
                key_id_b64=apple_key_id,
                client_data_hash=expected,
                now=now,
                root=apple_root,
            )
            source = SOURCE_APPLE
        else:
            if not google_token or apple_key_id or apple_attestation:
                raise AttestationRefused("wrong_evidence_for_platform")
            verify_google(token=google_token, client_data_hash=expected, now=now, decoder=google_decoder)
            source = SOURCE_GOOGLE
    except AttestationRefused as refusal:
        logger.warning("Vérification du téléphone %s refusée : %s", device.id, refusal.reason)
        db.add(AuthEvent(account_id=device.account_id, device_id=device.id, type="device_attestation", result="refused", created_at=now))
        db.commit()
        raise AuthError("device_attestation_refused", 403) from refusal
    except AttestationUnavailable as error:
        logger.error("Vérification du téléphone %s impossible : %s", device.id, error)
        db.rollback()
        raise AuthError("attestation_unavailable", 503) from error

    device.attestation = "verified"
    device.attested_at = now
    device.attestation_source = source
    db.add(AuthEvent(account_id=device.account_id, device_id=device.id, type="device_attestation", result="verified", created_at=now))
    db.commit()
    return device


def is_attested(device: Device, now: datetime) -> bool:
    """Vérifié par Apple ou Google il y a moins de 30 jours."""
    return (
        device.attestation == "verified"
        and device.attested_at is not None
        and now - device.attested_at < ATTESTATION_VALIDITY
    )


def attestation_expires_at(device: Device) -> datetime | None:
    if device.attestation != "verified" or device.attested_at is None:
        return None
    return device.attested_at + ATTESTATION_VALIDITY


# --- Apple App Attest ----------------------------------------------------------------

# Racine d'Apple pour App Attest, publiée sur
# https://www.apple.com/certificateauthority/Apple_App_Attestation_Root_CA.pem
# (SHA-256 1C:B9:82:3B:A2:8B:A6:AD:2D:33:A0:06:94:1D:E2:AE:4F:51:3E:F1:D4:E8:31:B9:F7:E0:FA:7B:62:42:C9:32).
APPLE_ROOT_PEM = b"""-----BEGIN CERTIFICATE-----
MIICITCCAaegAwIBAgIQC/O+DvHN0uD7jG5yH2IXmDAKBggqhkjOPQQDAzBSMSYw
JAYDVQQDDB1BcHBsZSBBcHAgQXR0ZXN0YXRpb24gUm9vdCBDQTETMBEGA1UECgwK
QXBwbGUgSW5jLjETMBEGA1UECAwKQ2FsaWZvcm5pYTAeFw0yMDAzMTgxODMyNTNa
Fw00NTAzMTUwMDAwMDBaMFIxJjAkBgNVBAMMHUFwcGxlIEFwcCBBdHRlc3RhdGlv
biBSb290IENBMRMwEQYDVQQKDApBcHBsZSBJbmMuMRMwEQYDVQQIDApDYWxpZm9y
bmlhMHYwEAYHKoZIzj0CAQYFK4EEACIDYgAERTHhmLW07ATaFQIEVwTtT4dyctdh
NbJhFs/Ii2FdCgAHGbpphY3+d8qjuDngIN3WVhQUBHAoMeQ/cLiP1sOUtgjqK9au
Yen1mMEvRq9Sk3Jm5X8U62H+xTD3FE9TgS41o0IwQDAPBgNVHRMBAf8EBTADAQH/
MB0GA1UdDgQWBBSskRBTM72+aEH/pwyp5frq5eWKoTAOBgNVHQ8BAf8EBAMCAQYw
CgYIKoZIzj0EAwMDaAAwZQIwQgFGnByvsiVbpTKwSga0kP0e8EeDS4+sQmTvb7vn
53O5+FRXgeLhpJ06ysC5PrOyAjEAp5U4xDgEgllF7En3VcE3iexZZtKeYnpqtijV
oyFraWVIyd/dganmrduC1bmTBGwD
-----END CERTIFICATE-----
"""
APPLE_ROOT_SHA256 = "1cb9823ba28ba6ad2d33a006941de2ae4f513ef1d4e831b9f7e0fa7b6242c932"
APPLE_NONCE_OID = x509.ObjectIdentifier("1.2.840.113635.100.8.2")
AAGUID_PRODUCTION = b"appattest" + b"\x00" * 7
AAGUID_DEVELOPMENT = b"appattestdevelop"


def apple_root() -> x509.Certificate:
    root = x509.load_pem_x509_certificate(APPLE_ROOT_PEM)
    if root.fingerprint(hashes.SHA256()).hex() != APPLE_ROOT_SHA256:
        raise AttestationUnavailable("apple_root_mismatch")
    return root


def _b64any(value: str) -> bytes:
    """Base64 standard ou « URL », avec ou sans `=` à la fin."""
    text = (value or "").strip()
    padded = text + "=" * (-len(text) % 4)
    try:
        if "-" in text or "_" in text:
            return base64.urlsafe_b64decode(padded.encode())
        return base64.b64decode(padded.encode(), validate=True)
    except (binascii.Error, ValueError):
        return b""


def _check_validity(cert: x509.Certificate, now: datetime) -> None:
    moment = now.replace(tzinfo=timezone.utc)
    if not cert.not_valid_before_utc <= moment <= cert.not_valid_after_utc:
        raise AttestationRefused("apple_certificate_expired")


def _issued_by(child: x509.Certificate, parent: x509.Certificate) -> None:
    try:
        child.verify_directly_issued_by(parent)
    except (InvalidSignature, ValueError, TypeError):
        raise AttestationRefused("apple_chain_invalid")


def _apple_nonce(cert: x509.Certificate) -> bytes:
    """L'extension 1.2.840.113635.100.8.2 : SEQUENCE { [1] { OCTET STRING } }."""
    try:
        value = cert.extensions.get_extension_for_oid(APPLE_NONCE_OID).value
    except x509.ExtensionNotFound:
        raise AttestationRefused("apple_nonce_missing")
    data = getattr(value, "value", b"")
    try:
        sequence, rest = _der(data, 0x30)
        tagged, _ = _der(sequence, 0xA1)
        nonce, _ = _der(tagged, 0x04)
    except ValueError:
        raise AttestationRefused("apple_nonce_unreadable")
    if rest or len(nonce) != 32:
        raise AttestationRefused("apple_nonce_unreadable")
    return nonce


def _der(data: bytes, tag: int) -> tuple[bytes, bytes]:
    """Un élément DER du type attendu : (contenu, reste)."""
    if len(data) < 2 or data[0] != tag:
        raise ValueError("der_tag")
    length, offset = data[1], 2
    if length & 0x80:
        count = length & 0x7F
        if count == 0 or count > 2 or len(data) < 2 + count:
            raise ValueError("der_length")
        length = int.from_bytes(data[2 : 2 + count], "big")
        offset = 2 + count
    end = offset + length
    if end > len(data):
        raise ValueError("der_short")
    return data[offset:end], data[end:]


def verify_apple(
    *,
    attestation_b64: str,
    key_id_b64: str,
    client_data_hash: bytes,
    now: datetime,
    root: x509.Certificate | None = None,
    app_ids: list[str] | None = None,
    development_allowed: bool | None = None,
) -> None:
    """Les étapes d'Apple, dans l'ordre de sa documentation. Lève
    `AttestationRefused` à la première qui ne tient pas."""
    app_ids = apple_app_ids() if app_ids is None else app_ids
    if not app_ids:
        raise AttestationUnavailable("apple_not_configured")
    development_allowed = apple_development_allowed() if development_allowed is None else development_allowed
    root = root or apple_root()

    raw = _b64any(attestation_b64)
    key_id = _b64any(key_id_b64)
    if not raw or len(raw) > MAX_EVIDENCE_BYTES or len(key_id) != 32:
        raise AttestationRefused("apple_evidence_unreadable")
    try:
        document = cbor_loads(raw)
    except ValueError:
        raise AttestationRefused("apple_cbor_invalid")
    if not isinstance(document, dict) or document.get("fmt") != "apple-appattest":
        raise AttestationRefused("apple_format")
    statement, auth_data = document.get("attStmt"), document.get("authData")
    if not isinstance(statement, dict) or not isinstance(auth_data, bytes):
        raise AttestationRefused("apple_format")
    chain = statement.get("x5c")
    if not isinstance(chain, list) or len(chain) != 2 or not all(isinstance(item, bytes) for item in chain):
        raise AttestationRefused("apple_chain_invalid")
    try:
        credential, intermediate = (x509.load_der_x509_certificate(item) for item in chain)
    except ValueError:
        raise AttestationRefused("apple_chain_invalid")

    # 1. La chaîne remonte à la racine d'Apple.
    for cert in (credential, intermediate):
        _check_validity(cert, now)
    _issued_by(intermediate, root)
    _issued_by(credential, intermediate)

    # 2-4. Le nonce du certificat est l'empreinte de authData + clientDataHash.
    if not hmac.compare_digest(_apple_nonce(credential), hashlib.sha256(auth_data + client_data_hash).digest()):
        raise AttestationRefused("apple_nonce_mismatch")

    # 5. L'identifiant de clé est l'empreinte de la clé publique du certificat.
    public_key = credential.public_key()
    if not isinstance(public_key, ec.EllipticCurvePublicKey) or not isinstance(public_key.curve, ec.SECP256R1):
        raise AttestationRefused("apple_key_type")
    point = public_key.public_bytes(serialization.Encoding.X962, serialization.PublicFormat.UncompressedPoint)
    if not hmac.compare_digest(hashlib.sha256(point).digest(), key_id):
        raise AttestationRefused("apple_key_id_mismatch")

    # 6-9. authData : notre app, compteur à zéro, bon environnement, même clé.
    if len(auth_data) < 55:
        raise AttestationRefused("apple_auth_data_short")
    rp_id_hash = auth_data[0:32]
    counter = int.from_bytes(auth_data[33:37], "big")
    aaguid = auth_data[37:53]
    credential_id_length = int.from_bytes(auth_data[53:55], "big")
    credential_id = auth_data[55 : 55 + credential_id_length]
    if not any(hmac.compare_digest(rp_id_hash, hashlib.sha256(app_id.encode()).digest()) for app_id in app_ids):
        raise AttestationRefused("apple_app_id_mismatch")
    if counter != 0:
        raise AttestationRefused("apple_counter")
    if aaguid != AAGUID_PRODUCTION and not (development_allowed and aaguid == AAGUID_DEVELOPMENT):
        raise AttestationRefused("apple_environment")
    if not hmac.compare_digest(credential_id, key_id):
        raise AttestationRefused("apple_credential_id_mismatch")


# CBOR (RFC 8949), juste ce qu'une attestation App Attest contient : entiers,
# octets, textes, listes et dictionnaires de longueur connue.
_CBOR_MAX_DEPTH = 8
_CBOR_MAX_ITEMS = 64


def cbor_loads(data: bytes) -> Any:
    value, offset = _cbor_item(data, 0, 0)
    if offset != len(data):
        raise ValueError("cbor_trailing")
    return value


def _cbor_item(data: bytes, offset: int, depth: int) -> tuple[Any, int]:
    if depth > _CBOR_MAX_DEPTH or offset >= len(data):
        raise ValueError("cbor_depth")
    head = data[offset]
    major, info = head >> 5, head & 0x1F
    offset += 1
    if info < 24:
        argument = info
    elif info in (24, 25, 26, 27):
        size = 1 << (info - 24)
        if offset + size > len(data):
            raise ValueError("cbor_short")
        argument = int.from_bytes(data[offset : offset + size], "big")
        offset += size
    else:
        raise ValueError("cbor_indefinite")
    if major == 0:
        return argument, offset
    if major == 1:
        return -1 - argument, offset
    if major in (2, 3):
        end = offset + argument
        if end > len(data):
            raise ValueError("cbor_short")
        chunk = data[offset:end]
        if major == 2:
            return chunk, end
        try:
            return chunk.decode("utf-8"), end
        except UnicodeDecodeError:
            raise ValueError("cbor_text")
    if major == 4:
        if argument > _CBOR_MAX_ITEMS:
            raise ValueError("cbor_too_many")
        items = []
        for _ in range(argument):
            item, offset = _cbor_item(data, offset, depth + 1)
            items.append(item)
        return items, offset
    if major == 5:
        if argument > _CBOR_MAX_ITEMS:
            raise ValueError("cbor_too_many")
        mapping: dict = {}
        for _ in range(argument):
            key, offset = _cbor_item(data, offset, depth + 1)
            if not isinstance(key, (str, int)) or key in mapping:
                raise ValueError("cbor_key")
            mapping[key], offset = _cbor_item(data, offset, depth + 1)
        return mapping, offset
    raise ValueError("cbor_type")


# --- Google Play Integrity ---------------------------------------------------------

PLAY_INTEGRITY_API = "https://playintegrity.googleapis.com"
PLAY_INTEGRITY_SCOPE = "https://www.googleapis.com/auth/playintegrity"
GOOGLE_TOKEN_URI = "https://oauth2.googleapis.com/token"
GOOGLE_TOKEN_MAX_AGE = timedelta(minutes=10)
TIMEOUT = 15.0


def play_integrity_nonce(client_data_hash: bytes) -> str:
    """Le nonce donné par l'app à Play Integrity : base64 « URL », sans `=`."""
    return base64.urlsafe_b64encode(client_data_hash).rstrip(b"=").decode()


def verify_google(
    *,
    token: str,
    client_data_hash: bytes,
    now: datetime,
    decoder: GoogleDecoder | None = None,
    package: str | None = None,
    cert_digests: set[bytes] | None = None,
    unrecognized_allowed: bool | None = None,
) -> None:
    """Fait déchiffrer le jeton par Google, puis vérifie le verdict."""
    package = package or google_package()
    cert_digests = google_cert_digests() if cert_digests is None else cert_digests
    unrecognized_allowed = google_unrecognized_allowed() if unrecognized_allowed is None else unrecognized_allowed
    if not cert_digests and not unrecognized_allowed:
        raise AttestationUnavailable("google_not_configured")
    if not token or len(token) > MAX_EVIDENCE_BYTES:
        raise AttestationRefused("google_token_unreadable")
    answer = (decoder or GOOGLE_DECODER.decode)(package, token)
    payload = answer.get("tokenPayloadExternal") if isinstance(answer, dict) else None
    if not isinstance(payload, dict):
        raise AttestationRefused("google_payload_missing")

    details = payload.get("requestDetails") or {}
    nonce = str(details.get("nonce") or "").rstrip("=")
    if details.get("requestPackageName") != package:
        raise AttestationRefused("google_package_mismatch")
    if not hmac.compare_digest(nonce.encode(), play_integrity_nonce(client_data_hash).encode()):
        raise AttestationRefused("google_nonce_mismatch")
    try:
        issued = datetime.utcfromtimestamp(int(details.get("timestampMillis")) / 1000)
    except (TypeError, ValueError):
        raise AttestationRefused("google_timestamp")
    if abs(now - issued) > GOOGLE_TOKEN_MAX_AGE:
        raise AttestationRefused("google_timestamp")

    app = payload.get("appIntegrity") or {}
    verdict = app.get("appRecognitionVerdict")
    if verdict != "PLAY_RECOGNIZED" and not (unrecognized_allowed and verdict == "UNRECOGNIZED_VERSION"):
        raise AttestationRefused(f"google_app_{str(verdict).lower()}"[:40])
    if verdict == "PLAY_RECOGNIZED" and app.get("packageName") != package:
        raise AttestationRefused("google_package_mismatch")
    if cert_digests:
        presented = {_b64any(str(item)) for item in app.get("certificateSha256Digest") or []}
        if not presented & cert_digests:
            raise AttestationRefused("google_certificate_mismatch")

    device = (payload.get("deviceIntegrity") or {}).get("deviceRecognitionVerdict") or []
    if "MEETS_DEVICE_INTEGRITY" not in device:
        raise AttestationRefused("google_device_integrity")


class _GoogleDecoder:
    """Appel à `decodeIntegrityToken`, avec le compte de service du projet
    Google Cloud relié à l'app dans la Play Console."""

    def __init__(self) -> None:
        self.lock = threading.Lock()
        self.path: str | None = None
        self.account: dict | None = None
        self.key: rsa.RSAPrivateKey | None = None
        self.access_token: str | None = None
        self.expires_at = 0.0

    def _load(self) -> None:
        path = _setting(GOOGLE_CREDENTIALS_ENV)
        if path and path == self.path and self.account is not None:
            return
        self.path, self.account, self.key, self.access_token = path or None, None, None, None
        if not path:
            raise AttestationUnavailable("google_credentials_missing")
        try:
            account = json.loads(Path(path).read_text(encoding="utf-8"))
            key = serialization.load_pem_private_key(account["private_key"].encode(), password=None)
        except (OSError, ValueError, KeyError, TypeError) as error:
            raise AttestationUnavailable("google_credentials_unreadable") from error
        if not isinstance(key, rsa.RSAPrivateKey) or not account.get("client_email"):
            raise AttestationUnavailable("google_credentials_incomplete")
        if account.get("token_uri", GOOGLE_TOKEN_URI) != GOOGLE_TOKEN_URI:
            raise AttestationUnavailable("google_token_uri")
        self.account, self.key = account, key

    def _access_token(self) -> str:
        with self.lock:
            self._load()
            if self.access_token and time.time() < self.expires_at - 300:
                return self.access_token
            account, key = self.account, self.key
        issued = int(time.time())
        assertion = _jwt(
            {"alg": "RS256", "typ": "JWT"},
            {"iss": account["client_email"], "scope": PLAY_INTEGRITY_SCOPE, "aud": GOOGLE_TOKEN_URI, "iat": issued, "exp": issued + 3600},
            lambda data: key.sign(data, padding.PKCS1v15(), hashes.SHA256()),
        )
        try:
            response = httpx.post(
                GOOGLE_TOKEN_URI,
                data={"grant_type": "urn:ietf:params:oauth:grant-type:jwt-bearer", "assertion": assertion},
                timeout=TIMEOUT,
            )
            answer = response.json()
        except (httpx.HTTPError, ValueError) as error:
            raise AttestationUnavailable(f"google_oauth:{type(error).__name__}") from error
        if response.status_code != 200 or not isinstance(answer, dict) or not isinstance(answer.get("access_token"), str):
            raise AttestationUnavailable(f"google_oauth_{response.status_code}")
        with self.lock:
            self.access_token = answer["access_token"]
            self.expires_at = time.time() + (answer["expires_in"] if isinstance(answer.get("expires_in"), int) else 3600)
        return answer["access_token"]

    def decode(self, package: str, token: str) -> dict:
        url = f"{PLAY_INTEGRITY_API}/v1/{package}:decodeIntegrityToken"
        try:
            response = httpx.post(
                url,
                json={"integrity_token": token},
                headers={"Authorization": f"Bearer {self._access_token()}"},
                timeout=TIMEOUT,
            )
        except httpx.HTTPError as error:
            raise AttestationUnavailable(f"google_decode:{type(error).__name__}") from error
        if response.status_code == 400:
            # Jeton illisible, d'un autre projet ou trafiqué.
            raise AttestationRefused("google_token_rejected")
        if response.status_code != 200:
            if response.status_code in (401, 403):
                with self.lock:
                    self.access_token = None
            raise AttestationUnavailable(f"google_decode_{response.status_code}")
        try:
            return response.json()
        except ValueError as error:
            raise AttestationUnavailable("google_decode_unreadable") from error


def _b64url(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode()


def _jwt(header: dict, claims: dict, sign) -> str:
    signing_input = f"{_b64url(json.dumps(header, separators=(',', ':')).encode())}.{_b64url(json.dumps(claims, separators=(',', ':')).encode())}"
    return f"{signing_input}.{_b64url(sign(signing_input.encode()))}"


GOOGLE_DECODER = _GoogleDecoder()
