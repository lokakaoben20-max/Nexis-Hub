"""Pictogrammes 3D des services : une seule icône par service (décision de
Ben du 2 janvier 2027), l'objet que tout le monde reconnaît au premier coup
d'œil. Aucune icône ne change ni ne défile dans les apps."""
import math

from catalogue import icone
from volume import POLICE_CJK, Scene, anneau_arc, cercle, etoile, goutte, rect

# ---------- petits assemblages réutilisés (aussi par les spécialités) ----------


def ecran(s, w, h, d=0.16, loc=(0, 0, 0), cadre="D", vitre="S", bord=0.1, r=0.14):
    """Écran : cadre arrondi et vitre posée devant. Renvoie le devant de la vitre."""
    x, y, z = loc
    s.pave(w, h, d, (x, y, z), c=cadre, r=r)
    s.pave(w - 2 * bord, h - 2 * bord, 0.04, (x, y - d / 2 - 0.005, z), c=vitre, r=max(0.02, r - bord))
    return y - d / 2 - 0.03


def lignes(s, x0, x1, zs, y, c="W", ep=0.07):
    for z in zs:
        s.baton((x0, y, z), (x1, y, z), ep / 2, c)


def page(s, w=1.2, h=1.55, loc=(0, 0, 0), c="W", coin=0.3, ep=0.1):
    """Feuille au coin plié. Renvoie le devant de la feuille."""
    x, y, z = loc
    pts = [(-w / 2, -h / 2), (w / 2, -h / 2), (w / 2, h / 2 - coin), (w / 2 - coin, h / 2), (-w / 2, h / 2)]
    s.plaque([(px + x, pz + z) for px, pz in pts], ep, (0, y, 0), c=c, biseau=0.035)
    s.plaque([(x + w / 2 - coin, z + h / 2), (x + w / 2 - coin, z + h / 2 - coin), (x + w / 2, z + h / 2 - coin)],
             ep * 0.6, (0, y - ep * 0.55, 0), c="S", biseau=0.02)
    return y - ep / 2


def etincelle(s, x, z, taille=0.22, y=-0.2, c="W", ep=0.08):
    """Petite étoile à quatre branches (propre, brillant, nouveau)."""
    s.plaque(etoile(taille, taille * 0.28, 4, 90, x, z), ep, (0, y, 0), c=c, biseau=0.025)


def voiture(s, c="B"):
    """Petite voiture vue de trois quarts : caisse, cabine vitrée, roues."""
    s.plaque([(-1.15, -0.25), (1.15, -0.25), (1.18, 0.12), (0.62, 0.22), (0.3, 0.6), (-0.55, 0.6), (-0.85, 0.22), (-1.15, 0.15)],
             0.95, (0, 0, 0), c=c, biseau=0.16)
    for xs in ((-0.67, -0.12), (-0.02, 0.5)):
        pts = [(xs[0], 0.24), (xs[1], 0.24), (xs[1] - (0.12 if xs[1] > 0.3 else 0), 0.52), (xs[0] + (0.12 if xs[0] < -0.5 else 0), 0.52)]
        s.plaque(pts, 0.04, (0, -0.49, 0), c="S", biseau=0.015)
    s.pave(0.2, 0.1, 0.04, (1.1, -0.48, 0.02), c="L", r=0.03)   # phare
    for x in (-0.68, 0.68):
        s.cyl(0.3, 0.3, (x, -0.38, -0.27), (90, 0, 0), "D", 0.08)
        s.cyl(0.14, 0.32, (x, -0.38, -0.27), (90, 0, 0), "S", 0.03)


# ---------- les 32 services ----------


@icone("service_3d_plomberie")
def _():
    """Robinet au mur, une goutte qui tombe."""
    s = Scene("face")
    s.cyl(0.36, 0.16, (-0.98, 0, 0.42), (0, 90, 0), "B", 0.05)          # rosace au mur
    s.baton((-0.92, 0, 0.42), (0.2, 0, 0.42), 0.19, "D")                # corps
    s.cyl(0.25, 0.42, (-0.35, 0, 0.62), (0, 0, 0), "D", 0.08)            # tête du robinet
    s.cyl(0.08, 0.24, (-0.35, 0, 0.92), (0, 0, 0), "B", 0.03)
    s.baton((-0.72, 0, 1.05), (0.02, 0, 1.05), 0.085, "M")               # croisillon
    s.baton((-0.35, -0.37, 1.05), (-0.35, 0.37, 1.05), 0.085, "M")
    s.boule(0.12, (-0.35, 0, 1.06), c="B")
    s.tube([(0.15, 0, 0.42), (0.55, 0, 0.42), (0.78, 0, 0.25), (0.8, 0, -0.08)], 0.17, "D")   # bec
    s.cyl(0.2, 0.1, (0.8, 0, -0.12), c="B", biseau=0.03)
    s.plaque([(x * 0.42 + 0.8, z * 0.42 - 0.75) for x, z in goutte()], 0.3, c="M", biseau=0.1)
    return s


