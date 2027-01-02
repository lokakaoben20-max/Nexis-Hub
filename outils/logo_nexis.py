"""Logo NexisHub dans les apps, le PDF du devis et la console.

Source unique : le kit du logo validé par Ben (le N, décembre 2026), rangé tel
quel dans docs/marque/NexisHub-logo/ (voir son LISEZ-MOI.txt). Ce script ne
dessine rien : il recopie ou traduit ces fichiers là où chaque plateforme les
attend. Pour changer le logo, on remplace le kit puis on relance le script.

Écrit :
- iOS : Assets.xcassets/AppIcon.appiconset/AppIcon-1024.png (icône) et
  LogoBlanc.imageset/LogoBlanc.svg (logo écrit de l'écran de bienvenue) ;
- Android : drawable/ic_launcher_foreground.xml, ic_launcher_monochrome.xml
  (icône adaptative et icône à thème), logo_blanc.xml (logo écrit),
  ic_notification.xml (petite icône des notifications) ;
- backend : pdf/logo-nexishub.svg (en-tête du devis PDF) et
  console_static/favicon.svg (onglet de la console).

Les SVG du kit sont simples (un groupe translate + scale, des chemins pleins) ;
les VectorDrawable Android en sont la traduction exacte. Tout autre contenu
SVG est refusé plutôt que traduit à moitié.

Usage, depuis la racine du dépôt :
    python3 outils/logo_nexis.py             # écrit les fichiers
    python3 outils/logo_nexis.py --verifier  # échoue si un fichier est périmé
"""
from __future__ import annotations

import json
import re
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

RACINE = Path(__file__).resolve().parent.parent
KIT = RACINE / "docs/marque/NexisHub-logo"
IOS = RACINE / "app_ios/NexisHub/Resources/Assets.xcassets"
ANDROID = RACINE / "app_android/app/src/main/res"
BACKEND = RACINE / "backend/app"

SVG_NS = "{http://www.w3.org/2000/svg}"
TRANSFORM = re.compile(r"^translate\((-?[\d.]+)[ ,]+(-?[\d.]+)\) scale\((-?[\d.]+)\)$")
COULEUR = re.compile(r"^#[0-9A-Fa-f]{6}$")

# Petite icône des notifications : le N seul, blanc, dans 24 dp avec 2 dp de
# marge (zone utile de 20 dp, comme le demandent les règles Android).
NOTIFICATION_DP = 24
NOTIFICATION_UTILE = 20

# Hauteur du logo écrit Android en dp : le rapport largeur/hauteur suit le kit.
LOGO_HAUTEUR_DP = 24

# Anciens fichiers remplacés par les VectorDrawable : ils ne doivent plus exister.
OBSOLETES = [
    *(ANDROID / f"mipmap-{d}" / nom
      for d in ("mdpi", "hdpi", "xhdpi", "xxhdpi", "xxxhdpi")
      for nom in ("ic_launcher.png", "ic_launcher_foreground.png")),
    RACINE / "docs/marque/logo-nexis-hub-blanc.svg",
    RACINE / "docs/marque/logo-nexis-hub-bleu.svg",
    BACKEND / "pdf/logo-nexis-hub-bleu.svg",
]


def _lire_svg(chemin: Path) -> dict:
    """viewBox, transformation du groupe et chemins (d, couleur) d'un SVG du kit."""
    racine = ET.parse(chemin).getroot()
    vue = [float(v) for v in racine.attrib["viewBox"].split()]
    if vue[0] != 0 or vue[1] != 0:
        raise SystemExit(f"{chemin.name} : viewBox qui ne part pas de 0 0.")
    enfants = list(racine)
    fond = None
    if enfants and enfants[0].tag == SVG_NS + "rect":
        fond = enfants.pop(0).attrib["fill"]
    if len(enfants) != 1 or enfants[0].tag != SVG_NS + "g":
        raise SystemExit(f"{chemin.name} : un seul groupe attendu sous <svg>.")
    groupe = enfants[0]
    forme = TRANSFORM.match(groupe.attrib.get("transform", ""))
    if not forme:
        raise SystemExit(f"{chemin.name} : transformation non prise en charge.")
    chemins = []
    for element in groupe:
        if element.tag != SVG_NS + "path" or set(element.attrib) != {"d", "fill"}:
            raise SystemExit(f"{chemin.name} : seul <path d fill> est pris en charge.")
        if not COULEUR.match(element.attrib["fill"]):
            raise SystemExit(f"{chemin.name} : couleur {element.attrib['fill']} non prise en charge.")
        chemins.append((element.attrib["d"], element.attrib["fill"]))
    return {
        "largeur": vue[2], "hauteur": vue[3], "fond": fond,
        "tx": float(forme[1]), "ty": float(forme[2]), "echelle": float(forme[3]),
        "chemins": chemins,
    }


def _nombre(v: float) -> str:
    texte = f"{v:.5f}".rstrip("0").rstrip(".")
    return "0" if texte in ("-0", "") else texte


def _android(couleur: str) -> str:
    return "#FF" + couleur[1:].upper()


