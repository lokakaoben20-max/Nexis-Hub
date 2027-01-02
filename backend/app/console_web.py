"""Console d'équipe sur l'ordinateur : pages et API (`/console`,
`/api/console/v1`), servies par le service public de l'application.

Règles du navigateur :
- la session vit dans un cookie `__Host-` (HTTPS seulement, jamais lisible
  par la page, jamais envoyé depuis un autre site) ;
- toute demande qui change quelque chose porte l'en-tête `X-Nexis-Console`
  (un autre site ne peut pas l'ajouter sans que le navigateur le demande
  d'abord au serveur, qui refuse) et, si le navigateur l'envoie, une origine
  qui est celle de la console ;
- les pages interdisent tout script, style ou cadre venu d'ailleurs.

Ce qui fait bouger de l'argent ne se décide jamais ici : la console prépare
la décision, le téléphone de l'admin la confirme (backend/app/console.py).
"""

from __future__ import annotations

import hashlib
import io
import logging
import os
from pathlib import Path
from typing import Any

import segno
from fastapi import APIRouter, Cookie, HTTPException, Request, Response
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field, ValidationError
from sqlalchemy.exc import IntegrityError

from backend.app import console, crud, equipe, fichiers, identite, interrupteurs, ledger, organisations, photos_profil, profils
from backend.app.app_auth import AuthError
from backend.app import database
from backend.app.models import (
    IDENTITY_SUBMISSION_STATUSES,
    ORGANIZATION_SUBMISSION_STATUSES,
    Device,
    IdentitySubmission,
    NexisAccount,
    Organization,
    OrganizationSubmission,
    ProfilePhoto,
    StoredFile,
)

PREFIX = "/api/console/v1"
COOKIE = "__Host-nexis_console"
CONSOLE_HEADER = "x-nexis-console"
STATIC = Path(__file__).resolve().parent / "console_static"
STATIC_FILES = {
    "console.css": "text/css",
    "console.js": "text/javascript",
    "favicon.svg": "image/svg+xml",
    "Inter.ttf": "font/ttf",
    "Unbounded.ttf": "font/ttf",
}
SECURITY_HEADERS = {
    "Content-Security-Policy": (
        "default-src 'none'; script-src 'self'; style-src 'self'; img-src 'self' data:; media-src 'self'; "
        "font-src 'self'; connect-src 'self'; frame-ancestors 'none'; base-uri 'none'; form-action 'none'"
    ),
    "X-Frame-Options": "DENY",
    "X-Content-Type-Options": "nosniff",
    "Referrer-Policy": "no-referrer",
    "Cache-Control": "no-store",
    "Permissions-Policy": "camera=(), microphone=(), geolocation=()",
    "Cross-Origin-Opener-Policy": "same-origin",
}

# Fichiers montrés dans la console : images et vidéos seulement.
FILE_TYPES = {"image/jpeg", "image/png", "image/webp", "video/mp4", "video/webm"}
logger = logging.getLogger("nexis.console")

router = APIRouter(prefix=PREFIX)
pages = APIRouter()


def _client_ip(request: Request) -> str:
    header = os.getenv("CLIENT_IP_HEADER", "").strip()
    if header and request.headers.get(header):
        return request.headers[header].strip()[:64]
    return request.client.host if request.client else ""


def _check_write(request: Request) -> None:
    """En-tête propre à la console et origine du site lui-même."""
    if request.headers.get(CONSOLE_HEADER) != "1":
        raise HTTPException(status_code=403, detail={"code": "console_header_missing"})
    origin = request.headers.get("origin")
    if origin is not None:
        expected = f"{request.url.scheme}://{request.url.netloc}"
        if origin != expected:
            raise HTTPException(status_code=403, detail={"code": "foreign_origin"})


def _payload(model, body: bytes):
    try:
        return model.model_validate_json(body or b"{}")
    except ValidationError as error:
        raise HTTPException(status_code=422, detail={"code": "invalid_request"}) from error


def _session(db, token: str | None) -> Any:
    return console.authenticate(db, token)


def _refusal(error: Exception) -> HTTPException:
    return HTTPException(status_code=getattr(error, "http_status", 400), detail={"code": getattr(error, "code", "refused")})


def _qr_svg(payload: str) -> str:
    buffer = io.BytesIO()
    segno.make(payload, error="m").save(buffer, kind="svg", scale=6, border=2, dark="#021937", xmldecl=False, svgns=True)
    return buffer.getvalue().decode()


def _device_label(db, device_id: int) -> str:
    device = db.get(Device, device_id)
    if device is None:
        return "Téléphone"
    return device.label or ("iPhone" if device.platform == "ios" else "Android")


# --- Pages ---------------------------------------------------------------------------


