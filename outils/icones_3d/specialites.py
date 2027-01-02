"""Pictogrammes 3D des spécialités : l'objet du service et, en médaillon,
l'outil ou le geste de la spécialité (même idée que les anciennes icônes 2D)."""
import math

from catalogue import duo, outil
from services import ecran, lignes, page
from volume import Scene, anneau_arc, cercle, etoile, goutte, rect

# ---------- objets propres aux spécialités ----------


@outil("fleches_boucle")
def _():
    s = Scene("face")
    for a0, c in ((20, "D"), (200, "M")):
        s.plaque(anneau_arc(1.0, 0.7, a0, a0 + 130), 0.32, c=c, biseau=0.1)
        a = math.radians(a0 + 130)
        cx, cz = 0.85 * math.cos(a), 0.85 * math.sin(a)
        t = (-math.sin(a), math.cos(a))
        n = (math.cos(a), math.sin(a))
        s.plaque([(cx + n[0] * 0.38, cz + n[1] * 0.38), (cx - n[0] * 0.38, cz - n[1] * 0.38), (cx + t[0] * 0.45, cz + t[1] * 0.45)], 0.32, c=c, biseau=0.08)
    return s


@outil("fleches_gauche_droite")
def _():
    s = Scene("face")
    for sgn, c in ((1, "D"), (-1, "M")):
        z = 0.35 * sgn
        s.plaque([(-0.9 * sgn, z - 0.15), (0.35 * sgn, z - 0.15), (0.35 * sgn, z - 0.4), (1.0 * sgn, z), (0.35 * sgn, z + 0.4), (0.35 * sgn, z + 0.15), (-0.9 * sgn, z + 0.15)], 0.3, c=c, biseau=0.08)
    return s


@outil("fleche_haut")
def _():
    s = Scene("face")
    s.plaque([(-0.3, -1.0), (0.3, -1.0), (0.3, 0.1), (0.7, 0.1), (0, 1.0), (-0.7, 0.1), (-0.3, 0.1)], 0.35, c="B", biseau=0.1)
    return s


@outil("loupe")
def _():
    s = Scene("face")
    s.tore(0.6, 0.16, (-0.25, 0, 0.25), (90, 0, 0), "D")
    s.cyl(0.5, 0.06, (-0.25, 0, 0.25), (90, 0, 0), "S", 0.02)
    s.baton((0.25, 0, -0.25), (0.85, 0, -0.85), 0.17, "D")
    return s


@outil("coche")
def _():
    s = Scene("face")
    s.cyl(1.0, 0.3, (0, 0, 0), (90, 0, 0), "B", 0.1)
    s.tube([(-0.45, -0.2, 0.0), (-0.1, -0.2, -0.35), (0.5, -0.2, 0.38)], 0.13, "W", lisse=False)
    return s


@outil("goutte")
def _():
    s = Scene("face")
    s.plaque(goutte(1.6), 0.6, c="M", biseau=0.25)
    return s


@outil("clim")
def _():
    s = Scene("face")
    s.pave(2.3, 0.85, 0.6, c="B", r=0.22)
    s.pave(2.0, 0.14, 0.08, (0, -0.3, -0.22), c="D", r=0.05)
    s.pave(0.4, 0.14, 0.04, (0.75, -0.3, 0.15), c="S", r=0.04)
    s.boule(0.06, (-0.85, -0.31, 0.15), c="W")
    return s


@outil("curseur_texte")
def _():
    s = Scene("face")
    s.baton((0, 0, -0.9), (0, 0, 0.9), 0.12, "D")
    for z in (-0.9, 0.9):
        s.baton((-0.35, 0, z), (0.35, 0, z), 0.12, "D")
    return s


@outil("cv")
def _():
    s = Scene("face")
    y = page(s, c="D")
    s.boule(0.2, (0, y + 0.02, 0.35), (1, 0.4, 1), c="W")
    s.boule(0.32, (0, y + 0.02, 0.0), (1, 0.35, 0.5), c="W")
    lignes(s, -0.35, 0.35, (-0.35, -0.55), y - 0.02, "M", 0.09)
    return s


