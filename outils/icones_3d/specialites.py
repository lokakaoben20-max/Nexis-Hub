"""Pictogrammes 3D des spécialités : un seul objet fort par spécialité, que
l'on reconnaît tout de suite (décision de Ben du 2 janvier 2027), jamais deux
fois le même dans un service. Les objets viennent d'ici ou d'objets.py."""
import math

import objets  # enregistre les objets réutilisés (et sert ses assemblages)
from catalogue import outil, seule
from services import ecran, etincelle, lignes, page
from volume import POLICE_CJK, Scene, anneau_arc, cercle, goutte, rect

# ---------- objets propres aux spécialités ----------


@outil("loupe")
def _():
    s = Scene("face")
    s.tore(0.6, 0.16, (-0.25, 0, 0.25), (90, 0, 0), "D")
    s.cyl(0.5, 0.06, (-0.25, 0, 0.25), (90, 0, 0), "S", 0.02)
    s.baton((0.25, 0, -0.25), (0.85, 0, -0.85), 0.17, "D")
    return s


@outil("clim")
def _():
    s = Scene("face")
    s.pave(2.3, 0.85, 0.6, c="B", r=0.22)
    s.pave(2.0, 0.14, 0.08, (0, -0.3, -0.22), c="D", r=0.05)
    s.pave(0.4, 0.14, 0.04, (0.75, -0.3, 0.15), c="S", r=0.04)
    s.boule(0.06, (-0.85, -0.31, 0.15), c="W")
    return s


@outil("cv")
def _():
    s = Scene("face")
    y = page(s, c="D")
    s.boule(0.2, (0, y + 0.02, 0.35), (1, 0.4, 1), c="W")
    s.boule(0.32, (0, y + 0.02, 0.0), (1, 0.35, 0.5), c="W")
    lignes(s, -0.35, 0.35, (-0.35, -0.55), y - 0.02, "M", 0.09)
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


@outil("canape")
def _():
    s = Scene("face")
    s.pave(2.2, 0.9, 0.55, (0, 0.2, 0.2), c="D", r=0.22)
    s.pave(1.7, 0.45, 0.9, (0, -0.15, -0.35), c="B", r=0.18)
    for sx in (-1, 1):
        s.pave(0.35, 0.9, 1.0, (sx * 1.05, -0.1, -0.15), c="D", r=0.16)
        s.baton((sx * 0.9, -0.2, -0.8), (sx * 0.9, -0.2, -1.0), 0.06, "M")
    return s


@outil("raclette")
def _():
    """Raclette à vitres posée sur une vitre qui brille."""
    s = Scene("face")
    s.plaque(rect(1.8, 1.8, 0.06), 0.14, (0, 0.2, 0), c="D", biseau=0.03, trous=[rect(1.55, 1.55, 0.03)])
    s.pave(1.55, 1.55, 0.03, (0, 0.2, 0), c="S", r=0.02)
    s.plaque([(-0.6, 0.55), (-0.45, 0.55), (-0.05, 0.9), (-0.2, 0.9)], 0.02, (0, 0.17, 0), c="W", biseau=0.005)
    # raclette en biais
    c, sn = math.cos(math.radians(20)), math.sin(math.radians(20))
    def p(x, z):
        return (0.2 + x * c - z * sn, -0.3 + x * sn + z * c)
    a, b = p(-0.75, 0), p(0.75, 0)
    s.baton((a[0], -0.15, a[1]), (b[0], -0.15, b[1]), 0.06, "M")       # lame en caoutchouc
    s.baton((a[0], -0.2, a[1] + 0.05), (b[0], -0.2, b[1] + 0.05), 0.1, "B")
    m, h = p(0, 0.1), p(0.15, -1.1)
    s.baton((m[0], -0.25, m[1]), (h[0], -0.25, h[1]), 0.11, "D")       # manche
    etincelle(s, -0.55, -0.55, 0.22, -0.2, "W")
    return s


@outil("spatule")
def _():
    s = Scene("face")
    s.plaque([(-0.75, -0.1), (0.75, -0.1), (0.95, -1.0), (-0.95, -1.0)], 0.1, c="S", biseau=0.03)
    s.pave(0.35, 0.4, 0.25, (0, 0, 0.05), c="M", r=0.08)
    s.baton((0, 0, 0.25), (0, 0, 1.15), 0.16, "D")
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
    """Pompe à eau : moteur à ailettes, corps de pompe et tuyau."""
    s = Scene("profil")
    s.cyl(0.55, 1.2, (-0.4, 0, -0.2), (0, 90, 0), "D", 0.1)           # moteur
    for k in range(6):
        s.cyl(0.6, 0.06, (-0.9 + k * 0.2, 0, -0.2), (0, 90, 0), "B", 0.02)
    s.cyl(0.62, 0.5, (0.45, 0, -0.2), (0, 90, 0), "B", 0.12)          # corps de pompe
    s.cyl(0.22, 0.5, (0.9, 0, -0.2), (0, 90, 0), "M", 0.05)           # aspiration
    s.baton((0.45, 0, 0.3), (0.45, 0, 0.9), 0.2, "M")                  # refoulement
    s.cyl(0.26, 0.1, (0.45, 0, 0.92), c="B", biseau=0.03)
    s.pave(1.9, 0.9, 0.12, (0, 0, -0.85), c="B", r=0.04)               # socle
    s.plaque([(x * 0.3 + 0.45, z * 0.3 + 1.35) for x, z in goutte()], 0.2, c="M", biseau=0.07)
    return s


# ---------- objets dessinés pour les spécialités (2 janvier 2027) ----------


