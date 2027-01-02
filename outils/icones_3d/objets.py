"""Objets 3D réutilisés par les icônes des spécialités (un objet par
spécialité, décision de Ben du 2 janvier 2027). Chaque objet s'appelle
<service>_<objet> ; seul l'objet nommé dans specialites.py est rendu."""
import math

from catalogue import outil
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
@outil("assistance_virtuelle_casque")
def _():
    s = Scene("face")
    s.tore(1.0, 0.12, (0, 0, 0.05), (90, 0, 0), "D", arc=180)
    for sx in (-1, 1):
        s.cyl(0.42, 0.36, (sx * 1.02, 0, -0.1), (0, 90, 0), "D", 0.1)
        s.cyl(0.34, 0.14, (sx * 0.8, 0, -0.1), (0, 90, 0), "M", 0.05)
    s.tube([(-1.08, -0.2, -0.45), (-0.95, -0.55, -0.85), (-0.45, -0.75, -0.95)], 0.05, "M")
    s.boule(0.13, (-0.36, -0.77, -0.95), c="S")
    return s


@outil("assistance_virtuelle_agenda")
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


@outil("assistance_virtuelle_clavier")
def _():
    s = Scene("dessus")
    s.pave(2.2, 0.2, 1.2, (0, 0, 0), c="D", r=0.08)
    for i in range(3):
        for j in range(6):
            s.pave(0.26, 0.1, 0.24, (-0.85 + j * 0.34, -0.3 + i * 0.32 - 0.0, 0.13), c="W", r=0.05)
    s.pave(1.2, 0.1, 0.24, (0, -0.55, 0.13), c="M", r=0.05)
    return s


# ---------- Autre service ----------
@outil("autre_grille")
def _():
    s = Scene("face")
    for i, (x, z) in enumerate(((-0.55, 0.55), (0.55, 0.55), (-0.55, -0.55), (0.55, -0.55))):
        s.pave(0.9, 0.9, 0.3, (x, 0, z), c="M" if i == 1 else "D", r=0.22)
    return s


# ---------- Bureautique ----------
@outil("bureautique_document")
def _():
    s = Scene("face")
    y = page(s, c="D")
    lignes(s, -0.35, 0.35, (0.35, 0.08, -0.19), y - 0.02, "W", 0.1)
    lignes(s, -0.35, 0.1, (-0.46,), y - 0.02, "M", 0.1)
    return s


@outil("bureautique_presentation")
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


@outil("bureautique_tableur")
def _():
    s = Scene("face")
    s.pave(1.9, 1.6, 0.2, (0, 0, 0), c="D", r=0.16)
    s.pave(1.9, 0.38, 0.22, (0, 0, 0.61), c="B", r=0.16)
    for i in range(3):
        for j in range(3):
            s.pave(0.5, 0.26, 0.05, (-0.58 + j * 0.58, -0.11, 0.2 - i * 0.36), c="M" if j == 0 else "W", r=0.04)
    return s


# ---------- Climatisation ----------
@outil("climatisation_flocon")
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


# ---------- Coiffure ----------
@outil("coiffure_ciseaux")
def _():
    s = Scene("face")
    for sgn in (-1, 1):
        s.plaque([(-0.09, 0.0), (0.09, 0.0), (0.16, 0.5), (0.02, 1.35), (-0.12, 0.5)], 0.1,
                 (sgn * 0.02, -0.06 * sgn, 0.02), (0, sgn * 16, 0), "S" if sgn > 0 else "M", 0.035)
        s.tore(0.3, 0.1, (sgn * 0.45, -0.06 * sgn, -0.62), (90, 0, 0), "D")
        s.baton((sgn * 0.03, -0.06 * sgn, 0.0), (sgn * 0.3, -0.06 * sgn, -0.38), 0.1, "D")
    s.cyl(0.09, 0.3, (0, 0, 0.02), (90, 0, 0), "W", 0.03)
    return s


# ---------- Comptabilité ----------
@outil("comptabilite_calculatrice")
def _():
    s = Scene("face")
    s.pave(1.45, 2.0, 0.3, c="D", r=0.2)
    s.pave(1.05, 0.42, 0.06, (0, -0.16, 0.62), c="S", r=0.06)
    for i in range(3):
        for j in range(3):
            c = "M" if (j == 2 and i < 2) else "W"
            s.pave(0.26, 0.24, 0.08, (-0.37 + j * 0.37, -0.17, 0.08 - i * 0.36), c=c, r=0.07)
    return s