@icone("service_3d_electricite")
def _():
    """Éclair bien épais."""
    s = Scene("face")
    s.plaque([(-0.12, 1.15), (0.62, 1.15), (0.18, 0.2), (0.68, 0.2), (-0.42, -1.2), (-0.06, -0.12), (-0.55, -0.12)],
             0.42, c="D", biseau=0.11)
    return s


@icone("service_3d_climatisation")
def _():
    """Climatiseur mural qui souffle de l'air froid."""
    s = Scene("face")
    s.pave(2.3, 0.78, 0.55, (0, 0, 0.55), c="D", r=0.26)
    s.pave(2.0, 0.08, 0.06, (0, -0.29, 0.28), c="S", r=0.03)             # volet de sortie
    s.pave(0.34, 0.16, 0.04, (0.72, -0.29, 0.72), c="B", r=0.05)         # affichage
    s.boule(0.045, (0.98, -0.29, 0.72), c="W")
    s.plaque(etoile(0.2, 0.05, 6, 90, -0.75, 0.68), 0.05, (0, -0.29, 0), c="W", biseau=0.015)   # flocon
    for k, x in enumerate((-0.6, 0.0, 0.6)):
        pts = [(x + 0.12 * math.sin(i * 0.9), -0.3, 0.12 - i * 0.22) for i in range(6)]
        s.tube(pts, 0.065, "M" if k != 1 else "B")
    return s


@icone("service_3d_informatique")
def _():
    """Ordinateur portable ouvert, clavier entier sur sa base."""
    s = Scene("dessus")
    s.pave(2.1, 0.12, 1.4, (0, -0.42, -0.55), c="B", r=0.08)             # base
    for i in range(3):
        for j in range(7):
            s.pave(0.2, 0.04, 0.16, (-0.72 + j * 0.24, -0.85 + i * 0.23, -0.47), c="L", r=0.04)
    s.pave(0.6, 0.04, 0.2, (0, -1.0, -0.5), c="M", r=0.05)               # pavé tactile
    s.pave(2.1, 1.35, 0.1, (0, 0.32, 0.12), rot=(-12, 0, 0), c="D", r=0.1)   # écran
    s.pave(1.86, 1.1, 0.02, (0, 0.25, 0.13), rot=(-12, 0, 0), c="S", r=0.05)
    return s


@icone("service_3d_graphisme")
def _():
    """Plume de dessin qui trace une courbe (l'outil « plume » des graphistes)."""
    s = Scene("face")
    k = 1.35
    nib = [(0, -0.15), (0.45, 0.45), (0.3, 0.95), (-0.3, 0.95), (-0.45, 0.45)]
    s.plaque([(x * k, z * k + 0.05) for x, z in nib], 0.34, c="D", biseau=0.09,
             trous=[cercle(0.13, 0, 0.62, n=32)])
    s.pave(0.86, 0.38, 0.34, (0, 0, 1.52), c="B", r=0.12)
    s.baton((0, -0.19, 0.48), (0, -0.19, -0.08), 0.035, "L")
    y = -0.05
    s.tube([(-0.95, y, -0.45), (-0.5, y, 0.05), (0.2, y, -0.85), (0.95, y, -0.35)], 0.075, "M")
    for x, z in ((-0.95, -0.45), (0.95, -0.35)):
        s.pave(0.26, 0.26, 0.26, (x, y, z), c="B", r=0.05)
    return s


