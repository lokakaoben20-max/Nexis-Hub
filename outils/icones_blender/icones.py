"""Pictogrammes des services complémentaires, dessinés pour Blender (bpy).

    pip install bpy==5.0.1 pillow   # Python 3.11
    python outils/icones_blender/icones.py -- <dossier de sortie> [nom ...]

Puis copier les PNG dans drawable-nodpi et Pictogrammes.xcassets et lancer
outils/pictogrammes_ronds.py.
"""
import math
import os
import sys
sys.path.insert(0, os.path.dirname(__file__))
from dessin import Icone, carre, rendre

ICONES = {}
def icone(nom):
    def deco(f):
        ICONES[nom] = f
        return f
    return deco

# ---------- Bureautique ----------
@icone("bureautique_document")
def _(i):
    i.rrect(56,34,136,158,10,"D")
    i.poly([(112,32),(140,32),(140,60)], "T")
    i.poly([(112,34),(112,52),(118,58),(136,58)], "M")
    for y, x1 in ((84,120),(102,120),(120,120),(138,104)):
        i.line([(74,y),(x1,y)], 8, "L")

@icone("bureautique_tableur")
def _(i):
    i.rrect(38,44,154,148,12,"D")
    i.rrect(48,54,144,72,4,"M")
    for r in range(3):
        for c in range(3):
            x0 = 48 + c*33; y0 = 80 + r*22
            i.rrect(x0,y0,x0+30,y0+18,3,"L")

@icone("bureautique_dossier")
def _(i):
    i.rrect(36,44,88,70,8,"D")
    i.rrect(36,56,156,148,10,"D")
    i.rrect(36,74,156,148,10,"M")
    i.line([(56,94),(100,94)], 8, "L")

@icone("bureautique_presentation")
def _(i):
    i.rrect(34,38,158,124,10,"D")
    i.rrect(44,48,148,114,4,"L")
    i.rrect(58,88,72,106,2,"M"); i.rrect(80,74,94,106,2,"D"); i.rrect(102,62,116,106,2,"M"); i.rrect(124,80,138,106,2,"D")
    i.line([(96,124),(96,146)], 9, "D", round_caps=False)
    i.line([(70,150),(122,150)], 9, "D")

# ---------- Création web ----------
@icone("creation_web_navigateur")
def _(i):
    i.rrect(32,40,160,152,14,"D")
    i.rrect(42,64,150,142,6,"L")
    for x in (50,63,76):
        i.circle(x,52,4.5,"L")
    i.rrect(52,74,140,96,4,"M")
    i.line([(54,112),(112,112)], 8, "M")
    i.line([(54,128),(94,128)], 8, "M")

@icone("creation_web_code")
def _(i):
    i.rrect(30,40,162,152,16,"D")
    i.line([(74,72),(50,96),(74,120)], 12, "L")
    i.line([(118,72),(142,96),(118,120)], 12, "L")
    i.line([(106,62),(86,130)], 10, "M")

@icone("creation_web_curseur")
def _(i):
    i.rrect(34,36,132,118,12,"M")
    i.rrect(42,44,124,60,4,"L")
    i.poly([(84,70),(84,162),(104,142),(118,170),(134,162),(120,134),(150,132)], "D")

@icone("creation_web_formulaire")
def _(i):
    i.rrect(44,32,148,160,14,"D")
    i.rrect(56,48,136,68,5,"L")
    i.rrect(56,80,136,100,5,"L")
    i.rrect(56,118,74,136,4,"L")
    i.line([(60,127),(64,131),(71,122)], 4, "M")
    i.rrect(84,116,136,138,7,"M")

# ---------- Électroménager ----------
@icone("electromenager_refrigerateur")
def _(i):
    i.rrect(60,28,132,162,14,"D")
    i.line([(60,78),(132,78)], 6, "T", round_caps=False)
    i.line([(72,46),(72,64)], 7, "L")
    i.line([(72,92),(72,120)], 7, "L")
    i.rrect(66,152,78,166,3,"D"); i.rrect(114,152,126,166,3,"D")

@icone("electromenager_cuisiniere")
def _(i):
    i.rrect(44,36,148,160,12,"D")
    i.line([(44,64),(148,64)], 5, "T", round_caps=False)
    for x in (62,80,98):
        i.circle(x,50,5,"L")
    i.rrect(114,45,134,55,4,"M")
    i.line([(66,80),(126,80)], 6, "M")
    i.rrect(58,92,134,146,8,"L")
    i.rrect(66,100,126,112,3,"M")