@outil("comptabilite_graphique")
def _():
    s = Scene("face")
    for k, hh in enumerate((0.7, 1.15, 0.95, 1.6)):
        s.pave(0.36, hh, 0.36, (-0.72 + k * 0.48, 0, -0.9 + hh / 2), c="D" if k == 3 else "M", r=0.08)
    s.tube([(-0.9, -0.3, -0.2), (-0.35, -0.3, 0.35), (0.15, -0.3, 0.1), (0.75, -0.3, 0.85)], 0.06, "B", lisse=False)
    s.plaque([(0.6, 0.95), (0.95, 1.05), (0.88, 0.7)], 0.1, (0, -0.3, 0), c="B", biseau=0.03)
    return s


# ---------- Cours en ligne ----------
@outil("cours_en_ligne_toque")
def _():
    s = Scene("face")
    s.plaque([(0, 0.55), (1.3, 0.1), (0, -0.35), (-1.3, 0.1)], 0.16, (0, 0, 0.25), (-60, 0, 0), "D", 0.06)
    s.cyl(0.62, 0.55, (0, 0.05, -0.15), c="D", r2=0.55, biseau=0.06)
    s.tube([(0.0, -0.05, 0.32), (0.85, -0.2, 0.25), (0.95, -0.25, -0.35)], 0.04, "M")
    s.boule(0.12, (0.96, -0.26, -0.45), c="M")
    return s


@outil("cours_en_ligne_livre")
def _():
    s = Scene("face")
    for sx in (-1, 1):
        s.plaque([(0, -0.75), (sx * 1.05, -0.65), (sx * 1.05, 0.75), (0, 0.65)], 0.12, (0, 0.0, 0), (0, sx * -12, 0), "W", 0.035)
        s.plaque([(0, -0.85), (sx * 1.15, -0.75), (sx * 1.15, 0.65), (0, 0.55)], 0.1, (0, 0.12, 0), (0, sx * -12, 0), "D", 0.035)
        for k in range(3):
            z = 0.35 - k * 0.3
            s.baton((sx * 0.22, -0.1, z), (sx * 0.8, -0.2, z + 0.03), 0.04, "M")
    return s


# ---------- Création web ----------
def fenetre_nav(s, w=2.1, h=1.6):
    s.pave(w, h, 0.18, (0, 0, 0), c="B", r=0.16)
    s.pave(w, 0.34, 0.2, (0, 0, h / 2 - 0.17), c="D", r=0.16)
    for k in range(3):
        s.boule(0.055, (-w / 2 + 0.2 + k * 0.17, -0.1, h / 2 - 0.17), c="W" if k else "M")
    return -0.1


@outil("creation_web_navigateur")
def _():
    s = Scene("face")
    y = fenetre_nav(s)
    s.pave(0.75, 0.7, 0.06, (-0.42, y, -0.18), c="S", r=0.06)
    lignes(s, 0.15, 0.75, (0.05, -0.18, -0.41), y, "W", 0.09)
    return s


@outil("creation_web_formulaire")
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
@outil("cuisine_a_domicile_marmite")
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


# ---------- Déménagement ----------
def camion(s, c_caisse="D", remorque=False):
    s.pave(1.5, 1.15, 1.0, (-0.45, 0, 0.2), c=c_caisse, r=0.12)
    s.plaque([(0.3, -0.38), (1.1, -0.38), (1.1, 0.15), (0.85, 0.55), (0.3, 0.55)], 0.95, (0, 0, 0), c="B", biseau=0.12)
    s.pave(0.35, 0.3, 0.02, (0.72, -0.48, 0.28), c="S", r=0.05)
    for x in (-0.75, 0.75):
        s.cyl(0.26, 0.24, (x, -0.38, -0.45), (90, 0, 0), "D" if c_caisse != "D" else "B", 0.06)
        s.cyl(0.11, 0.26, (x, -0.38, -0.45), (90, 0, 0), "W", 0.03)


@outil("demenagement_carton")
def _():
    s = Scene("dessus")
    s.boite((1.8, 1.4, 1.2), (0, 0, 0), c="B", biseau=0.05)
    s.boite((0.36, 1.42, 0.06), (0, 0, 0.6), c="M", biseau=0.02)
    s.boite((0.36, 0.06, 0.5), (0, -0.7, 0.36), c="M", biseau=0.02)
    s.boite((1.82, 0.04, 0.05), (0, -0.0, 0.6), c="D", biseau=0.01)
    s.pave(0.5, 0.24, 0.03, (-0.5, -0.71, -0.2), c="W", r=0.05)
    return s