@icone("service_3d_coiffure")
def _():
    """Ciseaux de coiffeur ouverts, avec l'appui pour le petit doigt."""
    s = Scene("face")
    piv = (0.0, 0.1)
    for sgn, c_anneau, y in ((-1, "D", -0.08), (1, "B", 0.08)):
        tip = (sgn * -0.5, 1.35)
        anneau = (sgn * 0.52, -0.78)
        # lame : large au pivot, fine à la pointe
        s.plaque([(piv[0] + sgn * 0.2, piv[1] - 0.16), (tip[0] + sgn * 0.03, tip[1]), (tip[0] - sgn * 0.08, tip[1] - 0.05),
                  (piv[0] - sgn * 0.18, piv[1] + 0.14)], 0.14, (0, y, 0), c="M", biseau=0.04)
        s.baton((piv[0], y, piv[1]), (anneau[0] - sgn * 0.1, y, anneau[1] + 0.28), 0.12, c_anneau)
        s.plaque(cercle(0.36, *anneau), 0.2, (0, y, 0), c=c_anneau, biseau=0.07, trous=[cercle(0.2, *anneau, n=40)])
        if sgn == 1:   # appui du petit doigt
            s.tube([(anneau[0] + 0.2, y, anneau[1] - 0.22), (anneau[0] + 0.38, y, anneau[1] - 0.45), (anneau[0] + 0.3, y, anneau[1] - 0.6)], 0.05, c_anneau)
    s.cyl(0.11, 0.36, (piv[0], 0, piv[1]), (90, 0, 0), "M", 0.03)
    return s


@icone("service_3d_nettoyage")
def _():
    """Vaporisateur de produit ménager et petites étincelles de propre."""
    s = Scene("face")
    s.plaque([(-0.45, -1.2), (0.45, -1.2), (0.5, -0.2), (0.32, 0.25), (-0.32, 0.25), (-0.5, -0.2)], 0.8, c="D", biseau=0.2)
    s.pave(0.62, 0.55, 0.04, (0, -0.42, -0.6), c="S", r=0.1)             # étiquette
    s.cyl(0.24, 0.2, (0, 0, 0.35), c="B", biseau=0.05)                   # col
    s.plaque([(-0.38, 0.45), (0.38, 0.45), (0.75, 0.62), (0.8, 0.85), (-0.2, 0.85), (-0.38, 0.7)], 0.5, c="B", biseau=0.12)
    s.plaque([(-0.05, 0.42), (0.18, 0.42), (0.1, 0.05), (-0.02, 0.05)], 0.22, c="M", biseau=0.05)   # gâchette
    s.cyl(0.08, 0.16, (0.86, 0, 0.74), (0, 90, 0), "M", 0.03)            # buse
    etincelle(s, 1.2, 0.95, 0.3, -0.1, "M")
    etincelle(s, 1.05, 0.35, 0.18, -0.1, "B")
    return s


@icone("service_3d_jardinage")
def _():
    """Arrosoir qui verse quelques gouttes."""
    s = Scene("face")
    s.cyl(0.66, 1.05, (-0.3, 0, -0.35), c="D", biseau=0.1, r2=0.56)
    s.cyl(0.5, 0.08, (-0.3, 0, 0.2), c="B", biseau=0.03)
    s.tore(0.5, 0.1, (-0.35, 0, 0.18), (90, 0, 0), "B", arc=180)         # anse
    s.tube([(0.25, 0, -0.7), (0.75, 0, -0.2), (1.15, 0, 0.42)], 0.14, "B")   # bec
    s.cyl(0.16, 0.26, (1.22, 0, 0.52), (0, 35, 0), "M", 0.05, r2=0.3)    # pomme
    for x, z, t in ((1.55, 0.2, 0.2), (1.7, -0.2, 0.17), (1.5, -0.45, 0.15)):
        s.plaque([(px * t + x, pz * t + z) for px, pz in goutte()], 0.12, c="M", biseau=0.04)
    return s


@icone("service_3d_autre")
def _():
    """Trois carrés et un plus : les autres services."""
    s = Scene("face")
    for x, z in ((-0.55, 0.55), (0.55, 0.55), (-0.55, -0.55)):
        s.pave(0.9, 0.9, 0.3, (x, 0, z), c="D", r=0.22)
    s.pave(0.9, 0.9, 0.3, (0.55, 0, -0.55), c="M", r=0.22)
    s.baton((0.35, -0.17, -0.55), (0.75, -0.17, -0.55), 0.07, "W")
    s.baton((0.55, -0.17, -0.35), (0.55, -0.17, -0.75), 0.07, "W")
    return s


@icone("service_3d_peinture")
def _():
    """Rouleau de peinture."""
    s = Scene("profil")
    s.cyl(0.36, 1.5, (0.05, 0, 0.6), (0, 90, 0), "D", 0.12)             # manchon
    s.cyl(0.12, 1.62, (0.05, 0, 0.6), (0, 90, 0), "B", 0.03)
    s.tube([(0.85, 0, 0.6), (1.0, 0, 0.6), (1.0, 0, 0.05), (0.15, 0, -0.15), (0.15, 0, -0.35)], 0.06, "B", lisse=False)
    s.cyl(0.15, 0.85, (0.15, 0, -0.8), c="M", biseau=0.06)               # poignée
    s.cyl(0.17, 0.08, (0.15, 0, -0.38), c="B", biseau=0.02)
    return s


