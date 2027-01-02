"""Registre des pictogrammes 3D et de l'endroit où chacun s'écrit dans les apps.

Familles :
  service_3d_<service>              -> iOS Pictogrammes.xcassets
  specialite_3d_<service>_<code>   -> iOS PictogrammesSpecialites.xcassets
  parcours_3d_<nom>                -> iOS Pictogrammes.xcassets
Chaque fichier d'icônes (services.py, specialites.py, parcours.py) remplit
ICONES avec le décorateur @icone, ou SEULES avec seule() pour montrer un
objet d'objets.py. Une icône = un seul objet (décision de Ben du 2 janvier 2027).
"""
from __future__ import annotations

from pathlib import Path

RACINE = Path(__file__).resolve().parents[2]
ANDROID = RACINE / "app_android" / "app" / "src" / "main" / "res" / "drawable-nodpi"
IOS = RACINE / "app_ios" / "NexisHub" / "Resources"

FAMILLES = {
    "service_3d_": "Pictogrammes.xcassets",
    "specialite_3d_": "PictogrammesSpecialites.xcassets",
    "parcours_3d_": "Pictogrammes.xcassets",
}

ICONES: dict = {}    # nom exporté -> fonction qui renvoie une Scene
OUTILS: dict = {}    # objets nommés, rendus seulement par seule()
SEULES: dict = {}    # nom exporté -> objet de OUTILS ou de ICONES qu'il montre


def icone(nom: str):
    _verifier_nom(nom)

    def deco(f):
        ICONES[nom] = f
        return f
    return deco


def _verifier_nom(nom):
    if not any(nom.startswith(p) for p in FAMILLES):
        raise ValueError(f"{nom} : famille inconnue")
    if nom in ICONES or nom in SEULES:
        raise ValueError(f"{nom} : déjà défini")


def outil(nom: str):
    if nom in OUTILS:
        raise ValueError(f"{nom} : outil déjà défini")

    def deco(f):
        OUTILS[nom] = f
        return f
    return deco


def seule(nom: str, objet: str):
    """Icône qui montre un seul objet déjà modelé (un nom d'OUTILS ou
    d'ICONES), seul et centré : jamais de médaillon ni d'assemblage."""
    _verifier_nom(nom)
    SEULES[nom] = objet


def fabrique(ref: str):
    if ref in ICONES:
        return ICONES[ref]
    if ref in OUTILS:
        return OUTILS[ref]
    raise KeyError(f"objet inconnu : {ref}")


def tous():
    return sorted(ICONES) + sorted(SEULES)


def destinations(nom: str):
    for prefixe, catalogue in FAMILLES.items():
        if nom.startswith(prefixe):
            return ANDROID / f"{nom}.png", IOS / catalogue
    raise ValueError(nom)


def charger():
    import objets  # noqa: F401
    import parcours  # noqa: F401
    import services  # noqa: F401
    import specialites  # noqa: F401
