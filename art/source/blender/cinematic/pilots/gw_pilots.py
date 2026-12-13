"""Gravity Well opening cinematic: human pilot characters.

Import from any cinematic script (Blender 5.2):

    import sys; from pathlib import Path
    sys.path.insert(0, str(Path(__file__).resolve().parent / "pilots"))
    import gw_pilots as P

    rig = P.load_pilot("vanguard")          # real pilot if pilots/pilot_vanguard.blend exists, else proxy
    rig.location = (0, 2, 0)                # move/rotate the RIG OBJECT to place the pilot
    P.kneel_pose(rig, frame=40)             # helpers optionally insert keyframes at `frame`
    P.set_expr(rig, "contemplative", 0.8, frame=40)

THE CONTRACT
    collection  PILOT_<id>  holding an armature object  PILOT_<id>_rig  (plus meshes parented to it)
    real metres, feet at the origin, facing -Y (the character's left is +X)
    bones: root, hips, spine, chest, neck, head, jaw, eye.L/R, shoulder.L/R, upper_arm.L/R,
           forearm.L/R, hand.L/R, thumb|index|middle|ring|pinky.01-03.L/R,
           thigh.L/R, shin.L/R, foot.L/R, toe.L/R
    face shape keys (where present) are called expr_*: blink, brow_down, brow_up, jaw_open,
           smile_cruel, contempt, contemplative (and maybe more; see list_exprs()).
    rig["gw_pilot_proxy"] is True on the proxy mannequin, False on the real pilot.

BONE AXES (every bone; same on the proxy and the real pilots)
    Rotations are Euler XYZ in degrees, in each bone's own rest frame.
    +X is the joint's natural FLEXION:
        hips/spine/chest/neck/head   bend forward, nod down
        jaw                          open
        eye                          look down
        shoulder/upper_arm/forearm   swing forward (forearm: bend elbow)
        hand                         bend wrist toward the palm
        fingers, thumb               curl toward the palm
        thigh                        raise the knee forward
        shin                         bend the knee (heel back)
        foot, toe                    toes up (dorsiflex); negative = point the toes
    +Y is twist along the bone. For the spine/neck/head: turn the face to the CHARACTER'S LEFT.
    +Z is the remaining sideways bend. Spine/neck/head: lean toward the character's right.
        Fingers: use hand_pose(spread=...) which works out the sign per finger.
    The rest pose is an A-pose: arms ~40 degrees below horizontal, palms down/in, fingers straight.

HELPERS (all take rig = the armature object; `frame=` inserts keyframes on what they touched)
    load_pilot(id)                          -> rig
    build_proxy_pilot(id)                   -> rig (mannequin, same bones, rough proportions)
    set_bone_rot(rig, bone, x, y, z, frame=None, add=False)
    get_bone_rot(rig, bone)                 -> (x, y, z) degrees
    move_bone_world(rig, bone, (dx,dy,dz), frame=None)  translate a bone by a world-space offset
    hand_pose(rig, side, curl=0, spread=0, thumb=None, profile=(1,1,1), fingers=..., frame=None)
        curl 0..1 (1 = fist; negative = hyperextend a little), spread degrees fan-out.
        profile scales the curl of joints .01/.02/.03: (0.3, 0.8, 1.0) = a tentacle-like hook.
    spread_hand(rig, side, amount=1.0, frame=None)          the Abyssal's open-claw spread
    curl_hand(rig, side, amount=1.0, frame=None)            ...and its tentacle curl
    kneel_pose(rig, down_knee="R", lean=12, head_bow=20, hand="knee", frame=None)
        one knee on the ground, the other foot planted; hips lowered so the knee touches z=0
        (in the rig's own space). hand="knee" rests the up-side hand on its knee; "ground"
        reaches it down in front of the planted foot; None leaves the arms alone.
    reach(rig, side, target, frame=None, pole=None)   IK the arm to a world point (an Empty is
        created/reused: PILOT_<id>_reach.<side>); returns the empty. Key the empty to animate.
    release_reach(rig, side, frame=None)               fade the IK off (influence 0)
    look_over_left_shoulder(rig, amount=1.0, up=10, frame=None)
    look_eyes(rig, yaw=0, pitch=0, frame=None)          +yaw = character's left, +pitch = up
    set_expr(rig, name, value, frame=None)              name with or without the "expr_" prefix
    list_exprs(rig)                                     -> sorted list of expr_* names
    reset_pose(rig, frame=None)
    bone_world(rig, bone, tail=False)                   -> world Vector of the posed head/tail
    plant_feet(rig, frame=None)                         drop/raise hips so the lowest foot touches z=0
    key_pose(rig, frame, bones=None)                    keyframe rotation+location of bones

Headless test:  blender -b --factory-startup --python gw_pilots.py -- --test [--out DIR]
"""

from __future__ import annotations

import math
import sys
from pathlib import Path
from typing import Dict, Iterable, List, Optional, Sequence, Tuple

import bpy
from mathutils import Matrix, Vector

HERE = Path(__file__).resolve().parent
PILOT_IDS = ("vanguard", "abyssal", "bell", "seer")

FINGERS = ("thumb", "index", "middle", "ring", "pinky")
SIDES = ("L", "R")

CONTRACT_BONES = (
    ["root", "hips", "spine", "chest", "neck", "head", "jaw", "eye.L", "eye.R"]
    + [f"{b}.{s}" for s in SIDES for b in ("shoulder", "upper_arm", "forearm", "hand")]
    + [f"{f}.0{i}.{s}" for s in SIDES for f in FINGERS for i in (1, 2, 3)]
    + [f"{b}.{s}" for s in SIDES for b in ("thigh", "shin", "foot", "toe")]
)

EXPR_NAMES = ("blink", "brow_down", "brow_up", "jaw_open", "smile_cruel", "contempt", "contemplative")
EXPR_EXTRA = {"bell": ("eyes_closed", "serene"), "seer": ("calm", "focus", "eyes_closed", "flinch")}   # pilot-specific keys on top of EXPR_NAMES


# ---------------------------------------------------------------------------------------------
# Proportions
# ---------------------------------------------------------------------------------------------

PROFILES: Dict[str, Dict[str, float]] = {
    # height in metres; widths/radii are multipliers on a lean 1.80 m male
    "vanguard": dict(height=1.80, shoulder=1.0, hips=0.95, limb=0.95, torso=0.92, belly=0.0, neck=1.0, head=1.0),
    "abyssal": dict(height=1.75, shoulder=1.22, hips=1.45, limb=1.75, torso=1.9, belly=1.0, neck=1.6, head=1.15),
    # the Seer / bell pilot: a slight young woman, about 1.68 m
    "bell": dict(height=1.68, shoulder=0.86, hips=1.02, limb=0.82, torso=0.86, belly=0.0, neck=0.85, head=0.96),
    # the Void Seer's pilot: slender, athletic young woman, about 1.70 m
    "seer": dict(height=1.70, shoulder=0.9, hips=1.0, limb=0.85, torso=0.88, belly=0.0, neck=0.86, head=0.96),
}