# ---------- Désinsectisation ----------
@outil("desinsectisation_bouclier")
def _():
    s = Scene("face")
    pts = [(0, 1.2), (0.95, 0.85), (0.9, 0.0)] + [(0.9 * math.cos(math.radians(a)), -0.1 + 1.15 * math.sin(math.radians(a))) for a in range(-10, -90, -8)] + [(0, -1.25)]
    pts = pts + [(-x, y) for x, y in reversed(pts[1:-1])]
    s.plaque(pts, 0.35, c="D", biseau=0.12)
    s.tube([(-0.4, -0.22, 0.0), (-0.08, -0.22, -0.32), (0.45, -0.22, 0.38)], 0.1, "W", lisse=False)
    return s


@outil("desinsectisation_cafard")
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


@outil("desinsectisation_souris")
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
@outil("electricite_eclair")
def _():
    s = Scene("face")
    s.plaque([(0.25, 1.2), (-0.55, -0.1), (-0.05, -0.1), (-0.35, -1.2), (0.6, 0.25), (0.08, 0.25), (0.45, 1.2)], 0.4, c="D", biseau=0.13)
    return s


@outil("electricite_prise")
def _():
    s = Scene("face")
    s.pave(1.9, 1.9, 0.26, c="B", r=0.35)
    s.cyl(0.66, 0.2, (0, -0.12, 0), (90, 0, 0), "W", 0.06)
    for x in (-0.25, 0.25):
        s.cyl(0.09, 0.2, (x, -0.2, 0), (90, 0, 0), "D", 0.03)
    return s


@outil("electricite_ampoule")
def _():
    s = Scene("face")
    s.boule(0.72, (0, 0, 0.35), c="M")
    s.cyl(0.34, 0.5, (0, 0, -0.35), c="M", r2=0.42, biseau=0.03)
    for k in range(3):
        s.cyl(0.34, 0.12, (0, 0, -0.66 - k * 0.14), c="D", biseau=0.05)
    s.boule(0.12, (0, 0, -1.08), c="D")
    s.tube([(-0.2, -0.3, 0.1), (-0.1, -0.5, 0.55), (0.1, -0.5, 0.55), (0.2, -0.3, 0.1)], 0.04, "W")
    return s


# ---------- Électroménager ----------
@outil("electromenager_refrigerateur")
def _():
    s = Scene("face")
    s.pave(1.3, 2.2, 1.0, c="B", r=0.16)
    s.pave(1.24, 0.03, 0.05, (0, -0.52, 0.3), c="D", r=0.01)
    s.baton((-0.45, -0.58, 0.55), (-0.45, -0.58, 0.85), 0.06, "W")
    s.baton((-0.45, -0.58, -0.05), (-0.45, -0.58, -0.55), 0.06, "W")
    return s


# ---------- Esthétique et ongles ----------
@outil("esthetique_et_ongles_etincelles")
def _():
    s = Scene("face")
    s.plaque(etoile(1.05, 0.28, 4, 90, -0.2, -0.15), 0.35, c="D", biseau=0.1)
    s.plaque(etoile(0.5, 0.14, 4, 90, 0.75, 0.75), 0.28, c="M", biseau=0.07)
    s.plaque(etoile(0.32, 0.09, 4, 90, 0.85, -0.75), 0.22, c="S", biseau=0.05)
    return s


@outil("esthetique_et_ongles_rouge_a_levres")
def _():
    s = Scene("face")
    s.cyl(0.38, 0.8, (0, 0, -0.75), c="D", biseau=0.06)
    s.cyl(0.42, 0.12, (0, 0, -0.32), c="S", biseau=0.04)
    s.cyl(0.3, 0.55, (0, 0, 0.0), c="B", biseau=0.04)
    s.cyl(0.26, 0.7, (0, 0, 0.62), c="M", r2=0.08, biseau=0.06, n=64)
    return s


# ---------- Graphisme ----------
@outil("graphisme_plume")
def _():
    s = Scene("face")
    s.plaque([(0, 1.1), (0.55, 0.2), (0.32, -0.55), (0, -0.85), (-0.32, -0.55), (-0.55, 0.2)], 0.3, c="D", biseau=0.1)
    s.baton((0, -0.2, -0.2), (0, -0.2, 0.75), 0.04, "W")
    s.cyl(0.13, 0.24, (0, -0.22, -0.2), (90, 0, 0), "W", 0.04)
    s.pave(0.75, 0.35, 0.35, (0, 0, -1.05), c="M", r=0.12)
    return s


