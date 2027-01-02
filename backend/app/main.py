import json
import re
from contextlib import asynccontextmanager
from dataclasses import dataclass
from datetime import datetime, timezone
from decimal import Decimal
from typing import Annotated, Literal

from dotenv import load_dotenv
from fastapi import APIRouter, Depends, FastAPI, Header, HTTPException, Path, Request, Response
from fastapi.encoders import jsonable_encoder
from fastapi.responses import JSONResponse
from pydantic import BaseModel, ConfigDict, Field, StringConstraints, field_validator
from starlette.background import BackgroundTask
from starlette.concurrency import run_in_threadpool

import nexis_config
import nexis_logs
from backend.app import (
    admins,
    app_auth,
    app_sessions,
    conditions,
    crud,
    destinations,
    diagnostic,
    devis,
    devis_pdf,
    evenements,
    fichiers,
    identite,
    idempotency,
    interrupteurs,
    ledger,
    maintenance,
    mobile_money,
    notifications,
    notify_whatsapp,
    payment_gateway,
    photos_profil,
    presence,
    profils,
    sante,
    service_keys,
    specialties,
    transactions,
    whatsapp_links,
    whatsapp_recovery,
)
from backend.app.database import SessionLocal
from backend.app.models import BotMission, BotQuote, ChannelIdentity, BotReview, PaymentIntent, PlaceType, Payout, PayoutDestination, ProviderProfile, ProviderServiceRequest, StoredFile

load_dotenv()


@asynccontextmanager
async def _lifespan(_app: FastAPI):
    # Hors développement, une configuration incomplète empêche le démarrage.
    nexis_config.verifier("backend")
    nexis_logs.configurer("backend")
    # Refus de démarrer avec des clés de service douteuses (ancienne clé
    # unique encore présente, clé Telegram absente, clés trop courtes ou
    # partagées entre deux canaux) : voir backend/app/service_keys.py.
    service_keys.check_configuration()
    check_route_policies()
    yield


# Le schéma est géré uniquement par Alembic (`alembic upgrade head` avant tout
# démarrage). Plus de `create_all` au démarrage : il créait des tables hors
# migrations, et la migration suivante échouait sur une table déjà là.
app = FastAPI(title="Nexis Hub V5 Backend", lifespan=_lifespan, **nexis_config.options_documentation())


@app.exception_handler(ledger.ChannelIdentitySuspended)
async def channel_identity_suspended(_request: Request, _error: ledger.ChannelIdentitySuspended):
    return JSONResponse(status_code=403, content={"detail": {"code": "channel_identity_suspended"}})



@app.middleware("http")
async def send_notifications_after_response(request: Request, call_next):
    """Les notifications sont écrites dans la transaction de l'événement
    (backend/app/notifications.py). Une demande qui en a créé les envoie
    juste après sa réponse, sans la retarder ; la tâche `envoi-notifications`
    repasse chaque minute pour celles qui restent."""
    pending, token = notifications.begin_request()
    try:
        response = await call_next(request)
    finally:
        notifications.end_request(token)
    if pending.added:
        previous = response.background

        def after_response() -> None:
            notifications.send_pending_in_background()

        if previous is None:
            response.background = BackgroundTask(after_response)
        else:
            async def both() -> None:
                await previous()
                await run_in_threadpool(after_response)

            response.background = BackgroundTask(both)
    return response


# --- Canaux autorisés par route ----------------------------------------------
# Une route n'est ouverte qu'au bot Telegram (et à la Mini App, même canal)
# tant qu'elle n'est pas explicitement ouverte à un autre canal par
# `@open_to(...)`. Une route nouvelle est donc fermée à WhatsApp par défaut.
# `@provider_action` marque une action de prestataire : jamais ouverte à
# WhatsApp, quoi qu'on écrive dans `open_to` (vérifié ici à l'import, et par
# backend/tests/test_whatsapp_channel.py qui énumère toutes les routes).

DEFAULT_CHANNELS = frozenset({ledger.TELEGRAM})
PROVIDER_CHANNELS = frozenset({ledger.TELEGRAM})
_CHANNELS_ATTR = "__nexis_channels__"
_PROVIDER_ATTR = "__nexis_provider_action__"


def open_to(*channels: str):
    """Ouvre une route à ces canaux (en plus de rien : la liste est complète)."""
    allowed = frozenset(channels)
    unknown = allowed - set(service_keys.KEY_VARIABLES)
    if unknown:
        raise RuntimeError(f"Canal inconnu : {sorted(unknown)}")

    def decorate(endpoint):
        if getattr(endpoint, _PROVIDER_ATTR, False) and not allowed <= PROVIDER_CHANNELS:
            raise RuntimeError(f"{endpoint.__name__} : une action de prestataire n'est jamais ouverte à WhatsApp")
        setattr(endpoint, _CHANNELS_ATTR, allowed)
        return endpoint

    return decorate


def provider_action(endpoint):
    """Action de prestataire : canaux des prestataires seulement (Telegram,
    Mini App, plus tard l'app). Refus explicite `provider_channel_forbidden`
    pour tout autre canal."""
    if not getattr(endpoint, _CHANNELS_ATTR, DEFAULT_CHANNELS) <= PROVIDER_CHANNELS:
        raise RuntimeError(f"{endpoint.__name__} : une action de prestataire n'est jamais ouverte à WhatsApp")
    setattr(endpoint, _PROVIDER_ATTR, True)
    return endpoint


def route_channels(endpoint) -> frozenset:
    return getattr(endpoint, _CHANNELS_ATTR, DEFAULT_CHANNELS)


def is_provider_action(endpoint) -> bool:
    return getattr(endpoint, _PROVIDER_ATTR, False)


_IDEMPOTENT_ATTR = "__nexis_idempotent__"
WRITE_METHODS = frozenset({"POST", "PUT", "PATCH", "DELETE"})


def idempotent(endpoint):
    """Écriture qui passe par `_run_idempotent` : la clé `Idempotency-Key` est
    enregistrée dans la transaction de l'action (backend/app/idempotency.py).
    Obligatoire sur toute écriture ouverte à un autre canal que Telegram."""
    setattr(endpoint, _IDEMPOTENT_ATTR, True)
    return endpoint


def is_idempotent(endpoint) -> bool:
    return getattr(endpoint, _IDEMPOTENT_ATTR, False)


# --- Conditions d'utilisation par route ---------------------------------------
# Chaque route du router déclare ce qu'elle exige (backend/app/conditions.py) :
# `@needs_terms(CLIENT)` ou `@needs_terms(PROVIDER)` pour une nouvelle action
# (mission, devis, paiement, offre de service...), refusée tant que la
# personne n'a pas coché la version en vigueur ; `@terms_exempt` pour ce qui
# reste toujours possible (lire, finir ce qui est engagé, retirer son argent,
# s'inscrire — l'inscription porte elle-même la case cochée —, régler sa
# langue, sécurité du compte, admin). Une route qui ne déclare rien empêche
# le démarrage (`check_route_policies`) : aucune n'est oubliée.

_TERMS_ATTR = "__nexis_terms__"
_TERMS_EXEMPT = "exempt"


def needs_terms(role: str):
    if role not in conditions.REQUIRED_DOCUMENTS:
        raise RuntimeError(f"Rôle inconnu : {role}")

    def decorate(endpoint):
        setattr(endpoint, _TERMS_ATTR, role)
        return endpoint

    return decorate


def terms_exempt(endpoint):
    setattr(endpoint, _TERMS_ATTR, _TERMS_EXEMPT)
    return endpoint


def route_terms(endpoint) -> str | None:
    return getattr(endpoint, _TERMS_ATTR, None)


def check_route_policies() -> None:
    """Refus de démarrer si une écriture est ouverte à WhatsApp sans
    idempotence (un message reçu deux fois agirait deux fois), ou si une
    route ne dit pas si elle exige les conditions d'utilisation."""
    for route in router.routes:
        methods = set(getattr(route, "methods", ()) or ()) & WRITE_METHODS
        channels = route_channels(getattr(route, "endpoint", None))
        if methods and channels - {ledger.TELEGRAM} and not is_idempotent(route.endpoint):
            raise RuntimeError(f"{sorted(methods)} {route.path} : écriture ouverte à {sorted(channels)} sans @idempotent")
        if route_terms(getattr(route, "endpoint", None)) is None:
            raise RuntimeError(f"{route.path} : ni @needs_terms ni @terms_exempt")


def verify_service_key(request: Request, x_api_key: str | None = Header(default=None)) -> str:
    """Authentifie le canal appelant sur toutes les routes /api/* et vérifie
    que la route lui est ouverte. Rend le canal, que `current_actor` exige
    identique à celui déclaré pour l'acteur.

    Ce backend n'authentifie pas l'utilisateur final : chaque canal (bot
    Telegram et Mini App, service WhatsApp) a sa propre clé, envoyée dans
    `X-API-Key`. Voir le skill `securite-backend` avant d'exposer ce service
    au-delà de 127.0.0.1."""
    try:
        service_keys.check_configuration()
    except service_keys.ConfigurationError as error:
        raise HTTPException(status_code=500, detail="Clés de service du backend mal configurées") from error
    channel = service_keys.channel_for_key(x_api_key)
    if channel is None:
        raise HTTPException(status_code=401, detail="Clé API invalide ou manquante")
    endpoint = request.scope.get("endpoint")
    if channel not in route_channels(endpoint):
        code = "provider_channel_forbidden" if is_provider_action(endpoint) else "channel_forbidden"
        raise HTTPException(status_code=403, detail={"code": code})
    return channel


def enforce_terms(
    request: Request,
    service_channel: str = Depends(verify_service_key),
    x_actor_channel: str | None = Header(default=None),
    x_actor_id: str | None = Header(default=None),
) -> None:
    """Refuse une nouvelle action (`@needs_terms`) à qui n'a pas coché la
    version en vigueur des conditions de ce rôle : 409 `terms_not_accepted`,
    avec les versions à accepter, que le canal montre avec la case à cocher.
    Rien de publié : 503 `terms_unavailable`. Une route sans déclaration est
    refusée aussi (elle n'aurait pas dû démarrer)."""
    role = route_terms(request.scope.get("endpoint"))
    if role == _TERMS_EXEMPT:
        return
    if role is None:
        raise HTTPException(status_code=500, detail={"code": "route_policy_missing"})
    actor = current_actor(service_channel, x_actor_channel, x_actor_id)
    with SessionLocal() as db:
        account_id = ledger.account_id_for(db, actor.channel, actor.external_id)
        try:
            conditions.require(db, account_id, role)
        except conditions.ConditionsError as error:
            raise HTTPException(status_code=error.http_status, detail=error.detail()) from error


_MAINTENANCE_EXEMPT = "__nexis_maintenance_exempt__"


def maintenance_exempt(endpoint):
    """Route ouverte pendant la maintenance : lectures sans argent dont les
    canaux ont besoin pour démarrer et dire « en maintenance » dans la bonne
    langue (catalogue, état du service, langue d'une personne), et retours
    de Meta (statuts des notifications, événements du compte, heure d'un
    message), qui ne sont pas des actions des personnes."""
    setattr(endpoint, _MAINTENANCE_EXEMPT, True)
    return endpoint


def enforce_service_open(
    request: Request,
    service_channel: str = Depends(verify_service_key),
    x_actor_channel: str | None = Header(default=None),
    x_actor_id: str | None = Header(default=None),
) -> None:
    """Mode maintenance (backend/app/maintenance.py) : service coupé, toute
    demande des bots est refusée, 503 `maintenance`, que le canal montre
    dans la langue de la personne. Sauf pour un admin de NexisHub sur
    Telegram, qui garde tous ses outils (dont `/rouvrir service`). Les
    retours des opérateurs de paiement et /health ne passent pas par ce
    router : ils restent ouverts."""
    if getattr(request.scope.get("endpoint"), _MAINTENANCE_EXEMPT, False):
        return
    with SessionLocal() as db:
        if maintenance.is_running(db):
            return
        if (
            service_channel == ledger.TELEGRAM
            and x_actor_channel == ledger.TELEGRAM
            and x_actor_id
            and x_actor_id.isdigit()
            and admins.is_admin_telegram(db, x_actor_id)
        ):
            return
    raise HTTPException(status_code=503, detail={"code": maintenance.MAINTENANCE_CODE})


# Toutes les routes /api/* passent par ce router protégé. /health reste sur
# `app` directement, sans authentification, pour rester utilisable par un
# outil de supervision externe.
router = APIRouter(
    dependencies=[Depends(verify_service_key), Depends(enforce_service_open), Depends(enforce_terms)]
)


# Canaux dont le backend sait résoudre l'identité d'un acteur déclaré par
# en-têtes. Jamais `app` : l'acteur de l'application ne naît que d'une session
# vérifiée.
ACTOR_CHANNELS = (ledger.TELEGRAM, ledger.WHATSAPP)
# BSUID de Meta : code pays de 2 lettres, un point, jusqu'à 128 caractères
# alphanumériques. Tout autre format est refusé.
_WHATSAPP_ACTOR = re.compile(r"[A-Z]{2}\.[A-Za-z0-9]{1,128}")


@dataclass(frozen=True)
class Actor:
    """La personne pour qui le canal appelle, telle que le canal la connaît.
    Le canal ne dit jamais « j'agis pour le compte n° X » : le backend résout
    lui-même le compte (`_actor_account`)."""

    channel: str
    external_id: str

    @property
    def telegram_id(self) -> int:
        if self.channel != ledger.TELEGRAM:
            raise HTTPException(status_code=403, detail={"code": "telegram_only"})
        return int(self.external_id)


def current_actor(
    service_channel: str = Depends(verify_service_key),
    x_actor_channel: str | None = Header(default=None),
    x_actor_id: str | None = Header(default=None),
) -> Actor:
    """En-têtes `X-Actor-Channel` / `X-Actor-Id`, obligatoires sur toute
    action faite au nom d'une personne. Le canal déclaré doit être celui de
    la clé : un canal n'agit jamais au nom d'une personne d'un autre canal."""
    if not x_actor_channel or not x_actor_id:
        raise HTTPException(status_code=400, detail={"code": "actor_required"})
    if x_actor_channel not in ACTOR_CHANNELS:
        raise HTTPException(status_code=400, detail={"code": "unknown_channel"})
    if x_actor_channel != service_channel:
        raise HTTPException(status_code=403, detail={"code": "actor_channel_mismatch"})
    if x_actor_channel == ledger.TELEGRAM and not x_actor_id.isdigit():
        raise HTTPException(status_code=400, detail={"code": "invalid_actor"})
    if x_actor_channel == ledger.WHATSAPP and not _WHATSAPP_ACTOR.fullmatch(x_actor_id):
        raise HTTPException(status_code=400, detail={"code": "invalid_actor"})
    return Actor(channel=x_actor_channel, external_id=x_actor_id)


def _run_idempotent(
    request: Request,
    response: Response,
    actor: "Actor",
    key: str | None,
    body: dict,
    action,
) -> dict:
    """Exécute une écriture une seule fois pour (canal, clé) et valide la
    transaction (action + clé ensemble). Clé obligatoire pour WhatsApp,
    facultative pour Telegram. Une réponse rejouée porte
    `Idempotent-Replayed: true`. `action(db)` écrit sans valider et rend le
    corps de la réponse ; une `HTTPException` qu'elle lève annule tout."""
    try:
        key = idempotency.check_key(key, required=actor.channel != ledger.TELEGRAM)
    except idempotency.IdempotencyError as error:
        raise HTTPException(status_code=error.http_status, detail={"code": error.code}) from error
    with SessionLocal() as db, transactions.deferring(db):
        if actor.channel == ledger.WHATSAPP and actor.external_id != META_ACTOR.external_id:
            # Même un rejeu doit respecter la suspension de l'identité.
            ledger.account_id_for(db, actor.channel, actor.external_id)
        # Les règles écrites pour valider elles-mêmes (registre, arrivée,
        # avis) n'écrivent ici que dans la transaction : une seule validation,
        # avec la clé (backend/app/transactions.py).
        if key is None:
            result = action(db)
            db.commit()
            return result
        request_fingerprint = idempotency.fingerprint(
            route=f"{request.method} {request.scope['route'].path}",
            channel=actor.channel,
            actor_id=actor.external_id,
            path_params=dict(request.path_params),
            body=body,
        )
        try:
            outcome = idempotency.run(
                db, channel=actor.channel, key=key, request_fingerprint=request_fingerprint, action=lambda: action(db)
            )
        except idempotency.IdempotencyError as error:
            db.rollback()
            raise HTTPException(status_code=error.http_status, detail={"code": error.code}) from error
        except BaseException:
            db.rollback()
            raise
        if outcome.replayed:
            response.headers["Idempotent-Replayed"] = "true"
        return outcome.body


def _actor_account(
    db, actor: Actor, *, create: bool = False, missing: str = "account_not_found", http_status: int = 404
) -> int:
    """Compte Nexis de l'acteur : le seul endroit où l'API traduit une identité
    de canal en compte. Les règles d'argent ne comparent ensuite que des
    comptes. `create` : le canal garantit l'identifiant de l'expéditeur (c'est
    lui qui écrit), son compte peut donc naître de sa première action."""
    account_id = ledger.account_id_for(db, actor.channel, actor.external_id, create=create)
    if account_id is None:
        raise ledger.MoneyError(missing, http_status)
    return account_id


class TermsDocumentPayload(BaseModel):
    document_key: str = Field(max_length=40)
    version: str = Field(max_length=30)


class AcceptedTermsPayload(BaseModel):
    """La case cochée : les versions montrées à la personne, et où (bot
    Telegram, Mini App, WhatsApp). Voir backend/app/conditions.py."""

    surface: str = Field(max_length=20)
    documents: list[TermsDocumentPayload] = Field(min_length=1, max_length=2)

    def as_terms(self) -> dict:
        return {"surface": self.surface, "documents": [document.model_dump() for document in self.documents]}


class TermsAcceptancePayload(AcceptedTermsPayload):
    """Recocher après une nouvelle version, pour un rôle que la personne a."""

    role: str = Field(max_length=10)


class MissionMediaPayload(BaseModel):
    kind: str
    id: str = Field(min_length=1, max_length=255)


class MissionDestinationPayload(BaseModel):
    """Lieu exact : point et repère. Le texte brut peut être plus long que le
    repère gardé (espaces normalisés ensuite par crud.checked_destination)."""

    latitude: float
    longitude: float
    landmark: str = Field(max_length=crud.MAX_LANDMARK_LENGTH * 2)