def _skeleton(profile: Dict[str, float]) -> Dict[str, dict]:
    """Rest skeleton for the proxy: name -> dict(head, tail, parent, z (roll hint), r (radius))."""
    s = profile["height"] / 1.80
    sh = profile["shoulder"]
    hw = profile["hips"]
    lim = profile["limb"]
    tor = profile["torso"]

    def P(x, y, z):
        return Vector((x * s, y * s, z * s))

    bones: Dict[str, dict] = {}

    def add(name, head, tail, parent, z, r):
        bones[name] = dict(head=Vector(head), tail=Vector(tail), parent=parent, z=Vector(z), r=r * s)

    fwd, back, up, down = (0, -1, 0), (0, 1, 0), (0, 0, 1), (0, 0, -1)
    add("root", P(0, 0, 0), P(0, 0.30, 0), None, up, 0.1)
    add("hips", P(0, 0.0, 0.98), P(0, 0.0, 1.08), "root", fwd, 0.13 * tor)
    add("spine", P(0, 0.0, 1.08), P(0, 0.01, 1.24), "hips", fwd, 0.13 * tor)
    add("chest", P(0, 0.01, 1.24), P(0, 0.0, 1.46), "spine", fwd, 0.14 * tor)
    add("neck", P(0, 0.0, 1.47), P(0, -0.012, 1.585), "chest", fwd, 0.05 * profile["neck"])
    add("head", P(0, -0.012, 1.585), P(0, -0.012, 1.79), "neck", fwd, 0.09 * profile["head"])
    add("jaw", P(0, 0.0, 1.64), P(0, -0.085, 1.57), "head", (0, 0.3, -1), 0.04 * profile["head"])
    for sgn, sd in ((1, "L"), (-1, "R")):
        add(f"eye.{sd}", P(0.032 * sgn, -0.083, 1.69), P(0.032 * sgn, -0.103, 1.69), "head", down, 0.012)
        # arm, A-pose 40 degrees below horizontal
        sx = 0.18 * sh
        add(f"shoulder.{sd}", P(0.02 * sgn, -0.015, 1.45), P(sx * sgn, 0.01, 1.455), "chest", fwd, 0.05 * lim)
        a = math.radians(40)
        d = Vector((math.cos(a) * sgn, 0.0, -math.sin(a)))
        shp = P(sx * sgn, 0.01, 1.455)
        elb = shp + d * (0.30 * s) + Vector((0, 0.01, 0)) * s
        wri = elb + d * (0.26 * s) + Vector((0, -0.01, 0)) * s
        add(f"upper_arm.{sd}", shp, elb, f"shoulder.{sd}", fwd, 0.045 * lim)
        add(f"forearm.{sd}", elb, wri, f"upper_arm.{sd}", fwd, 0.038 * lim)
        n = Vector((-math.sin(a) * sgn, 0.0, -math.cos(a)))  # palm normal: down and in
        w = Vector((0, -1, 0))                                # across the hand, toward the thumb
        hand_t = wri + d * (0.095 * s)
        add(f"hand.{sd}", wri, hand_t, f"forearm.{sd}", tuple(n), 0.03 * min(lim, 1.3))
        fat = min(lim, 1.35)
        lens = dict(index=(0.045, 0.027, 0.022), middle=(0.05, 0.031, 0.024),
                    ring=(0.046, 0.029, 0.023), pinky=(0.036, 0.022, 0.02))
        offs = dict(index=(0.027, 0.0), middle=(0.008, 0.004), ring=(-0.011, 0.0), pinky=(-0.028, -0.01))
        for f in ("index", "middle", "ring", "pinky"):
            wo, do = offs[f]
            k = hand_t + w * (wo * s * fat) + d * (do * s)
            spread_dir = (d + w * (wo * 1.2)).normalized()
            prev = f"hand.{sd}"
            for i, L in enumerate(lens[f], 1):
                t = k + spread_dir * (L * s)
                add(f"{f}.0{i}.{sd}", k, t, prev, tuple(n), 0.0095 * fat * (1.0 - 0.12 * (i - 1)))
                prev, k = f"{f}.0{i}.{sd}", t
        # thumb: from the base of the palm, out toward the index side and slightly palmward
        k = wri + d * (0.022 * s) + w * (0.018 * s * fat) + n * (0.012 * s)
        tdir = (d * 0.55 + w * 0.75 + n * 0.35).normalized()
        tz = (n * 0.75 - w * 0.6).normalized()
        prev = f"hand.{sd}"
        for i, L in enumerate((0.046, 0.034, 0.028), 1):
            dd = (tdir + d * (0.25 * (i - 1))).normalized()
            t = k + dd * (L * s)
            add(f"thumb.0{i}.{sd}", k, t, prev, tuple(tz), 0.011 * fat * (1.0 - 0.1 * (i - 1)))
            prev, k = f"thumb.0{i}.{sd}", t
        # leg
        hx = 0.092 * hw
        kx = 0.10 * min(hw, 1.25)
        add(f"thigh.{sd}", P(hx * sgn, 0.0, 0.93), P(kx * sgn, -0.01, 0.50), "hips", fwd, 0.075 * lim)
        add(f"shin.{sd}", P(kx * sgn, -0.01, 0.50), P(kx * sgn, 0.02, 0.085), f"thigh.{sd}", back, 0.05 * lim)
        add(f"foot.{sd}", P(kx * sgn, 0.02, 0.085), P(kx * sgn, -0.105, 0.025), f"shin.{sd}", up, 0.04 * min(lim, 1.3))
        add(f"toe.{sd}", P(kx * sgn, -0.105, 0.025), P(kx * sgn, -0.165, 0.02), f"foot.{sd}", up, 0.03 * min(lim, 1.3))
    return bones


# ---------------------------------------------------------------------------------------------
# Generic building blocks (also used by build_pilots.py for the real pilots)
# ---------------------------------------------------------------------------------------------

def _ensure_collection(name: str) -> bpy.types.Collection:
    col = bpy.data.collections.get(name)
    if col is None:
        col = bpy.data.collections.new(name)
    if col.name not in bpy.context.scene.collection.children:
        try:
            bpy.context.scene.collection.children.link(col)
        except RuntimeError:
            pass
    return col


def build_armature(pid: str, bones: Dict[str, dict], col: bpy.types.Collection) -> bpy.types.Object:
    """Create PILOT_<pid>_rig from a skeleton spec (head, tail, parent, z roll hint)."""
    arm = bpy.data.armatures.new(f"PILOT_{pid}_rig")
    rig = bpy.data.objects.new(f"PILOT_{pid}_rig", arm)
    col.objects.link(rig)
    arm.display_type = "STICK"
    rig.show_in_front = True
    view_layer = bpy.context.view_layer
    prev_active = view_layer.objects.active
    view_layer.objects.active = rig
    for o in view_layer.objects:
        o.select_set(False)
    rig.select_set(True)
    bpy.ops.object.mode_set(mode="EDIT")
    eb = arm.edit_bones
    for name, b in bones.items():
        e = eb.new(name)
        e.head = b["head"]
        e.tail = b["tail"]
        e.align_roll(Vector(b["z"]))
    for name, b in bones.items():
        if b["parent"]:
            e = eb[name]
            e.parent = eb[b["parent"]]
            e.use_connect = False
    bpy.ops.object.mode_set(mode="OBJECT")
    for name in bones:
        pb = rig.pose.bones[name]
        pb.rotation_mode = "XYZ"
        rig.data.bones[name].use_deform = name not in ("root",)
    view_layer.objects.active = prev_active if prev_active else rig
    return rig


def _segment_distances(co, heads, tails):
    import numpy as np
    ab = tails - heads                                  # (B,3)
    ab2 = (ab * ab).sum(1) + 1e-12                      # (B,)
    ap = co[:, None, :] - heads[None, :, :]             # (V,B,3)
    t = np.clip((ap * ab[None]).sum(2) / ab2[None], 0.0, 1.0)
    closest = heads[None] + t[..., None] * ab[None]
    return np.linalg.norm(co[:, None, :] - closest, axis=2), t