@outil("graphisme_pinceau")
def _():
    s = Scene("profil")
    s.baton((0.95, 0, 1.0), (-0.05, 0, 0.0), 0.12, "D")
    s.cyl(0.17, 0.35, (-0.2, 0, -0.15), (0, -45, 0), "S", 0.04)
    s.boule(0.32, (-0.55, 0, -0.5), (0.75, 0.75, 1.5), (0, -45, 0), "M")
    s.boule(0.12, (-0.9, -0.2, -1.0), (1, 0.5, 0.7), c="B")
    return s


# ---------- Informatique ----------
@outil("informatique_ordinateur_portable")
def _():
    s = Scene("face")
    ecran(s, 2.0, 1.3, 0.1, (0, 0.35, 0.45), "D", "S")
    s.plaque([(-1.3, 0), (1.3, 0), (1.15, 0.9), (-1.15, 0.9)], 0.1, (0, -0.15, -0.35), (-80, 0, 0), "B", 0.04)
    s.pave(0.6, 0.02, 0.22, (0, -0.35, -0.32), c="M", r=0.02)
    return s


@outil("informatique_ecran")
def _():
    s = Scene("face")
    ecran(s, 2.2, 1.4, 0.14, (0, 0, 0.35))
    s.pave(0.3, 0.45, 0.14, (0, 0.05, -0.55), c="D", r=0.05)
    s.pave(1.0, 0.12, 0.45, (0, 0.05, -0.8), c="B", r=0.05)
    return s


@outil("informatique_imprimante")
def _():
    s = Scene("face")
    s.pave(1.3, 0.7, 0.2, (0, 0.2, 0.75), c="W", r=0.05)
    s.pave(2.1, 0.9, 1.1, (0, 0, 0.0), c="D", r=0.2)
    s.pave(1.4, 0.1, 0.05, (0, -0.56, -0.05), c="S", r=0.03)
    s.plaque([(-0.6, -0.15), (0.6, -0.15), (0.6, -1.05), (-0.6, -1.05)], 0.08, (0, -0.6, 0.0), (-10, 0, 0), "W", 0.02)
    lignes(s, -0.35, 0.35, (-0.5, -0.75), -0.72, "M", 0.06)
    s.boule(0.07, (0.78, -0.56, 0.22), c="M")
    return s


@outil("informatique_wifi")
def _():
    s = Scene("face")
    for k, (R, c) in enumerate(((1.25, "D"), (0.85, "B"), (0.45, "M"))):
        s.plaque(anneau_arc(R, R - 0.24, 45, 135, cy=-0.75), 0.3, c=c, biseau=0.1)
    s.boule(0.17, (0, 0, -0.75), c="D")
    return s


# ---------- Jardinage ----------
@outil("jardinage_pot_fleurs")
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


@outil("jardinage_pelle")
def _():
    s = Scene("profil")
    s.baton((0.0, 0, -0.1), (0.0, 0, 1.0), 0.09, "B")
    s.plaque([(-0.45, 1.05), (0.45, 1.05), (0.3, 1.35), (-0.3, 1.35)], 0.15, c="B", biseau=0.05)
    s.plaque([(-0.5, -0.1), (0.5, -0.1), (0.45, -0.9), (0, -1.3), (-0.45, -0.9)], 0.14, c="D", biseau=0.05)
    return s


@outil("jardinage_secateur")
def _():
    s = Scene("face")
    for sgn in (-1, 1):
        s.plaque([(-0.1, 0.0), (0.12, 0.0), (0.2, 0.55), (0.0, 1.15), (-0.18, 0.5)], 0.12,
                 (0, -0.06 * sgn, 0.05), (0, sgn * 14, 0), "S" if sgn > 0 else "M", 0.04)
        s.tube([(0, -0.06 * sgn, 0), (sgn * 0.35, -0.06 * sgn, -0.6), (sgn * 0.5, -0.06 * sgn, -1.2)], 0.14, "D")
    s.cyl(0.11, 0.35, (0, 0, 0.02), (90, 0, 0), "W", 0.03)
    return s


# ---------- Mécanique auto et moto ----------
@outil("mecanique_auto_moto_voiture")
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


@outil("mecanique_auto_moto_cle")
def _():
    s = Scene("face")
    s.baton((-0.7, 0, -0.7), (0.55, 0, 0.55), 0.17, "D")
    s.plaque(cercle(0.45, 0.75, 0.75, n=48), 0.24, c="D", biseau=0.08, trous=[rect(0.36, 0.5, 0.05, 0.9, 0.9)])
    s.plaque(cercle(0.38, -0.82, -0.82, n=48), 0.24, c="M", biseau=0.08, trous=[cercle(0.18, -0.82, -0.82, n=6, a0=30, a1=390)])
    return s


