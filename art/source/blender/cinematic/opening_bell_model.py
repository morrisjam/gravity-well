"""The Bell (Oracle A): a colossal floating reliquary helm shaped like a cathedral bell.

Cinematic-only for now (it may become a fighter later). Built entirely by script from the
"Oracle A" concept (art/reference/concept/third_fighter/oracle_a.png):

  * the bell: blackened iron and pewter armour plates, riveted bands and straps, engraved
    gothic tracery (a generated bump image), a heraldic crest (a shield with the well rings);
  * ONE great void eye in an almond socket: a black pupil ringed by molten gold, behind two
    heavy iron lids that close like a doll's eye (key BELL["lids"] / set_eye_open());
  * a crown of tall gothic spires over an arcaded gallery;
  * beneath it: tangled cables, a short vestigial armoured spine, three lantern censers on
    chains with gold cores and gold-lit smoke;
  * four gold crystal shards orbiting, points outward.

Gold is the only accent colour (James, 2026-12-09: violet belongs to the Void Seer alone).
Units are metres at scale 1: the body is 7 m tall from the
mouth to the crown plate and 7.5 m across the mouth; the spires reach about 10.6 m. The root
empty sits at the body's centre (z = 3.5 above the mouth), so tilting it pivots naturally.

Import from a shot script:

    import opening_bell_model as BM
    bell = BM.build_bell(collection, scale=1.4)
    bell["root"].location = (0, 0, 21)
    BM.set_eye_open(bell, 0.0, frame=1); BM.set_eye_open(bell, 1.0, frame=300)

Or render a turnaround still on its own (Cycles; the desktop GPU through desk_render.sh):

    blender -b --factory-startup --python opening_bell_model.py -- --turnaround --out DIR [--eevee] [--res 50]
"""

from __future__ import annotations

import math
import random
import sys
import time
from pathlib import Path
from typing import Dict, List, Optional, Sequence, Tuple

import bpy
import bmesh
from mathutils import Matrix, Vector

SCRIPT = Path(__file__).resolve()

GOLD = (0.887, 0.624, 0.209)      # emission colour (linear): pale white-gold, sRGB #f2cf7e (the fighter accent;
                                  # kept clear of Vanguard's amber #ffc23a)
VIOLET = GOLD                      # (older name; violet now belongs to the Void Seer alone)
GOLD_HOT = (1.0, 0.879, 0.604)    # the white-hot core of the iris ring, sRGB #fff1cc
VIOLET_HOT = GOLD_HOT
IRON = (0.034, 0.032, 0.037)
PEWTER = (0.30, 0.29, 0.31)

EYE_Z = 3.95           # eye centre height above the mouth
EYE_R = 0.68           # eyeball radius
ALMOND_W = 0.92        # socket half-width
ALMOND_H = 0.53        # socket half-height
CREST_Z = 5.6


def _srgb(h: str) -> Tuple[float, float, float, float]:
    h = h.lstrip("#")
    out = []
    for i in (0, 2, 4):
        c = int(h[i:i + 2], 16) / 255.0
        out.append(c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4)
    return (out[0], out[1], out[2], 1.0)


# ---------------------------------------------------------------------------------------
# Profiles
# ---------------------------------------------------------------------------------------

# (radius, height) of the outer skin, mouth to shoulder; the inner skin follows.
OUTER = [(4.02, 0.0), (4.16, 0.05), (4.18, 0.18), (3.96, 0.34), (3.52, 0.62), (3.06, 0.98), (2.62, 1.45),
         (2.26, 2.0), (2.00, 2.6), (1.84, 3.25), (1.76, 4.0), (1.73, 5.0), (1.72, 6.0), (1.70, 6.66),
         (1.62, 6.85)]
INNER = [(1.54, 6.66), (1.55, 6.0), (1.56, 5.0), (1.59, 4.0), (1.67, 3.25), (1.83, 2.6), (2.09, 2.0),
         (2.45, 1.45), (2.88, 0.98), (3.34, 0.62), (3.78, 0.34), (3.92, 0.12), (3.93, 0.0)]


def outer_r(z: float) -> float:
    """Outer skin radius at height z (linear between profile points)."""
    pts = OUTER
    if z <= pts[0][1]:
        return pts[0][0]
    for (r0, z0), (r1, z1) in zip(pts, pts[1:]):
        if z <= z1:
            t = (z - z0) / max(z1 - z0, 1e-6)
            return r0 + (r1 - r0) * t
    return pts[-1][0]


def inner_r(z: float) -> float:
    pts = list(reversed(INNER))
    if z <= pts[0][1]:
        return pts[0][0]
    for (r0, z0), (r1, z1) in zip(pts, pts[1:]):
        if z <= z1:
            t = (z - z0) / max(z1 - z0, 1e-6)
            return r0 + (r1 - r0) * t
    return pts[-1][0]


# ---------------------------------------------------------------------------------------
# Mesh helpers
# ---------------------------------------------------------------------------------------


def mesh_obj(name: str, verts, faces, coll, smooth: bool = True, mat=None):
    me = bpy.data.meshes.new(name)
    me.from_pydata([tuple(v) for v in verts], [], [tuple(f) for f in faces])
    me.validate()
    if smooth:
        me.polygons.foreach_set("use_smooth", [True] * len(me.polygons))
    me.update()
    ob = bpy.data.objects.new(name, me)
    coll.objects.link(ob)
    if mat is not None:
        me.materials.append(mat)
    return ob


def lathe(name: str, profile: Sequence[Tuple[float, float]], coll, segs: int = 160, closed: bool = True, mat=None,
          a0: float = 0.0, a1: float = 2 * math.pi):
    """Revolve (r, z) points about Z. closed=True joins the last profile point to the first."""
    full = abs(a1 - a0 - 2 * math.pi) < 1e-6
    n_ang = segs if full else segs + 1
    verts, faces = [], []
    for j in range(n_ang):
        a = a0 + (a1 - a0) * j / segs
        ca, sa = math.cos(a), math.sin(a)
        for r, z in profile:
            verts.append((r * sa, -r * ca, z))   # angle 0 = the front (-Y)
    npf = len(profile)
    rng_p = npf if closed else npf - 1
    for j in range(segs):
        j1 = (j + 1) % n_ang if full else j + 1
        for i in range(rng_p):
            i1 = (i + 1) % npf
            faces.append((j * npf + i, j1 * npf + i, j1 * npf + i1, j * npf + i1))
    ob = mesh_obj(name, verts, faces, coll, mat=mat)
    bm = bmesh.new()
    bm.from_mesh(ob.data)
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-5)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(ob.data)
    bm.free()
    return ob


def prism(name: str, outline: Sequence[Tuple[float, float]], depth: float, coll, mat=None, cap_back: bool = True,
          cap_front: bool = True):
    """Extrude a 2D outline (x, z) along +Y from y=0 to y=depth."""
    n = len(outline)
    verts = [(x, 0.0, z) for x, z in outline] + [(x, depth, z) for x, z in outline]
    faces = [(i, (i + 1) % n, n + (i + 1) % n, n + i) for i in range(n)]
    if cap_front:
        faces.append(tuple(reversed(range(n))))
    if cap_back:
        faces.append(tuple(range(n, 2 * n)))
    ob = mesh_obj(name, verts, faces, coll, smooth=False, mat=mat)
    bm = bmesh.new()
    bm.from_mesh(ob.data)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(ob.data)
    bm.free()
    return ob


def bake_modifiers(ob) -> None:
    bpy.context.view_layer.update()
    dg = bpy.context.evaluated_depsgraph_get()
    ev = ob.evaluated_get(dg)
    me = bpy.data.meshes.new_from_object(ev)
    old = ob.data
    ob.modifiers.clear()
    ob.data = me
    if old.users == 0:
        bpy.data.meshes.remove(old)


def almond(w: float, h: float, n: int = 48) -> List[Tuple[float, float]]:
    """A vesica (two circular arcs) outline, pointed at +-w, bulging +-h."""
    R = (w * w + h * h) / (2 * h)
    c = R - h
    a = math.asin(w / R)
    pts = []
    for i in range(n + 1):           # upper arc, left to right
        t = -a + 2 * a * i / n
        pts.append((R * math.sin(t), -c + R * math.cos(t)))
    for i in range(1, n):            # lower arc, right to left
        t = a - 2 * a * i / n
        pts.append((R * math.sin(t), c - R * math.cos(t)))
    return pts


