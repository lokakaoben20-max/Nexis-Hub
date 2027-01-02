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
# ---------- Énergie solaire et groupes électrogènes ----------
@icone("solaire_et_groupes_panneau")
def _(i):
    i.circle(146,44,16,"M")
    i.poly([(40,64),(130,64),(152,128),(30,128)], "D")
    for k in (1,2):
        x0 = 40 + k*30; x1 = 30 + k*40.7
        i.line([(x0,64),(x1,128)], 4, "L", round_caps=False)
    i.line([(35,96),(141,96)], 4, "L", round_caps=False)
    i.line([(90,128),(90,152)], 9, "D", round_caps=False)
    i.line([(66,156),(114,156)], 9, "D")

@icone("solaire_et_groupes_soleil")
def _(i):
    import math as _m
    for k in range(8):
        a = _m.radians(k*45)
        i.line([(96+52*_m.cos(a),96+52*_m.sin(a)),(96+66*_m.cos(a),96+66*_m.sin(a))], 10, "M")
    i.circle(96,96,38,"D")
    i.arc(96,96,24,200,260,6,"L")

@icone("solaire_et_groupes_batterie")
def _(i):
    i.rrect(58,30,78,44,3,"D"); i.rrect(114,30,134,44,3,"D")
    i.rrect(38,42,154,158,14,"D")
    i.line([(60,70),(80,70)], 7, "L"); i.line([(70,60),(70,80)], 7, "L")
    i.line([(112,70),(132,70)], 7, "L")
    i.poly([(102,90),(78,124),(94,124),(86,148),(114,110),(98,110),(106,90)], "M")

@icone("solaire_et_groupes_groupe")
def _(i):
    i.line([(40,60),(40,150),(152,150),(152,60)], 8, "D")
    i.rrect(48,52,144,140,10,"D")
    i.rrect(58,64,102,110,6,"L")
    for y in (72,84,96):
        i.line([(64,y),(96,y)], 4, "M")
    i.circle(124,78,10,"M"); i.rrect(114,100,134,112,3,"M")
    i.rrect(46,150,66,160,3,"D"); i.rrect(126,150,146,160,3,"D")

# ---------- Soudure et ferronnerie ----------
@icone("soudure_et_ferronnerie_portail")
def _(i):
    i.rrect(30,46,44,160,3,"D"); i.rrect(148,46,162,160,3,"D")
    i.line([(48,70),(144,70)], 7, "D", round_caps=False)
    i.line([(48,146),(144,146)], 7, "D", round_caps=False)
    for x in (58,74,90,102,118,134):
        i.line([(x,58),(x,152)], 6, "D" if x not in (90,102) else "M", round_caps=False)
        i.poly([(x-5,58),(x+5,58),(x,48)], "D" if x not in (90,102) else "M")

@icone("soudure_et_ferronnerie_grille")
def _(i):
    i.rrect(36,36,156,156,10,"D")
    i.rrect(46,46,146,146,4,"L")
    for x in (71,96,121):
        i.line([(x,46),(x,146)], 6, "D", round_caps=False)
    i.line([(46,96),(146,96)], 6, "D", round_caps=False)
    i.circle(96,96,10,"M")

@icone("soudure_et_ferronnerie_chalumeau")
def _(i):
    i.line([(44,150),(104,90)], 18, "D")
    i.line([(104,90),(124,70)], 8, "D")
    i.rrect(60,112,74,126,3,"M")
    for (x,y) in ((140,54),(148,70),(132,40),(156,48),(152,34)):
        i.line([(128,66),(x,y)], 4, "M")
    i.circle(128,66,8,"M")

@icone("soudure_et_ferronnerie_masque")
def _(i):
    i.poly([(52,40),(140,40),(156,80),(148,150),(44,150),(36,80)], "D")
    i.rrect(60,70,132,98,6,"M")
    i.rrect(68,76,124,92,3,"L")
    i.line([(70,122),(122,122)], 6, "M")
    i.rrect(34,72,44,112,3,"M"); i.rrect(148,72,158,112,3,"M")