class MissionCreatePayload(BaseModel):
    """Demande de création d'une mission. Le client est l'acteur (en-têtes),
    le numéro est attribué par le backend. `creation_key` : choisie par le
    canal, la même pour chaque nouvel essai de la même demande."""

    creation_key: str = Field(min_length=1, max_length=64)
    service: str = Field(min_length=1, max_length=255)
    commune: str | None = Field(default=None, min_length=1, max_length=255)
    currency: str = "USD"
    description: str = Field(default="", max_length=4000)
    urgent: bool = False
    media: list[MissionMediaPayload] = Field(default_factory=list, max_length=crud.MAX_MISSION_MEDIA)
    # Lieu exact (obligatoire sur place, absent à distance) : point partagé
    # par le client et repère écrit. Vérifié par crud.checked_destination
    # (zone servie, repère non vide).
    destination: MissionDestinationPayload | None = None
    place_type: PlaceType | None = None
    # Spécialité publiée du service et mode choisi parmi les siens
    # (crud.checked_specialty) : tous deux ou aucun.
    specialty_code: str | None = Field(default=None, min_length=1, max_length=64)
    mode: Literal["sur_place", "a_distance"] | None = None
    # Version de la fiche « i » de la spécialité que le client a vue : la
    # demande en garde la copie (specialty_sheets.sheet_for_request).
    sheet_version: str | None = Field(default=None, min_length=1, max_length=30)


class ProviderServicesPayload(BaseModel):
    services: list[str]


class ProviderStatusPayload(BaseModel):
    status: str


class LanguagePayload(BaseModel):
    language: str


class NamePayload(BaseModel):
    first_name: str


class QuoteLinePayload(BaseModel):
    """Une ligne de devis telle que le canal l'envoie : jamais de total. Les
    règles (longueur, centimes, plafonds) sont celles de backend/app/devis.py,
    qui refuse avec un code stable."""

    model_config = ConfigDict(extra="forbid")

    description: str = Field(max_length=500)
    quantity: Decimal | None = Field(default=None, allow_inf_nan=False)
    unit_price: Decimal = Field(allow_inf_nan=False)


class QuoteContentPayload(BaseModel):
    """Contenu d'un devis ou d'une nouvelle version : des lignes, une devise
    (USD ou CDF), un délai d'au moins une heure, un message d'un seul envoi
    Telegram au plus. Un champ de total envoyé par un canal est refusé : le
    total est calculé par le serveur."""

    model_config = ConfigDict(extra="forbid")

    lines: list[QuoteLinePayload] = Field(min_length=1, max_length=devis.MAX_LINES)
    currency: Literal[tuple(ledger.CURRENCIES)] = "USD"
    delay_hours: int = Field(gt=0)
    message: str = Field(default="", max_length=4096)


class QuoteCreatePayload(QuoteContentPayload):
    mission_id: int
    # Constat du diagnostic, avec le premier devis après un diagnostic (à
    # distance : c'est le diagnostic écrit). Refusé dans tout autre cas.
    findings: str | None = Field(default=None, max_length=diagnostic.MAX_FINDINGS * 2)


class DiagnosticChoicePayload(BaseModel):
    """Réglage du diagnostic : offert, ou payant avec un prix en dollars au
    centime (5 $ minimum). Le prix est un texte décimal, jamais un flottant."""

    model_config = ConfigDict(extra="forbid")

    choice: Literal[diagnostic.CHOICES]
    fee_usd: str | None = Field(default=None, max_length=16)


class QuotePreviewPayload(BaseModel):
    model_config = ConfigDict(extra="forbid")

    mission_id: int
    lines: list[QuoteLinePayload] = Field(min_length=1, max_length=devis.MAX_LINES)


class FundPayload(BaseModel):
    """Payer = « ce devis de cette mission ». Montant, devise et prestataire
    sont ceux du devis accepté enregistré par le backend."""

    method: str
    quote_id: int


class PaymentIntentPayload(BaseModel):
    quote_id: int
    phone: str
    operator: str


class DiagnosticPayPayload(BaseModel):
    """Payer une offre de diagnostic depuis le portefeuille. Montant, devise
    et prestataire sont ceux de l'offre enregistrée."""

    method: Literal["wallet"]


class DiagnosticCancelPayload(BaseModel):
    """Ce que le client a confirmé : annuler avant l'arrivée, ou ne pas
    poursuivre une fois le diagnostic fait."""

    outcome: Literal["cancel", "stop"]


class DiagnosticIntentPayload(BaseModel):
    phone: str
    operator: str


class PayoutPayload(BaseModel):
    amount: float
    currency: str
    # Numéro enregistré du compte (`/api/bot/payout-destinations`) : un
    # retrait ne prend jamais un numéro saisi pour lui seul.
    destination_id: int


class PayoutDestinationPayload(BaseModel):
    operator: str = Field(max_length=20)
    phone: str = Field(max_length=32)


class PayoutDecisionPayload(BaseModel):
    reason: str = ""


class MoneySwitchPayload(BaseModel):
    open: bool
    reason: str


class MismatchDecisionPayload(BaseModel):
    decision: str


class DisputeOpenPayload(BaseModel):
    reason: str


class DisputeDecidePayload(BaseModel):
    decision: str
    provider_percentage: float | None = None


class DisputeContestPayload(BaseModel):
    reason: str


class DisputeOfferPayload(BaseModel):
    kind: str
    provider_percentage: float | None = None


class ReviewCreatePayload(BaseModel):
    mission_id: int
    rating: int
    comment: str | None = None


class ServiceRequestPayload(BaseModel):
    """Service que le prestataire propose d'ajouter au catalogue."""

    service_name: Annotated[str, StringConstraints(strip_whitespace=True, min_length=3, max_length=100)]
    description: Annotated[str, StringConstraints(strip_whitespace=True, min_length=10, max_length=1000)]


class ClientRequestPayload(BaseModel):
    """Besoin client à qualifier, avec ou sans service déjà choisi."""

    description: str
    service_key: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=64)] | None = None
    requested_specialty: Annotated[str, StringConstraints(strip_whitespace=True, min_length=2, max_length=100)] | None = None


class ClientRequestDecisionPayload(BaseModel):
    status: str
    admin_note: str = ""


class ServiceRequestStatusPayload(BaseModel):
    status: str
    admin_note: str = ""


def _wallet_fields(db, account_id: int | None) -> dict:
    # Calculés depuis le registre, seule source de vérité (backend/app/ledger.py).
    # Un seul wallet par personne, qu'elle soit cliente, prestataire ou les deux.
    balances = ledger.wallet_balances(db, account_id)
    return {
        "account_id": account_id,
        "wallet_balance_usd": float(balances["USD"]),
        "wallet_balance_cdf": float(balances["CDF"]),
    }


def _user_to_dict(db, account_id: int, client) -> dict:
    """Profil client dans la forme que le bot Telegram lit aujourd'hui."""
    telegram_id = ledger.telegram_id_of(db, account_id)
    return {
        "telegram_id": telegram_id,
        "account_id": account_id,
        "first_name": client.first_name,
        "phone_number": client.phone_number,
        "language": profils.language_of(db, account_id),
        **_wallet_fields(db, account_id),
        "total_missions": db.query(BotMission).filter(BotMission.client_account_id == account_id).count(),
    }


def _provider_to_dict(db, provider: ProviderProfile) -> dict:
    """Profil prestataire dans la forme que le bot Telegram lit aujourd'hui."""
    telegram_id = ledger.telegram_id_of(db, provider.account_id)
    return {
        "telegram_id": telegram_id,
        "account_id": provider.account_id,
        "full_name": provider.full_name,
        "phone_number": provider.phone_number,
        "services": profils.provider_services(db, provider.account_id),
        "specialties": profils.provider_specialties(db, provider.account_id),
        # Demandes d'ajout en attente de l'équipe : pas encore actives.
        "pending_services": profils.pending_addition_keys(db, provider.account_id),
        "communes": profils.provider_communes(db, provider.account_id),
        "place_types": profils.provider_place_types(db, provider.account_id),
        # Diagnostic offert ou payant (backend/app/diagnostic.py).
        "diagnostic": diagnostic.provider_choice_view(provider),
        "language": profils.language_of(db, provider.account_id),
        "status": provider.status,
        "module": profils.provider_module(db, provider.account_id),
        "badge": provider.badge,
        "total_missions": provider.total_missions,
        "success_rate": provider.success_rate,
        "average_rating": provider.average_rating,
        "total_reviews": provider.total_reviews,
        "is_verified": profils.is_verified(provider),
        # Identité (pièce + vidéo) acceptée dans l'app : exigée pour l'activer.
        "identity_verified": identite.personne_verifiee(db, provider.account_id),
        # Photo de profil acceptée par un vérificateur : exigée aussi.
        "photo_verified": photos_profil.photo_verifiee(db, provider.account_id),
        "is_suspended": provider.is_suspended,
        "consecutive_ignored": provider.consecutive_ignored,
        **_wallet_fields(db, provider.account_id),
        "id_document_file_id": provider.id_document_file_id,
        "selfie_file_id": provider.selfie_file_id,
        "portfolio_file_ids": provider.portfolio_file_ids,
    }


def _mission_to_dict(mission: BotMission) -> dict:
    return {
        "mission_id": mission.mission_id,
        "telegram_id": mission.telegram_id,
        "provider_telegram_id": mission.provider_telegram_id,
        "client_account_id": mission.client_account_id,
        "provider_account_id": mission.provider_account_id,
        "service": mission.service,
        "specialty_sheet": mission.specialty_sheet,
        "specialty_code": mission.specialty_code,
        "mode": mission.mode,
        "place_type": mission.place_type,
        "commune": mission.commune,
        "currency": mission.currency,
        "description": mission.description,
        "urgent": mission.urgent,
        "status": mission.status,
        "payment_status": mission.payment_status,
        "commission_amount": mission.commission_amount,
        "tola_fee": mission.tola_fee,
        "aggregator_fee": mission.aggregator_fee,
        "total_client": mission.total_client,
        "net_provider": mission.net_provider,
        "dispute_reason": mission.dispute_reason,
        "dispute_deadline": mission.dispute_deadline.isoformat() if mission.dispute_deadline else None,
        "release_after": mission.release_after.isoformat() if mission.release_after else None,
    }


def _line_to_dict(line) -> dict:
    return {
        "position": line.position,
        "description": line.description,
        "quantity": str(line.quantity),
        "unit_price": str(line.unit_price),
        "line_total": str(line.line_total),
    }


def _quote_to_dict(quote: BotQuote, db=None, *, for_provider: bool = False) -> dict:
    """Un devis tel que les canaux l'affichent. `amount` reste le total en
    nombre (affichage des canaux existants) ; `total` et les lignes sont des
    montants exacts en texte. La commission et le net ne sont montrés qu'au
    prestataire du devis et à l'équipe (`for_provider`)."""
    provider = None
    mission = None
    if db is not None:
        provider = profils.provider_profile(db, quote.provider_account_id)
        mission = db.get(BotMission, quote.mission_id)
    view = {
        "provider_name": provider.full_name if provider is not None else None,
        # Note, missions, badge et vérification : ce qui aide le client à choisir.
        "provider_trust": evenements.provider_trust(provider) if db is not None else None,
        "id": quote.id,
        "mission_id": quote.mission_id,
        "provider_telegram_id": quote.provider_telegram_id,
        "provider_account_id": quote.provider_account_id,
        "reference": devis.reference(quote.mission_id, quote.quote_number),
        "quote_number": quote.quote_number,
        "version": quote.version,
        "replaces_quote_id": quote.replaces_quote_id,
        "amount": float(quote.amount),
        "total": str(ledger.to_money(quote.amount)),
        "currency": quote.currency,
        "delay_hours": quote.delay_hours,
        "message": quote.message,
        "status": quote.status,
        "created_at": quote.created_at.isoformat() if quote.created_at else None,
        "valid_until": quote.valid_until.isoformat() if quote.valid_until else None,
        "lines": [_line_to_dict(line) for line in crud.quote_lines(db, quote.id)] if db is not None else [],
    }
    if for_provider and mission is not None:
        view["provider_amounts"] = devis.summary(ledger.to_money(quote.amount), bool(mission.urgent))
    return view


def _review_to_dict(review: BotReview) -> dict:
    return {
        "id": review.id,
        "mission_id": review.mission_id,
        "client_telegram_id": review.client_telegram_id,
        "provider_telegram_id": review.provider_telegram_id,
        "client_account_id": review.client_account_id,
        "provider_account_id": review.provider_account_id,
        "rating": review.rating,
        "comment": review.comment,
        "created_at": review.created_at.isoformat() if review.created_at else None,
    }


def _client_request_to_dict(db, request, admin: bool = False) -> dict:
    data = {
        "id": request.id,
        "description": request.description,
        "service_key": request.service_key,
        "requested_specialty": request.requested_specialty,
        "status": request.status,
        "admin_note": request.admin_note,
        "created_at": request.created_at.isoformat() if request.created_at else None,
        "reviewed_at": request.reviewed_at.isoformat() if request.reviewed_at else None,
    }
    if admin:
        # Pour répondre au client dans sa langue, sur son canal.
        client = profils.client_profile(db, request.account_id)
        data.update(
            client_name=client.first_name if client is not None else None,
            client_telegram_id=ledger.telegram_id_of(db, request.account_id),
            client_language=profils.language_of(db, request.account_id),
        )
    return data


def _service_addition_to_dict(db, addition, admin: bool = False) -> dict:
    data = {
        "id": addition.id,
        "service_key": addition.service_key,
        "description": addition.description,
        "photo_count": len(fichiers.photos_of_addition(db, addition.id)),
        "status": addition.status,
        "admin_note": addition.admin_note,
        "created_at": addition.created_at.isoformat() if addition.created_at else None,
        "decided_at": addition.decided_at.isoformat() if addition.decided_at else None,
    }
    if admin:
        # Pour juger la demande et prévenir le prestataire dans sa langue.
        provider = db.get(ProviderProfile, addition.account_id)
        previous = profils.previous_rejection(db, addition)
        data.update(
            photo_ids=[photo.id for photo in fichiers.photos_of_addition(db, addition.id)],
            provider_account_id=addition.account_id,
            provider_name=provider.full_name if provider is not None else None,
            provider_services=profils.provider_services(db, addition.account_id),
            provider_telegram_id=ledger.telegram_id_of(db, addition.account_id),
            provider_language=profils.language_of(db, addition.account_id),
            previous_rejection_note=previous.admin_note if previous is not None else None,
            previously_rejected=previous is not None,
        )
    return data


def _mission_refused(db, refusal) -> HTTPException:
    db.rollback()
    return HTTPException(status_code=refusal.http_status, detail={"code": refusal.code})


def _service_request_to_dict(db, req: ProviderServiceRequest, provider: ProviderProfile | None = None) -> dict:
    data = {
        "id": req.id,
        "provider_telegram_id": ledger.telegram_id_of(db, req.provider_account_id),
        "provider_account_id": req.provider_account_id,
        "service_name": req.service_name,
        "description": req.description,
        "status": req.status,
        "admin_note": req.admin_note,
        "created_at": req.created_at.isoformat() if req.created_at else None,
        "reviewed_at": req.reviewed_at.isoformat() if req.reviewed_at else None,
    }
    if provider is not None:
        data["provider_name"] = provider.full_name
    return data


@app.get("/health")
def health():
    return {"status": "ok", "service": "nexis-hub-v5"}


@app.get("/health/live")
def health_live():
    return {"status": "ok"}


@app.get("/health/ready")
def health_ready():
    with SessionLocal() as db:
        problemes = sante.problemes_base(db)
    if problemes:
        return JSONResponse({"status": "indisponible", "problemes": problemes}, status_code=503)
    return {"status": "ok"}


# --- Profils -------------------------------------------------------------------
# Les profils se lisent et s'écrivent au nom de l'acteur (routes /api/me/*,
# plus bas) ou par un admin (/api/admin/*). Aucune route ne prend
# l'identifiant d'une autre personne dans l'adresse pour lire son profil.


def _profile_refused(db, refusal: profils.ProfileRefused) -> HTTPException:
    db.rollback()
    return HTTPException(status_code=refusal.http_status, detail={"code": refusal.code})


def _terms_refused(db, error: conditions.ConditionsError) -> HTTPException:
    db.rollback()
    return HTTPException(status_code=error.http_status, detail=error.detail())


# --- Conditions d'utilisation -------------------------------------------------


@router.get("/api/legal/documents/{document_key}")
@terms_exempt
@open_to(ledger.TELEGRAM, ledger.WHATSAPP)
def read_current_terms(document_key: str):
    """Texte en vigueur d'un document, pour la page de lecture ouverte
    depuis la case à cocher."""
    with SessionLocal() as db:
        version = conditions.current_version(db, document_key) if document_key in conditions.LEGAL_DOCUMENTS else None
        if version is None:
            raise HTTPException(status_code=404, detail={"code": "terms_version_not_found"})
        return _terms_text(version)


@router.get("/api/legal/documents/{document_key}/{version}")
@terms_exempt
@open_to(ledger.TELEGRAM, ledger.WHATSAPP)
def read_terms_version(document_key: str, version: str):
    """Texte exact d'une version publiée (y compris une ancienne, ou une à
    venir) : ce qu'une personne a accepté reste lisible."""
    with SessionLocal() as db:
        row = conditions.find_version(db, document_key, version)
        if row is None:
            raise HTTPException(status_code=404, detail={"code": "terms_version_not_found"})
        return _terms_text(row)


def _terms_text(version) -> dict:
    return {
        "status": "ok",
        **conditions.version_view(version),
        "language": version.language,
        "text": version.text,
        "text_sha256": version.text_sha256,
    }


@router.get("/api/me/terms")
@terms_exempt
@open_to(ledger.TELEGRAM, ledger.WHATSAPP)
def my_terms(actor: Actor = Depends(current_actor)):
    """Ce que la personne doit cocher : pour ses rôles (`missing`, à montrer
    avant toute nouvelle action) et pour chaque rôle (`by_role`, écran
    d'inscription ou de bascule). Personne inconnue : tout est à cocher."""
    with SessionLocal() as db:
        account_id = ledger.account_id_for(db, actor.channel, actor.external_id)
        try:
            return {"status": "ok", **conditions.status(db, account_id)}
        except conditions.ConditionsError as error:
            raise HTTPException(status_code=error.http_status, detail=error.detail()) from error


@router.post("/api/me/terms")
@terms_exempt
@open_to(ledger.TELEGRAM, ledger.WHATSAPP)
@idempotent
def accept_my_terms(
    payload: TermsAcceptancePayload,
    request: Request,
    response: Response,
    actor: Actor = Depends(current_actor),
    idempotency_key: str | None = Header(default=None, alias=idempotency.HEADER),
):
    """Recocher la case (nouvelle version en vigueur, ou compte d'avant la
    règle), pour un rôle que la personne a déjà. S'inscrire passe par les
    routes d'inscription, qui portent elles-mêmes la case. Le même message
    WhatsApp rejoué rend la même réponse sans rien refaire."""

    def action(db) -> dict:
        try:
            account_id = _actor_account(db, actor)
            if payload.role not in conditions.held_roles(db, account_id):
                raise conditions.ConditionsError("role_not_held", 409)
            conditions.accept(
                db,
                account_id,
                payload.role,
                payload.as_terms()["documents"],
                surface=conditions.checked_surface(actor.channel, payload.surface),
                language=profils.language_of(db, account_id),
            )
            db.flush()
            return {"status": "ok", **conditions.status(db, account_id)}
        except conditions.ConditionsError as error:
            raise HTTPException(status_code=error.http_status, detail=error.detail()) from error
        except ledger.MoneyError as error:
            raise HTTPException(status_code=error.http_status, detail={"code": error.code}) from error

    return _run_idempotent(request, response, actor, idempotency_key, payload.model_dump(mode="json"), action)


