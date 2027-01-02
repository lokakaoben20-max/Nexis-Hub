"""Rendu Blender (Cycles, caméra orthographique, matières émissives) des
pictogrammes 2D bicolores des services, au format des icônes existantes :
192x192 RGBA, carré bleu clair arrondi, pictogramme bleu foncé + bleu vif."""
import math

import bpy  # bmesh n'existe qu'une fois bpy chargé
import bmesh  # noqa: I001

def srgb_lin(c):
    c = c / 255
    return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4

PAL = {
    "T": (206, 230, 253),   # carré
    "D": (0, 56, 250),      # bleu foncé
    "M": (105, 166, 252),   # bleu vif
    "L": (226, 240, 255),   # reflet clair
}
S = 192

class Icone:
    def __init__(self):
        self.z = 0.0
        self.items = []
    def _z(self):
        self.z += 0.01
        return self.z
    def poly(self, pts, col):
        self.items.append((pts, col, self._z()))
    def rrect(self, x0, y0, x1, y1, r, col, n=10):
        r = min(r, (x1 - x0) / 2, (y1 - y0) / 2)
        pts = []
        for cx, cy, a0 in ((x1 - r, y0 + r, -90), (x1 - r, y1 - r, 0), (x0 + r, y1 - r, 90), (x0 + r, y0 + r, 180)):
            for i in range(n + 1):
                a = math.radians(a0 + 90 * i / n)
                pts.append((cx + r * math.cos(a), cy + r * math.sin(a)))
        self.poly(pts, col)
    def circle(self, cx, cy, r, col, n=48):
        self.poly([(cx + r * math.cos(2 * math.pi * i / n), cy + r * math.sin(2 * math.pi * i / n)) for i in range(n)], col)
    def _stroke_pts(self, pts, w, col, round_caps=True):
        z = self._z()
        h = w / 2
        for (xa, ya), (xb, yb) in zip(pts, pts[1:]):
            dx, dy = xb - xa, yb - ya
            l = math.hypot(dx, dy) or 1
            nx, ny = -dy / l * h, dx / l * h
            self.items.append(([(xa + nx, ya + ny), (xb + nx, yb + ny), (xb - nx, yb - ny), (xa - nx, ya - ny)], col, z))
        joints = pts if round_caps else pts[1:-1]
        for (x, y) in joints:
            self.items.append(([(x + h * math.cos(2 * math.pi * i / 32), y + h * math.sin(2 * math.pi * i / 32)) for i in range(32)], col, z))
    def line(self, pts, w, col, round_caps=True):
        self._stroke_pts(pts, w, col, round_caps)
    def arc(self, cx, cy, r, a0, a1, w, col, n=40, round_caps=True):
        pts = [(cx + r * math.cos(math.radians(a0 + (a1 - a0) * i / n)), cy + r * math.sin(math.radians(a0 + (a1 - a0) * i / n))) for i in range(n + 1)]
        self._stroke_pts(pts, w, col, round_caps)

def carre(ic):
    ic.rrect(0, 18, 192, 174, 24, "T", n=16)

def scene_vide():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    sc.render.engine = "CYCLES"
    sc.cycles.samples = 64
    sc.cycles.device = "CPU"
    sc.render.resolution_x = sc.render.resolution_y = S
    sc.render.resolution_percentage = 100
    sc.render.film_transparent = True
    sc.render.filter_size = 1.2
    sc.view_settings.view_transform = "Standard"
    sc.view_settings.look = "None"
    sc.render.image_settings.file_format = "PNG"
    sc.render.image_settings.color_mode = "RGBA"
    w = bpy.data.worlds.new("w"); w.color = (0, 0, 0); sc.world = w
    cam = bpy.data.cameras.new("cam"); cam.type = "ORTHO"; cam.ortho_scale = S
    o = bpy.data.objects.new("cam", cam); o.location = (S / 2, S / 2, 10)
    sc.collection.objects.link(o); sc.camera = o
    mats = {}
    for k, (r, g, b) in PAL.items():
        m = bpy.data.materials.new(k); m.use_nodes = True
        nt = m.node_tree; nt.nodes.clear()
        e = nt.nodes.new("ShaderNodeEmission"); e.inputs[0].default_value = (srgb_lin(r), srgb_lin(g), srgb_lin(b), 1)
        out = nt.nodes.new("ShaderNodeOutputMaterial"); nt.links.new(e.outputs[0], out.inputs[0])
        mats[k] = m
    return sc, mats

def rendre(ic, chemin):
    sc, mats = scene_vide()
    for i, (pts, col, z) in enumerate(ic.items):
        me = bpy.data.meshes.new(f"m{i}")
        bm = bmesh.new()
        vs = [bm.verts.new((x, S - y, z)) for x, y in pts]
        f = bm.faces.new(vs)
        bmesh.ops.triangulate(bm, faces=[f])
        bm.to_mesh(me); bm.free()
        me.materials.append(mats[col])
        ob = bpy.data.objects.new(f"o{i}", me); sc.collection.objects.link(ob)
    sc.render.filepath = chemin
    bpy.ops.render.render(write_still=True)
