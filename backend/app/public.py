"""API publique de l'application mobile Nexis (étape 1, PR 5).

Plan : app-mobile/plan-etape1-connexion-api-2026-11-07.md, sections 5 et 6.

Lancement : `uvicorn backend.app.public:app`, sur un port distinct de l'API
du bot. Cette application n'a **aucune** route `/api/bot` ni `/api/admin` :
elle n'accepte ni la clé partagée du bot (`X-API-Key`) ni les en-têtes
`X-Actor-*`. Une personne est reconnue par sa session (jeton d'accès) et, pour
les actions qui touchent à l'argent ou aux téléphones, par la signature de la
clé de son téléphone (`app_sessions.verify_signed_request`).

Règles communes :
- `X-App-Version` obligatoire (sauf `/config`) ; version trop ancienne : 426.
- Erreurs au format du bot : `{"detail": {"code": ...}}`.
- Aucun identifiant Telegram, aucun identifiant interne de canal dans les
  réponses (`_public`), numéro masqué.
"""

from __future__ import annotations

import hashlib
import ipaddress
import logging
import os
import re
from contextlib import asynccontextmanager
from datetime import datetime
from typing import Any, Literal
from urllib.parse import quote

from fastapi import APIRouter, Depends, FastAPI, Header, HTTPException, Request
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import JSONResponse, Response
from pydantic import BaseModel, Field, ValidationError
from sqlalchemy.exc import IntegrityError

from backend.app import (
    admins,
    app_auth,
    app_sessions,
    attestation,
    cloche,
    conditions,
    console,
    console_web,
    crud,
    destinations,
    entree_web,
    equipe,
    fichiers,
    idempotency,
    identite,
    interrupteurs,
    ledger,
    maintenance,
    mobile_money,
    models,
    organisations,
    photos_profil,
    profils,
    push,
    specialties,
)
from backend.app.app_auth import AuthError
from backend.app.database import SessionLocal
from backend.app.models import BotMission, Device, NexisAccount, Payout, PayoutDestination, PlaceType
import nexis_config
import nexis_logs
from messages import get_message

logger = logging.getLogger(__name__)

PREFIX = "/api/app/v1"
MIN_VERSION_ENV = "NEXIS_APP_MIN_VERSION"
BOT_USERNAME_ENV = "NEXIS_BOT_USERNAME"
CLIENT_IP_HEADER_ENV = "CLIENT_IP_HEADER"
DEFAULT_MIN_VERSION = "1.0.0"
# Plus grand identifiant d'une ligne (entier sur 32 bits).
MAX_ID = 2**31 - 1
_VERSION = re.compile(r"[0-9]{1,4}(\.[0-9]{1,4}){0,2}")
_MISSION_FIELDS = (
    "mission_id",
    "service",
    "specialty_code",
    "specialty_sheet",
    "mode",
    "place_type",
    "commune",
    "currency",
    "description",
    "urgent",
    "status",
    "payment_status",
    "commission_amount",
    "tola_fee",
    "aggregator_fee",
    "total_client",
    "net_provider",
    "dispute_reason",
)

@asynccontextmanager
async def _lifespan(_app: FastAPI):
    # Hors développement, une configuration incomplète empêche le démarrage.
    nexis_config.verifier("public")
    nexis_logs.configurer("public")
    yield


app = FastAPI(title="Nexis Hub application mobile", lifespan=_lifespan, **nexis_config.options_documentation())


@app.exception_handler(AuthError)
async def _auth_error(request: Request, error: AuthError) -> JSONResponse:
    return JSONResponse(status_code=error.http_status, content={"detail": {"code": error.code}})


# --- Version de l'application -------------------------------------------------


def _version_key(value: str) -> tuple[int, int, int]:
    parts = [int(part) for part in value.split(".")]
    return tuple((parts + [0, 0, 0])[:3])  # type: ignore[return-value]


def require_current_app(x_app_version: str | None = Header(default=None)) -> str:
    """Refuse les versions absentes, mal écrites ou trop anciennes."""
    if not x_app_version or not _VERSION.fullmatch(x_app_version) or len(x_app_version) > app_sessions.MAX_APP_VERSION:
        raise HTTPException(status_code=400, detail={"code": "app_version_required"})
    minimum = os.getenv(MIN_VERSION_ENV, "").strip() or DEFAULT_MIN_VERSION
    if _version_key(x_app_version) < _version_key(minimum):
        raise HTTPException(status_code=426, detail={"code": "app_update_required"})
    return x_app_version


# --- Helpers ------------------------------------------------------------------


def _bearer(authorization: str | None) -> str | None:
    if not authorization or not authorization.startswith("Bearer "):
        return None
    return authorization[len("Bearer "):].strip() or None


def _session(db, authorization: str | None) -> app_sessions.AppPrincipal:
    return app_sessions.authenticate(db, _bearer(authorization))


def _client_ip(request: Request) -> str:
    """Adresse de la personne, pour les limites de demandes de code.

    Derrière Cloudflare et le répartiteur de Google, l'adresse de la connexion
    est celle du répartiteur, la même pour tout le monde : 20 demandes par
    heure suffiraient à bloquer la connexion de tous. `CLIENT_IP_HEADER`
    (`CF-Connecting-IP` en ligne) nomme l'en-tête où le mandataire de
    confiance écrit l'adresse réelle. Il n'est lu que si ce réglage existe :
    sans mandataire devant le service, n'importe qui pourrait l'écrire. Un
    en-tête absent ou mal formé retombe sur l'adresse de la connexion."""
    header = os.getenv(CLIENT_IP_HEADER_ENV, "").strip()
    if header:
        value = (request.headers.get(header) or "").strip()
        try:
            return str(ipaddress.ip_address(value))
        except ValueError:
            pass
    return request.client.host if request.client else ""


def _ip_hash(request: Request) -> str:
    return hashlib.sha256(_client_ip(request).encode()).hexdigest()


def _iso(value: datetime | None) -> str | None:
    return value.isoformat() if value is not None else None


def _tokens_view(tokens: app_sessions.SessionTokens) -> dict[str, Any]:
    return {
        "access_token": tokens.access_token,
        "access_expires_at": _iso(tokens.access_expires_at),
        "refresh_token": tokens.refresh_token,
        "refresh_expires_at": _iso(tokens.refresh_expires_at),
        "device_id": tokens.device_id,
        "new_device": tokens.new_device,
    }


def _mask(phone: str | None) -> str | None:
    """`+243810000012` -> `+243•••••12`."""
    if not phone or len(phone) < 6:
        return None
    return f"{phone[:4]}•••••{phone[-2:]}"


def _is_internal(key: str) -> bool:
    lowered = key.lower()
    return "telegram" in lowered or "external_id" in lowered


def _public(value: Any) -> Any:
    """Retire de toute réponse les champs d'identité de canal."""
    if isinstance(value, dict):
        return {key: _public(item) for key, item in value.items() if not _is_internal(key)}
    if isinstance(value, list):
        return [_public(item) for item in value]
    return value


def _mission(mission: BotMission) -> dict[str, Any]:
    data = {field: getattr(mission, field) for field in _MISSION_FIELDS}
    data["dispute_deadline"] = _iso(mission.dispute_deadline)
    data["release_after"] = _iso(mission.release_after)
    return data


# --- Modèles ------------------------------------------------------------------


class ChallengePayload(BaseModel):
    # Absent quand le bot répond par un lien : il tient le numéro du canal.
    phone: str | None = Field(default=None, max_length=32)
    channel: str = Field(default="telegram", max_length=12)
    # « link » : seulement un canal de `/config`, `link_channels`. Absent
    # (versions d'avant le lien) : un code à taper.
    proof: Literal["code", "link"] = "code"
    public_key: str = Field(max_length=512)
    # Langue de l'app : celle du message déjà écrit dans WhatsApp, et du SMS.
    language: Literal["fr", "ln", "en"] = "fr"


class VerifyPayload(BaseModel):
    # Le code tapé, ou le jeton du lien touché dans la messagerie : l'un des deux.
    code: str | None = Field(default=None, max_length=12)
    link: str | None = Field(default=None, max_length=64)
    public_key: str = Field(max_length=512)
    signature: str = Field(max_length=256)
    platform: str = Field(max_length=10)
    label: str | None = Field(default=None, max_length=100)


class RefreshPayload(BaseModel):
    refresh_token: str = Field(max_length=256)
    signature: str = Field(max_length=256)


# --- Routes sans session -------------------------------------------------------

# --- Mode maintenance (backend/app/maintenance.py) ------------------------------

_MAINTENANCE_EXEMPT = "__nexis_maintenance_exempt__"


def maintenance_exempt(endpoint):
    """Route ouverte pendant la maintenance : la connexion seulement, pour
    qu'un admin puisse se reconnecter ou renouveler sa session. Tout le
    reste de l'app répond « en maintenance » aux autres."""
    setattr(endpoint, _MAINTENANCE_EXEMPT, True)
    return endpoint


def enforce_service_open(request: Request, authorization: str | None = Header(default=None)) -> None:
    """Service coupé : 503 `maintenance`, que l'app montre avec l'écran
    « Maintenance en cours ». Sauf la connexion et un admin de NexisHub
    (session valide, rôle relu en base), qui garde tous ses outils, dont la
    confirmation sur son téléphone de la réouverture préparée dans la
    console. La console elle-même n'est pas sur ce router."""
    if getattr(request.scope.get("endpoint"), _MAINTENANCE_EXEMPT, False):
        return
    with SessionLocal() as db:
        if maintenance.is_running(db):
            return
        try:
            principal = _session(db, authorization)
        except AuthError:
            principal = None
        if principal is not None and admins.is_admin_account(db, principal.account_id):
            return
    raise HTTPException(status_code=503, detail={"code": maintenance.MAINTENANCE_CODE})


open_router = APIRouter(prefix=PREFIX)
router = APIRouter(prefix=PREFIX, dependencies=[Depends(require_current_app), Depends(enforce_service_open)])


@open_router.get("/config")
def config() -> dict[str, Any]:
    """Sans version exigée : l'app affiche « mise à jour requise » grâce à ça,
    et « Maintenance en cours » dès l'ouverture quand le service est coupé."""
    with SessionLocal() as db:
        under_maintenance = not maintenance.is_running(db)
    return {
        "min_version": os.getenv(MIN_VERSION_ENV, "").strip() or DEFAULT_MIN_VERSION,
        "channels": list(app_auth.available_deliveries()),
        # Ceux où le bot répond par un lien : l'app n'y demande pas le numéro.
        "link_channels": list(app_auth.link_deliveries()),
        "maintenance": under_maintenance,
    }


@router.get("/catalog")
def catalog() -> dict[str, Any]:
    """Services et communes, dans l'ordre du serveur : la même liste que les
    bots (`GET /api/services`). Sans session : l'app la montre avant
    l'inscription."""
    with SessionLocal() as db:
        return {
            "services": [
                {
                    "key": service.key,
                    "names": {language: profils.service_label(service, language) for language in profils.LANGUAGES},
                    "category": service.category,
                    "module": service.module,
                    "requires_inspection": service.requires_inspection,
                    # Chaîne, jamais un nombre à virgule : c'est de l'argent.
                    "visit_fee_usd": str(service.visit_fee_usd),
                }
                for service in profils.active_services(db)
            ],
            "communes": profils.communes(db),
            # Spécialités publiées par service, avec leurs modes : une demande
            # d'un service qui en a nomme l'une d'elles (crud.checked_specialty).
            "specialties": specialties.active_catalogue(db),
            "place_types": [place.value for place in PlaceType],
            "provider_max_services": profils.MAX_PROVIDER_SERVICES,
            "provider_excluded_services": list(profils.PROVIDER_EXCLUDED_SERVICES),
            "client_excluded_services": list(profils.CLIENT_EXCLUDED_SERVICES),
        }