def _telegram_account(db, telegram_id: int, *, create: bool = False) -> int | None:
    return ledger.account_id_for(db, ledger.TELEGRAM, telegram_id, create=create)


class WhatsAppClientPayload(BaseModel):
    """Inscription d'un client WhatsApp. L'identité est l'acteur (BSUID, en
    en-têtes). `phone` : le numéro que Meta joint au message (`wa_id`), à
    omettre quand Meta ne le donne pas."""

    display_name: str = Field(min_length=1, max_length=crud.MAX_DISPLAY_NAME_LENGTH)
    language: str = Field(min_length=2, max_length=5)
    phone: str | None = Field(default=None, max_length=32)
    # Case des CGU cochée (bouton « J'accepte ») à la fin de l'inscription.
    terms: AcceptedTermsPayload | None = None


@router.post("/api/whatsapp/client")
@terms_exempt
@open_to(ledger.WHATSAPP)
@idempotent
def register_whatsapp_client(
    payload: WhatsAppClientPayload,
    request: Request,
    response: Response,
    actor: Actor = Depends(current_actor),
    idempotency_key: str | None = Header(default=None, alias=idempotency.HEADER),
):
    """Inscrit ou met à jour le client qui écrit depuis WhatsApp. Jamais de
    rôle prestataire. Un numéro déjà prouvé sur un autre compte est refusé
    (`phone_owned_by_account`) : aucun compte n'est rattaché par le numéro
    seul. Voir `crud.register_whatsapp_client`. Le même message rejoué rend
    la même réponse sans rien refaire."""

    def action(db) -> dict:
        try:
            account, created = crud.register_whatsapp_client(
                db,
                bsuid=actor.external_id,
                display_name=payload.display_name,
                language=payload.language,
                phone=payload.phone,
            )
        except crud.ClientRefused as refusal:
            raise HTTPException(status_code=refusal.http_status, detail={"code": refusal.code}) from refusal
        try:
            conditions.accept_for_signup(
                db,
                account.id,
                conditions.CLIENT,
                payload.terms.as_terms() if payload.terms is not None else None,
                channel=actor.channel,
                language=account.language,
            )
        except conditions.ConditionsError as error:
            raise HTTPException(status_code=error.http_status, detail=error.detail()) from error
        return {
            "status": "ok",
            "created": created,
            "account": {
                "account_id": account.id,
                "display_name": profils.client_profile(db, account.id).first_name,
                "language": account.language,
                "roles": list(account.roles or []),
                # Jamais le numéro lui-même : seulement s'il est prouvé.
                "phone_proven": account.phone_verified_at is not None,
            },
        }

    return _run_idempotent(request, response, actor, idempotency_key, payload.model_dump(mode="json"), action)


class WhatsAppLinkStartPayload(BaseModel):
    phone: str | None = Field(default=None, max_length=32)
    previous_phone: str | None = Field(default=None, max_length=32)


class WhatsAppLinkConfirmPayload(BaseModel):
    phone: str | None = Field(default=None, max_length=32)
    code: str = Field(pattern=r"^[0-9]{6}$")


@router.post("/api/whatsapp/link/start")
@terms_exempt
@open_to(ledger.WHATSAPP)
@idempotent
def start_whatsapp_link(
    payload: WhatsAppLinkStartPayload, request: Request, response: Response,
    actor: Actor = Depends(current_actor),
    idempotency_key: str | None = Header(default=None, alias=idempotency.HEADER),
):
    def action(db):
        try:
            result = whatsapp_links.start(db, actor.external_id, payload.phone, payload.previous_phone)
        except app_auth.AuthError as error:
            raise HTTPException(status_code=error.http_status, detail={"code": error.code}) from error
        return {"status": "ok", "link_result": result}

    body = payload.model_dump()
    if payload.previous_phone is None:
        body.pop("previous_phone")
    return _run_idempotent(request, response, actor, idempotency_key, body, action)


@router.post("/api/whatsapp/link/confirm")
@terms_exempt
@open_to(ledger.WHATSAPP)
@idempotent
def confirm_whatsapp_link(
    payload: WhatsAppLinkConfirmPayload, request: Request, response: Response,
    actor: Actor = Depends(current_actor),
    idempotency_key: str | None = Header(default=None, alias=idempotency.HEADER),
):
    try:
        digest = whatsapp_links.fingerprint_code(actor.external_id, payload.code)
    except app_auth.AuthError as error:
        raise HTTPException(status_code=error.http_status, detail={"code": error.code}) from error

    def action(db):
        result = whatsapp_links.confirm(db, actor.external_id, payload.phone, payload.code)
        # Les refus du code valident aussi le compteur, dans la transaction du message.
        return {"status": "ok", "link_result": result}

    body = {"phone": payload.phone, "code_digest": digest}
    return _run_idempotent(request, response, actor, idempotency_key, body, action)


class WhatsAppRecoveryPayload(BaseModel):
    phone: str | None = Field(default=None, max_length=32)
    previous_phone: str = Field(max_length=32)
    paid_on: str = Field(max_length=10)
    amount: str = Field(max_length=24)
    commune: str = Field(max_length=255)
    provider: str = Field(max_length=255)


@router.post("/api/whatsapp/recovery")
@terms_exempt
@open_to(ledger.WHATSAPP)
@idempotent
def submit_whatsapp_recovery(
    payload: WhatsAppRecoveryPayload, request: Request, response: Response,
    actor: Actor = Depends(current_actor),
    idempotency_key: str | None = Header(default=None, alias=idempotency.HEADER),
):
    fields = (payload.previous_phone, payload.paid_on, payload.amount, payload.commune, payload.provider)
    try:
        answers = whatsapp_recovery.Answers.parse(*fields)
        fingerprint = whatsapp_recovery.idempotency_fingerprint(actor.external_id, payload.phone, fields)
    except ValueError as error:
        raise HTTPException(status_code=400, detail={"code": "invalid_recovery_format"}) from error
    except app_auth.AuthError as error:
        raise HTTPException(status_code=error.http_status, detail={"code": error.code}) from error

    def action(db):
        whatsapp_recovery.submit(db, actor.external_id, payload.phone, answers)
        # Même réponse pour un dossier concordant, inconnu ou limité.
        return {"status": "ok", "received": True}

    return _run_idempotent(request, response, actor, idempotency_key, {"proof_digest": fingerprint}, action)


@router.post("/api/bot/whatsapp-links/{link_id}/contest")
@terms_exempt
def contest_whatsapp_link(link_id: int, actor: Actor = Depends(current_actor)):
    with SessionLocal() as db:
        if not whatsapp_links.contest(db, link_id, actor.external_id):
            raise HTTPException(status_code=404, detail={"code": "link_not_found"})
        db.commit()
    return {"status": "ok", "suspended": True}


class WhatsAppSeenPayload(BaseModel):
    """Heure du message reçu, donnée par Meta (secondes depuis 1970, UTC)."""

    timestamp: int = Field(ge=0, le=10**11)


@router.post("/api/whatsapp/seen")
@terms_exempt
@maintenance_exempt
@open_to(ledger.WHATSAPP)
@idempotent
def whatsapp_seen(
    payload: WhatsAppSeenPayload,
    request: Request,
    response: Response,
    actor: Actor = Depends(current_actor),
    idempotency_key: str | None = Header(default=None, alias=idempotency.HEADER),
):
    """La personne vient d'écrire sur WhatsApp : la fenêtre de 24 h où un
    message libre est permis s'ouvre (`channel_identities.last_inbound_at`).
    Jamais dans le futur, jamais en arrière : un message rejoué ou arrivé en
    retard ne change rien. Personne pas encore inscrite : rien à noter."""

    def action(db) -> dict:
        identity = (
            db.query(ChannelIdentity)
            .filter(ChannelIdentity.channel == ledger.WHATSAPP, ChannelIdentity.external_id == actor.external_id)
            .with_for_update()
            .one_or_none()
        )
        if identity is None:
            return {"status": "ok", "known": False}
        now = datetime.utcnow()
        seen = min(datetime.fromtimestamp(payload.timestamp, timezone.utc).replace(tzinfo=None), now)
        if identity.last_inbound_at is None or seen > identity.last_inbound_at:
            identity.last_inbound_at = seen
        db.flush()
        return {"status": "ok", "known": True}

    return _run_idempotent(request, response, actor, idempotency_key, payload.model_dump(mode="json"), action)


# Les webhooks de Meta qui ne viennent pas d'une personne (statuts d'envoi,
# événements du compte) arrivent au nom du service WhatsApp lui-même.
META_ACTOR = Actor(channel=ledger.WHATSAPP, external_id="meta")


class WhatsAppStatusPayload(BaseModel):
    message_id: str = Field(min_length=1, max_length=200)
    status: Literal["sent", "delivered", "read", "failed"]
    # `biz_opaque_callback_data` de l'envoi (notify_whatsapp.callback_data).
    callback: str = Field(min_length=1, max_length=512)
    error_code: int | None = None


@router.post("/api/whatsapp/statuses")
@terms_exempt
@maintenance_exempt
@open_to(ledger.WHATSAPP)
@idempotent
def whatsapp_status(
    payload: WhatsAppStatusPayload,
    request: Request,
    response: Response,
    idempotency_key: str | None = Header(default=None, alias=idempotency.HEADER),
):
    """Statut d'un message envoyé par l'expéditeur WhatsApp, relayé par le
    service : règle un envoi incertain sans renvoi, passe en échec un message
    que Meta n'a pas remis, ou le renvoie en modèle si la fenêtre de 24 h
    était fermée (`notify_whatsapp.apply_status`)."""

    def action(db) -> dict:
        result = notify_whatsapp.apply_status(
            db,
            callback=payload.callback,
            message_id=payload.message_id,
            status=payload.status,
            error_code=payload.error_code,
            now=datetime.utcnow(),
        )
        db.flush()
        if result == "template":
            notifications.send_after_request()
        return {"status": "ok", "result": result}

    return _run_idempotent(request, response, META_ACTOR, idempotency_key, payload.model_dump(mode="json"), action)


MAX_META_EVENT_BYTES = 8000


class WhatsAppMetaEventPayload(BaseModel):
    field: Literal[tuple(notify_whatsapp.META_EVENT_FIELDS)]
    value: dict
    # `entry.time` du webhook : distingue deux événements identiques.
    time: int | None = Field(default=None, ge=0, le=10**11)

    @field_validator("value")
    @classmethod
    def _bounded(cls, value: dict) -> dict:
        if len(json.dumps(value, ensure_ascii=False)) > MAX_META_EVENT_BYTES:
            raise ValueError("événement Meta trop long")
        return value


@router.post("/api/whatsapp/meta-events")
@terms_exempt
@maintenance_exempt
@open_to(ledger.WHATSAPP)
@idempotent
def whatsapp_meta_event(
    payload: WhatsAppMetaEventPayload,
    request: Request,
    response: Response,
    idempotency_key: str | None = Header(default=None, alias=idempotency.HEADER),
):
    """Événement du compte WhatsApp chez Meta (modèle approuvé, refusé ou en
    pause, qualité du numéro, restriction du compte) : alerte à l'équipe.
    Une alerte par événement, même relayé deux fois."""

    def action(db) -> dict:
        notify_whatsapp.alert_meta_event(db, payload.field, payload.value, sent_at=payload.time, now=datetime.utcnow())
        db.flush()
        return {"status": "ok"}

    return _run_idempotent(request, response, META_ACTOR, idempotency_key, payload.model_dump(mode="json"), action)


class AppLoginTelegramContactPayload(BaseModel):
    start_token: str = Field(min_length=1, max_length=64)
    phone: str = Field(min_length=1, max_length=32)
    # Langue de la page où s'ouvre le lien.
    language: Literal["fr", "ln", "en"] = "fr"


@router.post("/api/bot/app-login/telegram-contact")
@terms_exempt
def app_login_telegram_contact(payload: AppLoginTelegramContactPayload, actor: Actor = Depends(current_actor)):
    """Connexion à l'application par Telegram : la personne a ouvert le bot
    par le lien de l'app et partagé son propre contact (vérifié par le bot).
    Rend ce que le bot lui affiche : le lien qui ouvre l'app, ou le code pour
    une version de l'app qui le tape encore. Voir `app_auth`."""
    with SessionLocal() as db:
        try:
            issued = app_auth.issue_code_for_telegram_contact(
                db, start_token=payload.start_token, telegram_id=actor.telegram_id, contact_phone=payload.phone
            )
        except app_auth.AuthError as error:
            db.rollback()
            raise HTTPException(status_code=error.http_status, detail={"code": error.code})
        body = {"status": "ok", "expires_at": issued.expires_at.isoformat()}
        if issued.link_token is not None:
            return {**body, "link": app_auth.login_link(issued.link_token, payload.language)}
        return {**body, "code": issued.code}


class AppLoginWhatsAppPayload(BaseModel):
    start_token: str = Field(min_length=1, max_length=64)
    # Numéro que Meta donne avec le message (`wa_id`), absent s'il est masqué.
    phone: str | None = Field(default=None, max_length=32)
    language: Literal["fr", "ln", "en"] = "fr"


@router.post("/api/whatsapp/app-login")
@terms_exempt
@open_to(ledger.WHATSAPP)
@idempotent
def app_login_whatsapp(
    payload: AppLoginWhatsAppPayload,
    request: Request,
    response: Response,
    actor: Actor = Depends(current_actor),
    idempotency_key: str | None = Header(default=None, alias=idempotency.HEADER),
):
    """Connexion à l'application par WhatsApp : la personne a envoyé au bot
    le message préparé par le lien de l'app. Le lien de connexion (ou le code,
    pour une version de l'app qui le tape encore) est envoyé par le backend à l'identité qui écrit, après la validation : il n'est jamais
    dans la réponse au service, ni dans la réponse gardée pour un message
    rejoué (qui ne renvoie rien). Voir `app_auth`."""
    issued: list[app_auth.Issued] = []

    def action(db) -> dict:
        try:
            issued.append(
                app_auth.issue_code_for_whatsapp(
                    db, start_token=payload.start_token, bsuid=actor.external_id, phone=payload.phone
                )
            )
        except app_auth.AuthError as error:
            raise HTTPException(status_code=error.http_status, detail={"code": error.code}) from error
        return {"status": "ok", "expires_at": issued[0].expires_at.isoformat()}

    try:
        result = _run_idempotent(request, response, actor, idempotency_key, payload.model_dump(mode="json"), action)
    except HTTPException as error:
        # La transaction de la clé est annulée : la trace d'une tentative sur
        # un numéro (autre numéro, numéro d'un autre compte) est écrite à part.
        code = error.detail.get("code") if isinstance(error.detail, dict) else None
        if code in ("phone_mismatch", "phone_conflict", "phone_uses_sms"):
            with SessionLocal() as db:
                account_id = ledger.account_id_for(db, ledger.WHATSAPP, actor.external_id)
                app_auth.record_event(db, "whatsapp_contact", code, account_id=account_id)
                db.commit()
        raise
    if issued and response.headers.get("Idempotent-Replayed") != "true":
        (proof,) = issued
        if proof.link_token is not None:
            link = app_auth.login_link(proof.link_token, payload.language)
            outcome = notify_whatsapp.send_login_link(actor.external_id, link, payload.language)
        else:
            outcome = notify_whatsapp.send_login_code(actor.external_id, proof.code, payload.language)
        with SessionLocal() as db:
            account_id = ledger.account_id_for(db, ledger.WHATSAPP, actor.external_id)
            app_auth.record_event(db, "code_issued", f"wa_{outcome.kind}"[:20], account_id=account_id)
            db.commit()
        return {**result, "sent": outcome.kind == "sent"}
    return result


@router.post("/api/bot/app-devices/{device_id}/not-me")
@terms_exempt
def app_device_not_me(device_id: int, actor: Actor = Depends(current_actor)):
    """« Ce n'est pas moi », appuyé sous l'alerte « Nouvel appareil » : le
    téléphone est coupé tout de suite, avec toutes ses sessions, et l'admin
    est prévenu. Seul le compte du téléphone peut le faire ; un second appui
    ne change rien. Voir `app_sessions.report_not_me`."""
    with SessionLocal() as db:
        account_id = ledger.account_id_for(db, actor.channel, actor.external_id)
        if account_id is None:
            raise HTTPException(status_code=404, detail={"code": "device_not_found"})
        try:
            device, revoked_now = app_sessions.report_not_me(db, account_id=account_id, device_id=device_id)
        except app_auth.AuthError as error:
            db.rollback()
            raise HTTPException(status_code=error.http_status, detail={"code": error.code})
        return {"status": "ok", "revoked": True, "already": not revoked_now}


@router.post("/api/bot/missions")
@needs_terms(conditions.CLIENT)
@open_to(ledger.TELEGRAM, ledger.WHATSAPP)
@idempotent
def create_bot_mission(
    payload: MissionCreatePayload,
    request: Request,
    response: Response,
    actor: Actor = Depends(current_actor),
    idempotency_key: str | None = Header(default=None, alias=idempotency.HEADER),
):
    """Crée la mission du client qui écrit (Telegram ou WhatsApp). Deux
    protections contre les doublons : `creation_key` (la même demande
    renvoyée, même par un autre message) et, pour WhatsApp, la clé
    d'idempotence du message (le même message rejoué rend la même réponse)."""

    destination = payload.destination

    def action(db) -> dict:
        try:
            mission, created = crud.add_mission(
                db,
                channel=actor.channel,
                client_external_id=actor.external_id,
                creation_key=payload.creation_key,
                service=payload.service,
                commune=payload.commune,
                currency=payload.currency,
                description=payload.description,
                urgent=payload.urgent,
                media=[(item.kind, item.id) for item in payload.media],
                destination_latitude=destination.latitude if destination is not None else None,
                destination_longitude=destination.longitude if destination is not None else None,
                destination_landmark=destination.landmark if destination is not None else None,
                sheet_version=payload.sheet_version,
                place_type=payload.place_type,
                specialty_code=payload.specialty_code,
                mode=payload.mode,
            )
        except crud.MissionRefused as refusal:
            raise HTTPException(status_code=refusal.http_status, detail={"code": refusal.code}) from refusal
        db.flush()
        # Un client hors Telegram ne reçoit que le nombre de prestataires
        # prévenus, jamais leurs identifiants Telegram.
        view = _for_channel(actor, _mission_view(db, mission, "client"))
        return jsonable_encoder({"status": "ok", "created": created, **view})

    fingerprint_body = payload.model_dump(mode="json")
    if payload.commune is None:
        fingerprint_body.pop("commune")
    if payload.place_type is None:
        fingerprint_body.pop("place_type")
    # Une demande sans spécialité (ni fiche) garde l'empreinte d'avant les
    # spécialités.
    for field in ("specialty_code", "mode", "sheet_version"):
        if fingerprint_body[field] is None:
            fingerprint_body.pop(field)
    return _run_idempotent(request, response, actor, idempotency_key, fingerprint_body, action)


