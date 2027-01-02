"""Pictogrammes 3D des services : quatre par service, le premier de chaque
liste des apps est l'icône principale. Même objet que les anciennes icônes 2D
du même nom."""
import math

from catalogue import icone
from volume import Scene, anneau_arc, cercle, coeur, etoile, goutte, rect

# ---------- petits assemblages réutilisés ----------


def ecran(s, w, h, d=0.16, loc=(0, 0, 0), cadre="D", vitre="S", bord=0.1, r=0.14):
    """Écran : cadre arrondi et vitre posée devant."""
    x, y, z = loc
    s.pave(w, h, d, (x, y, z), c=cadre, r=r)
    s.pave(w - 2 * bord, h - 2 * bord, 0.04, (x, y - d / 2 - 0.005, z), c=vitre, r=max(0.02, r - bord))
    return y - d / 2 - 0.03   # devant de la vitre


def lignes(s, x0, x1, zs, y, c="W", ep=0.07):
    for z in zs:
        s.baton((x0, y, z), (x1, y, z), ep / 2, c)


def page(s, w=1.2, h=1.55, loc=(0, 0, 0), c="W", coin=0.3, ep=0.1):
    """Feuille au coin plié."""
    x, y, z = loc
    pts = [(-w / 2, -h / 2), (w / 2, -h / 2), (w / 2, h / 2 - coin), (w / 2 - coin, h / 2), (-w / 2, h / 2)]
    s.plaque([(px + x, pz + z) for px, pz in pts], ep, (0, y, 0), c=c, biseau=0.035)
    s.plaque([(x + w / 2 - coin, z + h / 2), (x + w / 2 - coin, z + h / 2 - coin), (x + w / 2, z + h / 2 - coin)],
             ep * 0.6, (0, y - ep * 0.55, 0), c="S", biseau=0.02)
    return y - ep / 2


# ---------- Assistance virtuelle ----------
@icone("service_3d_assistance_virtuelle_casque")
def _():
    s = Scene("face")
    s.tore(1.0, 0.12, (0, 0, 0.05), (90, 0, 0), "D", arc=180)
    for sx in (-1, 1):
        s.cyl(0.42, 0.36, (sx * 1.02, 0, -0.1), (0, 90, 0), "D", 0.1)
        s.cyl(0.34, 0.14, (sx * 0.8, 0, -0.1), (0, 90, 0), "M", 0.05)
    s.tube([(-1.08, -0.2, -0.45), (-0.95, -0.55, -0.85), (-0.45, -0.75, -0.95)], 0.05, "M")
    s.boule(0.13, (-0.36, -0.77, -0.95), c="S")
    return s


@icone("service_3d_assistance_virtuelle_agenda")
def _():
    s = Scene("face")
    s.pave(1.8, 1.7, 0.25, (0, 0, -0.1), c="D", r=0.18)
    s.pave(1.8, 0.45, 0.27, (0, 0, 0.55), c="B", r=0.18)
    yf = -0.14
    for x in (-0.5, 0.5):
        s.baton((x, yf, 0.55), (x, yf, 1.0), 0.09, "M")
    for i in range(3):
        for j in range(3):
            c = "M" if (i, j) == (1, 1) else "W"
            s.pave(0.34, 0.26, 0.06, (-0.5 + j * 0.5, yf, -0.02 - i * 0.36), c=c, r=0.06)
    return s


@icone("service_3d_assistance_virtuelle_arobase")
def _():
    s = Scene("face")
    s.plaque(anneau_arc(1.0, 0.72, 25, 330), 0.32, c="D", biseau=0.1)
    s.plaque(anneau_arc(0.5, 0.24, 0, 360, n=64), 0.32, c="D", biseau=0.1)
    s.baton((0.62, 0, -0.12), (0.62, 0, 0.5), 0.14, "D")
    s.tube([(0.62, 0, -0.12), (0.72, 0, -0.42), (0.98, 0, -0.3), (1.0, 0, 0.0)], 0.14, "D")
    return s


@icone("service_3d_assistance_virtuelle_clavier")
def _():
    s = Scene("dessus")
    s.pave(2.2, 0.2, 1.2, (0, 0, 0), c="D", r=0.08)
    for i in range(3):
        for j in range(6):
            s.pave(0.26, 0.1, 0.24, (-0.85 + j * 0.34, -0.3 + i * 0.32 - 0.0, 0.13), c="W", r=0.05)
    s.pave(1.2, 0.1, 0.24, (0, -0.55, 0.13), c="M", r=0.05)
    return s


# ---------- Autre service ----------
@icone("service_3d_autre_grille")
def _():
    s = Scene("face")
    for i, (x, z) in enumerate(((-0.55, 0.55), (0.55, 0.55), (-0.55, -0.55), (0.55, -0.55))):
        s.pave(0.9, 0.9, 0.3, (x, 0, z), c="M" if i == 1 else "D", r=0.22)
    return s


# ---------- Bureautique ----------
@icone("service_3d_bureautique_document")
def _():
    s = Scene("face")
    y = page(s, c="D")
    lignes(s, -0.35, 0.35, (0.35, 0.08, -0.19), y - 0.02, "W", 0.1)
    lignes(s, -0.35, 0.1, (-0.46,), y - 0.02, "M", 0.1)
    return s


@icone("service_3d_bureautique_dossier")
def _():
    s = Scene("face")
    s.plaque([(-1.1, -0.8), (1.1, -0.8), (1.1, 0.6), (-0.1, 0.6), (-0.3, 0.85), (-1.1, 0.85)], 0.3, (0, 0.12, 0), c="D", biseau=0.08)
    s.plaque(rect(1.6, 1.2, 0.12, 0, 0.1), 0.06, (0, -0.06, 0), c="W", biseau=0.02)
    s.plaque([(-1.15, -0.85), (1.15, -0.85), (1.2, 0.35), (-1.0, 0.35)], 0.22, (0, -0.2, 0), c="M", biseau=0.08)
    return s


@icone("service_3d_bureautique_presentation")
def _():
    s = Scene("face")
    s.pave(2.1, 1.35, 0.12, (0, 0, 0.35), c="B", r=0.08)
    s.pave(1.9, 1.15, 0.04, (0, -0.07, 0.35), c="W", r=0.05)
    s.pave(2.3, 0.14, 0.2, (0, -0.02, 1.05), c="D", r=0.06)
    for k, hh in enumerate((0.35, 0.6, 0.85)):
        s.pave(0.3, hh, 0.12, (-0.5 + k * 0.5, -0.1, -0.1 + hh / 2), c="M" if k < 2 else "D", r=0.05)
    s.baton((0, 0.05, -0.32), (-0.55, 0.05, -1.15), 0.07, "D")
    s.baton((0, 0.05, -0.32), (0.55, 0.05, -1.15), 0.07, "D")
    s.baton((0, 0.05, -0.32), (0, 0.05, -1.0), 0.07, "D")
    return s


@icone("service_3d_bureautique_tableur")
def _():
    s = Scene("face")
    s.pave(1.9, 1.6, 0.2, (0, 0, 0), c="D", r=0.16)
    s.pave(1.9, 0.38, 0.22, (0, 0, 0.61), c="B", r=0.16)
    for i in range(3):
        for j in range(3):
            s.pave(0.5, 0.26, 0.05, (-0.58 + j * 0.58, -0.11, 0.2 - i * 0.36), c="M" if j == 0 else "W", r=0.04)
    return s


# ---------- Climatisation ----------
@icone("service_3d_climatisation_flocon")
def _():
    s = Scene("face")
    for k in range(3):
        a = math.radians(90 + 60 * k)
        dx, dz = math.cos(a), math.sin(a)
        s.baton((-dx * 1.05, 0, -dz * 1.05), (dx * 1.05, 0, dz * 1.05), 0.11, "D")
        for sgn in (-1, 1):
            cx, cz = dx * 0.62 * sgn, dz * 0.62 * sgn
            for b in (-1, 1):
                ab = a + math.radians(40 * b) + (0 if sgn > 0 else math.pi)
                s.baton((cx, 0, cz), (cx + math.cos(ab) * 0.32, 0, cz + math.sin(ab) * 0.32), 0.08, "M")
    s.boule(0.2, c="S")
    return s


@icone("service_3d_climatisation_ventilateur")
def _():
    s = Scene("face")
    s.cyl(1.0, 0.24, (0, 0.1, 0.2), (90, 0, 0), "D", 0.08)
    s.cyl(0.86, 0.2, (0, 0.02, 0.2), (90, 0, 0), "S", 0.05)
    for k in range(3):
        a = 90 + 120 * k
        s.plaque([(0.08 * math.cos(math.radians(a + 90)), 0.08 * math.sin(math.radians(a + 90)))]
                 + [(0.72 * math.cos(math.radians(a + t)), 0.72 * math.sin(math.radians(a + t))) for t in range(-10, 45, 5)],
                 0.1, (0, -0.15, 0.2), c="B", biseau=0.04)
    s.cyl(0.16, 0.2, (0, -0.2, 0.2), (90, 0, 0), "W", 0.05)
    s.baton((0, 0.15, -0.6), (0, 0.15, -1.05), 0.1, "D")
    s.cyl(0.55, 0.16, (0, 0.15, -1.12), c="D", biseau=0.06)
    return s


@icone("service_3d_climatisation_souffle_air")
def _():
    s = Scene("face")
    s.pave(2.2, 0.75, 0.55, (0, 0, 0.55), c="B", r=0.2)
    s.pave(1.9, 0.12, 0.08, (0, -0.28, 0.32), c="D", r=0.04)
    s.boule(0.06, (0.85, -0.28, 0.75), c="W")
    for k, x in enumerate((-0.6, 0, 0.6)):
        s.tube([(x, -0.2, 0.0), (x - 0.15, -0.25, -0.4), (x + 0.12, -0.3, -0.8), (x - 0.05, -0.3, -1.1)], 0.07, "M" if k != 1 else "D")
    return s


@icone("service_3d_climatisation_thermometre")
def _():
    s = Scene("face")
    s.baton((0, 0, -0.55), (0, 0, 1.05), 0.27, "W")
    s.boule(0.5, (0, 0, -0.75), c="D")
    s.baton((0, -0.12, -0.55), (0, -0.12, 0.35), 0.13, "D")
    for k in range(4):
        s.baton((0.35, -0.02, 0.9 - k * 0.3), (0.55, -0.02, 0.9 - k * 0.3), 0.045, "M")
    return s