def wrap_to_bell(x: float, z: float, lift: float) -> Vector:
    """Place a point drawn flat on the front (x across, z up) onto the outer skin, `lift` out."""
    r = outer_r(z) + lift
    a = x / max(r, 1e-6)
    return Vector((r * math.sin(a), -r * math.cos(a), z))


def tube_curve(name: str, pts: Sequence[Vector], radius: float, coll, mat=None, res: int = 6, taper=None):
    cu = bpy.data.curves.new(name, "CURVE")
    cu.dimensions = "3D"
    cu.bevel_depth = radius
    cu.bevel_resolution = 2
    cu.use_fill_caps = True
    sp = cu.splines.new("POLY")
    sp.points.add(len(pts) - 1)
    for i, p in enumerate(pts):
        w = 1.0 if taper is None else taper(i / max(len(pts) - 1, 1))
        sp.points[i].co = (p.x, p.y, p.z, 1.0)
        sp.points[i].radius = w
    ob = bpy.data.objects.new(name, cu)
    coll.objects.link(ob)
    if mat is not None:
        cu.materials.append(mat)
    return ob


# ---------------------------------------------------------------------------------------
# Materials
# ---------------------------------------------------------------------------------------


class NB:
    def __init__(self, tree):
        self.tree, self.nodes, self.links = tree, tree.nodes, tree.links

    def node(self, kind, **props):
        n = self.nodes.new(kind)
        for k, v in props.items():
            setattr(n, k, v)
        return n

    def put(self, sock, v):
        if v is None:
            return
        if isinstance(v, bpy.types.NodeSocket):
            self.links.new(v, sock)
        else:
            sock.default_value = v

    def math(self, op, a, b=None, clamp=False):
        n = self.node("ShaderNodeMath", operation=op, use_clamp=clamp)
        self.put(n.inputs[0], a)
        self.put(n.inputs[1], b)
        return n.outputs[0]

    def mix(self, fac, a, b, blend="MIX"):
        n = self.node("ShaderNodeMix", data_type="RGBA", blend_type=blend)
        s = {x.identifier: x for x in n.inputs}
        self.put(s["Factor_Float"], fac)
        self.put(s["A_Color"], a)
        self.put(s["B_Color"], b)
        return {x.identifier: x for x in n.outputs}["Result_Color"]

    def noise(self, vec, scale, detail=2.0, rough=0.5, dims="3D", w=None):
        n = self.node("ShaderNodeTexNoise", noise_dimensions=dims)
        self.put(n.inputs["Vector"], vec)
        if w is not None:
            self.put(n.inputs["W"], w)
        n.inputs["Scale"].default_value = scale
        n.inputs["Detail"].default_value = detail
        n.inputs["Roughness"].default_value = rough
        return n.outputs["Fac"]

    def ramp(self, fac, a0, a1, b0, b1):
        n = self.node("ShaderNodeMapRange", clamp=True)
        self.put(n.inputs["Value"], fac)
        n.inputs["From Min"].default_value = a0
        n.inputs["From Max"].default_value = a1
        n.inputs["To Min"].default_value = b0
        n.inputs["To Max"].default_value = b1
        return n.outputs["Result"]


def new_mat(name):
    m = bpy.data.materials.new(name)
    try:
        m.use_nodes = True
    except Exception:
        pass
    m.node_tree.nodes.clear()
    nb = NB(m.node_tree)
    out = nb.node("ShaderNodeOutputMaterial")
    return m, nb, out


_TRACERY = None


def tracery_image(w: int = 1024, h: int = 512):
    """One tile of engraved gothic tracery (a lancet pair under a quatrefoil), as a height map:
    1 = flat plate, 0 = the engraved line."""
    global _TRACERY
    if _TRACERY is not None:
        return _TRACERY
    import numpy as np
    u = (np.arange(w) + 0.5) / w
    v = (np.arange(h) + 0.5) / h
    U, V = np.meshgrid(u, v)
    X = (U - 0.5) * 2.0          # -1..1 across the tile
    Z = V * 2.0                  # 0..2 up the tile (aspect 1:1 in tile units)
    lw = 0.022
    d = np.full_like(X, 9.0)

    def arch(cx, half, spring, top_stretch=1.0):
        # pointed arch of span 2*half springing at z=spring: two circles of radius 2*half
        R = 2 * half
        l = np.hypot(X - (cx + half), (Z - spring) / top_stretch) - R    # left arc (centre right)
        r = np.hypot(X - (cx - half), (Z - spring) / top_stretch) - R
        inside_top = (Z >= spring)
        dd = np.where(inside_top & (X < cx), np.abs(l), 9.0)
        dd = np.minimum(dd, np.where(inside_top & (X >= cx), np.abs(r), 9.0))
        # clip the arcs above the apex
        apex = spring + top_stretch * math.sqrt(R * R - half * half)
        dd = np.where(Z > apex + lw, 9.0, dd)
        jambs = np.where(Z < spring, np.minimum(np.abs(X - (cx - half)), np.abs(X - (cx + half))), 9.0)
        jambs = np.where(Z < 0.08, 9.0, jambs)
        return np.minimum(dd, jambs)

    d = np.minimum(d, arch(0.0, 0.86, 0.85, 0.9))            # the outer lancet
    d = np.minimum(d, arch(-0.43, 0.36, 0.75, 0.9))          # two inner lights
    d = np.minimum(d, arch(0.43, 0.36, 0.75, 0.9))
    # quatrefoil in the head of the arch
    qc = np.array([0.0, 1.47])
    for ox, oz in ((0.13, 0.0), (-0.13, 0.0), (0.0, 0.13), (0.0, -0.13)):
        d = np.minimum(d, np.abs(np.hypot(X - qc[0] - ox, Z - qc[1] - oz) - 0.13))
    d = np.minimum(d, np.abs(np.hypot(X - qc[0], Z - qc[1]) - 0.31))
    # base line and a border at the tile's sides
    d = np.minimum(d, np.abs(Z - 0.06))
    d = np.minimum(d, np.abs(np.abs(X) - 0.99))
    hgt = np.clip((d - lw * 0.4) / lw, 0.0, 1.0)
    img = bpy.data.images.new("BELL_tracery", w, h, float_buffer=True, is_data=True)
    px = np.empty((h, w, 4), dtype=np.float32)
    px[..., 0] = px[..., 1] = px[..., 2] = hgt
    px[..., 3] = 1.0
    img.pixels.foreach_set(px.ravel())
    img.pack()
    _TRACERY = img
    return img