@outil("mecanique_auto_moto_bidon")
def _():
    s = Scene("face")
    s.plaque([(-0.75, -1.0), (0.75, -1.0), (0.75, 0.6), (0.35, 1.0), (-0.75, 1.0)], 0.7, c="D", biseau=0.15, trous=[rect(0.6, 0.32, 0.12, -0.2, 0.62)])
    s.cyl(0.2, 0.25, (0.55, 0, 1.0), (0, 40, 0), "M", 0.05)
    s.plaque(goutte(0.55), 0.1, (0, -0.38, -0.2), c="S", biseau=0.04)
    return s


# ---------- Montage et petites réparations ----------
@outil("montage_et_petites_reparations_marteau")
def _():
    s = Scene("profil")
    s.baton((0.0, 0, -1.2), (0.0, 0, 0.5), 0.14, "B")
    s.pave(1.5, 0.55, 0.55, (0.1, 0, 0.75), c="D", r=0.12)
    s.cyl(0.28, 0.3, (0.9, 0, 0.75), (0, 90, 0), "D", 0.06)
    s.cyl(0.16, 0.3, (0.0, 0, -1.2), c="D", biseau=0.06)
    return s


# ---------- Montage vidéo et sous-titrage ----------
@outil("montage_et_sous_titrage_clap")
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


@outil("montage_et_sous_titrage_camera")
def _():
    s = Scene("profil")
    s.pave(1.5, 1.0, 0.8, (-0.2, 0, 0), c="D", r=0.2)
    s.plaque([(0.55, -0.2), (1.2, -0.55), (1.2, 0.55), (0.55, 0.2)], 0.6, c="B", biseau=0.1)
    for x in (-0.55, 0.15):
        s.cyl(0.36, 0.25, (x, 0, 0.82), (90, 0, 0), "M", 0.06)
        s.cyl(0.14, 0.27, (x, 0, 0.82), (90, 0, 0), "D", 0.03)
    return s


@outil("montage_et_sous_titrage_sous_titres")
def _():
    s = Scene("face")
    s.pave(2.2, 1.5, 0.2, c="D", r=0.2)
    s.pave(1.9, 1.2, 0.04, (0, -0.11, 0), c="B", r=0.08)
    s.plaque([(-0.2, 0.5), (0.35, 0.22), (-0.2, -0.06)], 0.1, (0, -0.15, 0), c="W", biseau=0.04)
    lignes(s, -0.65, 0.65, (-0.3,), -0.15, "W", 0.1)
    lignes(s, -0.4, 0.4, (-0.5,), -0.15, "M", 0.1)
    return s


# ---------- Nettoyage ----------
@outil("nettoyage_vaporisateur")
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


@outil("nettoyage_balai")
def _():
    s = Scene("face")
    s.baton((0.55, 0, 1.3), (0.0, 0, -0.1), 0.11, "B")
    s.pave(0.9, 0.3, 0.45, (-0.08, 0, -0.18), (0, -20, 0), c="D", r=0.12)
    s.plaque([(-0.5, -0.2), (0.35, 0.05), (0.55, -0.15), (0.25, -1.15), (-0.95, -1.05)], 0.4, (0, 0, 0), c="M", biseau=0.1)
    return s


@outil("nettoyage_machine_laver")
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
@outil("peinture_rouleau")
def _():
    s = Scene((0.45, -1.0, 0.4))
    s.cyl(0.42, 1.7, (0, 0, 0.9), (0, 90, 0), "D", 0.08)
    for x in (-0.86, 0.86):
        s.cyl(0.2, 0.06, (x, 0, 0.9), (0, 90, 0), "L", 0.02)
    s.tube([(0.88, 0, 0.9), (1.08, 0, 0.9), (1.1, 0, 0.35), (0.2, 0, 0.2), (0.05, 0, -0.35)], 0.06, "M")
    s.cyl(0.17, 0.9, (0.02, 0, -0.8), c="D", biseau=0.1)
    s.boule(0.07, (0.02, 0, -1.2), c="L")
    return s


@outil("peinture_pinceau_large")
def _():
    s = Scene("face")
    s.baton((0, 0, 0.35), (0, 0, 1.2), 0.15, "B")
    s.pave(1.0, 0.35, 0.3, (0, 0, 0.2), c="S", r=0.08)
    s.plaque([(-0.5, 0.05), (0.5, 0.05), (0.5, -0.9), (0.2, -1.1), (-0.15, -0.95), (-0.5, -1.05)], 0.3, c="D", biseau=0.08)
    return s


