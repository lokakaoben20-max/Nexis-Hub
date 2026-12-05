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
import json
import os
import sys
from decimal import Decimal, InvalidOperation

import nexis_adresses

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
        # Photos envoyées par les personnes (backend/app/fichiers.py) :
        # hébergé, un bucket Cloud Storage, jamais le disque de l'instance.
        "FILES_BUCKET",
        "FILES_ENCRYPTION_KEY",
        # Code de présence des missions sur place (backend/app/presence.py) :
        # sans cette clé, aucun code n'est donné ni vérifié.
        "PRESENCE_CODE_KEY",
    ),
    # API de l'application mobile (backend/app/public.py, rôle Docker
    # `api-app`) : la base, la clé des codes de connexion et le bot qui
    # envoie le code par Telegram.
    "api-app": ("DATABASE_URL", "APP_CODE_HMAC_KEY", "NEXIS_BOT_USERNAME"),
    "taches": ("DATABASE_URL", "BOT_TOKEN", "PAYMENT_GATEWAY"),
    "migration": ("DATABASE_URL",),
    "bot": ("BOT_TOKEN", "BACKEND_BASE_URL", "BACKEND_API_KEY_TELEGRAM", "REDIS_URL", "NEXIS_PUBLIC_URL", "BOT_RUN_MODE"),
    "miniapp": ("BOT_TOKEN", "BACKEND_BASE_URL", "BACKEND_API_KEY_TELEGRAM"),
    # Service WhatsApp (whatsapp_bot/), hébergé. whatsapp_bot/config.py exige
    # en plus ses secrets Meta même en développement.
    "whatsapp": (
        "WHATSAPP_APP_SECRET",
        "WHATSAPP_VERIFY_TOKEN",
        "WHATSAPP_ACCESS_TOKEN",
        "WHATSAPP_PHONE_NUMBER_ID",
        "BACKEND_BASE_URL",
        "BACKEND_API_KEY_WHATSAPP",
        "REDIS_URL",
        "NEXIS_BOT_USERNAME",
        "NEXIS_PUBLIC_URL",
    ),
}
SECRETS = (
    "BACKEND_API_KEY_TELEGRAM",
    "BACKEND_API_KEY_WHATSAPP",
    "APP_CODE_HMAC_KEY",
    "PRESENCE_CODE_KEY",
    "WEBHOOK_SECRET_TOKEN",
    "WHATSAPP_VERIFY_TOKEN",
)
# Envoi par WhatsApp (backend/app/notify_whatsapp.py) : tout ou rien, dans
# chaque processus qui envoie (backend : codes de connexion ; tâches : file
# des notifications). À moitié réglé, un envoi partirait sans signature de
# retour ou échouerait en silence.
EXPEDITEUR_WHATSAPP = ("WHATSAPP_ACCESS_TOKEN", "WHATSAPP_PHONE_NUMBER_ID", "WHATSAPP_CALLBACK_KEY")
ROLES_EXPEDITEUR_WHATSAPP = ("backend", "taches")
ROLES_ARGENT = ("backend", "taches")


class ConfigurationInvalide(RuntimeError):
    pass