@outil("multimetre")
def _():
    """Multimètre de l'électricien : écran, molette et deux pointes de touche."""
    s = Scene("face")
    s.pave(1.2, 1.9, 0.36, (0, 0, 0.1), c="D", r=0.22)
    s.pave(0.9, 0.5, 0.04, (0, -0.19, 0.55), c="S", r=0.06)
    s.texte("230", 0.3, 0.03, (0, -0.22, 0.55), c="D")
    s.cyl(0.3, 0.12, (0, -0.2, -0.15), (90, 0, 0), "B", 0.04)
    s.pave(0.08, 0.05, 0.3, (0, -0.28, -0.02), c="W", r=0.02)
    for x in (-0.3, 0.3):
        s.cyl(0.08, 0.06, (x, -0.2, -0.65), (90, 0, 0), "M", 0.02)
    for x, c in ((-0.3, "M"), (0.3, "B")):
        s.tube([(x, -0.2, -0.65), (x * 2.5, -0.3, -1.05), (x * 3.6, -0.3, -0.5), (x * 3.8, -0.3, 0.3)], 0.045, c)
        s.baton((x * 3.8, -0.3, 0.3), (x * 3.8, -0.3, 0.8), 0.07, c)
        s.baton((x * 3.8, -0.3, 0.8), (x * 3.8, -0.3, 1.05), 0.02, "L")
    return s


@outil("unite_exterieure")
def _():
    """Unité extérieure du climatiseur : grand ventilateur derrière sa grille."""
    s = Scene("face")
    s.pave(2.2, 1.6, 0.8, c="D", r=0.14)
    s.cyl(0.62, 0.06, (-0.3, -0.42, 0), (90, 0, 0), "B", 0.02)
    for k in range(3):
        a = k * 120
        s.plaque([(0, 0), (0.55 * math.cos(math.radians(a + 20)), 0.55 * math.sin(math.radians(a + 20))),
                  (0.5 * math.cos(math.radians(a + 60)), 0.5 * math.sin(math.radians(a + 60)))],
                 0.05, (-0.3, -0.46, 0), c="M", biseau=0.02)
    s.tore(0.6, 0.04, (-0.3, -0.5, 0), (90, 0, 0), "S")
    s.tore(0.32, 0.03, (-0.3, -0.5, 0), (90, 0, 0), "S")
    s.boule(0.1, (-0.3, -0.5, 0), c="S")
    for z in (0.35, 0.05, -0.25):
        s.pave(0.5, 0.06, 0.04, (0.72, -0.42, z), c="B", r=0.02)
    for x in (-0.8, 0.8):
        s.pave(0.3, 0.12, 0.6, (x, 0, -0.86), c="B", r=0.04)
    return s


@outil("clim_propre")
def _():
    """Climatiseur qui brille : entretien et nettoyage."""
    s = fabrique_objet("clim")
    etincelle(s, 0.8, 1.0, 0.36, -0.2, "M")
    etincelle(s, 1.3, 0.55, 0.22, -0.2, "B")
    etincelle(s, -0.9, -0.85, 0.2, -0.2, "M")
    return s


@outil("clim_fleches")
def _():
    """Climatiseur et deux flèches : il change de place."""
    s = fabrique_objet("clim")
    for sgn, c, z in ((1, "D", -0.85), (-1, "M", -1.35)):
        s.plaque([(-0.9 * sgn, z - 0.12), (0.4 * sgn, z - 0.12), (0.4 * sgn, z - 0.32), (0.95 * sgn, z),
                  (0.4 * sgn, z + 0.32), (0.4 * sgn, z + 0.12), (-0.9 * sgn, z + 0.12)], 0.26, c=c, biseau=0.07)
    return s


@outil("manometre")
def _():
    """Manomètre du frigoriste : cadran, aiguille et tuyau."""
    s = Scene("face")
    s.cyl(0.95, 0.35, (0, 0, 0.1), (90, 0, 0), "D", 0.1)
    s.cyl(0.78, 0.04, (0, -0.18, 0.1), (90, 0, 0), "W", 0.02)
    for k in range(9):
        a = math.radians(210 - k * 30)
        s.baton((0.62 * math.cos(a), -0.21, 0.1 + 0.62 * math.sin(a)), (0.72 * math.cos(a), -0.21, 0.1 + 0.72 * math.sin(a)), 0.025, "B")
    s.baton((0, -0.23, 0.1), (0.38, -0.23, 0.45), 0.04, "M")
    s.boule(0.09, (0, -0.24, 0.1), c="D")
    s.cyl(0.18, 0.35, (0, 0, -0.98), c="B", biseau=0.04)
    s.tube([(0, 0, -1.15), (0.3, 0, -1.45), (0.9, 0, -1.35)], 0.09, "B")
    return s


@outil("tondeuse_cheveux")
def _():
    """Tondeuse à cheveux : corps en main, large lame dentée en haut, fil."""
    s = Scene("profil")
    s.plaque([(-0.3, -1.1), (0.3, -1.1), (0.4, 0.5), (0.55, 0.85), (-0.55, 0.85), (-0.4, 0.5)], 0.62, c="D", biseau=0.2)
    s.pave(1.25, 0.24, 0.3, (0, 0.05, 0.98), c="B", r=0.06)
    for k in range(11):
        s.pave(0.07, 0.2, 0.3, (-0.55 + k * 0.11, 0.05, 1.22), c="S", r=0.025)
    s.pave(0.24, 0.42, 0.04, (0, -0.32, 0.05), c="M", r=0.07)
    s.tube([(0, 0, -1.1), (0.1, 0, -1.45), (0.55, 0, -1.5), (0.8, 0, -1.25)], 0.06, "B")
    return s


@outil("perruque")
def _():
    """Tête de mannequin coiffée d'une perruque longue, visage dégagé."""
    s = Scene("face")
    s.boule(1.0, (0, 0.3, 0.2), (0.95, 0.75, 1.0), c="D")             # cheveux derrière
    for sx in (-1, 1):
        s.boule(0.55, (sx * 0.62, 0.15, -0.55), (0.6, 0.6, 1.35), c="D")
    s.boule(0.6, (0, -0.2, 0.1), (0.8, 0.75, 1.02), c="M")              # visage
    s.boule(0.78, (0, -0.05, 0.62), (1.02, 0.78, 0.55), c="D")          # dessus de la tête
    s.cyl(0.2, 0.5, (0, 0.1, -0.78), c="B", biseau=0.05)                # pied du mannequin
    s.cyl(0.7, 0.16, (0, 0.1, -1.08), c="B", biseau=0.05)
    return s


