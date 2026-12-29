"""Configuration de Nexis Hub : vérifiée au démarrage de chaque processus.

`APP_ENV` dit où l'on tourne :

- `developpement` (défaut, PC de Ben, tests) : rien n'est imposé, les valeurs
  par défaut du code s'appliquent ;
- `test` (environnement hébergé de test) et `production` : chaque processus
  refuse de démarrer s'il lui manque une variable, si un secret est trop
  court, ou si une valeur est incohérente. Aucune valeur par défaut ne
  s'applique en silence, surtout pour l'argent (frais, seuils de retrait).

Les messages d'erreur nomment les variables, jamais leur valeur.
"""

from __future__ import annotations

import base64
import binascii
import os
from decimal import Decimal, InvalidOperation
from urllib.parse import urlparse

ENVIRONNEMENTS = ("developpement", "test", "production")
DEVISES = ("USD", "CDF")
LONGUEUR_MIN_SECRET = 32

# Réglages d'argent lus par backend/app/payment_gateway.py et mobile_money.py.
TAUX = ("COLLECTION_FEE_RATE", "PAYOUT_FEE_RATE")
MONTANTS_PAR_DEVISE = ("PAYOUT_FEE_FIXED", "PAYOUT_MINIMUM", "PAYOUT_AUTO_LIMIT")

ROLES = {
    "backend": (
        "DATABASE_URL",
        "BACKEND_API_KEY_TELEGRAM",
        "APP_CODE_HMAC_KEY",
        "BOT_TOKEN",
        "PAYMENT_GATEWAY",
        # Photos envoyées par les personnes (backend/app/fichiers.py).
        "FILES_DIR",
        "FILES_ENCRYPTION_KEY",
    ),
    # La tâche `purge-identite` efface les pièces d'identité.
    "taches": ("DATABASE_URL", "BOT_TOKEN", "PAYMENT_GATEWAY", "IDENTITY_FILES_DIR", "IDENTITY_FILES_ENCRYPTION_KEY"),
    "migration": ("DATABASE_URL",),
    "bot": ("BOT_TOKEN", "BACKEND_BASE_URL", "BACKEND_API_KEY_TELEGRAM", "REDIS_URL", "MINI_APP_URL", "BOT_RUN_MODE"),
    "miniapp": ("BOT_TOKEN", "BACKEND_BASE_URL", "BACKEND_API_KEY_TELEGRAM"),
    # API publique de l'application mobile (backend/app/public.py).
    # Pièces d'identité et vidéos du visage reçues de l'app et lues dans la
    # console (backend/app/identite.py) : leur propre coffre.
    "public": (
        "DATABASE_URL", "APP_CODE_HMAC_KEY", "NEXIS_BOT_USERNAME", "IDENTITY_FILES_DIR", "IDENTITY_FILES_ENCRYPTION_KEY",
    ),
}
SECRETS = ("BACKEND_API_KEY_TELEGRAM", "APP_CODE_HMAC_KEY", "WEBHOOK_SECRET_TOKEN")
ROLES_ARGENT = ("backend", "taches")


class ConfigurationInvalide(RuntimeError):
    pass


# Variables que Cloud Run pose lui-même dans chaque service et chaque Job :
# leur présence prouve qu'on ne tourne pas sur un PC de développement.
VARIABLES_HEBERGEMENT = ("K_SERVICE", "CLOUD_RUN_JOB")


def environnement() -> str:
    """Environnement courant. `APP_ENV` absent vaut `developpement`, sauf sur
    un hébergement : là, l'oubli ferait tourner le service sans contrôle de
    configuration et avec le paiement simulé ; il refuse donc de démarrer."""
    brut = os.getenv("APP_ENV", "").strip()
    if not brut and any(os.getenv(nom, "").strip() for nom in VARIABLES_HEBERGEMENT):
        raise ConfigurationInvalide("APP_ENV manquant sur un hébergement : écrire test ou production")
    valeur = brut or "developpement"
    if valeur not in ENVIRONNEMENTS:
        raise ConfigurationInvalide(f"APP_ENV inconnu : attendu l'un de {', '.join(ENVIRONNEMENTS)}")
    return valeur


def options_documentation() -> dict:
    """Réglages FastAPI de la documentation des routes (`/docs`,
    `/openapi.json`) : servie sur le PC seulement, jamais sur un service en
    ligne, où elle donnerait la carte complète de l'API à qui la cherche."""
    if environnement() == "developpement":
        return {}
    return {"docs_url": None, "redoc_url": None, "openapi_url": None}


def _decimal(nom: str, erreurs: list[str], minimum: Decimal, maximum: Decimal | None = None) -> None:
    brut = os.getenv(nom, "").strip()
    if not brut:
        erreurs.append(f"{nom} manquant")
        return
    try:
        valeur = Decimal(brut)
    except InvalidOperation:
        erreurs.append(f"{nom} n'est pas un nombre")
        return
    if not valeur.is_finite() or valeur < minimum or (maximum is not None and valeur > maximum):
        erreurs.append(f"{nom} hors limites")


