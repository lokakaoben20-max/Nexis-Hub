"""Carte des 24 communes de Kinshasa pour « Utiliser ma position ».

Source : OpenStreetMap RDC sur HDX (OSM_RDC_communes_221005, 5 octobre 2022),
© les contributeurs d'OpenStreetMap, licence ODbL. La carte tirée d'ici reste
sous ODbL (app_android/licences/OpenStreetMap-ODbL.txt).

Le téléphone cherche la commune lui-même dans ce fichier : la position ne
quitte pas l'appareil et aucun service n'est appelé.

    python3 outils/communes_kinshasa.py chemin/OSM_RDC_communes_221005.shp
    python3 outils/communes_kinshasa.py --verifier

Le premier lit le shapefile (pyshp), garde les communes de Kinshasa, leur donne
les noms de l'app, simplifie les contours (environ 20 m) et écrit le même JSON
dans les deux apps. Le second refait les contrôles sur le JSON déjà écrit.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

RACINE = Path(__file__).resolve().parent.parent
SORTIES = (
    RACINE / "app_ios/NexisHub/Resources/communes_kinshasa.json",
    RACINE / "app_android/app/src/main/assets/communes_kinshasa.json",
)
COMMUNES_APP = (
    "Bandalungwa", "Barumbu", "Bumbu", "Gombe", "Kalamu", "Kasa-Vubu",
    "Kimbanseke", "Kinshasa", "Kintambo", "Kisenso", "Lemba", "Limete",
    "Lingwala", "Makala", "Maluku", "Masina", "Matete", "Mont-Ngafula",
    "N'djili", "Ngaba", "Ngaliema", "Ngiri-Ngiri", "N'sele", "Selembao",
)
NOMS_OSM = {"Nsele": "N'sele", "Mont Ngafula": "Mont-Ngafula", "Ndjili": "N'djili"}
TOLERANCE = 0.0002  # degrés, environ 22 m
# Points connus : (nom, longitude, latitude, commune attendue).
REPERES = (
    ("Bandal, place Moulaert", 15.2817, -4.3417, "Bandalungwa"),
    ("Kasa-Vubu, marché", 15.3039, -4.3422, "Kasa-Vubu"),
    ("Gombe, boulevard du 30 Juin", 15.3090, -4.3050, "Gombe"),
)


def simplifier(points: list[tuple[float, float]], tol: float) -> list[tuple[float, float]]:
    """Douglas-Peucker, sans pile récursive."""
    if len(points) < 4:
        return points
    garder = [False] * len(points)
    garder[0] = garder[-1] = True
    piles = [(0, len(points) - 1)]
    while piles:
        a, b = piles.pop()
        (x1, y1), (x2, y2) = points[a], points[b]
        dx, dy = x2 - x1, y2 - y1
        n = (dx * dx + dy * dy) ** 0.5
        loin, idx = 0.0, -1
        for i in range(a + 1, b):
            x, y = points[i]
            d = abs(dy * (x - x1) - dx * (y - y1)) / n if n else ((x - x1) ** 2 + (y - y1) ** 2) ** 0.5
            if d > loin:
                loin, idx = d, i
        if loin > tol and idx > 0:
            garder[idx] = True
            piles += [(a, idx), (idx, b)]
    return [p for p, k in zip(points, garder) if k]


def dans(lon: float, lat: float, anneaux: list[list[float]]) -> bool:
    """Pair-impair sur tous les anneaux : les trous comptent d'eux-mêmes."""
    dedans = False
    for r in anneaux:
        n = len(r) // 2
        j = n - 1
        for i in range(n):
            xi, yi, xj, yj = r[2 * i], r[2 * i + 1], r[2 * j], r[2 * j + 1]
            if (yi > lat) != (yj > lat) and lon < (xj - xi) * (lat - yi) / (yj - yi) + xi:
                dedans = not dedans
            j = i
    return dedans


def verifier(carte: dict) -> None:
    noms = [c["nom"] for c in carte["communes"]]
    assert sorted(noms) == sorted(COMMUNES_APP), f"communes : {sorted(set(noms) ^ set(COMMUNES_APP))}"
    for nom, lon, lat, attendue in REPERES:
        trouvees = [c["nom"] for c in carte["communes"] if dans(lon, lat, c["anneaux"])]
        assert trouvees == [attendue], f"{nom} : {trouvees}, attendu {attendue}"
    # Les contours simplifiés ne doivent presque pas se chevaucher : sur une
    # grille d'environ 550 m, un point au plus dans deux communes sur cent.
    doubles = total = 0
    for i in range(160):
        for j in range(120):
            lon, lat = 15.15 + i * 0.005, -4.75 + j * 0.005
            k = sum(dans(lon, lat, c["anneaux"]) for c in carte["communes"])
            total += k > 0
            doubles += k > 1
    assert total > 1000 and doubles * 100 <= total, f"chevauchements : {doubles} sur {total}"
    print(f"Carte des communes à jour : {len(noms)} communes, {len(REPERES)} repères bons.")


def construire(shp: str) -> dict:
    import shapefile  # pyshp

    lecteur = shapefile.Reader(shp)
    communes = []
    for rec, forme in zip(lecteur.records(), lecteur.shapes()):
        if rec["is_in_admi"] != "Kinshasa":
            continue
        nom = NOMS_OSM.get(rec["name"], rec["name"])
        bornes = list(forme.parts) + [len(forme.points)]
        anneaux = []
        for a, b in zip(bornes, bornes[1:]):
            pts = simplifier([tuple(p) for p in forme.points[a:b]], TOLERANCE)
            if len(pts) >= 4:
                anneaux.append([round(v, 5) for p in pts for v in p])
        communes.append({"nom": nom, "anneaux": anneaux})
    communes.sort(key=lambda c: COMMUNES_APP.index(c["nom"]) if c["nom"] in COMMUNES_APP else 99)
    return {
        "source": "OpenStreetMap RDC (HDX), 5 octobre 2022",
        "attribution": "© les contributeurs d'OpenStreetMap",
        "licence": "ODbL 1.0",
        "communes": communes,
    }


def main() -> None:
    if sys.argv[1:] == ["--verifier"]:
        cartes = [json.loads(p.read_text()) for p in SORTIES]
        assert cartes[0] == cartes[1], "les deux apps n'ont pas la même carte"
        verifier(cartes[0])
        return
    carte = construire(sys.argv[1])
    verifier(carte)
    texte = json.dumps(carte, ensure_ascii=False, separators=(",", ":"))
    for p in SORTIES:
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(texte)
    print(f"Écrit {len(texte) // 1024} Ko dans les deux apps.")


if __name__ == "__main__":
    main()