@outil("diademe")
def _():
    """Diadème de mariée serti de pierres : coiffure de cérémonie."""
    s = Scene("face")
    s.plaque(anneau_arc(1.2, 0.95, 15, 165), 0.3, (0, 0, -0.55), c="D", biseau=0.08)
    pics = [(-0.78, 0.5), (-0.42, 0.8), (0, 1.15), (0.42, 0.8), (0.78, 0.5)]
    for x, h in pics:
        base = -0.55 + math.sqrt(max(0, 1.08 ** 2 - x ** 2))
        s.plaque([(x - 0.24, base - 0.1), (x, base + h * 0.7), (x + 0.24, base - 0.1)], 0.26, c="D", biseau=0.07)
        s.boule(0.16 if x else 0.24, (x, -0.16, base + h * 0.32), c="M" if x else "S")
    return s


@outil("flacon_soin")
def _():
    """Flacon d'huile pour les cheveux, une goutte au bout."""
    s = Scene("face")
    s.pave(1.0, 1.55, 0.6, (0, 0, -0.45), c="D", r=0.3)
    s.pave(0.62, 0.62, 0.04, (0, -0.31, -0.5), c="S", r=0.1)
    s.plaque([(x * 0.22, z * 0.22 - 0.5) for x, z in goutte()], 0.04, (0, -0.33, 0), c="B", biseau=0.01)
    s.cyl(0.24, 0.3, (0, 0, 0.45), c="B", biseau=0.05)
    s.cyl(0.12, 0.42, (0, 0, 0.8), c="M", biseau=0.03, r2=0.05)
    s.plaque([(x * 0.3 + 0.0, z * 0.3 + 1.4) for x, z in goutte()], 0.18, c="M", biseau=0.06)
    return s


@outil("aspirateur")
def _():
    """Aspirateur traîneau : corps sur roues, tuyau en arc, tube et brosse."""
    s = Scene("profil")
    s.pave(1.3, 0.85, 0.8, (-0.55, 0, -0.55), c="D", r=0.36)          # corps
    s.pave(0.5, 0.3, 0.04, (-0.55, -0.43, -0.4), c="S", r=0.08)
    s.cyl(0.3, 0.9, (-0.9, 0, -0.9), (90, 0, 0), "B", 0.08)            # roue
    s.cyl(0.13, 0.92, (-0.9, 0, -0.9), (90, 0, 0), "S", 0.03)
    s.tube([(0.1, 0, -0.35), (0.35, 0, 0.5), (0.9, 0, 0.75), (1.05, 0, 0.45)], 0.11, "B")   # tuyau
    s.baton((1.05, 0, 0.45), (1.2, 0, -0.85), 0.09, "M")              # tube
    s.pave(0.8, 0.5, 0.2, (1.25, 0, -0.95), c="D", r=0.08)            # brosse
    return s


@outil("chantier_propre")
def _():
    """Brouette de chantier qui brille : nettoyage après travaux."""
    s = Scene("profil")
    s.plaque([(-1.0, 0.45), (0.75, 0.45), (0.45, -0.25), (-0.75, -0.25)], 1.0, (0, 0, 0.1), c="D", biseau=0.12)   # caisse
    s.pave(1.6, 0.06, 0.8, (-0.12, -0.02, 0.57), c="B", r=0.03)
    s.cyl(0.36, 0.2, (0.85, 0, -0.55), (90, 0, 0), "B", 0.06)          # roue
    s.cyl(0.15, 0.22, (0.85, 0, -0.55), (90, 0, 0), "S", 0.03)
    for y in (-0.38, 0.38):
        s.baton((0.85, y * 0.5, -0.55), (-0.6, y, -0.05), 0.05, "M")     # brancards
        s.baton((-0.6, y, -0.05), (-1.45, y, 0.15), 0.06, "M")
        s.baton((-0.55, y, -0.15), (-0.6, y, -0.75), 0.05, "M")          # pieds
    etincelle(s, 0.75, 1.05, 0.34, -0.5, "M")
    etincelle(s, 1.2, 0.6, 0.2, -0.5, "B")
    return s


@outil("arroseur")
def _():
    """Pistolet d'arrosage au bout du tuyau, qui fait pleuvoir."""
    s = Scene("face")
    s.plaque([(-0.28, -0.55), (0.18, -0.55), (0.38, 0.35), (-0.08, 0.35)], 0.42, c="D", biseau=0.12)   # poignée
    s.plaque([(0.1, 0.0), (0.42, 0.05), (0.42, 0.3), (0.2, 0.3)], 0.2, (0, -0.05, 0), c="M", biseau=0.05)  # gâchette
    s.baton((-0.05, 0, 0.45), (0.95, 0, 0.62), 0.22, "D")
    s.cyl(0.28, 0.24, (1.05, 0, 0.64), (0, 80, 0), "B", 0.06, r2=0.36)
    s.tube([(-0.15, 0, -0.55), (-0.3, 0, -0.95), (-0.9, 0, -1.0), (-1.1, 0, -0.5), (-0.8, 0, -0.2)], 0.13, "M")
    for x, z, t in ((1.55, 1.0, 0.17), (1.65, 0.62, 0.17), (1.55, 0.25, 0.17), (1.9, 0.85, 0.14), (1.9, 0.4, 0.14)):
        s.plaque([(px * t + x, pz * t + z) for px, pz in goutte()], 0.1, c="M", biseau=0.03)
    return s


@outil("maison_peinte")
def _():
    """Façade de maison qu'un rouleau repeint."""
    s = fabrique_objet("maison")
    s.cyl(0.2, 0.75, (0.75, -0.5, 0.0), (0, 90, 0), "M", 0.07)
    s.tube([(1.15, -0.5, 0.0), (1.25, -0.5, 0.0), (1.25, -0.5, -0.35), (0.9, -0.5, -0.5), (0.9, -0.5, -0.65)], 0.035, "B", lisse=False)
    s.cyl(0.08, 0.4, (0.9, -0.5, -0.88), c="B", biseau=0.03)
    return s