@icone("service_3d_demenagement")
def _():
    """Camion de déménagement et un carton."""
    s = Scene("profil")
    s.pave(1.7, 1.25, 1.05, (-0.45, 0, 0.25), c="D", r=0.12)
    s.plaque([(0.45, -0.38), (1.3, -0.38), (1.3, 0.12), (1.05, 0.58), (0.45, 0.58)], 1.0, (0, 0, 0), c="B", biseau=0.12)
    s.plaque([(0.78, 0.15), (1.2, 0.15), (1.03, 0.5), (0.78, 0.5)], 0.04, (0, -0.51, 0), c="S", biseau=0.015)
    for x in (-0.85, 0.85):
        s.cyl(0.28, 0.26, (x, -0.4, -0.45), (90, 0, 0), "D", 0.07)
        s.cyl(0.12, 0.28, (x, -0.4, -0.45), (90, 0, 0), "S", 0.03)
    # carton en avant
    s.boite((0.8, 0.7, 0.62), (-0.55, -0.95, -0.42), c="M", biseau=0.04)
    s.boite((0.16, 0.72, 0.64), (-0.55, -0.95, -0.42), c="S", biseau=0.02)
    return s


@icone("service_3d_bureautique")
def _():
    """Dossier de bureau d'où dépassent des feuilles."""
    s = Scene("face")
    s.plaque([(-1.1, -0.8), (1.1, -0.8), (1.1, 0.6), (-0.1, 0.6), (-0.3, 0.85), (-1.1, 0.85)], 0.3, (0, 0.12, 0), c="D", biseau=0.08)
    s.plaque(rect(1.6, 1.3, 0.08, -0.05, 0.2), 0.05, (0, -0.06, 0), c="W", biseau=0.02)
    s.plaque(rect(1.5, 1.2, 0.08, 0.12, 0.08), 0.05, (0, -0.1, 0), c="L", biseau=0.02)
    s.plaque([(-1.15, -0.85), (1.15, -0.85), (1.22, 0.3), (-1.05, 0.3)], 0.22, (0, -0.24, 0), c="B", biseau=0.08)
    s.pave(0.55, 0.14, 0.04, (0, -0.37, -0.1), c="M", r=0.05)
    return s


@icone("service_3d_creation_web")
def _():
    """Fenêtre de navigateur avec le signe du code </>."""
    s = Scene("face")
    s.pave(2.2, 1.7, 0.2, (0, 0, 0), c="D", r=0.18)
    s.pave(2.0, 1.2, 0.04, (0, -0.11, -0.16), c="B", r=0.08)
    for k in range(3):
        s.boule(0.065, (-0.85 + k * 0.2, -0.12, 0.62), c="W" if k else "M")
    s.pave(1.05, 0.14, 0.04, (0.35, -0.12, 0.62), c="M", r=0.06)
    y = -0.16
    s.tube([(-0.32, y, 0.15), (-0.72, y, -0.17), (-0.32, y, -0.49)], 0.085, "W", lisse=False)
    s.tube([(0.32, y, 0.15), (0.72, y, -0.17), (0.32, y, -0.49)], 0.085, "W", lisse=False)
    s.baton((0.14, y, 0.18), (-0.14, y, -0.52), 0.085, "M")
    for x, z in ((-0.32, 0.15), (-0.72, -0.17), (-0.32, -0.49), (0.32, 0.15), (0.72, -0.17), (0.32, -0.49)):
        s.boule(0.085, (x, y, z), c="W")
    return s


@icone("service_3d_electromenager")
def _():
    """Machine à laver, hublot et boutons."""
    s = Scene("face")
    s.pave(1.7, 2.0, 1.2, (0, 0, 0), c="D", r=0.16)
    s.pave(1.7, 0.42, 1.22, (0, 0, 0.79), c="B", r=0.16)
    s.pave(0.6, 0.16, 0.04, (-0.35, -0.62, 0.79), c="S", r=0.05)
    for x in (0.35, 0.6):
        s.cyl(0.08, 0.08, (x, -0.62, 0.79), (90, 0, 0), "W", 0.02)
    s.cyl(0.6, 0.1, (0, -0.62, -0.2), (90, 0, 0), "M", 0.04)
    s.cyl(0.46, 0.06, (0, -0.68, -0.2), (90, 0, 0), "S", 0.02)
    s.plaque(anneau_arc(0.38, 0.3, 110, 160, cx=0, cy=-0.2), 0.03, (0, -0.72, 0), c="W", biseau=0.01)
    return s