def skin_weights(obj: bpy.types.Object, rig: bpy.types.Object, radii: Dict[str, float],
                 smooth_iters: int = 6, exclude: Sequence[str] = ("root", "eye.L", "eye.R"),
                 allow: Optional[Dict[str, Sequence[str]]] = None, falloff: float = 0.5) -> None:
    """Deterministic skinning: nearest bone (distance / bone radius), then smoothed along mesh edges.

    `allow` optionally maps a vertex-group-name filter: {bone: [allowed bones]} is not used here;
    pass `mask` vertex groups instead via build_pilots.py if needed.
    """
    import numpy as np
    me = obj.data
    mw = obj.matrix_world
    rw = rig.matrix_world
    names = [b.name for b in rig.data.bones if b.use_deform and b.name not in exclude]
    heads = np.array([list(rw @ rig.data.bones[n].head_local) for n in names])
    tails = np.array([list(rw @ rig.data.bones[n].tail_local) for n in names])
    rad = np.array([radii.get(n, 0.05) for n in names])
    co = np.array([list(mw @ v.co) for v in me.vertices])
    d, _t = _segment_distances(co, heads, tails)
    nd = d / rad[None]
    # soft initial weights from normalised distance (sharp), then smooth over the surface graph
    best = nd.min(1, keepdims=True)
    w = np.exp(-(nd - best) / max(falloff, 1e-3) * 6.0)
    w[nd - best > 1.5 * falloff] = 0.0
    w /= w.sum(1, keepdims=True)
    # edges for smoothing
    ev = np.array([e.vertices[:] for e in me.edges], dtype=np.int64)
    nv = len(me.vertices)
    if len(ev) and smooth_iters:
        deg = np.bincount(ev.ravel(), minlength=nv).astype(float) + 1e-9
        for _ in range(smooth_iters):
            acc = np.zeros_like(w)
            np.add.at(acc, ev[:, 0], w[ev[:, 1]])
            np.add.at(acc, ev[:, 1], w[ev[:, 0]])
            w = 0.5 * w + 0.5 * acc / deg[:, None]
    w[w < 0.01] = 0.0
    w /= w.sum(1, keepdims=True) + 1e-12
    for vg in list(obj.vertex_groups):
        obj.vertex_groups.remove(vg)
    for j, n in enumerate(names):
        col = w[:, j]
        idx = np.nonzero(col > 0.0)[0]
        if not len(idx):
            continue
        vg = obj.vertex_groups.new(name=n)
        # group by identical value is overkill; add one by one
        for i in idx.tolist():
            vg.add([i], float(col[i]), "REPLACE")
    mod = obj.modifiers.get("Armature") or obj.modifiers.new("Armature", "ARMATURE")
    mod.object = rig
    mod.use_deform_preserve_volume = True
    # armature must come first
    i = obj.modifiers.find("Armature")
    if i > 0:
        obj.modifiers.move(i, 0)


def _material(name: str, color, rough=0.6, sss=0.0) -> bpy.types.Material:
    m = bpy.data.materials.get(name)
    if m:
        return m
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    bsdf = m.node_tree.nodes.get("Principled BSDF")
    bsdf.inputs["Base Color"].default_value = (*color, 1.0)
    bsdf.inputs["Roughness"].default_value = rough
    if sss:
        bsdf.inputs["Subsurface Weight"].default_value = sss
        bsdf.inputs["Subsurface Radius"].default_value = (1.0, 0.35, 0.2)
        bsdf.inputs["Subsurface Scale"].default_value = 0.01
    m.diffuse_color = (*color, 1.0)
    return m


# ---------------------------------------------------------------------------------------------
# Proxy mannequin
# ---------------------------------------------------------------------------------------------

def _proxy_mesh(pid: str, bones: Dict[str, dict], profile: Dict[str, float], col) -> bpy.types.Object:
    """A continuous mannequin skin generated with the Skin modifier along the bones."""
    s = profile["height"] / 1.80
    verts: List[Vector] = []
    radii: List[Tuple[float, float]] = []
    edges: List[Tuple[int, int]] = []
    index: Dict[str, int] = {}

    def node(key, co, r):
        if key in index:
            return index[key]
        index[key] = len(verts)
        verts.append(Vector(co))
        radii.append((r[0], r[1]) if isinstance(r, tuple) else (r, r))
        return index[key]

    def chain(keys_cos_r, subdiv=1):
        prev = None
        for key, co, r in keys_cos_r:
            i = node(key, co, r)
            if prev is not None:
                if subdiv > 1:
                    a, b = verts[prev], verts[i]
                    ra, rb = radii[prev], radii[i]
                    last = prev
                    for k in range(1, subdiv):
                        t = k / subdiv
                        j = node(f"{key}_sub{k}_{prev}", a.lerp(b, t),
                                 (ra[0] + (rb[0] - ra[0]) * t, ra[1] + (rb[1] - ra[1]) * t))
                        edges.append((last, j))
                        last = j
                    edges.append((last, i))
                else:
                    edges.append((prev, i))
            prev = i

    tor, lim, hd, nk = profile["torso"], profile["limb"], profile["head"], profile["neck"]
    B = bones
    # torso + head (radii: x = lateral, y = front/back for vertical edges)
    chain([
        ("pelvis", B["hips"]["head"] + Vector((0, 0.005, -0.03)) * s, (0.15 * s * profile["hips"], 0.105 * s * tor)),
        ("waist", B["hips"]["tail"], (0.135 * s * tor, 0.10 * s * tor)),
        ("ribs_low", B["spine"]["tail"], (0.145 * s * tor * 0.98, 0.105 * s * tor)),
        ("ribs", B["chest"]["head"].lerp(B["chest"]["tail"], 0.6), (0.155 * s * tor * 0.9 * profile["shoulder"], 0.11 * s * tor)),
        ("chest_top", B["chest"]["tail"], (0.11 * s * profile["shoulder"], 0.08 * s * tor)),
        ("neck_top", B["neck"]["tail"], (0.05 * s * nk, 0.055 * s * nk)),
        ("head_low", B["head"]["head"] + Vector((0, -0.02, 0.045)) * s, (0.06 * s * hd, 0.075 * s * hd)),
        ("head_mid", B["head"]["head"] + Vector((0, -0.005, 0.105)) * s, (0.077 * s * hd, 0.10 * s * hd)),
        ("head_top", B["head"]["tail"] + Vector((0, 0.0, -0.03)) * s, (0.06 * s * hd, 0.075 * s * hd)),
    ], subdiv=2)
    for sd in SIDES:
        chain([
            ("chest_top", None, None),
            (f"sh.{sd}", B[f"upper_arm.{sd}"]["head"], 0.055 * s * lim),
            (f"elb.{sd}", B[f"forearm.{sd}"]["head"], 0.04 * s * lim),
            (f"wri.{sd}", B[f"hand.{sd}"]["head"], (0.03 * s * min(lim, 1.4), 0.022 * s * min(lim, 1.4))),
            (f"palm.{sd}", B[f"hand.{sd}"]["head"].lerp(B[f"hand.{sd}"]["tail"], 0.55), (0.04 * s * min(lim, 1.4), 0.016 * s * min(lim, 1.4))),
        ], subdiv=3)
        for f in ("index", "middle", "ring", "pinky"):
            r0 = B[f"{f}.01.{sd}"]["r"]
            chain([
                (f"palm.{sd}", None, None),
                (f"{f}.k.{sd}", B[f"{f}.01.{sd}"]["head"], r0 * 1.05),
                (f"{f}.1.{sd}", B[f"{f}.02.{sd}"]["head"], r0 * 0.95),
                (f"{f}.2.{sd}", B[f"{f}.03.{sd}"]["head"], r0 * 0.85),
                (f"{f}.3.{sd}", B[f"{f}.03.{sd}"]["tail"], r0 * 0.7),
            ], subdiv=2)
        r0 = B[f"thumb.01.{sd}"]["r"]
        chain([
            (f"wri.{sd}", None, None),
            (f"thumb.k.{sd}", B[f"thumb.01.{sd}"]["head"], r0 * 1.2),
            (f"thumb.1.{sd}", B[f"thumb.02.{sd}"]["head"], r0 * 1.0),
            (f"thumb.2.{sd}", B[f"thumb.03.{sd}"]["head"], r0 * 0.9),
            (f"thumb.3.{sd}", B[f"thumb.03.{sd}"]["tail"], r0 * 0.7),
        ], subdiv=2)
        chain([
            ("pelvis", None, None),
            (f"hip.{sd}", B[f"thigh.{sd}"]["head"] + Vector((0, 0, -0.04)) * s, 0.085 * s * lim),
            (f"knee.{sd}", B[f"shin.{sd}"]["head"], 0.055 * s * lim),
            (f"ankle.{sd}", B[f"foot.{sd}"]["head"], 0.037 * s * min(lim, 1.4)),
            (f"ball.{sd}", B[f"toe.{sd}"]["head"] + Vector((0, 0, 0.005)) * s, (0.045 * s * min(lim, 1.3), 0.022 * s)),
            (f"tip.{sd}", B[f"toe.{sd}"]["tail"] + Vector((0, 0, 0.008)) * s, (0.04 * s * min(lim, 1.3), 0.016 * s)),
        ], subdiv=3)
    # chain() with key-only entries: patch None coords (they were existing nodes)
    me = bpy.data.meshes.new(f"PILOT_{pid}_proxy_cage")
    me.from_pydata([tuple(v) for v in verts], edges, [])
    obj = bpy.data.objects.new(f"PILOT_{pid}_proxy_tmp", me)
    col.objects.link(obj)
    skin = obj.modifiers.new("Skin", "SKIN")
    skin.branch_smoothing = 0.6
    skin.use_smooth_shade = True
    sv = me.skin_vertices[0].data
    for i, r in enumerate(radii):
        sv[i].radius = r
    sv[index["pelvis"]].use_root = True
    sub = obj.modifiers.new("Sub", "SUBSURF")
    sub.levels = 2
    dg = bpy.context.evaluated_depsgraph_get()
    body = bpy.data.meshes.new_from_object(obj.evaluated_get(dg))
    body.name = f"PILOT_{pid}_proxy_body"
    bpy.data.objects.remove(obj)
    bpy.data.meshes.remove(me)
    out = bpy.data.objects.new(f"PILOT_{pid}_body", body)
    col.objects.link(out)
    # belly / chest mass for heavy builds: push the front and sides of the torso out
    if profile["belly"] > 0.0:
        bc = (B["hips"]["tail"] + Vector((0, -0.05, -0.02)) * s)
        for v in body.vertices:
            p = v.co
            dz = (p.z - bc.z) / (0.24 * s)
            if abs(dz) > 1.6 or abs(p.x) > 0.32 * s:
                continue
            front = max(0.0, -(p.y - 0.02 * s)) / (0.15 * s)
            fall = math.exp(-dz * dz * 1.4) * min(1.0, front) * math.exp(-(p.x / (0.24 * s)) ** 2)
            push = 0.13 * s * profile["belly"] * fall
            sag = -0.04 * s * profile["belly"] * fall * max(0.0, 1.0 - dz)
            side = 0.03 * s * profile["belly"] * math.exp(-dz * dz * 2.0) * math.copysign(min(1.0, abs(p.x) / (0.12 * s)), p.x)
            v.co = Vector((p.x + side, p.y - push, p.z + sag))
        # jowls / double chin
        ch = B["jaw"]["tail"]
        for v in body.vertices:
            p = v.co
            d2 = ((p.x / (0.07 * s)) ** 2 + ((p.y - ch.y - 0.035 * s) / (0.06 * s)) ** 2 + ((p.z - ch.z + 0.035 * s) / (0.045 * s)) ** 2)
            if d2 < 4.0:
                f = math.exp(-d2)
                v.co = Vector((p.x * (1 + 0.25 * f), p.y - 0.025 * s * f, p.z - 0.012 * s * f))
    body.update()
    for p in body.polygons:
        p.use_smooth = True
    return out