# ---------- Désinsectisation et dératisation ----------
@icone("desinsectisation_cafard")
def _(i):
    i.line([(80,58),(64,34)], 5, "D"); i.line([(112,58),(128,34)], 5, "D")
    for y, dx in ((86,34),(106,38),(126,34)):
        i.line([(96-dx,y-12),(66,y)], 6, "D"); i.line([(96+dx,y-12),(126,y)], 6, "D")
    i.circle(96,66,16,"D")
    i.poly([(96,78),(124,92),(130,124),(116,154),(96,162),(76,154),(62,124),(68,92)], "D")
    i.line([(96,86),(96,156)], 4, "L", round_caps=False)
    i.circle(89,62,4,"L"); i.circle(103,62,4,"L")

@icone("desinsectisation_souris")
def _(i):
    i.arc(140,128,20,-90,120,6,"M")
    i.poly([(36,140),(60,92),(100,76),(134,90),(150,118),(150,140)], "D")
    i.circle(76,86,18,"D"); i.circle(76,86,9,"M")
    i.circle(58,118,5,"L")
    i.circle(38,138,5,"M")

@icone("desinsectisation_pulverisateur")
def _(i):
    i.rrect(52,56,112,160,20,"D")
    i.rrect(62,82,102,132,6,"L")
    i.poly([(74,96),(90,96),(82,118)], "M")
    i.rrect(74,40,90,58,3,"D")
    i.line([(82,40),(82,30),(130,30),(150,52)], 7, "M")
    i.line([(150,52),(160,62)], 5, "D")
    for (x,y) in ((166,76),(176,66),(172,88)):
        i.circle(x,y,4,"M")

@icone("desinsectisation_bouclier")
def _(i):
    i.poly([(96,30),(154,50),(150,110),(96,164),(42,110),(38,50)], "D")
    i.poly([(96,44),(140,60),(137,106),(96,148)], "M")
    i.line([(70,98),(88,116),(122,80)], 12, "L")

@icone("tv_antennes_cameras_tv")
def _(i):
    i.line([(80,48),(64,28)], 6, "M"); i.line([(112,48),(128,28)], 6, "M")
    i.rrect(28,48,164,140,14,"D")
    i.rrect(40,60,152,128,6,"L")
    i.poly([(84,78),(84,112),(114,95)], "M")
    i.line([(72,150),(120,150)], 8, "D")

@icone("tv_antennes_cameras_parabole")
def _(i):
    a = math.radians(-40)
    pts = []
    for k in range(48):
        u = 2 * math.pi * k / 48
        x, y = 22 * math.cos(u), 56 * math.sin(u)
        pts.append((84 + x * math.cos(a) - y * math.sin(a), 92 + x * math.sin(a) + y * math.cos(a)))
    i.line([(92,118),(84,164)], 9, "D", round_caps=False)
    i.line([(60,164),(110,164)], 8, "D")
    i.poly(pts, "D")
    i.line([(86,94),(134,54)], 6, "M")
    i.circle(138,50,10,"M")
    i.line([(70,90),(92,70)], 5, "L")

@icone("tv_antennes_cameras_camera")
def _(i):
    i.rrect(34,54,140,102,14,"D")
    i.poly([(140,62),(162,52),(162,104),(140,94)], "M")
    i.circle(60,78,12,"L"); i.circle(60,78,6,"M")
    i.line([(100,102),(100,132)], 9, "D", round_caps=False)
    i.rrect(70,130,130,146,5,"D")
    i.circle(124,68,4,"L")

@icone("tv_antennes_cameras_interphone")
def _(i):
    i.rrect(54,28,138,164,14,"D")
    i.rrect(66,42,126,88,6,"L")
    i.circle(96,60,9,"M"); i.rrect(82,72,110,88,8,"M")
    for y in (104,114,124):
        i.line([(76,y),(116,y)], 4, "M")
    i.circle(96,146,10,"M")

# ---------- Vitrerie et aluminium ----------
@icone("vitrerie_et_aluminium_fenetre")
def _(i):
    i.rrect(36,32,156,160,8,"D")
    i.rrect(46,42,92,96,3,"L"); i.rrect(100,42,146,96,3,"L")
    i.rrect(46,104,92,150,3,"L"); i.rrect(100,104,146,150,3,"L")
    i.line([(54,70),(70,54)], 5, "M"); i.line([(108,70),(124,54)], 5, "M")

@icone("vitrerie_et_aluminium_vitre")
def _(i):
    i.rrect(44,30,148,162,8,"M")
    i.rrect(54,40,138,152,4,"L")
    i.line([(66,84),(104,46)], 7, "M"); i.line([(70,108),(126,52)], 5, "M")
    i.rrect(44,150,148,162,4,"D"); i.rrect(44,30,148,42,4,"D")

