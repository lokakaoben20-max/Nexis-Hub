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
import os
from pathlib import Path
from typing import Any

import segno
from fastapi import APIRouter, Cookie, HTTPException, Request, Response
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field, ValidationError

from backend.app import console, equipe, interrupteurs, ledger
from backend.app.app_auth import AuthError
from backend.app import database
from backend.app.models import Device, NexisAccount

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
        "default-src 'none'; script-src 'self'; style-src 'self'; img-src 'self' data:; "
        "font-src 'self'; connect-src 'self'; frame-ancestors 'none'; base-uri 'none'; form-action 'none'"
    ),
    "X-Frame-Options": "DENY",
    "X-Content-Type-Options": "nosniff",
    "Referrer-Policy": "no-referrer",
    "Cache-Control": "no-store",
    "Permissions-Policy": "camera=(), microphone=(), geolocation=()",
    "Cross-Origin-Opener-Policy": "same-origin",
}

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


@router.get("/switches")
def switches(nexis_console: str | None = Cookie(default=None, alias=COOKIE)) -> dict[str, Any]:
    with database.SessionLocal() as db:
        _session(db, nexis_console)
        return {"switches": equipe.switches_view(db)}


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