@outil("immeuble")
def _():
    """Immeuble de bureaux aux fenêtres régulières."""
    s = Scene("face")
    s.pave(1.3, 2.2, 0.9, (0, 0, 0), c="D", r=0.08)
    for i in range(5):
        for j in range(3):
            s.pave(0.24, 0.24, 0.04, (-0.38 + j * 0.38, -0.46, 0.8 - i * 0.36), c="S", r=0.03)
    s.pave(0.42, 0.42, 0.04, (0, -0.46, -0.9), c="M", r=0.04)
    s.pave(0.8, 1.1, 0.7, (0.95, 0.15, -0.55), c="B", r=0.06)
    for i in range(2):
        s.pave(0.22, 0.2, 0.04, (0.98, -0.21, -0.25 - i * 0.35), c="S", r=0.03)
    return s


@outil("ecran_engrenage")
def _():
    """Écran d'ordinateur avec une roue dentée : réparer le logiciel."""
    s = Scene("face")
    y = ecran(s, 2.1, 1.4, 0.15, (0, 0, 0.25))
    s.plaque(_roue(0.46, 0.36, 8, 0, 0.25), 0.1, (0, y, 0), c="D", biseau=0.03,
             trous=[cercle(0.14, 0, 0.25, n=32)])
    s.cyl(0.08, 0.3, (0, 0.05, -0.6), c="B", biseau=0.02)
    s.pave(0.8, 0.1, 0.3, (0, 0.05, -0.78), c="B", r=0.04)
    return s


def _roue(R, r, dents, cx, cz, n=6):
    """Contour d'une roue dentée (dents à bords droits)."""
    pts = []
    pas = 2 * math.pi / dents
    for k in range(dents):
        a = k * pas
        for t, rr in ((0.0, r), (0.18, r), (0.28, R), (0.62, R), (0.72, r)):
            pts.append((cx + rr * math.cos(a + t * pas), cz + rr * math.sin(a + t * pas)))
    return pts


@outil("souris_ordi")
def _():
    """Souris d'ordinateur : deux boutons, molette, fil."""
    s = Scene("dessus")
    s.boule(0.8, (0, 0, 0), (0.72, 1.12, 0.45), c="D")
    s.baton((0, -0.88, 0.16), (0, -0.15, 0.36), 0.022, "W")
    s.boule(0.1, (0, -0.55, 0.32), (0.8, 1.5, 0.9), c="M")
    s.tube([(0, -0.88, 0.0), (0.0, -1.25, 0.0), (0.45, -1.45, 0.0), (0.85, -1.3, 0.0)], 0.055, "B")
    return s


@outil("formes")
def _():
    """Cercle, triangle et carré : les formes d'un logo."""
    s = Scene("face")
    s.plaque(rect(1.0, 1.0, 0.1, -0.45, -0.35), 0.3, (0, 0.15, 0), c="B", biseau=0.06)
    s.plaque(cercle(0.55, 0.45, -0.35), 0.3, (0, -0.1, 0), c="D", biseau=0.08)
    s.plaque([(-0.55, 0.15), (0.35, 0.15), (-0.1, 0.95)], 0.3, (0, -0.3, 0), c="M", biseau=0.06)
    return s


@outil("affiche")
def _():
    """Affiche punaisée : une image et un titre."""
    s = Scene("face")
    s.pave(1.5, 2.0, 0.1, (0, 0, 0), c="D", r=0.06)
    s.pave(1.2, 0.85, 0.04, (0, -0.07, 0.35), c="S", r=0.05)
    s.plaque([(-0.5, 0.0), (-0.12, 0.45), (0.12, 0.2), (0.3, 0.38), (0.5, 0.0)], 0.03, (0, -0.1, 0), c="B", biseau=0.01)
    s.boule(0.1, (0.3, -0.1, 0.6), c="W")
    s.pave(1.0, 0.18, 0.04, (0, -0.07, -0.35), c="W", r=0.06)
    lignes(s, -0.45, 0.45, (-0.62, -0.8), -0.07, "M", 0.07)
    s.boule(0.11, (0, -0.1, 0.92), c="M")
    return s


@outil("telephone_image")
def _():
    """Téléphone qui montre une image aimée : visuel pour les réseaux."""
    s = Scene("face")
    y = objets.telephone(s)
    s.pave(0.8, 0.8, 0.03, (0, y, 0.25), c="B", r=0.06)
    s.plaque([(-0.32, -0.08), (-0.05, 0.28), (0.1, 0.12), (0.22, 0.24), (0.34, -0.08)], 0.03, (0, y - 0.03, 0.25), c="W", biseau=0.008)
    from volume import coeur
    s.plaque([(x + 0.38, z - 0.62) for x, z in coeur(0.42)], 0.2, (0, y - 0.1, 0), c="M", biseau=0.06)
    return s


@outil("documents_fleches")
def _():
    """Deux documents et la flèche qui passe de l'un à l'autre."""
    s = Scene("face")
    page(s, 0.95, 1.2, (-0.6, 0.1, 0.25), c="B", coin=0.25)
    y2 = page(s, 0.95, 1.2, (0.6, -0.1, -0.25), c="D", coin=0.25)
    lignes(s, 0.35, 0.85, (-0.15, -0.35, -0.55), y2 - 0.02, "W", 0.07)
    s.tube([(-0.55, -0.35, -0.55), (-0.55, -0.35, -0.9), (0.0, -0.35, -0.95)], 0.07, "M")
    s.plaque([(-0.02, -1.15), (-0.02, -0.75), (0.28, -0.95)], 0.14, (0, -0.35, 0), c="M", biseau=0.04)
    return s


