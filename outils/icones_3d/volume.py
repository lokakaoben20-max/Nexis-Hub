"""Atelier des pictogrammes 3D de NexisHub (Blender, Cycles).

Chaque pictogramme est un petit objet modelé en volume : des formes simples
aux bords arrondis, dans les bleus de la charte, sous la même lumière et vu
sous le même angle. Le rendu est détouré (fond transparent) ; c'est l'app qui
pose le pictogramme dans sa pastille ronde.

Une icône est une fonction qui reçoit une Scene et y ajoute ses volumes, en
coordonnées où l'objet tient à peu près dans un cube de côté 2 centré sur
l'origine, face à la caméra vers -Y (X à droite, Z en haut). La caméra se
place seule pour cadrer l'objet ; le recadrage final donne à tous les
pictogrammes la même taille.
"""
from __future__ import annotations

import math

import bpy  # bmesh n'existe qu'une fois bpy chargé
import bmesh  # noqa: I001
from mathutils import Matrix, Vector

# Couleurs de la charte (sRGB). D : bleu profond, B : bleu NexisHub, M : bleu
# vif, L : bleu très clair, W : blanc, S : bleu ciel des reflets.
COULEURS = {
    "D": "0038FA",
    "B": "0A63F0",
    "M": "69A6FC",
    "S": "A9CDFF",
    "L": "E2F0FF",
    "W": "FFFFFF",
}

# Angles de vue : direction de la caméra vers l'objet (depuis l'objet).
VUES = {
    "face": (0.32, -1.0, 0.38),     # de face, un peu de dessus et de côté
    "dessus": (0.30, -1.0, 0.85),   # objets posés : marmite, seau, tapis
    "profil": (0.75, -1.0, 0.40),   # objets longs vus de trois quarts
}

POLICE = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
POLICE_CJK = "/usr/share/fonts/truetype/wqy/wqy-zenhei.ttc"

RES = 512
ECHANTILLONS = 96


def lineaire(hexa: str):
    def f(c):
        c = c / 255
        return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4
    return (f(int(hexa[0:2], 16)), f(int(hexa[2:4], 16)), f(int(hexa[4:6], 16)), 1.0)


def _lisse(o, biseau):
    """Bords arrondis et ombrage doux, appliqués à la fin (après les trous)."""
    o["biseau"] = biseau


