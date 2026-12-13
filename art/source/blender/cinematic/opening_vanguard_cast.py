"""Opening cinematic, Vanguard segment ("The Vigil"): the pilot, the mech and their shared
performance.

One performance drives both bodies:

  * The pilot's upper body is authored once, in the Vanguard rig's own pose language
    (gw_rig_common Euler poses: +X flexes, abduction is +Z on .L, -Z on .R, +Y turns the
    torso to his left), evaluated by forward kinematics on the Vanguard's rest skeleton and
    retargeted onto the pilot by bone direction, so any rig that follows the pilots contract
    can be swapped in.
  * His legs are IK, with planted feet: a procedural walk along a path (heel strike, roll,
    heel-off, toe-off, swing), then the kneel and the rise.
  * The evaluated pilot is baked to plain FK. The mech is then retargeted from the baked
    pilot, frame for frame, a few frames late and through the Vanguard's own damped springs,
    so it moves like him but with a colossal body's weight: the mirror.

Pilot: pilots/gw_pilots.py and pilots/pilot_vanguard.blend are used whenever they exist
(the pilots contract); until then a proxy mannequin with exactly the contract's bones is
built here.
"""

from __future__ import annotations

import math
import random
import sys
import types
from pathlib import Path
from typing import Dict, List, Optional, Sequence, Tuple

import bpy
import bmesh
import numpy as np
from mathutils import Euler, Matrix, Quaternion, Vector

from opening_vanguard_env import NB, new_material, srgb, smooth, TREE_C

SCRIPT = Path(__file__).resolve()
BLENDER_DIR = SCRIPT.parents[1]
PILOTS_DIR = SCRIPT.parent / "pilots"
VANGUARD_SRC = BLENDER_DIR / "vanguard_model_v2.py"
PILOT_ID = "vanguard"
FPS = 24

# The Vanguard at cinematic scale: its 1.87 m model becomes about 18 m against his 1.80 m.
STAND_HOLD = 8.2     # v2: seconds he stands still before the tree (shots 1-3 sit in it)
MECH_SCALE = 15.0    # v2: about 28 m, up from 18 m, so it dwarfs him and the ruin
KNEEL_SPOT = Vector((-0.4, 0.4, 0.0))    # where he kneels, facing the tree to the east
FACE_YAW = math.pi / 2.0                  # rig yaw facing +X (the rig faces -Y at yaw 0)


def local(v) -> Vector:
    """A kneel-spot-relative offset authored facing -Y (right = -X, back = +Y), turned to
    face the tree."""
    return Matrix.Rotation(FACE_YAW, 3, "Z") @ Vector(v)

V = None   # vanguard_model_v2, executed without main()
G = None   # gw_rig_common
S = None


def load_vanguard_module() -> None:
    global V, G, S
    text = VANGUARD_SRC.read_text(encoding="utf-8")
    body, tail = text.rstrip().rsplit("\n", 1)
    if tail.strip() != "main()":
        raise SystemExit(f"{VANGUARD_SRC.name} no longer ends with main(); update load_vanguard_module()")
    module = types.ModuleType("vanguard_model_v2")
    module.__file__ = str(VANGUARD_SRC)
    sys.modules[module.__name__] = module
    exec(compile(body + "\n", str(VANGUARD_SRC), "exec"), module.__dict__)
    import gw_rig_common
    V, G, S = module, gw_rig_common, gw_rig_common.S


# --------------------------------------------------------------------------------------
# Rotation helpers (armature space, 3x3)
# --------------------------------------------------------------------------------------


def rest_rots(rig) -> Dict[str, Matrix]:
    return {b.name: b.matrix_local.to_3x3().normalized() for b in rig.data.bones}


def parents_of(rig) -> Dict[str, Optional[str]]:
    return {b.name: (b.parent.name if b.parent else None) for b in rig.data.bones}


def hierarchy(rig) -> List[str]:
    out: List[str] = []

    def walk(bone):
        out.append(bone.name)
        for c in bone.children:
            walk(c)

    for b in rig.data.bones:
        if b.parent is None:
            walk(b)
    return out


def euler_basis(deg: Tuple[float, float, float]) -> Matrix:
    return Euler(tuple(math.radians(a) for a in deg), "YZX").to_matrix()


def fk(rest: Dict[str, Matrix], parents, order, basis: Dict[str, Matrix]) -> Dict[str, Matrix]:
    """Armature-space rotations from local basis rotations."""
    out: Dict[str, Matrix] = {}
    ident = Matrix.Identity(3)
    for name in order:
        b = basis.get(name, ident)
        p = parents[name]
        out[name] = (rest[name] @ b) if p is None else (out[p] @ (rest[p].transposed() @ rest[name]) @ b)
    return out


def local_basis(rest, parents, name: str, pose: Dict[str, Matrix]) -> Matrix:
    p = parents[name]
    if p is None:
        return rest[name].transposed() @ pose[name]
    return (rest[p].transposed() @ rest[name]).transposed() @ pose[p].transposed() @ pose[name]


def retarget(src_rest, src_pose, dst_rest, dst_parents, dst_order, names, own_basis=None) -> Tuple[Dict[str, Matrix], Dict[str, Matrix]]:
    """Give each named target bone the source bone's direction exactly, with the twist of the
    source's change from rest; other bones keep their own local basis (own_basis)."""
    own_basis = own_basis or {}
    pose: Dict[str, Matrix] = {}
    basis: Dict[str, Matrix] = {}
    ident = Matrix.Identity(3)
    for name in dst_order:
        p = dst_parents[name]
        if name in names and name in src_pose:
            delta = src_pose[name] @ src_rest[name].transposed()
            cand = delta @ dst_rest[name]
            q = cand.col[1].rotation_difference(src_pose[name].col[1])
            pose[name] = q.to_matrix() @ cand
        else:
            b = own_basis.get(name, ident)
            pose[name] = (dst_rest[name] @ b) if p is None else (pose[p] @ (dst_rest[p].transposed() @ dst_rest[name]) @ b)
        basis[name] = local_basis(dst_rest, dst_parents, name, pose)
    return basis, pose


def rot_z(a: float) -> Matrix:
    return Matrix.Rotation(a, 3, "Z")


# --------------------------------------------------------------------------------------
# The pilot: contract rig, or a proxy mannequin with the contract's bones
# --------------------------------------------------------------------------------------

FRONT = (0.0, -1.0, 0.0)
UPV = (0.0, 0.0, 1.0)