# ---------- Plans et dessin technique ----------
@outil("plans_et_dessin_technique_plan")
def _():
    s = Scene("face")
    s.plaque([(-1.1, -0.8), (0.9, -0.8), (0.9, 0.8), (-1.1, 0.8)], 0.08, c="B", biseau=0.02)
    s.cyl(0.18, 1.75, (1.0, 0, 0), c="D", biseau=0.05)
    s.tube([(-0.75, -0.06, -0.45), (-0.75, -0.06, 0.45), (0.0, -0.06, 0.45), (0.0, -0.06, -0.05), (0.55, -0.06, -0.05), (0.55, -0.06, -0.45), (-0.75, -0.06, -0.45)], 0.035, "W", lisse=False)
    s.tube([(-0.35, -0.06, 0.45), (-0.35, -0.06, 0.05)], 0.035, "W", lisse=False)
    return s


@outil("plans_et_dessin_technique_compas")
def _():
    s = Scene("face")
    s.cyl(0.18, 0.3, (0, 0, 1.0), c="M", biseau=0.05)
    s.boule(0.24, (0, 0, 0.72), c="D")
    s.baton((-0.08, 0, 0.6), (-0.6, 0, -0.95), 0.1, "D")
    s.baton((0.08, 0, 0.6), (0.6, 0, -0.95), 0.1, "D")
    s.cyl(0.05, 0.25, (-0.65, 0, -1.1), c="S", r2=0.0, biseau=0)
    s.tube([(-0.9, -0.1, -1.1), (0, -0.1, -1.35), (0.9, -0.1, -1.1)], 0.03, "M")
    return s


@outil("plans_et_dessin_technique_maison_3d")
def _():
    s = Scene("profil")
    s.boite((1.5, 1.2, 0.95), (0, 0, -0.4), c="M", biseau=0.04)
    s.plaque([(-0.9, 0.0), (0.9, 0.0), (0, 0.8)], 1.35, (0, 0, 0.05), c="D", biseau=0.05)
    s.pave(0.35, 0.02, 0.55, (0, -0.61, -0.58), c="D", r=0.04)
    s.pave(0.3, 0.02, 0.3, (0.75, -0.2, -0.35), (0, 0, 90), c="W", r=0.04)
    return s


# ---------- Plomberie ----------
@outil("plomberie_tuyau")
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


@outil("plomberie_toilettes")
def _():
    s = Scene("profil")
    s.pave(1.2, 0.9, 0.5, (0, 0.35, 0.7), c="B", r=0.14)
    s.boule(0.62, (0, -0.15, -0.1), (1.0, 1.15, 0.45), c="M")
    s.cyl(0.55, 0.12, (0, -0.15, 0.08), c="D", biseau=0.04)
    s.cyl(0.35, 0.65, (0, -0.05, -0.55), c="M", r2=0.45, biseau=0.06)
    s.pave(0.3, 0.1, 0.06, (0.3, 0.08, 1.0), c="W", r=0.03)
    return s


# ---------- Rédaction et correction ----------
@outil("redaction_et_correction_stylo_plume")
def _():
    s = Scene("face")
    s.baton((-0.75, 0, -0.75), (0.2, 0, 0.2), 0.24, "D")
    s.cyl(0.26, 0.16, (0.22, 0, 0.22), (0, 45, 0), "S", 0.05)
    s.plaque([(-0.2, 0.0), (0.2, 0.0), (0.12, 0.45), (0.0, 0.75), (-0.12, 0.45)], 0.1, (0.35, 0, 0.35), (0, 45, 0), "B", 0.04)
    s.baton((0.38, -0.06, 0.38), (0.62, -0.06, 0.62), 0.025, "W")
    s.tube([(0.55, -0.1, 0.95), (0.85, -0.1, 0.8), (1.15, -0.1, 1.0)], 0.04, "M")
    return s


@outil("redaction_et_correction_enveloppe")
def _():
    s = Scene("face")
    s.pave(2.2, 1.5, 0.22, c="B", r=0.14)
    s.plaque([(-1.02, 0.66), (1.02, 0.66), (0, -0.2)], 0.1, (0, -0.12, 0), c="D", biseau=0.04)
    s.plaque([(-1.02, -0.66), (-0.2, 0.0), (0.2, 0.0), (1.02, -0.66)], 0.06, (0, -0.12, 0), c="M", biseau=0.02)
    return s


@outil("redaction_et_correction_micro")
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