@outil("tete")
def _():
    s = Scene("face")
    s.boule(0.82, (0, 0.2, 0.3), (1.05, 0.8, 1.05), c="D")
    for sx in (-1, 1):
        s.boule(0.42, (sx * 0.55, 0.15, -0.35), (0.8, 0.8, 1.2), c="D")
    s.boule(0.55, (0, -0.25, 0.15), (0.82, 0.6, 1.0), c="M")
    s.boule(0.6, (0.05, -0.32, 0.72), (1.0, 0.45, 0.42), (0, -15, 0), "D")
    s.cyl(0.2, 0.45, (0, 0.0, -0.55), c="M", biseau=0.05)
    s.boule(0.8, (0, 0.05, -1.05), (1.15, 0.7, 0.42), c="B")
    return s


@outil("fleur")
def _():
    s = Scene("face")
    for k in range(6):
        a = math.radians(60 * k + 90)
        s.boule(0.42, (0.55 * math.cos(a), 0, 0.55 * math.sin(a)), (1, 0.55, 1), c="M")
    s.boule(0.35, (0, -0.2, 0), c="D")
    return s


@outil("peigne")
def _():
    s = Scene("face")
    s.pave(2.0, 0.45, 0.2, (0, 0, 0.55), c="D", r=0.15)
    for k in range(9):
        x = -0.85 + k * 0.21
        s.baton((x, 0, 0.35), (x, 0, -0.55), 0.055, "D")
    return s


@outil("tresse")
def _():
    s = Scene("face")
    for k in range(5):
        z = 0.85 - k * 0.42
        s.boule(0.36, (-0.13 if k % 2 else 0.13, 0, z), (1.2, 0.7, 0.75), (0, 30 if k % 2 else -30, 0), "D" if k % 2 else "B")
    s.cyl(0.14, 0.18, (0, 0, -1.2), c="M", biseau=0.05)
    s.boule(0.24, (0, 0, -1.45), (0.8, 0.8, 1.2), c="D")
    return s


@outil("mallette")
def _():
    s = Scene("face")
    s.pave(2.0, 1.35, 0.6, (0, 0, -0.15), c="D", r=0.2)
    s.tore(0.32, 0.08, (0, 0, 0.55), (90, 0, 0), "B", arc=180)
    s.pave(2.0, 0.1, 0.62, (0, 0, 0.05), c="B", r=0.03)
    s.pave(0.32, 0.22, 0.1, (0, -0.33, 0.05), c="S", r=0.05)
    return s


@outil("maison")
def _():
    s = Scene("face")
    s.plaque([(-1.15, 0.05), (0, 1.1), (1.15, 0.05), (0.85, 0.05), (0.85, -1.0), (-0.85, -1.0), (-0.85, 0.05)], 0.55, c="D", biseau=0.15)
    s.pave(0.55, 0.75, 0.1, (0, -0.28, -0.62), c="M", r=0.08)
    s.pave(0.2, 0.6, 0.4, (0.6, 0, 0.75), c="B", r=0.05)
    return s


@outil("meuble")
def _():
    s = Scene("face")
    s.pave(1.6, 1.9, 0.8, c="D", r=0.14)
    for z in (0.4, -0.35):
        s.pave(1.35, 0.6, 0.06, (0, -0.42, z), c="B", r=0.06)
        s.baton((-0.2, -0.48, z), (0.2, -0.48, z), 0.05, "W")
    return s


@outil("lustre")
def _():
    s = Scene("face")
    s.baton((0, 0, 1.2), (0, 0, 0.35), 0.05, "D")
    s.cyl(0.18, 0.15, (0, 0, 1.25), c="D", biseau=0.04)
    s.cyl(1.0, 0.7, (0, 0, -0.05), c="D", r2=0.25, biseau=0.06)
    s.boule(0.32, (0, 0, -0.42), c="S")
    for k in (-1, 0, 1):
        a = math.radians(-90 + 35 * k)
        s.baton((0.5 * math.cos(a), 0, -0.55 + 0.5 * math.sin(a)), (0.95 * math.cos(a), 0, -0.55 + 0.95 * math.sin(a)), 0.05, "M")
    return s


@outil("interrupteur")
def _():
    s = Scene("face")
    s.pave(1.7, 1.7, 0.24, c="B", r=0.3)
    s.pave(0.75, 1.05, 0.2, (0, -0.15, 0), c="W", r=0.14)
    s.pave(0.55, 0.45, 0.06, (0, -0.27, 0.2), c="M", r=0.08)
    return s