# ---------- Coiffure ----------
@icone("service_3d_coiffure_ciseaux")
def _():
    s = Scene("face")
    for sgn in (-1, 1):
        s.plaque([(-0.09, 0.0), (0.09, 0.0), (0.16, 0.5), (0.02, 1.35), (-0.12, 0.5)], 0.1,
                 (sgn * 0.02, -0.06 * sgn, 0.02), (0, sgn * 16, 0), "S" if sgn > 0 else "M", 0.035)
        s.tore(0.3, 0.1, (sgn * 0.45, -0.06 * sgn, -0.62), (90, 0, 0), "D")
        s.baton((sgn * 0.03, -0.06 * sgn, 0.0), (sgn * 0.3, -0.06 * sgn, -0.38), 0.1, "D")
    s.cyl(0.09, 0.3, (0, 0, 0.02), (90, 0, 0), "W", 0.03)
    return s


@icone("service_3d_coiffure_fauteuil")
def _():
    s = Scene("face")
    s.pave(1.3, 1.1, 0.28, (0, 0.35, 0.55), c="D", r=0.22)
    s.pave(1.5, 0.35, 1.0, (0, -0.05, -0.15), c="D", r=0.16)
    for sx in (-1, 1):
        s.pave(0.2, 0.2, 0.95, (sx * 0.8, -0.05, 0.2), c="M", r=0.09)
    s.baton((0, 0, -0.35), (0, 0, -0.95), 0.1, "S")
    s.cyl(0.7, 0.12, (0, 0, -1.0), c="B", biseau=0.05)
    return s


@icone("service_3d_coiffure_rasoir_electrique")
def _():
    s = Scene("face")
    s.plaque([(-0.42, -1.2), (0.42, -1.2), (0.55, 0.45), (-0.55, 0.45)], 0.6, c="D", biseau=0.25)
    s.pave(1.3, 0.5, 0.55, (0, 0, 0.72), c="B", r=0.16)
    for k in range(5):
        s.baton((-0.5 + k * 0.25, -0.2, 1.0), (-0.5 + k * 0.25, -0.2, 1.08), 0.07, "S")
    s.pave(0.3, 0.45, 0.1, (0, -0.3, -0.25), c="M", r=0.1)
    return s


@icone("service_3d_coiffure_seche_cheveux")
def _():
    s = Scene("profil")
    s.boule(0.62, (0, 0, 0.45), (1.0, 0.85, 1), c="D")
    s.cyl(0.42, 0.9, (0.85, 0, 0.45), (0, 90, 0), "D", 0.08, r2=0.33)
    s.cyl(0.3, 0.12, (1.33, 0, 0.45), (0, 90, 0), "M", 0.04)
    s.baton((-0.05, 0, 0.0), (-0.3, 0, -1.0), 0.2, "D")
    s.cyl(0.3, 0.1, (-0.58, 0, 0.45), (0, 90, 0), "S", 0.04)
    return s


# ---------- Comptabilité ----------
@icone("service_3d_comptabilite_calculatrice")
def _():
    s = Scene("face")
    s.pave(1.45, 2.0, 0.3, c="D", r=0.2)
    s.pave(1.05, 0.42, 0.06, (0, -0.16, 0.62), c="S", r=0.06)
    for i in range(3):
        for j in range(3):
            c = "M" if (j == 2 and i < 2) else "W"
            s.pave(0.26, 0.24, 0.08, (-0.37 + j * 0.37, -0.17, 0.08 - i * 0.36), c=c, r=0.07)
    return s


@icone("service_3d_comptabilite_graphique")
def _():
    s = Scene("face")
    for k, hh in enumerate((0.7, 1.15, 0.95, 1.6)):
        s.pave(0.36, hh, 0.36, (-0.72 + k * 0.48, 0, -0.9 + hh / 2), c="D" if k == 3 else "M", r=0.08)
    s.tube([(-0.9, -0.3, -0.2), (-0.35, -0.3, 0.35), (0.15, -0.3, 0.1), (0.75, -0.3, 0.85)], 0.06, "B", lisse=False)
    s.plaque([(0.6, 0.95), (0.95, 1.05), (0.88, 0.7)], 0.1, (0, -0.3, 0), c="B", biseau=0.03)
    return s


@icone("service_3d_comptabilite_pieces")
def _():
    s = Scene("dessus")
    for k in range(4):
        s.cyl(0.6, 0.18, (-0.35, 0, -0.6 + k * 0.2), c="D" if k % 2 else "B", biseau=0.05)
    for k in range(2):
        s.cyl(0.6, 0.18, (0.55, -0.25, -0.6 + k * 0.2), c="B" if k % 2 else "D", biseau=0.05)
    s.cyl(0.62, 0.16, (0.45, -0.55, 0.35), (70, 0, 20), "M", 0.05)
    s.cyl(0.36, 0.2, (0.45, -0.55, 0.35), (70, 0, 20), "S", 0.03)
    return s


@icone("service_3d_comptabilite_recu")
def _():
    s = Scene("face")
    zig = [(-0.75 + 0.25 * i, -1.1 + (0.12 if i % 2 else 0)) for i in range(7)]
    s.plaque([(-0.75, 1.1), (-0.75, -1.1)] + zig[1:] + [(0.75, 1.1)], 0.14, c="D", biseau=0.04)
    lignes(s, -0.45, 0.45, (0.7, 0.42, 0.14), -0.09, "W", 0.09)
    lignes(s, 0.05, 0.45, (-0.35,), -0.09, "M", 0.14)
    lignes(s, -0.45, -0.1, (-0.35,), -0.09, "S", 0.09)
    return s


# ---------- Cours en ligne ----------
@icone("service_3d_cours_en_ligne_toque")
def _():
    s = Scene("face")
    s.plaque([(0, 0.55), (1.3, 0.1), (0, -0.35), (-1.3, 0.1)], 0.16, (0, 0, 0.25), (-60, 0, 0), "D", 0.06)
    s.cyl(0.62, 0.55, (0, 0.05, -0.15), c="D", r2=0.55, biseau=0.06)
    s.tube([(0.0, -0.05, 0.32), (0.85, -0.2, 0.25), (0.95, -0.25, -0.35)], 0.04, "M")
    s.boule(0.12, (0.96, -0.26, -0.45), c="M")
    return s


@icone("service_3d_cours_en_ligne_livre")
def _():
    s = Scene("face")
    for sx in (-1, 1):
        s.plaque([(0, -0.75), (sx * 1.05, -0.65), (sx * 1.05, 0.75), (0, 0.65)], 0.12, (0, 0.0, 0), (0, sx * -12, 0), "W", 0.035)
        s.plaque([(0, -0.85), (sx * 1.15, -0.75), (sx * 1.15, 0.65), (0, 0.55)], 0.1, (0, 0.12, 0), (0, sx * -12, 0), "D", 0.035)
        for k in range(3):
            z = 0.35 - k * 0.3
            s.baton((sx * 0.22, -0.1, z), (sx * 0.8, -0.2, z + 0.03), 0.04, "M")
    return s


@icone("service_3d_cours_en_ligne_ordinateur")
def _():
    s = Scene("face")
    y = ecran(s, 2.0, 1.3, 0.12, (0, 0.3, 0.35))
    s.plaque([(-0.25, 0.25), (0.35, 0.0), (-0.25, -0.25)], 0.1, (0, y, 0.35), c="W", biseau=0.04)
    s.pave(2.4, 0.1, 0.9, (0, -0.25, -0.38), c="D", r=0.05)
    s.pave(0.6, 0.02, 0.3, (0, -0.42, -0.32), c="M", r=0.01)
    return s


@icone("service_3d_cours_en_ligne_tableau")
def _():
    s = Scene("face")
    s.pave(2.2, 1.5, 0.14, (0, 0, 0.25), c="D", r=0.1)
    s.pave(1.95, 1.25, 0.04, (0, -0.08, 0.25), c="B", r=0.05)
    s.tube([(-0.7, -0.12, 0.5), (-0.35, -0.12, 0.65), (-0.1, -0.12, 0.35), (0.25, -0.12, 0.55)], 0.04, "W")
    lignes(s, -0.7, 0.6, (0.05, -0.2), -0.11, "S", 0.06)
    s.baton((-0.6, 0.0, -0.5), (-0.9, 0.0, -1.15), 0.06, "D")
    s.baton((0.6, 0.0, -0.5), (0.9, 0.0, -1.15), 0.06, "D")
    return s


# ---------- Création web ----------
def fenetre_nav(s, w=2.1, h=1.6):
    s.pave(w, h, 0.18, (0, 0, 0), c="B", r=0.16)
    s.pave(w, 0.34, 0.2, (0, 0, h / 2 - 0.17), c="D", r=0.16)
    for k in range(3):
        s.boule(0.055, (-w / 2 + 0.2 + k * 0.17, -0.1, h / 2 - 0.17), c="W" if k else "M")
    return -0.1


@icone("service_3d_creation_web_navigateur")
def _():
    s = Scene("face")
    y = fenetre_nav(s)
    s.pave(0.75, 0.7, 0.06, (-0.42, y, -0.18), c="S", r=0.06)
    lignes(s, 0.15, 0.75, (0.05, -0.18, -0.41), y, "W", 0.09)
    return s


@icone("service_3d_creation_web_code")
def _():
    s = Scene("face")
    fenetre_nav(s)
    y = -0.12
    s.tube([(-0.35, y, 0.15), (-0.7, y, -0.2), (-0.35, y, -0.55)], 0.08, "W", lisse=False)
    s.tube([(0.35, y, 0.15), (0.7, y, -0.2), (0.35, y, -0.55)], 0.08, "W", lisse=False)
    s.baton((0.12, y, 0.2), (-0.12, y, -0.6), 0.07, "S")
    return s


@icone("service_3d_creation_web_curseur")
def _():
    s = Scene("face")
    s.plaque([(0, 0), (0, -1.5), (0.38, -1.12), (0.65, -1.7), (0.92, -1.56), (0.66, -1.0), (1.15, -1.0)], 0.3, (-0.4, 0, 0.85), c="D", biseau=0.08)
    for k, a in enumerate((100, 140, 180)):
        r0, r1 = 0.45, 0.75
        aa = math.radians(a)
        s.baton((-0.4 + r0 * math.cos(aa), 0, 0.85 + r0 * math.sin(aa) * 0.9), (-0.4 + r1 * math.cos(aa), 0, 0.85 + r1 * math.sin(aa) * 0.9), 0.06, "M")
    return s


@icone("service_3d_creation_web_formulaire")
def _():
    s = Scene("face")
    fenetre_nav(s)
    y = -0.11
    for k in range(2):
        z = 0.15 - k * 0.5
        s.pave(0.3, 0.3, 0.06, (-0.6, y, z), c="M", r=0.06)
        s.tube([(-0.7, y - 0.04, z), (-0.62, y - 0.04, z - 0.08), (-0.48, y - 0.04, z + 0.1)], 0.03, "W", lisse=False)
        s.pave(1.0, 0.24, 0.05, (0.2, y, z), c="W", r=0.08)
    return s