@router.post("/auth/challenges")
@maintenance_exempt
def create_challenge(payload: ChallengePayload, request: Request) -> dict[str, Any]:
    """Demande à entrer. Telegram et WhatsApp : la réponse donne le lien qui
    ouvre le bot, où la personne reçoit son lien de connexion (`proof: link`)
    ou son code. SMS : le code part au numéro tapé. La réponse est la même,
    que le numéro soit connu ou non."""
    if payload.channel not in app_auth.ALL_DELIVERIES:
        raise AuthError("invalid_delivery")
    _, thumbprint = app_sessions.load_public_key(payload.public_key)
    bot = os.getenv(BOT_USERNAME_ENV, "").strip().lstrip("@")
    if payload.channel == "telegram" and not bot:
        raise HTTPException(status_code=503, detail={"code": "auth_not_configured"})
    with SessionLocal() as db:
        created = app_auth.create_challenge(
            db,
            phone=payload.phone,
            delivery=payload.channel,
            device_key_thumbprint=thumbprint,
            proof=payload.proof,
            ip_hash=_ip_hash(request),
        )
        if created.delivery == "sms":
            app_auth.send_sms(db, created, payload.language)
    body: dict[str, Any] = {
        "public_id": created.public_id,
        "channel": created.delivery,
        "proof": created.proof,
        "expires_at": _iso(created.expires_at),
    }
    if created.start_token is None:
        return body
    start = app_auth.telegram_start_payload(created.start_token)
    if created.delivery == "telegram":
        body["telegram_link"] = f"https://t.me/{bot}?start={start}"
    else:
        # Message déjà écrit dans WhatsApp : la personne n'a qu'à l'envoyer.
        prefill = get_message("wa_app_login_prefill", payload.language, start=start)
        body["whatsapp_link"] = f"https://wa.me/{app_auth.whatsapp_number()}?text={quote(prefill)}"
    return body


@router.post("/auth/challenges/{public_id}/verify")
@maintenance_exempt
def verify_challenge(
    public_id: str, payload: VerifyPayload, app_version: str = Depends(require_current_app)
) -> dict[str, Any]:
    """Code ou lien juste + signature du téléphone : session et téléphone
    créés. `phone` : le numéro prouvé, rendu une seule fois à ce téléphone,
    pour le profil d'une personne entrée par un lien."""
    if (payload.code is None) == (payload.link is None):
        raise HTTPException(status_code=422, detail={"code": "invalid_request"})
    with SessionLocal() as db:
        tokens = app_sessions.sign_in(
            db,
            challenge_public_id=public_id,
            code=payload.code,
            link_token=payload.link,
            public_key=payload.public_key,
            signature=payload.signature,
            platform=payload.platform,
            app_version=app_version,
            label=payload.label,
        )
    # Nouveau téléphone sur un compte existant : l'alerte est dans la boîte
    # d'envoi (table `notifications`), envoyée juste après la réponse.
    return {**_tokens_view(tokens), "phone": tokens.phone}


@router.post("/auth/refresh")
@maintenance_exempt
def refresh(payload: RefreshPayload) -> dict[str, Any]:
    with SessionLocal() as db:
        tokens = app_sessions.refresh(db, refresh_token=payload.refresh_token, signature=payload.signature)
    return _tokens_view(tokens)


# --- Routes avec session -------------------------------------------------------


@router.post("/auth/logout")
@maintenance_exempt
def logout(authorization: str | None = Header(default=None)) -> dict[str, Any]:
    with SessionLocal() as db:
        app_sessions.sign_out(db, _session(db, authorization))
    return {"status": "ok"}


@router.get("/me")
def me(authorization: str | None = Header(default=None)) -> dict[str, Any]:
    with SessionLocal() as db:
        principal = _session(db, authorization)
        return _me_view(db, principal.account_id)


def _me_view(db, account_id: int) -> dict[str, Any]:
    """Le compte de la session. `profile` vaut `null` tant que la personne ne
    s'est pas inscrite comme client : l'app ouvre alors l'inscription."""
    account = db.get(NexisAccount, account_id)
    verified = account is not None and account.phone_verified_at is not None
    profile = profils.client_profile(db, account_id)
    return {
        "language": account.language if account is not None else "fr",
        "phone_masked": _mask(account.phone_e164) if verified else None,
        "roles": sorted(account.roles or []) if account is not None else [],
        # Admin actif (table admin_roles) : l'app montre l'espace équipe.
        # Chaque route admin relit ce rôle elle-même.
        "admin": admins.is_admin_account(db, account_id),
        "profile": None
        if profile is None
        else {
            "first_name": profile.first_name,
            "last_name": profile.last_name,
            "commune": profile.commune,
            "pseudo": profile.pseudo,
            "needs": profils.known_needs(db, profile),
        },
        # Photo de profil (backend/app/photos_profil.py) : son état, jamais le
        # fichier, qui se lit par GET /me/profile-photo.
        "profile_photo": photos_profil.owner_view(db, account_id),
    }


class ProfilePayload(BaseModel):
    first_name: str = Field(max_length=200)
    last_name: str = Field(max_length=200)
    commune: str = Field(max_length=64)
    # Pseudo et services souvent utiles, facultatifs. Absents : inchangés ;
    # vides : effacés.
    pseudo: str | None = Field(default=None, max_length=200)
    needs: list[str] | None = Field(default=None, max_length=profils.MAX_NEEDS)
    # La case cochée à l'inscription : les versions montrées à la personne.
    # Absente pour une simple modification, si rien n'est à recocher.
    terms: list[TermsDocument] | None = Field(default=None, min_length=1, max_length=2)


@router.put("/me/profile")
def save_my_profile(payload: ProfilePayload, authorization: str | None = Header(default=None)) -> dict[str, Any]:
    """Inscription du client (prénom, nom, commune et CGU cochées) ou mise à
    jour de son profil. Tout est écrit dans une seule transaction : pas de
    profil sans case cochée. Rejouer la même demande rend la même réponse."""
    with SessionLocal() as db:
        principal = _session(db, authorization)
        try:
            profils.save_app_client_profile(
                db,
                principal.account_id,
                first_name=payload.first_name,
                last_name=payload.last_name,
                commune=payload.commune,
                pseudo=payload.pseudo,
                needs=payload.needs,
            )
            conditions.accept_for_signup(
                db,
                principal.account_id,
                conditions.CLIENT,
                None
                if payload.terms is None
                else {"surface": "app", "documents": [document.model_dump() for document in payload.terms]},
                channel="app",
                language=profils.language_of(db, principal.account_id),
            )
            db.commit()
        except profils.ProfileRefused as refusal:
            db.rollback()
            raise HTTPException(status_code=refusal.http_status, detail={"code": refusal.code}) from refusal
        except conditions.ConditionsError as error:
            db.rollback()
            raise _terms_error(error) from error
        return _me_view(db, principal.account_id)


@router.get("/me/devices")
def my_devices(authorization: str | None = Header(default=None)) -> dict[str, Any]:
    with SessionLocal() as db:
        principal = _session(db, authorization)
        devices = app_sessions.list_devices(db, principal.account_id)
        now = datetime.utcnow()
        return {
            "devices": [
                {
                    "id": device.id,
                    "platform": device.platform,
                    "label": device.label,
                    # « verified » seulement tant que la vérification vaut
                    # (30 jours) : passé ce délai, l'app la refait.
                    "attestation": "verified" if attestation.is_attested(device, now) else "unverified",
                    "attestation_expires_at": _iso(attestation.attestation_expires_at(device)),
                    "created_at": _iso(device.created_at),
                    "last_seen_at": _iso(device.last_seen_at),
                    "money_unlocked_at": _iso(device.money_unlocked_at),
                    "revoked_at": _iso(device.revoked_at),
                    "current": device.id == principal.device_id,
                }
                for device in devices
            ]
        }


@router.delete("/me/devices/{device_id}")
def revoke_device(
    device_id: int,
    request: Request,
    authorization: str | None = Header(default=None),
    x_request_timestamp: str | None = Header(default=None),
    x_request_nonce: str | None = Header(default=None),
    x_request_signature: str | None = Header(default=None),
) -> dict[str, Any]:
    """Couper un de ses téléphones : demande signée. Cette route n'a pas de
    corps : la signature porte donc l'empreinte du corps vide."""
    with SessionLocal() as db:
        principal = app_sessions.verify_signed_request(
            db,
            access_token=_bearer(authorization),
            method=request.method,
            path=request.url.path,
            body=b"",
            timestamp=x_request_timestamp,
            nonce=x_request_nonce,
            signature=x_request_signature,
        )
        app_sessions.revoke_own_device(db, principal, device_id)
    return {"status": "ok", "revoked": True}


# --- Vérification du téléphone par Apple ou Google (backend/app/attestation.py) ---
# Deux demandes signées : un défi, puis la réponse d'Apple ou de Google sur ce
# défi. Sans elles, aucune action d'argent sortante depuis ce téléphone.

ATTESTATION_BODY_LIMIT = 24 * 1024


class AppleEvidence(BaseModel):
    key_id: str = Field(min_length=1, max_length=128)
    attestation: str = Field(min_length=1, max_length=attestation.MAX_EVIDENCE_BYTES * 2)


class GoogleEvidence(BaseModel):
    token: str = Field(min_length=1, max_length=attestation.MAX_EVIDENCE_BYTES)


class AttestationPayload(BaseModel):
    challenge: str = Field(min_length=1, max_length=128)
    apple: AppleEvidence | None = None
    google: GoogleEvidence | None = None


@router.post("/me/device/attestation/challenge")
def device_attestation_challenge(
    request: Request,
    authorization: str | None = Header(default=None),
    x_request_timestamp: str | None = Header(default=None),
    x_request_nonce: str | None = Header(default=None),
    x_request_signature: str | None = Header(default=None),
) -> dict[str, Any]:
    """Un défi pour la vérification de ce téléphone (5 minutes, une fois)."""
    with SessionLocal() as db:
        principal = _signed(request, db, authorization, x_request_timestamp, x_request_nonce, x_request_signature)
        challenge = attestation.new_challenge(db, principal.device_id)
        return {
            "challenge": challenge.value,
            "expires_at": _iso(challenge.expires_at),
            "platform": challenge.platform,
            "client_data_prefix": attestation.CLIENT_DATA_CONTEXT,
        }


@router.post("/me/device/attestation")
async def device_attestation(
    request: Request,
    authorization: str | None = Header(default=None),
    x_request_timestamp: str | None = Header(default=None),
    x_request_nonce: str | None = Header(default=None),
    x_request_signature: str | None = Header(default=None),
) -> dict[str, Any]:
    """La réponse d'Apple (App Attest) ou de Google (Play Integrity) sur le
    défi. Réussie : le téléphone est vérifié pour 30 jours."""
    body = await _small_body(request, ATTESTATION_BODY_LIMIT)
    try:
        payload = AttestationPayload.model_validate_json(body or b"{}")
    except ValidationError as error:
        raise HTTPException(status_code=422, detail={"code": "invalid_request"}) from error

    def verify() -> dict[str, Any]:
        with SessionLocal() as db:
            principal = app_sessions.verify_signed_request(
                db,
                access_token=_bearer(authorization),
                method=request.method,
                path=request.url.path,
                body=body,
                timestamp=x_request_timestamp,
                nonce=x_request_nonce,
                signature=x_request_signature,
            )
            device = attestation.attest(
                db,
                principal.device_id,
                challenge=payload.challenge,
                apple_key_id=payload.apple.key_id if payload.apple else None,
                apple_attestation=payload.apple.attestation if payload.apple else None,
                google_token=payload.google.token if payload.google else None,
            )
            return {
                "attestation": device.attestation,
                "attested_at": _iso(device.attested_at),
                "attestation_expires_at": _iso(attestation.attestation_expires_at(device)),
            }

    return await run_in_threadpool(verify)


# --- Cloche (backend/app/cloche.py) ---------------------------------------------
# Les notifications de la personne, rédigées dans la langue de son compte.
# Demandes signées par la clé du téléphone : seul un appareil actif du compte
# lit ou marque ses notifications. Sans corps : la signature porte
# l'empreinte du corps vide, et le chemin signé contient la requête
# (`?limit=...&before=...`).


def _signed(request: Request, db, authorization, timestamp, nonce, signature) -> app_sessions.AppPrincipal:
    path = request.url.path + (f"?{request.url.query}" if request.url.query else "")
    return app_sessions.verify_signed_request(
        db,
        access_token=_bearer(authorization),
        method=request.method,
        path=path,
        body=b"",
        timestamp=timestamp,
        nonce=nonce,
        signature=signature,
    )


@router.get("/me/notifications")
def my_notifications(
    request: Request,
    limit: int = cloche.DEFAULT_PAGE,
    before: int | None = None,
    authorization: str | None = Header(default=None),
    x_request_timestamp: str | None = Header(default=None),
    x_request_nonce: str | None = Header(default=None),
    x_request_signature: str | None = Header(default=None),
) -> dict[str, Any]:
    """Les plus récentes d'abord. Page suivante : `before` = `next_before`.
    Jamais d'alerte de l'équipe, jamais un montant ni un numéro."""
    if before is not None and not 1 <= before <= MAX_ID:
        raise HTTPException(status_code=400, detail={"code": "invalid_cursor"})
    with SessionLocal() as db:
        principal = _signed(request, db, authorization, x_request_timestamp, x_request_nonce, x_request_signature)
        return cloche.listing(db, principal.account_id, limit=limit, before=before)


