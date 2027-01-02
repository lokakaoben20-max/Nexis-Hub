"""Images des cartes de l'accueil : du SVG de l'app iOS au dessin Android.

Source unique : les SVG d'app_ios (Assets.xcassets/Carte*.imageset), lus tels
quels par Xcode. Ce script écrit les mêmes dessins pour Android
(res/drawable/carte_*.xml). Ne pas retoucher les fichiers Android à la main.

    python outils/cartes_accueil.py             (écrit)
    python outils/cartes_accueil.py --verifier  (vérifie, pour la CI)

Lit seulement ce que ces dessins utilisent : g (un seul translate + scale, ou
un rotate autour d'un point), path, rect, circle, ellipse.
"""

from __future__ import annotations

import re
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

RACINE = Path(__file__).resolve().parents[1]
SOURCES = RACINE / "app_ios" / "NexisHub" / "Resources" / "Assets.xcassets"
SORTIE = RACINE / "app_android" / "app" / "src" / "main" / "res" / "drawable"


def _n(x: float) -> str:
    return f"{x:.4f}".rstrip("0").rstrip(".") or "0"


def _trace(nom: str, a: dict[str, str]) -> str:
    v = {k: float(a.get(k, 0)) for k in ("x", "y", "width", "height", "cx", "cy", "r", "rx", "ry")}
    if nom == "path":
        return " ".join(a["d"].split())
    if nom == "rect":
        x, y, w, h = v["x"], v["y"], v["width"], v["height"]
        r = min(v["rx"], w / 2, h / 2)
        if r == 0:
            return f"M{_n(x)},{_n(y)}h{_n(w)}v{_n(h)}h{_n(-w)}z"
        arc = f"a{_n(r)},{_n(r)} 0 0 1 "
        return (
            f"M{_n(x + r)},{_n(y)}h{_n(w - 2 * r)}{arc}{_n(r)},{_n(r)}v{_n(h - 2 * r)}{arc}{_n(-r)},{_n(r)}"
            f"h{_n(2 * r - w)}{arc}{_n(-r)},{_n(-r)}v{_n(2 * r - h)}{arc}{_n(r)},{_n(-r)}z"
        )
    rx, ry = (v["r"], v["r"]) if nom == "circle" else (v["rx"], v["ry"])
    arc = f"a{_n(rx)},{_n(ry)} 0 1 1 "
    return f"M{_n(v['cx'] - rx)},{_n(v['cy'])}{arc}{_n(2 * rx)},0{arc}{_n(-2 * rx)},0z"


def _groupe(transformation: str) -> str:
    nombre = r"(-?[\d.]+)"
    if m := re.fullmatch(rf"rotate\({nombre} {nombre} {nombre}\)", transformation):
        return f'android:rotation="{m[1]}" android:pivotX="{m[2]}" android:pivotY="{m[3]}"'
    if m := re.fullmatch(rf"translate\({nombre} {nombre}\) scale\({nombre}\)", transformation):
        return f'android:translateX="{m[1]}" android:translateY="{m[2]}" android:scaleX="{m[3]}" android:scaleY="{m[3]}"'
    raise SystemExit(f"transformation inconnue : {transformation}")


def _elements(parent: ET.Element, marge: str) -> list[str]:
    lignes: list[str] = []
    for e in parent:
        nom, a = e.tag.split("}")[-1], e.attrib
        if nom == "g":
            attributs = _groupe(a["transform"]) if "transform" in a else ""
            lignes += [f"{marge}<group {attributs}>".replace(" >", ">"), *_elements(e, marge + "    "), f"{marge}</group>"]
            continue
        if nom not in ("path", "rect", "circle", "ellipse"):
            raise SystemExit(f"élément inconnu : {nom}")
        attributs = []
        if a.get("fill", "#000000") != "none":
            attributs.append(f'android:fillColor="{a.get("fill", "#000000")}"')
        if "stroke" in a:
            attributs += [f'android:strokeColor="{a["stroke"]}"', f'android:strokeWidth="{a.get("stroke-width", "1")}"']
            if "stroke-linecap" in a:
                attributs.append(f'android:strokeLineCap="{a["stroke-linecap"]}"')
        attributs.append(f'android:pathData="{_trace(nom, a)}"')
        lignes.append(f"{marge}<path {' '.join(attributs)}/>")
    return lignes


def construire(svg: Path) -> str:
    racine = ET.parse(svg).getroot()
    largeur, hauteur = racine.attrib["width"], racine.attrib["height"]
    return "\n".join([
        '<?xml version="1.0" encoding="utf-8"?>',
        f"<!-- Écrit par outils/cartes_accueil.py depuis {svg.name} (app iOS). Ne pas modifier ici. -->",
        '<vector xmlns:android="http://schemas.android.com/apk/res/android"',
        f'    android:width="{largeur}dp" android:height="{hauteur}dp"',
        f'    android:viewportWidth="{largeur}" android:viewportHeight="{hauteur}">',
        *_elements(racine, "    "),
        "</vector>",
        "",
    ])


def main() -> int:
    sources = sorted(SOURCES.glob("Carte*.imageset/*.svg"))
    if not sources:
        raise SystemExit("aucune image de carte trouvée")
    ecarts = []
    for svg in sources:
        sortie = SORTIE / f"{svg.stem}.xml"
        contenu = construire(svg)
        if "--verifier" in sys.argv[1:]:
            if not sortie.exists() or sortie.read_text("utf-8") != contenu:
                ecarts.append(sortie.name)
        else:
            sortie.write_text(contenu, "utf-8")
    if ecarts:
        print("À refaire avec outils/cartes_accueil.py : " + ", ".join(ecarts))
        return 1
    print(f"{len(sources)} images de cartes " + ("à jour" if "--verifier" in sys.argv[1:] else "écrites"))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