def _proxy_face_keys(body: bpy.types.Object, bones: Dict[str, dict], s: float) -> None:
    """Crude expression keys so set_expr() works on the proxy (shape is indicative only)."""
    if not body.data.shape_keys:
        body.shape_key_add(name="Basis", from_mix=False)
    head_c = bones["head"]["head"] + Vector((0, -0.01, 0.105)) * s
    eye_z = bones["eye.L"]["head"].z
    chin = bones["jaw"]["tail"]

    def key(name, fn):
        k = body.shape_key_add(name=f"expr_{name}", from_mix=False)
        k.value = 0.0   # Blender 5 creates new keys at 1.0
        for i, v in enumerate(body.data.vertices):
            p = v.co
            if (p - head_c).length > 0.16 * s:
                continue
            off = fn(p)
            if off is not None:
                k.data[i].co = p + off

    def front(p):
        return max(0.0, min(1.0, (-(p.y - head_c.y) - 0.03 * s) / (0.05 * s)))

    def near(p, c, r):
        return math.exp(-((p - c).length / r) ** 2)

    brow = Vector((0, head_c.y - 0.09 * s, eye_z + 0.03 * s))
    key("blink", lambda p: Vector((0, 0, -0.006 * s)) * front(p) * near(p, Vector((math.copysign(0.032 * s, p.x), brow.y, eye_z + 0.01 * s)), 0.02 * s))
    key("brow_down", lambda p: Vector((0, -0.002 * s, -0.008 * s)) * front(p) * near(p, brow, 0.04 * s))
    key("brow_up", lambda p: Vector((0, 0, 0.009 * s)) * front(p) * near(p, brow, 0.04 * s))
    key("jaw_open", lambda p: Vector((0, 0.004 * s, -0.025 * s)) * front(p) * max(0.0, min(1.0, (chin.z + 0.05 * s - p.z) / (0.04 * s))))
    key("smile_cruel", lambda p: Vector((0.006 * s, 0.002 * s, 0.006 * s)) * front(p) * near(p, Vector((0.025 * s, chin.y + 0.01 * s, chin.z + 0.035 * s)), 0.02 * s))
    key("contempt", lambda p: Vector((0.004 * s, 0.0, 0.005 * s)) * front(p) * near(p, Vector((-0.025 * s, chin.y + 0.01 * s, chin.z + 0.035 * s)), 0.02 * s))
    key("contemplative", lambda p: Vector((0, 0, -0.004 * s)) * front(p) * near(p, Vector((math.copysign(0.032 * s, p.x), brow.y, eye_z + 0.01 * s)), 0.02 * s))
    key("eyes_closed", lambda p: Vector((0, 0, -0.006 * s)) * front(p) * near(p, Vector((math.copysign(0.032 * s, p.x), brow.y, eye_z + 0.01 * s)), 0.02 * s))
    key("serene", lambda p: Vector((0, 0, 0.002 * s)) * front(p) * near(p, Vector((0.0, chin.y + 0.01 * s, chin.z + 0.035 * s)), 0.03 * s))
    key("calm", lambda p: Vector((0, 0, -0.002 * s)) * front(p) * near(p, Vector((math.copysign(0.032 * s, p.x), brow.y, eye_z + 0.01 * s)), 0.02 * s))
    key("focus", lambda p: Vector((0, -0.001 * s, -0.005 * s)) * front(p) * near(p, brow, 0.035 * s))
    key("flinch", lambda p: Vector((0, 0, -0.007 * s)) * front(p) * near(p, Vector((math.copysign(0.032 * s, p.x), brow.y, eye_z + 0.01 * s)), 0.025 * s))