@router.post("/me/notifications/{notification_id}/read")
def read_my_notification(
    notification_id: int,
    request: Request,
    authorization: str | None = Header(default=None),
    x_request_timestamp: str | None = Header(default=None),
    x_request_nonce: str | None = Header(default=None),
    x_request_signature: str | None = Header(default=None),
) -> dict[str, Any]:
    """Marquer comme lue : sans effet si elle l'est déjà. La notification
    d'une autre personne n'existe pas (même réponse qu'un numéro inconnu)."""
    with SessionLocal() as db:
        principal = _signed(request, db, authorization, x_request_timestamp, x_request_nonce, x_request_signature)
        notification = cloche.mark_read(db, principal.account_id, notification_id, datetime.utcnow())
        if notification is None:
            raise HTTPException(status_code=404, detail={"code": "notification_not_found"})
        db.commit()
        return {"notification": cloche.view(db, notification, cloche.language_of(db, principal.account_id))}


# --- Jeton de push du téléphone (backend/app/push.py) ----------------------------
# L'app envoie le jeton que lui donne Android (FCM) ou iOS (APNs), après
# l'autorisation de la personne et chaque fois que le système le change.
# Demandes signées : seul le téléphone lui-même pose ou retire son jeton.


class PushTokenPayload(BaseModel):
    service: Literal["fcm", "apns"]
    environment: Literal["test", "production"]
    token: str = Field(min_length=1, max_length=push.MAX_TOKEN)


PUSH_TOKEN_BODY_LIMIT = 2048


async def _small_body(request: Request, limit: int) -> bytes:
    """Corps d'une petite demande, lu avant la vérification de la signature
    (qui porte sur lui) : jamais plus de `limit` + 1 octets gardés."""
    declared = request.headers.get("content-length")
    if declared is not None and declared.isdigit() and int(declared) > limit:
        raise HTTPException(status_code=413, detail={"code": "request_too_large"})
    chunks, size = [], 0
    async for chunk in request.stream():
        size += len(chunk)
        if size > limit:
            raise HTTPException(status_code=413, detail={"code": "request_too_large"})
        chunks.append(chunk)
    return b"".join(chunks)


@router.put("/me/push-token")
async def save_my_push_token(
    request: Request,
    authorization: str | None = Header(default=None),
    x_request_timestamp: str | None = Header(default=None),
    x_request_nonce: str | None = Header(default=None),
    x_request_signature: str | None = Header(default=None),
) -> dict[str, Any]:
    """Pose ou remplace le jeton de ce téléphone. Corps lu tel quel : la
    signature porte sur ces octets exacts. Le même jeton renvoyé ne change
    rien."""
    body = await _small_body(request, PUSH_TOKEN_BODY_LIMIT)
    try:
        payload = PushTokenPayload.model_validate_json(body or b"{}")
    except ValidationError as error:
        raise HTTPException(status_code=422, detail={"code": "invalid_request"}) from error

    def save() -> dict[str, Any]:
        with SessionLocal() as db:
            principal = app_sessions.verify_signed_request(
                db,
                access_token=_bearer(authorization),
                method=request.method,
                path=request.url.path,
                body=body,
                timestamp=x_request_timestamp,
                nonce=x_request_nonce,
                signature=x_request_signature,
            )
            device = db.query(Device).filter(Device.id == principal.device_id).with_for_update().one()
            try:
                push.save_token(
                    db, device, session_id=principal.session_id, service=payload.service, environment=payload.environment, token=payload.token,
                    now=datetime.utcnow(),
                )
                db.commit()
            except push.PushRefused as refusal:
                db.rollback()
                raise HTTPException(status_code=refusal.http_status, detail={"code": refusal.code}) from refusal
            except IntegrityError as error:
                # Le même jeton posé au même instant par un autre téléphone :
                # l'app réessaie.
                db.rollback()
                raise HTTPException(status_code=409, detail={"code": "push_token_conflict"}) from error
            return {"status": "ok", "service": payload.service, "environment": payload.environment}

    return await run_in_threadpool(save)


@router.delete("/me/push-token")
def forget_my_push_token(
    request: Request,
    authorization: str | None = Header(default=None),
    x_request_timestamp: str | None = Header(default=None),
    x_request_nonce: str | None = Header(default=None),
    x_request_signature: str | None = Header(default=None),
) -> dict[str, Any]:
    """Retire le jeton de ce téléphone (la personne coupe les notifications
    dans l'app). Sans corps : la signature porte l'empreinte du corps vide."""
    with SessionLocal() as db:
        principal = _signed(request, db, authorization, x_request_timestamp, x_request_nonce, x_request_signature)
        removed = push.forget_token(db, principal.device_id)
        db.commit()
    return {"status": "ok", "removed": removed}


@router.get("/me/wallet")
def my_wallet(authorization: str | None = Header(default=None)) -> dict[str, Any]:
    """Mêmes chiffres que `/api/me/wallet` du bot, pour le compte de la session."""
    with SessionLocal() as db:
        principal = _session(db, authorization)
        balances = ledger.wallet_balances(db, principal.account_id)
    return {
        "wallet_balance_usd": float(balances["USD"]),
        "wallet_balance_cdf": float(balances["CDF"]),
    }


# --- Numéros de retrait (backend/app/destinations.py) ----------------------------
# Ajouter ou retirer un numéro de retrait est une action de sécurité : elle se
# fait ici seulement, jamais dans un bot. Demande signée par la clé du
# téléphone (que l'app ne libère qu'après son code, Face ID ou empreinte), et
# téléphone autorisé à faire sortir de l'argent (`verify_money_request` :
# vérifié par Google ou Apple, délai de 72 h d'un nouvel appareil écoulé).


class DestinationPayload(BaseModel):
    operator: str = Field(max_length=20)
    phone: str = Field(max_length=32)


def _destination(destination: PayoutDestination) -> dict[str, Any]:
    return {
        "id": destination.id,
        "kind": destination.kind,
        "operator": destination.operator,
        "phone": destination.phone,
        "usable_after": _iso(destination.usable_after),
    }


def _signed_destination_change(request: Request, body: bytes, headers: dict, change) -> dict[str, Any]:
    """Vérifie la demande signée puis fait le changement, dans une session."""
    with SessionLocal() as db:
        principal = app_sessions.verify_money_request(
            db,
            access_token=_bearer(headers["authorization"]),
            method=request.method,
            path=request.url.path,
            body=body,
            timestamp=headers["timestamp"],
            nonce=headers["nonce"],
            signature=headers["signature"],
        )
        try:
            return change(db, principal.account_id)
        except ledger.MoneyError as error:
            db.rollback()
            raise HTTPException(status_code=error.http_status, detail={"code": error.code}) from error


def _signature_headers(authorization, timestamp, nonce, signature) -> dict:
    return {"authorization": authorization, "timestamp": timestamp, "nonce": nonce, "signature": signature}


@router.get("/me/payout-destinations")
def my_payout_destinations(authorization: str | None = Header(default=None)) -> dict[str, Any]:
    with SessionLocal() as db:
        principal = _session(db, authorization)
        found = destinations.active_destinations(db, principal.account_id)
        return {
            "destinations": [_destination(destination) for destination in found],
            "max": destinations.MAX_ACTIVE_DESTINATIONS,
        }


@router.post("/me/payout-destinations")
async def add_my_payout_destination(
    request: Request,
    authorization: str | None = Header(default=None),
    x_request_timestamp: str | None = Header(default=None),
    x_request_nonce: str | None = Header(default=None),
    x_request_signature: str | None = Header(default=None),
) -> dict[str, Any]:
    """Corps lu tel quel : la signature porte sur ces octets exacts."""
    body = await request.body()
    try:
        payload = DestinationPayload.model_validate_json(body or b"{}")
    except ValidationError as error:
        raise HTTPException(status_code=422, detail={"code": "invalid_request"}) from error
    headers = _signature_headers(authorization, x_request_timestamp, x_request_nonce, x_request_signature)

    def add(db, account_id):
        destination = destinations.add_destination(
            db, account_id=account_id, operator=payload.operator, phone=payload.phone
        )
        return {"destination": _destination(destination)}

    return await run_in_threadpool(_signed_destination_change, request, body, headers, add)


@router.post("/me/payout-destinations/{destination_id}/remove")
def remove_my_payout_destination(
    destination_id: int,
    request: Request,
    authorization: str | None = Header(default=None),
    x_request_timestamp: str | None = Header(default=None),
    x_request_nonce: str | None = Header(default=None),
    x_request_signature: str | None = Header(default=None),
) -> dict[str, Any]:
    """Sans corps : la signature porte l'empreinte du corps vide."""
    headers = _signature_headers(authorization, x_request_timestamp, x_request_nonce, x_request_signature)

    def remove(db, account_id):
        destinations.remove_destination(db, account_id=account_id, destination_id=destination_id)
        return {"status": "ok", "removed": destination_id}

    return _signed_destination_change(request, b"", headers, remove)


# --- Vérification d'identité (backend/app/identite.py) ---------------------------
# Dans l'app seulement, depuis un téléphone vérifié par Apple ou Google
# (décisions de Ben du 25/12/2026). Chaque envoi est une demande signée par la
# clé du téléphone : l'usage est dans le chemin, qui est signé.

IDENTITY_UPLOAD_USAGES = {"recto": "identity_recto", "verso": "identity_verso", "video": "identity_video"}


async def _bounded_body(request: Request, limit: int) -> bytes:
    """Corps de la requête, sans jamais garder plus de `limit` octets."""
    declared = request.headers.get("content-length")
    if declared is not None and declared.isdigit() and int(declared) > limit:
        raise HTTPException(status_code=413, detail={"code": "file_too_large"})
    chunks, size = [], 0
    async for chunk in request.stream():
        size += len(chunk)
        if size > limit:
            raise HTTPException(status_code=413, detail={"code": "file_too_large"})
        chunks.append(chunk)
    return b"".join(chunks)


def _identity_refusal(error: identite.IdentityRefused) -> HTTPException:
    return HTTPException(status_code=error.http_status, detail={"code": error.code})


def _require_identity_terms(db, account_id: int) -> None:
    """Les conditions en vigueur du profil de la personne (prestataire s'il
    existe, sinon client) sont acceptées."""
    role = conditions.PROVIDER if profils.provider_profile(db, account_id) is not None else conditions.CLIENT
    try:
        conditions.require(db, account_id, role)
    except conditions.ConditionsError as error:
        raise _terms_error(error) from error


def _signed_identity_principal(db, request: Request, body: bytes, headers: dict) -> app_sessions.AppPrincipal:
    principal = app_sessions.verify_signed_request(
        db,
        access_token=_bearer(headers["authorization"]),
        method=request.method,
        path=request.url.path,
        body=body,
        timestamp=headers["timestamp"],
        nonce=headers["nonce"],
        signature=headers["signature"],
    )
    try:
        identite.require_attested_device(db, principal.device_id, datetime.utcnow())
    except identite.IdentityRefused as error:
        raise _identity_refusal(error) from error
    _require_identity_terms(db, principal.account_id)
    return principal


@router.get("/me/identity")
def my_identity(authorization: str | None = Header(default=None)) -> dict[str, Any]:
    """État de la vérification d'identité de la personne."""
    with SessionLocal() as db:
        principal = _session(db, authorization)
        return identite.status_for_person(db, principal.account_id)


@router.post("/me/identity-files/{usage}")
async def upload_identity_file(
    usage: str,
    request: Request,
    authorization: str | None = Header(default=None),
    x_request_timestamp: str | None = Header(default=None),
    x_request_nonce: str | None = Header(default=None),
    x_request_signature: str | None = Header(default=None),
) -> dict[str, Any]:
    """Un fichier du dossier (`recto`, `verso` : JPEG ; `video` : MP4 sans
    son), envoyé tel quel dans le corps. Renvoie son identifiant, à mettre
    ensuite dans le dossier. Le fichier n'est encore rattaché à rien."""
    purpose = IDENTITY_UPLOAD_USAGES.get(usage)
    if purpose is None:
        raise HTTPException(status_code=404, detail={"code": "invalid_usage"})
    limit = identite.MAX_VIDEO_BYTES if usage == "video" else identite.MAX_IMAGE_BYTES
    body = await _bounded_body(request, limit)
    headers = _signature_headers(authorization, x_request_timestamp, x_request_nonce, x_request_signature)

    def store() -> dict[str, Any]:
        with SessionLocal() as db:
            principal = _signed_identity_principal(db, request, body, headers)
            try:
                stored = identite.store_file(db, principal.account_id, purpose, body)
                db.commit()
            except identite.IdentityRefused as error:
                db.rollback()
                raise _identity_refusal(error) from error
            except fichiers.StorageNotConfigured as error:
                db.rollback()
                logger.error("Coffre des pièces d'identité non configuré : %s", error)
                raise HTTPException(status_code=503, detail={"code": "file_storage_unavailable"}) from error
            return {"file": {"id": stored.id, "usage": usage, "size_bytes": stored.size_bytes}}

    return await run_in_threadpool(store)