class Scene:
    def __init__(self, vue: str = "face"):
        bpy.ops.wm.read_factory_settings(use_empty=True)
        sc = bpy.context.scene
        sc.render.engine = "CYCLES"
        sc.cycles.device = "CPU"
        sc.cycles.samples = ECHANTILLONS
        sc.cycles.use_denoising = True
        sc.cycles.seed = 1
        sc.render.resolution_x = sc.render.resolution_y = RES
        sc.render.film_transparent = True
        sc.view_settings.view_transform = "Standard"
        sc.view_settings.look = "None"
        monde = bpy.data.worlds.new("monde")
        sc.world = monde
        monde.use_nodes = True
        fond = monde.node_tree.nodes["Background"]
        fond.inputs[0].default_value = lineaire("DCEBFF")
        fond.inputs[1].default_value = 0.65
        self.sc = sc
        self.vue = VUES[vue] if isinstance(vue, str) else vue
        self.mats = {}
        self.decoupes = []

    # ---------- matières ----------
    def m(self, cle: str):
        if cle not in self.mats:
            mat = bpy.data.materials.new(cle)
            mat.use_nodes = True
            p = mat.node_tree.nodes["Principled BSDF"]
            p.inputs["Base Color"].default_value = lineaire(COULEURS[cle])
            p.inputs["Roughness"].default_value = 0.42 if cle in "LW" else 0.32
            p.inputs["Coat Weight"].default_value = 0.25
            p.inputs["Coat Roughness"].default_value = 0.2
            self.mats[cle] = mat
        return self.mats[cle]

    def _pose(self, o, couleur, biseau):
        if couleur is None:   # volume qui sert à creuser
            o.display_type = "WIRE"
            o.hide_render = True
            self.decoupes.append(o)
            return o
        o.data.materials.append(self.m(couleur))
        _lisse(o, biseau)
        return o

    # ---------- volumes ----------
    def boite(self, taille, loc=(0, 0, 0), rot=(0, 0, 0), c="D", biseau=0.06):
        bpy.ops.mesh.primitive_cube_add(size=1, location=loc, rotation=_rad(rot))
        o = bpy.context.object
        o.scale = taille
        bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
        return self._pose(o, c, biseau)

    def cyl(self, r, h, loc=(0, 0, 0), rot=(0, 0, 0), c="D", biseau=0.04, r2=None, n=64):
        if r2 is None:
            bpy.ops.mesh.primitive_cylinder_add(vertices=n, radius=r, depth=h, location=loc, rotation=_rad(rot))
        else:
            bpy.ops.mesh.primitive_cone_add(vertices=n, radius1=r, radius2=r2, depth=h, location=loc, rotation=_rad(rot))
        return self._pose(bpy.context.object, c, biseau)

    def boule(self, r, loc=(0, 0, 0), ech=(1, 1, 1), rot=(0, 0, 0), c="D"):
        bpy.ops.mesh.primitive_uv_sphere_add(radius=r, location=loc, rotation=_rad(rot), segments=64, ring_count=32)
        o = bpy.context.object
        o.scale = ech
        bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
        return self._pose(o, c, 0)

    def tore(self, R, r, loc=(0, 0, 0), rot=(0, 0, 0), c="D", arc=360):
        bpy.ops.mesh.primitive_torus_add(major_radius=R, minor_radius=r, location=(0, 0, 0),
                                         major_segments=96, minor_segments=24)
        o = bpy.context.object
        if arc < 360:
            bm = bmesh.new()
            bm.from_mesh(o.data)
            lim = math.radians(arc)
            mortes = [v for v in bm.verts if (math.atan2(v.co.y, v.co.x) % (2 * math.pi)) > lim + 1e-6]
            bmesh.ops.delete(bm, geom=mortes, context="VERTS")
            bm.to_mesh(o.data)
            bm.free()
        o.location = loc
        o.rotation_euler = _rad(rot)
        return self._pose(o, c, 0)

    def tube(self, points, r, c="M", bout=True, lisse=True):
        """Fil ou tuyau qui suit des points (courbe de Bézier automatique)."""
        cu = bpy.data.curves.new("tube", "CURVE")
        cu.dimensions = "3D"
        cu.bevel_depth = r
        cu.bevel_resolution = 8
        cu.use_fill_caps = bout
        if lisse:
            sp = cu.splines.new("BEZIER")
            sp.bezier_points.add(len(points) - 1)
            for bp, p in zip(sp.bezier_points, points):
                bp.co = p
                bp.handle_left_type = bp.handle_right_type = "AUTO"
        else:
            sp = cu.splines.new("POLY")
            sp.points.add(len(points) - 1)
            for pt, p in zip(sp.points, points):
                pt.co = (*p, 1)
        o = bpy.data.objects.new("tube", cu)
        self.sc.collection.objects.link(o)
        o.data.materials.append(self.m(c))
        return o

    def plaque(self, points, ep=0.2, loc=(0, 0, 0), rot=(0, 0, 0), c="D", biseau=0.05, trous=()):
        """Forme 2D (points dans le plan X, Z de la vue de face) épaissie vers
        la caméra. trous : contours intérieurs, évidés. Les bords sont
        arrondis à la fin par un remaillage en voxels lissé (voir _finir),
        qui tient sur toutes les formes, pointes et creux compris."""
        cu = bpy.data.curves.new("plaque", "CURVE")
        cu.dimensions = "2D"
        cu.fill_mode = "BOTH"
        cu.extrude = ep / 2
        for contour in [list(points)] + [list(x) for x in trous]:
            sp = cu.splines.new("POLY")
            sp.points.add(len(contour) - 1)
            for pt, (x, y) in zip(sp.points, contour):
                pt.co = (x, y, 0, 1)
            sp.use_cyclic_u = True
        tmp = bpy.data.objects.new("tmp", cu)
        self.sc.collection.objects.link(tmp)
        dg = bpy.context.evaluated_depsgraph_get()
        me = bpy.data.meshes.new_from_object(tmp.evaluated_get(dg))
        bpy.data.objects.remove(tmp)
        me.transform(Matrix.Rotation(math.pi / 2, 4, "X"))
        o = bpy.data.objects.new("plaque", me)
        self.sc.collection.objects.link(o)
        o.location = loc
        o.rotation_euler = _rad(rot)
        if c is None:
            return self._pose(o, None, 0)
        self._pose(o, c, 0)
        o["arrondi"] = biseau
        return o

    def texte(self, chaine, taille=1.0, ep=0.12, loc=(0, 0, 0), rot=(0, 0, 0), c="W", police=None, biseau=0.015):
        """Lettres en relief, posées dans le plan X, Z, face à la caméra.
        police : fichier de police (DejaVu Sans Bold par défaut)."""
        cu = bpy.data.curves.new("texte", "FONT")
        cu.body = chaine
        cu.font = bpy.data.fonts.load(police or POLICE)
        cu.size = taille
        cu.align_x = "CENTER"
        cu.align_y = "CENTER"
        cu.extrude = ep / 2
        cu.bevel_depth = biseau
        cu.bevel_resolution = 4
        cu.resolution_u = 12
        tmp = bpy.data.objects.new("tmp", cu)
        self.sc.collection.objects.link(tmp)
        dg = bpy.context.evaluated_depsgraph_get()
        me = bpy.data.meshes.new_from_object(tmp.evaluated_get(dg))
        bpy.data.objects.remove(tmp)
        me.transform(Matrix.Rotation(math.pi / 2, 4, "X"))
        o = bpy.data.objects.new("texte", me)
        self.sc.collection.objects.link(o)
        o.location = loc
        o.rotation_euler = _rad(rot)
        o.data.materials.append(self.m(c))
        return o

    def baton(self, p0, p1, r, c="M"):
        """Bâton aux bouts ronds entre deux points (une gélule)."""
        a, b = Vector(p0), Vector(p1)
        axe = b - a
        bpy.ops.mesh.primitive_cylinder_add(vertices=48, radius=r, depth=axe.length, location=(a + b) / 2)
        o = bpy.context.object
        o.rotation_mode = "QUATERNION"
        o.rotation_quaternion = axe.to_track_quat("Z", "Y")
        self._pose(o, c, 0)
        self.boule(r, tuple(a), c=c)
        self.boule(r, tuple(b), c=c)
        return o

    def pave(self, w, h, d, loc=(0, 0, 0), rot=(0, 0, 0), c="D", r=0.12):
        """Pavé aux coins arrondis (vue de face : largeur w, hauteur h,
        profondeur d vers la caméra)."""
        return self.boite((w, d, h), loc, rot, c, min(r, w / 2.05, h / 2.05, d / 2.05))

    def creuser(self, o, *decoupes):
        for d in decoupes:
            mod = o.modifiers.new("trou", "BOOLEAN")
            mod.operation = "DIFFERENCE"
            mod.object = d
            mod.solver = "EXACT"
        return o

    def unir(self, o, *autres):
        for d in autres:
            mod = o.modifiers.new("union", "BOOLEAN")
            mod.operation = "UNION"
            mod.object = d
            mod.solver = "EXACT"
            d.hide_render = True
            d.display_type = "WIRE"
            self.decoupes.append(d)
        return o

    # ---------- rendu ----------
    def _finir(self):
        for o in list(self.sc.objects):
            if o.type != "MESH" or o in self.decoupes:
                continue
            a = o.get("arrondi", 0)
            if a:
                rem = o.modifiers.new("voxels", "REMESH")
                rem.mode = "VOXEL"
                rem.voxel_size = max(0.006, a / 6)
                rem.use_smooth_shade = True
                lis = o.modifiers.new("lisse", "SMOOTH")
                lis.factor = 1.0
                lis.iterations = max(1, round((a / rem.voxel_size) ** 2 * 0.9))
            b = o.get("biseau", 0)
            if b:
                mod = o.modifiers.new("biseau", "BEVEL")
                mod.width = b
                mod.segments = 6
                mod.limit_method = "ANGLE"
                mod.angle_limit = math.radians(35)
                mod.use_clamp_overlap = False
                mod.harden_normals = False
            for p in o.data.polygons:
                p.use_smooth = True
            if b:
                o.modifiers.new("normales", "WEIGHTED_NORMAL").keep_sharp = False

    def _cadrer(self):
        pts = []
        dg = bpy.context.evaluated_depsgraph_get()
        for o in self.sc.objects:
            if o.hide_render or o.type not in ("MESH", "CURVE"):
                continue
            ev = o.evaluated_get(dg)
            for v in ev.bound_box:
                pts.append(ev.matrix_world @ Vector(v))
        lo = Vector((min(p.x for p in pts), min(p.y for p in pts), min(p.z for p in pts)))
        hi = Vector((max(p.x for p in pts), max(p.y for p in pts), max(p.z for p in pts)))
        centre = (lo + hi) / 2
        rayon = (hi - lo).length / 2
        d = Vector(self.vue).normalized()
        cam = bpy.data.cameras.new("cam")
        cam.lens = 85
        cam.sensor_width = 36
        demi = math.atan(cam.sensor_width / 2 / cam.lens)
        distance = rayon / math.sin(demi) * 1.05
        o = bpy.data.objects.new("cam", cam)
        o.location = centre + d * distance
        o.rotation_euler = (-d).to_track_quat("-Z", "Y").to_euler()
        self.sc.collection.objects.link(o)
        self.sc.camera = o
        cam.clip_end = distance * 4
        # Lumières attachées à la caméra : même éclairage pour tous les angles.
        for nom, (x, y, z), force, taille in (
            ("cle", (-0.9, 0.2, 1.0), 1100, 0.6),
            ("douce", (1.1, -0.3, 0.2), 380, 1.0),
            ("contre", (0.2, 1.6, 1.4), 650, 0.8),
        ):
            lum = bpy.data.lights.new(nom, "AREA")
            lum.energy = force * (distance / 7) ** 2
            lum.size = taille * distance
            lo_ = bpy.data.objects.new(nom, lum)
            droite = d.cross(Vector((0, 0, 1))).normalized()
            haut = droite.cross(d).normalized()
            pos = centre + (d * (1 - y) * 0.9 + droite * (-x) + haut * z) * distance * 0.9
            if y > 1:   # lumière derrière l'objet
                pos = centre + (-d * 0.8 + haut * z * 0.6 + droite * x * 0.5) * distance
            lo_.location = pos
            lo_.rotation_euler = (centre - pos).to_track_quat("-Z", "Y").to_euler()
            self.sc.collection.objects.link(lo_)

    def rendre(self, chemin: str):
        self._finir()
        self._cadrer()
        self.sc.render.filepath = chemin
        self.sc.render.image_settings.file_format = "PNG"
        self.sc.render.image_settings.color_mode = "RGBA"
        self.sc.render.image_settings.color_depth = "8"
        bpy.ops.render.render(write_still=True)