@outil("tableau_disjoncteurs")
def _():
    s = Scene("face")
    s.pave(2.0, 1.8, 0.4, c="D", r=0.14)
    s.pave(1.7, 1.2, 0.04, (0, -0.2, -0.1), c="S", r=0.06)
    for k in range(4):
        x = -0.6 + k * 0.4
        s.pave(0.28, 0.75, 0.16, (x, -0.26, -0.1), c="W", r=0.05)
        s.pave(0.16, 0.22, 0.08, (x, -0.36, 0.05 if k % 2 else -0.25), c="B", r=0.04)
    return s


@outil("onduleur")
def _():
    s = Scene("face")
    s.pave(1.5, 2.0, 0.9, c="D", r=0.18)
    s.pave(1.15, 0.5, 0.05, (0, -0.46, 0.55), c="S", r=0.06)
    s.plaque([(0.08, 0.5), (-0.28, -0.05), (0.0, -0.05), (-0.12, -0.55), (0.3, 0.1), (0.02, 0.1)], 0.12, (0, -0.5, -0.3), c="M", biseau=0.04)
    return s


@outil("brochure")
def _():
    s = Scene("face")
    for k, (x, rz) in enumerate(((-0.62, 14), (0.0, 0), (0.62, -14))):
        s.pave(0.7, 1.8, 0.1, (x, 0.02 * abs(k - 1), 0), (0, 0, rz), c="B" if k != 1 else "D", r=0.05)
    s.pave(0.5, 0.45, 0.04, (0, -0.07, 0.4), c="S", r=0.04)
    lignes(s, -0.2, 0.2, (-0.1, -0.35), -0.07, "W", 0.06)
    return s


@outil("etiquette")
def _():
    s = Scene("face")
    s.plaque([(-0.45, 0.9), (0.45, 0.9), (0.45, -0.5), (0, -1.0), (-0.45, -0.5)], 0.25, (0, 0, 0), (0, 0, 180), "M", 0.08, trous=[cercle(0.13, 0, 0.55, n=32)])
    s.tube([(0, 0, -0.55), (0.4, 0, -1.0), (0.2, 0, -1.4)], 0.03, "D")
    return s


@outil("fenetre_reglages")
def _():
    s = Scene("face")
    s.pave(2.1, 1.6, 0.18, c="B", r=0.16)
    s.pave(2.1, 0.34, 0.2, (0, 0, 0.63), c="D", r=0.16)
    for k, pos in enumerate((-0.2, 0.35, -0.45)):
        z = 0.15 - k * 0.38
        s.baton((-0.75, -0.11, z), (0.75, -0.11, z), 0.04, "S")
        s.boule(0.13, (pos, -0.12, z), (1, 0.6, 1), c="W")
    return s


@outil("puce")
def _():
    s = Scene("face")
    s.pave(1.4, 1.4, 0.25, c="D", r=0.12)
    s.pave(0.8, 0.8, 0.08, (0, -0.15, 0), c="B", r=0.08)
    for k in range(4):
        d = -0.5 + k * 0.33
        for (x, z, rx) in ((d, 0.85, 0), (d, -0.85, 0), (0.85, d, 90), (-0.85, d, 90)):
            s.pave(0.12 if rx == 0 else 0.3, 0.3 if rx == 0 else 0.12, 0.08, (x, 0, z), c="M", r=0.03)
    return s


@outil("fiche_cable")
def _():
    s = Scene("profil")
    s.pave(0.75, 1.0, 0.6, (0, 0, 0.2), c="D", r=0.12)
    for x in (-0.18, 0.18):
        s.pave(0.1, 0.5, 0.1, (x, 0, 0.9), c="S", r=0.03)
    s.tube([(0, 0, -0.3), (0.1, 0, -0.8), (0.6, 0, -1.0), (1.0, 0, -0.6)], 0.11, "B")
    return s