def _vector(svg: dict, largeur_dp: float, hauteur_dp: float, *, blanc: bool = False,
            cadre: tuple[float, float, float] | None = None, viewport: tuple[float, float] | None = None,
            note: str) -> bytes:
    """VectorDrawable équivalent au SVG ; cadre = (tx, ty, échelle) d'un groupe extérieur."""
    vw, vh = viewport or (svg["largeur"], svg["hauteur"])
    lignes = [
        '<?xml version="1.0" encoding="utf-8"?>',
        "<!-- Généré par outils/logo_nexis.py depuis docs/marque/NexisHub-logo/ : ne pas modifier à la main.",
        f"     {note} -->",
        '<vector xmlns:android="http://schemas.android.com/apk/res/android"',
        f'    android:width="{_nombre(largeur_dp)}dp"',
        f'    android:height="{_nombre(hauteur_dp)}dp"',
        f'    android:viewportWidth="{_nombre(vw)}"',
        f'    android:viewportHeight="{_nombre(vh)}">',
    ]
    retrait = "    "
    if cadre:
        lignes.append(f'{retrait}<group android:translateX="{_nombre(cadre[0])}" '
                      f'android:translateY="{_nombre(cadre[1])}" '
                      f'android:scaleX="{_nombre(cadre[2])}" android:scaleY="{_nombre(cadre[2])}">')
        retrait += "    "
    # Comme en SVG, translate(t) scale(s) : Android met à l'échelle puis déplace.
    lignes.append(f'{retrait}<group android:translateX="{_nombre(svg["tx"])}" '
                  f'android:translateY="{_nombre(svg["ty"])}" '
                  f'android:scaleX="{_nombre(svg["echelle"])}" android:scaleY="{_nombre(svg["echelle"])}">')
    for d, couleur in svg["chemins"]:
        lignes.append(f'{retrait}    <path android:fillColor="{"#FFFFFFFF" if blanc else _android(couleur)}"')
        lignes.append(f'{retrait}        android:pathData="{d}" />')
    lignes.append(f"{retrait}</group>")
    if cadre:
        lignes.append("    </group>")
    lignes.append("</vector>")
    return ("\n".join(lignes) + "\n").encode()


def _contents(images: list[dict], proprietes: dict | None = None) -> bytes:
    donnees: dict = {"images": images, "info": {"author": "xcode", "version": 1}}
    if proprietes:
        donnees["properties"] = proprietes
    return (json.dumps(donnees, indent=2) + "\n").encode()


def attendus() -> dict[Path, bytes]:
    icones = KIT / "4-icones-app"
    horizontal_blanc = KIT / "1-logo-horizontal/SVG/NexisHub-logo-horizontal-blanc-seul.svg"
    symbole_blanc = KIT / "3-symbole/SVG/NexisHub-symbole-blanc-seul.svg"

    avant_plan = _lire_svg(icones / "android-avant-plan.svg")
    monochrome = _lire_svg(icones / "android-monochrome.svg")
    logo = _lire_svg(horizontal_blanc)
    symbole = _lire_svg(symbole_blanc)

    echelle = NOTIFICATION_UTILE / max(symbole["largeur"], symbole["hauteur"])
    cadre = ((NOTIFICATION_DP - symbole["largeur"] * echelle) / 2,
             (NOTIFICATION_DP - symbole["hauteur"] * echelle) / 2, echelle)

    return {
        # iOS
        IOS / "AppIcon.appiconset/AppIcon-1024.png": (icones / "ios-1024.png").read_bytes(),
        IOS / "LogoBlanc.imageset/LogoBlanc.svg": horizontal_blanc.read_bytes(),
        IOS / "LogoBlanc.imageset/Contents.json": _contents(
            [{"filename": "LogoBlanc.svg", "idiom": "universal"}],
            {"preserves-vector-representation": True, "template-rendering-intent": "original"}),
        # Android : icône adaptative 108 dp (zone sûre de 72 dp au centre).
        ANDROID / "drawable/ic_launcher_foreground.xml": _vector(
            avant_plan, 108, 108, note="Avant-plan de l'icône adaptative (fond : @color/nexis_brand)."),
        ANDROID / "drawable/ic_launcher_monochrome.xml": _vector(
            monochrome, 108, 108, note="Icône à thème d'Android 13+ (une seule couleur)."),
        ANDROID / "drawable/logo_blanc.xml": _vector(
            logo, logo["largeur"] / logo["hauteur"] * LOGO_HAUTEUR_DP, LOGO_HAUTEUR_DP,
            note="Logo écrit blanc de l'écran de bienvenue."),
        ANDROID / "drawable/ic_notification.xml": _vector(
            symbole, NOTIFICATION_DP, NOTIFICATION_DP, blanc=True, cadre=cadre,
            viewport=(NOTIFICATION_DP, NOTIFICATION_DP),
            note="Petite icône des notifications : le N seul, blanc, avec 2 dp de marge."),
        # Backend
        BACKEND / "pdf/logo-nexishub.svg":
            (KIT / "1-logo-horizontal/SVG/NexisHub-logo-horizontal-couleur-fond-clair.svg").read_bytes(),
        BACKEND / "console_static/favicon.svg": (KIT / "6-site-web/favicon.svg").read_bytes(),
    }


def main(arguments: list[str]) -> int:
    fichiers = attendus()
    if "--verifier" in arguments:
        perimes = [str(c.relative_to(RACINE)) for c, v in fichiers.items()
                   if not c.exists() or c.read_bytes() != v]
        restes = [str(c.relative_to(RACINE)) for c in OBSOLETES if c.exists()]
        if perimes or restes:
            print("Logo à régénérer :", *perimes, *(f"{r} (à supprimer)" for r in restes), sep="\n  ")
            print("Lancer : python outils/logo_nexis.py")
            return 1
        print(f"Logo à jour ({len(fichiers)} fichiers).")
        return 0
    for chemin, contenu in fichiers.items():
        chemin.parent.mkdir(parents=True, exist_ok=True)
        if not chemin.exists() or chemin.read_bytes() != contenu:
            chemin.write_bytes(contenu)
    for chemin in OBSOLETES:
        chemin.unlink(missing_ok=True)
    print(f"Logo écrit ({len(fichiers)} fichiers).")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