@outil("page_coche")
def _():
    """Texte corrigé : une feuille et une grosse coche."""
    s = Scene("face")
    y = page(s, 1.35, 1.75, (-0.2, 0, 0.1), c="D", coin=0.32)
    lignes(s, -0.65, 0.2, (0.6, 0.35, 0.1), y - 0.02, "W", 0.08)
    s.cyl(0.55, 0.22, (0.55, -0.2, -0.6), (90, 0, 0), "M", 0.08)
    s.tube([(0.3, -0.34, -0.6), (0.5, -0.34, -0.8), (0.82, -0.34, -0.38)], 0.08, "W", lisse=False)
    return s


@outil("fenetre_actualiser")
def _():
    """Page web qui se met à jour : flèches qui tournent."""
    s = Scene("face")
    y = objets.fenetre_nav(s)
    for a0 in (30, 210):
        s.plaque(anneau_arc(0.5, 0.36, a0, a0 + 120, cx=0, cy=-0.2), 0.08, (0, y, 0), c="W", biseau=0.02)
        a = math.radians(a0 + 120)
        cx, cz = 0.43 * math.cos(a), -0.2 + 0.43 * math.sin(a)
        t = (-math.sin(a), math.cos(a))
        n = (math.cos(a), math.sin(a))
        s.plaque([(cx + n[0] * 0.17, cz + n[1] * 0.17), (cx - n[0] * 0.17, cz - n[1] * 0.17), (cx + t[0] * 0.22, cz + t[1] * 0.22)],
                 0.08, (0, y, 0), c="W", biseau=0.02)
    return s


@outil("appareil_photo")
def _():
    """Appareil photo : créer des publications."""
    s = Scene("face")
    s.pave(2.1, 1.45, 0.6, (0, 0, -0.1), c="D", r=0.24)
    s.pave(0.7, 0.3, 0.5, (-0.35, 0, 0.7), c="D", r=0.1)
    s.cyl(0.55, 0.3, (0.05, -0.35, -0.15), (90, 0, 0), "B", 0.08)
    s.cyl(0.38, 0.1, (0.05, -0.52, -0.15), (90, 0, 0), "S", 0.03)
    s.boule(0.1, (0.15, -0.58, -0.05), c="W")
    s.pave(0.28, 0.14, 0.04, (0.7, -0.31, 0.38), c="M", r=0.04)
    return s


@outil("base_donnees")
def _():
    """Base de données : trois disques empilés."""
    s = Scene("face")
    for k in range(3):
        z = -0.75 + k * 0.72
        s.cyl(0.85, 0.55, (0, 0, z), c="D" if k % 2 == 0 else "B", biseau=0.12)
        s.cyl(0.86, 0.06, (0, 0, z + 0.3), c="M", biseau=0.02)
    for k in range(3):
        s.boule(0.07, (0.45, -0.75, -0.8 + k * 0.72), c="W")
    return s


@outil("onde_sonore")
def _():
    """Onde sonore : des barres qui montent et descendent."""
    s = Scene("face")
    hauteurs = (0.5, 1.1, 1.7, 1.0, 2.1, 1.4, 0.8, 1.5, 0.6)
    for k, h in enumerate(hauteurs):
        s.baton((-1.2 + k * 0.3, 0, -h / 2), (-1.2 + k * 0.3, 0, h / 2), 0.11, "D" if k % 2 == 0 else "M")
    return s


@outil("page_traduction")
def _():
    """Document traduit : une feuille et « A 文 »."""
    s = Scene("face")
    y = page(s, 1.45, 1.85, (0, 0, 0), c="D", coin=0.35)
    s.texte("A", 0.55, 0.06, (-0.32, y - 0.03, 0.35), c="W")
    s.texte("文", 0.5, 0.06, (0.3, y - 0.03, 0.35), c="M", police=POLICE_CJK)
    lignes(s, -0.5, 0.5, (-0.2, -0.45, -0.7), y - 0.02, "W", 0.07)
    return s


@outil("livre_comptes")
def _():
    """Registre des comptes ouvert : colonnes de chiffres."""
    s = Scene("dessus")
    for sx in (-1, 1):
        s.boite((1.05, 1.5, 0.1), (sx * 0.55, 0, 0), (0, sx * -8, 0), c="D", biseau=0.03)
        s.boite((0.95, 1.38, 0.06), (sx * 0.52, -0.02, 0.07), (0, sx * -8, 0), c="W", biseau=0.02)
        for k in range(5):
            s.boite((0.55, 0.06, 0.02), (sx * 0.42, -0.5 + k * 0.24, 0.115 + sx * -0.02), (0, sx * -8, 0), c="M", biseau=0.01)
            s.boite((0.18, 0.06, 0.02), (sx * 0.86, -0.5 + k * 0.24, 0.13 + sx * -0.06), (0, sx * -8, 0), c="B", biseau=0.01)
    return s


@outil("billets")
def _():
    """Liasse de billets : préparer la paie."""
    s = Scene("dessus")
    for k in range(3):
        s.boite((1.9, 1.0, 0.08), (0.05 * k, 0.04 * k, -0.15 + k * 0.1), (0, 0, -6 + 6 * k), c="D" if k == 2 else "B", biseau=0.02)
    s.boite((1.6, 0.72, 0.02), (0.1, 0.08, 0.11), (0, 0, 6), c="M", biseau=0.01)
    s.cyl(0.24, 0.03, (0.1, 0.08, 0.13), c="D", biseau=0.01)
    s.boite((0.3, 1.04, 0.14), (0.1, 0.08, 0.06), (0, 0, 6), c="S", biseau=0.02)
    return s


@outil("page_pourcent")
def _():
    """Déclaration fiscale : une feuille et le signe %."""
    s = Scene("face")
    y = page(s, 1.4, 1.8, (0, 0, 0), c="D", coin=0.33)
    s.texte("%", 0.9, 0.08, (0, y - 0.03, 0.15), c="W")
    lignes(s, -0.45, 0.45, (-0.6,), y - 0.02, "M", 0.08)
    return s