@outil("disque_dur")
def _():
    s = Scene("face")
    s.pave(1.6, 2.0, 0.3, c="D", r=0.16)
    s.cyl(0.6, 0.06, (0, -0.15, 0.2), (90, 0, 0), "S", 0.02)
    s.cyl(0.12, 0.08, (0, -0.18, 0.2), (90, 0, 0), "D", 0.02)
    s.baton((0.45, -0.2, -0.65), (0.1, -0.2, 0.05), 0.05, "W")
    return s


@outil("nuage_donnees")
def _():
    s = Scene("face")
    for (x, z, r) in ((-0.6, -0.1, 0.5), (0.0, 0.25, 0.7), (0.65, -0.05, 0.55)):
        s.boule(r, (x, 0, z), (1, 0.7, 1), c="B")
    s.pave(2.2, 0.6, 0.7, (0, 0, -0.35), c="B", r=0.3)
    for k in range(3):
        s.cyl(0.35, 0.16, (0, -0.55, -0.2 + k * 0.2), (0, 0, 0), "W" if k % 2 else "S", 0.04)
    return s


@outil("pousse")
def _():
    s = Scene("face")
    s.boule(0.9, (0, 0, -0.95), (1.3, 0.9, 0.45), c="D")
    s.tube([(0, 0, -0.6), (0.03, 0, 0.0), (0, 0, 0.35)], 0.07, "M")
    for sx in (-1, 1):
        s.plaque([(0, 0), (sx * 0.35, 0.3), (sx * 0.8, 0.3), (sx * 0.6, 0.0), (sx * 0.3, -0.12)], 0.14, (0, 0, 0.3), c="M", biseau=0.05)
    return s


@outil("feuille")
def _():
    s = Scene("face")
    pts = [(0.9 * math.sin(math.radians(a)) * math.sin(math.radians(a / 2)) * 0.9, math.cos(math.radians(a))) for a in range(0, 361, 10)]
    pts = [(x * 0.9, y * 1.1) for x, y in pts]
    s.plaque(pts[:-1], 0.2, (0, 0, 0), (0, 25, 0), "M", 0.07)
    s.baton((0, -0.12, -1.0), (0, -0.12, 0.9), 0.03, "D")
    return s


@outil("tondeuse")
def _():
    s = Scene("profil")
    s.pave(1.4, 0.6, 1.0, (0, 0, -0.35), c="D", r=0.2)
    s.boule(0.5, (0.05, 0, -0.05), (1.1, 0.85, 0.5), c="B")
    for x in (-0.5, 0.5):
        s.cyl(0.24, 1.1, (x, 0, -0.7), (90, 0, 0), "M", 0.06)
    s.baton((-0.5, 0, -0.1), (-1.2, 0, 0.9), 0.06, "D")
    s.baton((-1.2, -0.35, 0.9), (-1.2, 0.35, 0.9), 0.08, "D")
    return s


@outil("chaise")
def _():
    s = Scene("profil")
    s.pave(1.2, 1.1, 0.2, (0, 0.35, 0.55), (10, 0, 0), c="D", r=0.08)
    s.pave(1.25, 0.2, 1.1, (0, -0.1, -0.1), c="B", r=0.06)
    for x in (-0.5, 0.5):
        for y in (-0.55, 0.35):
            s.baton((x, y, -0.2), (x, y, -1.1), 0.07, "D")
    return s


@outil("porte")
def _():
    s = Scene("face")
    s.pave(1.5, 2.2, 0.15, (0, 0.05, 0), c="D", r=0.06)
    s.pave(1.2, 2.0, 0.18, (-0.05, -0.1, -0.1), (0, 0, 0), c="B", r=0.06)
    s.boule(0.1, (0.35, -0.25, -0.1), c="W")
    s.baton((0.35, -0.3, -0.1), (0.1, -0.3, -0.1), 0.05, "W")
    return s


@outil("rideau_etagere")
def _():
    s = Scene("face")
    s.baton((-1.1, 0, 1.0), (1.1, 0, 1.0), 0.06, "D")
    for k in range(5):
        x = -0.95 + k * 0.2
        s.baton((x, 0, 0.95), (x, -0.08 * (k % 2), -0.9), 0.11, "B" if k % 2 else "D")
    for z in (0.25, -0.45):
        s.pave(0.9, 0.12, 0.45, (0.6, 0, z), c="M", r=0.04)
    s.cyl(0.14, 0.45, (0.35, 0, 0.5), c="S", biseau=0.04)
    s.boule(0.2, (0.8, 0, 0.5), c="D")
    return s