def iron_material(name: str = "BELL_iron", tracery: bool = False, base=IRON, pewter: float = 0.22,
                  rough: Tuple[float, float] = (0.30, 0.62), hammer: float = 0.25):
    """Blackened iron with tarnished pewter showing through, hammered and scratched."""
    m, nb, out = new_mat(name)
    base = tuple(base[:3]) + (1.0,)
    tc = nb.node("ShaderNodeTexCoord")
    o = tc.outputs["Object"]
    big = nb.noise(o, 0.55, detail=4.0, rough=0.6)
    mid = nb.noise(o, 3.5, detail=6.0, rough=0.55)
    tarnish = nb.ramp(nb.math("ADD", nb.math("MULTIPLY", big, 0.7), nb.math("MULTIPLY", mid, 0.3)), 0.52, 0.72, 0.0, 1.0)
    col = nb.mix(nb.math("MULTIPLY", tarnish, pewter), base, PEWTER + (1.0,))
    soot = nb.ramp(nb.noise(o, 1.4, detail=3.0), 0.35, 0.6, 0.0, 0.6)
    col = nb.mix(soot, col, (0.012, 0.011, 0.013, 1.0))
    rgh = nb.math("ADD", rough[0], nb.math("MULTIPLY", nb.noise(o, 6.0, detail=3.0), rough[1] - rough[0]))
    bsdf = nb.node("ShaderNodeBsdfPrincipled")
    nb.put(bsdf.inputs["Base Color"], col)
    bsdf.inputs["Metallic"].default_value = 0.92
    nb.put(bsdf.inputs["Roughness"], rgh)
    # hammered dents and fine scratches
    vor = nb.node("ShaderNodeTexVoronoi", feature="F1")
    nb.put(vor.inputs["Vector"], o)
    vor.inputs["Scale"].default_value = 7.0
    scratch_v = nb.node("ShaderNodeMapping")
    nb.put(scratch_v.inputs["Vector"], o)
    scratch_v.inputs["Scale"].default_value = (40.0, 40.0, 1.5)
    scratch = nb.ramp(nb.noise(scratch_v.outputs[0], 2.0, detail=2.0), 0.62, 0.66, 0.0, 1.0)
    height = nb.math("ADD", nb.math("MULTIPLY", vor.outputs["Distance"], hammer), nb.math("MULTIPLY", scratch, -0.05))
    bump = nb.node("ShaderNodeBump")
    bump.inputs["Strength"].default_value = 0.35
    bump.inputs["Distance"].default_value = 0.02
    nb.put(bump.inputs["Height"], height)
    normal = bump.outputs[0]
    if tracery:
        # cylindrical UV on the bell: u round the bell (16 tiles), v up the upper band
        sep = nb.node("ShaderNodeSeparateXYZ")
        nb.put(sep.inputs[0], o)
        ang = nb.math("ARCTAN2", sep.outputs[0], nb.math("MULTIPLY", sep.outputs[1], -1.0))
        uu = nb.math("MULTIPLY", nb.math("ADD", nb.math("DIVIDE", ang, 2 * math.pi), 0.5), 16.0)
        vv = nb.math("DIVIDE", nb.math("SUBTRACT", sep.outputs[2], 4.9), 1.72)
        comb = nb.node("ShaderNodeCombineXYZ")
        nb.put(comb.inputs[0], uu)
        nb.put(comb.inputs[1], vv)
        tex = nb.node("ShaderNodeTexImage", interpolation="Linear", extension="REPEAT")
        tex.image = tracery_image()
        nb.put(tex.inputs["Vector"], comb.outputs[0])
        band = nb.math("MULTIPLY", nb.ramp(sep.outputs[2], 4.9, 4.94, 0.0, 1.0), nb.ramp(sep.outputs[2], 6.6, 6.56, 0.0, 1.0))
        # lower register: the same tracery, squashed, round the flare
        vv2 = nb.math("DIVIDE", nb.math("SUBTRACT", sep.outputs[2], 1.1), 1.9)
        comb2 = nb.node("ShaderNodeCombineXYZ")
        nb.put(comb2.inputs[0], nb.math("MULTIPLY", uu, 1.5))
        nb.put(comb2.inputs[1], vv2)
        tex2 = nb.node("ShaderNodeTexImage", interpolation="Linear", extension="REPEAT")
        tex2.image = tracery_image()
        nb.put(tex2.inputs["Vector"], comb2.outputs[0])
        band2 = nb.math("MULTIPLY", nb.ramp(sep.outputs[2], 1.1, 1.14, 0.0, 1.0), nb.ramp(sep.outputs[2], 3.0, 2.96, 0.0, 1.0))
        eng1 = nb.math("MULTIPLY", nb.math("SUBTRACT", 1.0, tex.outputs["Color"]), band)
        eng2 = nb.math("MULTIPLY", nb.math("SUBTRACT", 1.0, tex2.outputs["Color"]), band2)
        engr = nb.math("MAXIMUM", eng1, eng2)
        b2 = nb.node("ShaderNodeBump")
        b2.inputs["Strength"].default_value = 0.9
        b2.inputs["Distance"].default_value = 0.012
        b2.invert = True
        nb.put(b2.inputs["Height"], engr)
        nb.put(b2.inputs["Normal"], normal)
        normal = b2.outputs[0]
        # the engraved grooves hold soot; their edges catch as pewter
        col2 = nb.mix(nb.math("MULTIPLY", engr, 0.85), col, (0.006, 0.005, 0.007, 1.0))
        nb.put(bsdf.inputs["Base Color"], col2)
    nb.put(bsdf.inputs["Normal"], normal)
    nb.links.new(bsdf.outputs[0], out.inputs["Surface"])
    return m


def glow_material(name: str, colour, strength: float, label: str = "glow"):
    m, nb, out = new_mat(name)
    em = nb.node("ShaderNodeEmission")
    em.inputs["Color"].default_value = tuple(colour) + (1.0,)
    v = nb.node("ShaderNodeValue", name=label, label=label)
    v.outputs[0].default_value = strength
    nb.put(em.inputs["Strength"], v.outputs[0])
    nb.links.new(em.outputs[0], out.inputs["Surface"])
    return m


def crystal_material():
    m, nb, out = new_mat("BELL_crystal")
    lw = nb.node("ShaderNodeLayerWeight")
    lw.inputs["Blend"].default_value = 0.35
    bsdf = nb.node("ShaderNodeBsdfPrincipled")
    bsdf.inputs["Base Color"].default_value = (0.86, 0.70, 0.36, 1.0)
    bsdf.inputs["Roughness"].default_value = 0.12
    bsdf.inputs["Transmission Weight"].default_value = 0.55
    bsdf.inputs["IOR"].default_value = 1.6
    bsdf.inputs["Emission Color"].default_value = VIOLET + (1.0,)
    v = nb.node("ShaderNodeValue", name="glow", label="glow")
    v.outputs[0].default_value = 1.6
    # brighter through the core (facing), edges stay glassy
    core = nb.math("MULTIPLY", nb.math("SUBTRACT", 1.0, lw.outputs["Facing"]), v.outputs[0])
    nb.put(bsdf.inputs["Emission Strength"], nb.math("ADD", core, nb.math("MULTIPLY", v.outputs[0], 0.25)))
    nb.links.new(bsdf.outputs[0], out.inputs["Surface"])
    return m


def eye_material():
    """The void eye: object space, looking down -Y. Black pupil, a molten-gold ring, black sclera."""
    m, nb, out = new_mat("BELL_eye")
    tc = nb.node("ShaderNodeTexCoord")
    sep = nb.node("ShaderNodeSeparateXYZ")
    nb.put(sep.inputs[0], tc.outputs["Object"])
    x, y, z = sep.outputs
    rr = nb.math("DIVIDE", nb.math("SQRT", nb.math("ADD", nb.math("MULTIPLY", x, x), nb.math("MULTIPLY", z, z))), EYE_R)
    ang = nb.math("ARCTAN2", z, x)
    dil = nb.node("ShaderNodeValue", name="pupil", label="pupil")
    dil.outputs[0].default_value = 0.34
    glow = nb.node("ShaderNodeValue", name="glow", label="glow")
    glow.outputs[0].default_value = 2.2
    pupil = dil.outputs[0]
    rim_in = nb.ramp(nb.math("SUBTRACT", rr, pupil), -0.015, 0.02, 0.0, 1.0)
    outer = nb.ramp(rr, 0.60, 0.47, 0.0, 1.0)
    # radial streaks in the iris
    c = nb.node("ShaderNodeCombineXYZ")
    nb.put(c.inputs[0], nb.math("MULTIPLY", ang, 3.0))
    nb.put(c.inputs[1], nb.math("MULTIPLY", rr, 1.5))
    streak = nb.noise(c.outputs[0], 3.0, detail=4.0, rough=0.6)
    iris = nb.math("MULTIPLY", rim_in, outer)
    hot = nb.ramp(nb.math("SUBTRACT", rr, pupil), 0.0, 0.06, 1.0, 0.0)
    colr = nb.mix(hot, VIOLET + (1.0,), VIOLET_HOT + (1.0,))
    strength = nb.math("MULTIPLY", nb.math("MULTIPLY", iris, nb.ramp(streak, 0.3, 0.7, 0.45, 1.3)), glow.outputs[0])
    em = nb.node("ShaderNodeEmission")
    nb.put(em.inputs["Color"], colr)
    nb.put(em.inputs["Strength"], strength)
    gloss = nb.node("ShaderNodeBsdfPrincipled")
    gloss.inputs["Base Color"].default_value = (0.002, 0.0015, 0.003, 1.0)
    gloss.inputs["Roughness"].default_value = 0.06
    gloss.inputs["Coat Weight"].default_value = 1.0
    add = nb.node("ShaderNodeAddShader")
    nb.links.new(gloss.outputs[0], add.inputs[0])
    nb.links.new(em.outputs[0], add.inputs[1])
    nb.links.new(add.outputs[0], out.inputs["Surface"])
    return m