def _mission_view(db, mission: BotMission, role: str, viewer_account_id: int | None = None) -> dict:
    """Mission telle qu'une personne autorisée la lit : état, argent, médias
    et, pour le client, les prestataires prévenus."""
    provider = profils.provider_profile(db, mission.provider_account_id)
    view = {
        "mission": {
            **_mission_to_dict(mission),
            # Nom du prestataire choisi, affiché au client (notation, suivi).
            "provider_name": provider.full_name if provider is not None else None,
            "media": [
                {"channel": item.channel, "kind": item.kind, "id": item.external_id}
                for item in crud.mission_media(db, mission.mission_id)
            ],
        },
        "money": ledger.mission_money_state(db, mission.mission_id),
        "diagnostic": diagnostic.mission_view(db, mission, role, viewer_account_id),
        "viewer_role": role,
    }
    if role in ("client", "admin"):
        alerted = crud.alerted_provider_account_ids(db, mission.mission_id)
        view["alerted_provider_count"] = len(alerted)
        view["alerted_provider_telegram_ids"] = [ledger.telegram_id_of(db, account_id) for account_id in alerted]
    return view


def _quote_refusal(error: Exception) -> HTTPException:
    """Refus d'un devis : code stable, et la ligne en cause quand il y en a une."""
    if isinstance(error, devis.QuoteRefused):
        detail = {"code": error.code}
        if error.line is not None:
            detail["line"] = error.line
        return HTTPException(status_code=422, detail=detail)
    if isinstance(error, (crud.MissionRefused, diagnostic.DiagnosticRefused)):
        return HTTPException(status_code=error.http_status, detail={"code": error.code})
    return HTTPException(status_code=409, detail={"code": str(error)})


def _quote_lines_input(lines: list[QuoteLinePayload]) -> list[dict]:
    return [line.model_dump() for line in lines]


def _quote_author_account(db, actor: Actor) -> int:
    # Le devis est au nom du compte de l'acteur, jamais d'un identifiant de
    # canal. Sans compte, il n'a pu être prévenu d'aucune mission.
    account_id = ledger.account_id_for(db, actor.channel, actor.external_id)
    if account_id is None:
        raise HTTPException(status_code=403, detail={"code": "provider_not_alerted"})
    return account_id


@router.post("/api/bot/quotes")
@needs_terms(conditions.PROVIDER)
@provider_action
def create_quote(payload: QuoteCreatePayload, actor: Actor = Depends(current_actor)):
    with SessionLocal() as db:
        provider_account_id = _quote_author_account(db, actor)
        try:
            quote = crud.create_quote(
                db,
                mission_id=payload.mission_id,
                provider_account_id=provider_account_id,
                lines=_quote_lines_input(payload.lines),
                currency=payload.currency,
                delay_hours=payload.delay_hours,
                message=payload.message,
                findings=payload.findings,
            )
        except ValueError as error:
            raise _quote_refusal(error) from error
        if quote is None:
            raise HTTPException(status_code=404, detail="mission_not_found")
        return {
            "status": "ok",
            "quote": _quote_to_dict(quote, db, for_provider=True),
            "mission": _mission_to_dict(db.get(BotMission, quote.mission_id)),
        }


