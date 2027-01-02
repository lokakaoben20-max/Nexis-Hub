"""Pictogrammes 3D du parcours de demande (lieu, mode, étapes)."""
import math

from catalogue import OUTILS, icone, outil, seule
from volume import Scene, cercle, rect  # noqa: F401

P = "parcours_3d_"


@icone(P + "sur_place")
def _():
    """Boîte à outils : le prestataire vient faire le travail sur place."""
    s = Scene("face")
    s.pave(2.1, 1.2, 0.9, (0, 0, -0.35), c="D", r=0.14)
    s.pave(2.12, 0.12, 0.92, (0, 0, 0.1), c="B", r=0.04)
    s.pave(0.4, 0.22, 0.1, (0, -0.47, 0.1), c="S", r=0.05)
    s.tore(0.45, 0.09, (0, 0, 0.3), (90, 0, 0), "B", arc=180)
    s.baton((-0.45, 0, 0.3), (-0.45, 0, 0.25), 0.09, "B")
    s.baton((0.45, 0, 0.3), (0.45, 0, 0.25), 0.09, "B")
    s.baton((-0.7, 0.1, 0.35), (-0.2, 0.1, 0.75), 0.07, "M")       # manche de clé qui dépasse
    s.pave(0.3, 0.2, 0.3, (0.55, 0.1, 0.45), rot=(0, 20, 0), c="M", r=0.06)
    return s


@icone(P + "a_distance")
def _():
    s = Scene("face")
    s.pave(2.0, 1.3, 0.12, (0, 0.35, 0.45), c="D", r=0.1)
    s.pave(1.75, 1.05, 0.04, (0, 0.27, 0.45), c="S", r=0.05)
    for k, R in enumerate((0.55, 0.35)):
        s.plaque([(R * math.cos(math.radians(a)), R * math.sin(math.radians(a))) for a in range(45, 136, 5)]
                 + [((R - 0.12) * math.cos(math.radians(a)), (R - 0.12) * math.sin(math.radians(a))) for a in range(135, 44, -5)],
                 0.1, (0, 0.22, 0.2), c="B", biseau=0.04)
    s.boule(0.08, (0, 0.2, 0.22), c="B")
    s.plaque([(-1.3, 0), (1.3, 0), (1.15, 0.9), (-1.15, 0.9)], 0.1, (0, -0.15, -0.3), (-80, 0, 0), "B", 0.04)
    return s


@icone(P + "maison")
def _():
    s = Scene("face")
    s.plaque([(-1.15, 0.05), (0, 1.1), (1.15, 0.05), (0.85, 0.05), (0.85, -1.0), (-0.85, -1.0), (-0.85, 0.05)], 0.6, c="D", biseau=0.15)
    s.pave(0.5, 0.7, 0.1, (0, -0.31, -0.65), c="M", r=0.08)
    s.pave(0.2, 0.6, 0.4, (0.6, 0, 0.75), c="B", r=0.05)
    return s


@icone(P + "appartement")
def _():
    s = Scene("face")
    s.pave(1.5, 2.3, 0.9, c="D", r=0.1)
    for i in range(4):
        for j in range(2):
            s.pave(0.38, 0.32, 0.05, (-0.33 + j * 0.66, -0.46, 0.75 - i * 0.5), c="S", r=0.05)
    s.pave(1.7, 0.1, 0.35, (0, -0.35, 0.0), c="M", r=0.04)
    return s


@icone(P + "bureau")
def _():
    """Bureau de travail : table, écran et chaise."""
    s = Scene("dessus")
    s.pave(2.2, 0.16, 1.0, (0, 0, -0.1), c="D", r=0.05)           # plateau
    for x in (-0.95, 0.95):
        s.pave(0.12, 0.9, 0.9, (x, 0, -0.6), c="D", r=0.04)
    s.pave(1.1, 0.7, 0.08, (0.15, 0.25, 0.42), c="B", r=0.06)      # écran
    s.pave(0.95, 0.56, 0.02, (0.15, 0.2, 0.43), c="S", r=0.04)
    s.baton((0.15, 0.3, 0.05), (0.15, 0.3, 0.1), 0.08, "B")
    s.pave(0.5, 0.1, 0.25, (0.15, 0.3, 0.0), c="B", r=0.04)
    s.pave(0.7, 0.08, 0.2, (-0.55, -0.15, 0.01), c="L", r=0.03)    # clavier
    s.pave(0.6, 0.6, 0.12, (-0.2, -0.95, -0.45), c="M", r=0.06)    # chaise
    s.pave(0.6, 0.12, 0.6, (-0.2, -1.22, -0.1), c="M", r=0.06)
    s.baton((-0.2, -0.95, -0.5), (-0.2, -0.95, -1.0), 0.05, "B")
    return s


@icone(P + "commerce")
def _():
    s = Scene("face")
    s.pave(2.0, 1.4, 0.8, (0, 0, -0.4), c="D", r=0.1)
    for k in range(5):
        s.boule(0.24, (-0.8 + k * 0.4, -0.35, 0.45), (1, 1.6, 1), c="W" if k % 2 else "M")
    s.pave(2.2, 0.2, 0.9, (0, 0, 0.6), c="B", r=0.06)
    s.pave(0.8, 0.6, 0.05, (-0.45, -0.42, -0.55), c="S", r=0.05)
    s.pave(0.45, 0.9, 0.05, (0.55, -0.42, -0.65), c="M", r=0.05)
    return s