@icone("electromenager_micro_ondes")
def _(i):
    i.rrect(30,50,162,142,14,"D")
    i.rrect(42,62,122,130,8,"L")
    i.rrect(50,70,80,84,4,"M")
    i.circle(142,78,7,"M"); i.circle(142,100,7,"M")
    i.line([(136,120),(148,120)], 6, "L")

@icone("electromenager_fer_a_repasser")
def _(i):
    i.line([(80,96),(88,62),(138,62),(146,96)], 12, "D")
    i.poly([(34,138),(160,138),(160,122),(150,100),(128,90),(80,90),(56,104)], "D")
    i.rrect(32,136,162,150,5,"M")
    for x in (98,114,130):
        i.circle(x,116,4,"L")

# ---------- Montage et petites réparations ----------
@icone("montage_et_petites_reparations_perceuse")
def _(i):
    i.poly([(70,86),(100,86),(94,146),(64,146)], "D")
    i.rrect(36,52,126,94,18,"D")
    i.rrect(126,62,142,84,3,"M")
    i.line([(142,73),(166,73)], 7, "D")
    i.rrect(50,140,108,160,5,"M")
    i.rrect(96,94,104,112,3,"M")
    i.line([(50,66),(84,66)], 6, "L")

@icone("montage_et_petites_reparations_tournevis")
def _(i):
    i.line([(52,146),(88,110)], 34, "D")
    i.line([(48,136),(62,122)], 6, "L"); i.line([(62,150),(76,136)], 6, "L")
    i.line([(84,114),(92,106)], 40, "M", round_caps=False)
    i.line([(98,100),(140,58)], 12, "M", round_caps=False)
    i.poly([(134,52),(146,46),(150,50),(144,62)], "D")

@icone("montage_et_petites_reparations_marteau")
def _(i):
    i.line([(96,78),(96,158)], 16, "M")
    i.line([(96,124),(96,158)], 20, "D")
    i.poly([(46,48),(132,40),(150,50),(152,64),(132,74),(46,72)], "D")
    i.rrect(40,44,60,76,6,"D")
    i.line([(64,56),(110,53)], 6, "L")

@icone("montage_et_petites_reparations_metre")
def _(i):
    i.rrect(110,122,164,144,4,"M")
    for x in (124,136,148):
        i.line([(x,122),(x,132)], 4, "D", round_caps=False)
    i.rrect(158,114,168,150,3,"D")
    i.rrect(36,50,134,148,26,"D")
    i.circle(85,99,28,"L")
    i.circle(85,99,12,"M")

# ---------- Montage vidéo et sous-titrage ----------
@icone("montage_et_sous_titrage_clap")
def _(i):
    i.rrect(38,78,154,156,10,"D")
    i.rrect(38,78,154,100,6,"D")
    for x in (50,80,110,140):
        i.poly([(x,80),(x+14,80),(x+4,98),(x-10,98)], "L") if x < 140 else i.poly([(x,80),(x+12,80),(x+2,98),(x-10,98)], "L")
    i.rrect(38,96,154,104,0,"D")
    i.poly([(38,52),(146,30),(152,48),(42,72)], "D")
    for k in range(3):
        x = 58 + k*32
        i.poly([(x,48),(x+14,45),(x+24,62),(x+10,65)], "L")
    i.circle(40,68,8,"M")
    i.line([(58,124),(134,124)], 8, "L")
    i.line([(58,140),(106,140)], 8, "M")

@icone("montage_et_sous_titrage_camera")
def _(i):
    i.circle(62,56,18,"M"); i.circle(102,56,18,"M")
    i.circle(62,56,6,"L"); i.circle(102,56,6,"L")
    i.rrect(32,74,124,146,14,"D")
    i.poly([(122,96),(160,74),(160,146),(122,124)], "D")
    i.circle(52,94,6,"L")

@icone("montage_et_sous_titrage_pellicule")
def _(i):
    i.rrect(46,30,146,162,10,"D")
    for y in range(40,160,20):
        i.rrect(52,y,62,y+10,2,"L"); i.rrect(130,y,140,y+10,2,"L")
    i.rrect(70,40,122,90,6,"M")
    i.rrect(70,102,122,152,6,"M")

@icone("montage_et_sous_titrage_sous_titres")
def _(i):
    i.poly([(60,130),(58,160),(92,130)], "D")
    i.rrect(30,40,162,136,18,"D")
    i.arc(72,80,17,45,315,9,"L")
    i.arc(120,80,17,45,315,9,"L")
    i.line([(52,114),(104,114)], 8, "M")
    i.line([(118,114),(140,114)], 8, "M")