def _aire(pts):
    return sum(x0 * y1 - x1 * y0 for (x0, y0), (x1, y1) in zip(pts, pts[1:] + pts[:1])) / 2


def _rad(rot):
    return tuple(math.radians(a) for a in rot)


# ---------- formes 2D utiles pour plaque() ----------
def cercle(r, cx=0.0, cy=0.0, n=64, a0=0.0, a1=360.0):
    plein = abs(a1 - a0) >= 360
    k = n if plein else n + 1
    return [(cx + r * math.cos(math.radians(a0 + (a1 - a0) * i / n)),
             cy + r * math.sin(math.radians(a0 + (a1 - a0) * i / n))) for i in range(k)]


def rect(w, h, r=0.0, cx=0.0, cy=0.0, n=10):
    if r <= 0:
        return [(cx - w / 2, cy - h / 2), (cx + w / 2, cy - h / 2), (cx + w / 2, cy + h / 2), (cx - w / 2, cy + h / 2)]
    r = min(r, w / 2, h / 2)
    pts = []
    for ox, oy, a0 in ((w / 2 - r, -h / 2 + r, -90), (w / 2 - r, h / 2 - r, 0), (-w / 2 + r, h / 2 - r, 90), (-w / 2 + r, -h / 2 + r, 180)):
        for i in range(n + 1):
            a = math.radians(a0 + 90 * i / n)
            pts.append((cx + ox + r * math.cos(a), cy + oy + r * math.sin(a)))
    return pts