@outil("ecran_lecture")
def _():
    s = Scene("face")
    y = ecran(s, 2.2, 1.35, 0.18, (0, 0, 0.3), "D", "B")
    s.plaque([(-0.2, 0.55), (0.35, 0.3), (-0.2, 0.05)], 0.12, (0, y, 0), c="W", biseau=0.05)
    for k in range(4):
        s.pave(0.42, 0.3, 0.2, (-0.75 + k * 0.5, 0, -0.75), c="M" if k % 2 else "S", r=0.06)
    return s


@outil("casque_chantier")
def _():
    s = Scene("face")
    s.boule(0.85, (0, 0, -0.1), (1, 0.95, 0.85), c="D")
    s.boite((3, 3, 1.5), (0, 0, -1.0), c=None)
    s.creuser(s.sc.objects[-2], s.sc.objects[-1])
    s.cyl(1.15, 0.12, (0, 0, -0.2), c="B", r2=1.05, biseau=0.05)
    s.pave(0.3, 0.9, 0.2, (0, -0.02, 0.35), (0, 0, 0), c="M", r=0.1)
    return s


@outil("canape")
def _():
    s = Scene("face")
    s.pave(2.2, 0.9, 0.55, (0, 0.2, 0.2), c="D", r=0.22)
    s.pave(1.7, 0.45, 0.9, (0, -0.15, -0.35), c="B", r=0.18)
    for sx in (-1, 1):
        s.pave(0.35, 0.9, 1.0, (sx * 1.05, -0.1, -0.15), c="D", r=0.16)
        s.baton((sx * 0.9, -0.2, -0.8), (sx * 0.9, -0.2, -1.0), 0.06, "M")
    return s


@outil("brosse_menage")
def _():
    s = Scene("face")
    s.pave(1.9, 0.55, 0.7, (0, 0, 0.3), c="D", r=0.25)
    for k in range(7):
        x = -0.75 + k * 0.25
        s.baton((x, 0, -0.05), (x, 0, -0.55), 0.06, "M")
    return s


@outil("etincelles")
def _():
    s = Scene("face")
    s.plaque(etoile(1.05, 0.28, 4, 90, -0.2, -0.15), 0.35, c="M", biseau=0.1)
    s.plaque(etoile(0.5, 0.14, 4, 90, 0.75, 0.75), 0.28, c="B", biseau=0.07)
    return s


@outil("raclette")
def _():
    s = Scene("face")
    s.baton((0.6, 0, -1.05), (0.0, 0, 0.1), 0.11, "B")
    s.pave(1.6, 0.3, 0.35, (-0.1, 0, 0.35), (0, 30, 0), c="D", r=0.1)
    s.pave(1.75, 0.1, 0.38, (-0.2, 0, 0.55), (0, 30, 0), c="M", r=0.04)
    return s


@outil("mur")
def _():
    s = Scene("face")
    for i in range(4):
        for j in range(3):
            dx = 0.3 if i % 2 else 0
            s.pave(0.55, 0.36, 0.4, (-0.6 + j * 0.62 + dx - 0.15, 0, -0.6 + i * 0.42), c="D" if (i + j) % 2 else "B", r=0.06)
    return s


@outil("spatule")
def _():
    s = Scene("face")
    s.plaque([(-0.75, -0.1), (0.75, -0.1), (0.95, -1.0), (-0.95, -1.0)], 0.1, c="S", biseau=0.03)
    s.pave(0.35, 0.4, 0.25, (0, 0, 0.05), c="M", r=0.08)
    s.baton((0, 0, 0.25), (0, 0, 1.15), 0.16, "D")
    return s


@outil("coin_mur")
def _():
    s = Scene("profil")
    s.boite((0.2, 1.6, 2.0), (-0.8, 0, 0), c="B", biseau=0.04)
    s.boite((1.6, 0.2, 2.0), (0, 0.8, 0), c="D", biseau=0.04)
    s.boite((1.6, 1.6, 0.2), (0, 0, 1.0), c="S", biseau=0.04)
    return s