def proxy_bones() -> List[Tuple[str, Tuple, Tuple, Optional[str], Tuple]]:
    """(name, head, tail, parent, roll hint): a 1.80 m man in the Vanguard's A-pose."""
    b = [
        ("root", (0, 0, 0), (0, 0, 0.25), None, FRONT),
        ("hips", (0, 0, 0.98), (0, 0, 1.10), "root", FRONT),
        ("spine", (0, 0, 1.10), (0, 0.005, 1.27), "hips", FRONT),
        ("chest", (0, 0.005, 1.27), (0, 0.01, 1.48), "spine", FRONT),
        ("neck", (0, 0.01, 1.48), (0, 0.0, 1.60), "chest", FRONT),
        ("head", (0, 0.0, 1.60), (0, 0.0, 1.82), "neck", FRONT),
        ("jaw", (0, -0.02, 1.66), (0, -0.085, 1.615), "head", UPV),
    ]
    for side, s in (("L", 1), ("R", -1)):
        b += [
            (f"eye.{side}", (0.032 * s, -0.075, 1.712), (0.032 * s, -0.095, 1.712), "head", UPV),
            (f"shoulder.{side}", (0.03 * s, 0.01, 1.45), (0.175 * s, 0.025, 1.455), "chest", FRONT),
            (f"upper_arm.{side}", (0.185 * s, 0.025, 1.445), (0.305 * s, 0.045, 1.175), f"shoulder.{side}", FRONT),
            (f"forearm.{side}", (0.305 * s, 0.045, 1.175), (0.405 * s, 0.012, 0.925), f"upper_arm.{side}", FRONT),
            (f"hand.{side}", (0.405 * s, 0.012, 0.925), (0.43 * s, 0.0, 0.84), f"forearm.{side}", FRONT),
            (f"thigh.{side}", (0.095 * s, 0.0, 0.95), (0.10 * s, -0.01, 0.52), "hips", FRONT),
            (f"shin.{side}", (0.10 * s, -0.01, 0.52), (0.10 * s, 0.02, 0.09), f"thigh.{side}", FRONT),
            (f"foot.{side}", (0.10 * s, 0.02, 0.09), (0.105 * s, -0.11, 0.028), f"shin.{side}", UPV),
            (f"toe.{side}", (0.105 * s, -0.11, 0.028), (0.107 * s, -0.17, 0.022), f"foot.{side}", UPV),
        ]
        # Fingers hang from the hand tip; the thumb sits forward of the palm.
        for f, (dx, dy) in (("index", (0.012, -0.022)), ("middle", (0.018, -0.006)), ("ring", (0.018, 0.009)), ("pinky", (0.012, 0.022))):
            base = Vector((0.43 * s + dx * s * 0.3, dy, 0.845))
            parent = f"hand.{side}"
            seg = (0.032, 0.024, 0.02) if f != "pinky" else (0.024, 0.018, 0.016)
            for i in range(3):
                tip = base + Vector((0.004 * s, -0.002, -seg[i]))
                b.append((f"{f}.0{i + 1}.{side}", tuple(base), tuple(tip), parent, FRONT))
                parent, base = f"{f}.0{i + 1}.{side}", tip
        base = Vector((0.415 * s, -0.022, 0.895))
        parent = f"hand.{side}"
        for i, ln in enumerate((0.03, 0.025, 0.02)):
            tip = base + Vector((0.004 * s, -0.012, -ln))
            b.append((f"thumb.0{i + 1}.{side}", tuple(base), tuple(tip), parent, FRONT))
            parent, base = f"thumb.0{i + 1}.{side}", tip
    return b


def build_proxy_rig(coll):
    data = bpy.data.armatures.new(f"PILOT_{PILOT_ID}_rig")
    rig = bpy.data.objects.new(f"PILOT_{PILOT_ID}_rig", data)
    coll.objects.link(rig)
    bpy.context.view_layer.objects.active = rig
    rig.select_set(True)
    bpy.ops.object.mode_set(mode="EDIT")
    for name, head, tail, parent, hint in proxy_bones():
        eb = data.edit_bones.new(name)
        eb.head, eb.tail = head, tail
        eb.align_roll(Vector(hint))
        if parent:
            eb.parent = data.edit_bones[parent]
    bpy.ops.object.mode_set(mode="OBJECT")
    return rig


def _frame(axis: Vector) -> Tuple[Vector, Vector]:
    ref = Vector((0.0, -1.0, 0.0)) if abs(axis.y) < 0.9 else Vector((0.0, 0.0, 1.0))
    lat = ref.cross(axis).normalized()
    front = axis.cross(lat).normalized()
    return lat, front


def tube(bm, dl, groups, a, b, sections, weight_fn, segs: int = 16, p: float = 2.4, caps: bool = True):
    """A lofted limb: sections (t, half-width, half-depth, front offset); weight_fn(t) ->
    {group: weight}."""
    a, b = Vector(a), Vector(b)
    axis = (b - a).normalized()
    lat, front = _frame(axis)
    rings = []
    for t, w, d, fo in sections:
        c = a + (b - a) * t + front * fo
        ring = []
        for i in range(segs):
            ang = math.tau * i / segs
            cs, sn = math.cos(ang), math.sin(ang)
            x = math.copysign(abs(cs) ** (2.0 / p), cs) * w
            y = math.copysign(abs(sn) ** (2.0 / p), sn) * d
            v = bm.verts.new(c + lat * x + front * y)
            for g, wt in weight_fn(t).items():
                v[dl][groups[g]] = wt
            ring.append(v)
        rings.append(ring)
    for r0, r1 in zip(rings, rings[1:]):
        for i in range(segs):
            bm.faces.new((r0[i], r0[(i + 1) % segs], r1[(i + 1) % segs], r1[i]))
    if caps:
        for ring, rev in ((rings[0], True), (rings[-1], False)):
            bm.faces.new(list(reversed(ring)) if rev else ring)


def blend(t: float, t0: float, t1: float, a: str, b: str) -> Dict[str, float]:
    k = smooth((t - t0) / max(1e-6, t1 - t0))
    out = {}
    if k < 1.0:
        out[a] = 1.0 - k
    if k > 0.0:
        out[b] = out.get(b, 0.0) + k
    return out


def ellipsoid(bm, dl, groups, centre, radii, group: str, deform=None, segs=(24, 14)):
    ret = bmesh.ops.create_uvsphere(bm, u_segments=segs[0], v_segments=segs[1], radius=1.0)
    for v in ret["verts"]:
        co = Vector((v.co.x * radii[0], v.co.y * radii[1], v.co.z * radii[2]))
        if deform:
            co = deform(co)
        v.co = Vector(centre) + co
        v[dl][groups[group]] = 1.0
    return ret["verts"]