def _page(path: Path, media_type: str, cache: str = "no-store") -> FileResponse:
    return FileResponse(path, media_type=media_type, headers={**SECURITY_HEADERS, "Cache-Control": cache})


@pages.get("/console")
def console_page() -> FileResponse:
    return _page(STATIC / "index.html", "text/html")


@pages.get("/console/assets/{name}")
def console_asset(name: str) -> FileResponse:
    if name not in STATIC_FILES:
        raise HTTPException(status_code=404, detail={"code": "not_found"})
    # Les polices ne changent pas ; le reste suit chaque mise en ligne.
    cache = "public, max-age=604800" if name.endswith(".ttf") else "no-cache"
    return _page(STATIC / name, STATIC_FILES[name], cache)


# --- Connexion -------------------------------------------------------------------------


@router.post("/logins")
def start_login(request: Request) -> dict[str, Any]:
    """Nouveau code à scanner. Le secret du navigateur ne sort que vers cette
    page : lui seul relèvera la session."""
    _check_write(request)
    ip_hash = hashlib.sha256(_client_ip(request).encode()).hexdigest()
    with database.SessionLocal() as db:
        started = console.start_login(db, user_agent=request.headers.get("user-agent", ""), ip_hash=ip_hash)
    return {
        "login_id": started.public_id,
        "browser_secret": started.browser_secret,
        "qr_svg": _qr_svg(started.qr_payload),
        "expires_at": equipe.iso(started.expires_at),
    }


class FinishPayload(BaseModel):
    browser_secret: str = Field(min_length=1, max_length=128)


@router.post("/logins/{login_id}/finish")
async def finish_login(login_id: str, request: Request, response: Response) -> dict[str, Any]:
    _check_write(request)
    payload = _payload(FinishPayload, await request.body())
    with database.SessionLocal() as db:
        state = console.finish_login(db, public_id=login_id, browser_secret=payload.browser_secret)
        if state.status == "approved":
            response.set_cookie(
                COOKIE,
                state.session_token,
                max_age=int(console.SESSION_TTL.total_seconds()),
                path="/",
                secure=True,
                httponly=True,
                samesite="strict",
            )
    return {"status": state.status}


@router.post("/logout")
def logout(request: Request, response: Response, nexis_console: str | None = Cookie(default=None, alias=COOKIE)) -> dict[str, Any]:
    _check_write(request)
    with database.SessionLocal() as db:
        try:
            session = console.authenticate(db, nexis_console, touch=False)
            console.sign_out(db, session)
        except AuthError:
            pass
    response.delete_cookie(COOKIE, path="/", secure=True, httponly=True, samesite="strict")
    return {"status": "ok"}


# --- Lecture ------------------------------------------------------------------------------


@router.get("/me")
def me(nexis_console: str | None = Cookie(default=None, alias=COOKIE)) -> dict[str, Any]:
    with database.SessionLocal() as db:
        session = _session(db, nexis_console)
        account = db.get(NexisAccount, session.account_id)
        return {
            "name": equipe.person_name(db, session.account_id) or "Admin",
            "language": account.language if account is not None else "fr",
            "phone_label": _device_label(db, session.device_id),
            "expires_at": equipe.iso(session.expires_at),
            "identity_reviewer": identite.is_reviewer(db, session.account_id),
        }


@router.get("/summary")
def summary(nexis_console: str | None = Cookie(default=None, alias=COOKIE)) -> dict[str, Any]:
    with database.SessionLocal() as db:
        _session(db, nexis_console)
        return {"waiting": equipe.summary(db), "switches": equipe.switches_view(db)}


@router.get("/payouts")
def payouts(
    status: str = "awaiting_approval", limit: int = 50, nexis_console: str | None = Cookie(default=None, alias=COOKIE)
) -> dict[str, Any]:
    if status not in equipe.PAYOUT_LIST_STATUSES:
        raise HTTPException(status_code=400, detail={"code": "invalid_status"})
    with database.SessionLocal() as db:
        session = _session(db, nexis_console)
        return {"payouts": [equipe.payout_view(db, payout, session.account_id) for payout in equipe.payouts(db, status, limit)]}


@router.get("/disputes")
def disputes(limit: int = 50, nexis_console: str | None = Cookie(default=None, alias=COOKIE)) -> dict[str, Any]:
    with database.SessionLocal() as db:
        session = _session(db, nexis_console)
        return {"disputes": [equipe.dispute_view(db, mission, session.account_id) for mission in equipe.disputes(db, limit)]}


@router.get("/mismatches")
def mismatches(limit: int = 50, nexis_console: str | None = Cookie(default=None, alias=COOKIE)) -> dict[str, Any]:
    with database.SessionLocal() as db:
        _session(db, nexis_console)
        return {"intents": [equipe.mismatch_view(db, intent) for intent in equipe.mismatches(db, limit)]}