# ---------- Rédaction et correction ----------
@icone("redaction_et_correction_stylo_plume")
def _(i):
    i.poly([(64,66),(128,66),(128,92),(96,164),(64,92)], "D")
    i.rrect(60,30,132,66,8,"M")
    i.line([(74,46),(118,46)], 6, "L")
    i.circle(96,106,9,"L")
    i.line([(96,118),(96,150)], 5, "L", round_caps=False)

@icone("redaction_et_correction_carnet")
def _(i):
    i.rrect(52,30,144,162,12,"D")
    i.rrect(122,30,134,76,0,"M"); i.poly([(122,76),(134,76),(128,68)], "D")
    for y in (48,72,96,120,144):
        i.line([(44,y),(62,y)], 8, "M")
    for y, x1 in ((62,110),(86,114),(110,114),(134,98)):
        i.line([(76,y),(x1,y)], 7, "L")

@icone("redaction_et_correction_enveloppe")
def _(i):
    i.rrect(30,50,162,144,14,"D")
    i.line([(42,64),(96,104),(150,64)], 9, "L")
    i.line([(42,132),(76,104)], 6, "M"); i.line([(150,132),(116,104)], 6, "M")

@icone("redaction_et_correction_micro")
def _(i):
    i.arc(96,84,36,0,180,9,"D")
    i.line([(96,120),(96,146)], 9, "D", round_caps=False)
    i.line([(70,150),(122,150)], 9, "D")
    i.rrect(72,28,120,110,24,"D")
    for y in (52,68,84):
        i.line([(86,y),(106,y)], 5, "L")

# ---------- Réseaux sociaux et publicité en ligne ----------
@icone("reseaux_sociaux_porte_voix")
def _(i):
    i.poly([(56,76),(128,42),(128,146),(56,112)], "D")
    i.rrect(34,72,62,116,8,"D")
    i.rrect(64,110,86,150,6,"M")
    i.line([(144,74),(158,66)], 7, "M"); i.line([(146,94),(162,94)], 7, "M"); i.line([(144,114),(158,122)], 7, "M")
    i.line([(76,82),(112,66)], 6, "L")

@icone("reseaux_sociaux_pouce")
def _(i):
    i.rrect(36,84,66,156,8,"M")
    i.poly([(74,86),(100,40),(110,38),(118,46),(112,80),(148,80),(158,92),(150,146),(138,156),(74,156)], "D")
    i.line([(96,100),(142,100)], 6, "L")

@icone("reseaux_sociaux_coeur")
def _(i):
    i.poly([(56,132),(52,162),(86,132)], "D")
    i.rrect(30,36,162,138,20,"D")
    i.circle(80,76,18,"L"); i.circle(112,76,18,"L")
    i.poly([(63,83),(96,118),(129,83)], "L")
    i.circle(140,52,10,"M")

@icone("reseaux_sociaux_cible")
def _(i):
    i.circle(96,100,60,"D")
    i.circle(96,100,44,"L")
    i.circle(96,100,30,"D")
    i.circle(96,100,14,"M")
    i.line([(96,100),(150,46)], 8, "M")
    i.poly([(142,38),(162,32),(156,54)], "M")

# ---------- Assistance virtuelle et saisie de données ----------
@icone("assistance_virtuelle_casque")
def _(i):
    i.arc(96,100,50,180,360,12,"D")
    i.rrect(36,92,66,146,12,"D")
    i.rrect(126,92,156,146,12,"D")
    i.line([(150,140),(140,158),(110,158)], 7, "M")
    i.rrect(92,150,114,166,6,"M")

@icone("assistance_virtuelle_clavier")
def _(i):
    i.rrect(26,58,166,136,14,"D")
    for r in range(3):
        for c in range(8 if r < 2 else 0):
            x = 38 + c * 15.5; y = 70 + r * 20
            i.rrect(x, y, x + 11, y + 13, 3, "L")
    i.rrect(38,110,56,123,3,"L"); i.rrect(62,110,130,123,4,"M"); i.rrect(136,110,154,123,3,"L")