@router.post("/api/bot/quotes/preview")
@terms_exempt
@provider_action
def preview_quote(payload: QuotePreviewPayload, actor: Actor = Depends(current_actor)):
    """Le devis calculé par le serveur, sans rien écrire : lignes, total,
    commission NexisHub et net à recevoir. L'écran « Vérifier le devis »
    l'affiche ; aucun canal ne fait ses propres calculs."""
    with SessionLocal() as db:
        provider_account_id = _quote_author_account(db, actor)
        try:
            preview = crud.preview_quote(db, payload.mission_id, provider_account_id, _quote_lines_input(payload.lines))
        except ValueError as error:
            raise _quote_refusal(error) from error
        if preview is None:
            raise HTTPException(status_code=404, detail={"code": "mission_not_found"})
        return {
            "status": "ok",
            "preview": {
                "mission_id": payload.mission_id,
                "lines": [_line_to_dict(line) for line in preview["lines"]],
                "provider_amounts": preview["amounts"],
                "valid_hours": int(devis.VALIDITY.total_seconds() // 3600),
            },
        }


@router.post("/api/bot/quotes/{quote_id}/revise")
@needs_terms(conditions.PROVIDER)
@provider_action
def revise_quote(quote_id: int, payload: QuoteContentPayload, actor: Actor = Depends(current_actor)):
    """Nouvelle version d'un devis pas encore accepté ni refusé, par son
    auteur. La version corrigée ne peut plus être acceptée."""
    with SessionLocal() as db:
        provider_account_id = _quote_author_account(db, actor)
        try:
            quote = crud.revise_quote(
                db,
                quote_id=quote_id,
                provider_account_id=provider_account_id,
                lines=_quote_lines_input(payload.lines),
                currency=payload.currency,
                delay_hours=payload.delay_hours,
                message=payload.message,
            )
        except ValueError as error:
            raise _quote_refusal(error) from error
        if quote is None:
            raise HTTPException(status_code=404, detail={"code": "quote_not_found"})
        return {
            "status": "ok",
            "quote": _quote_to_dict(quote, db, for_provider=True),
            "mission": _mission_to_dict(db.get(BotMission, quote.mission_id)),
        }


# Refus d'un avis : texte pour Telegram (inchangé), code stable pour les
# autres canaux.
_REVIEW_REFUSALS = (
    ("introuvable", "mission_not_found"),
    ("associé", "not_mission_client"),
    ("Aucun prestataire", "no_provider"),
    ("1 et 5", "invalid_rating"),
    ("déjà été évaluée", "already_reviewed"),
)


@router.post("/api/bot/reviews")
@terms_exempt
@open_to(ledger.TELEGRAM, ledger.WHATSAPP)
@idempotent
def create_review(
    payload: ReviewCreatePayload,
    request: Request,
    response: Response,
    actor: Actor = Depends(current_actor),
    idempotency_key: str | None = Header(default=None, alias=idempotency.HEADER),
):
    """Avis du client de la mission sur son prestataire, une fois par mission."""

    def action(db) -> dict:
        try:
            review = crud.create_review(
                db,
                mission_id=payload.mission_id,
                client_account_id=ledger.account_id_for(db, actor.channel, actor.external_id),
                rating=payload.rating,
                comment=payload.comment,
                client_telegram_id=actor.telegram_id if actor.channel == ledger.TELEGRAM else None,
            )
        except ValueError as exc:
            if actor.channel == ledger.TELEGRAM:
                raise HTTPException(status_code=400, detail=str(exc)) from exc
            code = next((code for words, code in _REVIEW_REFUSALS if words in str(exc)), "invalid_review")
            raise HTTPException(status_code=400, detail={"code": code}) from exc
        return jsonable_encoder(_for_channel(actor, {"status": "ok", "review": _review_to_dict(review)}))

    return _run_idempotent(request, response, actor, idempotency_key, payload.model_dump(), action)


# Identifiants Telegram : jamais montrés à un acteur d'un autre canal (un
# client WhatsApp n'a rien à faire du Telegram d'un prestataire).
_TELEGRAM_FIELDS = frozenset(
    {"telegram_id", "provider_telegram_id", "alerted_provider_telegram_ids", "requested_by_telegram_id", "client_telegram_id"}
)


def _for_channel(actor: Actor, body):
    """Réponse telle que le canal de l'acteur la reçoit."""
    if actor.channel == ledger.TELEGRAM:
        return body
    if isinstance(body, dict):
        return {key: _for_channel(actor, value) for key, value in body.items() if key not in _TELEGRAM_FIELDS}
    if isinstance(body, list):
        return [_for_channel(actor, value) for value in body]
    return body


def _quote_view(db, quote: BotQuote, *, for_provider: bool = False) -> dict:
    return {
        "status": "ok",
        "quote": _quote_to_dict(quote, db, for_provider=for_provider),
        "mission": _mission_to_dict(db.get(BotMission, quote.mission_id)),
    }


def _quote_decision(quote_id: int, request: Request, response: Response, actor: Actor, key: str | None, decide) -> dict:
    """Accepter ou refuser un devis, au nom du client de la mission. Écriture
    et clé d'idempotence (WhatsApp) validées ensemble ; rejouée, la décision
    rend la même réponse."""

    def action(db) -> dict:
        client_account_id = ledger.account_id_for(db, actor.channel, actor.external_id)
        if client_account_id is None:
            raise HTTPException(status_code=403, detail={"code": "not_mission_client"})
        try:
            quote = decide(db, quote_id, client_account_id)
        except ValueError as exc:
            status = 403 if str(exc) == "not_mission_client" else 409
            raise HTTPException(status_code=status, detail={"code": str(exc)}) from exc
        if quote is None:
            raise HTTPException(status_code=404, detail={"code": "quote_not_found"})
        return jsonable_encoder(_for_channel(actor, _quote_view(db, quote)))

    return _run_idempotent(request, response, actor, key, {}, action)


def _readable_quote(db, quote_id: int, actor: Actor) -> tuple[BotQuote, bool]:
    """Le devis, et si son lecteur en voit la commission et le net (auteur ou
    équipe). 404 pour toute personne étrangère au devis."""
    quote = db.get(BotQuote, quote_id)
    if quote is not None:
        if _is_admin(actor):
            return quote, True
        account_id = ledger.account_id_for(db, actor.channel, actor.external_id)
        mission = db.get(BotMission, quote.mission_id)
        if account_id is not None and account_id in (mission.client_account_id, quote.provider_account_id):
            return quote, account_id == quote.provider_account_id
    raise HTTPException(status_code=404, detail={"code": "quote_not_found"})


@router.get("/api/bot/quotes/{quote_id}")
@terms_exempt
@open_to(ledger.TELEGRAM, ledger.WHATSAPP)
def get_quote(quote_id: int, actor: Actor = Depends(current_actor)):
    """Lisible par le client de la mission et par l'auteur du devis (et
    l'admin) ; pour tout autre, le devis n'existe pas."""
    with SessionLocal() as db:
        quote, for_provider = _readable_quote(db, quote_id, actor)
        return _for_channel(actor, _quote_view(db, quote, for_provider=for_provider))


@router.get("/api/bot/quotes/{quote_id}/pdf")
@terms_exempt
@open_to(ledger.TELEGRAM, ledger.WHATSAPP)
def get_quote_pdf(quote_id: int, actor: Actor = Depends(current_actor)):
    """Le même devis en PDF, pour les mêmes personnes, dans la langue de qui
    le demande. Le document est le même pour les deux parties : ni commission,
    ni net, ni identité du client (backend/app/devis_pdf.py)."""
    with SessionLocal() as db:
        quote, _ = _readable_quote(db, quote_id, actor)
        lang = profils.language_of(db, ledger.account_id_for(db, actor.channel, actor.external_id))
        return Response(
            content=devis_pdf.quote_pdf(db, quote, lang),
            media_type="application/pdf",
            headers={
                "Content-Disposition": f'attachment; filename="{devis_pdf.file_name(quote)}"',
                "Cache-Control": "no-store",
                "X-Content-Type-Options": "nosniff",
            },
        )


@router.get("/api/bot/missions/{mission_id}/quotes")
@terms_exempt
@open_to(ledger.TELEGRAM, ledger.WHATSAPP)
def list_mission_quotes(mission_id: int, actor: Actor = Depends(current_actor)):
    """Devis d'une mission, pour son client (et l'admin) : ce que le client
    retrouve par « Mes demandes » même s'il a manqué la notification. Pour
    tout autre, la mission n'existe pas."""
    with SessionLocal() as db:
        mission = db.get(BotMission, mission_id)
        if mission is not None and not _is_admin(actor):
            account_id = ledger.account_id_for(db, actor.channel, actor.external_id)
            if account_id is None or mission.client_account_id != account_id:
                mission = None
        if mission is None:
            raise HTTPException(status_code=404, detail={"code": "mission_not_found"})
        return _for_channel(
            actor,
            {
                "status": "ok",
                "mission": _mission_to_dict(mission),
                "quotes": [_quote_to_dict(quote, db) for quote in crud.mission_quotes(db, mission_id)],
                # Ce que la spécialité demande, les offres de diagnostic
                # reçues et la réservation : le client choisit ici aussi.
                "diagnostic": diagnostic.mission_view(db, mission, "admin" if _is_admin(actor) else "client"),
                # L'avis du client, s'il en a laissé un : « Noter » n'est
                # proposé qu'une fois.
                "review": _review_to_dict(review) if (review := crud.mission_review(db, mission_id)) else None,
                # Paiement, décisions et propositions d'accord : ce que le
                # client peut encore faire pendant un litige.
                "money": ledger.mission_money_state(db, mission_id),
            },
        )


@router.post("/api/bot/quotes/{quote_id}/accept")
@needs_terms(conditions.CLIENT)
@open_to(ledger.TELEGRAM, ledger.WHATSAPP)
@idempotent
def accept_quote(
    quote_id: int,
    request: Request,
    response: Response,
    actor: Actor = Depends(current_actor),
    idempotency_key: str | None = Header(default=None, alias=idempotency.HEADER),
):
    return _quote_decision(quote_id, request, response, actor, idempotency_key, crud.decide_accept_quote)


@router.post("/api/bot/quotes/{quote_id}/reject")
@terms_exempt
@open_to(ledger.TELEGRAM, ledger.WHATSAPP)
@idempotent
def reject_quote(
    quote_id: int,
    request: Request,
    response: Response,
    actor: Actor = Depends(current_actor),
    idempotency_key: str | None = Header(default=None, alias=idempotency.HEADER),
):
    return _quote_decision(quote_id, request, response, actor, idempotency_key, crud.decide_reject_quote)


# --- Diagnostic avant devis (backend/app/diagnostic.py) ---------------------


def _diagnostic_refusal(error: diagnostic.DiagnosticRefused) -> HTTPException:
    return HTTPException(status_code=error.http_status, detail={"code": error.code})


@router.get("/api/me/provider-profile/diagnostic")
@terms_exempt
@provider_action
def get_my_diagnostic(actor: Actor = Depends(current_actor)):
    """Réglage du diagnostic du prestataire acteur, et le prix minimum."""
    with SessionLocal() as db:
        provider = _my_provider(db, actor)
        return {"status": "ok", "diagnostic": diagnostic.provider_choice_view(provider)}


@router.put("/api/me/provider-profile/diagnostic")
@needs_terms(conditions.PROVIDER)
@provider_action
def set_my_diagnostic(payload: DiagnosticChoicePayload, actor: Actor = Depends(current_actor)):
    """Diagnostic offert, ou payant à un prix en dollars (5 $ minimum), pour
    toutes les spécialités du prestataire. Journalisé ; une offre déjà
    envoyée garde son prix."""
    with SessionLocal() as db:
        provider = _my_provider(db, actor)
        try:
            provider = diagnostic.set_provider_choice(db, provider.account_id, payload.choice, payload.fee_usd)
            db.commit()
        except diagnostic.DiagnosticRefused as refusal:
            db.rollback()
            raise _diagnostic_refusal(refusal) from refusal
        return {"status": "ok", "diagnostic": diagnostic.provider_choice_view(provider)}


@router.post("/api/bot/missions/{mission_id}/diagnostic-offers")
@needs_terms(conditions.PROVIDER)
@provider_action
def create_diagnostic_offer(mission_id: int, actor: Actor = Depends(current_actor)):
    """Un prestataire prévenu répond « je fais le diagnostic », au prix de son
    réglage (offert ou payant). Le prix n'est jamais reçu du canal."""
    with SessionLocal() as db:
        provider_account_id = _quote_author_account(db, actor)
        try:
            offer = diagnostic.create_offer(db, mission_id, provider_account_id)
        except diagnostic.DiagnosticRefused as refusal:
            db.rollback()
            raise _diagnostic_refusal(refusal) from refusal
        return {
            "status": "ok",
            "offer": diagnostic.offer_view(db, offer),
            "mission": _mission_to_dict(db.get(BotMission, mission_id)),
        }


def _diagnostic_decision(request: Request, response: Response, actor: Actor, key: str | None, decide, body: dict | None = None) -> dict:
    """Geste du client de la mission sur le diagnostic. Écriture et clé
    d'idempotence (WhatsApp) validées ensemble ; rejoué, même réponse."""

    def action(db) -> dict:
        client_account_id = ledger.account_id_for(db, actor.channel, actor.external_id)
        if client_account_id is None:
            raise HTTPException(status_code=403, detail={"code": "not_mission_client"})
        try:
            mission = decide(db, client_account_id)
        except diagnostic.DiagnosticRefused as refusal:
            raise _diagnostic_refusal(refusal) from refusal
        except ledger.MoneyError as error:
            # Paiement du diagnostic refusé (solde, compte) : rien n'est écrit.
            raise HTTPException(status_code=error.http_status, detail={"code": error.code}) from error
        if mission is None:
            raise HTTPException(status_code=404, detail={"code": "diagnostic_offer_not_found"})
        db.flush()
        return jsonable_encoder(_for_channel(actor, {"status": "ok", **_mission_view(db, mission, "client")}))

    return _run_idempotent(request, response, actor, key, body or {}, action)


def _offer_mission(db, offer) -> BotMission | None:
    return db.get(BotMission, offer.mission_id) if offer is not None else None


@router.get("/api/bot/diagnostic-offers/{offer_id}")
@needs_terms(conditions.CLIENT)
@open_to(ledger.TELEGRAM, ledger.WHATSAPP)
def read_diagnostic_offer(offer_id: int, actor: Actor = Depends(current_actor)):
    """Une offre de diagnostic reçue par le client (prix figé, prestataire),
    pour l'écran « choisir et payer ». Celle d'un autre client : 404."""
    with SessionLocal() as db:
        client = ledger.account_id_for(db, actor.channel, actor.external_id)
        offer = diagnostic.offer_of_client(db, offer_id, client) if client is not None else None
        if offer is None:
            raise HTTPException(status_code=404, detail={"code": "diagnostic_offer_not_found"})
        view = {"status": "ok", "offer": diagnostic.offer_view(db, offer), **_mission_view(db, db.get(BotMission, offer.mission_id), "client")}
        return jsonable_encoder(_for_channel(actor, view))


@router.post("/api/bot/diagnostic-offers/{offer_id}/accept")
@needs_terms(conditions.CLIENT)
@open_to(ledger.TELEGRAM, ledger.WHATSAPP)
@idempotent
def accept_diagnostic_offer(
    offer_id: int,
    request: Request,
    response: Response,
    actor: Actor = Depends(current_actor),
    idempotency_key: str | None = Header(default=None, alias=idempotency.HEADER),
):
    """Le client choisit ce prestataire pour le diagnostic."""
    return _diagnostic_decision(
        request, response, actor, idempotency_key,
        lambda db, client: _offer_mission(db, diagnostic.decide_accept_offer(db, offer_id, client)),
    )


@router.post("/api/bot/diagnostic-offers/{offer_id}/pay")
@needs_terms(conditions.CLIENT)
@open_to(ledger.TELEGRAM, ledger.WHATSAPP)
@idempotent
def pay_diagnostic_offer(
    offer_id: int,
    payload: DiagnosticPayPayload,
    request: Request,
    response: Response,
    actor: Actor = Depends(current_actor),
    idempotency_key: str | None = Header(default=None, alias=idempotency.HEADER),
):
    """Le client choisit une offre de diagnostic payante en la payant depuis
    son portefeuille : réservation et paiement dans la même transaction."""
    return _diagnostic_decision(
        request, response, actor, idempotency_key,
        lambda db, client: _offer_mission(
            db, diagnostic.decide_accept_offer(db, offer_id, client, method=payload.method)
        ),
        body=payload.model_dump(),
    )


@router.post("/api/bot/diagnostic-offers/{offer_id}/payment-intents")
@needs_terms(conditions.CLIENT)
@open_to(ledger.TELEGRAM, ledger.WHATSAPP)
@idempotent
def create_diagnostic_payment_intent(
    offer_id: int,
    payload: DiagnosticIntentPayload,
    request: Request,
    response: Response,
    actor: Actor = Depends(current_actor),
    idempotency_key: str | None = Header(default=None, alias=idempotency.HEADER),
):
    """Paiement Mobile Money d'une offre de diagnostic payante : l'offre est
    choisie quand l'agrégateur confirme l'argent. Même idempotence que le
    paiement d'un devis (`create_payment_intent`)."""
    try:
        key = idempotency.check_key(idempotency_key, required=actor.channel != ledger.TELEGRAM)
    except idempotency.IdempotencyError as error:
        raise HTTPException(status_code=error.http_status, detail={"code": error.code}) from error
    with SessionLocal() as db:
        remember = None
        if key is not None:
            request_fingerprint = idempotency.fingerprint(
                route=f"{request.method} {request.scope['route'].path}",
                channel=actor.channel,
                actor_id=actor.external_id,
                path_params=dict(request.path_params),
                body=payload.model_dump(),
            )
            try:
                replay = idempotency.replay_of(db, channel=actor.channel, key=key, request_fingerprint=request_fingerprint)
            except idempotency.IdempotencyError as error:
                db.rollback()
                raise HTTPException(status_code=error.http_status, detail={"code": error.code}) from error
            if replay is not None:
                db.commit()  # rien écrit : libère le verrou de la clé
                response.headers["Idempotent-Replayed"] = "true"
                return _for_channel(actor, _intent_response(db, db.get(PaymentIntent, replay["intent_id"])))

            def remember(intent: PaymentIntent) -> None:
                idempotency.remember(
                    db, channel=actor.channel, key=key, request_fingerprint=request_fingerprint, body={"intent_id": intent.id}
                )

        client = ledger.account_id_for(db, actor.channel, actor.external_id)
        if client is None:
            raise HTTPException(status_code=404, detail={"code": "diagnostic_offer_not_found"})
        try:
            intent = mobile_money.create_diagnostic_intent(
                db, offer_id, phone=payload.phone, operator=payload.operator, client_account_id=client, also=remember
            )
        except ledger.MoneyError as error:
            db.rollback()
            raise HTTPException(status_code=error.http_status, detail={"code": error.code}) from error
        if intent is None:
            db.rollback()
            raise HTTPException(status_code=404, detail={"code": "diagnostic_offer_not_found"})
        return _for_channel(actor, _intent_response(db, intent))


@router.post("/api/bot/diagnostic-offers/{offer_id}/reject")
@terms_exempt
@open_to(ledger.TELEGRAM, ledger.WHATSAPP)
@idempotent
def reject_diagnostic_offer(
    offer_id: int,
    request: Request,
    response: Response,
    actor: Actor = Depends(current_actor),
    idempotency_key: str | None = Header(default=None, alias=idempotency.HEADER),
):
    """Le client écarte cette proposition de diagnostic."""
    return _diagnostic_decision(
        request, response, actor, idempotency_key,
        lambda db, client: _offer_mission(db, diagnostic.decide_reject_offer(db, offer_id, client)),
    )


@router.post("/api/bot/missions/{mission_id}/diagnostic/cancel")
@terms_exempt
@open_to(ledger.TELEGRAM, ledger.WHATSAPP)
@idempotent
def cancel_diagnostic(
    mission_id: int,
    payload: DiagnosticCancelPayload,
    request: Request,
    response: Response,
    actor: Actor = Depends(current_actor),
    idempotency_key: str | None = Header(default=None, alias=idempotency.HEADER),
):
    """Le client arrête la demande : sur place avant « je suis arrivé », ou
    une fois le diagnostic fait, tant qu'aucun devis n'est payé. Si ce qu'il
    a confirmé ne correspond plus : 409 `diagnostic_state_changed`."""
    return _diagnostic_decision(
        request, response, actor, idempotency_key,
        lambda db, client: diagnostic.cancel_by_client(db, mission_id, client, payload.outcome),
        body=payload.model_dump(),
    )


def _money_response(db, mission: BotMission) -> dict:
    return {
        "status": "ok",
        "mission": _mission_to_dict(mission),
        "money": ledger.mission_money_state(db, mission.mission_id),
    }


_NOT_YOURS = frozenset({"not_mission_client", "not_mission_provider", "not_mission_party", "mission_not_found"})


def _money_refusal(db, error: ledger.MoneyError) -> HTTPException:
    """Refus métier : code stable + état courant de la mission, que le bot
    recopie pour ne jamais afficher un état périmé."""
    # Id lu avant l'annulation : une mission créée par cette même demande
    # disparaît avec elle et l'objet n'est plus lisible ensuite.
    mission_id = error.mission.mission_id if error.mission is not None else None
    if error.code in _NOT_YOURS:
        # À qui n'est pas le client : rien de la mission (ni état, ni montants).
        mission_id = None
    db.rollback()
    detail = {"code": error.code}
    if mission_id is not None:
        mission = db.get(BotMission, mission_id)
        if mission is not None:
            detail["mission"] = _mission_to_dict(mission)
            detail["money"] = ledger.mission_money_state(db, mission.mission_id)
    return HTTPException(status_code=error.http_status, detail=detail)


def _money_call(operation):
    with SessionLocal() as db:
        try:
            mission = operation(db)
        except ledger.MoneyError as error:
            raise _money_refusal(db, error) from error
        return _money_response(db, mission)


@router.post("/api/bot/missions/{mission_id}/fund")
@needs_terms(conditions.CLIENT)
@open_to(ledger.TELEGRAM, ledger.WHATSAPP)
@idempotent
def fund_mission(
    mission_id: int,
    payload: FundPayload,
    request: Request,
    response: Response,
    actor: Actor = Depends(current_actor),
    idempotency_key: str | None = Header(default=None, alias=idempotency.HEADER),
):
    """Paiement par le wallet, sur le devis accepté. Le paiement et la clé
    d'idempotence (WhatsApp) sont validés ensemble ; un second appui (autre
    message) retrouve le même paiement (même référence) : jamais deux débits."""
    # Seul le wallet paie directement : un paiement Mobile Money n'existe que
    # confirmé par l'agrégateur (/payment-intents, CONCEPTION_MOBILE_MONEY.md).
    if payload.method != "wallet":
        raise HTTPException(status_code=400, detail={"code": "use_payment_intent"})

    def action(db) -> dict:
        try:
            mission = ledger.fund_mission(
                db,
                mission_id,
                method=payload.method,
                client_account_id=_actor_account(db, actor, missing="mission_not_found"),
                quote_id=payload.quote_id,
                commit=False,
            )
        except ledger.MoneyError as error:
            raise _for_channel_refusal(actor, _money_refusal(db, error)) from error
        return jsonable_encoder(_for_channel(actor, _money_response(db, mission)))

    return _run_idempotent(request, response, actor, idempotency_key, payload.model_dump(), action)


def _for_channel_refusal(actor: Actor, refusal: HTTPException) -> HTTPException:
    refusal.detail = jsonable_encoder(_for_channel(actor, refusal.detail))
    return refusal


def _intent_to_dict(intent: PaymentIntent) -> dict:
    return {
        "id": intent.id,
        "reference": intent.reference,
        "mission_id": intent.mission_id,
        "status": intent.status,
        "operator": intent.operator,
        "amount": str(intent.amount),
        "currency": intent.currency,
        "gateway_reference": intent.gateway_reference,
        "failure_reason": intent.failure_reason,
        "received_amount": str(intent.received_amount) if intent.received_amount is not None else None,
        "received_currency": intent.received_currency,
        "purpose": intent.purpose,
        "offer_id": intent.offer_id,
    }


def _destination_to_dict(destination: PayoutDestination) -> dict:
    return {
        "id": destination.id,
        "account_id": destination.account_id,
        "kind": destination.kind,
        "operator": destination.operator,
        "phone": destination.phone,
        "status": destination.status,
        "usable_after": destination.usable_after.isoformat() if destination.usable_after else None,
    }


def _payout_to_dict(payout: Payout) -> dict:
    return {
        "id": payout.id,
        "destination_id": payout.destination_id,
        "reference": payout.reference,
        "status": payout.status,
        "requested_by_telegram_id": payout.requested_by_telegram_id,
        "amount": str(payout.amount),
        "fee": str(payout.fee),
        "net": str(payout.amount - payout.fee),
        "currency": payout.currency,
        "operator": payout.operator,
        "phone": payout.phone,
        "needs_review_reason": payout.needs_review_reason,
        "failure_reason": payout.failure_reason,
    }


def _intent_response(db, intent: PaymentIntent) -> dict:
    mission = db.get(BotMission, intent.mission_id)
    view = {**_money_response(db, mission), "intent": _intent_to_dict(intent)}
    if intent.purpose == "diagnostic":
        # Paiement d'un diagnostic : son argent, pas celui du devis.
        view["diagnostic_money"] = ledger.diagnostic_money_state(db, mission.mission_id)
    return view


@router.post("/api/bot/missions/{mission_id}/payment-intents")
@needs_terms(conditions.CLIENT)
@open_to(ledger.TELEGRAM, ledger.WHATSAPP)
@idempotent
def create_payment_intent(
    mission_id: int,
    payload: PaymentIntentPayload,
    request: Request,
    response: Response,
    actor: Actor = Depends(current_actor),
    idempotency_key: str | None = Header(default=None, alias=idempotency.HEADER),
):
    """Ouvre l'intention de paiement Mobile Money (une seule ouverte par
    mission) et demande à l'agrégateur d'envoyer la demande au téléphone.

    L'appel à l'agrégateur a lieu après la transaction : la clé d'idempotence
    (WhatsApp) est validée avec l'intention, avant l'appel, et désigne cette
    intention. Un message rejoué ne relance donc jamais une demande : il rend
    l'état actuel de la même intention (`Idempotent-Replayed: true`)."""
    try:
        key = idempotency.check_key(idempotency_key, required=actor.channel != ledger.TELEGRAM)
    except idempotency.IdempotencyError as error:
        raise HTTPException(status_code=error.http_status, detail={"code": error.code}) from error
    with SessionLocal() as db:
        remember = None
        if key is not None:
            request_fingerprint = idempotency.fingerprint(
                route=f"{request.method} {request.scope['route'].path}",
                channel=actor.channel,
                actor_id=actor.external_id,
                path_params=dict(request.path_params),
                body=payload.model_dump(),
            )
            try:
                replay = idempotency.replay_of(db, channel=actor.channel, key=key, request_fingerprint=request_fingerprint)
            except idempotency.IdempotencyError as error:
                db.rollback()
                raise HTTPException(status_code=error.http_status, detail={"code": error.code}) from error
            if replay is not None:
                db.commit()  # rien écrit : libère le verrou de la clé
                response.headers["Idempotent-Replayed"] = "true"
                return _for_channel(actor, _intent_response(db, db.get(PaymentIntent, replay["intent_id"])))

            def remember(intent: PaymentIntent) -> None:
                idempotency.remember(
                    db, channel=actor.channel, key=key, request_fingerprint=request_fingerprint, body={"intent_id": intent.id}
                )

        try:
            intent = mobile_money.create_intent(
                db,
                mission_id,
                phone=payload.phone,
                operator=payload.operator,
                client_account_id=_actor_account(db, actor, missing="mission_not_found"),
                quote_id=payload.quote_id,
                also=remember,
            )
        except ledger.MoneyError as error:
            raise _for_channel_refusal(actor, _money_refusal(db, error)) from error
        return _for_channel(actor, _intent_response(db, intent))


def _payout_call(operation):
    with SessionLocal() as db:
        try:
            payout = operation(db)
        except ledger.MoneyError as error:
            db.rollback()
            raise HTTPException(status_code=error.http_status, detail={"code": error.code}) from error
        return {"status": "ok", "payout": _payout_to_dict(payout)}


@router.post("/api/bot/payouts")
@terms_exempt
def request_payout(payload: PayoutPayload, actor: Actor = Depends(current_actor)):
    return _payout_call(
        lambda db: mobile_money.request_payout(
            db,
            # Sans compte, il n'y a pas de solde à retirer.
            account_id=_actor_account(db, actor, missing="insufficient_balance", http_status=409),
            amount=payload.amount,
            currency=payload.currency,
            destination_id=payload.destination_id,
        )
    )


def _destination_call(operation):
    with SessionLocal() as db:
        try:
            destination = operation(db)
        except ledger.MoneyError as error:
            db.rollback()
            raise HTTPException(status_code=error.http_status, detail={"code": error.code}) from error
        return {"status": "ok", "destination": _destination_to_dict(destination)}


@router.get("/api/bot/payout-destinations")
@terms_exempt
def list_payout_destinations(actor: Actor = Depends(current_actor)):
    """Numéros de retrait enregistrés par la personne."""
    with SessionLocal() as db:
        account_id = ledger.account_id_for(db, actor.channel, actor.external_id)
        found = destinations.active_destinations(db, account_id) if account_id is not None else []
        return {"status": "ok", "destinations": [_destination_to_dict(destination) for destination in found]}


@router.post("/api/bot/payout-destinations")
@terms_exempt
def add_payout_destination(payload: PayoutDestinationPayload, actor: Actor = Depends(current_actor)):
    """Le tout premier numéro de retrait seulement : ajouter un autre numéro
    ou en retirer un se fait dans l'application (`destination_change_in_app`)."""
    return _destination_call(
        lambda db: destinations.add_destination(
            db,
            # Sans compte, il n'y a pas d'argent à retirer.
            account_id=_actor_account(db, actor, missing="insufficient_balance", http_status=409),
            operator=payload.operator,
            phone=payload.phone,
            first_only=True,
        )
    )


@router.get("/api/bot/payouts")
@terms_exempt
def list_payouts(status: str = "awaiting_approval", limit: int = 20, actor: Actor = Depends(current_actor)):
    # Téléphones des prestataires : réservé à l'admin.
    _require_admin(actor)
    with SessionLocal() as db:
        payouts = db.query(Payout).filter(Payout.status == status).order_by(Payout.id).limit(min(limit, 50)).all()
        return {"status": "ok", "payouts": [_payout_to_dict(payout) for payout in payouts]}


def _require_admin(actor: Actor) -> int:
    """Décisions d'argent et de vérification réservées aux admins de Nexis
    Hub (rôle enregistré en base, `backend.app.admins`), qui agissent depuis
    Telegram. Le bot le vérifie déjà ; le backend le revérifie pour qu'une
    erreur côté bot ne suffise jamais à valider un retrait ou trancher un
    litige. Sans rôle donné, personne n'est admin. Renvoie l'identifiant
    Telegram de l'admin, pour l'audit."""
    if not _is_admin(actor):
        raise HTTPException(status_code=403, detail={"code": "not_admin"})
    return actor.telegram_id


def _is_admin(actor: Actor) -> bool:
    if actor.channel != ledger.TELEGRAM:
        return False
    with SessionLocal() as db:
        return admins.is_admin_telegram(db, actor.external_id)


class WhatsAppContestDecisionPayload(BaseModel):
    decision: Literal["confirmed", "rejected"]
    reason: str = Field(max_length=admins.MAX_REASON_LENGTH)


@router.get("/api/bot/admin/whatsapp-recoveries/{case_id}")
@terms_exempt
def admin_whatsapp_recovery(case_id: int, actor: Actor = Depends(current_actor)):
    _require_admin(actor)
    with SessionLocal() as db:
        case = whatsapp_recovery.review_details(db, case_id)
        if case is None:
            raise HTTPException(status_code=404, detail={"code": "recovery_not_found"})
        return {"status": "ok", "case": case}


@router.get("/api/bot/admin/whatsapp-links/{link_id}/contest")
@terms_exempt
def admin_whatsapp_contest(link_id: int, actor: Actor = Depends(current_actor)):
    _require_admin(actor)
    with SessionLocal() as db:
        try:
            return {"status": "ok", "contest": whatsapp_links.review_details(db, link_id)}
        except whatsapp_links.ReviewError as error:
            raise HTTPException(status_code=error.status, detail={"code": error.code}) from error


@router.post("/api/bot/admin/whatsapp-links/{link_id}/contest")
@terms_exempt
def admin_decide_whatsapp_contest(
    link_id: int, payload: WhatsAppContestDecisionPayload, actor: Actor = Depends(current_actor)
):
    with SessionLocal() as db:
        try:
            changed = whatsapp_links.decide_contest(db, link_id, actor.telegram_id, payload.decision, payload.reason)
        except whatsapp_links.ReviewError as error:
            raise HTTPException(status_code=error.status, detail={"code": error.code}) from error
        db.commit()
    return {"status": "ok", "changed": changed}


@router.get("/api/bot/admin/me")
@terms_exempt
def admin_me(actor: Actor = Depends(current_actor)):
    """La personne qui écrit au bot est-elle admin ? Le bot n'a aucune liste
    locale : il demande au backend à chaque écran admin."""
    return {"status": "ok", "admin": _is_admin(actor)}


@router.get("/api/bot/admins")
@terms_exempt
def admin_list():
    """Identifiants Telegram des admins, pour que le bot les prévienne (nouveau
    prestataire à vérifier). Route réservée au canal Telegram."""
    with SessionLocal() as db:
        return {"status": "ok", "admins": admins.admin_telegram_ids(db)}


class AppDevicesRevokePayload(BaseModel):
    telegram_id: int


@router.post("/api/bot/admin/app-devices/revoke")
@terms_exempt
def admin_revoke_app_devices(payload: AppDevicesRevokePayload, actor: Actor = Depends(current_actor)):
    """L'admin coupe tous les téléphones de l'application d'une personne,
    désignée par son identifiant Telegram (téléphone volé, compte suspect).
    Elle devra se reconnecter par code ; son argent ne bouge pas."""
    _require_admin(actor)
    with SessionLocal() as db:
        account_id = ledger.account_id_for(db, ledger.TELEGRAM, payload.telegram_id)
        if account_id is None:
            raise HTTPException(status_code=404, detail={"code": "account_not_found"})
        revoked = app_sessions.revoke_all_devices(db, account_id)
        return {"status": "ok", "revoked": revoked}


@router.get("/api/bot/admin/money-switches")
@terms_exempt
def money_switches(actor: Actor = Depends(current_actor)):
    """État des interrupteurs d'arrêt Mobile Money (`backend.app.interrupteurs`)."""
    _require_admin(actor)
    with SessionLocal() as db:
        return {"status": "ok", "switches": interrupteurs.state(db)}


@router.post("/api/bot/admin/money-switches/{name}")
@terms_exempt
def set_money_switch(name: str, payload: MoneySwitchPayload, actor: Actor = Depends(current_actor)):
    """Un admin coupe ou rouvre les encaissements (`collections`) ou les
    versements (`payouts`), avec une raison gardée au journal."""
    admin_telegram_id = _require_admin(actor)
    with SessionLocal() as db:
        try:
            _, changed = interrupteurs.switch(
                db, name, open=payload.open, reason=payload.reason, source="bot", by_telegram_id=admin_telegram_id
            )
        except ledger.MoneyError as error:
            db.rollback()
            raise HTTPException(status_code=error.http_status, detail={"code": error.code}) from error
        return {"status": "ok", "changed": changed, "switches": interrupteurs.state(db)}


@router.post("/api/bot/payouts/{payout_id}/approve")
@terms_exempt
def approve_payout(payout_id: int, payload: PayoutDecisionPayload, actor: Actor = Depends(current_actor)):
    admin_telegram_id = _require_admin(actor)
    return _payout_call(lambda db: mobile_money.approve_payout(db, payout_id, admin_telegram_id))


@router.post("/api/bot/payouts/{payout_id}/reject")
@terms_exempt
def reject_payout(payout_id: int, payload: PayoutDecisionPayload, actor: Actor = Depends(current_actor)):
    admin_telegram_id = _require_admin(actor)
    return _payout_call(lambda db: mobile_money.reject_payout(db, payout_id, admin_telegram_id, payload.reason))


@router.get("/api/bot/payment-intents/mismatches")
@terms_exempt
def list_payment_mismatches(limit: int = 20, actor: Actor = Depends(current_actor)):
    # Téléphone et identifiant du client : réservé à l'admin.
    _require_admin(actor)
    with SessionLocal() as db:
        intents = mobile_money.list_mismatches(db, limit)
        return {
            "status": "ok",
            "intents": [
                {
                    **_intent_to_dict(intent),
                    "phone": intent.phone,
                    "client_account_id": intent.account_id,
                    "client_telegram_id": ledger.telegram_id_of(db, intent.account_id),
                }
                for intent in intents
            ],
        }


# Après /mismatches : sinon « mismatches » serait lu comme un numéro.
@router.get("/api/bot/payment-intents/{intent_id}")
@terms_exempt
@open_to(ledger.TELEGRAM, ledger.WHATSAPP)
def get_payment_intent(intent_id: int, actor: Actor = Depends(current_actor)):
    """État d'un paiement Mobile Money, tel que le backend le connaît (le
    webhook de l'agrégateur et la vérification de secours le tiennent à
    jour). Lisible par le client qui paie et par l'admin ; pour tout autre,
    le paiement n'existe pas."""
    with SessionLocal() as db:
        intent = _payer_intent(db, actor, intent_id)
        return _for_channel(actor, _intent_response(db, intent))


def _payer_intent(db, actor: Actor, intent_id: int) -> PaymentIntent:
    """Le paiement Mobile Money, s'il est celui de la personne qui paie ou
    si un admin le demande. Pour tout autre : 404, comme un numéro inconnu
    (on ne confirme pas qu'un paiement existe)."""
    intent = db.get(PaymentIntent, intent_id)
    if intent is not None and not _is_admin(actor):
        if intent.account_id is None or intent.account_id != ledger.account_id_for(db, actor.channel, actor.external_id):
            intent = None
    if intent is None:
        raise HTTPException(status_code=404, detail={"code": "intent_not_found"})
    return intent


@router.post("/api/bot/payment-intents/{intent_id}/refresh")
@terms_exempt
def refresh_payment_intent(intent_id: int, actor: Actor = Depends(current_actor)):
    """« Vérifier le paiement » : relit le statut chez l'agrégateur. Seuls
    le client qui paie et l'admin le demandent ; personne d'autre ne
    déclenche un appel à l'agrégateur ni ne lit le paiement."""
    with SessionLocal() as db:
        _payer_intent(db, actor, intent_id)
        try:
            # Même chemin que le webhook et la vérification de secours : le
            # changement de statut écrit les notifications avec lui.
            mobile_money.refresh_intent(db, intent_id)
        except ledger.MoneyError as error:
            raise _money_refusal(db, error) from error
        return _for_channel(actor, _intent_response(db, db.get(PaymentIntent, intent_id)))


@router.post("/api/bot/payment-intents/{intent_id}/resolve-mismatch")
@terms_exempt
def resolve_payment_mismatch(intent_id: int, payload: MismatchDecisionPayload, actor: Actor = Depends(current_actor)):
    """Le client (et le prestataire si la mission est payée) est prévenu par
    des notifications écrites avec la décision, envoyées après la réponse."""
    admin_telegram_id = _require_admin(actor)
    with SessionLocal() as db:
        try:
            intent, _ = mobile_money.resolve_mismatch(db, intent_id, admin_telegram_id, payload.decision)
        except ledger.MoneyError as error:
            raise HTTPException(status_code=error.http_status, detail={"code": error.code}) from error
        return _intent_response(db, intent)


def _webhook_target(db, gateway_name: str, notice) -> tuple[PaymentIntent | None, Payout | None]:
    """Intention ou retrait que désigne un webhook : par notre référence
    d'abord (connue dès la demande, même si l'agrégateur n'a jamais répondu),
    sinon par la sienne."""
    for column, value in (("reference", notice.reference), ("gateway_reference", notice.gateway_reference)):
        if not value:
            continue
        filters = {"gateway": gateway_name, column: value}
        intent = db.query(PaymentIntent).filter_by(**filters).one_or_none()
        payout = db.query(Payout).filter_by(**filters).one_or_none()
        if intent is not None or payout is not None:
            return intent, payout
    return None, None


# Une confirmation d'agrégateur tient en quelques Ko. Au-delà : 413, avant
# même la vérification de signature.
MAX_PAYMENT_WEBHOOK_BYTES = 64 * 1024


@app.post("/api/payments/webhook/{gateway_name}")
async def payment_webhook(gateway_name: str, request: Request):
    """Confirmation de l'agrégateur. Hors clé API (c'est l'agrégateur qui
    appelle) : signature vérifiée, puis statut toujours relu chez lui avant de
    bouger quoi que ce soit (`refresh_intent` / `refresh_payout`)."""
    gateway = payment_gateway.get_gateway()
    if gateway_name != gateway.name:
        raise HTTPException(status_code=404, detail={"code": "unknown_gateway"})
    try:
        notice = gateway.verify_webhook(request.headers, await _bounded_body(request, MAX_PAYMENT_WEBHOOK_BYTES))
    except payment_gateway.InvalidWebhook as error:
        raise HTTPException(status_code=401, detail={"code": "invalid_signature"}) from error
    with SessionLocal() as db:
        intent, payout = _webhook_target(db, gateway.name, notice)
        if intent is not None:
            mobile_money.refresh_intent(db, intent.id)
        elif payout is not None:
            mobile_money.refresh_payout(db, payout.id)
        else:
            return {"status": "ignored"}
    return {"status": "ok"}


# --- Arrivée confirmée (backend.app.presence) ---------------------------------
# Plus de route « démarrer » : une mission démarre quand l'arrivée du
# prestataire est confirmée par le client ou par le code de présence.


class PresenceCodePayload(BaseModel):
    code: str = Field(max_length=20)


def _presence_call(operation, actor_role: str):
    """Les messages de l'arrivée (question au client, mission démarrée,
    « pas encore », « ce n'est pas lui », code bloqué) sont des notifications
    écrites par `presence` avec la décision : celui qui vient d'agir voit la
    réponse dans son canal, l'autre partie est prévenue."""
    with SessionLocal() as db:
        try:
            result = operation(db)
        except presence.PresenceCodeRefused as error:
            refusal = _money_refusal(db, error)
            refusal.detail["attempts_left"] = error.attempts_left
            raise refusal from error
        except ledger.MoneyError as error:
            raise _money_refusal(db, error) from error
        mission = db.get(BotMission, result.mission.mission_id)
        return {
            **_money_response(db, mission),
            "presence": presence.presence_state(db, mission, actor_role),
            "client_asked": result.client_asked,
        }


def _provider_account(db, actor: Actor) -> int:
    return _actor_account(db, actor, missing="not_mission_provider", http_status=403)


def _client_account(db, actor: Actor) -> int:
    return _actor_account(db, actor, missing="not_mission_client", http_status=403)


@router.post("/api/bot/missions/{mission_id}/presence/arrived")
@terms_exempt
@provider_action
def declare_arrival(mission_id: int, actor: Actor = Depends(current_actor)):
    return _presence_call(lambda db: presence.declare_arrival(db, mission_id, _provider_account(db, actor)), "provider")


@router.post("/api/bot/missions/{mission_id}/presence/code")
@terms_exempt
@provider_action
def confirm_presence_by_code(
    mission_id: int, payload: PresenceCodePayload, actor: Actor = Depends(current_actor)
):
    return _presence_call(
        lambda db: presence.confirm_by_code(db, mission_id, _provider_account(db, actor), payload.code), "provider"
    )


def _client_money_action(request: Request, response: Response, actor: Actor, key: str | None, body: dict, operation, view):
    """Action du client sur sa mission (arrivée, fin, litige), au nom de
    l'acteur. La décision, ses notifications et la clé d'idempotence
    (WhatsApp) sont validées ensemble ; rejouée, elle rend la même réponse.
    Refus : code stable et état de la mission, jamais à qui n'en est pas le
    client."""

    def action(db) -> dict:
        try:
            result = operation(db)
        except ledger.MoneyError as error:
            raise _for_channel_refusal(actor, _money_refusal(db, error)) from error
        return jsonable_encoder(_for_channel(actor, view(db, result)))

    return _run_idempotent(request, response, actor, key, body, action)


def _client_presence_view(db, result) -> dict:
    mission = db.get(BotMission, result.mission.mission_id)
    return {
        **_money_response(db, mission),
        "presence": presence.presence_state(db, mission, "client"),
        "client_asked": result.client_asked,
    }


@router.post("/api/bot/missions/{mission_id}/presence/confirm")
@terms_exempt
@open_to(ledger.TELEGRAM, ledger.WHATSAPP)
@idempotent
def confirm_presence_by_client(
    mission_id: int,
    request: Request,
    response: Response,
    actor: Actor = Depends(current_actor),
    idempotency_key: str | None = Header(default=None, alias=idempotency.HEADER),
):
    return _client_money_action(
        request, response, actor, idempotency_key, {},
        lambda db: presence.confirm_by_client(db, mission_id, _client_account(db, actor)),
        _client_presence_view,
    )  # fmt: skip


@router.post("/api/bot/missions/{mission_id}/presence/not-yet")
@terms_exempt
@open_to(ledger.TELEGRAM, ledger.WHATSAPP)
@idempotent
def presence_not_yet(
    mission_id: int,
    request: Request,
    response: Response,
    actor: Actor = Depends(current_actor),
    idempotency_key: str | None = Header(default=None, alias=idempotency.HEADER),
):
    return _client_money_action(
        request, response, actor, idempotency_key, {},
        lambda db: presence.answer_not_yet(db, mission_id, _client_account(db, actor)),
        _client_presence_view,
    )  # fmt: skip


@router.post("/api/bot/missions/{mission_id}/presence/wrong-person")
@terms_exempt
@open_to(ledger.TELEGRAM, ledger.WHATSAPP)
@idempotent
def presence_wrong_person(
    mission_id: int,
    request: Request,
    response: Response,
    actor: Actor = Depends(current_actor),
    idempotency_key: str | None = Header(default=None, alias=idempotency.HEADER),
):
    return _client_money_action(
        request, response, actor, idempotency_key, {},
        lambda db: presence.report_wrong_person(db, mission_id, _client_account(db, actor)),
        _client_presence_view,
    )  # fmt: skip


@router.get("/api/bot/missions/{mission_id}/presence")
@terms_exempt
@open_to(ledger.TELEGRAM, ledger.WHATSAPP)
def get_presence(mission_id: int, actor: Actor = Depends(current_actor)):
    """État de l'arrivée. Le code de présence n'est donné qu'au client de la
    mission ; pour qui n'est ni client, ni prestataire choisi, ni admin : 404,
    comme un numéro inconnu."""
    with SessionLocal() as db:
        mission = db.get(BotMission, mission_id)
        role = None
        if mission is not None:
            account_id = ledger.account_id_for(db, actor.channel, actor.external_id)
            role = presence.viewer_role(db, mission, account_id, _is_admin(actor))
        if role is None:
            raise HTTPException(status_code=404, detail={"code": "mission_not_found"})
        try:
            state = presence.presence_state(db, mission, role)
        except ledger.MoneyError as error:
            raise HTTPException(status_code=error.http_status, detail={"code": error.code}) from error
        return {"status": "ok", "mission_id": mission_id, "presence": state}


@router.post("/api/bot/missions/{mission_id}/finish")
@terms_exempt
@provider_action
def finish_mission(mission_id: int, actor: Actor = Depends(current_actor)):
    return _money_call(
        lambda db: ledger.finish_mission(db, mission_id, _actor_account(db, actor, missing="not_mission_provider", http_status=403))
    )


@router.post("/api/bot/missions/{mission_id}/confirm")
@terms_exempt
@open_to(ledger.TELEGRAM, ledger.WHATSAPP)
@idempotent
def confirm_mission(
    mission_id: int,
    request: Request,
    response: Response,
    actor: Actor = Depends(current_actor),
    idempotency_key: str | None = Header(default=None, alias=idempotency.HEADER),
):
    """Le client confirme la fin : le prestataire est payé, une seule fois
    (la libération est une phase unique du registre)."""
    return _client_money_action(
        request, response, actor, idempotency_key, {},
        lambda db: ledger.confirm_completion(db, mission_id, _client_account(db, actor)),
        _money_response,
    )  # fmt: skip


@router.post("/api/bot/missions/{mission_id}/dispute")
@terms_exempt
@open_to(ledger.TELEGRAM, ledger.WHATSAPP)
@idempotent
def open_dispute(
    mission_id: int,
    payload: DisputeOpenPayload,
    request: Request,
    response: Response,
    actor: Actor = Depends(current_actor),
    idempotency_key: str | None = Header(default=None, alias=idempotency.HEADER),
):
    """Le client signale un problème : les fonds sont gelés jusqu'à la
    décision de l'équipe."""
    return _client_money_action(
        request, response, actor, idempotency_key, payload.model_dump(),
        lambda db: ledger.open_dispute(db, mission_id, _client_account(db, actor), payload.reason),
        _money_response,
    )  # fmt: skip


@router.post("/api/bot/missions/{mission_id}/dispute/decide")
@terms_exempt
def decide_dispute(mission_id: int, payload: DisputeDecidePayload, actor: Actor = Depends(current_actor)):
    """Décision de Nexis Hub : la première est exécutée 3 jours plus tard sauf
    contestation ; la révision d'une décision contestée, prise par une autre
    personne, est exécutée tout de suite (ledger.decide_dispute). Le client et
    le prestataire sont prévenus par des notifications écrites avec la
    décision : une seule fois, même si la demande est rejouée."""
    admin_telegram_id = _require_admin(actor)
    return _money_call(
        lambda db: ledger.decide_dispute(
            db,
            mission_id,
            decision=payload.decision,
            # Le compte de la personne qui décide : c'est lui que la révision compare.
            admin_account_id=_actor_account(db, actor, create=True),
            admin_telegram_id=admin_telegram_id,
            provider_percentage=payload.provider_percentage,
        )
    )


@router.post("/api/bot/missions/{mission_id}/dispute/contest")
@terms_exempt
@open_to(ledger.TELEGRAM, ledger.WHATSAPP)
@idempotent
def contest_dispute(
    mission_id: int,
    payload: DisputeContestPayload,
    request: Request,
    response: Response,
    actor: Actor = Depends(current_actor),
    idempotency_key: str | None = Header(default=None, alias=idempotency.HEADER),
):
    """Le client ou le prestataire conteste la première décision, avant son
    exécution. L'autre partie et l'admin sont prévenus une fois. Sur
    WhatsApp, seul le client peut écrire (les prestataires n'y sont pas)."""
    return _client_money_action(
        request, response, actor, idempotency_key, payload.model_dump(),
        lambda db: ledger.contest_dispute_decision(
            db, mission_id, _actor_account(db, actor, missing="not_mission_party", http_status=403), payload.reason
        ),
        _money_response,
    )  # fmt: skip


@router.post("/api/bot/missions/{mission_id}/dispute/offers")
@terms_exempt
@open_to(ledger.TELEGRAM, ledger.WHATSAPP)
@idempotent
def propose_dispute_settlement(
    mission_id: int,
    payload: DisputeOfferPayload,
    request: Request,
    response: Response,
    actor: Actor = Depends(current_actor),
    idempotency_key: str | None = Header(default=None, alias=idempotency.HEADER),
):
    """Le client propose un accord amiable (ledger.propose_dispute_settlement).
    Le prestataire est prévenu une fois, avec les boutons pour répondre."""
    return _client_money_action(
        request, response, actor, idempotency_key, payload.model_dump(),
        lambda db: ledger.propose_dispute_settlement(
            db,
            mission_id,
            _client_account(db, actor),
            kind=payload.kind,
            provider_percentage=payload.provider_percentage,
        ),
        _money_response,
    )  # fmt: skip


@router.post("/api/bot/missions/{mission_id}/dispute/offers/{offer_id}/accept")
@terms_exempt
@provider_action
def accept_dispute_settlement(mission_id: int, offer_id: int, actor: Actor = Depends(current_actor)):
    """Le prestataire accepte : le prestataire repasse, ou le règlement est
    écrit tout de suite. Le client et Nexis Hub sont prévenus une fois."""
    return _money_call(
        lambda db: ledger.accept_dispute_settlement(
            db, mission_id, offer_id, _actor_account(db, actor, missing="offer_not_for_you", http_status=403)
        )
    )


@router.post("/api/bot/missions/{mission_id}/dispute/offers/{offer_id}/decline")
@terms_exempt
@provider_action
def decline_dispute_settlement(mission_id: int, offer_id: int, actor: Actor = Depends(current_actor)):
    """Le prestataire refuse : le litige continue. Le client est prévenu une fois."""
    return _money_call(
        lambda db: ledger.decline_dispute_settlement(
            db, mission_id, offer_id, _actor_account(db, actor, missing="offer_not_for_you", http_status=403)
        )
    )


@router.get("/api/bot/missions/{mission_id}")
@terms_exempt
def get_mission(mission_id: int, actor: Actor = Depends(current_actor)):
    """Lisible par le client, le prestataire concerné, un prestataire prévenu
    et l'admin. Pour tout autre, la mission n'existe pas (même réponse qu'un
    numéro inconnu : on ne confirme pas son existence)."""
    with SessionLocal() as db:
        mission = db.get(BotMission, mission_id)
        role = None
        account_id = None
        if mission is not None:
            if _is_admin(actor):
                role = "admin"
            else:
                account_id = ledger.account_id_for(db, actor.channel, actor.external_id)
                role = crud.mission_viewer_role(db, mission, account_id)
        if role is None:
            raise HTTPException(status_code=404, detail={"code": "mission_not_found"})
        return {"status": "ok", **_mission_view(db, mission, role, account_id)}


@router.get("/api/bot/missions/{mission_id}/destination")
@terms_exempt
def get_mission_destination(mission_id: int, actor: Actor = Depends(current_actor)):
    """Lieu exact de la mission, à part du reste de la mission : le client et
    l'admin le lisent toujours, le prestataire choisi seulement une fois la
    mission payée et tant qu'il doit s'y rendre ou y travailler
    (`crud.destination_access`). Pour qui ne lit pas la mission : 404, comme
    un numéro inconnu ; pour qui la lit sans avoir encore droit au lieu :
    `destination_not_available` (403)."""
    with SessionLocal() as db:
        mission = db.get(BotMission, mission_id)
        access = "hidden"
        if mission is not None:
            account_id = None if _is_admin(actor) else ledger.account_id_for(db, actor.channel, actor.external_id)
            access = crud.destination_access(db, mission, account_id, is_admin=_is_admin(actor))
        if access == "hidden":
            raise HTTPException(status_code=404, detail={"code": "mission_not_found"})
        if access != "granted":
            raise HTTPException(status_code=403, detail={"code": "destination_not_available"})
        if mission.destination_latitude is None:
            # Mission créée avant le lieu exact : seule la commune est connue.
            raise HTTPException(status_code=404, detail={"code": "destination_unknown"})
        return {
            "status": "ok",
            "mission_id": mission.mission_id,
            "destination": {
                "latitude": mission.destination_latitude,
                "longitude": mission.destination_longitude,
                "landmark": mission.destination_landmark,
            },
        }


@router.get("/api/me/missions")
@terms_exempt
@open_to(ledger.TELEGRAM, ledger.WHATSAPP)
def my_missions(role: str = "client", limit: int = 20, actor: Actor = Depends(current_actor)):
    """Missions de l'acteur : celles qu'il a commandées (`client`) ou qui lui
    sont confiées (`provider`)."""
    if role not in ("client", "provider"):
        raise HTTPException(status_code=400, detail={"code": "invalid_role"})
    if role == "provider" and actor.channel not in PROVIDER_CHANNELS:
        raise HTTPException(status_code=403, detail={"code": "provider_channel_forbidden"})
    limit = max(1, min(limit, 50))
    with SessionLocal() as db:
        account_id = ledger.account_id_for(db, actor.channel, actor.external_id)
        if account_id is None:
            return {"status": "ok", "missions": []}
        missions = (crud.client_missions if role == "client" else crud.provider_missions)(db, account_id, limit)
        return {"status": "ok", "missions": [_listed_mission(db, mission) for mission in missions]}


def _listed_mission(db, mission: BotMission, admin: bool = False) -> dict:
    """Mission d'une liste, avec les noms affichés par les canaux et ses
    décisions de litige (détail interne à Nexis Hub seulement pour l'admin)."""
    client = profils.client_profile(db, mission.client_account_id)
    provider = profils.provider_profile(db, mission.provider_account_id)
    return {
        **_mission_to_dict(mission),
        "client_name": client.first_name if client is not None else None,
        "provider_name": provider.full_name if provider is not None else None,
        # Un diagnostic a été réservé : le client peut le suivre (annuler
        # avant l'arrivée, ne pas poursuivre après).
        "diagnostic_booked": diagnostic.booking(db, mission.mission_id) is not None,
        "dispute_decisions": [
            _admin_decision(decision) if admin else ledger.dispute_decision_view(decision)
            for decision in ledger.dispute_decisions(db, mission.mission_id)
        ],
    }


def _admin_decision(decision) -> dict:
    """Décision de litige vue par l'admin : avec qui l'a prise (la révision
    doit venir d'une autre personne) et la raison de la contestation."""
    return {
        **ledger.dispute_decision_view(decision),
        "decided_by_telegram_id": decision.decided_by_telegram_id,
        "contest_reason": decision.contest_reason,
    }


@router.get("/api/admin/missions")
@terms_exempt
def admin_list_missions(status: str | None = None, limit: int = 10, actor: Actor = Depends(current_actor)):
    _require_admin(actor)
    with SessionLocal() as db:
        missions = crud.admin_missions(db, status=status, limit=max(1, min(limit, 50)))
        return {"status": "ok", "missions": [_listed_mission(db, mission, admin=True) for mission in missions]}


@router.get("/api/admin/stats")
@terms_exempt
def admin_stats(actor: Actor = Depends(current_actor)):
    _require_admin(actor)
    with SessionLocal() as db:
        return {
            "status": "ok",
            "stats": {
                **crud.mission_stats(db),
                **profils.profile_counts(db),
                "pending_services": crud.pending_service_request_count(db),
                "pending_client_requests": crud.pending_client_request_count(db),
                "pending_service_additions": profils.pending_service_addition_count(db),
            },
        }


@router.get("/api/admin/clients")
@terms_exempt
def admin_list_clients(limit: int = 20, actor: Actor = Depends(current_actor)):
    _require_admin(actor)
    with SessionLocal() as db:
        return {
            "status": "ok",
            "clients": [_user_to_dict(db, client.account_id, client) for client in profils.admin_clients(db, limit=limit)],
        }


@router.get("/api/me/wallet")
@terms_exempt
@open_to(ledger.TELEGRAM, ledger.WHATSAPP)
def get_my_wallet(actor: Actor = Depends(current_actor)):
    """Wallet de l'acteur, et de lui seul : un canal ne lit jamais le solde
    d'une autre personne par cette route."""
    with SessionLocal() as db:
        account_id = ledger.account_id_for(db, actor.channel, actor.external_id)
        balances = ledger.wallet_balances(db, account_id)
        secured = ledger.provider_secured(db, account_id)
        return {
            "status": "ok",
            "wallet": {
                "account_id": account_id,
                "wallet_balance_usd": float(balances["USD"]),
                "wallet_balance_cdf": float(balances["CDF"]),
                # Pas dans le wallet : part du prestataire encore en escrow,
                # versée quand le client confirme (ou après 48 h).
                "secured_usd": float(secured["USD"]),
                "secured_cdf": float(secured["CDF"]),
            },
        }


@router.get("/api/me/wallet/history")
@terms_exempt
@open_to(ledger.TELEGRAM, ledger.WHATSAPP)
def get_my_wallet_history(limit: int = 20, actor: Actor = Depends(current_actor)):
    """Derniers mouvements du wallet de l'acteur, et de lui seul."""
    with SessionLocal() as db:
        account_id = ledger.account_id_for(db, actor.channel, actor.external_id)
        return {"status": "ok", "entries": ledger.wallet_history(db, account_id, limit)}


@router.post("/api/me/client-requests")
@needs_terms(conditions.CLIENT)
@open_to(ledger.TELEGRAM, ledger.WHATSAPP)
@idempotent
def create_client_request(
    payload: ClientRequestPayload,
    request: Request,
    response: Response,
    actor: Actor = Depends(current_actor),
    idempotency_key: str | None = Header(default=None, alias=idempotency.HEADER),
):
    """Dépose le besoin dans la file de l'équipe, sans créer de mission. Clé
    d'idempotence obligatoire pour une spécialité manquante, et toujours
    depuis WhatsApp (comme toute écriture de ce canal)."""
    scoped = payload.service_key is not None or payload.requested_specialty is not None
    try:
        idempotency_key = idempotency.check_key(
            idempotency_key, required=scoped or actor.channel != ledger.TELEGRAM,
        )
    except idempotency.IdempotencyError as error:
        raise HTTPException(status_code=error.http_status, detail={"code": error.code}) from error

    def action(db) -> dict:
        account_id = ledger.account_id_for(db, actor.channel, actor.external_id, create=True)
        try:
            entry = crud.create_client_request(
                db, account_id, payload.description,
                service_key=payload.service_key, requested_specialty=payload.requested_specialty,
            )
        except crud.MissionRefused as refusal:
            raise _mission_refused(db, refusal) from refusal
        return {"status": "ok", "client_request": _client_request_to_dict(db, entry)}

    return _run_idempotent(request, response, actor, idempotency_key, payload.model_dump(mode="json"), action)


@router.get("/api/me/client-requests")
@terms_exempt
def list_my_client_requests(actor: Actor = Depends(current_actor)):
    with SessionLocal() as db:
        account_id = ledger.account_id_for(db, actor.channel, actor.external_id)
        requests = crud.client_requests_of(db, account_id) if account_id is not None else []
        return {"status": "ok", "client_requests": [_client_request_to_dict(db, request) for request in requests]}


@router.post("/api/bot/service-requests")
@needs_terms(conditions.PROVIDER)
@provider_action
def create_service_request(payload: ServiceRequestPayload, actor: Actor = Depends(current_actor)):
    """Le prestataire acteur propose un service manquant au catalogue ; un
    admin l'accepte ou le refuse (/api/admin/service-requests)."""
    with SessionLocal() as db:
        provider = _my_provider(db, actor)
        req = crud.create_service_request(
            db, provider_account_id=provider.account_id, service_name=payload.service_name, description=payload.description
        )
        return {"status": "ok", "service_request": _service_request_to_dict(db, req)}


# --- Profils au nom de l'acteur ----------------------------------------------
# La personne est l'acteur (en-têtes), jamais un identifiant dans l'adresse :
# un canal ne lit ni n'écrit le profil de quelqu'un d'autre. Les règles sont
# celles de `profils` ; ces routes ne font que les appeler.


class ClientProfilePayload(BaseModel):
    first_name: str = Field(min_length=1, max_length=profils.MAX_NAME_LENGTH)
    phone_number: str | None = Field(default=None, max_length=profils.MAX_PHONE_LENGTH)
    language: str | None = Field(default=None, max_length=5)
    # Vrai seulement si le numéro vient du bouton « Partager mon numéro »
    # (contact de l'expéditeur, vérifié par le bot).
    phone_verified: bool = False
    # Case des CGU cochée à la fin de l'inscription. Sans elle, pas
    # d'inscription (sauf si le compte a déjà accepté la version en vigueur).
    terms: AcceptedTermsPayload | None = None


class ProviderSpecialtyPayload(BaseModel):
    service_key: str = Field(min_length=1, max_length=64)
    specialty_code: str = Field(min_length=1, max_length=64, pattern=r"^[a-z0-9]+(?:_[a-z0-9]+)*$")
    modes: list[specialties.Mode] = Field(min_length=1, max_length=2)
    place_types: list[PlaceType] = Field(default_factory=list, max_length=5)


class ProviderSpecialtiesPayload(BaseModel):
    specialties: list[ProviderSpecialtyPayload] = Field(max_length=120)


class ProviderProfilePayload(BaseModel):
    full_name: str = Field(min_length=1, max_length=profils.MAX_NAME_LENGTH)
    phone_number: str = Field(min_length=1, max_length=profils.MAX_PHONE_LENGTH)
    services: list[str] = Field(max_length=50)
    specialties: list[ProviderSpecialtyPayload] | None = Field(default=None, max_length=120)
    communes: list[str] = Field(max_length=50)
    language: str | None = Field(default=None, max_length=5)
    # Plus de pièce ni de selfie par un canal : l'identité se vérifie dans
    # l'app seulement (backend/app/identite.py, décision de Ben du 25/12/2026).
    portfolio_file_ids: list[str] | None = Field(default=None, max_length=profils.MAX_PORTFOLIO_FILES)
    phone_verified: bool = False
    # Case des CGU et des conditions des prestataires, cochée à la fin de
    # l'inscription ou de la bascule client -> prestataire.
    terms: AcceptedTermsPayload | None = None


class ProviderCommunesPayload(BaseModel):
    communes: list[str]


def _me(db, actor: Actor, account_id: int | None) -> dict:
    client = profils.client_profile(db, account_id)
    provider = profils.provider_profile(db, account_id)
    return {
        "status": "ok",
        "account_id": account_id,
        "language": profils.language_of(db, account_id),
        "client": _user_to_dict(db, account_id, client) if client is not None else None,
        "provider": _provider_to_dict(db, provider) if provider is not None else None,
        "profile_type": "client" if client is not None else "provider" if provider is not None else "guest",
    }


def _my_provider(db, actor: Actor) -> ProviderProfile:
    provider = profils.provider_profile(db, ledger.account_id_for(db, actor.channel, actor.external_id))
    if provider is None:
        raise HTTPException(status_code=404, detail={"code": "provider_not_found"})
    return provider


@router.get("/api/me/service-requests")
@terms_exempt
@provider_action
def list_my_service_requests(actor: Actor = Depends(current_actor)):
    """Les dernières propositions de service du prestataire acteur."""
    with SessionLocal() as db:
        provider = _my_provider(db, actor)
        return {
            "status": "ok",
            "service_requests": [
                _service_request_to_dict(db, req) for req in crud.get_provider_service_requests(db, provider.account_id)
            ],
        }


@router.get("/api/bot/telegram/{telegram_id}/language")
@terms_exempt
@maintenance_exempt
def telegram_person_language(telegram_id: int):
    """Langue dans laquelle le bot écrit à cette personne (alerte de mission,
    notification à l'autre partie). Rien d'autre de son profil. Personne
    inconnue : `null`, le bot prend alors la langue de son Telegram."""
    with SessionLocal() as db:
        account_id = _telegram_account(db, telegram_id)
        return {"status": "ok", "language": profils.language_of(db, account_id) if account_id is not None else None}


@router.get("/api/service-status")
@terms_exempt
@maintenance_exempt
@open_to(ledger.TELEGRAM, ledger.WHATSAPP)
def service_status(
    service_channel: str = Depends(verify_service_key),
    x_actor_channel: str | None = Header(default=None),
    x_actor_id: str | None = Header(default=None),
):
    """NexisHub est-il en maintenance (backend/app/maintenance.py) ? Lu par
    les bots et la Mini App pour répondre « en maintenance » avant toute
    action. Avec une personne nommée (en-têtes d'acteur), aussi sa langue
    (`null` si inconnue), pour le lui dire dans sa langue."""
    with SessionLocal() as db:
        body = {"status": "ok", "maintenance": not maintenance.is_running(db)}
        if x_actor_channel is not None or x_actor_id is not None:
            actor = current_actor(service_channel, x_actor_channel, x_actor_id)
            account_id = ledger.account_id_for(db, actor.channel, actor.external_id)
            body["language"] = profils.language_of(db, account_id) if account_id is not None else None
        return body


@router.get("/api/services")
@terms_exempt
@maintenance_exempt
@open_to(ledger.TELEGRAM, ledger.WHATSAPP)
def list_services():
    """Catalogue actif et communes servies, dans l'ordre d'affichage. Les
    noms sont donnés dans les trois langues : le canal affiche celle de la
    personne."""
    with SessionLocal() as db:
        catalogue_specialties = specialties.active_catalogue(db)
        return {
            "status": "ok",
            "services": [
                {
                    "key": service.key,
                    "names": {language: profils.service_label(service, language) for language in profils.LANGUAGES},
                    "category": service.category,
                    "icon": service.icon_emoji,
                    "module": service.module,
                    "requires_inspection": service.requires_inspection,
                    "visit_fee_usd": str(service.visit_fee_usd),
                    "specialties": catalogue_specialties.get(service.key, []),
                }
                for service in profils.active_services(db)
            ],
            "communes": profils.communes(db),
            "place_types": [place.value for place in PlaceType],
            # Règles du choix des services d'un prestataire, pour que les
            # canaux n'affichent que ce que le backend acceptera.
            "provider_max_services": profils.MAX_PROVIDER_SERVICES,
            "provider_excluded_services": list(profils.PROVIDER_EXCLUDED_SERVICES),
            "client_excluded_services": list(profils.CLIENT_EXCLUDED_SERVICES),
        }


SpecialtyName = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=100)]