def build_proxy_pilot(pid: str) -> bpy.types.Object:
    """Build the mannequin stand-in for pilot `pid`. Returns the armature object."""
    pid = pid.lower()
    if pid not in PROFILES:
        raise ValueError(f"unknown pilot id {pid!r}; expected one of {PILOT_IDS}")
    profile = PROFILES[pid]
    s = profile["height"] / 1.80
    col = bpy.data.collections.new(f"PILOT_{pid}")
    bpy.context.scene.collection.children.link(col)
    bones = _skeleton(profile)
    rig = build_armature(pid, bones, col)
    rig["gw_pilot_proxy"] = True
    rig["gw_pilot_id"] = pid
    body = _proxy_mesh(pid, bones, profile, col)
    body.parent = rig
    radii = {n: b["r"] for n, b in bones.items()}
    radii["jaw"] = 0.03 * s
    skin_weights(body, rig, radii, smooth_iters=5)
    _proxy_face_keys(body, bones, s)
    tint = (0.55, 0.56, 0.6) if pid == "vanguard" else (0.62, 0.55, 0.52)
    body.data.materials.append(_material(f"PILOT_{pid}_proxy_mat", tint, rough=0.55))
    # eyes: small spheres bone-parented
    eye_mat = _material("PILOT_proxy_eye", (0.05, 0.05, 0.06), rough=0.15)
    for sd in SIDES:
        me = bpy.data.meshes.new(f"PILOT_{pid}_eye.{sd}")
        import bmesh
        bm = bmesh.new()
        bmesh.ops.create_uvsphere(bm, u_segments=16, v_segments=10, radius=0.0115 * s)
        bm.to_mesh(me)
        bm.free()
        for p in me.polygons:
            p.use_smooth = True
        me.materials.append(eye_mat)
        eo = bpy.data.objects.new(f"PILOT_{pid}_eye.{sd}", me)
        col.objects.link(eo)
        eo.parent = rig
        eo.parent_type = "BONE"
        eo.parent_bone = f"eye.{sd}"
        # bone parenting puts the child at the bone TAIL; offset back to the head (eye centre)
        L = (bones[f"eye.{sd}"]["tail"] - bones[f"eye.{sd}"]["head"]).length
        eo.matrix_parent_inverse = Matrix.Identity(4)
        eo.location = (0.0, -L, 0.0)
    return rig


# ---------------------------------------------------------------------------------------------
# Loading
# ---------------------------------------------------------------------------------------------

def pilot_blend_path(pid: str) -> Path:
    return HERE / f"pilot_{pid.lower()}.blend"


def load_pilot(pid: str, allow_proxy: bool = True, path: Optional[str] = None) -> bpy.types.Object:
    """Append pilots/pilot_<id>.blend's PILOT_<id> collection, else build the proxy. Returns the rig.

    path: optional explicit .blend (for testing a development build)."""
    pid = pid.lower()
    path = Path(path) if path else pilot_blend_path(pid)
    if path.exists():
        cname = f"PILOT_{pid}"
        with bpy.data.libraries.load(str(path), link=False) as (src, dst):
            if cname not in src.collections:
                raise RuntimeError(f"{path} has no collection {cname}")
            dst.collections = [cname]
        col = dst.collections[0]
        bpy.context.scene.collection.children.link(col)
        rigs = [o for o in col.all_objects if o.type == "ARMATURE"]
        if not rigs:
            raise RuntimeError(f"{path}: collection {cname} has no armature")
        rig = next((o for o in rigs if o.name.startswith(f"PILOT_{pid}_rig")), rigs[0])
        return rig
    if not allow_proxy:
        raise FileNotFoundError(path)
    print(f"[gw_pilots] {path.name} not found; using the proxy mannequin for {pid}")
    return build_proxy_pilot(pid)


# ---------------------------------------------------------------------------------------------
# Posing helpers
# ---------------------------------------------------------------------------------------------

def _pb(rig, bone):
    pb = rig.pose.bones.get(bone)
    if pb is None:
        raise KeyError(f"{rig.name} has no bone {bone!r}")
    if pb.rotation_mode != "XYZ":
        pb.rotation_mode = "XYZ"
    return pb


def _key(pb, frame, loc=False):
    if frame is None:
        return
    pb.keyframe_insert("rotation_euler", frame=frame)
    if loc:
        pb.keyframe_insert("location", frame=frame)


def set_bone_rot(rig, bone: str, x: float = 0.0, y: float = 0.0, z: float = 0.0,
                 frame: Optional[float] = None, add: bool = False) -> None:
    """Set (or with add=True, add to) a bone's Euler XYZ rotation, in degrees."""
    pb = _pb(rig, bone)
    r = Vector((math.radians(x), math.radians(y), math.radians(z)))
    if add:
        pb.rotation_euler = (pb.rotation_euler.x + r.x, pb.rotation_euler.y + r.y, pb.rotation_euler.z + r.z)
    else:
        pb.rotation_euler = tuple(r)
    _key(pb, frame)


def get_bone_rot(rig, bone: str) -> Tuple[float, float, float]:
    pb = _pb(rig, bone)
    return tuple(math.degrees(a) for a in pb.rotation_euler)


def key_pose(rig, frame: float, bones: Optional[Iterable[str]] = None) -> None:
    for n in (bones or [b.name for b in rig.pose.bones]):
        pb = _pb(rig, n)
        pb.keyframe_insert("rotation_euler", frame=frame)
        pb.keyframe_insert("location", frame=frame)


def reset_pose(rig, frame: Optional[float] = None) -> None:
    for pb in rig.pose.bones:
        pb.rotation_mode = "XYZ"
        pb.rotation_euler = (0, 0, 0)
        pb.location = (0, 0, 0)
        pb.scale = (1, 1, 1)
    for c in _reach_constraints(rig):
        c.influence = 0.0
    if frame is not None:
        key_pose(rig, frame)


def _update():
    bpy.context.view_layer.update()


def bone_world(rig, bone: str, tail: bool = False) -> Vector:
    _update()
    pb = rig.pose.bones[bone]
    return rig.matrix_world @ (pb.tail if tail else pb.head)


def move_bone_world(rig, bone: str, delta: Sequence[float], frame: Optional[float] = None, add: bool = True) -> None:
    """Translate a bone by a WORLD-space offset (metres), converted into its local pose space."""
    _update()
    pb = _pb(rig, bone)
    d_arm = rig.matrix_world.to_3x3().inverted() @ Vector(delta)
    # pose-space location is in the bone's rest frame relative to the parent's posed frame
    if pb.parent:
        par = pb.parent.matrix @ (pb.parent.bone.matrix_local.inverted() @ pb.bone.matrix_local)
    else:
        par = pb.bone.matrix_local
    d_loc = par.to_3x3().inverted() @ d_arm
    pb.location = (pb.location + d_loc) if add else d_loc
    if frame is not None:
        pb.keyframe_insert("location", frame=frame)


# --- hands --------------------------------------------------------------------------------------

FIST = {  # degrees at .01/.02/.03 for curl = 1
    "thumb": (25.0, 35.0, 55.0),
    "index": (75.0, 95.0, 65.0),
    "middle": (80.0, 95.0, 65.0),
    "ring": (85.0, 95.0, 65.0),
    "pinky": (88.0, 95.0, 65.0),
}
SPREAD_SCALE = {"thumb": 0.8, "index": 1.0, "middle": 0.15, "ring": 0.6, "pinky": 1.1}


def _spread_sign(rig, finger: str, side: str) -> float:
    """+1 or -1: the sign of a local-Z rotation that fans `finger` away from the middle finger."""
    b = rig.data.bones
    if finger == "middle":
        ref = b[f"index.01.{side}"].head_local - b[f"middle.01.{side}"].head_local
        away = -ref  # the middle finger leans slightly toward the ring side
    else:
        away = b[f"{finger}.01.{side}"].head_local - b[f"middle.01.{side}"].head_local
    bone = b[f"{finger}.01.{side}"]
    x_axis = bone.matrix_local.to_3x3().col[0]
    # +Z rotation moves the tip toward local -X
    return 1.0 if (-x_axis).dot(away) > 0 else -1.0


def hand_pose(rig, side: str, curl: float = 0.0, spread: float = 0.0, thumb: Optional[float] = None,
              profile: Sequence[float] = (1.0, 1.0, 1.0), fingers: Sequence[str] = ("index", "middle", "ring", "pinky"),
              stagger: float = 0.0, frame: Optional[float] = None) -> None:
    """Curl (0..1, 1 = fist) and spread (degrees) the fingers of hand `side` ("L"/"R").

    profile: per-joint multipliers of the curl (.01, .02, .03). stagger: extra curl added from
    index (0) to pinky (stagger) so the fingers roll in a wave. thumb: its own curl (defaults to
    curl * 0.6).
    """
    side = side.upper()[0]
    for i, f in enumerate(fingers):
        c = curl + stagger * (i / max(1, len(fingers) - 1))
        sgn = _spread_sign(rig, f, side)
        for j in range(3):
            ang = FIST[f][j] * c * profile[j]
            z = spread * SPREAD_SCALE[f] * sgn if j == 0 else 0.0
            set_bone_rot(rig, f"{f}.0{j + 1}.{side}", ang, 0.0, z, frame=frame)
    tc = curl * 0.6 if thumb is None else thumb
    sgn = _spread_sign(rig, "thumb", side)
    for j in range(3):
        z = spread * SPREAD_SCALE["thumb"] * sgn if j == 0 else 0.0
        set_bone_rot(rig, f"thumb.0{j + 1}.{side}", FIST["thumb"][j] * tc, 0.0, z, frame=frame)


