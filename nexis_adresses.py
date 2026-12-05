"""Adresse publique de NexisHub : un seul réglage, `NEXIS_PUBLIC_URL`.

C'est l'origine HTTPS du site (`https://domaine`, sans chemin), servie par
Cloudflare puis le répartiteur de charge. Toutes les adresses publiques en
découlent, au même endroit :

- la Mini App, à la racine (`/`) ;
- le webhook Telegram, `/webhook` (le répartiteur l'envoie au bot) ;
- les pages de lecture des conditions, `/conditions/...` (servies par la
  Mini App) ;
- le webhook WhatsApp, `/whatsapp/webhook` (déclaré chez Meta, voir infra/).

Avant, `MINI_APP_URL` et `WEBHOOK_URL` se réglaient séparément : en oublier
une laissait un lien pointer vers le PC. Elles sont refusées partout, même en
développement, avec le nom de ce qui les remplace.

Sans `NEXIS_PUBLIC_URL` (développement seulement : `nexis_config` l'exige
hébergé), il n'y a pas d'adresse publique : pas de bouton Mini App, les
textes des conditions partent dans la conversation, et le bot ne peut pas
tourner en webhook.
"""

from __future__ import annotations

import os
from urllib.parse import urlsplit

VARIABLE = "NEXIS_PUBLIC_URL"
ANCIENNES = ("MINI_APP_URL", "WEBHOOK_URL")
CHEMIN_WEBHOOK_TELEGRAM = "/webhook"


class AdresseInvalide(RuntimeError):
    pass


def anciennes_variables() -> list[str]:
    return [nom for nom in ANCIENNES if os.getenv(nom, "").strip()]


def probleme(valeur: str) -> str | None:
    """Ce qui ne va pas dans une valeur de NEXIS_PUBLIC_URL, ou None."""
    parties = urlsplit(valeur)
    if parties.scheme != "https" or not parties.hostname:
        return f"{VARIABLE} doit être en https"
    if parties.path not in ("", "/") or parties.query or parties.fragment or parties.username or parties.password:
        return f"{VARIABLE} : origine seule attendue (https://domaine, sans chemin)"
    return None


def site() -> str | None:
    """`https://domaine`, sans barre finale, ou None si non réglée.

    Lève AdresseInvalide si une ancienne variable traîne ou si la valeur est
    mal formée : jamais un lien deviné."""
    anciennes = anciennes_variables()
    if anciennes:
        raise AdresseInvalide(
            f"{', '.join(anciennes)} ne sont plus lues : remplace-les par {VARIABLE}=https://domaine (sans chemin) "
            "dans le .env, puis supprime les anciennes lignes."
        )
    valeur = os.getenv(VARIABLE, "").strip()
    if not valeur:
        return None
    erreur = probleme(valeur)
    if erreur:
        raise AdresseInvalide(erreur)
    parties = urlsplit(valeur)
    return f"https://{parties.netloc}"


def mini_app() -> str | None:
    base = site()
    return f"{base}/" if base else None


def webhook_telegram() -> str | None:
    base = site()
    return f"{base}{CHEMIN_WEBHOOK_TELEGRAM}" if base else None


def page_conditions(document_key: str, version: str, lang: str) -> str | None:
    base = site()
    return f"{base}/conditions/{document_key}/{version}?lang={lang}" if base else None