@outil("reparation_telephones_ecran_fissure")
def _():
    s = Scene("face")
    y = telephone(s)
    for pts in (((-0.1, y, 0.35), (0.12, y, 0.05), (-0.05, y, -0.2), (0.2, y, -0.55)),
                ((0.12, y, 0.05), (0.38, y, 0.2)), ((-0.05, y, -0.2), (-0.35, y, -0.35))):
        s.tube(list(pts), 0.03, "W", lisse=False)
    return s


@outil("reparation_telephones_batterie")
def _():
    s = Scene("face")
    s.pave(1.1, 1.9, 0.5, (0, 0, -0.1), c="D", r=0.2)
    s.pave(0.45, 0.2, 0.3, (0, 0, 0.92), c="B", r=0.06)
    s.pave(0.8, 0.75, 0.06, (0, -0.26, -0.5), c="M", r=0.08)
    s.plaque([(0.08, 0.55), (-0.25, 0.0), (0.0, 0.0), (-0.1, -0.45), (0.27, 0.12), (0.02, 0.12)], 0.12, (0, -0.3, 0.2), c="W", biseau=0.04)
    return s


# ---------- Réseaux sociaux et publicité ----------
@outil("reseaux_sociaux_porte_voix")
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


@outil("reseaux_sociaux_coeur")
def _():
    s = Scene("face")
    s.plaque(coeur(1.0), 0.5, c="D", biseau=0.2)
    return s


@outil("reseaux_sociaux_cible")
def _():
    s = Scene("face")
    for k, (R, c) in enumerate(((1.05, "D"), (0.75, "W"), (0.48, "D"), (0.2, "M"))):
        s.cyl(R, 0.2 + 0.08 * k, (0, -0.04 * k, 0), (90, 0, 0), c, 0.04)
    s.baton((0.05, -0.3, 0.05), (0.9, -1.2, 0.9), 0.05, "B")
    s.plaque([(0, 0), (0.3, 0.1), (0.1, 0.3)], 0.06, (0.85, -1.15, 0.85), (0, 0, 45), "M", 0.02)
    return s


# ---------- Solaire et groupes électrogènes ----------
@outil("solaire_et_groupes_panneau")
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


@outil("solaire_et_groupes_groupe")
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
@outil("soudure_et_ferronnerie_masque")
def _():
    s = Scene("face")
    s.boule(1.0, (0, 0, 0), (0.85, 0.55, 1.05), c="D")
    s.pave(0.85, 0.42, 0.2, (0, -0.52, 0.15), c="B", r=0.08)
    s.pave(0.7, 0.28, 0.06, (0, -0.63, 0.15), c="S", r=0.05)
    s.tore(0.95, 0.06, (0, 0.2, 0.1), (0, 90, 0), "M", arc=180)
    return s


@outil("soudure_et_ferronnerie_chalumeau")
def _():
    s = Scene("profil")
    s.baton((-1.0, 0, -0.8), (0.3, 0, 0.1), 0.15, "D")
    s.cyl(0.08, 0.6, (0.5, 0, 0.3), (0, 55, 0), "S", 0.02)
    s.plaque(goutte(1.0), 0.3, (1.0, 0, 0.85), (0, 0, 0), "M", 0.1)
    s.plaque(goutte(0.55), 0.32, (1.0, -0.02, 0.75), (0, 0, 0), "W", 0.08)
    s.cyl(0.13, 0.1, (-0.5, 0, -0.35), (0, 55, 0), "B", 0.03)
    return s


@outil("soudure_et_ferronnerie_grille")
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


@outil("soudure_et_ferronnerie_portail")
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
@outil("traduction_globe")
def _():
    s = Scene("face")
    s.boule(1.0, c="D")
    s.tore(1.0, 0.05, (0, 0, 0), (90, 0, 0), "S")
    s.tore(1.0, 0.05, (0, 0, 0), (0, 0, 0), "S")
    for z in (0.5, -0.5):
        s.tore(math.sqrt(1 - z * z), 0.045, (0, 0, z), (0, 0, 0), "S")
    s.tore(1.0, 0.05, (0, 0, 0), (90, 0, 90), "S")
    return s


@outil("traduction_appel_video")
def _():
    s = Scene("face")
    y = telephone(s)
    s.boule(0.22, (0, y + 0.02, 0.3), (1, 0.3, 1), c="D")
    s.boule(0.38, (0, y + 0.02, -0.25), (1, 0.3, 0.7), c="D")
    s.pave(0.35, 0.45, 0.04, (0.18, y - 0.01, -0.55), c="W", r=0.06)
    return s