# ---------- Cuisine à domicile ----------
@icone("service_3d_cuisine_a_domicile_marmite")
def _():
    s = Scene("dessus")
    s.cyl(1.1, 1.2, (0, 0, 0), c="D", biseau=0.12)
    s.cyl(1.16, 0.1, (0, 0, 0.62), c="M", biseau=0.04)
    s.boule(1.1, (0, 0, 0.66), (1, 1, 0.28), c="M")
    s.cyl(0.16, 0.2, (0, 0, 1.05), c="L", biseau=0.06)
    for sx in (-1, 1):
        s.tore(0.24, 0.07, (sx * 1.22, 0, 0.35), (90, 0, 0), "D")
    for x in (-0.35, 0, 0.35):
        s.tube([(x, 0, 1.35), (x + 0.12, 0, 1.55), (x - 0.05, 0, 1.75)], 0.035, "M")
    return s


@icone("service_3d_cuisine_a_domicile_assiette")
def _():
    s = Scene("dessus")
    s.cyl(1.05, 0.14, (0, 0, 0), c="B", r2=1.2, biseau=0.04)
    s.cyl(0.78, 0.15, (0, 0, 0.01), c="S", biseau=0.03)
    s.boule(0.32, (-0.15, 0.05, 0.12), (1, 1, 0.55), c="D")
    s.boule(0.22, (0.3, -0.2, 0.1), (1, 1, 0.6), c="M")
    s.boule(0.15, (0.2, 0.35, 0.09), (1, 1, 0.6), c="W")
    return s


@icone("service_3d_cuisine_a_domicile_couverts")
def _():
    s = Scene("face")
    s.baton((-0.45, 0, 0.35), (-0.45, 0, -1.2), 0.1, "D")
    for k in (-0.18, 0, 0.18):
        s.baton((-0.45 + k, 0, 0.45), (-0.45 + k, 0, 1.15), 0.05, "D")
    s.boite((0.5, 0.12, 0.22), (-0.45, 0, 0.42), c="D", biseau=0.05)
    s.baton((0.45, 0, 0.2), (0.45, 0, -1.2), 0.1, "M")
    s.plaque([(0.45, 1.2), (0.7, 0.9), (0.62, 0.2), (0.45, 0.15)], 0.14, c="M", biseau=0.05)
    return s


@icone("service_3d_cuisine_a_domicile_toque")
def _():
    s = Scene("face")
    s.cyl(0.62, 0.55, (0, 0, -0.65), c="D", biseau=0.05)
    s.baton((-0.62, -0.02, -0.5), (0.62, -0.02, -0.5), 0.05, "S")
    for (x, z, r) in ((-0.55, 0.15, 0.5), (0.55, 0.15, 0.5), (0, 0.45, 0.6), (0, -0.05, 0.55)):
        s.boule(r, (x, 0, z), c="M")
    return s


# ---------- Déménagement ----------
def camion(s, c_caisse="D", remorque=False):
    s.pave(1.5, 1.15, 1.0, (-0.45, 0, 0.2), c=c_caisse, r=0.12)
    s.plaque([(0.3, -0.38), (1.1, -0.38), (1.1, 0.15), (0.85, 0.55), (0.3, 0.55)], 0.95, (0, 0, 0), c="B", biseau=0.12)
    s.pave(0.35, 0.3, 0.02, (0.72, -0.48, 0.28), c="S", r=0.05)
    for x in (-0.75, 0.75):
        s.cyl(0.26, 0.24, (x, -0.38, -0.45), (90, 0, 0), "D" if c_caisse != "D" else "B", 0.06)
        s.cyl(0.11, 0.26, (x, -0.38, -0.45), (90, 0, 0), "W", 0.03)


@icone("service_3d_demenagement_camion")
def _():
    s = Scene("profil")
    camion(s)
    return s


@icone("service_3d_demenagement_camion_remorque")
def _():
    s = Scene("profil")
    camion(s, "M")
    s.pave(0.9, 0.6, 0.9, (-1.9, 0, -0.05), c="D", r=0.1)
    s.baton((-1.35, 0, -0.3), (-1.2, 0, -0.3), 0.04, "D")
    s.cyl(0.24, 0.22, (-1.9, -0.38, -0.45), (90, 0, 0), "B", 0.06)
    s.cyl(0.1, 0.24, (-1.9, -0.38, -0.45), (90, 0, 0), "W", 0.03)
    return s


@icone("service_3d_demenagement_carton")
def _():
    s = Scene("dessus")
    s.boite((1.8, 1.4, 1.2), (0, 0, 0), c="B", biseau=0.05)
    s.boite((0.36, 1.42, 0.06), (0, 0, 0.6), c="M", biseau=0.02)
    s.boite((0.36, 0.06, 0.5), (0, -0.7, 0.36), c="M", biseau=0.02)
    s.boite((1.82, 0.04, 0.05), (0, -0.0, 0.6), c="D", biseau=0.01)
    s.pave(0.5, 0.24, 0.03, (-0.5, -0.71, -0.2), c="W", r=0.05)
    return s


@icone("service_3d_demenagement_cle")
def _():
    s = Scene("face")
    s.plaque(cercle(0.6, -0.5, 0.45), 0.24, c="D", biseau=0.08, trous=[cercle(0.22, -0.5, 0.45, n=40)])
    s.plaque([(-0.1, 0.32), (1.2, 0.32), (1.2, -0.12), (1.0, -0.12), (1.0, -0.35), (0.8, -0.35), (0.8, -0.12), (0.6, -0.12), (0.6, -0.28), (0.4, -0.28), (0.4, 0.05), (-0.1, 0.05)],
             0.2, c="D", biseau=0.06)
    s.tore(0.32, 0.05, (-1.0, 0, 0.75), (90, 0, 0), "M")
    return s


# ---------- Désinsectisation ----------
@icone("service_3d_desinsectisation_bouclier")
def _():
    s = Scene("face")
    pts = [(0, 1.2), (0.95, 0.85), (0.9, 0.0)] + [(0.9 * math.cos(math.radians(a)), -0.1 + 1.15 * math.sin(math.radians(a))) for a in range(-10, -90, -8)] + [(0, -1.25)]
    pts = pts + [(-x, y) for x, y in reversed(pts[1:-1])]
    s.plaque(pts, 0.35, c="D", biseau=0.12)
    s.tube([(-0.4, -0.22, 0.0), (-0.08, -0.22, -0.32), (0.45, -0.22, 0.38)], 0.1, "W", lisse=False)
    return s


@icone("service_3d_desinsectisation_cafard")
def _():
    s = Scene("dessus")
    s.boule(0.62, (0, 0.1, 0), (0.75, 1.15, 0.45), c="D")
    s.boule(0.3, (0, -0.75, 0.05), (1, 0.85, 0.7), c="B")
    s.baton((0, -0.15, 0.27), (0, 0.8, 0.22), 0.025, "M")
    for sx in (-1, 1):
        for k, dy in enumerate((-0.35, 0.05, 0.45)):
            s.tube([(sx * 0.35, dy, 0), (sx * 0.8, dy - 0.1, 0.1), (sx * 0.95, dy + 0.2 * (k - 1), -0.2)], 0.04, "D")
        s.tube([(sx * 0.1, -0.98, 0.1), (sx * 0.35, -1.35, 0.3), (sx * 0.6, -1.5, 0.2)], 0.025, "M")
    return s


@icone("service_3d_desinsectisation_pulverisateur")
def _():
    s = Scene("face")
    s.cyl(0.52, 1.45, (0, 0, -0.45), c="D", biseau=0.12)
    s.pave(0.9, 0.5, 0.05, (0, -0.52, -0.5), c="S", r=0.05)
    s.cyl(0.25, 0.35, (0, 0, 0.45), c="B", biseau=0.05)
    s.pave(0.7, 0.32, 0.45, (0.15, 0, 0.75), c="M", r=0.12)
    for k in range(3):
        s.boule(0.07, (0.75 + k * 0.2, 0, 0.78 + (k - 1) * 0.16), c="S")
    return s


@icone("service_3d_desinsectisation_souris")
def _():
    s = Scene("face")
    s.boule(0.75, (0, 0.1, -0.2), (1.05, 0.85, 0.85), c="D")
    for sx in (-1, 1):
        s.cyl(0.36, 0.12, (sx * 0.55, 0.05, 0.55), (90, 0, 0), "D", 0.05)
        s.cyl(0.24, 0.14, (sx * 0.55, 0.02, 0.55), (90, 0, 0), "M", 0.04)
        s.boule(0.09, (sx * 0.25, -0.58, -0.05), c="W")
        for dz in (-0.05, 0.08):
            s.baton((sx * 0.35, -0.6, -0.35 + dz), (sx * 0.9, -0.55, -0.3 + dz * 2), 0.018, "S")
    s.boule(0.11, (0, -0.72, -0.32), c="M")
    s.tube([(0.6, 0.3, -0.75), (1.05, 0.2, -0.95), (1.2, 0.0, -0.6)], 0.05, "M")
    return s


# ---------- Électricité ----------
@icone("service_3d_electricite_eclair")
def _():
    s = Scene("face")
    s.plaque([(0.25, 1.2), (-0.55, -0.1), (-0.05, -0.1), (-0.35, -1.2), (0.6, 0.25), (0.08, 0.25), (0.45, 1.2)], 0.4, c="D", biseau=0.13)
    return s


@icone("service_3d_electricite_prise")
def _():
    s = Scene("face")
    s.pave(1.9, 1.9, 0.26, c="B", r=0.35)
    s.cyl(0.66, 0.2, (0, -0.12, 0), (90, 0, 0), "W", 0.06)
    for x in (-0.25, 0.25):
        s.cyl(0.09, 0.2, (x, -0.2, 0), (90, 0, 0), "D", 0.03)
    return s


@icone("service_3d_electricite_ampoule")
def _():
    s = Scene("face")
    s.boule(0.72, (0, 0, 0.35), c="M")
    s.cyl(0.34, 0.5, (0, 0, -0.35), c="M", r2=0.42, biseau=0.03)
    for k in range(3):
        s.cyl(0.34, 0.12, (0, 0, -0.66 - k * 0.14), c="D", biseau=0.05)
    s.boule(0.12, (0, 0, -1.08), c="D")
    s.tube([(-0.2, -0.3, 0.1), (-0.1, -0.5, 0.55), (0.1, -0.5, 0.55), (0.2, -0.3, 0.1)], 0.04, "W")
    return s


@icone("service_3d_electricite_marche_arret")
def _():
    s = Scene("face")
    s.plaque(anneau_arc(1.0, 0.7, 120, 420), 0.34, c="D", biseau=0.12)
    s.baton((0, 0, 0.1), (0, 0, 1.05), 0.16, "M")
    return s