def spread_hand(rig, side: str, amount: float = 1.0, frame: Optional[float] = None) -> None:
    """The Abyssal's gesture, part 1: fingers fanned wide and slightly bent back, like a starfish."""
    hand_pose(rig, side, curl=-0.12 * amount, spread=22.0 * amount, thumb=-0.2 * amount,
              profile=(1.0, 0.6, 0.4), frame=frame)
    set_bone_rot(rig, f"hand.{side.upper()[0]}", -15.0 * amount, 0.0, 0.0, frame=frame)


def curl_hand(rig, side: str, amount: float = 1.0, frame: Optional[float] = None) -> None:
    """The Abyssal's gesture, part 2: fingers still spread but hooking in from the tips, like tentacles."""
    hand_pose(rig, side, curl=0.75 * amount, spread=16.0 * (1.0 - 0.3 * amount), thumb=0.5 * amount,
              profile=(0.35, 0.9, 1.25), stagger=0.15 * amount, frame=frame)
    set_bone_rot(rig, f"hand.{side.upper()[0]}", 20.0 * amount, 0.0, 0.0, frame=frame)


# --- IK reach -----------------------------------------------------------------------------------

def _reach_constraints(rig):
    out = []
    for sd in SIDES:
        pb = rig.pose.bones.get(f"forearm.{sd}")
        if pb and "gw_reach" in pb.constraints:
            out.append(pb.constraints["gw_reach"])
    return out


def reach(rig, side: str, target: Sequence[float], frame: Optional[float] = None,
          pole: Optional[Sequence[float]] = None, influence: float = 1.0) -> bpy.types.Object:
    """IK the arm (upper_arm + forearm) so the wrist reaches a WORLD point. Returns the target empty.

    The empty is PILOT_<id>_reach.<side>, parented to nothing; key its location to animate. The hand
    keeps its own FK rotation, so pose the wrist/fingers with set_bone_rot/hand_pose as usual.
    """
    side = side.upper()[0]
    pid = rig.get("gw_pilot_id", rig.name.replace("PILOT_", "").replace("_rig", ""))
    name = f"PILOT_{pid}_reach.{side}"
    emp = bpy.data.objects.get(name)
    if emp is None:
        emp = bpy.data.objects.new(name, None)
        emp.empty_display_size = 0.05
        cols = rig.users_collection
        (cols[0] if cols else bpy.context.scene.collection).objects.link(emp)
    emp.location = Vector(target)
    pb = _pb(rig, f"forearm.{side}")
    c = pb.constraints.get("gw_reach")
    if c is None:
        c = pb.constraints.new("IK")
        c.name = "gw_reach"
        c.chain_count = 2
        c.use_tail = True
        c.use_stretch = False
    c.target = emp
    if pole is not None:
        pname = f"PILOT_{pid}_reach_pole.{side}"
        pe = bpy.data.objects.get(pname)
        if pe is None:
            pe = bpy.data.objects.new(pname, None)
            pe.empty_display_size = 0.03
            (rig.users_collection[0] if rig.users_collection else bpy.context.scene.collection).objects.link(pe)
        pe.location = Vector(pole)
        c.pole_target = pe
        c.pole_angle = math.radians(-90)
    c.influence = influence
    if frame is not None:
        emp.keyframe_insert("location", frame=frame)
        c.keyframe_insert("influence", frame=frame)
    return emp


def release_reach(rig, side: str, frame: Optional[float] = None) -> None:
    pb = rig.pose.bones.get(f"forearm.{side.upper()[0]}")
    c = pb.constraints.get("gw_reach") if pb else None
    if c:
        c.influence = 0.0
        if frame is not None:
            c.keyframe_insert("influence", frame=frame)


# --- whole-body poses ---------------------------------------------------------------------------

def plant_feet(rig, frame: Optional[float] = None, floor: float = 0.0) -> float:
    """Move the hips vertically so the lowest foot/toe joint is as high above `floor` (world z)
    as it is at rest (i.e. the soles touch the floor). Returns the world offset applied."""
    _update()
    rest_low = min(min(rig.data.bones[b].head_local.z, rig.data.bones[b].tail_local.z)
                   for sd in SIDES for b in (f"foot.{sd}", f"toe.{sd}"))
    low = min(min(bone_world(rig, b).z, bone_world(rig, b, tail=True).z)
              for sd in SIDES for b in (f"foot.{sd}", f"toe.{sd}"))
    dz = (floor + rest_low * rig.matrix_world.to_scale().z) - low
    move_bone_world(rig, "hips", (0, 0, dz), frame=frame)
    return dz


def _solve_angle(rig, bone, lo, hi, step, cost):
    best = None
    a = lo
    while a <= hi + 1e-6:
        set_bone_rot(rig, bone, a, 0, 0)
        _update()
        c = cost()
        if best is None or c < best[0]:
            best = (c, a)
        a += step
    set_bone_rot(rig, bone, best[1], 0, 0)
    return best[1]


