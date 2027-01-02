"""Rend les pictogrammes 3D avec Blender et écrit les images des apps.

    pip install bpy==5.0.1 pillow numpy      # Python 3.11
    python outils/icones_3d/rendre.py                 # tout
    python outils/icones_3d/rendre.py service_3d_plomberie_tuyau ...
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

from catalogue import DUOS, ICONES, charger, destinations, fabrique, tous  # noqa: E402

COTE = 256
# Liste de toutes les icônes, relue en CI par verifier.py (qui tourne sans Blender).
MANIFESTE = ICI / "icones.json"
MARGE = 0.04

CONTENTS_IMAGE = {
    "images": [{"filename": "icone.png", "idiom": "universal"}],
    "info": {"author": "xcode", "version": 1},
    "properties": {"template-rendering-intent": "original"},
}


def _objet(chemin: str) -> Image.Image:
    im = Image.open(chemin).convert("RGBA")
    alpha = im.getchannel("A").point(lambda v: 255 if v > 8 else 0)
    boite = alpha.getbbox()
    if boite is None:
        raise SystemExit(f"{chemin} : rendu vide.")
    return im.crop(boite)


def _dans(im: Image.Image, cote: int) -> Image.Image:
    echelle = cote / max(im.size)
    return im.resize((max(1, round(im.width * echelle)), max(1, round(im.height * echelle))), Image.LANCZOS)


def assemblee(principal: str, second: str | None) -> Image.Image:
    """Objet principal, et le second en médaillon en bas à droite, détaché
    du premier par un bord blanc."""
    if second is None:
        return recadree(principal)
    from PIL import ImageFilter
    utile = round(COTE * (1 - 2 * MARGE))
    grand = _dans(_objet(principal), round(utile * 0.84))
    # Un outil long et fin (tournevis, pinceau) a la même surface qu'un
    # objet trapu, donc un plus grand côté.
    objet = _objet(second)
    allonge = max(objet.size) / max(1, min(objet.size))
    petit = _dans(objet, round(utile * min(0.72, 0.52 * allonge ** 0.35)))
    sortie = Image.new("RGBA", (COTE, COTE), (0, 0, 0, 0))
    m = round(COTE * MARGE)
    sortie.alpha_composite(grand, (m + (round(utile * 0.84) - grand.width) // 2, m + (round(utile * 0.84) - grand.height) // 2))
    bord = 7
    halo = Image.new("RGBA", (petit.width + 2 * bord, petit.height + 2 * bord), (0, 0, 0, 0))
    halo.alpha_composite(petit, (bord, bord))
    masque = halo.getchannel("A").filter(ImageFilter.MaxFilter(2 * bord + 1)).filter(ImageFilter.GaussianBlur(1))
    blanc = Image.new("RGBA", halo.size, (255, 255, 255, 255))
    blanc.putalpha(masque)
    x = COTE - m - petit.width - bord + bord // 2
    y = COTE - m - petit.height - bord + bord // 2
    sortie.alpha_composite(blanc, (x - bord, y - bord))
    sortie.alpha_composite(petit, (x, y))
    return sortie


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
        d.ellipse((x + 112, y + 104, x + 146, y + 138), fill=(206, 230, 253))
        p = im.resize((22, 22), Image.LANCZOS)
        o.paste(p, (x + 118, y + 110), p)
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
    inconnus = [n for n in noms if n not in ICONES and n not in DUOS]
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
                if nom in ICONES:
                    ecrire(nom, recadree(brut(nom)))
                else:
                    principal, second = DUOS[nom]
                    ecrire(nom, assemblee(brut(principal), brut(second) if second else None))
    MANIFESTE.write_text(json.dumps({"taille": COTE, "icones": tous()}, indent=1, ensure_ascii=False) + "\n")
    if vers_planche:
        planche(noms, vers_planche)
    return 0


if __name__ == "__main__":
    args = sys.argv[1:]
    if "--" in args:
        args = args[args.index("--") + 1:]
    sys.exit(main(args))