# ---------- Électroménager ----------
@icone("service_3d_electromenager_refrigerateur")
def _():
    s = Scene("face")
    s.pave(1.3, 2.2, 1.0, c="B", r=0.16)
    s.pave(1.24, 0.03, 0.05, (0, -0.52, 0.3), c="D", r=0.01)
    s.baton((-0.45, -0.58, 0.55), (-0.45, -0.58, 0.85), 0.06, "W")
    s.baton((-0.45, -0.58, -0.05), (-0.45, -0.58, -0.55), 0.06, "W")
    return s


@icone("service_3d_electromenager_cuisiniere")
def _():
    s = Scene("face")
    s.pave(1.8, 1.9, 1.2, c="B", r=0.14)
    s.pave(1.4, 0.9, 0.06, (0, -0.6, -0.3), c="D", r=0.1)
    s.pave(1.1, 0.5, 0.04, (0, -0.64, -0.25), c="S", r=0.06)
    for x in (-0.5, -0.17, 0.17, 0.5):
        s.cyl(0.08, 0.1, (x, -0.62, 0.55), (90, 0, 0), "W", 0.03)
    for x in (-0.45, 0.45):
        for y in (-0.25, 0.25):
            s.cyl(0.24, 0.05, (x, y, 0.96), c="S", biseau=0.02)
    return s


@icone("service_3d_electromenager_micro_ondes")
def _():
    s = Scene("face")
    s.pave(2.2, 1.35, 1.2, c="B", r=0.14)
    s.pave(1.45, 1.0, 0.06, (-0.25, -0.6, 0), c="D", r=0.08)
    s.pave(1.15, 0.72, 0.04, (-0.25, -0.64, 0), c="S", r=0.06)
    for k in range(3):
        s.cyl(0.09, 0.08, (0.78, -0.62, 0.32 - k * 0.3), (90, 0, 0), "W", 0.03)
    return s


@icone("service_3d_electromenager_fer_a_repasser")
def _():
    s = Scene("profil")
    s.plaque([(-1.2, -0.4), (0.8, -0.4), (1.35, -0.05), (0.9, 0.3), (-1.2, 0.3)], 1.0, c="B", biseau=0.22)
    s.plaque([(-1.25, -0.52), (0.85, -0.52), (1.45, -0.12), (1.2, -0.38), (0.9, -0.6), (-1.25, -0.6)], 1.05, c="D", biseau=0.05)
    s.baton((-0.85, 0, 0.45), (0.35, 0, 0.45), 0.15, "D")
    s.baton((-0.85, 0, 0.45), (-0.95, 0, 0.2), 0.15, "D")
    s.baton((0.35, 0, 0.45), (0.55, 0, 0.2), 0.13, "D")
    s.boule(0.1, (0.1, -0.52, 0.0), c="W")
    return s


# ---------- Esthétique et ongles ----------
@icone("service_3d_esthetique_et_ongles_etincelles")
def _():
    s = Scene("face")
    s.plaque(etoile(1.05, 0.28, 4, 90, -0.2, -0.15), 0.35, c="D", biseau=0.1)
    s.plaque(etoile(0.5, 0.14, 4, 90, 0.75, 0.75), 0.28, c="M", biseau=0.07)
    s.plaque(etoile(0.32, 0.09, 4, 90, 0.85, -0.75), 0.22, c="S", biseau=0.05)
    return s


@icone("service_3d_esthetique_et_ongles_vernis")
def _():
    s = Scene("face")
    s.pave(1.2, 1.1, 1.2, (0, 0, -0.55), c="D", r=0.3)
    s.pave(0.9, 0.2, 0.9, (0, 0, 0.08), c="S", r=0.08)
    s.cyl(0.3, 0.95, (0, 0, 0.62), c="M", r2=0.26, biseau=0.08)
    s.boule(0.18, (-0.25, -0.5, -0.3), (1, 0.4, 1.4), c="W")
    return s


@icone("service_3d_esthetique_et_ongles_rouge_a_levres")
def _():
    s = Scene("face")
    s.cyl(0.38, 0.8, (0, 0, -0.75), c="D", biseau=0.06)
    s.cyl(0.42, 0.12, (0, 0, -0.32), c="S", biseau=0.04)
    s.cyl(0.3, 0.55, (0, 0, 0.0), c="B", biseau=0.04)
    s.cyl(0.26, 0.7, (0, 0, 0.62), c="M", r2=0.08, biseau=0.06, n=64)
    return s


@icone("service_3d_esthetique_et_ongles_pinceau")
def _():
    s = Scene("profil")
    s.baton((-1.1, 0, -1.0), (0.15, 0, 0.25), 0.11, "D")
    s.cyl(0.15, 0.35, (0.3, 0, 0.4), (0, 45, 0), "S", 0.04)
    s.boule(0.3, (0.62, 0, 0.72), (0.7, 0.7, 1.5), (0, 45, 0), "M")
    return s


# ---------- Graphisme ----------
@icone("service_3d_graphisme_plume")
def _():
    s = Scene("face")
    s.plaque([(0, 1.1), (0.55, 0.2), (0.32, -0.55), (0, -0.85), (-0.32, -0.55), (-0.55, 0.2)], 0.3, c="D", biseau=0.1)
    s.baton((0, -0.2, -0.2), (0, -0.2, 0.75), 0.04, "W")
    s.cyl(0.13, 0.24, (0, -0.22, -0.2), (90, 0, 0), "W", 0.04)
    s.pave(0.75, 0.35, 0.35, (0, 0, -1.05), c="M", r=0.12)
    return s


@icone("service_3d_graphisme_palette")
def _():
    s = Scene("face")
    pts = [(1.1 * math.cos(math.radians(a)), 0.85 * math.sin(math.radians(a))) for a in range(0, 360, 8)]
    s.plaque(pts, 0.22, c="M", biseau=0.08, trous=[cercle(0.2, 0.55, -0.3, n=32)])
    for (x, z, c) in ((-0.55, 0.35, "D"), (-0.05, 0.5, "B"), (0.5, 0.35, "W"), (-0.6, -0.2, "D")):
        s.boule(0.2, (x, -0.1, z), (1, 0.5, 1), c=c)
    return s


@icone("service_3d_graphisme_pinceau")
def _():
    s = Scene("profil")
    s.baton((0.95, 0, 1.0), (-0.05, 0, 0.0), 0.12, "D")
    s.cyl(0.17, 0.35, (-0.2, 0, -0.15), (0, -45, 0), "S", 0.04)
    s.boule(0.32, (-0.55, 0, -0.5), (0.75, 0.75, 1.5), (0, -45, 0), "M")
    s.boule(0.12, (-0.9, -0.2, -1.0), (1, 0.5, 0.7), c="B")
    return s


@icone("service_3d_graphisme_image")
def _():
    s = Scene("face")
    s.pave(2.0, 1.6, 0.18, c="B", r=0.18)
    s.pave(1.7, 1.3, 0.04, (0, -0.1, 0), c="S", r=0.08)
    s.plaque([(-0.8, -0.6), (-0.25, 0.15), (0.15, -0.3), (0.45, 0.0), (0.82, -0.6)], 0.08, (0, -0.15, 0), c="D", biseau=0.03)
    s.boule(0.18, (0.45, -0.14, 0.35), (1, 0.4, 1), c="M")
    return s


# ---------- Informatique ----------
@icone("service_3d_informatique_ordinateur_portable")
def _():
    s = Scene("face")
    ecran(s, 2.0, 1.3, 0.1, (0, 0.35, 0.45), "D", "S")
    s.plaque([(-1.3, 0), (1.3, 0), (1.15, 0.9), (-1.15, 0.9)], 0.1, (0, -0.15, -0.35), (-80, 0, 0), "B", 0.04)
    s.pave(0.6, 0.02, 0.22, (0, -0.35, -0.32), c="M", r=0.02)
    return s


@icone("service_3d_informatique_ecran")
def _():
    s = Scene("face")
    ecran(s, 2.2, 1.4, 0.14, (0, 0, 0.35))
    s.pave(0.3, 0.45, 0.14, (0, 0.05, -0.55), c="D", r=0.05)
    s.pave(1.0, 0.12, 0.45, (0, 0.05, -0.8), c="B", r=0.05)
    return s


@icone("service_3d_informatique_imprimante")
def _():
    s = Scene("face")
    s.pave(1.3, 0.7, 0.2, (0, 0.2, 0.75), c="W", r=0.05)
    s.pave(2.1, 0.9, 1.1, (0, 0, 0.0), c="D", r=0.2)
    s.pave(1.4, 0.1, 0.05, (0, -0.56, -0.05), c="S", r=0.03)
    s.plaque([(-0.6, -0.15), (0.6, -0.15), (0.6, -1.05), (-0.6, -1.05)], 0.08, (0, -0.6, 0.0), (-10, 0, 0), "W", 0.02)
    lignes(s, -0.35, 0.35, (-0.5, -0.75), -0.72, "M", 0.06)
    s.boule(0.07, (0.78, -0.56, 0.22), c="M")
    return s


@icone("service_3d_informatique_wifi")
def _():
    s = Scene("face")
    for k, (R, c) in enumerate(((1.25, "D"), (0.85, "B"), (0.45, "M"))):
        s.plaque(anneau_arc(R, R - 0.24, 45, 135, cy=-0.75), 0.3, c=c, biseau=0.1)
    s.boule(0.17, (0, 0, -0.75), c="D")
    return s


# ---------- Jardinage ----------
@icone("service_3d_jardinage_pot_fleurs")
def _():
    s = Scene("face")
    s.cyl(0.62, 0.8, (0, 0, -0.75), c="D", r2=0.82, biseau=0.06)
    s.cyl(0.88, 0.2, (0, 0, -0.3), c="B", biseau=0.06)
    s.tube([(0, 0, -0.2), (0.05, 0, 0.45), (0, 0, 1.0)], 0.06, "M")
    for sx, z in ((-1, 0.25), (1, 0.55)):
        s.plaque([(0, 0), (sx * 0.3, 0.22), (sx * 0.65, 0.2), (sx * 0.5, -0.05), (sx * 0.25, -0.12)], 0.12, (0, 0, z), c="M", biseau=0.04)
    for k in range(6):
        a = math.radians(60 * k)
        s.boule(0.2, (0.27 * math.cos(a), 0, 1.05 + 0.27 * math.sin(a)), (1, 0.6, 1), c="S")
    s.boule(0.15, (0, -0.1, 1.05), c="B")
    return s


@icone("service_3d_jardinage_arrosoir")
def _():
    s = Scene("profil")
    s.cyl(0.62, 1.1, (0, 0, -0.2), c="D", biseau=0.1)
    s.baton((0.55, 0, -0.5), (1.35, 0, 0.35), 0.1, "B")
    s.cyl(0.18, 0.2, (1.42, 0, 0.42), (0, 45, 0), "M", 0.05)
    s.tore(0.42, 0.08, (-0.5, 0, 0.1), (90, 0, 0), "B", arc=360)
    s.cyl(0.35, 0.08, (0, 0, 0.36), c="M", biseau=0.03)
    return s