def head_shape(c: Vector):
    """A plain sculpted head: brow, nose, sockets, cheekbones, a firm jaw and chin."""

    def f(co: Vector) -> Vector:
        x, y, z = co
        if z < -0.02:   # jaw narrows toward the chin
            k = smooth((-0.02 - z) / 0.1)
            x *= 1.0 - 0.32 * k
            if y < 0:
                y *= 1.0 - 0.1 * k
        front = max(0.0, -y / 0.095)
        g = lambda dx, dz, s: math.exp(-((dx / s) ** 2 + (dz / s) ** 2))
        y -= 0.024 * front ** 3 * math.exp(-(x / 0.013) ** 2) * math.exp(-((z + 0.005) / 0.026) ** 2)   # nose
        y -= 0.010 * front ** 2 * math.exp(-((z - 0.03) / 0.012) ** 2) * (1.0 - math.exp(-(x / 0.05) ** 2) * 0.3)   # brow
        for sx in (-1, 1):
            y += 0.010 * front ** 2 * g(x - 0.032 * sx, z - 0.012, 0.016)   # sockets
            y -= 0.006 * front * g(x - 0.05 * sx, z + 0.012, 0.02)          # cheekbones
        y -= 0.008 * front ** 2 * g(x, z + 0.088, 0.018)   # chin
        return Vector((x, y, z))

    return f


def build_proxy_body(rig, coll):
    groups = {b.name: i for i, b in enumerate(rig.data.bones)}
    bm = bmesh.new()
    dl = bm.verts.layers.deform.verify()
    torso = [(0.0, 0.155, 0.105, 0.0), (0.15, 0.165, 0.11, 0.0), (0.32, 0.145, 0.10, -0.005), (0.5, 0.15, 0.10, -0.005),
             (0.68, 0.17, 0.11, -0.01), (0.84, 0.19, 0.115, -0.01), (0.95, 0.15, 0.10, 0.0), (1.0, 0.07, 0.06, 0.0)]

    def torso_w(t):
        z = 0.86 + t * (1.52 - 0.86)
        if z < 1.08:
            return blend(z, 1.02, 1.12, "hips", "spine")
        return blend(z, 1.2, 1.32, "spine", "chest")

    tube(bm, dl, groups, (0, 0, 0.86), (0, 0.008, 1.52), torso, torso_w, segs=20, p=2.6)
    tube(bm, dl, groups, (0, 0.012, 1.46), (0, 0.0, 1.64), [(0, 0.058, 0.055, 0), (1, 0.052, 0.05, 0.005)], lambda t: blend(t, 0.5, 1.0, "neck", "head"), segs=12, p=2.0)
    hc = Vector((0.0, -0.008, 1.708))
    ellipsoid(bm, dl, groups, hc, (0.079, 0.098, 0.116), "head", head_shape(hc), segs=(32, 20))
    for s in (1, -1):
        side = "L" if s > 0 else "R"
        ellipsoid(bm, dl, groups, (0.078 * s, 0.002, 1.70), (0.012, 0.022, 0.03), "head")
        J = {b[0]: b for b in proxy_bones()}
        ua, fa, hd = J[f"upper_arm.{side}"], J[f"forearm.{side}"], J[f"hand.{side}"]
        ellipsoid(bm, dl, groups, (0.19 * s, 0.025, 1.43), (0.07, 0.068, 0.06), f"shoulder.{side}")
        tube(bm, dl, groups, ua[1], ua[2], [(-0.05, 0.056, 0.056, 0), (0.5, 0.05, 0.052, 0), (1.05, 0.042, 0.044, 0)],
             lambda t, sd=side: blend(t, 0.85, 1.05, f"upper_arm.{sd}", f"forearm.{sd}"), segs=14)
        tube(bm, dl, groups, fa[1], fa[2], [(0.0, 0.043, 0.044, 0), (0.35, 0.046, 0.042, 0), (1.0, 0.031, 0.026, 0)],
             lambda t, sd=side: {f"forearm.{sd}": 1.0}, segs=14)
        tube(bm, dl, groups, hd[1], Vector(hd[1]) + (Vector(hd[2]) - Vector(hd[1])) * 2.0,
             [(0.0, 0.03, 0.02, 0), (0.45, 0.042, 0.018, 0), (0.8, 0.038, 0.014, 0), (1.0, 0.02, 0.01, 0)],
             lambda t, sd=side: {f"hand.{sd}": 1.0}, segs=12, p=3.0)
        th, sh, ft = J[f"thigh.{side}"], J[f"shin.{side}"], J[f"foot.{side}"]
        tube(bm, dl, groups, th[1], th[2], [(-0.06, 0.088, 0.09, 0), (0.3, 0.08, 0.082, 0), (1.0, 0.056, 0.058, 0)],
             lambda t, sd=side: blend(t, 0.88, 1.06, f"thigh.{sd}", f"shin.{sd}"), segs=16)
        tube(bm, dl, groups, sh[1], sh[2], [(0.0, 0.056, 0.058, 0), (0.3, 0.058, 0.064, 0.008), (0.95, 0.044, 0.048, 0)],
             lambda t, sd=side: {f"shin.{sd}": 1.0}, segs=16)
        # Boot: ankle to toe tip, weighted foot then toe.
        a = Vector(ft[1]) + Vector((0, 0.07, -0.035))
        tip = Vector((0.107 * s, -0.19, 0.03))
        tube(bm, dl, groups, a, tip, [(0.0, 0.045, 0.05, 0.0), (0.3, 0.048, 0.055, 0.0), (0.7, 0.045, 0.035, -0.012), (1.0, 0.03, 0.02, -0.01)],
             lambda t, sd=side: blend(t, 0.68, 0.8, f"foot.{sd}", f"toe.{sd}"), segs=14, p=3.0)
    me = bpy.data.meshes.new(f"PILOT_{PILOT_ID}_body")
    bm.to_mesh(me)
    bm.free()
    me.shade_smooth()
    body = bpy.data.objects.new(f"PILOT_{PILOT_ID}_body", me)
    coll.objects.link(body)
    for name in groups:
        body.vertex_groups.new(name=name)
    body.parent = rig
    mod = body.modifiers.new("Armature", "ARMATURE")
    mod.object = rig
    sub = body.modifiers.new("Subdivision", "SUBSURF")
    sub.levels, sub.render_levels = 1, 2
    me.materials.append(suit_material())
    # Skin and hair as separate rigid parts on the head bone.
    parts = []
    bm = bmesh.new()
    hc = Vector((0.0, -0.008, 1.708))
    verts = bmesh.ops.create_uvsphere(bm, u_segments=32, v_segments=20, radius=1.0)["verts"]
    f = head_shape(hc)
    for v in verts:
        v.co = hc + f(Vector((v.co.x * 0.0805, v.co.y * 0.0995, v.co.z * 0.1175)))
    for s in (1, -1):
        for v in bmesh.ops.create_uvsphere(bm, u_segments=12, v_segments=8, radius=0.0115)["verts"]:
            v.co += Vector((0.032 * s, -0.071, 1.716))
    skin = _rigid(bm, rig, coll, "head", f"PILOT_{PILOT_ID}_skin", skin_material())
    bm = bmesh.new()
    verts = bmesh.ops.create_uvsphere(bm, u_segments=32, v_segments=16, radius=1.0)["verts"]
    rng = random.Random(3)
    kill = []
    for v in verts:
        x, y, z = v.co
        if z < -0.05 and y < 0.35 or (y < -0.55 and z < 0.55) or z < -0.55:
            kill.append(v)
            continue
        jitter = 1.0 + 0.06 * rng.random()
        v.co = hc + Vector((x * 0.088 * jitter, y * 0.106 * jitter, z * 0.123 * jitter + 0.012))
    bmesh.ops.delete(bm, geom=kill, context="VERTS")
    hair = _rigid(bm, rig, coll, "head", f"PILOT_{PILOT_ID}_hair", hair_material())
    # Armour: a chest plate and shoulder guards over the flight suit.
    bm = bmesh.new()
    for v in bmesh.ops.create_uvsphere(bm, u_segments=20, v_segments=12, radius=1.0)["verts"]:
        v.co = Vector((v.co.x * 0.17, min(v.co.y, -0.2) * 0.1 - 0.035, v.co.z * 0.13 + 1.34))
    _rigid(bm, rig, coll, "chest", f"PILOT_{PILOT_ID}_plate", armour_material())
    for s, side in ((1, "L"), (-1, "R")):
        bm = bmesh.new()
        for v in bmesh.ops.create_uvsphere(bm, u_segments=16, v_segments=10, radius=1.0)["verts"]:
            v.co = Vector((0.2 * s + v.co.x * 0.075, 0.02 + v.co.y * 0.075, 1.44 + max(v.co.z, -0.1) * 0.06))
        _rigid(bm, rig, coll, f"shoulder.{side}", f"PILOT_{PILOT_ID}_pauldron.{side}", armour_material())
    return body