class IdentitySubmissionPayload(BaseModel):
    document_type: Literal["voter_card", "driving_licence", "passport"]
    recto_file_id: str = Field(min_length=32, max_length=32)
    verso_file_id: str | None = Field(default=None, min_length=32, max_length=32)
    video_file_id: str = Field(min_length=32, max_length=32)
    head_turns: list[Literal["left", "right"]] = Field(min_length=2, max_length=2)


@router.post("/me/identity-submissions")
async def submit_identity(
    request: Request,
    authorization: str | None = Header(default=None),
    x_app_version: str | None = Header(default=None),
    x_request_timestamp: str | None = Header(default=None),
    x_request_nonce: str | None = Header(default=None),
    x_request_signature: str | None = Header(default=None),
    idempotency_key: str | None = Header(default=None, alias=idempotency.HEADER),
) -> dict[str, Any]:
    """Dépose le dossier avec les identifiants des fichiers envoyés. Clé
    d'idempotence obligatoire : un double appui ou un nouvel essai après une
    coupure ne crée jamais deux dossiers (même réponse rejouée). Un dossier
    encore en attente est remplacé par celui-ci."""
    body = await request.body()
    try:
        payload = IdentitySubmissionPayload.model_validate_json(body or b"{}")
    except ValidationError as error:
        raise HTTPException(status_code=422, detail={"code": "invalid_request"}) from error
    try:
        key = idempotency.check_key(idempotency_key, required=True)
    except idempotency.IdempotencyError as error:
        raise HTTPException(status_code=error.http_status, detail={"code": error.code}) from error
    headers = _signature_headers(authorization, x_request_timestamp, x_request_nonce, x_request_signature)

    def deposit() -> dict[str, Any]:
        with SessionLocal() as db:
            principal = _signed_identity_principal(db, request, body, headers)
            request_fingerprint = idempotency.fingerprint(
                route=f"{request.method} {request.scope['route'].path}",
                channel=ledger.APP,
                actor_id=principal.identity_id,
                path_params={},
                body=payload.model_dump(mode="json"),
            )

            def action() -> dict:
                submission = identite.submit(
                    db,
                    account_id=principal.account_id,
                    device_id=principal.device_id,
                    app_version=x_app_version or "",
                    document_type=payload.document_type,
                    recto_file_id=payload.recto_file_id,
                    verso_file_id=payload.verso_file_id,
                    video_file_id=payload.video_file_id,
                    head_turns=list(payload.head_turns),
                )
                return {"submission": {"id": submission.id, "status": submission.status}}

            try:
                outcome = idempotency.run(
                    db, channel=ledger.APP, key=key, request_fingerprint=request_fingerprint, action=action
                )
            except idempotency.IdempotencyError as error:
                db.rollback()
                raise HTTPException(status_code=error.http_status, detail={"code": error.code}) from error
            except identite.IdentityRefused as error:
                db.rollback()
                raise _identity_refusal(error) from error
            return outcome.body

    return await run_in_threadpool(deposit)


# --- Photo de profil (backend/app/photos_profil.py) ----------------------------------


def _photo_refusal(error: photos_profil.PhotoRefused) -> HTTPException:
    return HTTPException(status_code=error.http_status, detail={"code": error.code})


def _signed_principal(db, request: Request, body: bytes, headers: dict) -> app_sessions.AppPrincipal:
    return app_sessions.verify_signed_request(
        db,
        access_token=_bearer(headers["authorization"]),
        method=request.method,
        path=request.url.path,
        body=body,
        timestamp=headers["timestamp"],
        nonce=headers["nonce"],
        signature=headers["signature"],
    )


def _photo_response(data: bytes) -> Response:
    # Photo d'une personne : jamais gardée par un cache partagé.
    return Response(content=data, media_type="image/jpeg", headers={"Cache-Control": "private, no-store"})


@router.put("/me/profile-photo")
async def upload_my_profile_photo(
    request: Request,
    authorization: str | None = Header(default=None),
    x_request_timestamp: str | None = Header(default=None),
    x_request_nonce: str | None = Header(default=None),
    x_request_signature: str | None = Header(default=None),
) -> dict[str, Any]:
    """Nouvelle photo de profil (JPEG dans le corps, demande signée : une
    demande rejouée est refusée). Elle remplace la précédente ; pour un
    prestataire, elle attend la revue d'un vérificateur."""
    body = await _bounded_body(request, photos_profil.MAX_BYTES)
    headers = _signature_headers(authorization, x_request_timestamp, x_request_nonce, x_request_signature)

    def store() -> dict[str, Any]:
        with SessionLocal() as db:
            principal = _signed_principal(db, request, body, headers)
            try:
                photos_profil.upload(db, principal.account_id, body)
                db.commit()
            except photos_profil.PhotoRefused as error:
                db.rollback()
                raise _photo_refusal(error) from error
            except fichiers.StorageNotConfigured as error:
                db.rollback()
                logger.error("Coffre des photos non configuré : %s", error)
                raise HTTPException(status_code=503, detail={"code": "file_storage_unavailable"}) from error
            return {"profile_photo": photos_profil.owner_view(db, principal.account_id)}

    return await run_in_threadpool(store)


@router.delete("/me/profile-photo")
async def remove_my_profile_photo(
    request: Request,
    authorization: str | None = Header(default=None),
    x_request_timestamp: str | None = Header(default=None),
    x_request_nonce: str | None = Header(default=None),
    x_request_signature: str | None = Header(default=None),
) -> dict[str, Any]:
    """Retire la photo (demande signée). Un prestataire la remplace
    seulement (`provider_photo_required`). Sans photo, rien ne change."""
    body = await _bounded_body(request, 1024)
    headers = _signature_headers(authorization, x_request_timestamp, x_request_nonce, x_request_signature)
    with SessionLocal() as db:
        principal = _signed_principal(db, request, body, headers)
        try:
            photos_profil.remove(db, principal.account_id)
            db.commit()
        except photos_profil.PhotoRefused as error:
            db.rollback()
            raise _photo_refusal(error) from error
        return {"profile_photo": photos_profil.owner_view(db, principal.account_id)}


@router.get("/me/profile-photo")
def my_profile_photo(authorization: str | None = Header(default=None)) -> Response:
    """La photo de la personne, telle qu'elle la voit (la plus récente)."""
    with SessionLocal() as db:
        principal = _session(db, authorization)
        photo = photos_profil.own(db, principal.account_id)
        if photo is None:
            raise HTTPException(status_code=404, detail={"code": "photo_not_found"})
        try:
            return _photo_response(photos_profil.content(db, photo))
        except photos_profil.PhotoRefused as error:
            raise _photo_refusal(error) from error


@router.get("/missions/{mission_id}/provider-photo")
def mission_provider_photo(mission_id: int, authorization: str | None = Header(default=None)) -> Response:
    """Pour le client de la mission : la photo du prestataire acceptée par un
    vérificateur (comparée à sa pièce), pour le reconnaître à l'arrivée. Pour
    quelqu'un d'autre, la mission n'existe pas."""
    with SessionLocal() as db:
        principal = _session(db, authorization)
        mission = db.get(BotMission, mission_id)
        if mission is None or mission.client_account_id != principal.account_id:
            raise HTTPException(status_code=404, detail={"code": "mission_not_found"})
        photo = photos_profil.verified(db, mission.provider_account_id)
        if photo is None:
            raise HTTPException(status_code=404, detail={"code": "photo_not_found"})
        try:
            return _photo_response(photos_profil.content(db, photo))
        except photos_profil.PhotoRefused as error:
            raise _photo_refusal(error) from error


@router.get("/me/missions")
def my_missions(
    role: str = "client", limit: int = 20, authorization: str | None = Header(default=None)
) -> dict[str, Any]:
    if role not in ("client", "provider"):
        raise HTTPException(status_code=400, detail={"code": "invalid_role"})
    limit = max(1, min(limit, 50))
    with SessionLocal() as db:
        principal = _session(db, authorization)
        listing = crud.client_missions if role == "client" else crud.provider_missions
        missions = [_mission(mission) for mission in listing(db, principal.account_id, limit)]
    return {"missions": missions}


class DestinationPoint(BaseModel):
    latitude: float
    longitude: float
    landmark: str = Field(max_length=crud.MAX_LANDMARK_LENGTH * 2)


class MissionRequestPayload(BaseModel):
    """Demande du client depuis l'app. Mêmes règles que les bots
    (crud.add_mission) : spécialité publiée et mode qu'elle propose, lieu et
    type de lieu sur place, ni l'un ni l'autre à distance. `creation_key` :
    choisie par l'app, la même à chaque nouvel essai de la même demande."""

    creation_key: str = Field(min_length=1, max_length=64)
    service: str = Field(min_length=1, max_length=64)
    commune: str = Field(min_length=1, max_length=64)
    description: str = Field(default="", max_length=4000)
    urgent: bool = False
    specialty_code: str | None = Field(default=None, min_length=1, max_length=64)
    mode: Literal["sur_place", "a_distance"] | None = None
    place_type: PlaceType | None = None
    destination: DestinationPoint | None = None
    # Version de la fiche « i » de la spécialité que la personne a vue.
    sheet_version: str | None = Field(default=None, min_length=1, max_length=30)


def _require_client(db, account_id: int) -> None:
    """Une demande vient d'un client inscrit qui a coché les conditions en
    vigueur, comme dans les bots."""
    if profils.client_profile(db, account_id) is None:
        raise HTTPException(status_code=403, detail={"code": "client_profile_required"})
    try:
        conditions.require(db, account_id, conditions.CLIENT)
    except conditions.ConditionsError as error:
        raise _terms_error(error) from error


@router.post("/missions")
def create_mission(payload: MissionRequestPayload, authorization: str | None = Header(default=None)) -> dict[str, Any]:
    """Crée la demande et prévient les prestataires qui y correspondent, dans
    une seule transaction. Rejouer la même `creation_key` avec la même
    demande rend la même mission (`created: false`) ; avec une autre demande :
    `creation_key_reused`."""
    destination = payload.destination
    with SessionLocal() as db:
        principal = _session(db, authorization)
        _require_client(db, principal.account_id)
        try:
            mission, created = crud.add_mission(
                db,
                channel=ledger.APP,
                client_external_id=principal.identity_id,
                creation_key=payload.creation_key,
                service=payload.service,
                commune=payload.commune,
                description=payload.description,
                urgent=payload.urgent,
                destination_latitude=destination.latitude if destination is not None else None,
                destination_longitude=destination.longitude if destination is not None else None,
                destination_landmark=destination.landmark if destination is not None else None,
                place_type=payload.place_type.value if payload.place_type is not None else None,
                specialty_code=payload.specialty_code,
                mode=payload.mode,
                sheet_version=payload.sheet_version,
            )
            db.commit()
        except crud.MissionRefused as refusal:
            db.rollback()
            raise HTTPException(status_code=refusal.http_status, detail={"code": refusal.code}) from refusal
        return _public({
            "created": created,
            "mission": _mission(mission),
            "alerted_provider_count": len(crud.alerted_provider_account_ids(db, mission.mission_id)),
        })


class ServiceRequestPayload(BaseModel):
    """Besoin hors catalogue : une spécialité absente de la liste d'un
    service, ou un besoin sans service. Il part à l'équipe Nexis : aucune
    mission, aucun prestataire prévenu, aucun argent."""

    service_key: str | None = Field(default=None, max_length=64)
    requested_specialty: str | None = Field(default=None, max_length=200)
    description: str = Field(max_length=4000)