def problemes(role: str) -> list[str]:
    """Liste des problèmes pour ce rôle dans l'environnement courant (vide si
    tout va bien, toujours vide en développement)."""
    if role not in ROLES:
        raise ValueError(f"rôle inconnu : {role}")
    env = environnement()
    if env == "developpement":
        return []

    erreurs: list[str] = []
    requises = list(ROLES[role])
    if role == "bot" and os.getenv("BOT_RUN_MODE", "").strip() == "webhook":
        requises += ["WEBHOOK_URL", "WEBHOOK_SECRET_TOKEN"]
    for nom in requises:
        if not os.getenv(nom, "").strip():
            erreurs.append(f"{nom} manquant")

    for nom in SECRETS:
        valeur = os.getenv(nom, "").strip()
        if nom in requises and valeur and len(valeur) < LONGUEUR_MIN_SECRET:
            erreurs.append(f"{nom} trop court (au moins {LONGUEUR_MIN_SECRET} caractères)")

    url_base = os.getenv("DATABASE_URL", "").strip()
    if "DATABASE_URL" in requises and url_base and not url_base.startswith("postgresql"):
        erreurs.append("DATABASE_URL doit viser Postgres")

    if os.getenv("ADMIN_TELEGRAM_ID", "").strip():
        # Plus lu nulle part : laissé en place, il ferait croire que cette
        # personne est admin. Les admins sont enregistrés en base.
        erreurs.append("ADMIN_TELEGRAM_ID n'est plus utilisé : retire-le, les admins se gèrent avec python -m backend.app.admins")

    if role == "bot":
        mode = os.getenv("BOT_RUN_MODE", "").strip()
        if mode and mode != "webhook":
            # Hébergé, un seul mode : plusieurs instances, aucune ne fait de polling.
            erreurs.append("BOT_RUN_MODE doit valoir webhook hors développement")
    for nom in ("WEBHOOK_URL", "MINI_APP_URL"):
        valeur = os.getenv(nom, "").strip()
        if nom in requises and valeur and urlparse(valeur).scheme != "https":
            erreurs.append(f"{nom} doit être en https")

    for nom_cle in ("FILES_ENCRYPTION_KEY", "IDENTITY_FILES_ENCRYPTION_KEY"):
        cle_fichiers = os.getenv(nom_cle, "").strip()
        if nom_cle in requises and cle_fichiers:
            try:
                longueur = len(base64.urlsafe_b64decode(cle_fichiers))
            except (binascii.Error, ValueError):
                longueur = 0
            if longueur != 32:
                erreurs.append(f"{nom_cle} doit être 32 octets en base64 (python -m backend.app.fichiers)")
    cle_identite = os.getenv("IDENTITY_FILES_ENCRYPTION_KEY", "").strip()
    if cle_identite and cle_identite == os.getenv("FILES_ENCRYPTION_KEY", "").strip():
        # Décision de Ben du 25/12/2026 : une clé à part pour les pièces.
        erreurs.append("IDENTITY_FILES_ENCRYPTION_KEY doit être différente de FILES_ENCRYPTION_KEY")

    if role in ("backend", "public"):
        # Lien de connexion envoyé par les bots : facultatif (sans lui, un
        # code), mais jamais faux ni en clair.
        lien = os.getenv("NEXIS_APP_LINK_URL", "").strip()
        adresse = urlparse(lien)
        if lien and (adresse.scheme != "https" or not adresse.hostname or adresse.query or adresse.fragment):
            erreurs.append("NEXIS_APP_LINK_URL doit être une adresse en https, sans paramètre")
        if os.getenv("NEXIS_SMS_PROVIDER", "").strip().lower() == "simulation":
            # Il écrit les codes de connexion dans les journaux.
            erreurs.append("NEXIS_SMS_PROVIDER=simulation interdit hors développement")
        plafond = os.getenv("NEXIS_SMS_DAILY_LIMIT", "").strip()
        if plafond and not plafond.isdigit():
            erreurs.append("NEXIS_SMS_DAILY_LIMIT doit être un nombre entier")

    if role in ROLES_ARGENT:
        passerelle = os.getenv("PAYMENT_GATEWAY", "").strip()
        if env == "production" and passerelle == "simulation":
            erreurs.append("PAYMENT_GATEWAY=simulation interdit en production")
        if env == "test" and passerelle and passerelle != "simulation":
            erreurs.append("PAYMENT_GATEWAY doit valoir simulation en test (jamais d'argent réel)")
        for nom in TAUX:
            _decimal(nom, erreurs, Decimal("0"), Decimal("0.2"))
        for prefixe in MONTANTS_PAR_DEVISE:
            for devise in DEVISES:
                _decimal(f"{prefixe}_{devise}", erreurs, Decimal("0"))
    return erreurs


def verifier(role: str) -> str:
    """À appeler au démarrage : lève ConfigurationInvalide avec tous les
    problèmes à la fois. Rend l'environnement."""
    erreurs = problemes(role)
    if erreurs:
        raise ConfigurationInvalide(
            f"Configuration invalide pour « {role} » ({environnement()}) : " + " ; ".join(erreurs)
        )
    return environnement()