def _rigid(bm, rig, coll, bone: str, name: str, mat):
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    me.shade_smooth()
    obj = bpy.data.objects.new(name, me)
    coll.objects.link(obj)
    vg = obj.vertex_groups.new(name=bone)
    vg.add(list(range(len(me.vertices))), 1.0, "REPLACE")
    obj.parent = rig
    mod = obj.modifiers.new("Armature", "ARMATURE")
    mod.object = rig
    sub = obj.modifiers.new("Subdivision", "SUBSURF")
    sub.levels, sub.render_levels = 1, 2
    me.materials.append(mat)
    return obj


_MATS: Dict[str, object] = {}


def suit_material():
    if "suit" in _MATS:
        return _MATS["suit"]
    mat, nb, out = new_material("PILOT_suit")
    obj = nb.coords("Object")
    rib = nb.noise(nb.vmath("MULTIPLY", obj, (40.0, 40.0, 220.0)), 1.0, detail=1.0)
    col = nb.mix(nb.maprange(rib, 0.4, 0.6, 0.0, 0.25), srgb("#1c2434"), srgb("#0d1119"))
    bsdf = nb.principled(Base_Color=col, Roughness=0.55, Specular_IOR_Level=0.45, Sheen_Weight=0.3)
    nb.link(nb.bump(rib, 0.25, 0.002), bsdf.inputs["Normal"])
    nb.link(bsdf.outputs[0], out.inputs["Surface"])
    _MATS["suit"] = mat
    return mat


def armour_material():
    if "armour" in _MATS:
        return _MATS["armour"]
    mat, nb, out = new_material("PILOT_armour")
    bsdf = nb.principled(Base_Color=srgb("#2b3546"), Metallic=0.7, Roughness=0.38, Coat_Weight=0.3)
    nb.link(bsdf.outputs[0], out.inputs["Surface"])
    _MATS["armour"] = mat
    return mat


def skin_material():
    mat, nb, out = new_material("PILOT_skin")
    obj = nb.coords("Object")
    mott = nb.noise(obj, 60.0, detail=3.0)
    col = nb.mix(nb.maprange(mott, 0.3, 0.7, 0.0, 0.25), srgb("#c48f72"), srgb("#a8664e"))
    bsdf = nb.principled(Base_Color=col, Roughness=0.48, Subsurface_Weight=0.25, Specular_IOR_Level=0.4)
    bsdf.inputs["Subsurface Radius"].default_value = (0.012, 0.005, 0.003)
    nb.link(nb.bump(mott, 0.08, 0.001), bsdf.inputs["Normal"])
    nb.link(bsdf.outputs[0], out.inputs["Surface"])
    return mat


def hair_material():
    mat, nb, out = new_material("PILOT_hair")
    obj = nb.coords("Object")
    strands = nb.noise(nb.vmath("MULTIPLY", obj, (260.0, 260.0, 40.0)), 1.0, detail=2.0)
    bsdf = nb.principled(Base_Color=nb.mix(strands, srgb("#14100c"), srgb("#3a2a1c")), Roughness=0.45, Specular_IOR_Level=0.5)
    nb.link(nb.bump(strands, 0.5, 0.002), bsdf.inputs["Normal"])
    nb.link(bsdf.outputs[0], out.inputs["Surface"])
    return mat


def load_pilot(coll) -> Tuple[object, str]:
    """The contract pilot when it exists, else this file's proxy."""
    blend = PILOTS_DIR / f"pilot_{PILOT_ID}.blend"
    helper = PILOTS_DIR / "gw_pilots.py"
    if helper.exists():
        try:
            sys.path.insert(0, str(PILOTS_DIR))
            import gw_pilots  # noqa: E402
            if blend.exists():
                gw_pilots.load_pilot(PILOT_ID)
                source = f"pilots/{blend.name}"
            else:
                gw_pilots.build_proxy_pilot(PILOT_ID)
                source = "gw_pilots proxy"
            rig = bpy.data.objects.get(f"PILOT_{PILOT_ID}_rig")
            if rig is not None:
                # Hair, brows and lashes ride the body through Deform Curves on Surface. This
                # shot moves him by the root bone (inside the armature), so the surface needs a
                # rest position for the curves to follow its deformation.
                for o in bpy.data.objects:
                    if o.type == "CURVES" and getattr(o.data, "surface", None) is not None:
                        o.data.surface.add_rest_position_attribute = True
                pc = bpy.data.collections.get(f"PILOT_{PILOT_ID}")
                if pc is not None and pc.name not in bpy.context.scene.collection.children:
                    bpy.context.scene.collection.children.link(pc)
                print("PILOT", source)
                return rig, source
        except Exception as exc:   # fall back to the local proxy, loudly
            print("PILOT contract load failed, using the local proxy:", exc)
    pc = bpy.data.collections.new(f"PILOT_{PILOT_ID}")
    coll.children.link(pc)
    rig = build_proxy_rig(pc)
    build_proxy_body(rig, pc)
    print("PILOT local proxy")
    return rig, "local proxy (opening_vanguard_cast.py)"


