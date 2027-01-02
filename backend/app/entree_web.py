"""La page où s'ouvre le lien de connexion envoyé par les bots (`/entrer`),
servie par le service public de l'application.

Quand le téléphone sait ouvrir l'app directement (App Links d'Android,
Universal Links d'Apple), cette page ne s'affiche pas. Sinon elle montre un
bouton qui ouvre l'app par son adresse à elle (`nexishub://entrer`), ce qui
marche sur tout téléphone, y compris une app installée hors des magasins.

Ouvrir la page ne connecte personne et ne consomme rien : le jeton est après
le `#`, le navigateur ne l'envoie pas ici, et seule la demande signée de l'app
le consomme (`app_auth.verify_link`). Un aperçu de lien (WhatsApp, Telegram,
antivirus) ne voit donc ni le jeton ni le compte.

Les deux fichiers `/.well-known/` disent à Android et à Apple quelle app peut
ouvrir ces liens. Sans réglage, ils répondent 404 et le bouton sert seul :

- `NEXIS_ANDROID_CERT_SHA256` : empreintes SHA-256 des certificats qui signent
  l'app (celui des testeurs, celui de Google Play), séparées par des virgules ;
- `APPLE_APP_ATTEST_APP_ID` : équipe Apple, un point, identifiant de l'app (le
  même réglage que la vérification des iPhone).
"""

from __future__ import annotations

import html
import os
import re
from pathlib import Path
from string import Template

from fastapi import APIRouter, HTTPException, Response
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse

from messages import LANGUAGES, get_message

ANDROID_PACKAGE = "com.nexishub.app"
ANDROID_CERT_ENV = "NEXIS_ANDROID_CERT_SHA256"
APPLE_APP_ENV = "APPLE_APP_ATTEST_APP_ID"
STATIC = Path(__file__).resolve().parent / "entree_static"
STATIC_FILES = {
    "entree.css": "text/css",
    "entree.js": "text/javascript",
    "logo-clair.svg": "image/svg+xml",
    "logo-sombre.svg": "image/svg+xml",
    "Unbounded-600.woff2": "font/woff2",
}
HEADERS = {
    "Content-Security-Policy": (
        "default-src 'none'; script-src 'self'; style-src 'self'; img-src 'self'; font-src 'self'; "
        "frame-ancestors 'none'; base-uri 'none'; form-action 'none'"
    ),
    "X-Frame-Options": "DENY",
    "X-Content-Type-Options": "nosniff",
    "Referrer-Policy": "no-referrer",
    "X-Robots-Tag": "noindex, nofollow",
}
_CERT = re.compile(r"[0-9A-F]{2}(:[0-9A-F]{2}){31}")
_APPLE_APP = re.compile(r"[A-Z0-9]{10}\.[A-Za-z0-9.-]{3,100}")

pages = APIRouter()


@pages.get("/entrer")
def entry_page(l: str = "fr") -> HTMLResponse:  # noqa: E741 - une lettre : l'adresse reste courte
    language = l if l in LANGUAGES else "fr"
    texts = {
        name: html.escape(get_message(f"entry_page_{name}", language), quote=True)
        for name in ("title", "intro", "open", "note", "computer", "broken")
    }
    page = Template((STATIC / "entree.html").read_text(encoding="utf-8")).substitute(texts, language=language)
    return HTMLResponse(page, headers={**HEADERS, "Cache-Control": "no-store"})


@pages.get("/entrer/{name}")
def entry_asset(name: str) -> FileResponse:
    if name not in STATIC_FILES:
        raise HTTPException(status_code=404, detail={"code": "not_found"})
    cache = "no-cache" if name.startswith("entree.") else "public, max-age=604800"
    return FileResponse(STATIC / name, media_type=STATIC_FILES[name], headers={**HEADERS, "Cache-Control": cache})


def _association(content) -> Response:
    return JSONResponse(content, headers={"Cache-Control": "public, max-age=3600"})


@pages.get("/.well-known/assetlinks.json")
def android_association() -> Response:
    prints = [item.strip().upper() for item in os.getenv(ANDROID_CERT_ENV, "").split(",") if item.strip()]
    if not prints or any(_CERT.fullmatch(item) is None for item in prints):
        raise HTTPException(status_code=404, detail={"code": "not_found"})
    return _association([
        {
            "relation": ["delegate_permission/common.handle_all_urls"],
            "target": {
                "namespace": "android_app", "package_name": ANDROID_PACKAGE, "sha256_cert_fingerprints": prints,
            },
        }
    ])


@pages.get("/.well-known/apple-app-site-association")
def apple_association() -> Response:
    app_id = os.getenv(APPLE_APP_ENV, "").strip()
    if _APPLE_APP.fullmatch(app_id) is None:
        raise HTTPException(status_code=404, detail={"code": "not_found"})
    return _association({"applinks": {"details": [{"appIDs": [app_id], "components": [{"/": "/entrer"}]}]}})