def smoke_material():
    m, nb, out = new_mat("BELL_censer_smoke")
    tc = nb.node("ShaderNodeTexCoord")
    sep = nb.node("ShaderNodeSeparateXYZ")
    nb.put(sep.inputs[0], tc.outputs["Generated"])
    t = nb.node("ShaderNodeValue", name="time", label="time")
    mp = nb.node("ShaderNodeMapping")
    nb.put(mp.inputs["Vector"], tc.outputs["Object"])
    n1 = nb.noise(mp.outputs[0], 2.2, detail=5.0, rough=0.6, dims="4D", w=t.outputs[0])
    wisp = nb.ramp(n1, 0.48, 0.75, 0.0, 1.0)
    # fade out toward the box's edges and its top
    gx, gy, gz = sep.outputs
    edge = nb.math("MULTIPLY", nb.ramp(nb.math("ABSOLUTE", nb.math("SUBTRACT", gx, 0.5)), 0.5, 0.15, 0.0, 1.0),
                   nb.ramp(nb.math("ABSOLUTE", nb.math("SUBTRACT", gy, 0.5)), 0.5, 0.15, 0.0, 1.0))
    up = nb.math("MULTIPLY", nb.ramp(gz, 0.0, 0.1, 0.0, 1.0), nb.ramp(gz, 1.0, 0.35, 0.0, 1.0))
    dens = nb.math("MULTIPLY", nb.math("MULTIPLY", wisp, edge), up)
    vol = nb.node("ShaderNodeVolumePrincipled")
    vol.inputs["Color"].default_value = (0.66, 0.56, 0.42, 1.0)
    nb.put(vol.inputs["Density"], nb.math("MULTIPLY", dens, 1.6))
    vol.inputs["Emission Color"].default_value = VIOLET + (1.0,)
    nb.put(vol.inputs["Emission Strength"], nb.math("MULTIPLY", dens, 0.5))
    nb.links.new(vol.outputs[0], out.inputs["Volume"])
    return m


# ---------------------------------------------------------------------------------------
# Parts
# ---------------------------------------------------------------------------------------


def build_body(coll, mats):
    prof = OUTER + [(1.10, 6.85)] + [(1.10, 6.70)] + INNER
    body = lathe("BELL_body", prof, coll, segs=192, closed=True, mat=mats["skin"])
    # the eye socket: an almond prism through the front wall
    cut = prism("BELL_socket_cut", [(x, z + EYE_Z) for x, z in almond(ALMOND_W, ALMOND_H)], 1.4, coll)
    cut.location = (0.0, -2.6, 0.0)
    mod = body.modifiers.new("socket", "BOOLEAN")
    mod.operation = "DIFFERENCE"
    mod.object = cut
    try:
        mod.solver = "EXACT"
    except TypeError:
        pass
    bake_modifiers(body)
    bpy.data.objects.remove(cut)
    # socket walls: the almond tube back into the wall, capped at the back
    eye_c_y = -(outer_r(EYE_Z) - EYE_R)
    tube = prism("BELL_socket", [(x, z + EYE_Z) for x, z in almond(ALMOND_W * 0.995, ALMOND_H * 0.995)], 1.0, coll,
                 mat=mats["dark"], cap_front=False)
    tube.location = (0.0, -outer_r(EYE_Z) - 0.02, 0.0)
    for p in tube.data.polygons:
        p.use_smooth = False
    # flip normals so the tube's inside renders as its front
    bm = bmesh.new()
    bm.from_mesh(tube.data)
    bmesh.ops.reverse_faces(bm, faces=bm.faces)
    bm.to_mesh(tube.data)
    bm.free()
    return body, eye_c_y


def build_bands(coll, mats):
    """Raised riveted bands round the bell and vertical plate straps."""
    objs = []
    bands = [(0.10, 0.10, 0.06), (0.98, 0.09, 0.05), (3.10, 0.12, 0.05), (4.80, 0.10, 0.05), (6.70, 0.12, 0.06)]
    for k, (zc, hh, lift) in enumerate(bands):
        prof = []
        for (dz, dl) in ((-hh, 0.0), (-hh, lift * 0.8), (-hh * 0.6, lift), (hh * 0.6, lift), (hh, lift * 0.8), (hh, 0.0)):
            z = zc + dz
            prof.append((outer_r(z) - 0.01 + dl, z))
        prof.append((outer_r(zc) - 0.04, zc))
        objs.append(lathe(f"BELL_band{k}", prof, coll, segs=192, closed=True, mat=mats["trim"]))
    # vertical straps (skipping the eye and crest), following the skin
    straps_v, straps_f = [], []
    n_straps = 16
    for s in range(n_straps):
        a = 2 * math.pi * (s + 0.5) / n_straps
        if abs(math.atan2(math.sin(a), math.cos(a))) < 0.45:
            continue
        zs = [0.18 + (6.62 - 0.18) * i / 40 for i in range(41)]
        base = len(straps_v)
        for z in zs:
            r = outer_r(z)
            for dx, dl in ((-0.07, -0.01), (-0.05, 0.035), (0.05, 0.035), (0.07, -0.01)):
                aa = a + dx / r
                rr = r + dl
                straps_v.append((rr * math.sin(aa), -rr * math.cos(aa), z))
        for i in range(len(zs) - 1):
            for j in range(3):
                p0 = base + i * 4 + j
                straps_f.append((p0, p0 + 1, p0 + 5, p0 + 4))
    objs.append(mesh_obj("BELL_straps", straps_v, straps_f, coll, smooth=True, mat=mats["trim"]))
    # rivets: instanced little domes along the bands and straps
    rv = []
    for zc, _hh, lift in bands:
        r = outer_r(zc) + lift
        n = int(2 * math.pi * r / 0.32)
        for i in range(n):
            a = 2 * math.pi * (i + 0.5) / n
            rv.append((a, zc, r))
    for s in range(n_straps):
        a = 2 * math.pi * (s + 0.5) / n_straps
        if abs(math.atan2(math.sin(a), math.cos(a))) < 0.45:
            continue
        for i in range(12):
            z = 0.45 + i * 0.55
            if z > 6.6:
                break
            rv.append((a, z, outer_r(z) + 0.035))
    verts, faces = [], []
    ico = bmesh.new()
    bmesh.ops.create_icosphere(ico, subdivisions=1, radius=0.035)
    iv = [v.co.copy() for v in ico.verts]
    ifc = [[v.index for v in f.verts] for f in ico.faces]
    ico.free()
    for a, z, r in rv:
        c = Vector((r * math.sin(a), -r * math.cos(a), z))
        b = len(verts)
        verts.extend([c + Vector((v.x, v.y, v.z * 0.8)) for v in iv])
        faces.extend([[b + i for i in f] for f in ifc])
    objs.append(mesh_obj("BELL_rivets", verts, faces, coll, smooth=True, mat=mats["trim"]))
    return objs