class SpecialtyNames(BaseModel):
    fr: SpecialtyName
    ln: SpecialtyName
    en: SpecialtyName


class SpecialtyPublication(BaseModel):
    names: SpecialtyNames
    position: int = Field(ge=0, le=2_147_483_647)
    is_active: bool
    modes: list[specialties.Mode] = Field(min_length=1, max_length=2)
    diagnostic: specialties.Diagnostic


@router.put("/api/admin/services/{service_key}/specialties/{code}")
@terms_exempt
def admin_publish_specialty(
    service_key: Annotated[str, Path(min_length=1, max_length=64)],
    code: Annotated[str, Path(min_length=1, max_length=64, pattern=r"^[a-z0-9]+(?:_[a-z0-9]+)*$")],
    payload: SpecialtyPublication,
    actor: Actor = Depends(current_actor),
):
    if actor.channel != ledger.TELEGRAM:
        raise HTTPException(status_code=403, detail={"code": "not_admin"})
    with SessionLocal() as db:
        account_id = ledger.account_id_for(db, actor.channel, actor.external_id)
        try:
            specialty = specialties.publish(
                db, admin_account_id=account_id, service_key=service_key, code=code,
                names=payload.names.model_dump(), position=payload.position, is_active=payload.is_active,
                modes=payload.modes, diagnostic=payload.diagnostic,
            )
        except specialties.SpecialtyError as error:
            raise HTTPException(status_code=error.status, detail={"code": error.code}) from error
        result = specialties.view(specialty)
        db.commit()
        return {"status": "ok", "specialty": result}


