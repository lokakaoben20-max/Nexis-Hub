"""Envoi des SMS de connexion à l'application.

Ce module ne décide de rien : `backend/app/app_auth.py` dit à qui un SMS part
et avec quel texte, ce module le remet au fournisseur choisi.

Aucun fournisseur réel n'est branché : le choix (et la dépense) revient à Ben.
Tant que `NEXIS_SMS_PROVIDER` est vide, `configured()` est faux et l'app ne
montre pas le SMS. Pour en brancher un :

1. écrire sa classe ici (`name`, `ready()`, `send()`), avec ses secrets lus
   dans l'environnement, et l'ajouter à `PROVIDERS` ;
2. ajouter ses variables à `.env.example` et ses cas de panne aux tests
   (`backend/tests/test_app_auth_sms.py`) ;
3. régler le plafond `NEXIS_SMS_DAILY_LIMIT`.

`simulation` écrit le SMS dans la console du PC de développement, pour essayer
le parcours sans rien payer. Il est refusé partout ailleurs : un code de
connexion ne doit jamais finir dans un journal en ligne.
"""

from __future__ import annotations

import logging
import os
from typing import Protocol

import nexis_config

PROVIDER_ENV = "NEXIS_SMS_PROVIDER"
# Au-delà d'un SMS, chaque morceau se paie. 160 caractères de l'alphabet GSM.
MAX_LENGTH = 160
# Alphabet GSM 03.38 sans la table d'extension : une seule lettre hors de lui
# (« ê », « ’ ») fait passer le SMS à 70 caractères, donc à deux SMS payés.
GSM_ALPHABET = frozenset(
    "@£$¥èéùìòÇ\nØø\rÅåΔ_ΦΓΛΩΠΨΣΘΞÆæßÉ !\"#¤%&'()*+,-./0123456789:;<=>?"
    "¡ABCDEFGHIJKLMNOPQRSTUVWXYZÄÖÑÜ§¿abcdefghijklmnopqrstuvwxyzäöñüà"
)

logger = logging.getLogger("nexis.sms")


class Provider(Protocol):
    name: str

    def ready(self) -> bool:
        """Ses réglages sont complets."""

    def send(self, phone: str, text: str) -> bool:
        """Vrai si le fournisseur a pris le SMS. Peut lever : `send` ci-dessous
        en fait un échec."""


class Simulation:
    name = "simulation"

    def ready(self) -> bool:
        return nexis_config.environnement() == "developpement"

    def send(self, phone: str, text: str) -> bool:
        print(f"[SMS simulé] {phone} : {text}")
        return True


PROVIDERS: dict[str, type] = {Simulation.name: Simulation}


def provider() -> Provider | None:
    chosen = PROVIDERS.get(os.getenv(PROVIDER_ENV, "").strip().lower())
    if chosen is None:
        return None
    built = chosen()
    return built if built.ready() else None


def configured() -> bool:
    return provider() is not None


def fits_one_sms(text: str) -> bool:
    return len(text) <= MAX_LENGTH and all(letter in GSM_ALPHABET for letter in text)


def send(phone: str, text: str) -> bool:
    """Un seul essai, sans renvoi automatique : la personne redemande un code
    dans l'app, sous les limites habituelles. Ni le numéro ni le texte ne sont
    écrits dans les journaux."""
    current = provider()
    if current is None:
        return False
    try:
        return bool(current.send(phone, text))
    except Exception as error:  # noqa: BLE001 - toute panne du fournisseur est un échec d'envoi
        logger.error("Le fournisseur de SMS %s n'a pas pris l'envoi (%s)", current.name, type(error).__name__)
        return False