def build_eye(coll, mats, eye_c_y):
    """Eyeball, the two lids (pivoting about the eye centre) and the heavy brow frame."""
    pivot = bpy.data.objects.new("BELL_eye_pivot", None)
    coll.objects.link(pivot)
    pivot.location = (0.0, eye_c_y, EYE_Z)
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=64, v_segments=32, radius=EYE_R)
    me = bpy.data.meshes.new("BELL_eyeball")
    bm.to_mesh(me)
    bm.free()
    me.polygons.foreach_set("use_smooth", [True] * len(me.polygons))
    eyeball = bpy.data.objects.new("BELL_eyeball", me)
    coll.objects.link(eyeball)
    eyeball.parent = pivot
    me.materials.append(mats["eye"])
    lids = {}
    for side in ("upper", "lower"):
        bm = bmesh.new()
        bmesh.ops.create_uvsphere(bm, u_segments=64, v_segments=32, radius=EYE_R + 0.05)
        kill = []
        for f in bm.faces:
            c = f.calc_center_median()
            if c.y > -0.12 or abs(c.x) > ALMOND_W * 1.02 or (side == "upper" and c.z < -0.004) or (side == "lower" and c.z > 0.004):
                kill.append(f)
        bmesh.ops.delete(bm, geom=kill, context="FACES")
        bmesh.ops.solidify(bm, geom=bm.faces[:], thickness=0.045)
        lme = bpy.data.meshes.new(f"BELL_lid_{side}")
        bm.to_mesh(lme)
        bm.free()
        lme.polygons.foreach_set("use_smooth", [True] * len(lme.polygons))
        lid = bpy.data.objects.new(f"BELL_lid_{side}", lme)
        coll.objects.link(lid)
        lid.parent = pivot
        lme.materials.append(mats["trim"])
        lids[side] = lid
    # the brow frame: a heavy almond rim round the socket, sitting on the skin
    pts = almond(ALMOND_W + 0.05, ALMOND_H + 0.05, 64)
    frame_pts = [wrap_to_bell(x, z + EYE_Z, 0.03) for x, z in pts]
    frame_pts.append(frame_pts[0])
    brow = tube_curve("BELL_brow", frame_pts, 0.075, coll, mat=mats["trim"])
    # a cheek seam running down from the socket (from the concept), and a ridge over it
    seam = [wrap_to_bell(0.0, z, 0.012) for z in (EYE_Z - ALMOND_H - 0.12, 3.18)]
    tube_curve("BELL_seam", [seam[0].lerp(seam[1], t / 6) for t in range(7)], 0.03, coll, mat=mats["trim"])
    return {"pivot": pivot, "eyeball": eyeball, "lids": lids, "brow": brow}


def build_crest(coll, mats):
    """A heater shield with a crown, charged with the well rings."""
    w, h = 0.46, 0.62
    pts = []
    n = 24
    pts.append((-w, h * 0.5))
    pts.append((w, h * 0.5))
    for i in range(n + 1):
        t = i / n
        a = math.pi * 0.5 * t
        x = w * math.cos(a)
        z = h * 0.5 - (h * 1.0) * math.sin(a)
        pts.append((x * (1 - 0.15 * t), z))
    for i in range(1, n + 1):
        t = 1 - i / n
        a = math.pi * 0.5 * t
        x = -w * math.cos(a)
        z = h * 0.5 - (h * 1.0) * math.sin(a)
        pts.append((x * (1 - 0.15 * t), z))
    pts = pts[1:]   # start at the top right corner, round the bottom, back to the top left
    # extruded plate, wrapped to the skin
    verts, faces = [], []
    for lift in (0.0, 0.04):
        for x, z in pts:
            verts.append(tuple(wrap_to_bell(x, z + CREST_Z, lift)))
    m = len(pts)
    faces.append(tuple(range(m, 2 * m)))
    faces.append(tuple(reversed(range(m))))
    for i in range(m):
        faces.append((i, (i + 1) % m, m + (i + 1) % m, m + i))
    shield = mesh_obj("BELL_crest", verts, faces, coll, smooth=False, mat=mats["trim"])
    bm = bmesh.new()
    bm.from_mesh(shield.data)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(shield.data)
    bm.free()
    # border, the rings and a bar
    border = [wrap_to_bell(x * 0.9, z * 0.9 + CREST_Z - 0.02, 0.05) for x, z in pts] + []
    border.append(border[0])
    tube_curve("BELL_crest_border", border, 0.016, coll, mat=mats["trim"])
    for rad in (0.21, 0.13):
        ring = [wrap_to_bell(rad * math.cos(2 * math.pi * i / 48), CREST_Z - 0.05 + rad * math.sin(2 * math.pi * i / 48), 0.055) for i in range(49)]
        tube_curve(f"BELL_crest_ring{rad}", ring, 0.018, coll, mat=mats["trim"])
    tube_curve("BELL_crest_bar", [wrap_to_bell(0.0, CREST_Z + 0.28 - 0.6 * t / 6, 0.06) for t in range(7)], 0.02, coll, mat=mats["trim"])
    # a small crown over the shield
    crown = []
    for i in range(5):
        x = -0.28 + 0.14 * i
        crown += [wrap_to_bell(x, CREST_Z + 0.38, 0.05), wrap_to_bell(x + 0.035, CREST_Z + 0.52 + 0.06 * (i % 2 == 0), 0.05),
                  wrap_to_bell(x + 0.07, CREST_Z + 0.38, 0.05)]
    tube_curve("BELL_crest_crown", crown, 0.018, coll, mat=mats["trim"])
    return shield


def spire_mesh(height: float, w: float, crockets: int, rng: random.Random):
    """Square pinnacle: shaft, gabled cap and a tall pyramid with crockets and a finial."""
    bm = bmesh.new()
    shaft_h = height * 0.42
    bmesh.ops.create_cube(bm, size=1.0)
    bmesh.ops.scale(bm, vec=(w, w, shaft_h), verts=bm.verts)
    bmesh.ops.translate(bm, vec=(0, 0, shaft_h / 2), verts=bm.verts)
    # cap ring
    ring = bmesh.ops.create_cube(bm, size=1.0)
    rv = ring["verts"]
    bmesh.ops.scale(bm, vec=(w * 1.35, w * 1.35, 0.06), verts=rv)
    bmesh.ops.translate(bm, vec=(0, 0, shaft_h), verts=rv)
    # pyramid
    top = height
    base_z = shaft_h + 0.03
    b = w * 0.62
    v0 = [bm.verts.new((x, y, base_z)) for x, y in ((-b, -b), (b, -b), (b, b), (-b, b))]
    apex = bm.verts.new((0, 0, top))
    for i in range(4):
        bm.faces.new((v0[i], v0[(i + 1) % 4], apex))
    bm.faces.new(tuple(reversed(v0)))
    # crockets: little hooked spikes on the four edges
    for k in range(crockets):
        t = (k + 1) / (crockets + 1)
        z = base_z + (top - base_z) * t
        e = b * (1 - t)
        for sx, sy in ((-1, -1), (1, -1), (1, 1), (-1, 1)):
            c = Vector((sx * e, sy * e, z))
            out = Vector((sx, sy, 0.0)).normalized()
            cone = bmesh.ops.create_cone(bm, cap_ends=True, segments=4, radius1=0.035, radius2=0.0, depth=0.16)
            q = out.to_track_quat("Z", "Y")
            m = Matrix.Translation(c + out * 0.06 + Vector((0, 0, 0.03))) @ (q.to_matrix().to_4x4()) @ Matrix.Rotation(math.radians(-35), 4, "X")
            bmesh.ops.transform(bm, matrix=m, verts=cone["verts"])
    fin = bmesh.ops.create_icosphere(bm, subdivisions=1, radius=w * 0.28)
    bmesh.ops.translate(bm, vec=(0, 0, top + w * 0.12), verts=fin["verts"])
    return bm