@outil("diplome")
def _():
    """Diplôme roulé et son ruban : préparer l'Exetat."""
    s = Scene("profil")
    s.cyl(0.32, 2.1, (0, 0, 0), (0, 90, -20), "W", 0.08)
    s.cyl(0.33, 0.3, (0.0, 0, 0.0), (0, 90, -20), "D", 0.05)
    for sx in (-1, 1):
        s.cyl(0.24, 0.06, (sx * 1.0, sx * -0.36, 0), (0, 90, -20), "S", 0.02)
    s.plaque([(-0.08, -0.25), (-0.3, -0.95), (-0.15, -0.85), (-0.05, -1.0), (0.05, -0.25)], 0.08, (0, -0.2, 0), c="D", biseau=0.02)
    s.plaque([(0.08, -0.25), (0.35, -0.9), (0.2, -0.82), (0.12, -0.98), (-0.02, -0.25)], 0.08, (0, -0.25, 0), c="B", biseau=0.02)
    return s


@outil("bulle_abc")
def _():
    """Bulle de dialogue « Abc » : cours de langues."""
    s = Scene("face")
    s.plaque(rect(2.2, 1.45, 0.45, 0, 0.2), 0.35, c="D", biseau=0.1)
    s.plaque([(-0.55, -0.45), (-0.05, -0.45), (-0.7, -1.0)], 0.35, c="D", biseau=0.08)
    s.texte("Abc", 0.72, 0.08, (0, -0.2, 0.2), c="W")
    return s


@outil("moustique")
def _():
    """Moustique : long corps, ailes et trompe."""
    s = Scene("face")
    s.boule(0.6, (0.2, 0, -0.2), (0.28, 0.28, 1.0), (0, -60, 0), "D")
    s.boule(0.3, (-0.38, 0, 0.18), (0.9, 0.8, 0.8), c="D")
    s.boule(0.2, (-0.68, 0, 0.32), c="B")
    s.baton((-0.82, 0, 0.36), (-1.35, 0, 0.55), 0.03, "D")
    for sgn, c in ((1, "S"), (-1, "M")):
        s.boule(0.6, (-0.1 + sgn * 0.15, -0.1 * sgn, 0.75), (0.35, 0.08, 1.0), (0, 25 * sgn, 0), c)
    for dx, dz in ((-0.45, -0.9), (-0.1, -1.05), (0.3, -1.0)):
        s.tube([(-0.35, 0, 0.05), (-0.35 + dx * 0.5, 0, -0.35), (-0.35 + dx, 0, dz)], 0.025, "B")
    return s


@outil("termite")
def _():
    """Termite vu de dessus, sur un bout de bois rongé."""
    s = Scene("dessus")
    s.cyl(0.28, 2.0, (0, 0.45, -0.75), (0, 90, 0), "B", 0.06)
    s.cyl(0.2, 0.06, (1.01, 0.45, -0.75), (0, 90, 0), "S", 0.02)
    k = 1.6
    s.boule(0.36 * k, (-0.5 * k, 0, 0.0), (1.45, 0.7, 0.5), c="D")
    s.boule(0.2 * k, (0.08 * k, 0, 0.05), (1.0, 0.8, 0.6), c="D")
    s.boule(0.24 * k, (0.45 * k, 0, 0.08), (1.1, 0.9, 0.7), c="M")
    for sy in (-1, 1):
        s.tube([(0.65 * k, sy * 0.1, 0.12), (0.85 * k, sy * 0.3, 0.15), (1.0 * k, sy * 0.4, 0.1)], 0.045, "D")
        for x in (-0.05, 0.08, 0.2):
            x *= k
            s.tube([(x, sy * 0.15, 0.0), (x + (x - 0.13) * 1.5, sy * 0.6, 0.02), (x + (x - 0.13) * 2.5, sy * 0.85, -0.2)], 0.05, "D")
    return s


@outil("tv_murale")
def _():
    """Téléviseur accroché au mur par son support."""
    s = Scene("profil")
    s.pave(2.4, 2.0, 0.08, (0, 0.5, 0), c="L", r=0.05)
    for z in (0.3, -0.3):
        s.baton((0, 0.45, z), (0, 0.15, z), 0.06, "B")
    y = ecran(s, 2.0, 1.2, 0.1, (0, 0.05, 0), "D", "S", 0.07, 0.08)
    s.plaque([(-0.12, 0.28), (-0.12, -0.2), (0.26, 0.04)], 0.04, (0, y, 0), c="W", biseau=0.015)
    return s


@outil("telephone_engrenage")
def _():
    """Téléphone qui montre une roue dentée : son logiciel est réparé."""
    s = Scene("face")
    y = objets.telephone(s)
    s.plaque(_roue(0.38, 0.29, 8, 0, 0.0), 0.08, (0, y, 0), c="D", biseau=0.025, trous=[cercle(0.12, 0, 0.0, n=32)])
    return s


@outil("batterie_voiture")
def _():
    """Batterie de voiture, ses bornes et ses câbles à pinces."""
    s = Scene("dessus")
    s.boite((1.9, 1.1, 1.0), (0, 0, -0.2), c="D", biseau=0.08)
    s.boite((1.95, 1.15, 0.12), (0, 0, 0.32), c="B", biseau=0.04)
    for x, c in ((-0.6, "M"), (0.6, "B")):
        s.cyl(0.13, 0.22, (x, -0.2, 0.46), c="S", biseau=0.03)
    s.texte("+", 0.5, 0.05, (0.6, -0.59, -0.15), c="W")
    s.texte("−", 0.5, 0.05, (-0.6, -0.59, -0.15), c="W")
    for x, c in ((-0.6, "M"), (0.6, "B")):
        s.tube([(x, -0.2, 0.58), (x * 1.3, -0.5, 1.05), (x * 1.6, -0.7, 0.9)], 0.05, c)
    return s