@icone("vitrerie_et_aluminium_miroir")
def _(i):
    i.circle(96,86,56,"D")
    i.circle(96,86,46,"L")
    i.line([(70,78),(92,56)], 7, "M"); i.line([(74,98),(108,64)], 5, "M")
    i.line([(96,142),(96,160)], 9, "D", round_caps=False)
    i.line([(72,162),(120,162)], 8, "D")

@icone("vitrerie_et_aluminium_porte_coulissante")
def _(i):
    i.rrect(30,34,162,160,6,"D")
    i.rrect(40,44,100,150,3,"L")
    i.rrect(90,44,152,150,3,"M")
    i.rrect(96,50,146,144,2,"L")
    i.line([(104,90),(104,106)], 6, "D")
    i.line([(120,64),(136,80)], 5, "M")
    i.line([(60,96),(76,96)], 6, "M"); i.poly([(54,96),(64,88),(64,104)], "M")

# ---------- Réparation de téléphones et tablettes ----------
@icone("reparation_telephones_telephone")
def _(i):
    i.rrect(62,26,130,166,16,"D")
    i.rrect(70,42,122,142,6,"L")
    i.rrect(84,32,108,37,2,"M")
    i.circle(96,154,6,"M")
    i.rrect(80,56,112,72,4,"M"); i.line([(80,88),(112,88)], 6, "M"); i.line([(80,104),(104,104)], 6, "M")

@icone("reparation_telephones_ecran_fissure")
def _(i):
    i.rrect(62,26,130,166,16,"D")
    i.rrect(70,42,122,142,6,"L")
    i.line([(72,70),(94,84),(86,104),(110,118),(120,140)], 4, "D")
    i.line([(94,84),(118,76)], 4, "D"); i.line([(86,104),(72,112)], 4, "D")
    i.circle(96,154,6,"M")

@icone("reparation_telephones_batterie")
def _(i):
    i.rrect(62,26,130,166,16,"D")
    i.rrect(74,52,118,144,8,"L")
    i.rrect(88,44,104,54,2,"L")
    i.rrect(80,112,112,138,4,"M"); i.rrect(80,88,112,108,4,"M")

@icone("reparation_telephones_engrenage")
def _(i):
    import math as _m
    i.rrect(34,26,102,166,16,"D")
    i.rrect(42,42,94,142,6,"L")
    c = (124,118)
    for k in range(8):
        a = _m.radians(k*45)
        i.rrect(c[0]+34*_m.cos(a)-7, c[1]+34*_m.sin(a)-7, c[0]+34*_m.cos(a)+7, c[1]+34*_m.sin(a)+7, 2, "M")
    i.circle(c[0],c[1],30,"M")
    i.circle(c[0],c[1],12,"L")

# ---------- Mécanique auto et moto ----------
@icone("mecanique_auto_moto_voiture")
def _(i):
    i.poly([(50,98),(66,62),(126,62),(144,98)], "D")
    i.poly([(64,96),(74,72),(94,72),(94,96)], "L"); i.poly([(100,96),(100,72),(120,72),(130,96)], "L")
    i.rrect(26,94,166,138,14,"D")
    i.rrect(36,106,54,118,4,"L"); i.rrect(138,106,156,118,4,"L")
    i.circle(58,140,18,"D"); i.circle(58,140,8,"L")
    i.circle(134,140,18,"D"); i.circle(134,140,8,"L")

@icone("mecanique_auto_moto_moto")
def _(i):
    i.circle(50,128,26,"D"); i.circle(50,128,12,"L")
    i.circle(142,128,26,"D"); i.circle(142,128,12,"L")
    i.poly([(60,96),(96,92),(120,76),(144,80),(140,96),(112,120),(78,124)], "D")
    i.rrect(70,80,104,96,6,"M")
    i.line([(120,76),(132,52),(146,48)], 7, "D")
    i.line([(112,120),(142,128)], 7, "D")

@icone("mecanique_auto_moto_cle")
def _(i):
    i.line([(60,132),(124,68)], 18, "D")
    i.circle(134,58,26,"D"); i.poly([(134,58),(150,30),(162,42)], "T")
    i.poly([(132,40),(150,24),(170,44),(154,62)], "T")
    i.circle(52,140,20,"D"); i.circle(52,140,8,"T")
    i.line([(78,114),(100,92)], 5, "L")