def build_crown(coll, mats, rng: random.Random):
    """A ring of pinnacles on the shoulder, with a pointed-arch gallery and gables between."""
    objs = []
    n = 12
    rc = 1.50
    verts, faces = [], []

    def add_bm(bm, mat4):
        base = len(verts)
        bm.verts.index_update()
        for v in bm.verts:
            verts.append(tuple(mat4 @ v.co))
        for f in bm.faces:
            faces.append([base + v.index for v in f.verts])

    for i in range(n):
        a = 2 * math.pi * i / n
        tall = (i % 3 == 0)
        h = (3.6 if tall else 2.5) + rng.uniform(-0.12, 0.12)
        bm = spire_mesh(h, 0.36 if tall else 0.27, 5 if tall else 3, rng)
        m = Matrix.Translation((rc * math.sin(a), -rc * math.cos(a), 6.85)) @ Matrix.Rotation(-a, 4, "Z")
        add_bm(bm, m)
        bm.free()
    spires = mesh_obj("BELL_spires", verts, faces, coll, smooth=False, mat=mats["trim"])
    # gallery: pointed arches between the pinnacles, with gables over them
    for i in range(n):
        a0 = 2 * math.pi * i / n
        a1 = 2 * math.pi * (i + 1) / n
        pts = []
        span = 14
        for k in range(span + 1):
            t = k / span
            a = a0 + (a1 - a0) * (0.12 + 0.76 * t)
            # pointed arch: z rises as two arcs meeting at the middle
            s = abs(t - 0.5) * 2.0
            z = 7.1 + 0.45 + 0.4 * math.sqrt(max(0.0, 1.0 - s * s)) * (1.0 - 0.3 * s)
            if k == 0 or k == span:
                z = 7.1
            pts.append(Vector((rc * math.sin(a), -rc * math.cos(a), z)))
        objs.append(tube_curve(f"BELL_arch{i}", pts, 0.045, coll, mat=mats["trim"]))
        # gable
        am = (a0 + a1) / 2
        g = [Vector((rc * 1.02 * math.sin(a), -rc * 1.02 * math.cos(a), z)) for a, z in
             ((a0 + (a1 - a0) * 0.1, 8.0), (am, 8.75 + rng.uniform(-0.05, 0.1)), (a0 + (a1 - a0) * 0.9, 8.0))]
        objs.append(tube_curve(f"BELL_gable{i}", g, 0.04, coll, mat=mats["trim"]))
        # mullion
        mz = [Vector((rc * 1.06 * math.sin(am), -rc * 1.06 * math.cos(am), z)) for z in (7.1, 7.9)]
        objs.append(tube_curve(f"BELL_mullion{i}", mz, 0.03, coll, mat=mats["trim"]))
    # a ring rail on top of the gallery and the crown plate
    rail = [Vector(((rc + 0.09) * math.sin(2 * math.pi * k / 96), -(rc + 0.09) * math.cos(2 * math.pi * k / 96), 8.02)) for k in range(97)]
    objs.append(tube_curve("BELL_rail", rail, 0.05, coll, mat=mats["trim"]))
    cap = lathe("BELL_crown_plate", [(0.0, 6.93), (1.62, 6.93), (1.62, 6.75), (0.0, 6.75)], coll, segs=96, mat=mats["dark"])
    # the arcade wall: a ring with a pointed-arch opening between every pair of pinnacles
    wall = lathe("BELL_arcade", [(rc - 0.07, 6.9), (rc + 0.07, 6.9), (rc + 0.07, 8.0), (rc - 0.07, 8.0)], coll, segs=144, mat=mats["trim"])
    arch_pts = []
    for k in range(17):
        t = k / 16
        s_ = abs(t - 0.5) * 2.0
        arch_pts.append(((t - 0.5) * 0.62, 7.1 + 0.45 + 0.4 * math.sqrt(max(0.0, 1 - s_ * s_)) * (1 - 0.3 * s_)))
    arch_pts = [(0.31, 7.1)] + arch_pts[::-1] + [(-0.31, 7.1)]
    arch_pts = [(-x, z) for x, z in arch_pts]
    cutters = []
    for i in range(n):
        am = 2 * math.pi * (i + 0.5) / n
        c = prism(f"BELL_arch_cut{i}", arch_pts, 0.6, coll)
        c.location = (rc * 1.2 * math.sin(am), -rc * 1.2 * math.cos(am), 0.0)
        c.rotation_euler = (0.0, 0.0, am)
        cutters.append(c)
    for c in cutters:
        mod = wall.modifiers.new(c.name, "BOOLEAN")
        mod.operation = "DIFFERENCE"
        mod.object = c
        try:
            mod.solver = "EXACT"
        except TypeError:
            pass
    bake_modifiers(wall)
    for c in cutters:
        bpy.data.objects.remove(c)
    objs.append(wall)
    objs.append(spires)
    objs.append(cap)
    return objs


def catenary(p0: Vector, p1: Vector, sag: float, n: int, wobble: float, rng: random.Random) -> List[Vector]:
    pts = []
    ph = rng.uniform(0, 6.28)
    for i in range(n):
        t = i / (n - 1)
        p = p0.lerp(p1, t)
        p.z -= sag * 4 * t * (1 - t)
        p.x += wobble * math.sin(t * 3.0 + ph) * 4 * t * (1 - t)
        p.y += wobble * math.cos(t * 2.3 + ph) * 4 * t * (1 - t)
        pts.append(p)
    return pts


def build_underside(coll, mats, rng: random.Random):
    """Tangled cables, the vestigial spine and three censers on chains."""
    out = {"cables": [], "censers": []}
    # The spine: armoured vertebrae hanging from the inner crown, tapering, a gentle S.
    spine_root = bpy.data.objects.new("BELL_spine_root", None)
    coll.objects.link(spine_root)
    spine_root.location = (0.0, 0.0, 6.5)
    verts, faces = [], []

    def add_bm(bm, mat4):
        base = len(verts)
        bm.verts.index_update()
        for v in bm.verts:
            verts.append(tuple(mat4 @ v.co))
        for f in bm.faces:
            faces.append([base + v.index for v in f.verts])

    nv = 26
    z = 0.0
    spine_pts = []
    for i in range(nv):
        t = i / (nv - 1)
        r = 0.36 * (1 - t) + 0.10 * t
        hgt = 0.30 * (1 - t) + 0.13 * t
        x = 0.10 * math.sin(t * 3.0)
        y = 0.18 * math.sin(t * 2.2 + 0.4)
        c = Vector((x, y, -z))
        spine_pts.append(c)
        bm = bmesh.new()
        bmesh.ops.create_cone(bm, cap_ends=True, segments=10, radius1=r * 0.85, radius2=r, depth=hgt)
        # a flared process front and back, and two side hooks
        for sgn in (-1, 1):
            cone = bmesh.ops.create_cone(bm, cap_ends=True, segments=4, radius1=r * 0.35, radius2=0.0, depth=r * 1.4)
            m = Matrix.Translation((0, sgn * r * 1.1, -hgt * 0.15)) @ Matrix.Rotation(math.radians(-90 * sgn - 25 * sgn), 4, "X")
            bmesh.ops.transform(bm, matrix=m, verts=cone["verts"])
            cone = bmesh.ops.create_cone(bm, cap_ends=True, segments=4, radius1=r * 0.22, radius2=0.0, depth=r * 1.0)
            m = Matrix.Translation((sgn * r * 1.0, 0, -hgt * 0.2)) @ Matrix.Rotation(math.radians(90 * sgn + 30 * sgn), 4, "Y")
            bmesh.ops.transform(bm, matrix=m, verts=cone["verts"])
        add_bm(bm, Matrix.Translation(c))
        bm.free()
        z += hgt + 0.07
    spine = mesh_obj("BELL_spine", verts, faces, coll, smooth=False, mat=mats["trim"])
    spine.parent = spine_root
    # a cable core threading the vertebrae
    tube_curve("BELL_spine_core", [p + Vector((0, 0, 0.0)) for p in spine_pts], 0.07, coll, mat=mats["cable"]).parent = spine_root
    out["spine"] = spine_root
    spine_tip = spine_root.location + spine_pts[-1]
    out["spine_len"] = z
    # Cables: from the inner wall and crown down into hanging loops, many ending in the spine.
    for k in range(30):
        a0 = rng.uniform(0, 2 * math.pi)
        z0 = rng.uniform(1.4, 6.2)
        r0 = inner_r(z0) - 0.06
        p0 = Vector((r0 * math.sin(a0), -r0 * math.cos(a0), z0))
        if rng.random() < 0.55:
            # into the spine
            t = rng.uniform(0.15, 0.85)
            idx = int(t * (nv - 1))
            p1 = spine_root.location + spine_pts[idx]
            sag = rng.uniform(1.2, 3.2)
        else:
            a1 = a0 + rng.uniform(0.6, 2.2) * (1 if rng.random() < 0.5 else -1)
            z1 = rng.uniform(1.0, 5.6)
            r1 = inner_r(z1) - 0.06
            p1 = Vector((r1 * math.sin(a1), -r1 * math.cos(a1), z1))
            sag = rng.uniform(2.2, 5.0)
        pts = catenary(p0, p1, sag, 24, rng.uniform(0.1, 0.5), rng)
        rad = rng.uniform(0.025, 0.075)
        ob = tube_curve(f"BELL_cable{k:02d}", pts, rad, coll, mat=mats["cable"])
        out["cables"].append(ob)
    # Censers: on chains from the rim's underside.
    for k, (ang, drop) in enumerate(((math.radians(145), 1.9), (math.radians(250), 2.7), (math.radians(28), 1.4))):
        r = 3.0
        anchor = Vector((r * math.sin(ang), -r * math.cos(ang), 0.9))
        piv = bpy.data.objects.new(f"BELL_censer_pivot{k}", None)
        coll.objects.link(piv)
        piv.location = anchor
        chain = tube_curve(f"BELL_censer_chain{k}", [Vector((0, 0, -drop * i / 8)) for i in range(9)], 0.018, coll, mat=mats["trim"])
        chain.parent = piv
        bm = bmesh.new()
        # cage body: top and bottom rings and six bars
        for zc, rr in ((0.0, 0.30), (-0.62, 0.30)):
            ring = bmesh.ops.create_cone(bm, cap_ends=True, segments=6, radius1=rr, radius2=rr, depth=0.06)
            bmesh.ops.translate(bm, vec=(0, 0, zc), verts=ring["verts"])
        for b in range(6):
            a = 2 * math.pi * b / 6
            bar = bmesh.ops.create_cube(bm, size=1.0)
            bmesh.ops.scale(bm, vec=(0.04, 0.04, 0.62), verts=bar["verts"])
            bmesh.ops.translate(bm, vec=(0.29 * math.cos(a), 0.29 * math.sin(a), -0.31), verts=bar["verts"])
        roof = bmesh.ops.create_cone(bm, cap_ends=True, segments=6, radius1=0.36, radius2=0.03, depth=0.42)
        bmesh.ops.translate(bm, vec=(0, 0, 0.22), verts=roof["verts"])
        cup = bmesh.ops.create_cone(bm, cap_ends=True, segments=6, radius1=0.04, radius2=0.33, depth=0.3)
        bmesh.ops.translate(bm, vec=(0, 0, -0.80), verts=cup["verts"])
        tip = bmesh.ops.create_cone(bm, cap_ends=True, segments=6, radius1=0.0, radius2=0.06, depth=0.34)
        bmesh.ops.translate(bm, vec=(0, 0, -1.08), verts=tip["verts"])
        me = bpy.data.meshes.new(f"BELL_censer{k}")
        bm.to_mesh(me)
        bm.free()
        cen = bpy.data.objects.new(f"BELL_censer{k}", me)
        coll.objects.link(cen)
        me.materials.append(mats["trim"])
        cen.parent = piv
        cen.location = (0, 0, -drop - 0.3)
        cen.scale = (1.7, 1.7, 1.7)
        # the glowing core
        bm = bmesh.new()
        bmesh.ops.create_icosphere(bm, subdivisions=2, radius=0.2)
        cme = bpy.data.meshes.new(f"BELL_censer_core{k}")
        bm.to_mesh(cme)
        bm.free()
        cme.polygons.foreach_set("use_smooth", [True] * len(cme.polygons))
        core = bpy.data.objects.new(f"BELL_censer_core{k}", cme)
        coll.objects.link(core)
        cme.materials.append(mats["censer_glow"])
        core.parent = cen
        core.location = (0, 0, -0.32)
        # smoke: a volume box rising from the censer, drifting up toward the bell
        bm = bmesh.new()
        bmesh.ops.create_cube(bm, size=1.0)
        sme = bpy.data.meshes.new(f"BELL_smoke{k}")
        bm.to_mesh(sme)
        bm.free()
        smoke = bpy.data.objects.new(f"BELL_smoke{k}", sme)
        coll.objects.link(smoke)
        sme.materials.append(mats["smoke"])
        smoke.parent = cen
        smoke.scale = (1.1, 1.1, 2.6)
        smoke.location = (0, 0, 1.0)
        smoke.visible_shadow = False
        out["censers"].append({"pivot": piv, "body": cen, "core": core, "smoke": smoke, "drop": drop})
    return out