@icone("service_3d_jardinage_pelle")
def _():
    s = Scene("profil")
    s.baton((0.0, 0, -0.1), (0.0, 0, 1.0), 0.09, "B")
    s.plaque([(-0.45, 1.05), (0.45, 1.05), (0.3, 1.35), (-0.3, 1.35)], 0.15, c="B", biseau=0.05)
    s.plaque([(-0.5, -0.1), (0.5, -0.1), (0.45, -0.9), (0, -1.3), (-0.45, -0.9)], 0.14, c="D", biseau=0.05)
    return s


@icone("service_3d_jardinage_secateur")
def _():
    s = Scene("face")
    for sgn in (-1, 1):
        s.plaque([(-0.1, 0.0), (0.12, 0.0), (0.2, 0.55), (0.0, 1.15), (-0.18, 0.5)], 0.12,
                 (0, -0.06 * sgn, 0.05), (0, sgn * 14, 0), "S" if sgn > 0 else "M", 0.04)
        s.tube([(0, -0.06 * sgn, 0), (sgn * 0.35, -0.06 * sgn, -0.6), (sgn * 0.5, -0.06 * sgn, -1.2)], 0.14, "D")
    s.cyl(0.11, 0.35, (0, 0, 0.02), (90, 0, 0), "W", 0.03)
    return s


# ---------- Mécanique auto et moto ----------
@icone("service_3d_mecanique_auto_moto_voiture")
def _():
    s = Scene("profil")
    s.plaque([(-1.3, -0.3), (1.3, -0.3), (1.3, 0.15), (0.85, 0.3), (0.5, 0.75), (-0.55, 0.75), (-0.9, 0.3), (-1.3, 0.2)], 1.0, c="D", biseau=0.18)
    s.plaque([(0.38, 0.38), (0.7, 0.38), (0.45, 0.66)], 1.02, c="S", biseau=0.04)
    s.plaque([(-0.75, 0.38), (0.25, 0.38), (0.25, 0.66), (-0.5, 0.66)], 1.02, c="S", biseau=0.04)
    for x in (-0.75, 0.75):
        s.cyl(0.3, 1.02, (x, 0, -0.3), (90, 0, 0), "B", 0.08)
        s.cyl(0.13, 1.04, (x, 0, -0.3), (90, 0, 0), "W", 0.03)
    s.boule(0.1, (1.28, -0.35, 0.0), c="W")
    return s


@icone("service_3d_mecanique_auto_moto_moto")
def _():
    s = Scene("profil")
    for x in (-0.85, 0.85):
        s.tore(0.42, 0.13, (x, 0, -0.35), (90, 0, 0), "D")
        s.cyl(0.12, 0.2, (x, 0, -0.35), (90, 0, 0), "S", 0.03)
    s.plaque([(-0.85, -0.3), (-0.3, 0.2), (0.35, 0.2), (0.85, -0.3), (0.2, -0.3), (-0.3, -0.35)], 0.3, c="B", biseau=0.08)
    s.boule(0.36, (0.05, 0, 0.35), (1.3, 0.8, 0.7), c="M")
    s.baton((0.55, 0, 0.2), (0.75, 0, 0.75), 0.06, "D")
    s.baton((0.6, 0, 0.75), (0.95, 0, 0.75), 0.06, "D")
    return s


@icone("service_3d_mecanique_auto_moto_cle")
def _():
    s = Scene("face")
    s.baton((-0.7, 0, -0.7), (0.55, 0, 0.55), 0.17, "D")
    s.plaque(cercle(0.45, 0.75, 0.75, n=48), 0.24, c="D", biseau=0.08, trous=[rect(0.36, 0.5, 0.05, 0.9, 0.9)])
    s.plaque(cercle(0.38, -0.82, -0.82, n=48), 0.24, c="M", biseau=0.08, trous=[cercle(0.18, -0.82, -0.82, n=6, a0=30, a1=390)])
    return s


@icone("service_3d_mecanique_auto_moto_bidon")
def _():
    s = Scene("face")
    s.plaque([(-0.75, -1.0), (0.75, -1.0), (0.75, 0.6), (0.35, 1.0), (-0.75, 1.0)], 0.7, c="D", biseau=0.15, trous=[rect(0.6, 0.32, 0.12, -0.2, 0.62)])
    s.cyl(0.2, 0.25, (0.55, 0, 1.0), (0, 40, 0), "M", 0.05)
    s.plaque(goutte(0.55), 0.1, (0, -0.38, -0.2), c="S", biseau=0.04)
    return s


# ---------- Montage et petites réparations ----------
@icone("service_3d_montage_et_petites_reparations_marteau")
def _():
    s = Scene("profil")
    s.baton((0.0, 0, -1.2), (0.0, 0, 0.5), 0.14, "B")
    s.pave(1.5, 0.55, 0.55, (0.1, 0, 0.75), c="D", r=0.12)
    s.cyl(0.28, 0.3, (0.9, 0, 0.75), (0, 90, 0), "D", 0.06)
    s.cyl(0.16, 0.3, (0.0, 0, -1.2), c="D", biseau=0.06)
    return s


@icone("service_3d_montage_et_petites_reparations_tournevis")
def _():
    s = Scene("profil")
    s.cyl(0.26, 1.05, (0, 0, -0.55), c="D", r2=0.22, biseau=0.12)
    s.cyl(0.24, 0.12, (0, 0, 0.02), c="M", biseau=0.04)
    s.cyl(0.07, 1.0, (0, 0, 0.55), c="S", biseau=0.02)
    s.boite((0.2, 0.04, 0.14), (0, 0, 1.08), c="S", biseau=0.01)
    return s


@icone("service_3d_montage_et_petites_reparations_perceuse")
def _():
    s = Scene("profil")
    s.pave(1.5, 0.7, 0.6, (0.05, 0, 0.45), c="D", r=0.28)
    s.plaque([(-0.35, 0.2), (0.2, 0.2), (0.05, -0.95), (-0.45, -0.95)], 0.5, c="D", biseau=0.15)
    s.pave(0.7, 0.35, 0.6, (-0.2, 0, -1.0), c="B", r=0.1)
    s.cyl(0.18, 0.3, (0.9, 0, 0.45), (0, 90, 0), "M", 0.05)
    s.cyl(0.05, 0.6, (1.3, 0, 0.45), (0, 90, 0), "S", 0.01)
    return s


@icone("service_3d_montage_et_petites_reparations_metre")
def _():
    s = Scene("face")
    s.pave(1.35, 1.35, 0.6, (-0.25, 0, 0.0), c="D", r=0.3)
    s.cyl(0.36, 0.08, (-0.25, -0.32, 0.0), (90, 0, 0), "M", 0.03)
    s.boite((1.0, 0.5, 0.05), (0.85, 0, -0.55), c="S", biseau=0.01)
    s.boite((0.05, 0.5, 0.2), (1.35, 0, -0.5), c="B", biseau=0.01)
    for k in range(4):
        s.boite((0.02, 0.02, 0.1), (0.5 + k * 0.22, -0.26, -0.52), c="D", biseau=0)
    return s


# ---------- Montage vidéo et sous-titrage ----------
@icone("service_3d_montage_et_sous_titrage_clap")
def _():
    s = Scene("face")
    s.pave(2.0, 1.3, 0.24, (0, 0, -0.35), c="D", r=0.12)
    s.plaque([(-1.0, 0.33), (1.0, 0.33), (1.0, 0.63), (-1.0, 0.63)], 0.24, (0, 0, 0), c="W", biseau=0.05)
    s.plaque([(-1.0, 0.0), (1.0, 0.0), (1.0, 0.3), (-1.0, 0.3)], 0.24, (-0.9, 0, 0.75), (0, -14, 0), "W", 0.05)
    for k in range(4):
        x = -0.75 + k * 0.5
        s.plaque([(x, 0.33), (x + 0.2, 0.33), (x + 0.35, 0.63), (x + 0.15, 0.63)], 0.26, c="D", biseau=0.02)
    lignes(s, -0.7, 0.2, (-0.25, -0.6), -0.14, "M", 0.1)
    return s


@icone("service_3d_montage_et_sous_titrage_camera")
def _():
    s = Scene("profil")
    s.pave(1.5, 1.0, 0.8, (-0.2, 0, 0), c="D", r=0.2)
    s.plaque([(0.55, -0.2), (1.2, -0.55), (1.2, 0.55), (0.55, 0.2)], 0.6, c="B", biseau=0.1)
    for x in (-0.55, 0.15):
        s.cyl(0.36, 0.25, (x, 0, 0.82), (90, 0, 0), "M", 0.06)
        s.cyl(0.14, 0.27, (x, 0, 0.82), (90, 0, 0), "D", 0.03)
    return s


@icone("service_3d_montage_et_sous_titrage_pellicule")
def _():
    s = Scene("face")
    s.cyl(0.95, 0.3, (0, 0, 0.1), (90, 0, 0), "D", 0.08)
    for k in range(5):
        a = math.radians(90 + 72 * k)
        s.cyl(0.2, 0.33, (0.55 * math.cos(a), 0, 0.1 + 0.55 * math.sin(a)), (90, 0, 0), "S", 0.03)
    s.cyl(0.1, 0.34, (0, 0, 0.1), (90, 0, 0), "W", 0.02)
    s.plaque([(0.5, -0.75), (1.35, -0.75), (1.35, -1.05), (0.5, -1.05)], 0.3, c="B", biseau=0.04)
    return s


@icone("service_3d_montage_et_sous_titrage_sous_titres")
def _():
    s = Scene("face")
    s.pave(2.2, 1.5, 0.2, c="D", r=0.2)
    s.pave(1.9, 1.2, 0.04, (0, -0.11, 0), c="B", r=0.08)
    s.plaque([(-0.2, 0.5), (0.35, 0.22), (-0.2, -0.06)], 0.1, (0, -0.15, 0), c="W", biseau=0.04)
    lignes(s, -0.65, 0.65, (-0.3,), -0.15, "W", 0.1)
    lignes(s, -0.4, 0.4, (-0.5,), -0.15, "M", 0.1)
    return s


# ---------- Nettoyage ----------
@icone("service_3d_nettoyage_vaporisateur")
def _():
    s = Scene("face")
    s.plaque([(-0.5, -1.1), (0.5, -1.1), (0.55, 0.0), (0.3, 0.35), (-0.3, 0.35), (-0.55, 0.0)], 0.7, c="D", biseau=0.2)
    s.pave(0.5, 0.3, 0.45, (0, 0, 0.5), c="B", r=0.08)
    s.pave(0.85, 0.35, 0.35, (0.2, 0, 0.85), c="M", r=0.12)
    s.baton((-0.2, 0, 0.6), (-0.35, 0, 0.25), 0.06, "M")
    s.pave(0.6, 0.45, 0.05, (0, -0.36, -0.45), c="S", r=0.06)
    for k in range(3):
        s.boule(0.07, (0.8 + k * 0.18, 0, 0.88 + (k - 1) * 0.15), c="S")
    return s