@icone(P + "site_industriel")
def _():
    s = Scene("face")
    s.plaque([(-1.2, -0.8), (1.2, -0.8), (1.2, 0.35), (0.6, 0.0), (0.6, 0.35), (0.0, 0.0), (0.0, 0.35), (-0.6, 0.0), (-0.6, 0.35), (-1.2, 0.0)], 0.9, c="D", biseau=0.08)
    s.pave(0.3, 1.1, 0.3, (0.95, 0, 0.55), c="B", r=0.05)
    for k, r in enumerate((0.16, 0.22, 0.28)):
        s.boule(r, (0.95 - 0.15 * k, 0, 1.2 + 0.28 * k), c="M")
    for x in (-0.8, -0.3, 0.2):
        s.pave(0.3, 0.25, 0.05, (x, -0.46, -0.45), c="S", r=0.04)
    return s


@icone(P + "adresse")
def _():
    s = Scene("dessus")
    s.plaque([(-1.2, -0.8), (-0.4, -0.6), (0.4, -0.8), (1.2, -0.6), (1.2, 0.8), (0.4, 0.6), (-0.4, 0.8), (-1.2, 0.6)], 0.08, (0, 0, -0.7), (-90, 0, 0), "M", 0.03)
    pts = [(0.5 * math.cos(math.radians(a)), 0.35 + 0.5 * math.sin(math.radians(a))) for a in range(-40, 221, 10)] + [(0, -0.6)]
    s.plaque(pts, 0.4, (0, 0, 0.1), c="D", biseau=0.15, trous=[cercle(0.2, 0, 0.35, n=32)])
    return s


@icone(P + "recapitulatif")
def _():
    s = Scene("face")
    s.pave(1.6, 2.0, 0.2, c="D", r=0.16)
    s.pave(0.7, 0.35, 0.3, (0, 0, 1.0), c="B", r=0.1)
    for k in range(3):
        z = 0.45 - k * 0.45
        s.tube([(-0.55, -0.12, z), (-0.45, -0.12, z - 0.1), (-0.28, -0.12, z + 0.12)], 0.045, "W", lisse=False)
        s.baton((-0.05, -0.12, z), (0.5, -0.12, z), 0.06, "S")
    return s


@outil("plus")
def _():
    s = Scene("face")
    s.cyl(1.0, 0.35, (0, 0, 0), (90, 0, 0), "B", 0.12)
    s.baton((-0.5, -0.2, 0), (0.5, -0.2, 0), 0.13, "W")
    s.baton((0, -0.2, -0.5), (0, -0.2, 0.5), 0.13, "W")
    return s


@outil("carte_bulle")
def _():
    s = Scene("face")
    s.pave(1.9, 1.35, 0.25, (0, 0, 0.15), c="D", r=0.25)
    s.plaque([(-0.6, -0.5), (-0.15, -0.5), (-0.75, -1.05)], 0.25, c="D", biseau=0.06)
    for k, z in enumerate((0.4, 0.1, -0.2)):
        s.baton((-0.6, -0.14, z), (0.6 - 0.3 * (k == 2), -0.14, z), 0.06, "W")
    return s


@outil("image")
def _():
    s = Scene("face")
    s.pave(2.0, 1.6, 0.18, c="B", r=0.18)
    s.pave(1.7, 1.3, 0.04, (0, -0.1, 0), c="S", r=0.08)
    s.plaque([(-0.8, -0.6), (-0.25, 0.15), (0.15, -0.3), (0.45, 0.0), (0.82, -0.6)], 0.08, (0, -0.15, 0), c="D", biseau=0.03)
    s.boule(0.18, (0.45, -0.14, 0.35), (1, 0.4, 1), c="M")
    return s


@outil("fiche")
def _():
    s = Scene("face")
    s.pave(1.7, 1.2, 0.18, (0.1, 0.1, 0.15), c="B", r=0.16)
    s.pave(1.7, 1.2, 0.18, (-0.1, -0.1, -0.05), c="D", r=0.16)
    for z in (0.15, -0.15):
        s.baton((-0.65, -0.21, z), (0.35, -0.21, z), 0.06, "W")
    return s


def _plus(s, x, z, y=-0.4, r=0.42):
    """Rond « + » posé devant l'objet, dans la même scène."""
    s.cyl(r, 0.22, (x, y, z), (90, 0, 0), "M", 0.08)
    s.baton((x - r * 0.5, y - 0.13, z), (x + r * 0.5, y - 0.13, z), r * 0.13, "W")
    s.baton((x, y - 0.13, z - r * 0.5), (x, y - 0.13, z + r * 0.5), r * 0.13, "W")


@icone(P + "autre_specialite")
def _():
    """Fiches de spécialité et un « + » : une autre spécialité."""
    s = OUTILS["fiche"]()
    _plus(s, 0.75, -0.55)
    return s


@icone(P + "photos")
def _():
    """Une photo et un « + » : ajouter des photos."""
    s = OUTILS["image"]()
    _plus(s, 0.85, -0.7)
    return s


seule(P + "decrire", "carte_bulle")