def crystal_mesh(length: float, width: float, rng: random.Random):
    """A long, faceted, slightly irregular bipyramid pointing along +X, with a broken base."""
    bm = bmesh.new()
    n = 6
    ring = []
    for i in range(n):
        a = 2 * math.pi * i / n + rng.uniform(-0.12, 0.12)
        rr = width * rng.uniform(0.75, 1.1)
        ring.append(bm.verts.new((length * 0.18, rr * math.cos(a), rr * math.sin(a))))
    ring2 = []
    for i in range(n):
        a = 2 * math.pi * i / n + rng.uniform(-0.1, 0.1) + 0.3
        rr = width * rng.uniform(0.55, 0.8)
        ring2.append(bm.verts.new((-length * 0.12, rr * math.cos(a), rr * math.sin(a))))
    tip = bm.verts.new((length * 0.88, rng.uniform(-0.03, 0.03), rng.uniform(-0.03, 0.03)))
    butt = bm.verts.new((-length * 0.30, 0.0, 0.0))
    for i in range(n):
        j = (i + 1) % n
        bm.faces.new((ring[i], ring[j], tip))
        bm.faces.new((ring[j], ring[i], ring2[i], ring2[j]))
        bm.faces.new((ring2[j], ring2[i], butt))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    return bm


def build_shards(coll, mats, rng: random.Random):
    shards = []
    specs = ((6.0, 1.6, 4.2, 0.30), (6.8, -1.0, 3.8, -0.32), (5.9, 1.9, 3.6, math.pi - 0.28), (7.2, -0.6, 4.0, math.pi + 0.34))
    for k, (rad, dz, length, phase) in enumerate(specs):
        orbit = bpy.data.objects.new(f"BELL_shard_orbit{k}", None)
        coll.objects.link(orbit)
        orbit.location = (0.0, 0.0, 3.5 + dz)
        orbit.rotation_euler = (math.radians(rng.uniform(-10, 10)), math.radians(rng.uniform(-12, 12)), phase)
        bm = crystal_mesh(length, 0.30 + 0.05 * k, rng)
        me = bpy.data.meshes.new(f"BELL_shard{k}")
        bm.to_mesh(me)
        bm.free()
        ob = bpy.data.objects.new(f"BELL_shard{k}", me)
        coll.objects.link(ob)
        me.materials.append(mats["crystal"])
        ob.parent = orbit
        ob.location = (rad, 0.0, 0.0)
        # points outward, tipped a little
        ob.rotation_euler = (rng.uniform(-0.3, 0.3), math.radians(rng.uniform(-14, 8)), math.radians(rng.uniform(-8, 8)))
        shards.append({"orbit": orbit, "shard": ob, "radius": rad, "phase": phase})
    return shards


def build_bell(coll, scale: float = 1.0, seed: int = 31) -> Dict[str, object]:
    """Build the whole bell under one root empty in `coll`. Returns handles for animation."""
    rng = random.Random(seed)
    t0 = time.time()
    # booleans are baked from the evaluated depsgraph, so the collection must be in the view layer
    if coll.name not in bpy.context.scene.collection.children and coll is not bpy.context.scene.collection:
        found = any(coll.name in c.children for c in bpy.data.collections)
        if not found:
            bpy.context.scene.collection.children.link(coll)
    mats = {
        "skin": iron_material("BELL_iron", tracery=True, base=(0.018, 0.017, 0.019), pewter=0.12, rough=(0.38, 0.66)),
        "trim": iron_material("BELL_trim", base=(0.035, 0.034, 0.037), pewter=0.35, rough=(0.28, 0.5), hammer=0.1),
        "dark": iron_material("BELL_dark", base=(0.012, 0.011, 0.014), pewter=0.05, rough=(0.5, 0.7)),
        "cable": iron_material("BELL_cable", base=(0.014, 0.013, 0.016), pewter=0.1, rough=(0.28, 0.4), hammer=0.0),
        "eye": eye_material(),
        "crystal": crystal_material(),
        "censer_glow": glow_material("BELL_censer_glow", VIOLET, 5.0),
        "smoke": smoke_material(),
    }
    root = bpy.data.objects.new("BELL_root", None)
    coll.objects.link(root)
    root.empty_display_size = 4.0
    # everything is modelled with the mouth at z=0; the root sits at mid-body
    body_space = bpy.data.objects.new("BELL_space", None)
    coll.objects.link(body_space)
    body_space.parent = root
    body_space.location = (0.0, 0.0, -3.5)
    before = set(coll.objects)
    body, eye_c_y = build_body(coll, mats)
    build_bands(coll, mats)
    eye = build_eye(coll, mats, eye_c_y)
    build_crest(coll, mats)
    build_crown(coll, mats, rng)
    under = build_underside(coll, mats, rng)
    shards = build_shards(coll, mats, rng)
    for ob in coll.objects:
        if ob not in before and ob.parent is None and ob is not body_space:
            ob.parent = body_space
    root.scale = (scale, scale, scale)
    for ob in coll.objects:
        if ob.type == "CURVE":
            ob.data.resolution_u = 4
    print(f"BELL built in {time.time() - t0:.1f}s")
    return {"root": root, "space": body_space, "eye": eye, "lids": eye["lids"], "mats": mats, "under": under,
            "shards": shards, "scale": scale, "body": body}


