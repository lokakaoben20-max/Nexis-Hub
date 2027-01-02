"""Rend les pictogrammes 3D avec Blender et écrit les images des apps.

    pip install bpy==5.0.1 pillow numpy      # Python 3.11
    python outils/icones_3d/rendre.py                 # tout
    python outils/icones_3d/rendre.py service_3d_plomberie ...
    python outils/icones_3d/rendre.py --planche /tmp/planche.png [noms]

Chaque rendu (512 px, fond transparent) est recadré sur l'objet, centré avec
la même marge pour tous, réduit à 256 px et écrit dans les deux apps :
Android res/drawable-nodpi/<nom>.png et iOS <catalogue>/<nom>.imageset.
Le rendu est déterministe (graine fixe) : le relancer redonne les mêmes
fichiers. La liste complète est écrite dans icones.json ; verifier.py
contrôle en CI, sans Blender, que les apps ont toutes ces images, identiques
des deux côtés, et rien d'autre.
"""
from __future__ import annotations

import io
import json
import os
import sys
import tempfile
from pathlib import Path

ICI = Path(__file__).resolve().parent
sys.path.insert(0, str(ICI))

from PIL import Image  # noqa: E402

from catalogue import ICONES, SEULES, charger, destinations, fabrique, tous  # noqa: E402

COTE = 256
# Liste de toutes les icônes, relue en CI par verifier.py (qui tourne sans Blender).
MANIFESTE = ICI / "icones.json"
MARGE = 0.04

CONTENTS_IMAGE = {
    "images": [{"filename": "icone.png", "idiom": "universal"}],
    "info": {"author": "xcode", "version": 1},
    "properties": {"template-rendering-intent": "original"},
}


def recadree(chemin: str) -> Image.Image:
    im = Image.open(chemin).convert("RGBA")
    alpha = im.getchannel("A").point(lambda v: 255 if v > 8 else 0)
    boite = alpha.getbbox()
    if boite is None:
        raise SystemExit(f"{chemin} : rendu vide.")
    im = im.crop(boite)
    utile = round(COTE * (1 - 2 * MARGE))
    echelle = utile / max(im.size)
    taille = (max(1, round(im.width * echelle)), max(1, round(im.height * echelle)))
    im = im.resize(taille, Image.LANCZOS)
    sortie = Image.new("RGBA", (COTE, COTE), (0, 0, 0, 0))
    sortie.alpha_composite(im, ((COTE - taille[0]) // 2, (COTE - taille[1]) // 2))
    return sortie


def png(image: Image.Image) -> bytes:
    tampon = io.BytesIO()
    image.save(tampon, format="PNG", optimize=True)
    return tampon.getvalue()


def ecrire(nom: str, image: Image.Image) -> None:
    contenu = png(image)
    android, catalogue_ios = destinations(nom)
    android.parent.mkdir(parents=True, exist_ok=True)
    android.write_bytes(contenu)
    dossier = catalogue_ios / f"{nom}.imageset"
    dossier.mkdir(parents=True, exist_ok=True)
    (dossier / "icone.png").write_bytes(contenu)
    (dossier / "Contents.json").write_text(json.dumps(CONTENTS_IMAGE, indent=2) + "\n")


def planche(noms, sortie, colonnes=8):
    from PIL import ImageDraw, ImageFont
    police = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", 11)
    c = 150
    lignes = (len(noms) + colonnes - 1) // colonnes
    o = Image.new("RGB", (colonnes * c, lignes * (c + 24)), "white")
    d = ImageDraw.Draw(o)
    for k, nom in enumerate(noms):
        x, y = (k % colonnes) * c, (k // colonnes) * (c + 24)
        android, _ = destinations(nom)
        im = Image.open(android).convert("RGBA")
        d.ellipse((x + 10, y + 5, x + 140, y + 135), fill=(206, 230, 253))
        o.paste(im.resize((92, 92), Image.LANCZOS), (x + 29, y + 24), im.resize((92, 92), Image.LANCZOS))
        court = nom.split("_3d_", 1)[-1]
        d.text((x + 4, y + 140), court[:24], fill=(2, 25, 55), font=police)
        d.text((x + 4, y + 153), court[24:48], fill=(2, 25, 55), font=police)
    o.save(sortie)


def main(arguments):
    vers_planche = None
    if "--planche" in arguments:
        i = arguments.index("--planche")
        vers_planche = arguments[i + 1]
        arguments = arguments[:i] + arguments[i + 2:]
    seulement_planche = "--sans-rendu" in arguments
    arguments = [a for a in arguments if a != "--sans-rendu"]
    charger()
    noms = arguments or tous()
    inconnus = [n for n in noms if n not in ICONES and n not in SEULES]
    if inconnus:
        raise SystemExit("Icônes inconnues : " + ", ".join(inconnus))
    if not seulement_planche:
        with tempfile.TemporaryDirectory() as tmp:
            rendus = {}

            def brut(ref):
                if ref not in rendus:
                    rendus[ref] = os.path.join(tmp, ref + ".png")
                    fabrique(ref)().rendre(rendus[ref])
                return rendus[ref]

            for nom in noms:
                ecrire(nom, recadree(brut(nom if nom in ICONES else SEULES[nom])))
    MANIFESTE.write_text(json.dumps({"taille": COTE, "icones": tous()}, indent=1, ensure_ascii=False) + "\n")
    if vers_planche:
        planche(noms, vers_planche)
    return 0


if __name__ == "__main__":
    args = sys.argv[1:]
    if "--" in args:
        args = args[args.index("--") + 1:]
    sys.exit(main(args))