@router.get("/held-diagnostics")
def held_diagnostics(limit: int = 50, nexis_console: str | None = Cookie(default=None, alias=COOKIE)) -> dict[str, Any]:
    """Diagnostics payants dont l'argent est bloqué après « Ce n'est pas
    lui » : l'équipe rembourse le client ou paie le prestataire."""
    with database.SessionLocal() as db:
        _session(db, nexis_console)
        return {"diagnostics": [equipe.held_diagnostic_view(db, mission) for mission in equipe.held_diagnostics(db, limit)]}


@router.get("/rate")
def rate(nexis_console: str | None = Cookie(default=None, alias=COOKIE)) -> dict[str, Any]:
    """Taux du dollar en francs en vigueur (prix des diagnostics en francs)."""
    with database.SessionLocal() as db:
        _session(db, nexis_console)
        return {"rate": equipe.rate_view(db)}


@router.get("/switches")
def switches(nexis_console: str | None = Cookie(default=None, alias=COOKIE)) -> dict[str, Any]:
    with database.SessionLocal() as db:
        _session(db, nexis_console)
        return {"switches": equipe.switches_view(db)}


# --- Équipe (sans argent) -----------------------------------------------------------------
# Lire et décider ici ne fait bouger aucun argent : pas de confirmation au
# téléphone. Chaque décision est notée dans le journal avec son admin.


@router.get("/team-summary")
def team_summary(nexis_console: str | None = Cookie(default=None, alias=COOKIE)) -> dict[str, Any]:
    with database.SessionLocal() as db:
        _session(db, nexis_console)
        return {"waiting": equipe.team_summary(db)}


@router.get("/providers")
def providers(
    status: str = "pending_verification", limit: int = 50, nexis_console: str | None = Cookie(default=None, alias=COOKIE)
) -> dict[str, Any]:
    with database.SessionLocal() as db:
        _session(db, nexis_console)
        try:
            items = equipe.providers(db, status if status != "all" else None, limit)
        except profils.ProfileRefused as refusal:
            raise _refusal(refusal) from refusal
        return {"providers": [equipe.provider_view(db, provider) for provider in items]}


class ProviderDecisionPayload(BaseModel):
    action: str = Field(max_length=16)
    checks: dict[str, bool] = Field(default_factory=dict)


@router.post("/providers/{account_id}/decision")
async def provider_decision(
    account_id: int, request: Request, nexis_console: str | None = Cookie(default=None, alias=COOKIE)
) -> dict[str, Any]:
    _check_write(request)
    payload = _payload(ProviderDecisionPayload, await request.body())
    with database.SessionLocal() as db:
        session = _session(db, nexis_console)
        try:
            provider = equipe.decide_provider(db, account_id, payload.action, payload.checks)
        except equipe.DecisionRefused as error:
            raise _refusal(error) from error
        logger.info("Console : admin %s, prestataire %s, %s", session.account_id, account_id, payload.action)
        return {"provider": equipe.provider_view(db, provider)}


class ReviewPayload(BaseModel):
    accept: bool
    note: str = Field(default="", max_length=500)


@router.get("/service-additions")
def service_additions(limit: int = 50, nexis_console: str | None = Cookie(default=None, alias=COOKIE)) -> dict[str, Any]:
    with database.SessionLocal() as db:
        _session(db, nexis_console)
        items = profils.pending_service_additions(db, limit=max(1, min(limit, 50)))
        return {"service_additions": [equipe.service_addition_view(db, item) for item in items]}


@router.post("/service-additions/{addition_id}/decision")
async def service_addition_decision(
    addition_id: int, request: Request, nexis_console: str | None = Cookie(default=None, alias=COOKIE)
) -> dict[str, Any]:
    _check_write(request)
    payload = _payload(ReviewPayload, await request.body())
    with database.SessionLocal() as db:
        session = _session(db, nexis_console)
        try:
            addition = equipe.decide_service_addition(db, addition_id, payload.accept, payload.note, session.account_id)
        except equipe.DecisionRefused as error:
            raise _refusal(error) from error
        logger.info("Console : admin %s, ajout de service %s, %s", session.account_id, addition_id, payload.accept)
        return {"service_addition": equipe.service_addition_view(db, addition)}


@router.get("/client-requests")
def client_requests(limit: int = 50, nexis_console: str | None = Cookie(default=None, alias=COOKIE)) -> dict[str, Any]:
    with database.SessionLocal() as db:
        _session(db, nexis_console)
        items = crud.pending_client_requests(db, limit=limit)
        return {"client_requests": [equipe.client_request_view(db, item) for item in items]}