def set_eye_open(bell, amount: float, frame: Optional[float] = None) -> None:
    """0 = lids shut, 1 = wide open. Upper lid lifts 62 degrees, the lower drops 40."""
    up, lo = bell["lids"]["upper"], bell["lids"]["lower"]
    up.rotation_euler = (math.radians(-62.0 * amount), 0.0, 0.0)
    lo.rotation_euler = (math.radians(40.0 * amount), 0.0, 0.0)
    if frame is not None:
        up.keyframe_insert("rotation_euler", frame=frame)
        lo.keyframe_insert("rotation_euler", frame=frame)


def mat_value(mat, label: str):
    n = mat.node_tree.nodes.get(label)
    return n.outputs[0] if n is not None else None


# ---------------------------------------------------------------------------------------
# Turnaround still
# ---------------------------------------------------------------------------------------


def _parse(argv):
    args = argv[argv.index("--") + 1:] if "--" in argv else []
    o = {"out": Path("/tmp/gwrev/opening/bell"), "eevee": False, "res": 100, "samples": 128, "turnaround": False}
    i = 0
    while i < len(args):
        a = args[i]
        if a == "--out":
            i += 1
            o["out"] = Path(args[i])
        elif a == "--eevee":
            o["eevee"] = True
        elif a == "--res":
            i += 1
            o["res"] = int(args[i])
        elif a == "--samples":
            i += 1
            o["samples"] = int(args[i])
        elif a == "--turnaround":
            o["turnaround"] = True
        i += 1
    return o


def turnaround(out: Path, eevee: bool, res: int, samples: int) -> None:
    """Four views of one bell (front, three-quarter, side, back) plus one from below, side by
    side in a single orthographic render: the views are collection instances of one model."""
    for ob in list(bpy.data.objects):
        bpy.data.objects.remove(ob)
    sc = bpy.context.scene
    src = bpy.data.collections.new("BELL_model")
    sc.collection.children.link(src)
    bell = build_bell(src, scale=1.0)
    set_eye_open(bell, 1.0)
    bpy.context.view_layer.layer_collection.children[src.name].exclude = True
    # shards pulled in a little so the views don't overlap
    for k, s in enumerate(bell["shards"]):
        s["shard"].location.x = 4.3 + 0.35 * k
    for c in bell["under"]["censers"]:
        c["smoke"].hide_render = True
    views = (("front", 0.0, 0.0), ("three-quarter", -40.0, 0.0), ("side", -90.0, 0.0), ("back", 180.0, 0.0), ("below", 20.0, -62.0))
    spacing = 12.5
    for k, (label, yaw, pitch) in enumerate(views):
        inst = bpy.data.objects.new(f"view_{label}", None)
        inst.instance_type = "COLLECTION"
        inst.instance_collection = src
        sc.collection.objects.link(inst)
        inst.location = ((k - 2) * spacing, 0.0, 0.0 if pitch == 0 else 0.8)
        inst.rotation_euler = (math.radians(pitch), 0.0, math.radians(yaw))
    # backdrop and light
    world = bpy.data.worlds.new("turn")
    world.use_nodes = True
    bg = world.node_tree.nodes["Background"]
    bg.inputs["Color"].default_value = (0.012, 0.012, 0.013, 1.0)
    bg.inputs["Strength"].default_value = 1.0
    sc.world = world
    me = bpy.data.meshes.new("floor")
    me.from_pydata([(-80, -20, -9), (80, -20, -9), (80, 60, -9), (-80, 60, -9), (-80, 60, 40), (80, 60, 40)], [], [(0, 1, 2, 3), (3, 2, 5, 4)])
    fl = bpy.data.objects.new("backdrop", me)
    sc.collection.objects.link(fl)
    fm, nb, out_n = new_mat("backdrop")
    b = nb.node("ShaderNodeBsdfPrincipled")
    b.inputs["Base Color"].default_value = (0.025, 0.024, 0.026, 1.0)
    b.inputs["Roughness"].default_value = 0.8
    nb.links.new(b.outputs[0], out_n.inputs["Surface"])
    me.materials.append(fm)

    def light(name, kind, loc, energy, col, size, rot_target):
        d = bpy.data.lights.new(name, kind)
        d.energy = energy
        d.color = col
        if kind == "AREA":
            d.size = size
        o = bpy.data.objects.new(name, d)
        sc.collection.objects.link(o)
        o.location = loc
        o.rotation_euler = (Vector(rot_target) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()
        return o

    light("key", "AREA", (-25, -40, 30), 90000, (0.85, 0.88, 1.0), 25, (0, 0, 1))
    light("rim", "AREA", (30, 35, 20), 60000, (1.0, 0.82, 0.6), 25, (0, 0, 2))
    light("fill", "AREA", (10, -40, -6), 12000, (0.62, 0.6, 0.62), 30, (0, 0, 2))
    cd = bpy.data.cameras.new("turn_cam")
    cd.type = "ORTHO"
    cd.ortho_scale = 5 * spacing + 2.0
    cam = bpy.data.objects.new("turn_cam", cd)
    sc.collection.objects.link(cam)
    cam.location = (0.0, -80.0, 1.6)
    cam.rotation_euler = (math.radians(90), 0, 0)
    sc.camera = cam
    sc.render.resolution_x, sc.render.resolution_y = 3200, 960
    sc.render.resolution_percentage = res
    sc.view_settings.view_transform = "AgX"
    try:
        sc.view_settings.look = "AgX - Medium High Contrast"
    except TypeError:
        pass
    if eevee:
        sc.render.engine = "BLENDER_EEVEE"
        sc.eevee.taa_render_samples = 32
        sc.eevee.use_raytracing = True
    else:
        sc.render.engine = "CYCLES"
        sc.cycles.samples = samples
        sc.cycles.use_adaptive_sampling = True
        sc.cycles.use_denoising = True
        try:
            sc.cycles.denoiser = "OPENIMAGEDENOISE"
        except TypeError:
            pass
    out.mkdir(parents=True, exist_ok=True)
    sc.render.filepath = str(out / ("bell_turnaround_eevee.png" if eevee else "bell_turnaround.png"))
    t = time.time()
    bpy.ops.render.render(write_still=True)
    print(f"TURNAROUND {sc.render.filepath} {time.time() - t:.1f}s")
    # a perspective close-up of the front view's eye and crest
    cd2 = bpy.data.cameras.new("eye_cam")
    cd2.lens = 50.0
    cam2 = bpy.data.objects.new("eye_cam", cd2)
    sc.collection.objects.link(cam2)
    eye_world = Vector(((0 - 2) * spacing, -outer_r(EYE_Z), EYE_Z + 0.75 - 3.5))
    cam2.location = eye_world + Vector((3.2, -8.5, -1.4))
    cam2.rotation_euler = (eye_world + Vector((0, 0, 0.3)) - cam2.location).to_track_quat("-Z", "Y").to_euler()
    sc.camera = cam2
    sc.render.resolution_x, sc.render.resolution_y = 1600, 900
    sc.render.filepath = str(out / ("bell_eye_closeup_eevee.png" if eevee else "bell_eye_closeup.png"))
    t = time.time()
    bpy.ops.render.render(write_still=True)
    print(f"EYE CLOSEUP {sc.render.filepath} {time.time() - t:.1f}s")


if __name__ == "__main__":
    o = _parse(sys.argv)
    if o["turnaround"]:
        turnaround(o["out"], o["eevee"], o["res"], o["samples"])