@outil("batterie_solaire")
def _():
    """Batterie solaire : un soleil sur la batterie."""
    s = Scene("face")
    s.pave(1.9, 1.3, 0.9, (0, 0, -0.25), c="D", r=0.1)
    for x in (-0.55, 0.55):
        s.cyl(0.15, 0.2, (x, 0, 0.5), c="B", biseau=0.03)
    s.cyl(0.3, 0.06, (0, -0.47, -0.25), (90, 0, 0), "M", 0.02)
    for k in range(8):
        a = math.radians(k * 45)
        s.baton((0.4 * math.cos(a), -0.48, -0.25 + 0.4 * math.sin(a)), (0.55 * math.cos(a), -0.48, -0.25 + 0.55 * math.sin(a)), 0.04, "M")
    return s


@outil("main_ongles")
def _():
    """Main aux ongles vernis : manucure et pédicure."""
    s = Scene("face")
    s.pave(1.15, 1.05, 0.42, (0, 0, -0.55), c="M", r=0.32)
    for x, h in ((-0.42, 0.85), (-0.14, 1.05), (0.14, 1.0), (0.42, 0.8)):
        top = -0.2 + h
        s.baton((x, 0, -0.2), (x, 0, top), 0.135, "M")
        s.boule(0.115, (x, -0.11, top + 0.02), (0.95, 0.45, 1.35), c="D")
    s.baton((-0.5, 0, -0.78), (-0.95, 0, -0.3), 0.15, "M")
    s.boule(0.115, (-0.99, -0.12, -0.24), (0.95, 0.45, 1.35), (0, 40, 0), "D")
    s.pave(0.75, 0.55, 0.36, (0.05, 0, -1.25), c="B", r=0.15)
    return s


@outil("faux_ongles")
def _():
    """Un doigt et son long ongle verni, qui brille : pose d'ongles."""
    s = Scene("face")
    s.baton((-0.35, 0.1, -1.1), (0.05, 0.1, 0.1), 0.34, "M")            # doigt
    ongle = [(0.25 * math.sin(math.radians(a)), 0.95 * math.cos(math.radians(a))) for a in range(-90, 91, 5)] + [(0.25, -0.35), (-0.25, -0.35)]
    c, sn = math.cos(math.radians(-18)), math.sin(math.radians(-18))
    s.plaque([(0.12 + x * c - z * sn, 0.45 + x * sn + z * c) for x, z in ongle], 0.2, (0, -0.3, 0), c="D", biseau=0.08)
    s.plaque([(0.06 + x * 0.35 * c - z * 0.5 * sn, 0.7 + x * 0.35 * sn + z * 0.5 * c) for x, z in ongle], 0.04, (0, -0.42, 0), c="S", biseau=0.01)
    etincelle(s, 0.75, 1.25, 0.3, -0.3, "M")
    etincelle(s, 1.05, 0.75, 0.17, -0.3, "B")
    return s


@outil("toque_chef")
def _():
    """Toque de cuisinier : bandeau, corps plissé, grand sommet bouffant."""
    s = Scene("face")
    s.cyl(0.6, 0.45, (0, 0, -0.85), c="B", biseau=0.07)
    s.cyl(0.6, 0.75, (0, 0, -0.27), c="D", biseau=0.05, r2=0.78)
    s.boule(0.95, (0, 0, 0.38), (1.0, 0.9, 0.55), c="D")
    for k in range(5):
        a = math.radians(-60 + k * 30)
        s.baton((0.66 * math.sin(a), -0.66 * math.cos(a) * 0.9, -0.55), (0.82 * math.sin(a), -0.82 * math.cos(a) * 0.9, 0.15), 0.03, "M")
    return s


@outil("assiette_couverts")
def _():
    """Assiette servie entre la fourchette et le couteau."""
    s = Scene("face")
    s.cyl(0.88, 0.14, (0, 0, 0), (90, 0, 0), "D", 0.06)
    s.cyl(0.6, 0.08, (0, -0.08, 0), (90, 0, 0), "S", 0.03)
    s.boule(0.36, (0, -0.15, -0.02), (1.1, 0.35, 0.8), c="M")
    # fourchette
    s.baton((-1.2, 0, -0.85), (-1.2, 0, 0.2), 0.06, "B")
    s.pave(0.34, 0.12, 0.2, (-1.2, 0, 0.3), c="B", r=0.05)
    for dx in (-0.12, 0, 0.12):
        s.baton((-1.2 + dx, 0, 0.35), (-1.2 + dx, 0, 0.8), 0.03, "B")
    # couteau
    s.baton((1.2, 0, -0.85), (1.2, 0, 0.0), 0.06, "B")
    s.plaque([(1.12, 0.0), (1.3, 0.0), (1.3, 0.85), (1.12, 0.6)], 0.1, c="B", biseau=0.03)
    return s


def fabrique_objet(nom):
    from catalogue import fabrique
    return fabrique(nom)()