@outil("chauffe_eau")
def _():
    s = Scene("face")
    s.baton((0, 0, -0.55), (0, 0, 0.55), 0.7, "D")
    s.pave(0.6, 0.35, 0.05, (0, -0.7, 0.35), c="S", r=0.06)
    s.plaque(goutte(0.7), 0.15, (0, -0.72, -0.2), c="W", biseau=0.05)
    for x in (-0.25, 0.25):
        s.baton((x, 0, -1.2), (x, 0, -1.55), 0.08, "M")
    return s


@outil("ventouse")
def _():
    s = Scene("face")
    s.baton((0, 0, -0.1), (0, 0, 1.2), 0.11, "B")
    s.boule(0.85, (0, 0, -0.55), (1, 1, 0.75), c="D")
    s.boite((3, 3, 1.5), (0, 0, -1.3), c=None)
    s.creuser(s.sc.objects[-2], s.sc.objects[-1])
    s.cyl(0.9, 0.12, (0, 0, -0.55), c="M", biseau=0.05)
    return s


@outil("pompe")
def _():
    s = Scene("face")
    s.cyl(0.85, 0.7, (0, 0, 0.1), (90, 0, 0), "D", 0.12)
    s.cyl(0.55, 0.1, (0, -0.38, 0.1), (90, 0, 0), "S", 0.03)
    for k in range(4):
        a = math.radians(45 + 90 * k)
        s.baton((0, -0.45, 0.1), (0.45 * math.cos(a), -0.45, 0.1 + 0.45 * math.sin(a)), 0.07, "B")
    s.pave(2.0, 0.5, 0.3, (0, 0, -0.9), c="B", r=0.08)
    s.cyl(0.25, 0.5, (0.95, 0, 0.1), (0, 90, 0), "M", 0.05)
    return s


@outil("robinet")
def _():
    s = Scene("profil")
    s.cyl(0.32, 1.1, (-0.6, 0, -0.2), c="D", biseau=0.06)
    s.tube([(-0.6, 0, 0.2), (-0.5, 0, 0.75), (0.2, 0, 0.8), (0.6, 0, 0.3)], 0.2, "D")
    s.pave(0.75, 0.2, 0.2, (-0.55, 0, 1.05), c="B", r=0.08)
    s.plaque(goutte(0.5), 0.3, (0.62, 0, -0.35), c="M", biseau=0.12)
    return s