@icone("service_3d_montage_et_petites_reparations")
def _():
    """Marteau et tournevis croisés."""
    s = Scene("face")
    # tournevis, de bas à gauche vers haut à droite
    s.baton((-0.95, 0.1, -0.95), (-0.35, 0.1, -0.35), 0.2, "B")
    s.cyl(0.2, 0.1, (-0.3, 0.1, -0.3), (0, 45, 0), "M", 0.03)
    s.baton((-0.3, 0.1, -0.3), (0.82, 0.1, 0.82), 0.065, "L")
    s.boite((0.1, 0.12, 0.3), (0.9, 0.1, 0.9), (0, 45, 0), c="L", biseau=0.02)
    # marteau, tête en haut à gauche, manche vers le bas à droite
    c45, s45 = math.cos(math.radians(45)), math.sin(math.radians(45))
    tete = (-0.55, 0.55)

    def tourne(x, z):
        return (tete[0] + x * c45 - z * s45, tete[1] + x * s45 + z * c45)
    forme = [(0.58, 0.22), (0.58, -0.22), (0.15, -0.22), (0.02, -0.14), (-0.35, -0.12), (-0.68, -0.26), (-0.55, 0.02), (-0.22, 0.18), (0.12, 0.22)]
    s.plaque([tourne(x, z) for x, z in forme], 0.42, (0, -0.2, 0), c="D", biseau=0.07)
    bout = tourne(0.0, -1.55)
    s.baton((tete[0], -0.2, tete[1]), (bout[0], -0.2, bout[1]), 0.11, "M")
    return s


@icone("service_3d_montage_et_sous_titrage")
def _():
    """Clap de cinéma."""
    s = Scene("face")
    s.pave(2.0, 1.35, 0.3, (0, 0, -0.35), c="D", r=0.12)
    lignes(s, -0.7, 0.7, (-0.25, -0.55), -0.18, "S", 0.1)
    # barre ouverte, rayée
    s.plaque([(-1.0, 0.38), (1.0, 0.78), (0.98, 1.08), (-1.02, 0.68)], 0.3, c="B", biseau=0.05)
    for i in range(4):
        x = -0.75 + i * 0.5
        z = 0.38 + (x + 1.0) * 0.2
        s.plaque([(x, z + 0.04), (x + 0.22, z + 0.08), (x + 0.36, z + 0.38), (x + 0.14, z + 0.34)], 0.06, (0, -0.17, 0), c="W", biseau=0.01)
    s.cyl(0.08, 0.34, (-0.95, 0, 0.42), (90, 0, 0), "M", 0.02)
    return s


@icone("service_3d_redaction_et_correction")
def _():
    """Feuille écrite et crayon posé dessus."""
    s = Scene("face")
    y = page(s, 1.4, 1.8, (-0.15, 0, 0), c="D", coin=0.35)
    lignes(s, -0.6, 0.25, (0.45, 0.18, -0.09, -0.36), y - 0.02, "W", 0.09)
    # crayon en biais
    a, b = (1.05, -0.4, 0.75), (0.05, -0.4, -0.55)
    s.baton(a, (0.3, -0.4, -0.22), 0.13, "M")
    s.cyl(0.13, 0.16, (0.99, -0.4, 0.67), (0, 37, 0), "S", 0.03)        # gomme
    s.cyl(0.13, 0.36, (0.18, -0.4, -0.38), (0, 37, 0), "L", 0.0, r2=0.03)   # pointe taillée
    s.boule(0.035, b, c="D")
    return s


@icone("service_3d_reseaux_sociaux")
def _():
    """Pouce levé « j'aime » : main dessinée d'un seul tenant, doigts repliés."""
    s = Scene("face")
    s.pave(0.36, 1.25, 0.5, (-0.86, 0, -0.32), c="B", r=0.1)              # manchette
    main = [(-0.6, -0.95), (0.2, -0.95), (0.25, 0.32), (0.16, 0.55), (0.22, 0.95),
            (0.12, 1.22), (-0.1, 1.3), (-0.3, 1.18), (-0.34, 0.9), (-0.45, 0.6), (-0.6, 0.36)]
    s.plaque(main, 0.55, (0, 0, 0), c="D", biseau=0.16)
    for k, z in enumerate((0.14, -0.19, -0.52, -0.82)):            # quatre doigts repliés
        w = 0.82 - k * 0.07
        s.pave(w, 0.29, 0.56, (w / 2 - 0.05, -0.03, z), c="B" if k % 2 else "D", r=0.14)
    return s