@icone("service_3d_nettoyage_balai")
def _():
    s = Scene("face")
    s.baton((0.55, 0, 1.3), (0.0, 0, -0.1), 0.11, "B")
    s.pave(0.9, 0.3, 0.45, (-0.08, 0, -0.18), (0, -20, 0), c="D", r=0.12)
    s.plaque([(-0.5, -0.2), (0.35, 0.05), (0.55, -0.15), (0.25, -1.15), (-0.95, -1.05)], 0.4, (0, 0, 0), c="M", biseau=0.1)
    return s


@icone("service_3d_nettoyage_distributeur_savon")
def _():
    s = Scene("face")
    s.cyl(0.62, 1.3, (0, 0, -0.5), c="D", biseau=0.2)
    s.cyl(0.2, 0.35, (0, 0, 0.32), c="B", biseau=0.04)
    s.pave(0.75, 0.2, 0.3, (0.2, 0, 0.58), c="M", r=0.08)
    s.plaque(goutte(0.7), 0.1, (0, -0.6, -0.5), c="S", biseau=0.04)
    for (x, z, r) in ((0.9, 0.9, 0.14), (1.05, 0.5, 0.09), (-0.8, 0.7, 0.11)):
        s.boule(r, (x, 0, z), c="S")
    return s


@icone("service_3d_nettoyage_machine_laver")
def _():
    s = Scene("face")
    s.pave(1.8, 2.0, 1.0, c="B", r=0.16)
    s.pave(1.8, 0.45, 1.02, (0, 0, 0.78), c="D", r=0.16)
    s.cyl(0.58, 0.1, (0, -0.52, -0.2), (90, 0, 0), "W", 0.04)
    s.cyl(0.44, 0.12, (0, -0.55, -0.2), (90, 0, 0), "S", 0.03)
    s.pave(0.5, 0.16, 0.04, (-0.45, -0.52, 0.78), c="S", r=0.04)
    s.cyl(0.1, 0.06, (0.6, -0.52, 0.78), (90, 0, 0), "W", 0.02)
    return s


# ---------- Peinture ----------
@icone("service_3d_peinture_rouleau")
def _():
    s = Scene((0.45, -1.0, 0.4))
    s.cyl(0.42, 1.7, (0, 0, 0.9), (0, 90, 0), "D", 0.08)
    for x in (-0.86, 0.86):
        s.cyl(0.2, 0.06, (x, 0, 0.9), (0, 90, 0), "L", 0.02)
    s.tube([(0.88, 0, 0.9), (1.08, 0, 0.9), (1.1, 0, 0.35), (0.2, 0, 0.2), (0.05, 0, -0.35)], 0.06, "M")
    s.cyl(0.17, 0.9, (0.02, 0, -0.8), c="D", biseau=0.1)
    s.boule(0.07, (0.02, 0, -1.2), c="L")
    return s


@icone("service_3d_peinture_pinceau_large")
def _():
    s = Scene("face")
    s.baton((0, 0, 0.35), (0, 0, 1.2), 0.15, "B")
    s.pave(1.0, 0.35, 0.3, (0, 0, 0.2), c="S", r=0.08)
    s.plaque([(-0.5, 0.05), (0.5, 0.05), (0.5, -0.9), (0.2, -1.1), (-0.15, -0.95), (-0.5, -1.05)], 0.3, c="D", biseau=0.08)
    return s


@icone("service_3d_peinture_seau")
def _():
    s = Scene("dessus")
    s.cyl(0.8, 1.25, c="D", r2=0.95, biseau=0.06)
    s.cyl(0.84, 0.08, (0, 0, 0.6), c="M", biseau=0.02)
    s.tore(1.0, 0.05, (0, 0, 0.35), (90, -30, 0), "B", arc=180)
    s.plaque([(-0.3, 0.55), (0.3, 0.55), (0.25, 0.1), (0.05, -0.3), (-0.05, 0.05), (-0.25, -0.05)], 0.08, (0, -0.84, 0), (0, 0, 0), "M", 0.03)
    return s


@icone("service_3d_peinture_palette")
def _():
    s = Scene("face")
    pts = [(1.1 * math.cos(math.radians(a)), 0.85 * math.sin(math.radians(a))) for a in range(0, 360, 8)]
    s.plaque(pts, 0.22, c="D", biseau=0.08, trous=[cercle(0.2, 0.55, -0.3, n=32)])
    for (x, z, c) in ((-0.55, 0.35, "W"), (-0.05, 0.5, "M"), (0.5, 0.35, "S"), (-0.6, -0.2, "B")):
        s.boule(0.2, (x, -0.1, z), (1, 0.5, 1), c=c)
    return s


# ---------- Plans et dessin technique ----------
@icone("service_3d_plans_et_dessin_technique_plan")
def _():
    s = Scene("face")
    s.plaque([(-1.1, -0.8), (0.9, -0.8), (0.9, 0.8), (-1.1, 0.8)], 0.08, c="B", biseau=0.02)
    s.cyl(0.18, 1.75, (1.0, 0, 0), c="D", biseau=0.05)
    s.tube([(-0.75, -0.06, -0.45), (-0.75, -0.06, 0.45), (0.0, -0.06, 0.45), (0.0, -0.06, -0.05), (0.55, -0.06, -0.05), (0.55, -0.06, -0.45), (-0.75, -0.06, -0.45)], 0.035, "W", lisse=False)
    s.tube([(-0.35, -0.06, 0.45), (-0.35, -0.06, 0.05)], 0.035, "W", lisse=False)
    return s


@icone("service_3d_plans_et_dessin_technique_equerre")
def _():
    s = Scene("face")
    s.plaque([(-0.95, -0.9), (0.95, -0.9), (-0.95, 1.0)], 0.22, c="D", biseau=0.06, trous=[[(-0.62, -0.58), (0.15, -0.58), (-0.62, 0.2)]])
    for k in range(5):
        s.boite((0.18, 0.04, 0.03), (-0.78, -0.12, -0.6 + k * 0.3), c="W", biseau=0)
    return s


@icone("service_3d_plans_et_dessin_technique_compas")
def _():
    s = Scene("face")
    s.cyl(0.18, 0.3, (0, 0, 1.0), c="M", biseau=0.05)
    s.boule(0.24, (0, 0, 0.72), c="D")
    s.baton((-0.08, 0, 0.6), (-0.6, 0, -0.95), 0.1, "D")
    s.baton((0.08, 0, 0.6), (0.6, 0, -0.95), 0.1, "D")
    s.cyl(0.05, 0.25, (-0.65, 0, -1.1), c="S", r2=0.0, biseau=0)
    s.tube([(-0.9, -0.1, -1.1), (0, -0.1, -1.35), (0.9, -0.1, -1.1)], 0.03, "M")
    return s


@icone("service_3d_plans_et_dessin_technique_maison_3d")
def _():
    s = Scene("profil")
    s.boite((1.5, 1.2, 0.95), (0, 0, -0.4), c="M", biseau=0.04)
    s.plaque([(-0.9, 0.0), (0.9, 0.0), (0, 0.8)], 1.35, (0, 0, 0.05), c="D", biseau=0.05)
    s.pave(0.35, 0.02, 0.55, (0, -0.61, -0.58), c="D", r=0.04)
    s.pave(0.3, 0.02, 0.3, (0.75, -0.2, -0.35), (0, 0, 90), c="W", r=0.04)
    return s


# ---------- Plomberie ----------
@icone("service_3d_plomberie_tuyau")
def _():
    s = Scene("profil")
    s.cyl(0.3, 1.3, (-0.45, 0, 0.35), (0, 90, 0), "D", 0.04)
    s.cyl(0.38, 0.22, (-1.1, 0, 0.35), (0, 90, 0), "M", 0.05)
    s.tore(0.45, 0.3, (0.2, 0, -0.1), (90, 0, 0), "D", arc=90)
    s.cyl(0.38, 0.22, (0.2, 0, 0.35), (0, 90, 0), "M", 0.05)
    s.cyl(0.3, 0.9, (0.65, 0, -0.55), c="D", biseau=0.04)
    s.cyl(0.38, 0.22, (0.65, 0, -0.1), c="M", biseau=0.05)
    s.boule(0.12, (0.65, 0, -1.22), (1, 1, 1.3), c="S")
    return s


@icone("service_3d_plomberie_cle_plate")
def _():
    s = Scene("face")
    s.baton((-0.62, 0, -0.62), (0.45, 0, 0.45), 0.17, "D")
    tete = cercle(0.5, 0.72, 0.72, n=40, a0=75, a1=375)
    s.plaque(tete, 0.24, c="D", biseau=0.07)
    o = s.sc.objects[-1]
    s.plaque(rect(0.32, 0.9, 0.04), 0.5, (0.98, 0, 0.98), (0, 45, 0), None)
    s.creuser(o, s.sc.objects[-1])
    s.plaque(cercle(0.4, -0.78, -0.78, n=48), 0.24, c="M", biseau=0.07, trous=[cercle(0.2, -0.78, -0.78, n=6)])
    return s


@icone("service_3d_plomberie_douche")
def _():
    s = Scene("face")
    s.tube([(-0.9, 0, -1.1), (-0.9, 0, 0.7), (-0.7, 0, 1.05), (-0.1, 0, 1.05), (0.25, 0, 0.75)], 0.09, "B")
    s.cyl(0.42, 0.22, (0.35, 0, 0.6), (0, -30, 0), "D", 0.08, r2=0.3)
    for k in range(5):
        x = 0.05 + k * 0.16
        s.baton((x, 0, 0.3), (x + 0.1, 0, -0.1 - (k % 2) * 0.15), 0.045, "M")
    s.boule(0.07, (0.5, 0, -0.5), (1, 1, 1.4), c="S")
    return s


@icone("service_3d_plomberie_toilettes")
def _():
    s = Scene("profil")
    s.pave(1.2, 0.9, 0.5, (0, 0.35, 0.7), c="B", r=0.14)
    s.boule(0.62, (0, -0.15, -0.1), (1.0, 1.15, 0.45), c="M")
    s.cyl(0.55, 0.12, (0, -0.15, 0.08), c="D", biseau=0.04)
    s.cyl(0.35, 0.65, (0, -0.05, -0.55), c="M", r2=0.45, biseau=0.06)
    s.pave(0.3, 0.1, 0.06, (0.3, 0.08, 1.0), c="W", r=0.03)
    return s


