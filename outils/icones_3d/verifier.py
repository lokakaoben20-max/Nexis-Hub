"""Contrôle, sans Blender, que les apps ont exactement les pictogrammes 3D.

    python outils/icones_3d/verifier.py

- chaque icône de icones.json existe côté Android (drawable-nodpi) et côté
  iOS (<catalogue>/<nom>.imageset), avec le même PNG carré et transparent ;
- aucune image service_3d_, specialite_3d_ ou parcours_3d_ en trop ;
- jamais deux fois la même image : une icône par service, par spécialité et
  par étape (décision de Ben du 2 janvier 2027) ;
- chaque pictogramme nommé dans le code des apps existe.
icones.json est écrit par rendre.py à chaque rendu.
"""
from __future__ import annotations

import json
import re
import struct
import sys
from pathlib import Path

ICI = Path(__file__).resolve().parent
sys.path.insert(0, str(ICI))

from catalogue import ANDROID, FAMILLES, IOS, RACINE, destinations  # noqa: E402

CODE = [
    RACINE / "app_android/app/src/main/java/com/nexishub/app/ui/Pictogrammes.kt",
    RACINE / "app_android/app/src/main/java/com/nexishub/app/ui/PictogrammesSpecialites.kt",
    RACINE / "app_android/app/src/main/java/com/nexishub/app/ui/PictoParcours.kt",
    RACINE / "app_ios/NexisHub/Design/Pictogrammes.swift",
    RACINE / "app_ios/NexisHub/Design/PictogrammesSpecialites.swift",
]


def _taille_png(contenu: bytes):
    if contenu[:8] != b"\x89PNG\r\n\x1a\n":
        return None
    largeur, hauteur, _, type_couleur = struct.unpack(">IIBB", contenu[16:26])
    return largeur, hauteur, type_couleur


def erreurs() -> list[str]:
    manifeste = json.loads((ICI / "icones.json").read_text(encoding="utf-8"))
    cote, noms = manifeste["taille"], manifeste["icones"]
    fautes = []
    vues: dict[bytes, str] = {}
    for nom in noms:
        android, catalogue = destinations(nom)
        ios = catalogue / f"{nom}.imageset" / "icone.png"
        if not android.exists() or not ios.exists():
            fautes.append(f"{nom} : image absente d'une des apps")
            continue
        contenu = android.read_bytes()
        if contenu in vues:
            fautes.append(f"{nom} : même image que {vues[contenu]}")
        vues.setdefault(contenu, nom)
        if ios.read_bytes() != contenu:
            fautes.append(f"{nom} : image différente entre Android et iOS")
        if _taille_png(contenu) != (cote, cote, 6):
            fautes.append(f"{nom} : PNG {cote}x{cote} avec transparence attendu")
        if not (catalogue / f"{nom}.imageset" / "Contents.json").exists():
            fautes.append(f"{nom} : Contents.json absent")
    attendus = set(noms)
    for prefixe, catalogue in FAMILLES.items():
        for f in ANDROID.glob(f"{prefixe}*.png"):
            if f.stem not in attendus:
                fautes.append(f"{f.name} : image Android en trop")
        for d in (IOS / catalogue).glob(f"{prefixe}*.imageset"):
            if d.name.removesuffix(".imageset") not in attendus:
                fautes.append(f"{d.name} : image iOS en trop")
    for fichier in CODE:
        texte = fichier.read_text(encoding="utf-8")
        for nom in set(re.findall(r"\b((?:service|specialite|parcours)_3d_[a-z0-9_]+)", texte)):
            if nom not in attendus:
                fautes.append(f"{fichier.name} nomme {nom}, qui n'existe pas")
    parcours_swift = (RACINE / "app_ios/NexisHub/Screens/PictoParcours.swift").read_text(encoding="utf-8")
    cas = re.findall(r'case ([a-zA-Z, ]+?)(?: = "([a-z_]+)")?\n', parcours_swift)
    valeurs = []
    for noms_cas, valeur in cas:
        if valeur:
            valeurs.append(valeur)
        else:
            valeurs += [re.sub(r"([A-Z])", lambda m: "_" + m.group(1).lower(), n.strip()) for n in noms_cas.split(",")]
    for v in valeurs:
        if f"parcours_3d_{v}" not in attendus:
            fautes.append(f"PictoParcours.swift : parcours_3d_{v} n'existe pas")
    return fautes


def main() -> int:
    fautes = erreurs()
    if fautes:
        print("Pictogrammes 3D à corriger :", *fautes, sep="\n  ")
        print("Rendu : python outils/icones_3d/rendre.py (Blender, voir l'en-tête du fichier)")
        return 1
    print("Pictogrammes 3D à jour.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