# --------------------------------------------------------------------------------------
# The mech
# --------------------------------------------------------------------------------------


def mech_cg_material(role: str):
    spec = V.PALETTE[role]
    mat, nb, out = new_material(f"VG_cine_{role}")
    obj = nb.coords("Object")
    if "emission" in spec:
        em = nb.node("ShaderNodeEmission", name="Emission")
        em.inputs["Color"].default_value = srgb(spec["emission"])
        em.inputs["Strength"].default_value = float(spec["strength"]) * (2.2 if role == "eye" else 1.4)
        surface = em.outputs[0]
        if role == "trim":   # gilded trim with a faint inner glow
            gold = nb.principled(Base_Color=srgb("#d9a23a"), Metallic=1.0, Roughness=0.28)
            mix = nb.node("ShaderNodeAddShader")
            em.inputs["Strength"].default_value = 0.6
            nb.link(gold.outputs[0], mix.inputs[0])
            nb.link(em.outputs[0], mix.inputs[1])
            surface = mix.outputs[0]
        if "alpha" in spec:
            tr = nb.node("ShaderNodeBsdfTransparent")
            mx = nb.node("ShaderNodeMixShader")
            mx.inputs[0].default_value = spec["alpha"]
            nb.link(tr.outputs[0], mx.inputs[1])
            nb.link(em.outputs[0], mx.inputs[2])
            surface = mx.outputs[0]
            mat.surface_render_method = "BLENDED"
        nb.link(surface, out.inputs["Surface"])
        return mat
    ao = nb.node("ShaderNodeAmbientOcclusion")
    ao.inputs["Distance"].default_value = 0.02
    cavity = nb.math("SUBTRACT", 1.0, ao.outputs["AO"])
    wear = nb.noise(obj, 22.0, detail=5.0, rough=0.65)
    grime = nb.noise(obj, 6.0, detail=4.0)
    base = srgb(spec["base"])
    if role in ("armor", "armor_dark"):
        # Deep-blue lacquered plate: clearcoat, faint flake, worn to bare metal at the edges.
        col = nb.mix(nb.maprange(grime, 0.3, 0.7, 0.0, 0.25), base, srgb("#10182c"))
        col = nb.mix(nb.math("MULTIPLY", cavity, 1.6), col, srgb("#080b14"))
        edge = nb.math("MULTIPLY", nb.maprange(wear, 0.62, 0.72, 0.0, 1.0), 0.6)
        col = nb.mix(edge, col, srgb("#8c95a6"))
        bsdf = nb.principled(Base_Color=col, Metallic=nb.mix(edge, 0.45, 1.0, kind="FLOAT"), Roughness=nb.maprange(grime, 0.3, 0.7, 0.26, 0.42), Coat_Weight=0.6, Coat_Roughness=0.08)
        nb.link(nb.bump(nb.noise(obj, 180.0, detail=2.0), 0.08, 0.0005), bsdf.inputs["Normal"])
    elif role == "undersuit":
        col = nb.mix(nb.math("MULTIPLY", cavity, 1.4), base, srgb("#04060c"))
        bsdf = nb.principled(Base_Color=col, Roughness=0.62, Specular_IOR_Level=0.35)
        nb.link(nb.bump(nb.noise(nb.vmath("MULTIPLY", obj, (80.0, 80.0, 500.0)), 1.0), 0.2, 0.001), bsdf.inputs["Normal"])
    else:   # steel
        col = nb.mix(nb.math("MULTIPLY", cavity, 1.5), base, srgb("#20242c"))
        bsdf = nb.principled(Base_Color=col, Metallic=float(spec.get("metallic", 0.8)), Roughness=float(spec.get("roughness", 0.3)))
    nb.link(bsdf.outputs[0], out.inputs["Surface"])
    return mat


def build_mech(coll) -> object:
    S.style = "plain"
    S.collection = bpy.data.collections.new("Vanguard")
    coll.children.link(S.collection)
    G.build_materials()
    V.build_rig()
    S.rig.data.pose_position = "REST"
    V.build_character()
    S.rig.data.pose_position = "POSE"
    cache = {role: mech_cg_material(role) for role in V.PALETTE}
    for obj in S.parts:
        mats = obj.data.materials
        if len(mats) and mats[0] is not None:
            role = mats[0].name.removeprefix(f"{S.prefix}_")
            if role in cache:
                mats[0] = cache[role]
        sub = obj.modifiers.get("Subdivision")
        if sub is not None:
            sub.render_levels = max(sub.render_levels, 2)
    S.rig.scale = (MECH_SCALE,) * 3
    return S.rig


# --------------------------------------------------------------------------------------
# The performance: story clock (seconds), canonical upper body + IK legs
# --------------------------------------------------------------------------------------

PATH = [(-24.5, 0.0), (-22.5, 0.0), (-15.0, 0.3), (-8.0, 0.55), (-3.5, 0.5), (-0.4, 0.4)]
WALK_SPEED = 1.3
HEEL_LIFT = 0.032    # the boots' heels reach well behind the ankle
TOE_LIFT = 0.035     # and their toe boxes ahead of the ball
DECEL = 1.9          # metres of slowing into the stop


class Path2D:
    def __init__(self, pts):
        P = [Vector((x, y, 0.0)) for x, y in pts]
        dense = []
        for i in range(len(P) - 1):
            p0 = P[max(0, i - 1)]
            p1, p2 = P[i], P[i + 1]
            p3 = P[min(len(P) - 1, i + 2)]
            for k in range(40):
                t = k / 40
                t2, t3 = t * t, t * t * t
                dense.append(0.5 * ((2 * p1) + (-p0 + p2) * t + (2 * p0 - 5 * p1 + 4 * p2 - p3) * t2 + (-p0 + 3 * p1 - 3 * p2 + p3) * t3))
        dense.append(P[-1])
        self.pts = dense
        self.s = [0.0]
        for a, b in zip(dense, dense[1:]):
            self.s.append(self.s[-1] + (b - a).length)
        self.length = self.s[-1]

    def at(self, s: float) -> Tuple[Vector, Vector]:
        s = max(-20.0, min(self.length, s))
        if s <= 0.0:
            d = (self.pts[1] - self.pts[0]).normalized()
            return self.pts[0] + d * s, d
        i = max(0, min(len(self.s) - 2, int(np.searchsorted(self.s, s)) - 1))
        a, b = self.pts[i], self.pts[i + 1]
        seg = self.s[i + 1] - self.s[i]
        t = (s - self.s[i]) / seg if seg > 0 else 0.0
        j0, j1 = max(0, i - 3), min(len(self.pts) - 1, i + 4)
        d = (self.pts[j1] - self.pts[j0]).normalized()
        return a.lerp(b, t), d