@router.post("/me/service-requests")
def send_service_request(
    payload: ServiceRequestPayload,
    request: Request,
    authorization: str | None = Header(default=None),
    idempotency_key: str | None = Header(default=None, alias=idempotency.HEADER),
) -> dict[str, Any]:
    """Clé d'idempotence obligatoire : un nouvel essai après une coupure ne
    dépose jamais le même besoin deux fois (même réponse rejouée)."""
    try:
        key = idempotency.check_key(idempotency_key, required=True)
    except idempotency.IdempotencyError as error:
        raise HTTPException(status_code=error.http_status, detail={"code": error.code}) from error
    with SessionLocal() as db:
        principal = _session(db, authorization)
        _require_client(db, principal.account_id)
        request_fingerprint = idempotency.fingerprint(
            route=f"{request.method} {request.scope['route'].path}",
            channel=ledger.APP,
            actor_id=principal.identity_id,
            path_params={},
            body=payload.model_dump(mode="json"),
        )

        def action() -> dict:
            entry = crud.create_client_request(
                db, principal.account_id, payload.description,
                service_key=payload.service_key, requested_specialty=payload.requested_specialty,
            )
            return {
                "service_request": {
                    "id": entry.id,
                    "service_key": entry.service_key,
                    "requested_specialty": entry.requested_specialty,
                    "description": entry.description,
                    "status": entry.status,
                }
            }

        try:
            outcome = idempotency.run(
                db, channel=ledger.APP, key=key, request_fingerprint=request_fingerprint, action=action,
            )
        except idempotency.IdempotencyError as error:
            db.rollback()
            raise HTTPException(status_code=error.http_status, detail={"code": error.code}) from error
        except crud.MissionRefused as refusal:
            db.rollback()
            raise HTTPException(status_code=refusal.http_status, detail={"code": refusal.code}) from refusal
        return outcome.body


@router.get("/missions/{mission_id}")
def get_mission(mission_id: int, authorization: str | None = Header(default=None)) -> dict[str, Any]:
    """Mêmes droits de lecture que le bot. Pour quelqu'un d'autre, la mission
    n'existe pas (même réponse qu'un numéro inconnu)."""
    with SessionLocal() as db:
        principal = _session(db, authorization)
        mission = db.get(BotMission, mission_id)
        role = crud.mission_viewer_role(db, mission, principal.account_id) if mission is not None else None
        if role is None:
            raise HTTPException(status_code=404, detail={"code": "mission_not_found"})
        view = {
            "mission": _mission(mission),
            "money": ledger.mission_money_state(db, mission_id),
            "viewer_role": role,
        }
    return _public(view)


# --- Conditions d'utilisation (backend/app/conditions.py) -----------------------
# Mêmes règles que les bots. L'inscription dans l'app porte la case cochée
# (`PUT /me/profile`, conditions.accept_for_signup, surface `app`) ; ici :
# lire les textes, voir ce qui manque, recocher.


class TermsDocument(BaseModel):
    document_key: str = Field(max_length=40)
    version: str = Field(max_length=30)


class TermsAcceptance(BaseModel):
    role: str = Field(max_length=10)
    documents: list[TermsDocument] = Field(min_length=1, max_length=2)


def _terms_error(error: conditions.ConditionsError) -> HTTPException:
    return HTTPException(status_code=error.http_status, detail=error.detail())


def _terms_text(version) -> dict[str, Any]:
    return {
        **conditions.version_view(version),
        "language": version.language,
        "text": version.text,
        "text_sha256": version.text_sha256,
    }


@router.get("/legal/documents/{document_key}")
def current_terms(document_key: str) -> dict[str, Any]:
    with SessionLocal() as db:
        version = conditions.current_version(db, document_key) if document_key in conditions.LEGAL_DOCUMENTS else None
        if version is None:
            raise HTTPException(status_code=404, detail={"code": "terms_version_not_found"})
        return _terms_text(version)


@router.get("/legal/documents/{document_key}/{version}")
def terms_version(document_key: str, version: str) -> dict[str, Any]:
    with SessionLocal() as db:
        row = conditions.find_version(db, document_key, version)
        if row is None:
            raise HTTPException(status_code=404, detail={"code": "terms_version_not_found"})
        return _terms_text(row)


@router.get("/me/terms")
def my_terms(authorization: str | None = Header(default=None)) -> dict[str, Any]:
    """Ce que la personne doit cocher avant toute nouvelle action."""
    with SessionLocal() as db:
        principal = _session(db, authorization)
        try:
            return conditions.status(db, principal.account_id)
        except conditions.ConditionsError as error:
            raise _terms_error(error) from error


@router.get("/me/legal")
def my_legal_documents(authorization: str | None = Header(default=None)) -> dict[str, Any]:
    """Les documents en vigueur qui concernent la personne, et quand elle les
    a acceptés (écran « Conditions et confidentialité »)."""
    with SessionLocal() as db:
        principal = _session(db, authorization)
        return {"documents": conditions.documents_of(db, principal.account_id)}


@router.post("/me/terms")
def accept_my_terms(payload: TermsAcceptance, authorization: str | None = Header(default=None)) -> dict[str, Any]:
    """Recocher la case, pour un rôle que la personne a. Recocher une version
    déjà acceptée ne crée rien."""
    with SessionLocal() as db:
        principal = _session(db, authorization)
        try:
            if payload.role not in conditions.held_roles(db, principal.account_id):
                raise conditions.ConditionsError("role_not_held", 409)
            conditions.accept(
                db,
                principal.account_id,
                payload.role,
                [document.model_dump() for document in payload.documents],
                surface="app",
                language=profils.language_of(db, principal.account_id),
            )
            db.commit()
            return conditions.status(db, principal.account_id)
        except conditions.ConditionsError as error:
            db.rollback()
            raise _terms_error(error) from error


# --- Admin : décisions d'argent (décision de Ben du 12/12/2026) -----------------
# Les décisions qui déplacent de l'argent (retraits, litiges, montants reçus
# différents, interrupteurs) se prennent dans l'application : chaque demande
# est signée par la clé du téléphone de l'admin, et toute décision exige un
# téléphone vérifié dont le délai de 72 heures est écoulé
# (`app_sessions.verify_money_request`). Le rôle admin est relu en base à
# chaque demande. Couper un flux reste possible depuis un téléphone récent :
# c'est un geste de protection, qui n'envoie aucun argent.

ADMIN_BODY_LIMIT = 2048
PAYOUT_LIST_STATUSES = equipe.PAYOUT_LIST_STATUSES


def _admin(request: Request, db, body: bytes, headers: dict, *, money: bool) -> app_sessions.AppPrincipal:
    """Demande signée d'un admin. `money` : décision qui fait bouger de
    l'argent, réservée à un téléphone vérifié et sorti de son délai."""
    path = request.url.path + (f"?{request.url.query}" if request.url.query else "")
    verify = app_sessions.verify_money_request if money else app_sessions.verify_signed_request
    principal = verify(
        db,
        access_token=_bearer(headers["authorization"]),
        method=request.method,
        path=path,
        body=body,
        timestamp=headers["timestamp"],
        nonce=headers["nonce"],
        signature=headers["signature"],
    )
    if not admins.is_admin_account(db, principal.account_id):
        raise HTTPException(status_code=403, detail={"code": "not_admin"})
    return principal


def _admin_payload(model, body: bytes):
    try:
        return model.model_validate_json(body or b"{}")
    except ValidationError as error:
        raise HTTPException(status_code=422, detail={"code": "invalid_request"}) from error


def _money_refusal(db, error: ledger.MoneyError) -> HTTPException:
    db.rollback()
    return HTTPException(status_code=error.http_status, detail={"code": error.code})


# Vues partagées avec la console d'équipe (backend/app/equipe.py).
_person_name = equipe.person_name
_admin_payout = equipe.payout_view
_admin_dispute = equipe.dispute_view
_admin_mismatch = equipe.mismatch_view
_admin_switches = equipe.switches_view


@router.get("/admin/payouts")
def admin_payouts(
    request: Request,
    status: str = "awaiting_approval",
    limit: int = 20,
    authorization: str | None = Header(default=None),
    x_request_timestamp: str | None = Header(default=None),
    x_request_nonce: str | None = Header(default=None),
    x_request_signature: str | None = Header(default=None),
) -> dict[str, Any]:
    if status not in PAYOUT_LIST_STATUSES:
        raise HTTPException(status_code=400, detail={"code": "invalid_status"})
    headers = _signature_headers(authorization, x_request_timestamp, x_request_nonce, x_request_signature)
    with SessionLocal() as db:
        principal = _admin(request, db, b"", headers, money=False)
        payouts = (
            db.query(Payout).filter(Payout.status == status).order_by(Payout.id).limit(max(1, min(limit, 50))).all()
        )
        return {"payouts": [_admin_payout(db, payout, principal.account_id) for payout in payouts]}


@router.post("/admin/payouts/{payout_id}/approve")
def admin_approve_payout(
    payout_id: int,
    request: Request,
    authorization: str | None = Header(default=None),
    x_request_timestamp: str | None = Header(default=None),
    x_request_nonce: str | None = Header(default=None),
    x_request_signature: str | None = Header(default=None),
) -> dict[str, Any]:
    """Sans corps. Jamais son propre retrait (`own_payout`)."""
    headers = _signature_headers(authorization, x_request_timestamp, x_request_nonce, x_request_signature)
    with SessionLocal() as db:
        principal = _admin(request, db, b"", headers, money=True)
        try:
            payout = mobile_money.approve_payout(db, payout_id, admin_account_id=principal.account_id)
        except ledger.MoneyError as error:
            raise _money_refusal(db, error) from error
        return {"payout": _admin_payout(db, payout, principal.account_id)}


class AdminReasonPayload(BaseModel):
    reason: str = Field(default="", max_length=255)


def _reject_payout(request: Request, payout_id: int, body: bytes, headers: dict) -> dict[str, Any]:
    with SessionLocal() as db:
        principal = _admin(request, db, body, headers, money=True)
        payload = _admin_payload(AdminReasonPayload, body)
        try:
            payout = mobile_money.reject_payout(
                db, payout_id, reason=payload.reason, admin_account_id=principal.account_id
            )
        except ledger.MoneyError as error:
            raise _money_refusal(db, error) from error
        return {"payout": _admin_payout(db, payout, principal.account_id)}


@router.post("/admin/payouts/{payout_id}/reject")
async def admin_reject_payout(
    payout_id: int,
    request: Request,
    authorization: str | None = Header(default=None),
    x_request_timestamp: str | None = Header(default=None),
    x_request_nonce: str | None = Header(default=None),
    x_request_signature: str | None = Header(default=None),
) -> dict[str, Any]:
    """L'argent retourne au wallet de la personne."""
    body = await _small_body(request, ADMIN_BODY_LIMIT)
    headers = _signature_headers(authorization, x_request_timestamp, x_request_nonce, x_request_signature)
    return await run_in_threadpool(_reject_payout, request, payout_id, body, headers)


@router.get("/admin/disputes")
def admin_disputes(
    request: Request,
    limit: int = 20,
    authorization: str | None = Header(default=None),
    x_request_timestamp: str | None = Header(default=None),
    x_request_nonce: str | None = Header(default=None),
    x_request_signature: str | None = Header(default=None),
) -> dict[str, Any]:
    headers = _signature_headers(authorization, x_request_timestamp, x_request_nonce, x_request_signature)
    with SessionLocal() as db:
        principal = _admin(request, db, b"", headers, money=False)
        missions = crud.admin_missions(db, status="disputed", limit=max(1, min(limit, 50)))
        return _public({"disputes": [_admin_dispute(db, mission, principal.account_id) for mission in missions]})


class AdminDisputeDecision(BaseModel):
    decision: Literal[tuple(sorted(ledger.DISPUTE_DECISIONS))]
    provider_percentage: float | None = Field(default=None, ge=0, le=100, allow_inf_nan=False)


def _decide_dispute(request: Request, mission_id: int, body: bytes, headers: dict) -> dict[str, Any]:
    with SessionLocal() as db:
        principal = _admin(request, db, body, headers, money=True)
        payload = _admin_payload(AdminDisputeDecision, body)
        try:
            mission = ledger.decide_dispute(
                db,
                mission_id,
                decision=payload.decision,
                admin_account_id=principal.account_id,
                admin_telegram_id=None,
                provider_percentage=payload.provider_percentage,
            )
        except ledger.MoneyError as error:
            raise _money_refusal(db, error) from error
        return _public({"dispute": _admin_dispute(db, mission, principal.account_id)})