@icone("mecanique_auto_moto_bidon")
def _(i):
    i.poly([(44,72),(120,72),(140,92),(140,158),(44,158)], "D")
    i.rrect(60,52,84,74,4,"D")
    i.line([(124,80),(150,52),(166,52)], 9, "M")
    i.poly([(76,98),(92,124),(84,138),(68,138),(60,124)], "L")
    i.rrect(96,100,126,110,3,"M")

# ---------- Esthétique et ongles ----------
@icone("esthetique_et_ongles_vernis")
def _(i):
    i.rrect(80,26,112,72,6,"D")
    i.rrect(72,70,120,80,3,"M")
    i.poly([(60,84),(132,84),(140,120),(132,160),(60,160),(52,120)], "D")
    i.rrect(70,98,88,140,8,"L")
    i.circle(118,142,6,"M")

@icone("esthetique_et_ongles_etincelles")
def _(i):
    def etoile(cx, cy, r, col):
        i.poly([(cx,cy-r),(cx+r*0.22,cy-r*0.22),(cx+r,cy),(cx+r*0.22,cy+r*0.22),(cx,cy+r),(cx-r*0.22,cy+r*0.22),(cx-r,cy),(cx-r*0.22,cy-r*0.22)], col)
    etoile(86,104,56,"D")
    etoile(140,54,22,"M")
    etoile(146,140,14,"M")
    i.circle(86,104,8,"L")

@icone("esthetique_et_ongles_pinceau")
def _(i):
    i.line([(46,150),(102,94)], 14, "D")
    i.poly([(96,92),(106,82),(118,94),(108,104)], "M")
    i.poly([(106,82),(134,50),(152,40),(150,62),(118,94)], "D")
    i.poly([(134,50),(152,40),(150,62)], "M")

@icone("esthetique_et_ongles_rouge_a_levres")
def _(i):
    i.rrect(64,100,128,164,8,"D")
    i.rrect(72,80,120,104,4,"M")
    i.poly([(78,80),(78,44),(114,30),(114,80)], "D")
    i.poly([(84,76),(84,50),(108,40),(108,76)], "M")
    i.line([(82,124),(110,124)], 6, "L")

# ---------- Cuisine à domicile ----------
@icone("cuisine_a_domicile_marmite")
def _(i):
    for x in (78,96,114):
        i.arc(x,42,8,200,340,5,"M")
    i.rrect(86,56,106,68,4,"D")
    i.rrect(36,66,156,82,6,"D")
    i.rrect(44,82,148,150,16,"D")
    i.rrect(20,92,44,104,5,"D"); i.rrect(148,92,172,104,5,"D")
    i.line([(60,102),(96,102)], 6, "L")

@icone("cuisine_a_domicile_toque")
def _(i):
    i.circle(70,70,26,"D"); i.circle(96,58,30,"D"); i.circle(122,70,26,"D")
    i.rrect(60,70,132,126,6,"D")
    i.rrect(60,126,132,154,6,"M")
    i.line([(84,96),(84,118)], 6, "L"); i.line([(108,96),(108,118)], 6, "L")

@icone("cuisine_a_domicile_couverts")
def _(i):
    i.line([(64,36),(64,64)], 6, "D"); i.line([(78,36),(78,64)], 6, "D"); i.line([(92,36),(92,64)], 6, "D")
    i.rrect(58,60,98,78,8,"D")
    i.line([(78,74),(78,158)], 12, "D")
    i.poly([(114,36),(136,36),(138,100),(124,100)], "M")
    i.line([(128,98),(128,158)], 12, "D")

@icone("cuisine_a_domicile_assiette")
def _(i):
    i.circle(96,100,60,"D")
    i.circle(96,100,44,"L")
    i.circle(96,100,32,"M")
    i.arc(96,100,20,200,280,6,"L")


if __name__ == "__main__":
    out = sys.argv[sys.argv.index("--")+1] if "--" in sys.argv else "out"
    filtre = sys.argv[sys.argv.index("--")+2:] if "--" in sys.argv else []
    for nom, f in ICONES.items():
        if filtre and nom not in filtre:
            continue
        ic = Icone(); carre(ic); f(ic)
        rendre(ic, os.path.join(out, f"service_2d_{nom}.png"))