@router.post("/client-requests/{request_id}/decision")
async def client_request_decision(
    request_id: int, request: Request, nexis_console: str | None = Cookie(default=None, alias=COOKIE)
) -> dict[str, Any]:
    _check_write(request)
    payload = _payload(ReviewPayload, await request.body())
    with database.SessionLocal() as db:
        session = _session(db, nexis_console)
        try:
            item = equipe.decide_client_request(db, request_id, payload.accept, payload.note)
        except equipe.DecisionRefused as error:
            raise _refusal(error) from error
        logger.info("Console : admin %s, besoin de client %s, %s", session.account_id, request_id, payload.accept)
        return {"client_request": equipe.client_request_view(db, item)}


@router.get("/service-requests")
def service_requests(limit: int = 50, nexis_console: str | None = Cookie(default=None, alias=COOKIE)) -> dict[str, Any]:
    with database.SessionLocal() as db:
        _session(db, nexis_console)
        items = crud.get_pending_service_requests(db, limit=max(1, min(limit, 50)))
        return {"service_requests": [equipe.service_request_view(db, item) for item, _ in items]}


@router.post("/service-requests/{request_id}/decision")
async def service_request_decision(
    request_id: int, request: Request, nexis_console: str | None = Cookie(default=None, alias=COOKIE)
) -> dict[str, Any]:
    _check_write(request)
    payload = _payload(ReviewPayload, await request.body())
    with database.SessionLocal() as db:
        session = _session(db, nexis_console)
        try:
            item = equipe.decide_service_request(db, request_id, payload.accept, payload.note)
        except equipe.DecisionRefused as error:
            raise _refusal(error) from error
        logger.info("Console : admin %s, service proposé %s, %s", session.account_id, request_id, payload.accept)
        return {"service_request": equipe.service_request_view(db, item)}


@router.get("/missions")
def missions(
    status: str = "all", limit: int = 50, nexis_console: str | None = Cookie(default=None, alias=COOKIE)
) -> dict[str, Any]:
    if status != "all" and status not in equipe.MISSION_LIST_STATUSES:
        raise HTTPException(status_code=400, detail={"code": "invalid_status"})
    with database.SessionLocal() as db:
        _session(db, nexis_console)
        items = crud.admin_missions(db, status=None if status == "all" else status, limit=max(1, min(limit, 50)))
        return {"missions": [equipe.mission_list_view(db, mission) for mission in items]}


@router.get("/clients")
def clients(limit: int = 50, nexis_console: str | None = Cookie(default=None, alias=COOKIE)) -> dict[str, Any]:
    with database.SessionLocal() as db:
        _session(db, nexis_console)
        return {"clients": [equipe.client_view(db, client) for client in profils.admin_clients(db, limit=limit)]}


@router.get("/files/{file_id}")
def read_file(file_id: str, nexis_console: str | None = Cookie(default=None, alias=COOKIE)) -> Response:
    """Pièce d'identité, selfie ou photo gardée chiffrée par NexisHub, pour
    l'équipe seulement. Jamais en cache, jamais interprétée par le navigateur."""
    with database.SessionLocal() as db:
        _session(db, nexis_console)
        stored = db.get(StoredFile, file_id) if len(file_id) == 32 else None
        # Une pièce d'identité, une vidéo ou un document d'entreprise ne
        # s'ouvre que par la route de son dossier, avec une trace de lecture.
        if stored is None or fichiers.journaled_only(stored):
            raise HTTPException(status_code=404, detail={"code": "file_not_found"})
        try:
            data = fichiers.read(stored)
        except fichiers.FileRefused as refusal:
            raise HTTPException(status_code=refusal.http_status, detail={"code": refusal.code}) from refusal
        except fichiers.StorageNotConfigured as error:
            raise HTTPException(status_code=503, detail={"code": "file_storage_unavailable"}) from error
        media_type = stored.content_type if stored.content_type in FILE_TYPES else "application/octet-stream"
        return Response(
            content=data,
            media_type=media_type,
            headers={**SECURITY_HEADERS, "Content-Security-Policy": "default-src 'none'; sandbox"},
        )


# --- Identités (backend/app/identite.py) ----------------------------------------------------
# Réservé aux vérificateurs d'identité (rôle dédié, décision de Ben du
# 25/12/2026). Décider ne fait bouger aucun argent : pas de confirmation au
# téléphone. Chaque ouverture d'un fichier est inscrite avant qu'il ne parte.

IDENTITY_LIST_STATUSES = IDENTITY_SUBMISSION_STATUSES + ("all",)


def _reviewer_session(db, token: str | None):
    session = _session(db, token)
    if not identite.is_reviewer(db, session.account_id):
        raise HTTPException(status_code=403, detail={"code": "identity_reviewer_required"})
    return session