def kneel_pose(rig, down_knee: str = "R", lean: float = 12.0, head_bow: float = 20.0,
               hand: Optional[str] = "knee", frame: Optional[float] = None) -> None:
    """One knee down on the ground, the other foot planted ahead; hips lowered to suit.

    down_knee: the knee that touches the ground ("R" or "L"). lean: forward lean of the torso.
    head_bow: degrees the head bows (contemplative). hand: "knee" rests the up-side hand on its
    knee and lets the other arm hang; "ground" plants the down-side hand on the ground ahead,
    beside the front foot (via reach()); None leaves the arms as they are.
    The pose is solved numerically for the rig's own proportions, so it works on the proxy and
    on the real pilot. The floor is the rig object's own z.
    """
    dn = down_knee.upper()[0]
    up = "L" if dn == "R" else "R"
    floor = rig.matrix_world.translation.z
    sc = rig.matrix_world.to_scale().z
    for pb in rig.pose.bones:
        pb.location = (0, 0, 0)
    rest = rig.data.bones
    foot_tail_h = rest[f"foot.{up}"].tail_local.z * sc
    toe_tail_h = rest[f"toe.{up}"].tail_local.z * sc
    ankle_h = rest[f"foot.{up}"].head_local.z * sc
    knee_r = rest[f"shin.{dn}"].length * 0.11 * sc
    # down leg: thigh about vertical, shin back along the ground, toes tucked under
    set_bone_rot(rig, f"thigh.{dn}", 4.0, 0, 0)
    set_bone_rot(rig, f"shin.{dn}", 96.0, 0, 0)
    _update()
    # lower the hips so the knee rests on the floor
    knee = bone_world(rig, f"shin.{dn}")
    move_bone_world(rig, "hips", (0, 0, floor + knee_r - knee.z))
    _update()
    # toes tucked: the ball of the foot on the floor, then the toes flat
    _solve_angle(rig, f"foot.{dn}", -40, 100, 2,
                 lambda: abs(bone_world(rig, f"foot.{dn}", tail=True).z - (floor + toe_tail_h)))
    _solve_angle(rig, f"toe.{dn}", -20, 100, 2,
                 lambda: abs(bone_world(rig, f"toe.{dn}", tail=True).z - (floor + toe_tail_h)))
    # up leg: hip and knee flexion so the ankle sits at ankle height, just ahead of the knee
    best = None
    for th in range(40, 112, 2):
        set_bone_rot(rig, f"thigh.{up}", th, 0, 0)
        for sh in range(30, 130, 2):
            set_bone_rot(rig, f"shin.{up}", sh, 0, 0)
            _update()
            k = bone_world(rig, f"shin.{up}")
            a = bone_world(rig, f"foot.{up}")
            ahead = k.y - a.y  # +: ankle ahead of the knee (toward -Y in rig space when unrotated)
            err = abs(a.z - (floor + ankle_h)) * 10 + abs(ahead - 0.03 * sc) * 2
            if best is None or err < best[0]:
                best = (err, th, sh)
    _, th, sh = best
    set_bone_rot(rig, f"thigh.{up}", th, 0, 0)
    set_bone_rot(rig, f"shin.{up}", sh, 0, 0)
    _update()
    _solve_angle(rig, f"foot.{up}", -60, 60, 1,
                 lambda: abs(bone_world(rig, f"foot.{up}", tail=True).z - (floor + foot_tail_h)))
    _solve_angle(rig, f"toe.{up}", -30, 30, 2,
                 lambda: abs(bone_world(rig, f"toe.{up}", tail=True).z - (floor + toe_tail_h)))
    # torso and head
    set_bone_rot(rig, "hips", lean * 0.3, 0, 0)
    set_bone_rot(rig, "spine", lean * 0.4, 0, 0)
    set_bone_rot(rig, "chest", lean * 0.3, 0, 0)
    set_bone_rot(rig, "neck", head_bow * 0.4, 0, 0)
    set_bone_rot(rig, "head", head_bow * 0.6, 0, 0)
    lower = 1.0 if dn == "R" else -1.0   # +Z lowers the R arm, -Z lowers the L arm (mirrored rolls)
    if hand == "knee":
        _update()
        k = bone_world(rig, f"shin.{up}")
        hip_up = bone_world(rig, f"thigh.{up}")
        tgt = k.lerp(hip_up, 0.2) + (rig.matrix_world.to_3x3() @ Vector((0, 0.0, 0.06 * sc)))
        reach(rig, up, tgt)
        set_bone_rot(rig, f"hand.{up}", 15, 0, 0)
        hand_pose(rig, up, curl=0.35)
        set_bone_rot(rig, f"upper_arm.{dn}", 10, 0, 30 * lower)
        set_bone_rot(rig, f"forearm.{dn}", 18, 0, 0)
        hand_pose(rig, dn, curl=0.3)
    elif hand == "ground":
        _update()
        a = bone_world(rig, f"foot.{up}")
        hp = bone_world(rig, "hips")
        fwd = rig.matrix_world.to_3x3() @ Vector((0, -1, 0))
        side = rig.matrix_world.to_3x3() @ Vector((1 if dn == "L" else -1, 0, 0))
        tgt = Vector((hp.x, hp.y, floor)) + fwd * (0.42 * sc) + side * (0.16 * sc) + Vector((0, 0, 0.075 * sc))
        reach(rig, dn, tgt)
        set_bone_rot(rig, f"hand.{dn}", -50, 0, 0)
        hand_pose(rig, dn, curl=0.12, spread=8)
        set_bone_rot(rig, f"hand.{up}", 15, 0, 0)
        k = bone_world(rig, f"shin.{up}")
        reach(rig, up, k + (rig.matrix_world.to_3x3() @ Vector((0, 0.03 * sc, 0.06 * sc))))
        hand_pose(rig, up, curl=0.35)
    if frame is not None:
        key_pose(rig, frame)
        for c in _reach_constraints(rig):
            c.keyframe_insert("influence", frame=frame)
            if c.target:
                c.target.keyframe_insert("location", frame=frame)


def look_over_left_shoulder(rig, amount: float = 1.0, up: float = 10.0, frame: Optional[float] = None) -> None:
    """Turn to look back over the character's LEFT shoulder (spread over chest, neck, head, eyes).

    amount 0..1 scales the turn (1 = about 105 degrees of total yaw); up tilts the gaze up, in
    degrees (for looking at the sky).
    """
    a = amount
    set_bone_rot(rig, "spine", get_bone_rot(rig, "spine")[0], 12 * a, 0)
    set_bone_rot(rig, "chest", get_bone_rot(rig, "chest")[0], 18 * a, -3 * a)
    set_bone_rot(rig, "neck", -up * 0.4 * a, 30 * a, 0)
    set_bone_rot(rig, "head", -up * 0.6 * a, 35 * a, 4 * a)
    look_eyes(rig, yaw=12 * a, pitch=up * 0.5 * a)
    if frame is not None:
        for b in ("spine", "chest", "neck", "head", "eye.L", "eye.R"):
            _key(_pb(rig, b), frame)


def float_supine(rig, water_z: float = 0.0, depth: float = 0.0, arm_spread: float = 25.0, frame: Optional[float] = None) -> None:
    """Float on the back: the body lies along +Y (head toward +Y, feet toward -Y of the rig's own
    frame), face up, with the spine `depth` metres below the waterline `water_z` (world z).
    Bell's float hair and gown drape were simulated at the default depth (0.0): the face, throat,
    shoulders and upper chest break the surface.

    Arms open out to the sides, palms up, elbows soft; legs slightly apart, knees soft, toes
    pointed; head tipped back so the ears are in the water. Built on the root bone, so keep the
    rig OBJECT upright and move/rotate it in Z to place and turn the body on the water. Animate
    bobbing with move_bone_world(rig, "root", (0, 0, dz), frame=f).
    """
    reset_pose(rig)
    set_bone_rot(rig, "root", -90.0, 0, 0)
    a = arm_spread
    for sd, sg in (("L", 1.0), ("R", -1.0)):
        set_bone_rot(rig, f"upper_arm.{sd}", -12.0, 0, a * sg)
        set_bone_rot(rig, f"forearm.{sd}", 14.0, -60.0 * sg, 0)
        set_bone_rot(rig, f"hand.{sd}", -8.0, 0, 0)
        hand_pose(rig, sd, curl=0.18, spread=4.0)
        set_bone_rot(rig, f"thigh.{sd}", 6.0, 0, 7.0 * sg)
        set_bone_rot(rig, f"shin.{sd}", 10.0, 0, 0)
        set_bone_rot(rig, f"foot.{sd}", -28.0, 0, 0)
    set_bone_rot(rig, "spine", -4.0, 0, 0)
    set_bone_rot(rig, "neck", -2.0, 0, 0)
    set_bone_rot(rig, "head", -1.0, 0, 0)
    _update()
    sp = (bone_world(rig, "spine") + bone_world(rig, "chest")) * 0.5
    move_bone_world(rig, "root", (0, 0, water_z - depth - sp.z), add=False)
    if frame is not None:
        key_pose(rig, frame)


def set_hair_mode(rig, mode: str = "normal", frame: Optional[float] = None) -> None:
    """Pilots with alternative hair grooms (bell: "normal" hangs, "float" fans out on the water
    when she lies on her back). Shows the matching PILOT_<id>_hair[_<mode>] object, hides the rest."""
    pid = rig.get("gw_pilot_id", "")
    for o in rig.children_recursive:
        if not o.name.startswith(f"PILOT_{pid}_hair"):
            continue
        want = o.name.split(".")[0] == (f"PILOT_{pid}_hair" if mode == "normal" else f"PILOT_{pid}_hair_{mode}")
        o.hide_render = not want
        o.hide_viewport = not want
        if frame is not None:
            o.keyframe_insert("hide_render", frame=frame)
            o.keyframe_insert("hide_viewport", frame=frame)


def set_drape(rig, value: float = 1.0, frame: Optional[float] = None) -> None:
    """Bell's gown: 0 = hanging (standing), 1 = skirt spread flat in the coronal plane (floating on
    her back, with float_supine and set_hair_mode(rig, "float")). Keyable."""
    for o in rig.children_recursive:
        if o.type == "MESH" and o.data.shape_keys and "drape_float" in o.data.shape_keys.key_blocks:
            kb = o.data.shape_keys.key_blocks["drape_float"]
            kb.value = value
            if frame is not None:
                kb.keyframe_insert("value", frame=frame)