@router.post("/admin/missions/{mission_id}/dispute/decide")
async def admin_decide_dispute(
    mission_id: int,
    request: Request,
    authorization: str | None = Header(default=None),
    x_request_timestamp: str | None = Header(default=None),
    x_request_nonce: str | None = Header(default=None),
    x_request_signature: str | None = Header(default=None),
) -> dict[str, Any]:
    """Mêmes règles que le bot (`ledger.decide_dispute`) : la première décision
    attend 3 jours une contestation ; la révision d'une décision contestée
    vient d'une autre personne et s'exécute tout de suite."""
    body = await _small_body(request, ADMIN_BODY_LIMIT)
    headers = _signature_headers(authorization, x_request_timestamp, x_request_nonce, x_request_signature)
    return await run_in_threadpool(_decide_dispute, request, mission_id, body, headers)


@router.get("/admin/payment-mismatches")
def admin_payment_mismatches(
    request: Request,
    limit: int = 20,
    authorization: str | None = Header(default=None),
    x_request_timestamp: str | None = Header(default=None),
    x_request_nonce: str | None = Header(default=None),
    x_request_signature: str | None = Header(default=None),
) -> dict[str, Any]:
    headers = _signature_headers(authorization, x_request_timestamp, x_request_nonce, x_request_signature)
    with SessionLocal() as db:
        _admin(request, db, b"", headers, money=False)
        intents = mobile_money.list_mismatches(db, max(1, min(limit, 50)))
        return {"intents": [_admin_mismatch(db, intent) for intent in intents]}


class AdminMismatchDecision(BaseModel):
    decision: Literal[tuple(sorted(mobile_money.MISMATCH_DECISIONS))]


def _resolve_mismatch(request: Request, intent_id: int, body: bytes, headers: dict) -> dict[str, Any]:
    with SessionLocal() as db:
        principal = _admin(request, db, body, headers, money=True)
        payload = _admin_payload(AdminMismatchDecision, body)
        try:
            intent, _ = mobile_money.resolve_mismatch(
                db, intent_id, None, payload.decision, admin_account_id=principal.account_id
            )
        except ledger.MoneyError as error:
            raise _money_refusal(db, error) from error
        return {"intent": _admin_mismatch(db, intent)}


@router.post("/admin/payment-intents/{intent_id}/resolve-mismatch")
async def admin_resolve_mismatch(
    intent_id: int,
    request: Request,
    authorization: str | None = Header(default=None),
    x_request_timestamp: str | None = Header(default=None),
    x_request_nonce: str | None = Header(default=None),
    x_request_signature: str | None = Header(default=None),
) -> dict[str, Any]:
    """Le montant reçu est relu chez l'agrégateur au moment de décider."""
    body = await _small_body(request, ADMIN_BODY_LIMIT)
    headers = _signature_headers(authorization, x_request_timestamp, x_request_nonce, x_request_signature)
    return await run_in_threadpool(_resolve_mismatch, request, intent_id, body, headers)


@router.get("/admin/money-switches")
def admin_money_switches(
    request: Request,
    authorization: str | None = Header(default=None),
    x_request_timestamp: str | None = Header(default=None),
    x_request_nonce: str | None = Header(default=None),
    x_request_signature: str | None = Header(default=None),
) -> dict[str, Any]:
    headers = _signature_headers(authorization, x_request_timestamp, x_request_nonce, x_request_signature)
    with SessionLocal() as db:
        _admin(request, db, b"", headers, money=False)
        return {"switches": _admin_switches(db)}


class AdminSwitchPayload(BaseModel):
    open: bool
    reason: str = Field(max_length=interrupteurs.MAX_REASON_LENGTH)


def _set_switch(request: Request, name: str, body: bytes, headers: dict) -> dict[str, Any]:
    with SessionLocal() as db:
        principal = _admin(request, db, body, headers, money=False)
        payload = _admin_payload(AdminSwitchPayload, body)
        if payload.open:
            # Rouvrir laisse repartir l'argent : téléphone vérifié et sorti de
            # son délai. Couper ne fait que l'arrêter.
            app_sessions.require_money_device(db, principal)
        try:
            _, changed = interrupteurs.switch(
                db, name, open=payload.open, reason=payload.reason, source="app", by_account_id=principal.account_id
            )
        except ledger.MoneyError as error:
            raise _money_refusal(db, error) from error
        return {"changed": changed, "switches": _admin_switches(db)}


@router.post("/admin/money-switches/{name}")
async def admin_set_money_switch(
    name: str,
    request: Request,
    authorization: str | None = Header(default=None),
    x_request_timestamp: str | None = Header(default=None),
    x_request_nonce: str | None = Header(default=None),
    x_request_signature: str | None = Header(default=None),
) -> dict[str, Any]:
    body = await _small_body(request, ADMIN_BODY_LIMIT)
    headers = _signature_headers(authorization, x_request_timestamp, x_request_nonce, x_request_signature)
    return await run_in_threadpool(_set_switch, request, name, body, headers)


# --- Console d'équipe : le téléphone de l'admin (backend/app/console.py) --------
# Connecter un ordinateur à la console (code scanné, puis Face ID ou
# empreinte) et confirmer les décisions d'argent préparées sur l'ordinateur.


class ConsoleLoginPayload(BaseModel):
    login_id: str = Field(min_length=1, max_length=64)
    code: str = Field(min_length=1, max_length=64)


class ConsoleNumberPayload(BaseModel):
    number: int = Field(ge=10, le=99)