# ---------- les 68 spécialités ----------
D = "specialite_3d_"
S = "service_3d_"
LISTE = {
    "bureautique_conversion_organisation": (S + "bureautique_dossier", "fleches_boucle"),
    "bureautique_cv": ("cv", None),
    "bureautique_presentations": (S + "bureautique_presentation", None),
    "bureautique_saisie_mise_en_forme": (S + "bureautique_document", "curseur_texte"),
    "bureautique_tableurs": (S + "bureautique_tableur", None),
    "climatisation_deplacement_reinstallation": ("clim", "fleches_gauche_droite"),
    "climatisation_diagnostic_reparation": ("clim", "loupe"),
    "climatisation_entretien": ("clim", S + "peinture_pinceau_large"),
    "climatisation_installation": ("clim", S + "montage_et_petites_reparations_tournevis"),
    "coiffure_ceremonie": ("tete", "fleur"),
    "coiffure_coupe": (S + "coiffure_ciseaux", "peigne"),
    "coiffure_perruques": ("tete", None),
    "coiffure_soins_capillaires": (S + "nettoyage_distributeur_savon", "goutte"),
    "coiffure_tresses_nattes": ("tresse", None),
    "creation_web_formulaires": (S + "creation_web_formulaire", None),
    "creation_web_mise_a_jour": (S + "creation_web_navigateur", "fleches_boucle"),
    "creation_web_pages_vitrines": (S + "creation_web_navigateur", S + "traduction_globe"),
    "demenagement_bureaux": (S + "demenagement_camion", "mallette"),
    "demenagement_emballage": (S + "demenagement_carton", "fleche_haut"),
    "demenagement_montage_mobilier": ("meuble", S + "montage_et_petites_reparations_tournevis"),
    "demenagement_residentiel": (S + "demenagement_camion", "maison"),
    "electricite_depannage": (S + "electricite_eclair", S + "mecanique_auto_moto_cle"),
    "electricite_luminaires": ("lustre", None),
    "electricite_onduleurs_secours": ("onduleur", None),
    "electricite_prises_interrupteurs": (S + "electricite_prise", "interrupteur"),
    "electricite_tableaux_disjoncteurs": ("tableau_disjoncteurs", None),
    "electromenager_machines_laver": (S + "nettoyage_machine_laver", S + "mecanique_auto_moto_cle"),
    "electromenager_refrigerateurs": (S + "electromenager_refrigerateur", S + "mecanique_auto_moto_cle"),
    "graphisme_affiches_flyers": (S + "graphisme_image", S + "bureautique_document"),
    "graphisme_brochures": ("brochure", None),
    "graphisme_emballages_etiquettes": (S + "demenagement_carton", "etiquette"),
    "graphisme_logo_identite": (S + "graphisme_plume", None),
    "graphisme_visuels_sociaux": (S + "reparation_telephones_telephone", S + "reseaux_sociaux_coeur"),
    "informatique_configuration_logiciels": ("fenetre_reglages", None),
    "informatique_configuration_peripheriques": (S + "informatique_imprimante", S + "reparation_telephones_engrenage"),
    "informatique_depannage_logiciel": (S + "informatique_ordinateur_portable", S + "mecanique_auto_moto_cle"),
    "informatique_depannage_materiel": ("puce", S + "montage_et_petites_reparations_tournevis"),
    "informatique_installation_peripheriques": (S + "informatique_imprimante", "fiche_cable"),
    "informatique_recuperation_support": ("disque_dur", "fleches_boucle"),
    "informatique_reseaux_wifi_cables": (S + "informatique_wifi", "fiche_cable"),
    "informatique_sauvegarde_restaurations": ("nuage_donnees", "fleches_boucle"),
    "jardinage_arrosage": (S + "jardinage_arrosoir", "goutte"),
    "jardinage_desherbage": ("pousse", "coche"),
    "jardinage_plantation": ("pousse", S + "jardinage_pelle"),
    "jardinage_taille_haies": (S + "jardinage_secateur", "feuille"),
    "jardinage_tonte": ("tondeuse", None),
    "montage_et_petites_reparations_montage_meubles": ("chaise", S + "montage_et_petites_reparations_tournevis"),
    "montage_et_petites_reparations_portes_poignees": ("porte", S + "montage_et_petites_reparations_tournevis"),
    "montage_et_petites_reparations_rideaux_etageres": ("rideau_etagere", None),
    "montage_et_sous_titrage_montage_court": ("ecran_lecture", None),
    "montage_et_sous_titrage_sous_titrage": (S + "montage_et_sous_titrage_sous_titres", None),
    "nettoyage_apres_travaux": ("casque_chantier", S + "nettoyage_balai"),
    "nettoyage_canapes_tapis_matelas": ("canape", S + "nettoyage_vaporisateur"),
    "nettoyage_entretien_courant": (S + "nettoyage_balai", S + "nettoyage_vaporisateur"),
    "nettoyage_nettoyage_profond": ("brosse_menage", "etincelles"),
    "nettoyage_vitres": (S + "vitrerie_et_aluminium_fenetre", "raclette"),
    "peinture_exterieure": ("maison", S + "peinture_pinceau_large"),
    "peinture_interieure": ("mur", S + "peinture_rouleau"),
    "peinture_preparation_murs_plafonds": ("spatule", None),
    "peinture_retouches_finitions": ("coin_mur", S + "esthetique_et_ongles_pinceau"),
    "plomberie_chauffe_eau": ("chauffe_eau", None),
    "plomberie_debouchage": ("ventouse", None),
    "plomberie_fuites": (S + "plomberie_tuyau", "goutte"),
    "plomberie_pompes_eau": ("pompe", None),
    "plomberie_robinets_sanitaires": ("robinet", None),
    "redaction_et_correction_correction": (S + "bureautique_document", "coche"),
    "redaction_et_correction_lettres_courriers": (S + "redaction_et_correction_enveloppe", S + "redaction_et_correction_stylo_plume"),
    "redaction_et_correction_transcription_audio": (S + "redaction_et_correction_micro", S + "bureautique_document"),
}
for _nom, (_principal, _second) in LISTE.items():
    duo(D + _nom, _principal, _second)

__all__ = ["cercle", "rect"]