@icone("service_3d_assistance_virtuelle")
def _():
    """Casque avec micro."""
    s = Scene("face")
    s.tore(0.98, 0.12, (0, 0, 0.1), (90, 0, 0), "D", arc=180)
    s.tore(0.98, 0.07, (0, -0.06, 0.1), (90, 0, 0), "M", arc=180)
    for sx in (-1, 1):
        s.cyl(0.46, 0.38, (sx * 1.0, 0, -0.12), (0, 90, 0), "D", 0.12)
        s.cyl(0.36, 0.16, (sx * 0.78, 0, -0.12), (0, 90, 0), "M", 0.06)
    s.tube([(-1.02, -0.22, -0.5), (-0.9, -0.6, -0.88), (-0.35, -0.75, -0.98)], 0.055, "B")
    s.boule(0.16, (-0.24, -0.76, -0.98), ech=(1.3, 1, 1), c="M")
    return s


@icone("service_3d_traduction")
def _():
    """Deux bulles de dialogue, « A » et « 文 » : d'une langue à l'autre."""
    s = Scene("face")
    s.plaque(rect(1.3, 1.0, 0.3, -0.42, 0.42) + [], 0.3, (0, 0.2, 0), c="D", biseau=0.08)
    s.plaque([(-0.85, 0.02), (-0.55, 0.02), (-0.95, -0.28)], 0.3, (0, 0.2, 0), c="D", biseau=0.06)
    s.texte("A", 0.78, 0.1, (-0.42, 0.0, 0.42), c="W")
    s.plaque(rect(1.3, 1.0, 0.3, 0.45, -0.38), 0.3, (0, -0.25, 0), c="M", biseau=0.08)
    s.plaque([(0.75, -0.78), (1.05, -0.78), (1.12, -1.08)], 0.3, (0, -0.25, 0), c="M", biseau=0.06)
    s.texte("文", 0.72, 0.1, (0.45, -0.45, -0.38), c="W", police=POLICE_CJK)
    return s


@icone("service_3d_comptabilite")
def _():
    """Calculatrice."""
    s = Scene("face")
    s.pave(1.45, 2.0, 0.3, (0, 0, 0), c="D", r=0.2)
    s.pave(1.1, 0.42, 0.05, (0, -0.16, 0.6), c="S", r=0.06)
    for i in range(4):
        for j in range(3):
            c = "M" if (j == 2 and i >= 2) else "W"
            s.pave(0.28, 0.24, 0.08, (-0.38 + j * 0.38, -0.17, 0.1 - i * 0.3), c=c, r=0.06)
    return s


@icone("service_3d_cours_en_ligne")
def _():
    """Toque de diplômé et son pompon."""
    s = Scene("dessus")
    s.cyl(0.62, 0.55, (0, 0, -0.35), c="B", biseau=0.06, r2=0.7)
    s.boite((1.75, 1.75, 0.12), (0, 0, 0.05), (0, 0, 45), c="D", biseau=0.04)
    s.cyl(0.11, 0.08, (0, 0, 0.14), c="M", biseau=0.02)
    s.tube([(0, 0, 0.16), (0.55, -0.55, 0.12), (0.92, -0.2, 0.0), (0.98, -0.2, -0.5)], 0.035, "M")
    s.cyl(0.08, 0.3, (0.98, -0.2, -0.62), c="M", biseau=0.02, r2=0.14)
    return s


@icone("service_3d_plans_et_dessin_technique")
def _():
    """Plan d'architecte roulé en haut, une équerre posée dessus."""
    s = Scene("face")
    s.pave(1.9, 1.75, 0.06, (0, 0, -0.15), c="D", r=0.04)
    s.cyl(0.18, 2.0, (0, -0.1, 0.78), (0, 90, 0), "B", 0.05)
    y = -0.05
    s.tube([(-0.7, y, 0.4), (0.15, y, 0.4), (0.15, y, -0.1), (0.7, y, -0.1), (0.7, y, -0.85), (-0.7, y, -0.85), (-0.7, y, 0.4)], 0.035, "W", lisse=False)
    s.tube([(-0.7, y, -0.25), (-0.15, y, -0.25), (-0.15, y, -0.85)], 0.03, "L", lisse=False)
    s.plaque([(-0.2, -1.05), (0.95, -1.05), (-0.2, 0.1)], 0.08, (0, -0.15, 0), c="M", biseau=0.02,
             trous=[[(-0.02, -0.87), (0.5, -0.87), (-0.02, -0.35)]])
    return s