def anneau_arc(R, r, a0, a1, n=48, cx=0.0, cy=0.0):
    """Arc épais (entre les rayons r et R) de a0 à a1 degrés."""
    ext = [(cx + R * math.cos(math.radians(a0 + (a1 - a0) * i / n)), cy + R * math.sin(math.radians(a0 + (a1 - a0) * i / n))) for i in range(n + 1)]
    inte = [(cx + r * math.cos(math.radians(a1 - (a1 - a0) * i / n)), cy + r * math.sin(math.radians(a1 - (a1 - a0) * i / n))) for i in range(n + 1)]
    return ext + inte


def coeur(s=1.0, n=80):
    pts = []
    for i in range(n):
        t = 2 * math.pi * i / n
        x = 16 * math.sin(t) ** 3
        y = 13 * math.cos(t) - 5 * math.cos(2 * t) - 2 * math.cos(3 * t) - math.cos(4 * t)
        pts.append((x / 17 * s, y / 17 * s))
    return pts


def etoile(R, r, branches=5, a0=90, cx=0.0, cy=0.0):
    pts = []
    for i in range(branches * 2):
        a = math.radians(a0 + 180 * i / branches)
        rr = R if i % 2 == 0 else r
        pts.append((cx + rr * math.cos(a), cy + rr * math.sin(a)))
    return pts


def goutte(s=1.0, n=60):
    pts = []
    for i in range(n):
        t = 2 * math.pi * i / n
        x = math.sin(t) * (1 - math.cos(t)) / 2 * 1.25
        y = -math.cos(t)
        pts.append((x * 0.75 * s, (y * 0.62 + 0.0) * s))
    # pointe en haut
    return [(x, -y) for x, y in pts]