def environnement() -> str:
    valeur = os.getenv("APP_ENV", "developpement").strip() or "developpement"
    if valeur not in ENVIRONNEMENTS:
        raise ConfigurationInvalide(f"APP_ENV inconnu : attendu l'un de {', '.join(ENVIRONNEMENTS)}")
    return valeur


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
        requises += ["WEBHOOK_SECRET_TOKEN"]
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
    if role in ROLES_EXPEDITEUR_WHATSAPP:
        poses = [nom for nom in EXPEDITEUR_WHATSAPP if os.getenv(nom, "").strip()]
        if role == "backend" and os.getenv("BACKEND_API_KEY_WHATSAPP", "").strip():
            # Le canal WhatsApp parle au backend : le backend doit pouvoir répondre.
            poses.append("BACKEND_API_KEY_WHATSAPP")
            attendus = EXPEDITEUR_WHATSAPP + ("BACKEND_API_KEY_WHATSAPP",)
        else:
            attendus = EXPEDITEUR_WHATSAPP
        if poses and len(poses) != len(attendus):
            manquants = ", ".join(nom for nom in attendus if nom not in poses)
            erreurs.append(f"WhatsApp à moitié configuré : il manque {manquants}")
        cle_retour = os.getenv("WHATSAPP_CALLBACK_KEY", "").strip()
        if cle_retour and len(cle_retour) < LONGUEUR_MIN_SECRET:
            erreurs.append(f"WHATSAPP_CALLBACK_KEY trop court (au moins {LONGUEUR_MIN_SECRET} caractères)")

    # Adresse publique unique (nexis_adresses.py) ; les anciennes variables
    # sont refusées partout, pour qu'aucun lien ne vise encore le PC.
    for nom in nexis_adresses.anciennes_variables():
        erreurs.append(f"{nom} n'est plus lue : remplace-la par {nexis_adresses.VARIABLE}")
    adresse = os.getenv(nexis_adresses.VARIABLE, "").strip()
    if nexis_adresses.VARIABLE in requises and adresse:
        probleme_adresse = nexis_adresses.probleme(adresse)
        if probleme_adresse:
            erreurs.append(probleme_adresse)

    if "FILES_BUCKET" in requises and os.getenv("FILES_DIR", "").strip():
        erreurs.append("FILES_DIR ne sert qu'en développement : hébergé, les fichiers vont dans FILES_BUCKET")

    cle_fichiers = os.getenv("FILES_ENCRYPTION_KEY", "").strip()
    if "FILES_ENCRYPTION_KEY" in requises and cle_fichiers:
        try:
            longueur = len(base64.urlsafe_b64decode(cle_fichiers))
        except (binascii.Error, ValueError):
            longueur = 0
        if longueur != 32:
            erreurs.append("FILES_ENCRYPTION_KEY doit être 32 octets en base64 (python -m backend.app.fichiers)")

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


# --- Contrat avec l'infrastructure ------------------------------------------------
#
# Ce que chaque rôle doit recevoir une fois hébergé, écrit dans
# infra/contrat_config.json. Terraform (modules/services) refuse tout plan où
# un service ou un Job n'a pas l'une de ces variables : un oubli se voit avant
# le déploiement, pas au démarrage d'une instance. Un test vérifie que le
# fichier suit ce module (python -m nexis_config contrat > infra/contrat_config.json).

def _requises_hebergees(role: str) -> list[str]:
    requises = {"APP_ENV", *ROLES[role]}
    if role == "bot":
        # Hébergé, le bot ne tourne qu'en webhook (voir problemes()).
        requises.add("WEBHOOK_SECRET_TOKEN")
    if role in ROLES_ARGENT:
        requises.update(TAUX)
        requises.update(f"{prefixe}_{devise}" for prefixe in MONTANTS_PAR_DEVISE for devise in DEVISES)
    return sorted(requises)


def contrat() -> dict:
    return {
        "roles": {role: _requises_hebergees(role) for role in sorted(ROLES)},
        # Tout ou rien : exigé dans ces rôles dès que le canal WhatsApp est ouvert.
        "expediteur_whatsapp": {
            "roles": sorted(ROLES_EXPEDITEUR_WHATSAPP),
            "variables": sorted(EXPEDITEUR_WHATSAPP),
        },
    }


def contrat_json() -> str:
    return json.dumps(contrat(), indent=2, ensure_ascii=False, sort_keys=True) + "\n"


if __name__ == "__main__":
    if sys.argv[1:] != ["contrat"]:
        sys.exit("usage : python -m nexis_config contrat > infra/contrat_config.json")
    sys.stdout.write(contrat_json())