@router.get("/api/me/profile")
@terms_exempt
@open_to(ledger.TELEGRAM, ledger.WHATSAPP)
def get_my_profile(actor: Actor = Depends(current_actor)):
    """Profil de l'acteur : client, prestataire, les deux ou aucun (`guest`)."""
    with SessionLocal() as db:
        return _me(db, actor, ledger.account_id_for(db, actor.channel, actor.external_id))


@router.put("/api/me/client-profile")
@terms_exempt
def save_my_client_profile(payload: ClientProfilePayload, actor: Actor = Depends(current_actor)):
    """Inscription ou mise à jour du client Telegram. Le client WhatsApp
    s'inscrit par /api/whatsapp/client."""
    with SessionLocal() as db:
        try:
            account_id = _actor_account(db, actor, create=True)
            profils.save_client_profile(db, account_id, first_name=payload.first_name, phone_number=payload.phone_number)
            if payload.language is not None:
                profils.set_language(db, account_id, payload.language)
            if payload.phone_verified:
                profils.record_proven_phone(db, account_id, payload.phone_number)
            # Même transaction que le profil : pas de client sans case cochée.
            conditions.accept_for_signup(
                db,
                account_id,
                conditions.CLIENT,
                payload.terms.as_terms() if payload.terms is not None else None,
                channel=actor.channel,
                language=profils.language_of(db, account_id),
            )
            db.commit()
        except profils.ProfileRefused as refusal:
            raise _profile_refused(db, refusal) from refusal
        except conditions.ConditionsError as error:
            raise _terms_refused(db, error) from error
        return _me(db, actor, account_id)