@icone("assistance_virtuelle_agenda")
def _(i):
    i.rrect(36,44,156,156,14,"D")
    i.rrect(36,44,156,74,14,"M")
    i.rrect(36,62,156,76,0,"M")
    i.line([(66,34),(66,54)], 9, "D"); i.line([(126,34),(126,54)], 9, "D")
    for r in range(3):
        for c in range(4):
            x = 50 + c * 25; y = 86 + r * 22
            i.rrect(x, y, x + 17, y + 14, 3, "M" if (r, c) == (1, 2) else "L")

@icone("assistance_virtuelle_arobase")
def _(i):
    i.circle(96,96,64,"D")
    i.arc(96,96,38,-30,300,11,"L")
    i.circle(96,96,14,"D")
    i.arc(96,96,14,0,360,9,"L")
    i.line([(110,96),(110,112),(126,118),(133,106)], 9, "L")

# ---------- Traduction ----------
@icone("traduction_bulles")
def _(i):
    i.poly([(46,104),(40,126),(66,104)], "D")
    i.rrect(28,40,112,108,14,"D")
    i.line([(52,92),(70,56),(88,92)], 8, "L", round_caps=True)
    i.line([(60,80),(80,80)], 7, "L")
    i.poly([(146,146),(152,168),(126,146)], "M")
    i.rrect(80,84,164,150,14,"M")
    i.line([(102,104),(142,104)], 7, "L"); i.line([(122,96),(122,104)], 7, "L")
    i.line([(132,104),(110,132)], 6, "L"); i.line([(112,112),(140,132)], 6, "L")

@icone("traduction_globe")
def _(i):
    i.circle(96,96,62,"D")
    i.line([(38,96),(154,96)], 6, "L", round_caps=False)
    i.line([(48,68),(144,68)], 6, "L", round_caps=False)
    i.line([(48,124),(144,124)], 6, "L", round_caps=False)
    pts = [(96 + 26 * math.cos(math.radians(a)), 96 + 58 * math.sin(math.radians(a))) for a in range(-90, 271, 6)]
    i.line(pts, 6, "L")
    i.line([(96,38),(96,154)], 6, "L", round_caps=False)


@icone("traduction_dictionnaire")
def _(i):
    i.rrect(46,32,146,160,10,"D")
    i.rrect(46,140,146,160,8,"M")
    i.rrect(56,142,146,152,3,"L")
    i.line([(80,100),(96,58),(112,100)], 8, "L")
    i.line([(86,86),(106,86)], 7, "L")
    i.rrect(124,32,136,70,0,"M"); i.poly([(124,70),(136,70),(130,62)], "D")

@icone("traduction_appel_video")
def _(i):
    i.rrect(30,40,162,134,14,"D")
    i.rrect(40,50,152,124,6,"L")
    i.circle(96,78,14,"M")
    i.rrect(70,96,122,124,14,"M")
    i.rrect(122,56,146,74,4,"D")
    i.line([(96,134),(96,150)], 8, "D", round_caps=False)
    i.line([(72,154),(120,154)], 8, "D")

# ---------- Comptabilité et tenue de comptes ----------
@icone("comptabilite_calculatrice")
def _(i):
    i.rrect(52,28,140,164,14,"D")
    i.rrect(62,40,130,70,6,"L")
    i.line([(104,55),(120,55)], 6, "M")
    for r in range(3):
        for c in range(3):
            x = 64 + c * 23; y = 82 + r * 26
            i.rrect(x, y, x + 18, y + 18, 4, "M" if c == 2 else "L")

@icone("comptabilite_graphique")
def _(i):
    i.line([(38,36),(38,150),(160,150)], 8, "D")
    i.rrect(54,110,76,142,3,"M"); i.rrect(86,92,108,142,3,"D"); i.rrect(118,72,140,142,3,"M")
    i.line([(54,96),(92,66),(112,78),(150,40)], 8, "D")
    i.poly([(134,34),(158,30),(154,54)], "D")

@icone("comptabilite_pieces")
def _(i):
    for k in range(4):
        y = 142 - k * 18
        i.rrect(34, y - 8, 110, y + 12, 10, "D")
        i.line([(44, y - 2), (100, y - 2)], 4, "M")
    i.circle(124,78,38,"M")
    i.circle(124,78,28,"D")
    i.line([(124,60),(124,96)], 6, "L"); i.arc(124,72,8,90,360,6,"L"); i.arc(124,84,8,-90,180,6,"L")

@icone("comptabilite_recu")
def _(i):
    pts = [(52,32),(140,32),(140,152)]
    for k in range(6):
        x = 140 - k * 15
        pts += [(x - 7.5, 162), (x - 15, 152)]
    pts += [(52,152)]
    i.poly(pts, "D")
    for y, x1 in ((58,124),(80,124),(102,104)):
        i.line([(68,y),(x1,y)], 7, "L")
    i.rrect(68,118,124,136,5,"M")