def _identity_view(db, submission: IdentitySubmission, *, detail: bool = False) -> dict[str, Any]:
    files = {}
    for usage in identite.USAGES:
        stored = identite.file_of(db, submission, usage)
        files[usage] = None if stored is None else {"deleted": stored.deleted_at is not None}
    view = {
        "id": submission.id,
        "reference": f"ID-{submission.id:05d}",
        "status": submission.status,
        "document_type": submission.document_type,
        "person_name": identite.profile_name(db, submission.account_id),
        "is_provider": profils.provider_profile(db, submission.account_id) is not None,
        "head_turns": submission.head_turns.split(","),
        "video_seconds": round(submission.video_duration_ms / 1000, 1),
        "platform": submission.platform,
        "app_version": submission.app_version,
        "attestation_source": submission.attestation_source,
        "submitted_at": equipe.iso(submission.created_at),
        "decided_at": equipe.iso(submission.decided_at),
        "decided_by": equipe.person_name(db, submission.decided_by_account_id),
        "reason_code": submission.reason_code,
        "reason_text": submission.reason_text,
        "legal_hold": None
        if submission.legal_hold_reason is None
        else {
            "reason": submission.legal_hold_reason,
            "at": equipe.iso(submission.legal_hold_at),
            "by": equipe.person_name(db, submission.legal_hold_by_account_id),
        },
        "files": files,
        # Photo de profil de la personne, à comparer à cette pièce.
        "photo": equipe.photo_summary(db, submission.account_id),
    }
    if detail:
        view["events"] = [
            {
                "action": event.action,
                "by": equipe.person_name(db, event.actor_account_id),
                "detail": event.detail,
                "at": equipe.iso(event.created_at),
            }
            for event in identite.events(db, submission.id)
        ]
        view["reads"] = [
            {"usage": next((usage for usage in identite.USAGES if getattr(submission, identite.USAGES[usage]) == read.file_id), None),
             "by": equipe.person_name(db, read.reader_account_id), "at": equipe.iso(read.read_at)}
            for read in identite.reads(db, submission.id)
        ]
    return view


@router.get("/identity-submissions")
def identity_submissions(
    status: str = "submitted", limit: int = 50, nexis_console: str | None = Cookie(default=None, alias=COOKIE)
) -> dict[str, Any]:
    if status not in IDENTITY_LIST_STATUSES:
        raise HTTPException(status_code=400, detail={"code": "invalid_status"})
    with database.SessionLocal() as db:
        _reviewer_session(db, nexis_console)
        items = identite.submissions(db, None if status == "all" else status, limit)
        return {"submissions": [_identity_view(db, item) for item in items]}


@router.get("/identity-submissions/{submission_id}")
def identity_submission(submission_id: int, nexis_console: str | None = Cookie(default=None, alias=COOKIE)) -> dict[str, Any]:
    with database.SessionLocal() as db:
        _reviewer_session(db, nexis_console)
        submission = db.get(IdentitySubmission, submission_id)
        if submission is None:
            raise HTTPException(status_code=404, detail={"code": "identity_submission_not_found"})
        return {"submission": _identity_view(db, submission, detail=True)}


@router.get("/identity-submissions/{submission_id}/files/{usage}")
def identity_file(
    submission_id: int, usage: str, nexis_console: str | None = Cookie(default=None, alias=COOKIE)
) -> Response:
    with database.SessionLocal() as db:
        session = _reviewer_session(db, nexis_console)
        try:
            stored, data = identite.read_file(
                db, submission_id=submission_id, usage=usage, reader_account_id=session.account_id, channel="console"
            )
        except identite.IdentityRefused as error:
            raise _refusal(error) from error
        except fichiers.StorageNotConfigured as error:
            raise HTTPException(status_code=503, detail={"code": "file_storage_unavailable"}) from error
        logger.info("Console : admin %s ouvre le fichier %s du dossier d'identité %s", session.account_id, usage, submission_id)
        media_type = stored.content_type if stored.content_type in FILE_TYPES else "application/octet-stream"
        return Response(
            content=data,
            media_type=media_type,
            headers={**SECURITY_HEADERS, "Content-Security-Policy": "default-src 'none'; sandbox"},
        )


class IdentityDecisionPayload(BaseModel):
    action: str = Field(max_length=16)
    checks: dict[str, bool] = Field(default_factory=dict)
    reason_code: str | None = Field(default=None, max_length=30)
    reason_text: str | None = Field(default=None, max_length=identite.MAX_REASON_TEXT)


@router.post("/identity-submissions/{submission_id}/decision")
async def identity_decision(
    submission_id: int, request: Request, nexis_console: str | None = Cookie(default=None, alias=COOKIE)
) -> dict[str, Any]:
    _check_write(request)
    payload = _payload(IdentityDecisionPayload, await request.body())
    with database.SessionLocal() as db:
        session = _reviewer_session(db, nexis_console)
        try:
            submission = identite.decide(
                db,
                submission_id=submission_id,
                reviewer_account_id=session.account_id,
                action=payload.action,
                checks=payload.checks,
                reason_code=payload.reason_code,
                reason_text=payload.reason_text,
            )
        except identite.IdentityRefused as error:
            db.rollback()
            raise _refusal(error) from error
        logger.info("Console : admin %s, dossier d'identité %s, %s", session.account_id, submission_id, payload.action)
        return {"submission": _identity_view(db, submission, detail=True)}