# ---------- TV, antennes et caméras ----------
@outil("tv_antennes_cameras_tv")
def _():
    s = Scene("face")
    ecran(s, 2.3, 1.45, 0.16, (0, 0, 0.2), "D", "S")
    s.pave(0.2, 0.3, 0.12, (0, 0.05, -0.65), c="B", r=0.04)
    s.pave(1.1, 0.1, 0.4, (0, 0.05, -0.82), c="B", r=0.05)
    s.plaque([(-0.25, 0.3), (0.35, 0.0), (-0.25, -0.3)], 0.1, (0, -0.15, 0.2), c="W", biseau=0.04)
    return s


@outil("tv_antennes_cameras_parabole")
def _():
    s = Scene("profil")
    s.boule(1.0, (0, 0, 0.3), (0.35, 1, 1), (0, 0, 0), "D")
    s.boule(0.86, (-0.1, 0, 0.3), (0.28, 0.9, 0.9), c="S")
    s.baton((-0.2, 0, 0.3), (-0.95, 0, 0.3), 0.045, "B")
    s.boule(0.12, (-1.0, 0, 0.3), c="M")
    s.baton((0.25, 0, 0.0), (0.25, 0, -1.0), 0.09, "B")
    s.cyl(0.45, 0.1, (0.25, 0, -1.05), c="B", biseau=0.04)
    return s


@outil("tv_antennes_cameras_camera")
def _():
    s = Scene("profil")
    s.pave(1.6, 0.7, 0.7, (0.1, 0, 0.35), (0, -12, 0), c="B", r=0.3)
    s.cyl(0.26, 0.1, (-0.7, 0, 0.52), (0, 78, 0), "D", 0.04)
    s.cyl(0.14, 0.12, (-0.73, 0, 0.52), (0, 78, 0), "S", 0.02)
    s.baton((0.5, 0, 0.0), (0.6, 0, -0.75), 0.09, "B")
    s.pave(0.6, 0.6, 0.12, (0.6, 0.1, -0.85), (0, 90, 0), c="D", r=0.06)
    return s


@outil("tv_antennes_cameras_interphone")
def _():
    s = Scene("face")
    s.pave(1.2, 2.0, 0.3, c="D", r=0.18)
    s.pave(0.8, 0.6, 0.04, (0, -0.16, 0.5), c="S", r=0.06)
    for k in range(3):
        s.baton((-0.3, -0.16, -0.05 - k * 0.15), (0.3, -0.16, -0.05 - k * 0.15), 0.035, "B")
    s.cyl(0.18, 0.1, (0, -0.16, -0.65), (90, 0, 0), "M", 0.03)
    return s


# ---------- Vitrerie et aluminium ----------
@outil("vitrerie_et_aluminium_fenetre")
def _():
    s = Scene("face")
    s.pave(1.8, 2.0, 0.2, c="D", r=0.1)
    for x in (-0.42, 0.42):
        for z in (0.45, -0.45):
            s.pave(0.7, 0.8, 0.04, (x, -0.1, z), c="S", r=0.04)
            s.baton((x - 0.2, -0.13, z - 0.1), (x + 0.05, -0.13, z + 0.2), 0.025, "W")
    s.pave(2.0, 0.14, 0.35, (0, -0.1, -1.05), c="B", r=0.05)
    return s


@outil("vitrerie_et_aluminium_vitre")
def _():
    s = Scene("face")
    s.pave(1.7, 1.9, 0.12, (0, 0, 0), (0, 0, 12), c="S", r=0.08)
    s.pave(1.7, 1.9, 0.02, (0, -0.07, 0), (0, 0, 12), c="D", r=0.08)
    for x in (-0.3, 0.1):
        s.baton((x - 0.2, -0.13, -0.3), (x + 0.2, -0.13, 0.3), 0.04, "W")
    s.plaque([(0.4, -0.9), (1.3, -0.9), (1.3, -0.55), (0.4, -0.55)], 0.3, (0, -0.2, 0), c="B", biseau=0.08)
    return s


@outil("vitrerie_et_aluminium_miroir")
def _():
    s = Scene("face")
    pts = [(0.8 * math.cos(math.radians(a)), 1.05 * math.sin(math.radians(a))) for a in range(0, 360, 6)]
    s.plaque(pts, 0.2, c="D", biseau=0.08)
    s.plaque([(0.66 * x / 0.8, 0.9 * y / 1.05) for x, y in pts], 0.04, (0, -0.11, 0), c="S", biseau=0.01)
    s.baton((-0.3, -0.14, -0.1), (0.1, -0.14, 0.45), 0.04, "W")
    s.baton((-0.1, -0.14, -0.35), (0.2, -0.14, 0.05), 0.03, "W")
    return s


@outil("vitrerie_et_aluminium_porte_coulissante")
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