# ---------- Rédaction et correction ----------
@icone("service_3d_redaction_et_correction_stylo_plume")
def _():
    s = Scene("face")
    s.baton((-0.75, 0, -0.75), (0.2, 0, 0.2), 0.24, "D")
    s.cyl(0.26, 0.16, (0.22, 0, 0.22), (0, 45, 0), "S", 0.05)
    s.plaque([(-0.2, 0.0), (0.2, 0.0), (0.12, 0.45), (0.0, 0.75), (-0.12, 0.45)], 0.1, (0.35, 0, 0.35), (0, 45, 0), "B", 0.04)
    s.baton((0.38, -0.06, 0.38), (0.62, -0.06, 0.62), 0.025, "W")
    s.tube([(0.55, -0.1, 0.95), (0.85, -0.1, 0.8), (1.15, -0.1, 1.0)], 0.04, "M")
    return s


@icone("service_3d_redaction_et_correction_carnet")
def _():
    s = Scene("face")
    s.pave(1.5, 1.95, 0.25, c="D", r=0.14)
    s.pave(1.2, 1.75, 0.04, (0.1, -0.14, 0), c="W", r=0.08)
    for k in range(5):
        s.tore(0.1, 0.03, (-0.72, -0.05, 0.75 - k * 0.37), (0, 90, 0), "S")
    lignes(s, -0.25, 0.45, (0.45, 0.15, -0.15, -0.45), -0.17, "M", 0.07)
    return s


@icone("service_3d_redaction_et_correction_enveloppe")
def _():
    s = Scene("face")
    s.pave(2.2, 1.5, 0.22, c="B", r=0.14)
    s.plaque([(-1.02, 0.66), (1.02, 0.66), (0, -0.2)], 0.1, (0, -0.12, 0), c="D", biseau=0.04)
    s.plaque([(-1.02, -0.66), (-0.2, 0.0), (0.2, 0.0), (1.02, -0.66)], 0.06, (0, -0.12, 0), c="M", biseau=0.02)
    return s


@icone("service_3d_redaction_et_correction_micro")
def _():
    s = Scene("face")
    s.baton((0, 0, 0.05), (0, 0, 0.75), 0.38, "D")
    for k in range(3):
        s.baton((-0.39, -0.02, 0.35 + k * 0.2), (-0.2, -0.32, 0.35 + k * 0.2), 0.02, "S")
    s.tore(0.55, 0.07, (0, 0, 0.35), (-90, 0, 0), "B", arc=180)
    s.baton((0, 0, -0.2), (0, 0, -0.75), 0.07, "B")
    s.cyl(0.42, 0.1, (0, 0, -0.8), c="M", biseau=0.04)
    return s


# ---------- Réparation de téléphones ----------
def telephone(s, loc=(0, 0, 0), vitre="S"):
    x, y, z = loc
    s.pave(1.1, 2.0, 0.18, (x, y, z), c="D", r=0.2)
    s.pave(0.92, 1.72, 0.04, (x, y - 0.1, z), c=vitre, r=0.12)
    s.pave(0.24, 0.05, 0.02, (x, y - 0.12, z + 0.88), c="D", r=0.02)
    return y - 0.13


@icone("service_3d_reparation_telephones_telephone")
def _():
    s = Scene("face")
    y = telephone(s)
    s.pave(0.55, 0.55, 0.04, (0, y, 0.25), c="W", r=0.12)
    lignes(s, -0.3, 0.3, (-0.3, -0.52), y, "M", 0.07)
    return s


@icone("service_3d_reparation_telephones_ecran_fissure")
def _():
    s = Scene("face")
    y = telephone(s)
    for pts in (((-0.1, y, 0.35), (0.12, y, 0.05), (-0.05, y, -0.2), (0.2, y, -0.55)),
                ((0.12, y, 0.05), (0.38, y, 0.2)), ((-0.05, y, -0.2), (-0.35, y, -0.35))):
        s.tube(list(pts), 0.03, "W", lisse=False)
    return s


@icone("service_3d_reparation_telephones_batterie")
def _():
    s = Scene("face")
    s.pave(1.1, 1.9, 0.5, (0, 0, -0.1), c="D", r=0.2)
    s.pave(0.45, 0.2, 0.3, (0, 0, 0.92), c="B", r=0.06)
    s.pave(0.8, 0.75, 0.06, (0, -0.26, -0.5), c="M", r=0.08)
    s.plaque([(0.08, 0.55), (-0.25, 0.0), (0.0, 0.0), (-0.1, -0.45), (0.27, 0.12), (0.02, 0.12)], 0.12, (0, -0.3, 0.2), c="W", biseau=0.04)
    return s


@icone("service_3d_reparation_telephones_engrenage")
def _():
    s = Scene("face")
    pts = []
    for k in range(8):
        a0 = k * 45
        for a, r in ((a0 - 12, 0.78), (a0 - 8, 1.05), (a0 + 8, 1.05), (a0 + 12, 0.78), (a0 + 33, 0.78)):
            pts.append((r * math.cos(math.radians(a)), r * math.sin(math.radians(a))))
    s.plaque(pts, 0.35, c="D", biseau=0.08, trous=[cercle(0.34, n=48)])
    s.cyl(0.2, 0.2, (0, 0.1, 0), (90, 0, 0), "M", 0.04)
    return s


# ---------- Réseaux sociaux et publicité ----------
@icone("service_3d_reseaux_sociaux_porte_voix")
def _():
    s = Scene("profil")
    s.cyl(0.32, 1.35, (0.2, 0, 0.15), (0, 90, 0), "D", 0.08, r2=0.78)
    s.cyl(0.78, 0.12, (0.9, 0, 0.15), (0, 90, 0), "M", 0.05)
    s.pave(0.42, 0.75, 0.6, (-0.62, 0, 0.15), c="B", r=0.14)
    s.baton((-0.35, 0, -0.15), (-0.2, 0, -0.75), 0.11, "D")
    for k, a in enumerate((-25, 0, 25)):
        aa = math.radians(a)
        s.baton((1.15 + 0.1 * math.cos(aa), 0, 0.15 + 0.45 * math.sin(aa)), (1.45 * math.cos(aa) + 0.1, 0, 0.15 + 1.0 * math.sin(aa)), 0.055, "S")
    return s


@icone("service_3d_reseaux_sociaux_coeur")
def _():
    s = Scene("face")
    s.plaque(coeur(1.0), 0.5, c="D", biseau=0.2)
    return s


@icone("service_3d_reseaux_sociaux_pouce")
def _():
    s = Scene("face")
    s.pave(0.42, 1.2, 0.5, (-0.75, 0, -0.35), c="B", r=0.12)
    s.plaque([(-0.45, -0.95), (0.7, -0.95), (0.95, -0.7), (0.9, 0.25), (0.15, 0.25), (0.25, 0.85), (0.0, 1.0), (-0.25, 0.35), (-0.45, 0.1)], 0.55, c="D", biseau=0.2)
    return s


@icone("service_3d_reseaux_sociaux_cible")
def _():
    s = Scene("face")
    for k, (R, c) in enumerate(((1.05, "D"), (0.75, "W"), (0.48, "D"), (0.2, "M"))):
        s.cyl(R, 0.2 + 0.08 * k, (0, -0.04 * k, 0), (90, 0, 0), c, 0.04)
    s.baton((0.05, -0.3, 0.05), (0.9, -1.2, 0.9), 0.05, "B")
    s.plaque([(0, 0), (0.3, 0.1), (0.1, 0.3)], 0.06, (0.85, -1.15, 0.85), (0, 0, 45), "M", 0.02)
    return s


# ---------- Solaire et groupes électrogènes ----------
@icone("service_3d_solaire_et_groupes_panneau")
def _():
    s = Scene("face")
    s.boite((2.1, 0.12, 1.4), (0, 0, 0.3), (-25, 0, 0), "D", 0.04)
    for i in range(3):
        for j in range(4):
            s.boite((0.44, 0.04, 0.38), (-0.75 + j * 0.5, -0.02, 0.3), (-25, 0, 0), "B", 0.02)
            o = s.sc.objects[-1]
            o.location = (-0.75 + j * 0.5, -0.07 - 0.15 * (i - 1) * math.sin(math.radians(25)), 0.3 + (i - 1) * 0.42 * math.cos(math.radians(25)))
    s.baton((0, 0.15, 0.1), (0, 0.15, -1.0), 0.08, "M")
    s.cyl(0.5, 0.1, (0, 0.15, -1.05), c="M", biseau=0.04)
    return s


@icone("service_3d_solaire_et_groupes_soleil")
def _():
    s = Scene("face")
    s.boule(0.62, c="D")
    for k in range(8):
        a = math.radians(45 * k)
        s.baton((0.85 * math.cos(a), 0, 0.85 * math.sin(a)), (1.2 * math.cos(a), 0, 1.2 * math.sin(a)), 0.09, "M")
    return s


@icone("service_3d_solaire_et_groupes_batterie")
def _():
    s = Scene("face")
    s.pave(2.0, 1.3, 0.9, (0, 0, -0.1), c="D", r=0.16)
    for x, c in ((-0.6, "M"), (0.6, "S")):
        s.cyl(0.16, 0.22, (x, 0, 0.62), c=c, biseau=0.04)
    s.baton((-0.85, -0.47, 0.15), (-0.35, -0.47, 0.15), 0.06, "W")
    s.baton((0.35, -0.47, 0.15), (0.85, -0.47, 0.15), 0.06, "W")
    s.baton((0.6, -0.47, -0.1), (0.6, -0.47, 0.4), 0.06, "W")
    return s


@icone("service_3d_solaire_et_groupes_groupe")
def _():
    s = Scene("profil")
    s.pave(2.0, 1.1, 1.1, (0, 0, 0), c="D", r=0.14)
    s.tube([(-1.0, -0.6, 0.6), (-1.0, -0.6, -0.6), (1.0, -0.6, -0.6), (1.0, -0.6, 0.6), (-1.0, -0.6, 0.6)], 0.06, "M", lisse=False)
    s.pave(0.9, 0.6, 0.05, (-0.25, -0.56, 0.05), c="B", r=0.06)
    for k in range(4):
        s.boite((0.6, 0.03, 0.05), (-0.25, -0.6, 0.25 - k * 0.14), c="S", biseau=0)
    s.cyl(0.14, 0.06, (0.6, -0.57, 0.15), (90, 0, 0), "W", 0.02)
    s.pave(0.45, 0.3, 0.05, (0.62, -0.56, -0.25), c="M", r=0.04)
    return s