class LegalHoldPayload(BaseModel):
    hold: bool
    reason: str = Field(min_length=1, max_length=identite.MAX_REASON)


@router.post("/identity-submissions/{submission_id}/legal-hold")
async def identity_legal_hold(
    submission_id: int, request: Request, nexis_console: str | None = Cookie(default=None, alias=COOKIE)
) -> dict[str, Any]:
    _check_write(request)
    payload = _payload(LegalHoldPayload, await request.body())
    with database.SessionLocal() as db:
        session = _reviewer_session(db, nexis_console)
        try:
            submission = identite.set_legal_hold(
                db, submission_id=submission_id, reviewer_account_id=session.account_id, hold=payload.hold, reason=payload.reason
            )
        except identite.IdentityRefused as error:
            db.rollback()
            raise _refusal(error) from error
        logger.info("Console : admin %s, dossier d'identité %s, blocage légal %s", session.account_id, submission_id, payload.hold)
        return {"submission": _identity_view(db, submission, detail=True)}


# --- Photos de profil (backend/app/photos_profil.py) ---------------------------------------
# Réservé aux vérificateurs d'identité : la photo d'un prestataire se compare
# à la pièce de son dossier d'identité accepté.


def _photo_view(db, photo: ProfilePhoto) -> dict[str, Any]:
    submission = identite.latest_submission(db, photo.account_id)
    return {
        "id": photo.id,
        "reference": f"PH-{photo.id:05d}",
        "status": photo.status,
        "ended": photo.ended_at is not None,
        "person_name": identite.profile_name(db, photo.account_id),
        "is_provider": profils.provider_profile(db, photo.account_id) is not None,
        "identity_verified": identite.personne_verifiee(db, photo.account_id),
        "identity_submission_id": None if submission is None else submission.id,
        "identity_reference": None if submission is None else f"ID-{submission.id:05d}",
        "sent_at": equipe.iso(photo.created_at),
        "decided_at": equipe.iso(photo.decided_at),
        "decided_by": equipe.person_name(db, photo.decided_by_account_id),
        "reason_code": photo.reason_code,
    }


@router.get("/profile-photos")
def profile_photos(limit: int = 50, nexis_console: str | None = Cookie(default=None, alias=COOKIE)) -> dict[str, Any]:
    """Photos de prestataires en attente, la plus ancienne d'abord."""
    with database.SessionLocal() as db:
        _reviewer_session(db, nexis_console)
        return {"photos": [_photo_view(db, photo) for photo in photos_profil.pending(db, limit)]}


@router.get("/profile-photos/{photo_id}")
def profile_photo(photo_id: int, nexis_console: str | None = Cookie(default=None, alias=COOKIE)) -> dict[str, Any]:
    with database.SessionLocal() as db:
        _reviewer_session(db, nexis_console)
        photo = db.get(ProfilePhoto, photo_id)
        if photo is None:
            raise HTTPException(status_code=404, detail={"code": "photo_not_found"})
        return {"photo": _photo_view(db, photo)}


@router.get("/profile-photos/{photo_id}/file")
def profile_photo_file(photo_id: int, nexis_console: str | None = Cookie(default=None, alias=COOKIE)) -> Response:
    with database.SessionLocal() as db:
        session = _reviewer_session(db, nexis_console)
        photo = db.get(ProfilePhoto, photo_id)
        if photo is None:
            raise HTTPException(status_code=404, detail={"code": "photo_not_found"})
        try:
            data = photos_profil.content(db, photo)
        except photos_profil.PhotoRefused as error:
            raise _refusal(error) from error
        except fichiers.StorageNotConfigured as error:
            raise HTTPException(status_code=503, detail={"code": "file_storage_unavailable"}) from error
        logger.info("Console : admin %s ouvre la photo de profil %s", session.account_id, photo_id)
        return Response(
            content=data,
            media_type="image/jpeg",
            headers={**SECURITY_HEADERS, "Content-Security-Policy": "default-src 'none'; sandbox"},
        )


class PhotoDecisionPayload(BaseModel):
    action: str = Field(max_length=16)
    reason_code: str | None = Field(default=None, max_length=30)