# ---------- une icône par spécialité : l'objet qu'elle montre ----------
LISTE = {
    "plomberie": {
        "fuites": "plomberie_tuyau",
        "debouchage": "ventouse",
        "robinets_sanitaires": "plomberie_toilettes",
        "pompes_eau": "pompe",
        "chauffe_eau": "chauffe_eau",
    },
    "electricite": {
        "depannage": "multimetre",
        "prises_interrupteurs": "electricite_prise",
        "luminaires": "electricite_ampoule",
        "tableaux_disjoncteurs": "tableau_disjoncteurs",
        "onduleurs_secours": "onduleur",
    },
    "climatisation": {
        "installation": "unite_exterieure",
        "entretien": "clim_propre",
        "diagnostic_reparation": "manometre",
        "deplacement_reinstallation": "clim_fleches",
    },
    "coiffure": {
        "coupe": "tondeuse_cheveux",
        "tresses_nattes": "tresse",
        "perruques": "perruque",
        "ceremonie": "diademe",
        "soins_capillaires": "flacon_soin",
    },
    "nettoyage": {
        "entretien_courant": "nettoyage_balai",
        "nettoyage_profond": "aspirateur",
        "apres_travaux": "chantier_propre",
        "vitres": "raclette",
        "canapes_tapis_matelas": "canape",
    },
    "jardinage": {
        "tonte": "tondeuse",
        "taille_haies": "jardinage_secateur",
        "plantation": "jardinage_pot_fleurs",
        "desherbage": "jardinage_pelle",
        "arrosage": "arroseur",
    },
    "peinture": {
        "interieure": "peinture_pinceau_large",
        "exterieure": "maison_peinte",
        "preparation_murs_plafonds": "spatule",
        "retouches_finitions": "graphisme_pinceau",
    },
    "demenagement": {
        "residentiel": "maison",
        "bureaux": "immeuble",
        "emballage": "demenagement_carton",
        "montage_mobilier": "meuble",
    },
    "informatique": {
        "reseaux_wifi_cables": "informatique_wifi",
        "installation_peripheriques": "informatique_imprimante",
        "recuperation_support": "disque_dur",
        "depannage_logiciel": "ecran_engrenage",
        "configuration_logiciels": "fenetre_reglages",
        "configuration_peripheriques": "souris_ordi",
        "sauvegarde_restaurations": "nuage_donnees",
        "depannage_materiel": "puce",
    },
    "graphisme": {
        "logo_identite": "formes",
        "affiches_flyers": "affiche",
        "visuels_sociaux": "telephone_image",
        "brochures": "brochure",
        "emballages_etiquettes": "etiquette",
    },
    "bureautique": {
        "cv": "cv",
        "tableurs": "bureautique_tableur",
        "saisie_mise_en_forme": "assistance_virtuelle_clavier",
        "presentations": "bureautique_presentation",
        "conversion_organisation": "documents_fleches",
    },
    "redaction_et_correction": {
        "correction": "page_coche",
        "lettres_courriers": "redaction_et_correction_enveloppe",
        "transcription_audio": "redaction_et_correction_micro",
    },
    "creation_web": {
        "pages_vitrines": "creation_web_navigateur",
        "mise_a_jour": "fenetre_actualiser",
        "formulaires": "creation_web_formulaire",
    },
    "montage_et_sous_titrage": {
        "montage_court": "montage_et_sous_titrage_camera",
        "sous_titrage": "montage_et_sous_titrage_sous_titres",
    },
    "montage_et_petites_reparations": {
        "montage_meubles": "chaise",
        "rideaux_etageres": "rideau_etagere",
        "portes_poignees": "porte",
    },
    "electromenager": {
        "machines_laver": "nettoyage_machine_laver",
        "refrigerateurs": "electromenager_refrigerateur",
    },
    "reseaux_sociaux": {
        "animation_pages": "reseaux_sociaux_coeur",
        "creation_publications": "appareil_photo",
        "publicite_en_ligne": "reseaux_sociaux_porte_voix",
        "strategie_communication": "reseaux_sociaux_cible",
    },
    "assistance_virtuelle": {
        "saisie_donnees": "base_donnees",
        "emails_agenda": "assistance_virtuelle_agenda",
        "transcription": "onde_sonore",
        "recherches_en_ligne": "loupe",
    },
    "traduction": {
        "documents": "page_traduction",
        "sites_applications": "traduction_globe",
        "interpretariat_video": "traduction_appel_video",
    },
    "comptabilite": {
        "tenue_comptes": "livre_comptes",
        "paie": "billets",
        "declarations_fiscales": "page_pourcent",
        "etats_financiers": "comptabilite_graphique",
    },
    "cours_en_ligne": {
        "soutien_scolaire": "cours_en_ligne_livre",
        "preparation_exetat": "diplome",
        "langues": "bulle_abc",
        "informatique_base": "informatique_ecran",
    },
    "plans_et_dessin_technique": {
        "plans_maison": "plans_et_dessin_technique_plan",
        "dessin_assiste": "plans_et_dessin_technique_compas",
        "vues_3d": "plans_et_dessin_technique_maison_3d",
    },
    "solaire_et_groupes": {
        "panneaux_solaires": "solaire_et_groupes_panneau",
        "batteries_regulateurs": "batterie_solaire",
        "groupes_electrogenes": "solaire_et_groupes_groupe",
    },
    "soudure_et_ferronnerie": {
        "portails_grilles": "soudure_et_ferronnerie_portail",
        "portes_fenetres_metal": "soudure_et_ferronnerie_grille",
        "reparations_soudure": "soudure_et_ferronnerie_chalumeau",
    },
    "desinsectisation": {
        "cafards_insectes": "desinsectisation_cafard",
        "rats_souris": "desinsectisation_souris",
        "moustiques": "moustique",
        "termites": "termite",
    },
    "tv_antennes_cameras": {
        "pose_tv": "tv_murale",
        "antenne_decodeur": "tv_antennes_cameras_parabole",
        "cameras_surveillance": "tv_antennes_cameras_camera",
        "interphone": "tv_antennes_cameras_interphone",
    },
    "vitrerie_et_aluminium": {
        "remplacement_vitres": "vitrerie_et_aluminium_vitre",
        "menuiserie_aluminium": "vitrerie_et_aluminium_porte_coulissante",
        "miroirs": "vitrerie_et_aluminium_miroir",
    },
    "reparation_telephones": {
        "ecran": "reparation_telephones_ecran_fissure",
        "batterie_charge": "reparation_telephones_batterie",
        "logiciel": "telephone_engrenage",
    },
    "mecanique_auto_moto": {
        "vidange_entretien": "mecanique_auto_moto_bidon",
        "diagnostic_panne": "mecanique_auto_moto_cle",
        "batterie_demarrage": "batterie_voiture",
    },
    "esthetique_et_ongles": {
        "manucure_pedicure": "main_ongles",
        "pose_ongles": "faux_ongles",
        "maquillage": "esthetique_et_ongles_rouge_a_levres",
    },
    "cuisine_a_domicile": {
        "cuisinier_evenement": "toque_chef",
        "repas_semaine": "assiette_couverts",
    },
}

for _service, _codes in LISTE.items():
    for _code, _objet in _codes.items():
        seule(f"specialite_3d_{_service}_{_code}", _objet)