@icone("service_3d_solaire_et_groupes")
def _():
    """Panneau solaire sous le soleil."""
    s = Scene("face")
    s.boite((1.9, 0.08, 1.2), (0.1, 0, -0.15), (-35, 0, 0), c="D", biseau=0.03)
    for i in range(3):
        for j in range(4):
            s.boite((0.4, 0.02, 0.33), (0.1 - 0.69 + j * 0.46, -0.05 - (i - 1) * 0.22, -0.15 - (i - 1) * 0.32),
                    (-35, 0, 0), c="B", biseau=0.01)
    s.baton((0.1, 0.35, -0.5), (0.1, 0.35, -1.1), 0.08, "M")
    s.pave(0.8, 0.1, 0.3, (0.1, 0.35, -1.12), c="M", r=0.04)
    s.boule(0.32, (-0.95, -0.1, 0.85), c="M")
    for k in range(8):
        a = math.radians(k * 45)
        s.baton((-0.95 + 0.44 * math.cos(a), -0.1, 0.85 + 0.44 * math.sin(a)),
                (-0.95 + 0.6 * math.cos(a), -0.1, 0.85 + 0.6 * math.sin(a)), 0.045, "M")
    return s


@icone("service_3d_soudure_et_ferronnerie")
def _():
    """Masque de soudeur, visière sombre, et une gerbe d'étincelles."""
    s = Scene("face")
    coque = [(-0.82, 0.95), (0.82, 0.95), (1.0, 0.25), (0.78, -0.7), (0.0, -1.12), (-0.78, -0.7), (-1.0, 0.25)]
    s.plaque(coque, 0.55, (0, 0, 0), c="B", biseau=0.14)
    s.pave(1.15, 0.52, 0.14, (0, -0.3, 0.28), c="M", r=0.08)             # cadre de visière
    s.pave(0.95, 0.36, 0.06, (0, -0.38, 0.28), c="D", r=0.05)            # verre teinté
    s.baton((-0.35, -0.42, 0.38), (-0.12, -0.42, 0.18), 0.025, "W")      # reflet
    for sx in (-1, 1):
        s.cyl(0.17, 0.16, (sx * 1.0, 0, 0.25), (0, 90, 0), "M", 0.05)   # molettes du serre-tête
    etincelle(s, 1.1, -0.85, 0.42, -0.35, "M")
    for x, z, t in ((0.7, -1.2, 0.2), (1.45, -0.45, 0.18), (1.5, -1.2, 0.15)):
        etincelle(s, x, z, t, -0.35, "B")
    return s


@icone("service_3d_desinsectisation")
def _():
    """Cafard barré : plus d'insectes."""
    s = Scene("face")
    s.boule(0.62, (0, 0.05, -0.05), ech=(0.62, 0.28, 1.0), c="B")       # corps
    s.boule(0.24, (0, 0.0, 0.62), ech=(0.9, 0.6, 0.8), c="B")            # tête
    s.baton((0, -0.16, 0.5), (0, -0.16, -0.6), 0.02, "D")
    for sx in (-1, 1):
        s.tube([(sx * 0.08, 0, 0.78), (sx * 0.35, 0, 1.0), (sx * 0.5, 0, 1.15)], 0.025, "B")
        for z, dz in ((0.25, 0.25), (-0.05, 0.0), (-0.35, -0.25)):
            s.tube([(sx * 0.3, 0, z), (sx * 0.58, 0, z + dz * 0.5), (sx * 0.75, 0, z + dz - 0.1)], 0.035, "B")
    s.plaque(anneau_arc(1.2, 0.98, 0, 360, n=96), 0.18, (0, -0.3, 0), c="D", biseau=0.05)
    s.plaque([(-0.78, 0.92), (-0.92, 0.78), (0.78, -0.92), (0.92, -0.78)], 0.18, (0, -0.3, 0), c="D", biseau=0.05)
    return s


@icone("service_3d_tv_antennes_cameras")
def _():
    """Téléviseur à écran plat."""
    s = Scene("face")
    y = ecran(s, 2.3, 1.45, 0.14, (0, 0, 0.15), "D", "S", 0.08, 0.1)
    s.plaque([(-0.14, 0.34), (-0.14, -0.2), (0.3, 0.07)], 0.04, (0, y, 0.15), c="W", biseau=0.015)
    s.cyl(0.08, 0.3, (0, 0.05, -0.75), c="B", biseau=0.02)
    s.pave(0.9, 0.08, 0.35, (0, 0.05, -0.92), c="B", r=0.04)
    s.baton((-0.35, 0.05, 0.9), (-0.7, 0.05, 1.35), 0.03, "M")           # antenne
    s.baton((0.35, 0.05, 0.9), (0.7, 0.05, 1.35), 0.03, "M")
    s.boule(0.06, (-0.7, 0.05, 1.35), c="M")
    s.boule(0.06, (0.7, 0.05, 1.35), c="M")
    return s