@router.post("/profile-photos/{photo_id}/decision")
async def profile_photo_decision(
    photo_id: int, request: Request, nexis_console: str | None = Cookie(default=None, alias=COOKIE)
) -> dict[str, Any]:
    _check_write(request)
    payload = _payload(PhotoDecisionPayload, await request.body())
    with database.SessionLocal() as db:
        session = _reviewer_session(db, nexis_console)
        try:
            photo = photos_profil.decide(
                db, photo_id=photo_id, reviewer_account_id=session.account_id, action=payload.action, reason_code=payload.reason_code
            )
            db.commit()
        except photos_profil.PhotoRefused as error:
            db.rollback()
            raise _refusal(error) from error
        logger.info("Console : admin %s, photo de profil %s, %s", session.account_id, photo_id, payload.action)
        return {"photo": _photo_view(db, photo)}


# --- Actions --------------------------------------------------------------------------------


class CutPayload(BaseModel):
    reason: str = Field(min_length=1, max_length=interrupteurs.MAX_REASON_LENGTH)


@router.post("/switches/{name}/cut")
async def cut_switch(name: str, request: Request, nexis_console: str | None = Cookie(default=None, alias=COOKIE)) -> dict[str, Any]:
    """Couper un flux : un geste de protection, qui n'envoie aucun argent ;
    pas de confirmation au téléphone. Rouvrir en demande une."""
    _check_write(request)
    payload = _payload(CutPayload, await request.body())
    with database.SessionLocal() as db:
        session = _session(db, nexis_console)
        try:
            _, changed = interrupteurs.switch(
                db, name, open=False, reason=payload.reason, source="app", by_account_id=session.account_id
            )
        except ledger.MoneyError as error:
            db.rollback()
            raise _refusal(error) from error
        return {"changed": changed, "switches": equipe.switches_view(db)}


class ConfirmationPayload(BaseModel):
    action: str = Field(max_length=24)
    target: str = Field(min_length=1, max_length=32)
    params: dict = Field(default_factory=dict)


def _confirmation_view(db, confirmation, *, with_number: bool) -> dict[str, Any]:
    view = {
        "id": confirmation.public_id,
        "action": confirmation.action,
        "target": confirmation.target,
        "status": confirmation.status,
        "result_code": confirmation.result_code,
        "expires_at": equipe.iso(confirmation.expires_at),
        "phone_label": _device_label(db, confirmation.device_id),
    }
    if with_number:
        view["number"] = confirmation.number
    return view


@router.post("/confirmations")
async def ask_confirmation(request: Request, nexis_console: str | None = Cookie(default=None, alias=COOKIE)) -> dict[str, Any]:
    """Prépare une décision d'argent ; le téléphone de l'admin la confirme.
    Le nombre est montré ici seulement, sur l'ordinateur."""
    _check_write(request)
    payload = _payload(ConfirmationPayload, await request.body())
    with database.SessionLocal() as db:
        session = _session(db, nexis_console)
        try:
            confirmation = console.ask_confirmation(
                db, session, action=payload.action, target=payload.target, params=payload.params
            )
        except equipe.DecisionRefused as error:
            db.rollback()
            raise _refusal(error) from error
        return {"confirmation": _confirmation_view(db, confirmation, with_number=True)}


@router.get("/confirmations/{confirmation_id}")
def confirmation_state(confirmation_id: str, nexis_console: str | None = Cookie(default=None, alias=COOKIE)) -> dict[str, Any]:
    with database.SessionLocal() as db:
        session = _session(db, nexis_console)
        confirmation = console.confirmation_for_console(db, session, confirmation_id)
        return {"confirmation": _confirmation_view(db, confirmation, with_number=confirmation.status == "pending")}


@router.post("/confirmations/{confirmation_id}/cancel")
def cancel_confirmation(
    confirmation_id: str, request: Request, nexis_console: str | None = Cookie(default=None, alias=COOKIE)
) -> dict[str, Any]:
    _check_write(request)
    with database.SessionLocal() as db:
        session = _session(db, nexis_console)
        confirmation = console.cancel_from_console(db, session, confirmation_id)
        return {"confirmation": _confirmation_view(db, confirmation, with_number=False)}


# --- Entreprises (backend/app/organisations.py) --------------------------------------
# Dossier d'une entreprise : RCCM, IDNAT, NIF et pouvoir. Tous les admins de la
# console le revoient (pas de pièce d'identité dedans) ; chaque ouverture d'un
# document est inscrite avant qu'il ne parte. Décider ne fait bouger aucun
# argent : pas de confirmation au téléphone.

ORGANIZATION_LIST_STATUSES = ORGANIZATION_SUBMISSION_STATUSES + ("all",)