@router.patch("/api/me/language")
@terms_exempt
@open_to(ledger.TELEGRAM, ledger.WHATSAPP)
@idempotent
def set_my_language(
    payload: LanguagePayload,
    request: Request,
    response: Response,
    actor: Actor = Depends(current_actor),
    idempotency_key: str | None = Header(default=None, alias=idempotency.HEADER),
):
    """Langue du compte. Le même message WhatsApp rejoué rend la même réponse
    sans rien refaire (clé d'idempotence obligatoire pour WhatsApp)."""

    def action(db) -> dict:
        try:
            account_id = _actor_account(db, actor)
            profils.set_language(db, account_id, payload.language)
            db.flush()
        except profils.ProfileRefused as refusal:
            raise _profile_refused(db, refusal) from refusal
        except ledger.MoneyError as error:
            raise HTTPException(status_code=error.http_status, detail={"code": error.code}) from error
        return jsonable_encoder(_me(db, actor, account_id))

    return _run_idempotent(request, response, actor, idempotency_key, payload.model_dump(mode="json"), action)


@router.patch("/api/me/name")
@terms_exempt
@open_to(ledger.TELEGRAM, ledger.WHATSAPP)
@idempotent
def set_my_name(
    payload: NamePayload,
    request: Request,
    response: Response,
    actor: Actor = Depends(current_actor),
    idempotency_key: str | None = Header(default=None, alias=idempotency.HEADER),
):
    """Prénom du profil client. Idempotent comme `set_my_language`."""

    def action(db) -> dict:
        account_id = ledger.account_id_for(db, actor.channel, actor.external_id)
        try:
            profils.rename_client(db, account_id, payload.first_name)
            db.flush()
        except profils.ProfileRefused as refusal:
            raise _profile_refused(db, refusal) from refusal
        return jsonable_encoder(_me(db, actor, account_id))

    return _run_idempotent(request, response, actor, idempotency_key, payload.model_dump(mode="json"), action)


@router.put("/api/me/provider-profile")
@terms_exempt
@provider_action
def save_my_provider_profile(payload: ProviderProfilePayload, actor: Actor = Depends(current_actor)):
    """Inscription prestataire (ou nouvelle inscription). Un nouveau
    prestataire attend la vérification de l'équipe ; une réinscription ne
    change jamais un statut, sauf un refus qui repasse en attente."""
    with SessionLocal() as db:
        try:
            account_id = _actor_account(db, actor, create=True)
            profils.register_provider(
                db,
                account_id,
                full_name=payload.full_name,
                phone_number=payload.phone_number,
                services=payload.services,
                communes=payload.communes,
                portfolio_file_ids=payload.portfolio_file_ids,
            )
            if payload.specialties is not None:
                profils.set_provider_specialties(db, account_id, [choice.model_dump() for choice in payload.specialties])
            if payload.language is not None:
                profils.set_language(db, account_id, payload.language)
            if payload.phone_verified:
                profils.record_proven_phone(db, account_id, payload.phone_number)
            # Même transaction que le profil : pas de prestataire (ni de
            # bascule client -> prestataire) sans case cochée.
            conditions.accept_for_signup(
                db,
                account_id,
                conditions.PROVIDER,
                payload.terms.as_terms() if payload.terms is not None else None,
                channel=actor.channel,
                language=profils.language_of(db, account_id),
            )
            db.commit()
        except profils.ProfileRefused as refusal:
            raise _profile_refused(db, refusal) from refusal
        except conditions.ConditionsError as error:
            raise _terms_refused(db, error) from error
        return _me(db, actor, account_id)


@router.put("/api/me/provider-profile/services")
@needs_terms(conditions.PROVIDER)
@provider_action
def set_my_services(payload: ProviderServicesPayload, actor: Actor = Depends(current_actor)):
    with SessionLocal() as db:
        provider = _my_provider(db, actor)
        try:
            profils.set_provider_services(db, provider.account_id, payload.services)
            db.commit()
        except profils.ProfileRefused as refusal:
            raise _profile_refused(db, refusal) from refusal
        return _me(db, actor, provider.account_id)


@router.put("/api/me/provider-profile/specialties")
@needs_terms(conditions.PROVIDER)
@provider_action
def set_my_specialties(payload: ProviderSpecialtiesPayload, actor: Actor = Depends(current_actor)):
    with SessionLocal() as db:
        provider = _my_provider(db, actor)
        try:
            profils.set_provider_specialties(db, provider.account_id, [choice.model_dump() for choice in payload.specialties])
            db.commit()
        except profils.ProfileRefused as refusal:
            raise _profile_refused(db, refusal) from refusal
        return _me(db, actor, provider.account_id)


class ServiceAdditionPayload(BaseModel):
    service_key: str = Field(max_length=64)
    description: str = Field(default="", max_length=profils.MAX_ADDITION_DESCRIPTION_LENGTH)
    photo_ids: list[str] = Field(default_factory=list, max_length=fichiers.MAX_PHOTOS_PER_ADDITION)


class ServiceAdditionDecisionPayload(BaseModel):
    decision: str = Field(pattern="^(approve|reject)$")
    admin_note: str = Field(default="", max_length=profils.MAX_ADMIN_NOTE_LENGTH)


async def _bounded_body(request: Request, limit: int) -> bytes:
    """Corps de la requête, sans jamais garder plus de `limit` + 1 octets."""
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


@router.post("/api/me/files/service-photos")
@needs_terms(conditions.PROVIDER)
@provider_action
async def upload_service_photo(request: Request, actor: Actor = Depends(current_actor)):
    """Une photo de réalisation, envoyée telle quelle dans le corps (octets de
    l'image). Le type réel est lu dans le contenu. Renvoie son identifiant, à
    joindre ensuite à une demande d'ajout de service."""
    data = await _bounded_body(request, fichiers.MAX_PHOTO_BYTES)
    with SessionLocal() as db:
        provider = _my_provider(db, actor)
        try:
            stored = fichiers.store_photo(db, provider.account_id, data)
            db.commit()
        except fichiers.FileRefused as refusal:
            db.rollback()
            raise HTTPException(status_code=refusal.http_status, detail={"code": refusal.code}) from refusal
        except fichiers.StorageNotConfigured as exc:
            db.rollback()
            raise HTTPException(status_code=503, detail={"code": "file_storage_unavailable"}) from exc
        return {
            "status": "ok",
            "file": {"id": stored.id, "content_type": stored.content_type, "size_bytes": stored.size_bytes},
        }


@router.post("/api/me/provider-profile/service-additions")
@needs_terms(conditions.PROVIDER)
@provider_action
def request_my_service_addition(payload: ServiceAdditionPayload, actor: Actor = Depends(current_actor)):
    """Le prestataire vérifié demande à proposer un service de plus ; il ne
    devient actif qu'après l'approbation de l'équipe."""
    with SessionLocal() as db:
        provider = _my_provider(db, actor)
        try:
            addition = profils.request_service_addition(
                db, provider.account_id, payload.service_key, payload.description, payload.photo_ids
            )
            db.commit()
        except profils.ProfileRefused as refusal:
            raise _profile_refused(db, refusal) from refusal
        return {"status": "ok", "service_addition": _service_addition_to_dict(db, addition)}


@router.get("/api/me/provider-profile/service-additions")
@terms_exempt
@provider_action
def list_my_service_additions(actor: Actor = Depends(current_actor)):
    with SessionLocal() as db:
        provider = _my_provider(db, actor)
        additions = profils.service_additions_of(db, provider.account_id)
        return {"status": "ok", "service_additions": [_service_addition_to_dict(db, addition) for addition in additions]}


@router.post("/api/me/provider-profile/service-additions/{addition_id}/cancel")
@terms_exempt
@provider_action
def cancel_my_service_addition(addition_id: int, actor: Actor = Depends(current_actor)):
    with SessionLocal() as db:
        provider = _my_provider(db, actor)
        try:
            addition = profils.cancel_service_addition(db, provider.account_id, addition_id)
            db.commit()
        except profils.ProfileRefused as refusal:
            raise _profile_refused(db, refusal) from refusal
        return {"status": "ok", "service_addition": _service_addition_to_dict(db, addition)}


class ProviderPlaceTypesPayload(BaseModel):
    place_types: list[PlaceType] = Field(max_length=len(PlaceType))


@router.put("/api/me/provider-profile/place-types")
@needs_terms(conditions.PROVIDER)
@provider_action
def set_my_place_types(payload: ProviderPlaceTypesPayload, actor: Actor = Depends(current_actor)):
    with SessionLocal() as db:
        provider = _my_provider(db, actor)
        try:
            profils.set_provider_place_types(db, provider.account_id, payload.place_types)
            db.commit()
        except profils.ProfileRefused as refusal:
            raise _profile_refused(db, refusal) from refusal
        return _me(db, actor, provider.account_id)


@router.put("/api/me/provider-profile/communes")
@needs_terms(conditions.PROVIDER)
@provider_action
def set_my_communes(payload: ProviderCommunesPayload, actor: Actor = Depends(current_actor)):
    with SessionLocal() as db:
        provider = _my_provider(db, actor)
        try:
            profils.set_provider_communes(db, provider.account_id, payload.communes)
            db.commit()
        except profils.ProfileRefused as refusal:
            raise _profile_refused(db, refusal) from refusal
        return _me(db, actor, provider.account_id)


@router.patch("/api/me/provider-profile/status")
@terms_exempt
@provider_action
def set_my_availability(payload: ProviderStatusPayload, actor: Actor = Depends(current_actor)):
    """Disponible ou hors ligne, et rien d'autre : vérification, refus et
    suspension sont des décisions de l'admin (routes /api/admin/providers)."""
    with SessionLocal() as db:
        provider = _my_provider(db, actor)
        try:
            # Se mettre hors ligne reste toujours possible ; se rendre
            # disponible (recevoir de nouvelles missions) exige les
            # conditions des prestataires en vigueur.
            if payload.status == "available":
                conditions.require(db, provider.account_id, conditions.PROVIDER)
            profils.set_own_availability(db, provider.account_id, payload.status)
            db.commit()
        except profils.ProfileRefused as refusal:
            raise _profile_refused(db, refusal) from refusal
        except conditions.ConditionsError as error:
            raise _terms_refused(db, error) from error
        return _me(db, actor, provider.account_id)


@router.post("/api/bot/missions/{mission_id}/decline")
@terms_exempt
@provider_action
def decline_mission_alert(mission_id: int, actor: Actor = Depends(current_actor)):
    """« Pas disponible » sur l'alerte d'une mission : compte un refus, une
    seule fois par alerte ; au 3e refus d'affilée, le prestataire disponible
    est mis en pause (`paused_now`)."""
    with SessionLocal() as db:
        account_id = ledger.account_id_for(db, actor.channel, actor.external_id)
        try:
            provider, counted = crud.decline_alert(db, mission_id, account_id)
        except crud.MissionRefused as refusal:
            db.rollback()
            raise HTTPException(status_code=refusal.http_status, detail={"code": refusal.code}) from refusal
        return {
            "status": "ok",
            "counted": counted,
            "paused_now": counted and provider.status == "paused" and provider.consecutive_ignored == profils.MAX_CONSECUTIVE_DECLINES,
            "provider": _provider_to_dict(db, provider),
        }


# --- Admin : prestataires et demandes de service -----------------------------
# Revérifié ici : une erreur côté bot ne suffit jamais à valider un
# prestataire ni à lui ouvrir des missions.


@router.get("/api/admin/providers")
@terms_exempt
def admin_list_providers(status: str | None = None, limit: int = 20, actor: Actor = Depends(current_actor)):
    _require_admin(actor)
    with SessionLocal() as db:
        try:
            providers = profils.admin_providers(db, status=status, limit=limit)
        except profils.ProfileRefused as refusal:
            raise _profile_refused(db, refusal) from refusal
        return {"status": "ok", "providers": [_provider_to_dict(db, provider) for provider in providers]}


def _admin_provider_decision(account_id: int, actor: Actor, decide) -> dict:
    _require_admin(actor)
    with SessionLocal() as db:
        if profils.provider_profile(db, account_id) is None:
            raise HTTPException(status_code=404, detail={"code": "provider_not_found"})
        try:
            provider = decide(db, account_id)
            db.commit()
        except profils.ProfileRefused as refusal:
            raise _profile_refused(db, refusal) from refusal
        return {"status": "ok", "provider": _provider_to_dict(db, provider)}


@router.post("/api/admin/providers/{account_id}/verify")
@terms_exempt
def admin_verify_provider(account_id: int, actor: Actor = Depends(current_actor)):
    return _admin_provider_decision(account_id, actor, profils.verify_provider)


@router.post("/api/admin/providers/{account_id}/reject")
@terms_exempt
def admin_reject_provider(account_id: int, actor: Actor = Depends(current_actor)):
    return _admin_provider_decision(account_id, actor, profils.reject_provider)


@router.post("/api/admin/providers/{account_id}/suspend")
@terms_exempt
def admin_suspend_provider(account_id: int, actor: Actor = Depends(current_actor)):
    return _admin_provider_decision(account_id, actor, lambda db, account: profils.set_suspended(db, account, True))


@router.post("/api/admin/providers/{account_id}/unsuspend")
@terms_exempt
def admin_unsuspend_provider(account_id: int, actor: Actor = Depends(current_actor)):
    return _admin_provider_decision(account_id, actor, lambda db, account: profils.set_suspended(db, account, False))


@router.get("/api/admin/client-requests")
@terms_exempt
def admin_list_client_requests(limit: int = 10, actor: Actor = Depends(current_actor)):
    _require_admin(actor)
    with SessionLocal() as db:
        requests = crud.pending_client_requests(db, limit=limit)
        return {"status": "ok", "client_requests": [_client_request_to_dict(db, request, admin=True) for request in requests]}


@router.post("/api/admin/client-requests/{request_id}/decision")
@terms_exempt
def admin_decide_client_request(request_id: int, payload: ClientRequestDecisionPayload, actor: Actor = Depends(current_actor)):
    """Réponse de l'équipe à un besoin de client, une seule fois : le canal
    prévient le client avec ce que renvoie cette route."""
    _require_admin(actor)
    with SessionLocal() as db:
        try:
            request = crud.decide_client_request(db, request_id, payload.status, payload.admin_note.strip()[:500])
        except crud.MissionRefused as refusal:
            raise _mission_refused(db, refusal) from refusal
        return {"status": "ok", "client_request": _client_request_to_dict(db, request, admin=True)}


@router.get("/api/admin/files/{file_id}")
@terms_exempt
def admin_read_file(file_id: str, actor: Actor = Depends(current_actor)):
    """Contenu déchiffré d'un fichier, pour un admin seulement. Jamais une
    pièce d'identité, une vidéo du visage ni un document d'entreprise : ils ne
    s'ouvrent que dans la console, par la route de leur dossier, avec une
    trace de lecture (identite.py, organisations.py)."""
    _require_admin(actor)
    with SessionLocal() as db:
        stored = db.get(StoredFile, file_id) if len(file_id) == 32 else None
        if stored is None or fichiers.journaled_only(stored):
            raise HTTPException(status_code=404, detail={"code": "file_not_found"})
        try:
            data = fichiers.read(stored)
        except fichiers.FileRefused as refusal:
            raise HTTPException(status_code=refusal.http_status, detail={"code": refusal.code}) from refusal
        except fichiers.StorageNotConfigured as exc:
            raise HTTPException(status_code=503, detail={"code": "file_storage_unavailable"}) from exc
        return Response(
            content=data,
            media_type=stored.content_type,
            headers={"Cache-Control": "no-store", "X-Content-Type-Options": "nosniff"},
        )


@router.get("/api/admin/service-additions")
@terms_exempt
def admin_list_service_additions(limit: int = 10, actor: Actor = Depends(current_actor)):
    _require_admin(actor)
    with SessionLocal() as db:
        additions = profils.pending_service_additions(db, limit=limit)
        return {"status": "ok", "service_additions": [_service_addition_to_dict(db, addition, admin=True) for addition in additions]}


@router.post("/api/admin/service-additions/{addition_id}/decision")
@terms_exempt
def admin_decide_service_addition(addition_id: int, payload: ServiceAdditionDecisionPayload, actor: Actor = Depends(current_actor)):
    """Décision de l'équipe sur une demande d'ajout de service, une seule fois.
    `decided_now` faux : la même décision était déjà prise (double clic), le
    canal ne prévient pas le prestataire une seconde fois."""
    admin_telegram_id = _require_admin(actor)
    with SessionLocal() as db:
        admin_account_id = _telegram_account(db, admin_telegram_id)
        try:
            addition, decided_now = profils.decide_service_addition(
                db, addition_id, payload.decision == "approve", admin_account_id, payload.admin_note
            )
            db.commit()
        except profils.ProfileRefused as refusal:
            raise _profile_refused(db, refusal) from refusal
        return {
            "status": "ok",
            "decided_now": decided_now,
            "service_addition": _service_addition_to_dict(db, addition, admin=True),
        }


@router.get("/api/admin/service-requests")
@terms_exempt
def admin_list_service_requests(limit: int = 10, actor: Actor = Depends(current_actor)):
    _require_admin(actor)
    with SessionLocal() as db:
        results = crud.get_pending_service_requests(db, limit=max(1, min(limit, 50)))
        return {"status": "ok", "service_requests": [_service_request_to_dict(db, req, provider) for req, provider in results]}


@router.patch("/api/admin/service-requests/{request_id}")
@terms_exempt
def admin_decide_service_request(request_id: int, payload: ServiceRequestStatusPayload, actor: Actor = Depends(current_actor)):
    _require_admin(actor)
    with SessionLocal() as db:
        try:
            req = crud.update_service_request_status(db, request_id=request_id, status=payload.status, admin_note=payload.admin_note)
        except ValueError as exc:
            code = str(exc)
            raise HTTPException(status_code=409 if code == "already_reviewed" else 400, detail={"code": code}) from exc
        if req is None:
            raise HTTPException(status_code=404, detail={"code": "service_request_not_found"})
        return {"status": "ok", "service_request": _service_request_to_dict(db, req)}


app.include_router(router)