# ---------- Soudure et ferronnerie ----------
@icone("service_3d_soudure_et_ferronnerie_masque")
def _():
    s = Scene("face")
    s.boule(1.0, (0, 0, 0), (0.85, 0.55, 1.05), c="D")
    s.pave(0.85, 0.42, 0.2, (0, -0.52, 0.15), c="B", r=0.08)
    s.pave(0.7, 0.28, 0.06, (0, -0.63, 0.15), c="S", r=0.05)
    s.tore(0.95, 0.06, (0, 0.2, 0.1), (0, 90, 0), "M", arc=180)
    return s


@icone("service_3d_soudure_et_ferronnerie_chalumeau")
def _():
    s = Scene("profil")
    s.baton((-1.0, 0, -0.8), (0.3, 0, 0.1), 0.15, "D")
    s.cyl(0.08, 0.6, (0.5, 0, 0.3), (0, 55, 0), "S", 0.02)
    s.plaque(goutte(1.0), 0.3, (1.0, 0, 0.85), (0, 0, 0), "M", 0.1)
    s.plaque(goutte(0.55), 0.32, (1.0, -0.02, 0.75), (0, 0, 0), "W", 0.08)
    s.cyl(0.13, 0.1, (-0.5, 0, -0.35), (0, 55, 0), "B", 0.03)
    return s


@icone("service_3d_soudure_et_ferronnerie_grille")
def _():
    s = Scene("face")
    for x in (-0.9, -0.3, 0.3, 0.9):
        s.baton((x, 0, -1.0), (x, 0, 0.85), 0.07, "D")
        s.plaque([(x - 0.13, 0.82), (x + 0.13, 0.82), (x, 1.15)], 0.14, c="B", biseau=0.03)
    for z in (-0.7, 0.45):
        s.baton((-1.05, -0.05, z), (1.05, -0.05, z), 0.07, "D")
    for x in (-0.6, 0.0, 0.6):
        s.tore(0.17, 0.035, (x, -0.05, -0.12), (90, 0, 0), "M")
    return s


@icone("service_3d_soudure_et_ferronnerie_portail")
def _():
    s = Scene("face")
    for x in (-1.2, 1.2):
        s.pave(0.28, 2.0, 0.3, (x, 0, -0.05), c="D", r=0.06)
        s.boule(0.18, (x, 0, 1.05), c="B")
    for sx in (-1, 1):
        s.tube([(sx * 1.05, -0.02, 0.55), (sx * 0.5, -0.02, 0.75), (0, -0.02, 0.6)], 0.05, "D")
        for x in (0.25, 0.55, 0.85):
            s.baton((sx * x, -0.02, -0.95), (sx * x, -0.02, 0.6 + 0.1 * (1 - x)), 0.045, "D")
    s.baton((-1.05, -0.03, -0.85), (1.05, -0.03, -0.85), 0.05, "M")
    return s


# ---------- Traduction ----------
@icone("service_3d_traduction_globe")
def _():
    s = Scene("face")
    s.boule(1.0, c="D")
    s.tore(1.0, 0.05, (0, 0, 0), (90, 0, 0), "S")
    s.tore(1.0, 0.05, (0, 0, 0), (0, 0, 0), "S")
    for z in (0.5, -0.5):
        s.tore(math.sqrt(1 - z * z), 0.045, (0, 0, z), (0, 0, 0), "S")
    s.tore(1.0, 0.05, (0, 0, 0), (90, 0, 90), "S")
    return s


@icone("service_3d_traduction_bulles")
def _():
    s = Scene("face")
    s.plaque(rect(1.5, 1.0, 0.35, -0.35, 0.45) + [], 0.3, c="D", biseau=0.1)
    s.plaque([(-0.75, 0.05), (-0.45, 0.05), (-0.85, -0.3)], 0.3, c="D", biseau=0.06)
    s.plaque(rect(1.4, 0.95, 0.35, 0.45, -0.35), 0.3, (0, -0.25, 0), c="M", biseau=0.1)
    s.plaque([(0.75, -0.75), (1.05, -0.75), (1.1, -1.05)], 0.3, (0, -0.25, 0), c="M", biseau=0.06)
    lignes(s, -0.7, 0.0, (0.55, 0.3), -0.17, "W", 0.08)
    lignes(s, 0.15, 0.75, (-0.25, -0.48), -0.42, "W", 0.08)
    return s


@icone("service_3d_traduction_dictionnaire")
def _():
    s = Scene("face")
    s.pave(1.5, 1.95, 0.42, c="D", r=0.14)
    s.pave(1.35, 1.8, 0.44, (0.08, 0.02, 0), c="W", r=0.08)
    s.pave(1.5, 1.95, 0.08, (0, -0.24, 0), c="D", r=0.08)
    s.pave(0.75, 0.32, 0.04, (0.05, -0.3, 0.45), c="M", r=0.06)
    s.pave(0.15, 0.6, 0.04, (0.5, -0.3, -0.65), c="B", r=0.03)
    return s


@icone("service_3d_traduction_appel_video")
def _():
    s = Scene("face")
    y = telephone(s)
    s.boule(0.22, (0, y + 0.02, 0.3), (1, 0.3, 1), c="D")
    s.boule(0.38, (0, y + 0.02, -0.25), (1, 0.3, 0.7), c="D")
    s.pave(0.35, 0.45, 0.04, (0.18, y - 0.01, -0.55), c="W", r=0.06)
    return s


# ---------- TV, antennes et caméras ----------
@icone("service_3d_tv_antennes_cameras_tv")
def _():
    s = Scene("face")
    ecran(s, 2.3, 1.45, 0.16, (0, 0, 0.2), "D", "S")
    s.pave(0.2, 0.3, 0.12, (0, 0.05, -0.65), c="B", r=0.04)
    s.pave(1.1, 0.1, 0.4, (0, 0.05, -0.82), c="B", r=0.05)
    s.plaque([(-0.25, 0.3), (0.35, 0.0), (-0.25, -0.3)], 0.1, (0, -0.15, 0.2), c="W", biseau=0.04)
    return s


@icone("service_3d_tv_antennes_cameras_parabole")
def _():
    s = Scene("profil")
    s.boule(1.0, (0, 0, 0.3), (0.35, 1, 1), (0, 0, 0), "D")
    s.boule(0.86, (-0.1, 0, 0.3), (0.28, 0.9, 0.9), c="S")
    s.baton((-0.2, 0, 0.3), (-0.95, 0, 0.3), 0.045, "B")
    s.boule(0.12, (-1.0, 0, 0.3), c="M")
    s.baton((0.25, 0, 0.0), (0.25, 0, -1.0), 0.09, "B")
    s.cyl(0.45, 0.1, (0.25, 0, -1.05), c="B", biseau=0.04)
    return s


@icone("service_3d_tv_antennes_cameras_camera")
def _():
    s = Scene("profil")
    s.pave(1.6, 0.7, 0.7, (0.1, 0, 0.35), (0, -12, 0), c="B", r=0.3)
    s.cyl(0.26, 0.1, (-0.7, 0, 0.52), (0, 78, 0), "D", 0.04)
    s.cyl(0.14, 0.12, (-0.73, 0, 0.52), (0, 78, 0), "S", 0.02)
    s.baton((0.5, 0, 0.0), (0.6, 0, -0.75), 0.09, "B")
    s.pave(0.6, 0.6, 0.12, (0.6, 0.1, -0.85), (0, 90, 0), c="D", r=0.06)
    return s


@icone("service_3d_tv_antennes_cameras_interphone")
def _():
    s = Scene("face")
    s.pave(1.2, 2.0, 0.3, c="D", r=0.18)
    s.pave(0.8, 0.6, 0.04, (0, -0.16, 0.5), c="S", r=0.06)
    for k in range(3):
        s.baton((-0.3, -0.16, -0.05 - k * 0.15), (0.3, -0.16, -0.05 - k * 0.15), 0.035, "B")
    s.cyl(0.18, 0.1, (0, -0.16, -0.65), (90, 0, 0), "M", 0.03)
    return s


# ---------- Vitrerie et aluminium ----------
@icone("service_3d_vitrerie_et_aluminium_fenetre")
def _():
    s = Scene("face")
    s.pave(1.8, 2.0, 0.2, c="D", r=0.1)
    for x in (-0.42, 0.42):
        for z in (0.45, -0.45):
            s.pave(0.7, 0.8, 0.04, (x, -0.1, z), c="S", r=0.04)
            s.baton((x - 0.2, -0.13, z - 0.1), (x + 0.05, -0.13, z + 0.2), 0.025, "W")
    s.pave(2.0, 0.14, 0.35, (0, -0.1, -1.05), c="B", r=0.05)
    return s


@icone("service_3d_vitrerie_et_aluminium_vitre")
def _():
    s = Scene("face")
    s.pave(1.7, 1.9, 0.12, (0, 0, 0), (0, 0, 12), c="S", r=0.08)
    s.pave(1.7, 1.9, 0.02, (0, -0.07, 0), (0, 0, 12), c="D", r=0.08)
    for x in (-0.3, 0.1):
        s.baton((x - 0.2, -0.13, -0.3), (x + 0.2, -0.13, 0.3), 0.04, "W")
    s.plaque([(0.4, -0.9), (1.3, -0.9), (1.3, -0.55), (0.4, -0.55)], 0.3, (0, -0.2, 0), c="B", biseau=0.08)
    return s


@icone("service_3d_vitrerie_et_aluminium_miroir")
def _():
    s = Scene("face")
    pts = [(0.8 * math.cos(math.radians(a)), 1.05 * math.sin(math.radians(a))) for a in range(0, 360, 6)]
    s.plaque(pts, 0.2, c="D", biseau=0.08)
    s.plaque([(0.66 * x / 0.8, 0.9 * y / 1.05) for x, y in pts], 0.04, (0, -0.11, 0), c="S", biseau=0.01)
    s.baton((-0.3, -0.14, -0.1), (0.1, -0.14, 0.45), 0.04, "W")
    s.baton((-0.1, -0.14, -0.35), (0.2, -0.14, 0.05), 0.03, "W")
    return s


@icone("service_3d_vitrerie_et_aluminium_porte_coulissante")
def _():
    s = Scene("face")
    s.pave(2.2, 2.0, 0.2, c="D", r=0.08)
    s.pave(1.0, 1.8, 0.05, (-0.5, -0.1, 0), c="S", r=0.03)
    s.pave(1.0, 1.8, 0.05, (0.45, -0.18, 0), c="S", r=0.03)
    s.pave(0.1, 1.8, 0.08, (-0.02, -0.2, 0), c="B", r=0.02)
    s.baton((0.1, -0.24, -0.15), (0.1, -0.24, 0.15), 0.04, "W")
    s.tube([(-0.2, -0.25, 1.15), (0.5, -0.25, 1.15)], 0.05, "M")
    s.plaque([(0.5, 1.02), (0.75, 1.15), (0.5, 1.28)], 0.1, (0, -0.25, 0), c="M", biseau=0.03)
    return s