def _organization_submission_view(db, submission: OrganizationSubmission, *, detail: bool = False) -> dict[str, Any]:
    organization = db.get(Organization, submission.organization_account_id)
    files = organisations.submission_files(db, submission.id)
    view = {
        "id": submission.id,
        "reference": f"ENT-{submission.id:05d}",
        "status": submission.status,
        "organization": {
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
            "created_at": equipe.iso(organization.created_at),
        },
        "submitted_at": equipe.iso(submission.submitted_at),
        "submitted_by": equipe.person_name(db, submission.submitted_by_account_id),
        "submitted_by_verified": organisations.person_verified(db, submission.submitted_by_account_id),
        "representative_is_manager": submission.representative_is_manager,
        "documents": {kind: {"deleted": stored.deleted_at is not None} for kind, stored in files.items()},
        "decided_at": equipe.iso(submission.decided_at),
        "decided_by": equipe.person_name(db, submission.decided_by_account_id),
        "reason_code": submission.reason_code,
        "message": submission.message,
    }
    if detail:
        kinds = {stored.id: kind for kind, stored in files.items()}
        view["events"] = [
            {"at": equipe.iso(event.created_at), "kind": event.kind, "by": equipe.person_name(db, event.actor_account_id)}
            for event in organisations.events(db, organization.account_id)
        ]
        view["reads"] = [
            {"at": equipe.iso(read.read_at), "kind": kinds.get(read.file_id), "by": equipe.person_name(db, read.reader_account_id)}
            for read in organisations.file_reads(db, submission.id)
        ]
    return view


@router.get("/organization-submissions")
def organization_submissions(
    status: str = "submitted", limit: int = 50, nexis_console: str | None = Cookie(default=None, alias=COOKIE)
) -> dict[str, Any]:
    if status not in ORGANIZATION_LIST_STATUSES:
        raise HTTPException(status_code=422, detail={"code": "invalid_request"})
    with database.SessionLocal() as db:
        _session(db, nexis_console)
        items = organisations.submissions(db, None if status == "all" else status, limit)
        return {"submissions": [_organization_submission_view(db, item) for item in items]}


@router.get("/organization-submissions/{submission_id}")
def organization_submission(submission_id: int, nexis_console: str | None = Cookie(default=None, alias=COOKIE)) -> dict[str, Any]:
    with database.SessionLocal() as db:
        _session(db, nexis_console)
        submission = db.get(OrganizationSubmission, submission_id) if 1 <= submission_id <= 2**31 - 1 else None
        if submission is None:
            raise HTTPException(status_code=404, detail={"code": "organization_submission_not_found"})
        return {"submission": _organization_submission_view(db, submission, detail=True)}


@router.get("/organization-submissions/{submission_id}/files/{kind}")
def organization_document(
    submission_id: int, kind: str, nexis_console: str | None = Cookie(default=None, alias=COOKIE)
) -> Response:
    with database.SessionLocal() as db:
        session = _session(db, nexis_console)
        if not 1 <= submission_id <= 2**31 - 1:
            raise HTTPException(status_code=404, detail={"code": "organization_submission_not_found"})
        try:
            stored, data = organisations.read_document(
                db, submission_id=submission_id, kind=kind, reader_account_id=session.account_id
            )
        except organisations.OrganizationRefused as error:
            db.rollback()
            raise _refusal(error) from error
        except fichiers.StorageNotConfigured as error:
            raise HTTPException(status_code=503, detail={"code": "file_storage_unavailable"}) from error
        logger.info("Console : admin %s ouvre le document %s du dossier d'entreprise %s", session.account_id, kind, submission_id)
        return Response(
            content=data,
            media_type="image/jpeg",
            headers={**SECURITY_HEADERS, "Content-Security-Policy": "default-src 'none'; sandbox"},
        )


class OrganizationDecisionPayload(BaseModel):
    action: str = Field(max_length=20)
    checks: dict[str, bool] = Field(default_factory=dict)
    reason_code: str | None = Field(default=None, max_length=30)
    message: str | None = Field(default=None, max_length=organisations.MAX_DECISION_MESSAGE)


@router.post("/organization-submissions/{submission_id}/decision")
async def organization_decision(
    submission_id: int, request: Request, nexis_console: str | None = Cookie(default=None, alias=COOKIE)
) -> dict[str, Any]:
    _check_write(request)
    payload = _payload(OrganizationDecisionPayload, await request.body())
    with database.SessionLocal() as db:
        session = _session(db, nexis_console)
        if not 1 <= submission_id <= 2**31 - 1:
            raise HTTPException(status_code=404, detail={"code": "organization_submission_not_found"})
        try:
            submission = organisations.decide_dossier(
                db,
                submission_id=submission_id,
                reviewer_account_id=session.account_id,
                action=payload.action,
                checks=payload.checks,
                reason_code=payload.reason_code,
                message=payload.message,
            )
            db.commit()
        except organisations.OrganizationRefused as error:
            db.rollback()
            raise _refusal(error) from error
        except IntegrityError as error:
            db.rollback()
            raise HTTPException(status_code=409, detail={"code": "organization_submission_not_pending"}) from error
        logger.info("Console : admin %s, dossier d'entreprise %s, %s", session.account_id, submission_id, payload.action)
        return {"submission": _organization_submission_view(db, submission, detail=True)}