def yaw_of(d: Vector) -> float:
    return math.atan2(d.y, d.x) + math.pi / 2.0


class Performance:
    """Story-clock performance. Times in seconds from the moment shot 1 opens."""

    def __init__(self, rig):
        self.rig = rig
        self.path = Path2D(PATH)
        self.s_start = self.path.s[40]   # the path begins 2 m outside the door
        L = self.path.length - self.s_start
        self.t_decel = (L - DECEL) / WALK_SPEED
        self.T_dec = 2.0 * DECEL / WALK_SPEED
        self.t_arrive = self.t_decel + self.T_dec
        self.bones = {b.name for b in rig.data.bones}
        self.rest = rest_rots(rig)
        self.parents = parents_of(rig)
        self.order = hierarchy(rig)
        bl = rig.data.bones
        self.hip_off = {s: bl[f"thigh.{s}"].head_local - bl["hips"].head_local for s in "LR"}
        self.hips_rest = bl["hips"].head_local.copy()
        self.leg_len = {s: (bl[f"thigh.{s}"].head_local - bl[f"shin.{s}"].head_local).length + (bl[f"shin.{s}"].head_local - bl[f"foot.{s}"].head_local).length for s in "LR"}
        self.ankle_h = bl["foot.L"].head_local.z
        self.ball = bl["toe.L"].head_local - bl["foot.L"].head_local   # ankle -> ball (rest, facing -Y)
        self.ball.x = 0.0
        self.heel = Vector((0.0, 0.065, -self.ankle_h + 0.02))
        self.build_steps()
        # v2: no walk on screen. He has already arrived; the first shots find him standing
        # still before the tree, and he looks up into it after STAND_HOLD seconds.
        self.t_look = self.t_arrive + STAND_HOLD
        t = self.t_look
        self.t_kneel = t + 1.75
        self.t_knelt = self.t_kneel + 1.5
        self.t_rise = self.t_knelt + 4.4
        self.t_stood = self.t_rise + 1.55
        self.t_turn = self.t_stood + 2.35   # on the cut to the last shot, after the swell
        self.t_end = self.t_turn + 4.0

    # --- path and speed --------------------------------------------------------------
    def s_at(self, t: float) -> float:
        if t < self.t_decel:
            return self.s_start + WALK_SPEED * t
        tau = min(t - self.t_decel, self.T_dec)
        return self.s_start + WALK_SPEED * self.t_decel + WALK_SPEED * tau - WALK_SPEED * tau * tau / (2.0 * self.T_dec)

    def v_at(self, t: float) -> float:
        if t < self.t_decel:
            return WALK_SPEED
        tau = min(t - self.t_decel, self.T_dec)
        return max(0.0, WALK_SPEED * (1.0 - tau / self.T_dec))

    # --- footsteps -------------------------------------------------------------------
    def build_steps(self) -> None:
        """Alternating plants: (time, side, ankle-flat position, yaw)."""
        steps = []
        t, side = -1.6, "L"
        while True:
            v = self.v_at(t)
            if v < 0.32 or self.s_at(t) > self.path.length - 0.25:
                break
            stride = max(0.3, min(0.72, 0.28 + 0.34 * v))
            s_land = min(self.path.length, self.s_at(t) + 0.5 * stride)
            p, d = self.path.at(s_land)
            left = Vector((-d.y, d.x, 0.0))
            steps.append([t, side, p + left * (0.1 if side == "L" else -0.1), yaw_of(d)])
            t += stride / max(v, 0.6)
            side = "R" if side == "L" else "L"
        # Final stance: both feet beside each other on the spot, facing the tree.
        final_yaw = FACE_YAW
        for k, s in enumerate((side, "R" if side == "L" else "L")):
            sign = 1.0 if s == "L" else -1.0
            pos = KNEEL_SPOT + local((0.1 * sign, 0.0, 0.0))
            steps.append([max(t, steps[-1][0] + 0.42), s, pos, final_yaw])
            t = steps[-1][0] + 0.38
        self.t_arrive = max(self.t_arrive, steps[-1][0] + 0.2)
        self.steps = steps
        self.plants = {"L": [s for s in steps if s[1] == "L"], "R": [s for s in steps if s[1] == "R"]}

    def foot_walk(self, side: str, t: float) -> Tuple[Vector, float, float, bool]:
        """Ankle position, yaw, pitch (+ toes up) and whether the ball is pinned (toe flat)."""
        pl = self.plants[side]
        other = self.plants["R" if side == "L" else "L"]
        i = max([k for k, s in enumerate(pl) if s[0] <= t], default=0)
        cur = pl[i]
        nxt = pl[i + 1] if i + 1 < len(pl) else None
        land, pos, yaw = cur[0], cur[2], cur[3]
        if nxt is None:
            lift = 1e9
        else:
            o_land = max([s[0] for s in other if s[0] < nxt[0]], default=land)
            lift = o_land + 0.06
        flat = pos + Vector((0.0, 0.0, self.ankle_h))
        Rz = rot_z(yaw)
        if t < land:   # before the first plant: hold
            return flat, yaw, 0.0, True
        if t <= lift:
            # Stance: heel strike rolls flat, then the heel peels up before toe-off.
            pitch = 0.0
            if t - land < 0.12:
                pitch = math.radians(12.0) * (1.0 - smooth((t - land) / 0.12))
                pivot = pos + Rz @ Vector((0.0, self.heel.y, 0.0))
            peel = 0.0
            if nxt is not None:
                peel = smooth((t - (lift - 0.22)) / 0.22)
            if peel > 0.0:
                pitch = -math.radians(30.0) * peel
                pivot = pos + Rz @ Vector((0.0, self.ball.y, 0.0))
            if pitch == 0.0:
                return flat, yaw, 0.0, True
            R = Rz @ Matrix.Rotation(-pitch, 3, "X")
            ankle = pivot + R @ (Rz.transposed() @ (flat - pivot))
            if pitch > 0.0:   # keep the boot's heel above the flagstones at the strike
                ankle.z += HEEL_LIFT * pitch / math.radians(12.0)
            else:             # and its toe box above them as the heel peels up
                ankle.z += TOE_LIFT * min(1.0, -pitch / math.radians(30.0))
            return ankle, yaw, pitch, pitch < 0.0
        # Swing: from toe-off over to the next heel strike.
        u = (t - lift) / max(1e-3, nxt[0] - lift)
        u = max(0.0, min(1.0, u))
        start_pitch = -math.radians(30.0)
        pivot = pos + Rz @ Vector((0.0, self.ball.y, 0.0))
        R0 = Rz @ Matrix.Rotation(-start_pitch, 3, "X")
        a0 = pivot + R0 @ (Rz.transposed() @ (flat - pivot)) + Vector((0.0, 0.0, TOE_LIFT))
        npos, nyaw = nxt[2], nxt[3]
        Rn = rot_z(nyaw)
        nflat = npos + Vector((0.0, 0.0, self.ankle_h))
        hp = npos + Rn @ Vector((0.0, self.heel.y, 0.0))
        R1 = Rn @ Matrix.Rotation(-math.radians(12.0), 3, "X")
        a1 = hp + R1 @ (Rn.transposed() @ (nflat - hp)) + Vector((0.0, 0.0, HEEL_LIFT))
        k = smooth(u)
        ankle = a0.lerp(a1, k)
        dist = (a1 - a0).length
        ankle.z += (0.05 + 0.06 * min(1.0, dist / 0.6)) * math.sin(math.pi * u) ** 1.2
        yaw_t = yaw + (nyaw - yaw) * k
        pitch = start_pitch + (math.radians(12.0) - start_pitch) * smooth(u * 1.15)
        return ankle, yaw_t, pitch, False

    # --- kneel, rise --------------------------------------------------------------------
    def kneel_targets(self) -> Dict[str, object]:
        K = KNEEL_SPOT
        return {
            "pelvis": K + local((0.0, 0.40, 0.0)),
            "ballR": K + local((-0.1, 0.86, 0.022)),
            "pitchR": -math.radians(62.0),
        }

    def feet(self, t: float) -> Dict[str, Tuple[Vector, float, float, bool]]:
        out = {s: self.foot_walk(s, t) for s in "LR"}
        kt = self.kneel_targets()
        flatR = KNEEL_SPOT + local((-0.1, 0.0, self.ankle_h))
        ballR = kt["ballR"]
        pr = kt["pitchR"]
        R = Matrix.Rotation(-pr, 3, "X")
        kneel_ankle = ballR + local(R @ (-Vector((0.0, self.ball.y, self.ball.z))))
        # Out to the kneel (step back onto the toes) and back (step forward to stand).
        a = smooth((t - (self.t_kneel + 0.05)) / 0.55)
        b = smooth((t - (self.t_rise + 0.85)) / 0.55)
        k = a * (1.0 - b)
        if k > 0.0:
            u_out = (t - (self.t_kneel + 0.05)) / 0.55
            u_back = (t - (self.t_rise + 0.85)) / 0.55
            lift = 0.0
            if 0.0 < u_out < 1.0:
                lift = 0.07 * math.sin(math.pi * u_out)
            if 0.0 < u_back < 1.0:
                lift = 0.08 * math.sin(math.pi * u_back)
            ankle = flatR.lerp(kneel_ankle, k) + Vector((0.0, 0.0, lift + 0.065 * math.sin(math.pi * k)))
            out["R"] = (ankle, FACE_YAW, pr * k, k > 0.5)
        return out

    def pelvis(self, t: float, feet) -> Tuple[Vector, float]:
        s = self.s_at(t)
        p, d = self.path.at(s)
        yaw = yaw_of(d)
        # Turn to face the tree over the last steps.
        turn = smooth((t - (self.t_arrive - 1.1)) / 1.2)
        yaw = yaw + (self._wrap(FACE_YAW - yaw)) * turn
        # Lateral sway toward the planted foot; settle between the feet at the end.
        cL, cR = feet["L"][0], feet["R"][0]
        mid = (cL + cR) * 0.5
        mid.z = 0.0
        p = p.lerp(Vector((mid.x, mid.y, 0.0)), 0.35 + 0.65 * smooth((t - (self.t_arrive - 0.6)) / 0.6))
        kt = self.kneel_targets()
        down = smooth((t - (self.t_kneel + 0.2)) / 1.25)
        up = smooth((t - (self.t_rise + 0.05)) / 1.15)
        kk = down * (1.0 - up)
        if kk > 0.0:
            p = p.lerp(Vector((kt["pelvis"].x, kt["pelvis"].y, 0.0)), kk)
        return p, yaw

    @staticmethod
    def _wrap(a: float) -> float:
        return (a + math.pi) % math.tau - math.pi

    # --- canonical upper body ---------------------------------------------------------
    def upper(self, t: float, feet, yaw: float, pelvis_xy: Vector) -> Dict[str, Tuple[float, float, float]]:
        """Euler poses in the Vanguard rig's conventions."""
        heading = rot_z(yaw) @ Vector((0.0, -1.0, 0.0))
        fL = (feet["L"][0] - pelvis_xy).dot(heading)
        fR = (feet["R"][0] - pelvis_xy).dot(heading)
        walking = 1.0 - smooth((t - (self.t_arrive - 0.5)) / 0.7)
        sw = max(-1.0, min(1.0, (fR - fL) / 0.55)) * walking
        P: Dict[str, Tuple[float, float, float]] = {
            "hips": (4.0 * walking, -5.0 * sw, 0.0),
            "spine": (2.0, 1.5 * sw, 0.0),
            "chest": (1.0 * walking, 3.5 * sw, 0.0),
            "neck": (-2.0, 0.0, 0.0),
            "head": (4.0 * walking, 0.0, 0.0),
            "shoulder.L": (0.0, 0.0, 0.0),
            "shoulder.R": (0.0, 0.0, 0.0),
            "upper_arm.L": (3.0 + 20.0 * sw, 0.0, -18.0),
            "upper_arm.R": (3.0 - 20.0 * sw, 0.0, 18.0),
            "forearm.L": (14.0 + 12.0 * max(0.0, sw), 0.0, 0.0),
            "forearm.R": (14.0 + 12.0 * max(0.0, -sw), 0.0, 0.0),
            "hand.L": (-4.0, 0.0, 0.0),
            "hand.R": (-4.0, 0.0, 0.0),
        }
        K = G.Key
        M = G.merged
        stand = {"hips": (0.0, 0.0, 0.0), "spine": (2.0, 0.0, 0.0), "chest": (0.0, 0.0, 0.0), "neck": (-2.0, 0.0, 0.0), "head": (0.0, 0.0, 0.0),
                 "upper_arm.L": (3.0, 0.0, -18.0), "upper_arm.R": (3.0, 0.0, 18.0), "forearm.L": (14.0, 0.0, 0.0), "forearm.R": (14.0, 0.0, 0.0),
                 "hand.L": (-4.0, 0.0, 0.0), "hand.R": (-4.0, 0.0, 0.0), "shoulder.L": (0.0, 0.0, 0.0), "shoulder.R": (0.0, 0.0, 0.0)}
        look_up = G.add_pose(stand, {"neck": (-14.0, 0.0, 0.0), "head": (-24.0, 0.0, 0.0), "chest": (-6.0, 0.0, 0.0), "spine": (-2.0, 0.0, 0.0)})
        settle = G.add_pose(stand, {"neck": (6.0, 0.0, 0.0), "head": (4.0, 0.0, 0.0)})
        lean = M(stand, {"hips": (16.0, 0.0, 0.0), "spine": (8.0, 0.0, 0.0), "chest": (10.0, 0.0, 0.0), "neck": (6.0, 0.0, 0.0), "head": (6.0, 0.0, 0.0),
                         "upper_arm.L": (24.0, 0.0, -14.0), "forearm.L": (30.0, 0.0, 0.0), "upper_arm.R": (10.0, 0.0, 22.0), "forearm.R": (18.0, 0.0, 0.0)})
        knelt = M(stand, {"hips": (6.0, 0.0, 0.0), "spine": (3.0, 0.0, 0.0), "chest": (2.0, 0.0, 0.0), "neck": (5.0, 0.0, 0.0), "head": (3.0, 0.0, 0.0),
                          "upper_arm.L": (48.0, 0.0, -12.0), "forearm.L": (64.0, 0.0, 0.0), "hand.L": (4.0, 0.0, 0.0),
                          "upper_arm.R": (6.0, 0.0, 16.0), "forearm.R": (16.0, 0.0, 0.0), "hand.R": (0.0, 0.0, 0.0)})
        # Bowed, the face turned a little to his right (toward the land-side camera).
        bowed = G.add_pose(knelt, {"neck": (8.0, -6.0, 0.0), "head": (10.0, -10.0, 0.0), "chest": (2.0, 0.0, 0.0)})
        lifted = G.add_pose(knelt, {"neck": (-6.0, 0.0, 0.0), "head": (-8.0, 0.0, 0.0), "chest": (-2.0, 0.0, 0.0)})
        push = G.add_pose(lean, {"hips": (6.0, 0.0, 0.0), "upper_arm.L": (14.0, 0.0, 0.0), "forearm.L": (20.0, 0.0, 0.0)})
        tall = M(stand, {"spine": (-2.0, 0.0, 0.0), "chest": (-3.0, 0.0, 0.0), "neck": (-2.0, 0.0, 0.0), "head": (-4.0, 0.0, 0.0),
                         "upper_arm.L": (4.0, 0.0, -17.0), "forearm.L": (16.0, 0.0, 0.0), "upper_arm.R": (4.0, 0.0, 17.0), "forearm.R": (16.0, 0.0, 0.0)})
        # The call: he turns to look back over his left shoulder (toward the sea), then his
        # head lifts to the Well high in the sky.
        call = M(stand, {"hips": (0.0, 14.0, 0.0), "spine": (-3.0, 12.0, 0.0), "chest": (-5.0, 20.0, 0.0), "neck": (-8.0, 28.0, 0.0), "head": (-12.0, 36.0, -5.0),
                         "upper_arm.L": (-6.0, 0.0, -14.0), "forearm.L": (14.0, 0.0, 0.0), "upper_arm.R": (10.0, 0.0, 15.0), "forearm.R": (20.0, 0.0, 0.0)})
        call_up = G.add_pose(call, {"spine": (-5.0, 0.0, 0.0), "chest": (-10.0, 0.0, 0.0), "neck": (-20.0, 0.0, 0.0), "head": (-28.0, 0.0, 0.0)})
        call_set = G.add_pose(call_up, {"head": (-2.0, 2.0, 0.0), "neck": (-1.0, 1.0, 0.0)})
        ta, tk, tkn, tr, ts, tt = self.t_arrive, self.t_kneel, self.t_knelt, self.t_rise, self.t_stood, self.t_turn
        tl = self.t_look
        still = G.add_pose(stand, {"head": (2.0, -5.0, 0.0), "neck": (1.0, -2.0, 0.0), "chest": (-1.0, 0.0, 0.0)})
        keys = (
            K(ta + 0.3, stand),
            K(ta + 3.4, still),
            K(tl - 0.9, stand),
            K(tl - 0.1, look_up),
            K(tl + 1.0, look_up),
            K(tk + 0.15, settle),
            K(tk + 0.75, lean),
            K(tkn - 0.05, knelt),
            K(tkn + 0.9, bowed),
            K(tr - 0.6, G.add_pose(bowed, {"neck": (2.0, 0.0, 0.0)})),
            K(tr - 0.05, lifted),
            K(tr + 0.55, push),
            K(ts - 0.15, G.add_pose(tall, {"chest": (2.0, 0.0, 0.0), "head": (2.0, 0.0, 0.0)})),
            K(ts + 0.35, tall),
            K(tt, tall),
            K(tt + 0.45, call),
            K(tt + 0.85, call_up),
            K(tt + 1.5, call_set),
            K(self.t_end + 1.0, call_set),
        )
        if t > keys[0].frame:
            act = G.sample_keys(keys, t)
            weight = smooth((t - keys[0].frame) / 0.7)
            for name in act:
                a_ = P.get(name, (0.0, 0.0, 0.0))
                P[name] = tuple(x + (y - x) * weight for x, y in zip(a_, act[name]))
        # Breath: slow, deeper while kneeling.
        br = math.sin(math.tau * t / 4.2)
        depth = 1.0 + 1.5 * smooth((t - tkn) / 1.0) * (1.0 - smooth((t - tr) / 0.5))
        P["chest"] = tuple(a + b for a, b in zip(P["chest"], (-1.2 * br * depth, 0.0, 0.0)))
        P["neck"] = tuple(a + b for a, b in zip(P["neck"], (0.6 * br * depth, 0.0, 0.0)))
        return P


def lag_pose(perf: Performance, fn, t: float, feet, yaw, pxy):
    """Overlap: the head and arms trail the torso by a few frames."""
    base = fn(t, feet, yaw, pxy)
    lags = {"neck": 0.06, "head": 0.1, "upper_arm.L": 0.08, "upper_arm.R": 0.08, "forearm.L": 0.13, "forearm.R": 0.13, "hand.L": 0.16, "hand.R": 0.16}
    for name, lag in lags.items():
        tt = t - lag
        f2 = perf.feet(tt)
        p2, y2 = perf.pelvis(tt, f2)
        base[name] = fn(tt, f2, y2, p2)[name]
    return base