def set_eye_glow(rig, value: float, frame: Optional[float] = None) -> None:
    """The Seer's violet eye-glow, 0..1: it shines through the blindfold's weave as two eyes, and
    burns in her irises when the blindfold is off. Keyable. (Every "Glow" Value node in the
    pilot's materials.)"""
    seen = set()
    for o in rig.children_recursive:
        for slot in getattr(o, "material_slots", []):
            m = slot.material
            if m is None or m.name in seen or not m.node_tree:
                continue
            seen.add(m.name)
            node = m.node_tree.nodes.get("Glow")
            if node is not None:
                node.outputs[0].default_value = value
                if frame is not None:
                    node.outputs[0].keyframe_insert("default_value", frame=frame)


def set_blindfold(rig, on: Optional[bool] = None, glow: Optional[float] = None, frame: Optional[float] = None) -> None:
    """The Seer's blindfold (on by default): on=True/False shows or hides the wrapped band, knot and
    tails; glow 0..1 is set_eye_glow(). Both keyable."""
    pid = rig.get("gw_pilot_id", "")
    if on is not None:
        for o in rig.children_recursive:
            if not o.name.startswith(f"PILOT_{pid}_blindfold"):
                continue
            o.hide_render = not on
            o.hide_viewport = not on
            if frame is not None:
                o.keyframe_insert("hide_render", frame=frame)
                o.keyframe_insert("hide_viewport", frame=frame)
    if glow is not None:
        set_eye_glow(rig, glow, frame=frame)


def look_eyes(rig, yaw: float = 0.0, pitch: float = 0.0, frame: Optional[float] = None) -> None:
    """+yaw: look toward the character's left. +pitch: look up. Degrees."""
    for sd in SIDES:
        pb = _pb(rig, f"eye.{sd}")
        # eye bones point forward; local +X = look down; local Z rotation turns the gaze sideways
        x_axis = pb.bone.matrix_local.to_3x3().col[0]
        sgn = 1.0 if (-x_axis).dot(Vector((1, 0, 0))) > 0 else -1.0  # +Z moves the tip toward -X
        pb.rotation_euler = (math.radians(-pitch), 0.0, math.radians(yaw * sgn))
        _key(pb, frame)


# --- expressions --------------------------------------------------------------------------------

def _expr_meshes(rig):
    out = []
    for o in bpy.data.objects:
        if o.type != "MESH" or not o.data.shape_keys:
            continue
        p = o.parent
        while p is not None and p != rig:
            p = p.parent
        if p == rig:
            out.append(o)
    return out


def list_exprs(rig) -> List[str]:
    names = set()
    for o in _expr_meshes(rig):
        names.update(k.name for k in o.data.shape_keys.key_blocks if k.name.startswith("expr_"))
    return sorted(names)


def set_expr(rig, name: str, value: float, frame: Optional[float] = None) -> int:
    """Set expr_<name> on every mesh under the rig (body, brows, lashes...). Returns how many were set."""
    key = name if name.startswith("expr_") else f"expr_{name}"
    n = 0
    for o in _expr_meshes(rig):
        kb = o.data.shape_keys.key_blocks.get(key)
        if kb is None:
            continue
        kb.value = value
        if frame is not None:
            kb.keyframe_insert("value", frame=frame)
        n += 1
    if n == 0:
        print(f"[gw_pilots] {rig.name}: no shape key {key}")
    return n


# ---------------------------------------------------------------------------------------------
# Headless self-test
# ---------------------------------------------------------------------------------------------

def _check_contract(rig) -> List[str]:
    problems = []
    names = {b.name for b in rig.data.bones}
    missing = [b for b in CONTRACT_BONES if b not in names]
    if missing:
        problems.append(f"missing bones: {missing}")
    pid = rig.get("gw_pilot_id", "?")
    if not rig.name.startswith(f"PILOT_{pid}_rig"):
        problems.append(f"rig name {rig.name}")
    exprs = list_exprs(rig)
    for e in EXPR_NAMES + EXPR_EXTRA.get(pid, ()):
        if f"expr_{e}" not in exprs:
            problems.append(f"missing expr_{e}")
    return problems


def _test(out: Path) -> None:
    out.mkdir(parents=True, exist_ok=True)
    for o in list(bpy.data.objects):
        bpy.data.objects.remove(o)
    sc = bpy.context.scene
    results = []
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    ids = [argv[argv.index("--pilot") + 1]] if "--pilot" in argv else list(PILOT_IDS)
    for k, pid in enumerate(ids):
        rig = load_pilot(pid)
        rig.location.x = -0.6 + 1.3 * k
        probs = _check_contract(rig)
        results.append((pid, probs))
        print(f"[gw_pilots test] {pid}: proxy={rig.get('gw_pilot_proxy')} bones={len(rig.data.bones)} exprs={list_exprs(rig)} problems={probs}")
    # pose test renders: rest, kneel, look-back, hands
    cam_data = bpy.data.cameras.new("cam")
    cam = bpy.data.objects.new("cam", cam_data)
    sc.collection.objects.link(cam)
    sc.camera = cam
    sun = bpy.data.objects.new("sun", bpy.data.lights.new("sun", "SUN"))
    sun.data.energy = 3.0
    sun.rotation_euler = (math.radians(50), 0, math.radians(30))
    sc.collection.objects.link(sun)
    sc.render.engine = "BLENDER_WORKBENCH"
    sc.display.shading.light = "STUDIO"
    sc.display.shading.color_type = "MATERIAL"
    sc.render.resolution_x, sc.render.resolution_y = 960, 720
    rigs = [o for o in sc.objects if o.type == "ARMATURE"]
    bpy.ops.mesh.primitive_plane_add(size=8.0, location=(0, 0, 0))

    def shot(name, loc, look_at, lens=35):
        cam.location = loc
        d = Vector(look_at) - Vector(loc)
        cam.rotation_euler = d.to_track_quat("-Z", "Y").to_euler()
        cam_data.lens = lens
        sc.render.filepath = str(out / f"{name}.png")
        bpy.ops.render.render(write_still=True)

    shot("rest_front", (0.05, -4.2, 1.1), (0.05, 0, 0.95))
    shot("rest_side", (4.2, -0.2, 1.1), (0.05, 0, 0.95))
    for r in rigs:
        kneel_pose(r, hand="knee")
    shot("kneel_34", (2.6, -2.8, 1.0), (0.05, 0, 0.5))
    shot("kneel_side", (3.6, 0.0, 0.6), (0.05, 0, 0.5))
    for r in rigs:
        reset_pose(r)
        kneel_pose(r, hand="ground")
    shot("kneel_ground_34", (2.6, -2.8, 1.0), (0.05, 0, 0.5))
    for r in rigs:
        reset_pose(r)
        look_over_left_shoulder(r)
        set_expr(r, "jaw_open", 1.0)
    shot("look_back", (0.05, -4.2, 1.4), (0.05, 0, 1.2))
    for r in rigs:
        reset_pose(r)
        set_bone_rot(r, "upper_arm.R", 70, 0, 0)
        set_bone_rot(r, "upper_arm.L", 70, 0, 0)
        set_bone_rot(r, "forearm.R", 20, 0, 0)
        set_bone_rot(r, "forearm.L", 20, 0, 0)
        spread_hand(r, "R")
        curl_hand(r, "L")
    shot("hands", (0.05, -3.3, 1.45), (0.05, 0, 1.2), lens=50)
    for r in rigs:
        reset_pose(r)
        float_supine(r, water_z=0.25)
    shot("float", (0.05, -1.5, 3.2), (0.05, 0.9, 0.2), lens=35)
    ok = all(not p for _, p in results)
    print("[gw_pilots test] RESULT", "OK" if ok else "PROBLEMS", results)


if __name__ == "__main__":
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    if "--test" in argv:
        out = Path(argv[argv.index("--out") + 1]) if "--out" in argv else Path("/home/james/gwrev-render/pilots/api_test")
        _test(out)
