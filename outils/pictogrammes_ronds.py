"""Crée les pictogrammes de services sans leur carré, pour la pastille ronde.

Le carré bleu clair des pictogrammes du catalogue « détruit la beauté » (Ben,
2026-12-26) : les apps posent désormais chaque pictogramme dans un rond, blanc
sur les pastilles bleu clair de l'accueil, bleu doux ailleurs (ServiceTile).
Les icônes du catalogue restent les sources et ne changent pas : ce script
écrit à côté de chacune une variante rond_<nom>.png, détourée avec la même
décomposition des couleurs que l'écran d'ouverture (pictogrammes_ouverture.py),
puis recadrée et centrée pour que tous les pictogrammes aient la même taille
dans le rond.

    python outils/pictogrammes_ronds.py             # écrit les variantes
    python outils/pictogrammes_ronds.py --verifier  # échoue si elles sont périmées

Sources : app_android/app/src/main/res/drawable-nodpi/service_2d_*.png et
specialite_2d_*.png (identiques aux images iOS de Pictogrammes.xcassets et
PictogrammesSpecialites.xcassets, vérifié ici).
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parent))
from pictogrammes_ouverture import (  # noqa: E402
    ANDROID, CONTENTS_IMAGE, IOS, RACINE, _identique, _png, _sur_blanc, transparente,
)

IOS_SPECIALITES = IOS.parent / "PictogrammesSpecialites.xcassets"
PREFIXE = "rond_"
FAMILLES = {"service_2d_": IOS, "specialite_2d_": IOS_SPECIALITES}

# Marge laissée autour du pictogramme recadré, en part du côté de l'image.
MARGE = 0.02


def detouree(source: Path) -> Image.Image:
    """Le pictogramme sans son carré, recadré puis centré dans un carré de la
    taille de la source."""
    image = transparente(_sur_blanc(source))
    boite = image.getbbox()
    if boite is None:
        raise SystemExit(f"{source.name} : aucun pictogramme trouvé.")
    pictogramme = image.crop(boite)
    cote = image.width
    utile = round(cote * (1 - 2 * MARGE))
    echelle = utile / max(pictogramme.size)
    taille = (max(1, round(pictogramme.width * echelle)), max(1, round(pictogramme.height * echelle)))
    pictogramme = pictogramme.resize(taille, Image.LANCZOS)
    sortie = Image.new("RGBA", (cote, cote), (0, 0, 0, 0))
    sortie.alpha_composite(pictogramme, ((cote - taille[0]) // 2, (cote - taille[1]) // 2))
    return sortie


def sources() -> list[tuple[Path, Path]]:
    """Chaque source Android avec le catalogue iOS où vit son double."""
    liste = []
    for prefixe, catalogue in FAMILLES.items():
        for source in sorted(ANDROID.glob(f"{prefixe}*.png")):
            liste.append((source, catalogue))
    return liste


def attendus() -> dict[Path, bytes]:
    fichiers: dict[Path, bytes] = {}
    for source, catalogue in sources():
        nom = source.stem
        ios = catalogue / f"{nom}.imageset" / "icone.png"
        if not ios.exists() or ios.read_bytes() != source.read_bytes():
            raise SystemExit(f"{source.name} diffère entre Android et iOS.")
        png = _png(detouree(source))
        fichiers[ANDROID / f"{PREFIXE}{nom}.png"] = png
        dossier = catalogue / f"{PREFIXE}{nom}.imageset"
        fichiers[dossier / "icone.png"] = png
        fichiers[dossier / "Contents.json"] = (json.dumps(CONTENTS_IMAGE, indent=2) + "\n").encode()
    return fichiers


def main(arguments: list[str]) -> int:
    fichiers = attendus()
    if "--verifier" in arguments:
        perimes = [str(c.relative_to(RACINE)) for c, v in fichiers.items()
                   if not c.exists() or not _identique(c, v)]
        orphelins = [str(c.relative_to(RACINE)) for c in ANDROID.glob(f"{PREFIXE}*.png")
                     if c not in fichiers]
        for catalogue in FAMILLES.values():
            orphelins += [str(c.relative_to(RACINE)) for c in catalogue.glob(f"{PREFIXE}*.imageset")
                          if c / "icone.png" not in fichiers]
        if perimes or orphelins:
            print("Pictogrammes ronds à régénérer :", *perimes, *orphelins, sep="\n  ")
            print("Lancer : python outils/pictogrammes_ronds.py")
            return 1
        print(f"{len(fichiers) // 3} pictogrammes ronds à jour.")
        return 0
    for chemin, contenu in fichiers.items():
        chemin.parent.mkdir(parents=True, exist_ok=True)
        if not chemin.exists() or chemin.read_bytes() != contenu:
            chemin.write_bytes(contenu)
    print(f"{len(fichiers) // 3} pictogrammes ronds écrits.")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