@icone("service_3d_vitrerie_et_aluminium")
def _():
    """Fenêtre en aluminium : deux vitres qui brillent."""
    s = Scene("face")
    s.plaque(rect(1.9, 2.1, 0.08), 0.22, c="D", biseau=0.04,
             trous=[rect(0.75, 1.85, 0.03, -0.44, 0), rect(0.75, 1.85, 0.03, 0.44, 0)])
    for x in (-0.44, 0.44):
        s.pave(0.75, 1.85, 0.04, (x, 0.02, 0), c="S", r=0.03)
        s.plaque([(x - 0.3, 0.3), (x - 0.15, 0.3), (x + 0.2, 0.85), (x + 0.05, 0.85)], 0.02, (0, -0.02, 0), c="W", biseau=0.005)
        s.plaque([(x - 0.3, -0.05), (x - 0.22, -0.05), (x + 0.02, 0.32), (x - 0.06, 0.32)], 0.02, (0, -0.02, 0), c="W", biseau=0.005)
    s.pave(2.15, 0.16, 0.4, (0, -0.1, -1.1), c="B", r=0.05)
    s.pave(0.06, 0.3, 0.08, (0.02, -0.14, 0.0), c="M", r=0.02)
    return s


@icone("service_3d_reparation_telephones")
def _():
    """Smartphone avec une clé de réparateur sur l'écran."""
    s = Scene("face")
    s.pave(1.25, 2.2, 0.22, (0, 0, 0), c="D", r=0.24)
    y = -0.13
    s.pave(1.05, 1.9, 0.04, (0, y + 0.02, 0), c="S", r=0.14)
    s.pave(0.3, 0.06, 0.03, (0, y, 0.98), c="D", r=0.03)                 # écouteur
    # clé plate blanche posée sur l'écran, en biais
    yk = y - 0.06
    s.baton((-0.28, yk, -0.5), (0.16, yk, 0.2), 0.085, "W")
    s.plaque(anneau_arc(0.27, 0.13, 95, 355, cx=0.26, cy=0.36), 0.08, (0, yk, 0), c="W", biseau=0.02)
    s.plaque(cercle(0.15, -0.33, -0.58, n=40), 0.08, (0, yk, 0), c="W", biseau=0.02)
    return s


@icone("service_3d_mecanique_auto_moto")
def _():
    """Voiture, vue de trois quarts."""
    s = Scene("profil")
    voiture(s, "B")
    return s


@icone("service_3d_esthetique_et_ongles")
def _():
    """Flacon de vernis à ongles."""
    s = Scene("face")
    s.pave(1.15, 1.0, 1.0, (0, 0, -0.55), c="D", r=0.32)
    s.pave(0.55, 0.5, 0.04, (0, -0.51, -0.55), c="M", r=0.12)
    s.cyl(0.28, 0.14, (0, 0, 0.0), c="B", biseau=0.04)
    s.cyl(0.26, 1.15, (0, 0, 0.62), c="B", biseau=0.1, r2=0.2)
    s.pave(0.06, 0.75, 0.04, (-0.12, -0.22, 0.62), c="M", r=0.02)
    return s


@icone("service_3d_cuisine_a_domicile")
def _():
    """Marmite fumante avec son couvercle."""
    s = Scene("face")
    s.cyl(0.95, 1.0, (0, 0, -0.35), c="D", biseau=0.1)
    s.cyl(0.98, 0.1, (0, 0, 0.18), c="B", biseau=0.03)
    s.cyl(0.9, 0.24, (0, 0, 0.32), c="B", biseau=0.1, r2=0.62)
    s.boule(0.15, (0, 0, 0.52), ech=(1, 1, 0.7), c="M")
    for sx in (-1, 1):
        s.baton((sx * 0.95, 0, -0.05), (sx * 1.3, 0, -0.05), 0.1, "B")
    for k, x in enumerate((-0.42, 0.0, 0.42)):
        pts = [(x + 0.1 * math.sin(i * 1.4 + k), 0.0, 0.75 + i * 0.16) for i in range(5)]
        s.tube(pts, 0.055, "M")
    return s