# ---------- Cours en ligne ----------
@icone("cours_en_ligne_toque")
def _(i):
    i.poly([(96,44),(168,76),(96,108),(24,76)], "D")
    i.poly([(56,94),(136,94),(136,132),(96,148),(56,132)], "D")
    i.poly([(56,92),(96,108),(136,92),(136,100),(96,116),(56,100)], "M")
    i.line([(150,82),(150,126)], 6, "M", round_caps=False)
    i.rrect(142,122,158,144,4,"M")

@icone("cours_en_ligne_tableau")
def _(i):
    i.rrect(28,38,164,132,10,"D")
    i.rrect(38,48,154,122,4,"M")
    i.line([(52,72),(92,72)], 6, "L"); i.line([(72,60),(72,84)], 6, "L")
    i.line([(106,66),(138,66)], 6, "L"); i.line([(106,80),(138,80)], 6, "L")
    i.line([(52,104),(120,104)], 6, "L")
    i.line([(58,132),(46,160)], 8, "D"); i.line([(134,132),(146,160)], 8, "D")

@icone("cours_en_ligne_ordinateur")
def _(i):
    i.rrect(40,40,152,124,10,"D")
    i.rrect(50,50,142,114,4,"L")
    i.circle(96,72,12,"M")
    i.rrect(74,88,118,114,12,"M")
    i.poly([(26,130),(166,130),(158,146),(34,146)], "D")
    i.rrect(80,130,112,136,2,"M")

@icone("cours_en_ligne_livre")
def _(i):
    i.poly([(96,60),(96,152),(60,140),(28,144),(28,52),(60,48)], "D")
    i.poly([(96,60),(132,48),(164,52),(164,144),(132,140),(96,152)], "M")
    i.line([(96,58),(96,152)], 5, "L", round_caps=False)
    for y in (76,96,116):
        i.line([(44,y - 4),(80,y)], 5, "L")
        i.line([(112,y),(148,y - 4)], 5, "L")

# ---------- Plans et dessin technique ----------
@icone("plans_et_dessin_technique_plan")
def _(i):
    i.rrect(30,40,162,152,10,"D")
    i.line([(52,62),(140,62),(140,130),(52,130),(52,62)], 6, "L")
    i.line([(96,62),(96,100),(140,100)], 6, "L")
    i.line([(52,96),(76,96)], 6, "L")
    i.rrect(104,108,132,122,3,"M")

@icone("plans_et_dessin_technique_equerre")
def _(i):
    i.poly([(40,40),(40,156),(156,156)], "D")
    i.poly([(60,94),(60,136),(102,136)], "T")
    for k in range(6):
        y = 52 + k * 17
        i.line([(40,y),(52,y)], 5, "L", round_caps=False)
    i.rrect(112,40,124,120,3,"M")
    i.poly([(112,120),(124,120),(118,134)], "M")

@icone("plans_et_dessin_technique_compas")
def _(i):
    i.circle(96,44,14,"D")
    i.line([(96,34),(96,24)], 8, "D")
    i.line([(90,56),(56,156)], 11, "D")
    i.line([(102,56),(136,156)], 11, "D")
    i.poly([(134,150),(144,170),(142,150)], "M")
    i.arc(96,100,52,30,150,6,"M")
    i.circle(96,44,5,"L")

@icone("plans_et_dessin_technique_maison_3d")
def _(i):
    i.poly([(40,100),(96,128),(96,166),(40,138)], "D")
    i.poly([(96,128),(152,100),(152,138),(96,166)], "M")
    i.poly([(96,128),(152,100),(124,62)], "M")
    i.poly([(68,34),(124,62),(96,128),(40,100)], "D")
    i.line([(68,34),(124,62)], 5, "L")
    i.poly([(112,128),(132,118),(132,142),(112,152)], "L")
    i.poly([(56,118),(76,128),(76,150),(56,140)], "L")

if __name__ == "__main__":
    out = sys.argv[sys.argv.index("--")+1] if "--" in sys.argv else "out"
    filtre = sys.argv[sys.argv.index("--")+2:] if "--" in sys.argv else []
    for nom, f in ICONES.items():
        if filtre and nom not in filtre:
            continue
        ic = Icone(); carre(ic); f(ic)
        rendre(ic, os.path.join(out, f"service_2d_{nom}.png"))