def _console_login_view(login) -> dict[str, Any]:
    return {
        "browser": console.browser_label(login.user_agent),
        "created_at": _iso(login.created_at),
        "expires_at": _iso(login.expires_at),
        "session_hours": int(console.SESSION_TTL.total_seconds() // 3600),
    }


def _console_login(request: Request, body: bytes, headers: dict, step) -> dict[str, Any]:
    with SessionLocal() as db:
        principal = _admin(request, db, body, headers, money=False)
        payload = _admin_payload(ConsoleLoginPayload, body)
        login = step(db, principal, public_id=payload.login_id, code=payload.code)
        return {"login": _console_login_view(login) if login is not None else None}


async def _console_body(request: Request, authorization, timestamp, nonce, signature) -> tuple[bytes, dict]:
    body = await _small_body(request, ADMIN_BODY_LIMIT)
    return body, _signature_headers(authorization, timestamp, nonce, signature)


@router.post("/admin/console-logins/look")
async def admin_console_login_look(
    request: Request,
    authorization: str | None = Header(default=None),
    x_request_timestamp: str | None = Header(default=None),
    x_request_nonce: str | None = Header(default=None),
    x_request_signature: str | None = Header(default=None),
) -> dict[str, Any]:
    """Code scanné : quel navigateur demande. Rien n'est accordé."""
    body, headers = await _console_body(request, authorization, x_request_timestamp, x_request_nonce, x_request_signature)
    return await run_in_threadpool(_console_login, request, body, headers, console.look_login)


@router.post("/admin/console-logins/approve")
async def admin_console_login_approve(
    request: Request,
    authorization: str | None = Header(default=None),
    x_request_timestamp: str | None = Header(default=None),
    x_request_nonce: str | None = Header(default=None),
    x_request_signature: str | None = Header(default=None),
) -> dict[str, Any]:
    """Face ID ou empreinte faits : l'ordinateur est connecté, et ce
    téléphone confirmera ses décisions d'argent."""
    body, headers = await _console_body(request, authorization, x_request_timestamp, x_request_nonce, x_request_signature)
    return await run_in_threadpool(_console_login, request, body, headers, console.approve_login)


@router.post("/admin/console-logins/refuse")
async def admin_console_login_refuse(
    request: Request,
    authorization: str | None = Header(default=None),
    x_request_timestamp: str | None = Header(default=None),
    x_request_nonce: str | None = Header(default=None),
    x_request_signature: str | None = Header(default=None),
) -> dict[str, Any]:
    body, headers = await _console_body(request, authorization, x_request_timestamp, x_request_nonce, x_request_signature)
    return await run_in_threadpool(_console_login, request, body, headers, console.refuse_login)


@router.get("/admin/console-sessions")
def admin_console_sessions(
    request: Request,
    authorization: str | None = Header(default=None),
    x_request_timestamp: str | None = Header(default=None),
    x_request_nonce: str | None = Header(default=None),
    x_request_signature: str | None = Header(default=None),
) -> dict[str, Any]:
    headers = _signature_headers(authorization, x_request_timestamp, x_request_nonce, x_request_signature)
    with SessionLocal() as db:
        principal = _admin(request, db, b"", headers, money=False)
        return {
            "sessions": [
                {
                    "id": session.id,
                    "browser": console.browser_label(session.user_agent),
                    "created_at": _iso(session.created_at),
                    "last_seen_at": _iso(session.last_seen_at),
                    "expires_at": _iso(session.expires_at),
                    "confirms_here": session.device_id == principal.device_id,
                }
                for session in console.sessions_of(db, principal.account_id)
            ]
        }


@router.delete("/admin/console-sessions/{session_id}")
def admin_console_session_revoke(
    session_id: int,
    request: Request,
    authorization: str | None = Header(default=None),
    x_request_timestamp: str | None = Header(default=None),
    x_request_nonce: str | None = Header(default=None),
    x_request_signature: str | None = Header(default=None),
) -> dict[str, Any]:
    headers = _signature_headers(authorization, x_request_timestamp, x_request_nonce, x_request_signature)
    with SessionLocal() as db:
        principal = _admin(request, db, b"", headers, money=False)
        console.revoke_from_phone(db, principal, session_id)
        return {"status": "ok"}


def _phone_confirmation_view(db, confirmation, viewer_account_id: int) -> dict[str, Any]:
    try:
        details = equipe.describe(
            db, confirmation.action, confirmation.target, dict(confirmation.params or {}), viewer_account_id
        )
    except equipe.DecisionRefused as error:
        details = {"unavailable": error.code}
    session = db.get(models.ConsoleSession, confirmation.session_id)
    return _public(
        {
            "id": confirmation.public_id,
            "action": confirmation.action,
            "details": details,
            # Les trois nombres : l'admin choisit celui de l'ordinateur.
            "choices": list(confirmation.choices),
            "browser": console.browser_label(session.user_agent) if session is not None else None,
            "created_at": _iso(confirmation.created_at),
            "expires_at": _iso(confirmation.expires_at),
        }
    )


@router.get("/admin/confirmations")
def admin_confirmations(
    request: Request,
    authorization: str | None = Header(default=None),
    x_request_timestamp: str | None = Header(default=None),
    x_request_nonce: str | None = Header(default=None),
    x_request_signature: str | None = Header(default=None),
) -> dict[str, Any]:
    """Décisions préparées sur l'ordinateur, qui attendent ce téléphone."""
    headers = _signature_headers(authorization, x_request_timestamp, x_request_nonce, x_request_signature)
    with SessionLocal() as db:
        principal = _admin(request, db, b"", headers, money=False)
        return {
            "confirmations": [
                _phone_confirmation_view(db, confirmation, principal.account_id)
                for confirmation in console.pending_for_phone(db, principal)
            ]
        }


def _confirm(request: Request, confirmation_id: str, body: bytes, headers: dict) -> dict[str, Any]:
    with SessionLocal() as db:
        principal = _admin(request, db, body, headers, money=True)
        payload = _admin_payload(ConsoleNumberPayload, body)
        confirmation = console.confirm(db, principal, confirmation_id, number=payload.number)
        return {"status": confirmation.status, "result_code": confirmation.result_code}


@router.post("/admin/confirmations/{confirmation_id}/confirm")
async def admin_confirmation_confirm(
    confirmation_id: str,
    request: Request,
    authorization: str | None = Header(default=None),
    x_request_timestamp: str | None = Header(default=None),
    x_request_nonce: str | None = Header(default=None),
    x_request_signature: str | None = Header(default=None),
) -> dict[str, Any]:
    """Le nombre choisi, après Face ID ou l'empreinte. Demande d'argent :
    téléphone vérifié et sorti de son délai."""
    body, headers = await _console_body(request, authorization, x_request_timestamp, x_request_nonce, x_request_signature)
    return await run_in_threadpool(_confirm, request, confirmation_id, body, headers)


@router.post("/admin/confirmations/{confirmation_id}/refuse")
def admin_confirmation_refuse(
    confirmation_id: str,
    request: Request,
    authorization: str | None = Header(default=None),
    x_request_timestamp: str | None = Header(default=None),
    x_request_nonce: str | None = Header(default=None),
    x_request_signature: str | None = Header(default=None),
) -> dict[str, Any]:
    """« Refuser, ce n'est pas moi » : l'ordinateur est déconnecté."""
    headers = _signature_headers(authorization, x_request_timestamp, x_request_nonce, x_request_signature)
    with SessionLocal() as db:
        principal = _admin(request, db, b"", headers, money=False)
        console.refuse(db, principal, confirmation_id)
        return {"status": "refused"}


# --- Comptes entreprises : création et équipe (backend/app/organisations.py) -----
# L'entreprise choisie est dans le chemin, que la signature couvre : une
# demande signée pour une entreprise ne peut pas être rejouée pour une autre.
# Les écritures sont signées par la clé du téléphone ; les lectures passent
# par la session. Les règles (rôles, droits, vérification) sont toutes dans
# organisations.py ; chaque action y relit le lien de membre sous verrou.
# Les bots ne voient rien de cette partie.

ORGANIZATION_BODY_LIMIT = 4096


class OrganizationPayload(BaseModel):
    legal_name: str = Field(max_length=organisations.MAX_NAME_LENGTH)
    legal_form: str = Field(max_length=20)
    activity: str = Field(max_length=20)
    rccm: str = Field(max_length=organisations.MAX_LEGAL_NUMBER_LENGTH)
    idnat: str = Field(max_length=organisations.MAX_LEGAL_NUMBER_LENGTH)
    nif: str = Field(max_length=organisations.MAX_LEGAL_NUMBER_LENGTH)
    commune: str = Field(max_length=80)
    email: str | None = Field(default=None, max_length=organisations.MAX_EMAIL_LENGTH)
    # Numéro de connexion d'une autre personne, invitée comme représentant.
    representative_phone: str | None = Field(default=None, max_length=32)


class MemberInvitationPayload(BaseModel):
    phone: str = Field(max_length=32)
    role: str = Field(max_length=20)
    rights: list[str] | None = Field(default=None, max_length=len(organisations.RIGHTS))


class MemberChangePayload(BaseModel):
    role: str = Field(max_length=20)
    rights: list[str] | None = Field(default=None, max_length=len(organisations.RIGHTS))


def _organization_refusal(db, error: organisations.OrganizationRefused) -> HTTPException:
    db.rollback()
    return HTTPException(status_code=error.http_status, detail={"code": error.code})


def _organization_id(organization_id: int) -> int:
    if not 1 <= organization_id <= MAX_ID:
        raise HTTPException(status_code=404, detail={"code": "organization_not_found"})
    return organization_id


def _organization_signed(db, request: Request, body: bytes, headers: dict) -> app_sessions.AppPrincipal:
    return app_sessions.verify_signed_request(
        db,
        access_token=_bearer(headers["authorization"]),
        method=request.method,
        path=request.url.path,
        body=body,
        timestamp=headers["timestamp"],
        nonce=headers["nonce"],
        signature=headers["signature"],
    )


def _organization_payload(model, body: bytes):
    try:
        return model.model_validate_json(body or b"{}")
    except ValidationError as error:
        raise HTTPException(status_code=422, detail={"code": "invalid_request"}) from error


def _idempotency_key(value: str | None) -> str:
    try:
        return idempotency.check_key(value, required=True)
    except idempotency.IdempotencyError as error:
        raise HTTPException(status_code=error.http_status, detail={"code": error.code}) from error


def _money_text(balances: dict) -> dict[str, str]:
    return {currency: str(amount) for currency, amount in balances.items()}


def _organization_view(db, organization: models.Organization, member: models.OrganizationMember) -> dict[str, Any]:
    rights = organisations.effective_rights(member)
    view = {
        "id": organization.account_id,
        "legal_name": organization.legal_name,
        "legal_form": organization.legal_form,
        "activity": organization.activity,
        "rccm": organization.rccm,
        "idnat": organization.idnat,
        "nif": organization.nif,
        "commune": organization.commune,
        "email": organization.email,
        "status": organization.status,
        "name_locked": organization.name_locked_at is not None,
        "created_at": _iso(organization.created_at),
        "my_member_id": member.id,
        "my_role": member.role,
        "my_rights": sorted(rights),
    }
    if organisations.SEE_BALANCE in rights:
        view["balances"] = _money_text(organisations.balances(db, organization.account_id))
    return view


def _member_view(db, member: models.OrganizationMember, viewer_account_id: int) -> dict[str, Any]:
    person = db.get(NexisAccount, member.person_account_id)
    invited = member.status == "invited"
    return {
        "id": member.id,
        "name": equipe.person_name(db, member.person_account_id),
        "phone": _mask(person.phone_e164 if person is not None else None),
        "role": member.role,
        "status": member.status,
        # Droits choisis pour une invitation, droits réels pour un membre actif.
        "rights": sorted(
            organisations.ROLE_DEFAULT_RIGHTS[member.role] if member.rights is None and invited
            else (member.rights if invited else organisations.effective_rights(member))
        ),
        "custom_rights": member.rights is not None,
        "invited_at": _iso(member.invited_at),
        "invitation_expires_at": _iso(member.invited_at + organisations.INVITATION_TTL) if invited else None,
        "identity_verified": organisations.person_verified(db, member.person_account_id),
        "is_me": member.person_account_id == viewer_account_id,
    }


def _invitation_view(db, member: models.OrganizationMember) -> dict[str, Any]:
    organization = db.get(models.Organization, member.organization_account_id)
    return {
        "member_id": member.id,
        "organization": {
            "id": organization.account_id,
            "legal_name": organization.legal_name,
            "status": organization.status,
        },
        "role": member.role,
        "invited_by": equipe.person_name(db, member.invited_by_account_id),
        "invited_at": _iso(member.invited_at),
        "expires_at": _iso(member.invited_at + organisations.INVITATION_TTL),
        # L'app propose d'abord de faire vérifier son identité.
        "identity_required": member.role in organisations.VERIFIED_ROLES
        and not organisations.person_verified(db, member.person_account_id),
    }


@router.get("/me/organizations")
def my_organizations(authorization: str | None = Header(default=None)) -> dict[str, Any]:
    """Entreprises où la personne est membre, et invitations qui attendent
    sa réponse."""
    with SessionLocal() as db:
        principal = _session(db, authorization)
        links = organisations.memberships(db, principal.account_id)
        organizations, invitations = [], []
        for link in links:
            if link.status == "invited":
                invitations.append(_invitation_view(db, link))
                continue
            organization = db.get(models.Organization, link.organization_account_id)
            if organization.status in organisations.ACTIVE_ORGANIZATION_STATUSES:
                organizations.append(_organization_view(db, organization, link))
        return {"organizations": organizations, "invitations": invitations}


@router.post("/organizations")
async def create_organization(
    request: Request,
    authorization: str | None = Header(default=None),
    x_request_timestamp: str | None = Header(default=None),
    x_request_nonce: str | None = Header(default=None),
    x_request_signature: str | None = Header(default=None),
    idempotency_key: str | None = Header(default=None, alias=idempotency.HEADER),
) -> dict[str, Any]:
    """Demande d'espace entreprise (étapes 1 à 4 de l'app). Clé
    d'idempotence obligatoire : un double appui ne crée jamais deux
    entreprises. L'entreprise naît en brouillon ; le dossier (documents) et
    l'envoi à l'équipe viennent ensuite."""
    body = await _small_body(request, ORGANIZATION_BODY_LIMIT)
    payload = _organization_payload(OrganizationPayload, body)
    key = _idempotency_key(idempotency_key)
    headers = _signature_headers(authorization, x_request_timestamp, x_request_nonce, x_request_signature)

    def create() -> dict[str, Any]:
        with SessionLocal() as db:
            principal = _organization_signed(db, request, body, headers)
            _require_identity_terms(db, principal.account_id)
            request_fingerprint = idempotency.fingerprint(
                route=f"{request.method} {request.scope['route'].path}",
                channel=ledger.APP,
                actor_id=principal.identity_id,
                path_params={},
                body=payload.model_dump(mode="json"),
            )

            def action() -> dict:
                organization = organisations.create_organization(
                    db, creator_account_id=principal.account_id, **payload.model_dump()
                )
                member = organisations.active_member(db, organization.account_id, principal.account_id)
                return {"organization": _organization_view(db, organization, member)}

            try:
                outcome = idempotency.run(
                    db, channel=ledger.APP, key=key, request_fingerprint=request_fingerprint, action=action
                )
            except idempotency.IdempotencyError as error:
                db.rollback()
                raise HTTPException(status_code=error.http_status, detail={"code": error.code}) from error
            except organisations.OrganizationRefused as error:
                raise _organization_refusal(db, error) from error
            return outcome.body

    return await run_in_threadpool(create)


@router.get("/organizations/{organization_id}")
def get_organization(organization_id: int, authorization: str | None = Header(default=None)) -> dict[str, Any]:
    """L'entreprise vue par un de ses membres actifs : ses droits disent ce
    qu'il voit (le solde avec `see_balance`)."""
    organization_id = _organization_id(organization_id)
    with SessionLocal() as db:
        principal = _session(db, authorization)
        try:
            member = organisations.readable_member(db, organization_id, principal.account_id)
        except organisations.OrganizationRefused as error:
            raise _organization_refusal(db, error) from error
        organization = db.get(models.Organization, organization_id)
        return {"organization": _organization_view(db, organization, member)}


@router.get("/organizations/{organization_id}/members")
def organization_members(organization_id: int, authorization: str | None = Header(default=None)) -> dict[str, Any]:
    """L'équipe, pour un membre qui a le droit de la voir."""
    organization_id = _organization_id(organization_id)
    with SessionLocal() as db:
        principal = _session(db, authorization)
        try:
            member = organisations.readable_member(db, organization_id, principal.account_id)
            if organisations.SEE_TEAM not in organisations.effective_rights(member):
                raise organisations.OrganizationRefused("organization_forbidden", 403)
        except organisations.OrganizationRefused as error:
            raise _organization_refusal(db, error) from error
        return {
            "members": [
                _member_view(db, row, principal.account_id) for row in organisations.team(db, organization_id)
            ],
            "max_pending_invitations": organisations.MAX_PENDING_INVITATIONS,
        }


@router.post("/organizations/{organization_id}/members")
async def invite_organization_member(
    organization_id: int,
    request: Request,
    authorization: str | None = Header(default=None),
    x_request_timestamp: str | None = Header(default=None),
    x_request_nonce: str | None = Header(default=None),
    x_request_signature: str | None = Header(default=None),
    idempotency_key: str | None = Header(default=None, alias=idempotency.HEADER),
) -> dict[str, Any]:
    """Inviter une personne par son numéro de connexion. Clé d'idempotence
    obligatoire : un nouvel essai après une coupure ne crée jamais deux
    invitations (même réponse rejouée)."""
    organization_id = _organization_id(organization_id)
    body = await _small_body(request, ORGANIZATION_BODY_LIMIT)
    payload = _organization_payload(MemberInvitationPayload, body)
    key = _idempotency_key(idempotency_key)
    headers = _signature_headers(authorization, x_request_timestamp, x_request_nonce, x_request_signature)

    def invite() -> dict[str, Any]:
        with SessionLocal() as db:
            principal = _organization_signed(db, request, body, headers)
            request_fingerprint = idempotency.fingerprint(
                route=f"{request.method} {request.scope['route'].path}",
                channel=ledger.APP,
                actor_id=principal.identity_id,
                path_params={"organization_id": organization_id},
                body=payload.model_dump(mode="json"),
            )

            def action() -> dict:
                invitation = organisations.invite_member(
                    db,
                    organization_id,
                    actor_account_id=principal.account_id,
                    phone=payload.phone,
                    role=payload.role,
                    rights=payload.rights,
                )
                return {"member": _member_view(db, invitation, principal.account_id)}

            try:
                outcome = idempotency.run(
                    db, channel=ledger.APP, key=key, request_fingerprint=request_fingerprint, action=action
                )
            except idempotency.IdempotencyError as error:
                db.rollback()
                raise HTTPException(status_code=error.http_status, detail={"code": error.code}) from error
            except organisations.OrganizationRefused as error:
                raise _organization_refusal(db, error) from error
            return outcome.body

    return await run_in_threadpool(invite)


@router.put("/organizations/{organization_id}/members/{member_id}")
async def change_organization_member(
    organization_id: int,
    member_id: int,
    request: Request,
    authorization: str | None = Header(default=None),
    x_request_timestamp: str | None = Header(default=None),
    x_request_nonce: str | None = Header(default=None),
    x_request_signature: str | None = Header(default=None),
) -> dict[str, Any]:
    """Rôle et droits d'un membre ou d'une invitation, remplacés en entier
    (`rights` absent : ceux du rôle). Rejouer la même demande ne change rien."""
    organization_id = _organization_id(organization_id)
    body = await _small_body(request, ORGANIZATION_BODY_LIMIT)
    payload = _organization_payload(MemberChangePayload, body)
    headers = _signature_headers(authorization, x_request_timestamp, x_request_nonce, x_request_signature)

    def change() -> dict[str, Any]:
        with SessionLocal() as db:
            principal = _organization_signed(db, request, body, headers)
            try:
                member = organisations.change_member(
                    db, organization_id, member_id, actor_account_id=principal.account_id,
                    role=payload.role, rights=payload.rights,
                )
                view = _member_view(db, member, principal.account_id)
                db.commit()
            except organisations.OrganizationRefused as error:
                raise _organization_refusal(db, error) from error
            return {"member": view}

    return await run_in_threadpool(change)


def _empty_body_action(request: Request, headers: dict, act) -> dict[str, Any]:
    """Action signée sans corps (empreinte du corps vide) : une ligne
    d'organisations.py, validée seule, ou rien en cas de refus."""
    with SessionLocal() as db:
        principal = _organization_signed(db, request, b"", headers)
        try:
            result = act(db, principal)
            db.commit()
        except organisations.OrganizationRefused as error:
            raise _organization_refusal(db, error) from error
        return result


@router.delete("/organizations/{organization_id}/members/{member_id}")
def remove_organization_member(
    organization_id: int,
    member_id: int,
    request: Request,
    authorization: str | None = Header(default=None),
    x_request_timestamp: str | None = Header(default=None),
    x_request_nonce: str | None = Header(default=None),
    x_request_signature: str | None = Header(default=None),
) -> dict[str, Any]:
    """Retirer un membre ou annuler une invitation (représentant seul)."""
    organization_id = _organization_id(organization_id)
    headers = _signature_headers(authorization, x_request_timestamp, x_request_nonce, x_request_signature)

    def act(db, principal):
        member = organisations.remove_member(db, organization_id, member_id, actor_account_id=principal.account_id)
        return {"member": {"id": member.id, "status": member.status}}

    return _empty_body_action(request, headers, act)


def _respond(organization_id: int, member_id: int, request: Request, headers: dict, accept: bool) -> dict[str, Any]:
    def act(db, principal):
        if accept:
            _require_identity_terms(db, principal.account_id)
        member = organisations.respond_to_invitation(
            db, _organization_id(organization_id), member_id, person_account_id=principal.account_id, accept=accept
        )
        return {"member": {"id": member.id, "status": member.status, "role": member.role}}

    return _empty_body_action(request, headers, act)


@router.post("/organizations/{organization_id}/invitations/{member_id}/accept")
def accept_organization_invitation(
    organization_id: int,
    member_id: int,
    request: Request,
    authorization: str | None = Header(default=None),
    x_request_timestamp: str | None = Header(default=None),
    x_request_nonce: str | None = Header(default=None),
    x_request_signature: str | None = Header(default=None),
) -> dict[str, Any]:
    """Accepter une invitation. Représentant ou intervenant : identité
    acceptée exigée (`identity_not_verified` sinon, l'invitation attend)."""
    headers = _signature_headers(authorization, x_request_timestamp, x_request_nonce, x_request_signature)
    return _respond(organization_id, member_id, request, headers, True)


@router.post("/organizations/{organization_id}/invitations/{member_id}/decline")
def decline_organization_invitation(
    organization_id: int,
    member_id: int,
    request: Request,
    authorization: str | None = Header(default=None),
    x_request_timestamp: str | None = Header(default=None),
    x_request_nonce: str | None = Header(default=None),
    x_request_signature: str | None = Header(default=None),
) -> dict[str, Any]:
    headers = _signature_headers(authorization, x_request_timestamp, x_request_nonce, x_request_signature)
    return _respond(organization_id, member_id, request, headers, False)


@router.post("/organizations/{organization_id}/leave")
def leave_organization(
    organization_id: int,
    request: Request,
    authorization: str | None = Header(default=None),
    x_request_timestamp: str | None = Header(default=None),
    x_request_nonce: str | None = Header(default=None),
    x_request_signature: str | None = Header(default=None),
) -> dict[str, Any]:
    """Quitter une entreprise (pas le représentant)."""
    organization_id = _organization_id(organization_id)
    headers = _signature_headers(authorization, x_request_timestamp, x_request_nonce, x_request_signature)

    def act(db, principal):
        member = organisations.leave_organization(db, organization_id, person_account_id=principal.account_id)
        return {"member": {"id": member.id, "status": member.status}}

    return _empty_body_action(request, headers, act)


# --- Comptes entreprises : dossier (RCCM, IDNAT, NIF, pouvoir) --------------------
# Le représentant seul envoie les photos des documents, corrige les
# informations et envoie le dossier, avec les conditions des entreprises
# cochées au nom de l'entreprise. L'équipe décide dans la console.


class OrganizationDetailsPayload(BaseModel):
    legal_name: str | None = Field(default=None, max_length=organisations.MAX_NAME_LENGTH)
    legal_form: str | None = Field(default=None, max_length=20)
    activity: str | None = Field(default=None, max_length=20)
    rccm: str | None = Field(default=None, max_length=organisations.MAX_LEGAL_NUMBER_LENGTH)
    idnat: str | None = Field(default=None, max_length=organisations.MAX_LEGAL_NUMBER_LENGTH)
    nif: str | None = Field(default=None, max_length=organisations.MAX_LEGAL_NUMBER_LENGTH)
    commune: str | None = Field(default=None, max_length=80)
    email: str | None = Field(default=None, max_length=organisations.MAX_EMAIL_LENGTH)


class DossierDocuments(BaseModel):
    rccm: str = Field(min_length=32, max_length=32)
    idnat: str = Field(min_length=32, max_length=32)
    nif: str = Field(min_length=32, max_length=32)
    mandate: str | None = Field(default=None, min_length=32, max_length=32)


class OrganizationTerms(BaseModel):
    surface: str = Field(max_length=20)
    documents: list[TermsDocument] = Field(min_length=1, max_length=1)


class DossierPayload(BaseModel):
    documents: DossierDocuments
    # Le représentant est-il le gérant inscrit au RCCM ? Sinon, pouvoir joint.
    representative_is_manager: bool
    terms: OrganizationTerms | None = None


def _organization_writer(db, request: Request, body: bytes, headers: dict) -> app_sessions.AppPrincipal:
    principal = _organization_signed(db, request, body, headers)
    _require_identity_terms(db, principal.account_id)
    return principal


@router.get("/organizations/{organization_id}/dossier")
def organization_dossier(organization_id: int, authorization: str | None = Header(default=None)) -> dict[str, Any]:
    """Où en est le dossier de l'entreprise (tout membre actif le voit ; seul
    le représentant l'envoie)."""
    organization_id = _organization_id(organization_id)
    with SessionLocal() as db:
        principal = _session(db, authorization)
        try:
            organisations.readable_member(db, organization_id, principal.account_id)
        except organisations.OrganizationRefused as error:
            raise _organization_refusal(db, error) from error
        return {"dossier": organisations.dossier_status(db, organization_id)}


@router.patch("/organizations/{organization_id}")
async def update_organization_details(
    organization_id: int,
    request: Request,
    authorization: str | None = Header(default=None),
    x_request_timestamp: str | None = Header(default=None),
    x_request_nonce: str | None = Header(default=None),
    x_request_signature: str | None = Header(default=None),
) -> dict[str, Any]:
    """Corriger les informations avant l'envoi, ou après une demande de
    correction (le nom n'est pas encore définitif). Seuls les champs envoyés
    changent ; renvoyer les mêmes valeurs ne change rien."""
    organization_id = _organization_id(organization_id)
    body = await _small_body(request, ORGANIZATION_BODY_LIMIT)
    payload = _organization_payload(OrganizationDetailsPayload, body)
    headers = _signature_headers(authorization, x_request_timestamp, x_request_nonce, x_request_signature)

    def update() -> dict[str, Any]:
        with SessionLocal() as db:
            principal = _organization_writer(db, request, body, headers)
            try:
                organization = organisations.update_details(
                    db, organization_id, actor_account_id=principal.account_id,
                    changes=payload.model_dump(exclude_unset=True),
                )
                member = organisations.active_member(db, organization_id, principal.account_id)
                view = _organization_view(db, organization, member)
                db.commit()
            except organisations.OrganizationRefused as error:
                raise _organization_refusal(db, error) from error
            return {"organization": view}

    return await run_in_threadpool(update)


@router.post("/organizations/{organization_id}/documents")
async def upload_organization_document(
    organization_id: int,
    request: Request,
    authorization: str | None = Header(default=None),
    x_request_timestamp: str | None = Header(default=None),
    x_request_nonce: str | None = Header(default=None),
    x_request_signature: str | None = Header(default=None),
) -> dict[str, Any]:
    """La photo d'un document (JPEG), envoyée telle quelle dans le corps.
    Renvoie son identifiant, à mettre ensuite dans le dossier dans les
    24 heures. Le fichier n'est encore joint à rien."""
    organization_id = _organization_id(organization_id)
    body = await _bounded_body(request, organisations.MAX_DOCUMENT_BYTES)
    headers = _signature_headers(authorization, x_request_timestamp, x_request_nonce, x_request_signature)

    def store() -> dict[str, Any]:
        with SessionLocal() as db:
            principal = _organization_writer(db, request, body, headers)
            try:
                stored = organisations.store_document(db, organization_id, actor_account_id=principal.account_id, data=body)
                db.commit()
            except organisations.OrganizationRefused as error:
                raise _organization_refusal(db, error) from error
            except fichiers.StorageNotConfigured as error:
                db.rollback()
                logger.error("Coffre des fichiers non configuré : %s", error)
                raise HTTPException(status_code=503, detail={"code": "file_storage_unavailable"}) from error
            return {"file": {"id": stored.id, "size_bytes": stored.size_bytes}}

    return await run_in_threadpool(store)


@router.post("/organizations/{organization_id}/dossier")
async def submit_organization_dossier(
    organization_id: int,
    request: Request,
    authorization: str | None = Header(default=None),
    x_request_timestamp: str | None = Header(default=None),
    x_request_nonce: str | None = Header(default=None),
    x_request_signature: str | None = Header(default=None),
    idempotency_key: str | None = Header(default=None, alias=idempotency.HEADER),
) -> dict[str, Any]:
    """Envoie le dossier à l'équipe. Clé d'idempotence obligatoire : un
    double appui ou un nouvel essai après une coupure n'envoie jamais deux
    dossiers (même réponse rejouée)."""
    organization_id = _organization_id(organization_id)
    body = await _small_body(request, ORGANIZATION_BODY_LIMIT)
    payload = _organization_payload(DossierPayload, body)
    key = _idempotency_key(idempotency_key)
    headers = _signature_headers(authorization, x_request_timestamp, x_request_nonce, x_request_signature)

    def submit() -> dict[str, Any]:
        with SessionLocal() as db:
            principal = _organization_writer(db, request, body, headers)
            request_fingerprint = idempotency.fingerprint(
                route=f"{request.method} {request.scope['route'].path}",
                channel=ledger.APP,
                actor_id=principal.identity_id,
                path_params={"organization_id": organization_id},
                body=payload.model_dump(mode="json"),
            )

            def action() -> dict:
                documents = payload.documents.model_dump(exclude_none=True)
                terms = payload.terms.model_dump() if payload.terms is not None else None
                organisations.submit_dossier(
                    db,
                    organization_id,
                    actor_account_id=principal.account_id,
                    documents=documents,
                    representative_is_manager=payload.representative_is_manager,
                    terms=terms,
                    channel="app",
                    language=profils.language_of(db, principal.account_id),
                )
                return {"dossier": organisations.dossier_status(db, organization_id)}

            try:
                outcome = idempotency.run(
                    db, channel=ledger.APP, key=key, request_fingerprint=request_fingerprint, action=action
                )
            except idempotency.IdempotencyError as error:
                db.rollback()
                raise HTTPException(status_code=error.http_status, detail={"code": error.code}) from error
            except organisations.OrganizationRefused as error:
                raise _organization_refusal(db, error) from error
            except conditions.ConditionsError as error:
                db.rollback()
                raise _terms_error(error) from error
            return outcome.body

    return await run_in_threadpool(submit)


app.include_router(open_router)
app.include_router(router)
# Page où s'ouvre le lien de connexion des bots (backend/app/entree_web.py).
app.include_router(entree_web.pages)
# Console d'équipe sur l'ordinateur (backend/app/console_web.py).
app.include_router(console_web.router)
app.include_router(console_web.pages)
