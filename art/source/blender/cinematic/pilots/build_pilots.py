"""Build the opening cinematic's human pilots: pilots/pilot_vanguard.blend and pilots/pilot_abyssal.blend.

    blender -b --factory-startup --python build_pilots.py -- --pilot vanguard|abyssal|all [--no-save]

Deterministic: every run rebuilds from the CC0 Blender Studio "Human Base Meshes" bundle
(gw-cine-assets/human_base_meshes, realistic male body, multires level 2) by script only:
  1. joint landmarks from the base mesh's sculpt face sets (one face set per phalanx, limb, etc.)
  2. uniform scale to the pilot's height, then sculpt-style displacement fields for likeness
  3. a 55-bone rig to the gw_pilots contract, arms re-posed to the contract's 40-degree A-pose
  4. per-character body warps (the Abyssal's mass), weights, face shape keys (expr_*)
  5. eyes (sclera/iris shader + cornea), mouth, hair (curves) / brows / lashes, skin, suit
The contract and posing helpers live in gw_pilots.py (README_pilots.md).
"""

from __future__ import annotations

import math
import sys
from pathlib import Path
from typing import Callable, Dict, List, Optional, Sequence, Tuple

import bmesh
import bpy
import numpy as np
from mathutils import Matrix, Quaternion, Vector
from mathutils.kdtree import KDTree

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[4]
ASSETS = REPO.parent / "gw-cine-assets"
BUNDLE = ASSETS / "human_base_meshes" / "human-base-meshes-bundle-v1.4.1" / "human_base_meshes_bundle.blend"
sys.path.insert(0, str(HERE))
import gw_pilots as GP  # noqa: E402

BASE_H = 1.684          # height of the base mesh
A_POSE = 40.0           # contract: arms this many degrees below horizontal at rest
FAST = "--fast" in sys.argv   # quick look-dev builds: fewer hair strands, shorter sims

# face-set ids in GEO-body_male_realistic (from the bundle's sculpt face sets)
FS = dict(torso=1, eyes=(2, 3), ears=(4, 5), lips=7, chin=8, palm_L=9, palm_R=10, forearm_R=11, forearm_L=12,
          foot_R=13, foot_L=14, shin_L=15, shin_R=16, head=17, pelvis=18, belly=19, upper_arm_R=20, upper_arm_L=21,
          under_chin=22, thigh_R=23, thigh_L=24, toes_L=25, toes_R=26)
FINGER_FS_L = dict(pinky=(64, 65, 66, 67), ring=(68, 69, 70, 71), middle=(72, 73, 74, 75), index=(76, 77, 78, 79), thumb=(80, 81, 82, 83))
FINGER_FS_R = dict(thumb=(84, 85, 86, 87), index=(88, 89, 90, 91), middle=(92, 93, 94, 95), ring=(96, 97, 98, 99), pinky=(100, 101, 102, 103))
SKIN_SETS = {2, 3, 4, 5, 7, 8, 9, 10, 17, 22} | set(range(64, 104))


def log(*a):
    print("[build_pilots]", *a, flush=True)


# ---------------------------------------------------------------------------------------------
# Small numpy helpers
# ---------------------------------------------------------------------------------------------

def get_co(me) -> np.ndarray:
    a = np.empty(len(me.vertices) * 3, dtype=np.float64)
    me.vertices.foreach_get("co", a)
    return a.reshape(-1, 3)


def set_co(me, co: np.ndarray) -> None:
    me.vertices.foreach_set("co", co.astype(np.float64).ravel())
    me.update()


def smooth01(x):
    x = np.clip(x, 0.0, 1.0)
    return x * x * (3 - 2 * x)


def gauss(co, c, r):
    """Isotropic gaussian falloff; r may be a 3-vector for an ellipsoid."""
    d = (co - np.asarray(c)) / np.asarray(r)
    return np.exp(-(d * d).sum(-1))


def seg_closest(co, a, b):
    a = np.asarray(a, float)
    b = np.asarray(b, float)
    ab = b - a
    t = np.clip(((co - a) @ ab) / max(ab @ ab, 1e-12), 0.0, 1.0)
    return a + t[:, None] * ab, t


def mirror_blobs(blobs):
    out = []
    for c, r, d, amp in blobs:
        out.append((c, r, d, amp))
        if abs(c[0]) > 1e-6:
            out.append(((-c[0], c[1], c[2]), r, (-d[0], d[1], d[2]), amp))
    return out


def apply_blobs(co, blobs):
    """blobs: [(centre, radius(3), direction(3), amplitude m)] summed gaussian displacements."""
    off = np.zeros_like(co)
    for c, r, d, amp in blobs:
        off += gauss(co, c, r)[:, None] * (np.asarray(d, float) * amp)
    return co + off


# ---------------------------------------------------------------------------------------------
# Base mesh + landmarks
# ---------------------------------------------------------------------------------------------

def clear_scene():
    for o in list(bpy.data.objects):
        bpy.data.objects.remove(o)
    for c in list(bpy.data.collections):
        bpy.data.collections.remove(c)
    for blocks in (bpy.data.meshes, bpy.data.materials, bpy.data.armatures, bpy.data.curves, bpy.data.hair_curves,
                   bpy.data.images, bpy.data.node_groups, bpy.data.cameras, bpy.data.lights):
        for b in list(blocks):
            blocks.remove(b)


def load_base(level: int = 2, name: str = "GEO-body_male_realistic"):
    """Returns (L0 mesh data copy, Lx evaluated mesh). The male and female realistic bodies share
    their base cage (and face sets); at level 2 the female's vertices are numbered differently, so
    map them with female_order() before treating vertex i as the same point on both."""
    with bpy.data.libraries.load(str(BUNDLE), link=False) as (src, dst):
        dst.objects = [name]
    src_obj = dst.objects[0]
    bpy.context.scene.collection.objects.link(src_obj)
    src_obj.parent = None
    src_obj.matrix_world = Matrix.Identity(4)
    mr = src_obj.modifiers[0]
    l0 = src_obj.data.copy()
    mr.levels = level
    bpy.context.view_layer.update()
    dg = bpy.context.evaluated_depsgraph_get()
    hi = bpy.data.meshes.new_from_object(src_obj.evaluated_get(dg))
    bpy.data.objects.remove(src_obj)
    return l0, hi


def face_set_vertex_labels(me) -> np.ndarray:
    """Per-vertex face set (the max-count set among its faces); from the hi mesh or mapped from L0."""
    attr = me.attributes.get(".sculpt_face_set")
    nv = len(me.vertices)
    lab = np.zeros(nv, dtype=np.int32)
    if attr is None:
        return lab
    fs = np.empty(len(me.polygons), dtype=np.int32)
    attr.data.foreach_get("value", fs)
    loops_v = np.empty(len(me.loops), dtype=np.int64)
    me.loops.foreach_get("vertex_index", loops_v)
    ls = np.empty(len(me.polygons), dtype=np.int64)
    me.polygons.foreach_get("loop_start", ls)
    lt = np.empty(len(me.polygons), dtype=np.int64)
    me.polygons.foreach_get("loop_total", lt)
    poly_of_loop = np.repeat(np.arange(len(me.polygons)), lt)
    lab[loops_v] = fs[poly_of_loop]   # last writer wins: fine for interior; boundaries are arbitrary
    return lab


def boundary_centroids(me) -> Dict[Tuple[int, int], np.ndarray]:
    attr = me.attributes[".sculpt_face_set"]
    fs = np.empty(len(me.polygons), dtype=np.int32)
    attr.data.foreach_get("value", fs)
    vsets: Dict[int, set] = {}
    for poly, f in zip(me.polygons, fs):
        for v in poly.vertices:
            vsets.setdefault(v, set()).add(int(f))
    co = get_co(me)
    pairs: Dict[Tuple[int, int], list] = {}
    for v, s in vsets.items():
        if len(s) >= 2:
            s = sorted(s)
            for i in range(len(s)):
                for j in range(i + 1, len(s)):
                    pairs.setdefault((s[i], s[j]), []).append(v)
    return {k: co[v].mean(0) for k, v in pairs.items() if len(v) >= 3}


def landmarks(l0) -> Dict[str, Vector]:
    """Joint positions on the base mesh (base units, 1.684 m tall)."""
    B = boundary_centroids(l0)

    def bc(a, b):
        return Vector(B[(min(a, b), max(a, b))])

    L: Dict[str, Vector] = {}
    for sd, sgn, F, palm, fa, ua, th, sh, ft, toes in (
            ("L", 1, FINGER_FS_L, 9, 12, 21, 24, 15, 14, 25),
            ("R", -1, FINGER_FS_R, 10, 11, 20, 23, 16, 13, 26)):
        torso_arm = bc(1, ua)
        L[f"shoulder_joint.{sd}"] = Vector((torso_arm.x + 0.012 * sgn, 0.0, torso_arm.z + 0.03))
        L[f"elbow.{sd}"] = bc(fa, ua)
        wrist = bc(palm, fa)
        L[f"wrist.{sd}"] = wrist
        for f in ("index", "middle", "ring", "pinky"):
            a, b_, c, cap = F[f]
            web = bc(palm, a)
            L[f"{f}.mcp.{sd}"] = web + (wrist - web).normalized() * 0.013
            L[f"{f}.pip.{sd}"] = bc(a, b_)
            L[f"{f}.dip.{sd}"] = bc(b_, c)
            t = bc(c, cap)
            L[f"{f}.tip.{sd}"] = t + (t - L[f"{f}.dip.{sd}"]).normalized() * 0.005
        a, b_, c, cap = F["thumb"]
        base = bc(palm, a)
        L[f"thumb.cmc.{sd}"] = wrist.lerp(base, 0.4)
        L[f"thumb.mcp.{sd}"] = bc(a, b_)
        L[f"thumb.ip.{sd}"] = bc(b_, c)
        t = bc(c, cap)
        L[f"thumb.tip.{sd}"] = t + (t - L[f"thumb.ip.{sd}"]).normalized() * 0.006
        groin = bc(18, th)
        L[f"hip.{sd}"] = Vector((groin.x - 0.004 * sgn, -0.004, 0.85))
        knee = bc(sh, th)
        L[f"knee.{sd}"] = Vector((knee.x, knee.y - 0.008, knee.z))
        ank = bc(ft, sh)
        L[f"ankle.{sd}"] = Vector((ank.x, ank.y - 0.018, ank.z + 0.012))
        ball = bc(ft, toes)
        L[f"ball.{sd}"] = Vector((ball.x, ball.y, ball.z + 0.008))
        L[f"toe_tip.{sd}"] = Vector((ball.x + 0.012 * sgn, ball.y - 0.07, 0.016))
        L[f"eye.{sd}"] = Vector((0.0329 * sgn, -0.1218, 1.5737))
    L["neck_base"] = Vector((0.0, -0.01, 1.395))
    L["skull_base"] = Vector((0.0, -0.022, 1.515))
    L["head_top"] = Vector((0.0, -0.022, 1.70))
    L["tmj"] = Vector((0.0, -0.045, 1.537))
    L["chin"] = Vector((0.0, -0.135, 1.474))
    L["pelvis"] = Vector((0.0, -0.005, 0.885))
    L["waist"] = Vector((0.0, -0.002, 0.975))
    L["ribs"] = Vector((0.0, 0.004, 1.115))
    L["chest_top"] = Vector((0.0, -0.004, 1.385))
    return L


def skeleton_from_landmarks(L: Dict[str, Vector], s: float) -> Dict[str, dict]:
    """Contract skeleton (gw_pilots format) from landmarks scaled by s."""
    P = {k: v * s for k, v in L.items()}
    fwd, back, up, down = (0, -1, 0), (0, 1, 0), (0, 0, 1), (0, 0, -1)
    bones: Dict[str, dict] = {}

    def add(name, head, tail, parent, z, r):
        bones[name] = dict(head=Vector(head), tail=Vector(tail), parent=parent, z=Vector(z), r=r * s)

    add("root", (0, 0, 0), (0, 0.30 * s, 0), None, up, 0.1)
    add("hips", P["pelvis"], P["waist"], "root", fwd, 0.13)
    add("spine", P["waist"], P["ribs"], "hips", fwd, 0.13)
    add("chest", P["ribs"], P["chest_top"], "spine", fwd, 0.14)
    add("neck", P["neck_base"], P["skull_base"], "chest", fwd, 0.055)
    add("head", P["skull_base"], P["head_top"], "neck", fwd, 0.085)
    add("jaw", P["tmj"], P["chin"], "head", (0, 0.3, -1), 0.03)
    for sd, sgn in (("L", 1), ("R", -1)):
        e = P[f"eye.{sd}"]
        add(f"eye.{sd}", e, e + Vector((0, -0.02 * s, 0)), "head", down, 0.012)
        sj = P[f"shoulder_joint.{sd}"]
        add(f"shoulder.{sd}", Vector((0.02 * sgn * s, -0.035 * s, 1.385 * s)), sj, "chest", fwd, 0.05)
        add(f"upper_arm.{sd}", sj, P[f"elbow.{sd}"], f"shoulder.{sd}", fwd, 0.045)
        add(f"forearm.{sd}", P[f"elbow.{sd}"], P[f"wrist.{sd}"], f"upper_arm.{sd}", fwd, 0.035)
        wrist = P[f"wrist.{sd}"]
        d = (P[f"middle.mcp.{sd}"] - wrist).normalized()
        across = (P[f"index.mcp.{sd}"] - P[f"pinky.mcp.{sd}"]).normalized()   # toward the thumb side
        n = d.cross(across).normalized()
        # palm normal must point to the palm: at rest the palms face the body (-x on the left hand)
        if n.x * sgn > 0:
            n = -n
        add(f"hand.{sd}", wrist, P[f"middle.mcp.{sd}"], f"forearm.{sd}", tuple(n), 0.03)
        for f in ("index", "middle", "ring", "pinky"):
            j = [P[f"{f}.mcp.{sd}"], P[f"{f}.pip.{sd}"], P[f"{f}.dip.{sd}"], P[f"{f}.tip.{sd}"]]
            prev = f"hand.{sd}"
            for i in range(3):
                add(f"{f}.0{i + 1}.{sd}", j[i], j[i + 1], prev, tuple(n), 0.0085 * (1 - 0.1 * i))
                prev = f"{f}.0{i + 1}.{sd}"
        j = [P[f"thumb.cmc.{sd}"], P[f"thumb.mcp.{sd}"], P[f"thumb.ip.{sd}"], P[f"thumb.tip.{sd}"]]
        tz = (n * 0.7 - across * 0.7).normalized()
        prev = f"hand.{sd}"
        for i in range(3):
            add(f"thumb.0{i + 1}.{sd}", j[i], j[i + 1], prev, tuple(tz), 0.011 * (1 - 0.1 * i))
            prev = f"thumb.0{i + 1}.{sd}"
        add(f"thigh.{sd}", P[f"hip.{sd}"], P[f"knee.{sd}"], "hips", fwd, 0.075)
        add(f"shin.{sd}", P[f"knee.{sd}"], P[f"ankle.{sd}"], f"thigh.{sd}", back, 0.05)
        add(f"foot.{sd}", P[f"ankle.{sd}"], P[f"ball.{sd}"], f"shin.{sd}", up, 0.04)
        add(f"toe.{sd}", P[f"ball.{sd}"], P[f"toe_tip.{sd}"], f"foot.{sd}", up, 0.025)
    return bones


# ---------------------------------------------------------------------------------------------
# Skinning
# ---------------------------------------------------------------------------------------------

def edges_of(me) -> np.ndarray:
    ev = np.empty(len(me.edges) * 2, dtype=np.int64)
    me.edges.foreach_get("vertices", ev)
    return ev.reshape(-1, 2)


def label_bones(sd_labels: np.ndarray) -> Dict[int, List[str]]:
    """Face set -> bones a vertex of that set may be bound to (nearest of them wins before smoothing)."""
    m: Dict[int, List[str]] = {
        1: ["hips", "spine", "chest", "neck", "shoulder.L", "shoulder.R"],
        19: ["hips", "spine"], 18: ["hips"],
        21: ["upper_arm.L"], 20: ["upper_arm.R"], 12: ["forearm.L"], 11: ["forearm.R"],
        9: ["hand.L", "thumb.01.L"], 10: ["hand.R", "thumb.01.R"],
        24: ["thigh.L"], 23: ["thigh.R"], 15: ["shin.L"], 16: ["shin.R"], 14: ["foot.L"], 13: ["foot.R"],
        25: ["toe.L"], 26: ["toe.R"],
        17: ["head", "neck"], 2: ["head"], 3: ["head"], 4: ["head"], 5: ["head"], 7: ["head"], 8: ["head"], 22: ["head"],
    }
    for sd, F in (("L", FINGER_FS_L), ("R", FINGER_FS_R)):
        for f, (a, b, c, cap) in F.items():
            m[a], m[b], m[c], m[cap] = [f"{f}.01.{sd}"], [f"{f}.02.{sd}"], [f"{f}.03.{sd}"], [f"{f}.03.{sd}"]
    for lab in np.unique(sd_labels):
        lab = int(lab)
        if lab not in m and 27 <= lab <= 63:
            m[lab] = ["toe.R"] if lab <= 45 else ["toe.L"]   # toe segment sets (R: 27-45, L: 46-63)
    return m


def head_masks(co_base: np.ndarray, labels: np.ndarray) -> Tuple[np.ndarray, np.ndarray]:
    """(head-vs-neck split, jaw mask) for head-region vertices, in BASE units (1.684 m body)."""
    x, y, z = co_base[:, 0], co_base[:, 1], co_base[:, 2]
    # the line where the head stops and the neck starts: under the chin, the jaw angle, the nape
    zl = np.interp(y, [-0.16, -0.11, -0.06, -0.02, 0.03, 0.09], [1.462, 1.462, 1.478, 1.492, 1.498, 1.505])
    head = smooth01((z - zl) / 0.024 + 0.5)
    # the jaw: below the line from the mouth corner to the TMJ, in front of the ear, above the neck line
    zj = np.interp(y, [-0.20, -0.13, -0.09, -0.06, -0.03], [1.5115, 1.5115, 1.52, 1.53, 1.545])
    below = smooth01((zj - z) / 0.012 + 0.5)
    # face sets 7 and 8 are the upper and lower lip (with their halves of the mouth bag): split on them
    below = np.where(labels == 8, 1.0, np.where(labels == 7, 0.0, below))
    front = smooth01((-y - 0.035) / 0.03)
    neck_fade = smooth01((z - zl) / 0.018 + 0.6)
    jaw = below * front * neck_fade
    jaw[np.abs(x) > 0.085] = 0.0
    return head, jaw


def compute_weights(co: np.ndarray, edges: np.ndarray, rig, radii: Dict[str, float], labels: np.ndarray,
                    s: float, iters: int = 90) -> Tuple[List[str], np.ndarray]:
    """Face-set-driven skin weights: each vertex starts on the nearest bone its face set allows,
    then diffuses along the surface (slow on the hands so the fingers stay crisp). The head is split
    from the neck along the jaw line, and the jaw takes the lower lip, chin and jaw from a mask."""
    names = [b.name for b in rig.data.bones if b.use_deform and b.name not in ("root", "eye.L", "eye.R")]
    col = {n: j for j, n in enumerate(names)}
    heads = np.array([list(rig.data.bones[n].head_local) for n in names])
    tails = np.array([list(rig.data.bones[n].tail_local) for n in names])
    rad = np.array([radii.get(n, 0.05) for n in names])
    nv = len(co)
    nd = np.empty((nv, len(names)))
    for j in range(len(names)):
        c, _t = seg_closest(co, heads[j], tails[j])
        nd[:, j] = np.linalg.norm(co - c, axis=1) / rad[j]
    lb = label_bones(labels)
    allowed = np.zeros((nv, len(names)), dtype=bool)
    for lab, bl in lb.items():
        sel = labels == lab
        for bn in bl:
            allowed[sel, col[bn]] = True
    none = ~allowed.any(1)
    allowed[none] = True
    ndm = np.where(allowed, nd, np.inf)
    w = np.zeros((nv, len(names)))
    w[np.arange(nv), ndm.argmin(1)] = 1.0
    # head/neck split in the head face set
    co_b = co / s
    head_split, jaw = head_masks(co_b, labels)
    hreg = np.isin(labels, [17, 2, 3, 4, 5, 7, 8, 22])
    jn, jh, jj = col["neck"], col["head"], col["jaw"]
    w[hreg] = 0.0
    w[hreg, jh] = head_split[hreg]
    w[hreg, jn] = 1.0 - head_split[hreg]
    # surface diffusion (np.bincount per column is fast)
    hand_like = np.isin(labels, [9, 10] + list(range(64, 104)))
    face_like = hreg & (co_b[:, 2] > 1.45)
    alpha = np.where(hand_like, 0.1, np.where(face_like, 0.15, 0.5))[:, None]
    e0, e1 = edges[:, 0], edges[:, 1]
    deg = (np.bincount(e0, minlength=nv) + np.bincount(e1, minlength=nv)).astype(float) + 1e-9
    active = np.nonzero(w.any(0))[0]
    for _ in range(iters):
        acc = np.zeros((nv, len(active)))
        for k, j in enumerate(active):
            acc[:, k] = np.bincount(e0, weights=w[e1, j], minlength=nv) + np.bincount(e1, weights=w[e0, j], minlength=nv)
        w[:, active] = (1 - alpha) * w[:, active] + alpha * acc / deg[:, None]
    # jaw override (after diffusion so the lip split stays sharp)
    jm = np.where(hreg | (labels == 1), jaw, 0.0)
    w *= (1.0 - jm)[:, None]
    w[:, jj] += jm
    w[w < 0.01] = 0.0
    w /= w.sum(1, keepdims=True) + 1e-12
    return names, w


def write_weights(obj, names: List[str], w: np.ndarray, rig) -> None:
    for vg in list(obj.vertex_groups):
        obj.vertex_groups.remove(vg)
    for j, n in enumerate(names):
        idx = np.nonzero(w[:, j] > 0.0)[0]
        if not len(idx):
            continue
        vg = obj.vertex_groups.new(name=n)
        vals = w[idx, j]
        # batch by quantised weight to cut API calls
        q = np.round(vals * 200).astype(int)
        for qv in np.unique(q):
            sel = idx[q == qv]
            vg.add(sel.tolist(), float(qv) / 200.0, "REPLACE")
    mod = obj.modifiers.get("Armature") or obj.modifiers.new("Armature", "ARMATURE")
    mod.object = rig
    mod.use_deform_preserve_volume = True
    i = obj.modifiers.find("Armature")
    if i > 0:
        obj.modifiers.move(i, 0)


def add_dq_blend(obj, rig, radius_in=0.12, radius_out=0.25, s=1.0):
    """Two armature passes mixed per vertex: plain linear skinning around the shoulder joints
    (dual quaternions balloon there when the arms go overhead) and volume-preserving dual
    quaternions everywhere else (knees, elbows, hips keep their mass)."""
    co = get_co(obj.data)
    d = np.full(len(co), 1e9)
    for sd in ("L", "R"):
        j = np.array(rig.data.bones[f"upper_arm.{sd}"].head_local)
        d = np.minimum(d, np.linalg.norm(co - j, axis=1))
    dq = smooth01((d - radius_in * s) / ((radius_out - radius_in) * s))
    vg = obj.vertex_groups.get("dq_mask") or obj.vertex_groups.new(name="dq_mask")
    q = np.round(dq * 100).astype(int)
    for qv in np.unique(q):
        idx = np.nonzero(q == qv)[0].tolist()
        vg.add(idx, float(qv) / 100.0, "REPLACE")
    a = obj.modifiers["Armature"]
    a.use_deform_preserve_volume = False
    b = obj.modifiers.get("ArmatureDQ") or obj.modifiers.new("ArmatureDQ", "ARMATURE")
    b.object = rig
    b.use_deform_preserve_volume = True
    b.use_multi_modifier = True
    b.vertex_group = "dq_mask"
    j = obj.modifiers.find("ArmatureDQ")
    if j != 1:
        obj.modifiers.move(j, 1)


def copy_weights_nearest(dst_obj, src_co: np.ndarray, names: List[str], w: np.ndarray, rig, max_bones: int = 4) -> None:
    """Give dst_obj the weights of the nearest source vertex (src_co in the same space as dst verts)."""
    kd = KDTree(len(src_co))
    for i, p in enumerate(src_co):
        kd.insert(p, i)
    kd.balance()
    dco = get_co(dst_obj.data)
    mw = np.array(dst_obj.matrix_world)
    if not np.allclose(mw, np.eye(4)):
        dco = dco @ mw[:3, :3].T + mw[:3, 3]
    out = np.zeros((len(dco), w.shape[1]))
    for i, p in enumerate(dco):
        # average a few neighbours for smoothness
        acc = np.zeros(w.shape[1])
        tot = 0.0
        for (_co, j, d) in kd.find_n(p, 4):
            k = 1.0 / (d + 1e-4)
            acc += w[j] * k
            tot += k
        out[i] = acc / tot
    write_weights(dst_obj, names, out, rig)


# ---------------------------------------------------------------------------------------------
# A-pose: rotate the arms of mesh + rig into the contract rest pose
# ---------------------------------------------------------------------------------------------

def repose_arms(rig, objs: Sequence[bpy.types.Object], target_deg: float = A_POSE) -> None:
    for sd in ("L", "R"):
        pb = rig.pose.bones[f"upper_arm.{sd}"]
        b = rig.data.bones[f"upper_arm.{sd}"]
        v = (b.tail_local - b.head_local)
        horiz = math.hypot(v.x, v.y)
        cur = math.degrees(math.atan2(-v.z, horiz))
        delta = cur - target_deg
        sgn = 1 if sd == "L" else -1
        # rotate about the world Y axis through the shoulder: positive delta raises the arm
        R = Matrix.Rotation(math.radians(-delta * sgn), 4, "Y")
        h = b.head_local
        M = Matrix.Translation(h) @ R @ Matrix.Translation(-h)
        pb.matrix = M @ b.matrix_local
        log(f"A-pose {sd}: upper arm from {cur:.1f} to {target_deg:.1f} deg below horizontal")
    bpy.context.view_layer.update()
    dg = bpy.context.evaluated_depsgraph_get()
    for o in objs:
        new = bpy.data.meshes.new_from_object(o.evaluated_get(dg))
        old = o.data
        o.data = new
        new.name = old.name
        o.modifiers.remove(o.modifiers["Armature"])
        bpy.data.meshes.remove(old)
    # apply pose as rest
    mats = {pb.name: pb.matrix.copy() for pb in rig.pose.bones}
    vl = bpy.context.view_layer
    vl.objects.active = rig
    bpy.ops.object.mode_set(mode="EDIT")
    for eb in rig.data.edit_bones:
        eb.matrix = mats[eb.name]
    bpy.ops.object.mode_set(mode="OBJECT")
    for pb in rig.pose.bones:
        pb.matrix_basis = Matrix.Identity(4)
        pb.rotation_mode = "XYZ"
    bpy.context.view_layer.update()


# ---------------------------------------------------------------------------------------------
# Main build (filled in per character below)
# ---------------------------------------------------------------------------------------------

CHAR: Dict[str, dict] = {
    "vanguard": dict(height=1.80),
    "abyssal": dict(height=1.75),
    "bell": dict(height=1.68, suit=False),
    "seer": dict(height=1.70),
}
FEMALE = ("bell", "seer")
FEMALE_H = 1.641
FEMALE_EYE = (0.0329, -0.1219, 1.5344)


def _subdiv_co(cage_me, co0, levels=2):
    """Positions of `cage_me` (with its vertices set to co0) after `levels` of plain subdivision."""
    me = cage_me.copy()
    me.vertices.foreach_set("co", np.asarray(co0, float).ravel())
    ob = bpy.data.objects.new("_gw_subdiv_tmp", me)
    bpy.context.scene.collection.objects.link(ob)
    m = ob.modifiers.new("S", "SUBSURF")
    m.levels = m.render_levels = levels
    bpy.context.view_layer.update()
    ev = ob.evaluated_get(bpy.context.evaluated_depsgraph_get())
    out = get_co(ev.to_mesh())
    ev.to_mesh_clear()
    bpy.data.objects.remove(ob)
    bpy.data.meshes.remove(me)
    return out


def female_order(l0_m, l0_f, levels=2) -> np.ndarray:
    """perm[i] = the female level-`levels` vertex that is male vertex i. The two base cages are
    identical (same vertices, edges and faces in the same order), but their subdivided meshes number
    about 13% of the vertices differently, so "vertex i is the same point on both" only holds after
    this reordering. (Before round 3 it was assumed without it: every base-space field, mask and
    expression key landed a few mm off on those vertices, which left rows of pits along the jaw and
    neck.) Subdividing both cages from the SAME positions gives identical points in each numbering;
    they are matched exactly. Subdivision numbers vertices as the multires evaluation does."""
    co0 = get_co(l0_m)
    A = _subdiv_co(l0_m, co0, levels)
    B = _subdiv_co(l0_f, co0, levels)
    kd = KDTree(len(B))
    for i, p in enumerate(B):
        kd.insert(p, i)
    kd.balance()
    perm = np.empty(len(A), dtype=np.int64)
    worst = 0.0
    for i, p in enumerate(A):
        _c, j, d = kd.find(p)
        perm[i] = j
        worst = max(worst, d)
    if worst > 1e-5 or len(np.unique(perm)) != len(perm):
        raise RuntimeError(f"female_order: no exact vertex correspondence (worst {worst:.2e} m)")
    log(f"female vertex order: {float((perm != np.arange(len(perm))).mean()):.1%} renumbered; matched exactly")
    return perm


def transfer_landmarks(L, l0_src, l0_dst, k=8):
    """Move landmark points from the male base onto the female base (same topology): each point
    takes the inverse-distance mean displacement of its k nearest source vertices."""
    a = get_co(l0_src)
    b = get_co(l0_dst)
    kd = KDTree(len(a))
    for i, p in enumerate(a):
        kd.insert(p, i)
    kd.balance()
    out = {}
    for key, v in L.items():
        acc = Vector()
        tot = 0.0
        for (_c, i, d) in kd.find_n(v, k):
            w_ = 1.0 / (d + 1e-3)
            acc += Vector(b[i] - a[i]) * w_
            tot += w_
        out[key] = v + acc / tot
    return out


def face_labels_of(me) -> np.ndarray:
    fs = np.empty(len(me.polygons), dtype=np.int32)
    me.attributes[".sculpt_face_set"].data.foreach_get("value", fs)
    return fs


def hairline_mask(cb: np.ndarray, labels: np.ndarray, recede: float = 0.0, nape: float = 0.0) -> np.ndarray:
    """Scalp (hair-bearing) mask on the base head, 0..1. nape < 0 lowers the hairline behind the ears."""
    x, y, z = cb[:, 0], cb[:, 1], cb[:, 2]
    zt_side = np.interp(y, [-0.14, -0.11, -0.085, -0.06, -0.035, 0.0, 0.03, 0.06, 0.10],
                        [1.650, 1.646, 1.628, 1.590, 1.585, 1.560, 1.530, 1.508, 1.500])
    zt_mid = np.interp(y, [-0.14, -0.11, -0.08, 0.0], [1.648, 1.646, 1.640, 1.560])
    k = smooth01((np.abs(x) - 0.035) / 0.03)
    zt = zt_mid * (1 - k) + zt_side * k + recede + nape * smooth01((y + 0.01) / 0.04)
    zt += 0.004 * np.sin(x * 140.0) + 0.0025 * np.sin(x * 330.0 + 1.0)   # an irregular hairline
    m = smooth01((z - zt) / 0.006 + 0.5)
    m *= np.isin(labels, (17,)).astype(float)
    return m


def eye_aperture(cb, labels, L, kx, kz=None):
    """Open the eyes wider (the lid opening scaled by kx in x and kz in z about each eye centre),
    fading out by the brow and cheek: larger, clearer eyes without moving the eyeballs. kx > kz
    lengthens the opening into an almond. Returns a displacement in base units."""
    import pilot_parts as PP
    kz = kx if kz is None else kz
    d = np.zeros_like(cb)
    for sd in ("L", "R"):
        c = np.array(L[f"eye.{sd}"])
        q = cb - c
        r = np.linalg.norm(q[:, [0, 2]], axis=1)
        w = smooth01((0.024 - r) / 0.012) * smooth01((-q[:, 1] + 0.004) / 0.008) * np.isin(labels, PP.HEAD_SETS)
        d[:, 0] += q[:, 0] * (kx - 1) * w
        d[:, 2] += q[:, 2] * (kz - 1) * w
    return d


def female_face_warp(pid, cb):
    """Round 3 (James: "the girls are too similar"): whole-face proportions on top of the blob
    fields, as a displacement in base units, so the two women differ with the hair hidden.
      seer: a V-taper of the lower face from the cheekbones to a narrow chin (lean, angular);
      bell: the cheeks a touch wider (a soft, rounded oval)."""
    x, y, z = cb[:, 0], cb[:, 1], cb[:, 2]
    head = smooth01((z - 1.43) / 0.04)                 # nothing below the jaw/neck junction
    front = smooth01((-y - 0.02) / 0.06)               # the face and jaw, not the back of the skull
    d = np.zeros_like(cb)
    if pid == "seer":
        wl = smooth01((1.565 - z) / 0.08)              # 0 at the cheekbones, 1 at the jaw and chin
        d[:, 0] = -0.095 * x * wl * head * front
    elif pid == "bell":
        wc = np.exp(-((z - 1.522) / 0.032) ** 2)
        d[:, 0] = 0.045 * x * wc * head * front
    return d


def build(pid: str, save_dir: Optional[Path] = None) -> bpy.types.Object:
    import pilot_parts as PP
    clear_scene()
    spec = CHAR[pid]
    s = spec["height"] / BASE_H
    rng = np.random.default_rng(7 if pid == "vanguard" else 11)
    l0, hi = load_base(2)
    L = landmarks(l0)
    L_base = dict(L)          # unwarped landmarks: the region masks (lids, jaw, keys) live in base space
    labels = face_set_vertex_labels(hi)
    flabels = face_labels_of(hi)
    cb = get_co(hi)                                   # base coordinates (masks are defined here)
    geom = cb
    if pid in FEMALE:
        # female geometry; masks stay in the male base's coordinates. Round 3: the female shape is
        # put on the MALE level-2 mesh in the male numbering (female_order), so cb, labels, face sets,
        # UVs and every mask agree vertex for vertex.
        s = spec["height"] / FEMALE_H
        l0f, hif = load_base(2, "GEO-body_female_realistic")
        L = transfer_landmarks(L, l0, l0f)
        for sd, sg in (("L", 1), ("R", -1)):
            L[f"eye.{sd}"] = Vector((FEMALE_EYE[0] * sg, FEMALE_EYE[1], FEMALE_EYE[2]))
        geom = get_co(hif)[female_order(l0, l0f)]
        fname = hif.name
        bpy.data.meshes.remove(hif)
        hi.name = fname
    PP.set_attr(hi, "base_co", cb, "FLOAT_VECTOR")
    log(pid, "base verts", len(hi.vertices))
    # 1. character proportions in base space (the Abyssal is wider and deeper below the neck)
    if pid == "abyssal":
        wb = 1.0 - smooth01((cb[:, 2] - 1.40) / 0.07)
        warp = lambda p, w: p * np.stack([1 + 0.20 * w, 1 + 0.12 * w, np.ones_like(w)], -1)  # noqa: E731
        cw = warp(cb, wb)
        for k_, v in list(L.items()):
            wv = 1.0 - smooth01((v.z - 1.40) / 0.07)
            L[k_] = Vector(warp(np.array(v)[None], np.array([wv]))[0])
        hc = np.array([0.0, -0.03, 1.575])
        hs_ = np.array([1.15, 1.10, 1.0])

        def head_warp(p):
            p = np.atleast_2d(p)
            wh = smooth01((p[:, 2] - 1.42) / 0.05)
            q = p + ((p - hc) * (hs_ - 1.0)) * wh[:, None]
            # a heavy lower face: jowls and jaw widened, most at the jaw line, merging into the neck
            jw = np.exp(-((p[:, 2] - 1.485) / 0.045) ** 2) * smooth01((p[:, 1] + 0.01) / -0.05 + 1.0)
            q[:, 0] += (q[:, 0] - hc[0]) * 0.20 * jw
            q[:, 1] += (q[:, 1] - hc[1]) * 0.06 * jw
            return q

        cw = head_warp(cw)
        for k_, v in list(L.items()):
            L[k_] = Vector(head_warp(np.array(v))[0])
        cw = PP.sculpt_head(cb, labels, PP.ABYSSAL_FACE + PP.ABYSSAL_FACE_EXTRA, target=cw)
        cw = cw + PP.face_grooves(cb, PP.ABYSSAL_GROOVES) * np.isin(labels, PP.HEAD_SETS)[:, None]
        # smaller ears
        for ear in (4, 5):
            m_ = labels == ear
            c_ = cw[m_].mean(0)
            cw[m_] = c_ + (cw[m_] - c_) * 0.8
    elif pid in FEMALE:
        cw = geom + (PP.sculpt_head(cb, labels, PP.BELL_FACE if pid == "bell" else PP.SEER_FACE) - cb)
        cw = cw + female_face_warp(pid, cb)
        if pid == "bell":
            # larger, more open almond eyes (round 3): the lid opening lengthened more than raised
            cw = cw + eye_aperture(cb, labels, L_base, 1.10, 1.0)
    else:
        cw = PP.sculpt_head(cb, labels, PP.VANGUARD_FACE)
        cw = cw + PP.face_grooves(cb, PP.VANGUARD_GROOVES) * np.isin(labels, PP.HEAD_SETS)[:, None]

        def narrow(p):
            # a narrower, longer head (the portrait's lean face): x scaled in, the lower face a touch longer
            p = np.atleast_2d(np.asarray(p, float)).copy()
            wh = smooth01((p[:, 2] - 1.44) / 0.05)
            p[:, 0] *= 1.0 - 0.07 * wh
            wl = wh * smooth01((1.56 - p[:, 2]) / 0.03)
            p[:, 2] -= 0.006 * wl * smooth01((1.56 - p[:, 2]) / 0.09)
            return p

        cw = narrow(cw)
        for k_, v in list(L.items()):
            L[k_] = Vector(narrow(np.array(v))[0])
    set_co(hi, cw * s)
    col = bpy.data.collections.new(f"PILOT_{pid}")
    bpy.context.scene.collection.children.link(col)
    body = bpy.data.objects.new(f"PILOT_{pid}_body", hi)
    col.objects.link(body)
    bones = skeleton_from_landmarks(L, s)
    rig = GP.build_armature(pid, bones, col)
    rig["gw_pilot_proxy"] = False
    rig["gw_pilot_id"] = pid
    body.parent = rig
    radii = {n: b["r"] for n, b in bones.items()}
    names, w = compute_weights(get_co(hi), edges_of(hi), rig, radii, labels, s)
    write_weights(body, names, w, rig)
    repose_arms(rig, [body])
    write_weights(body, names, w, rig)
    me = body.data
    edges = edges_of(me)
    # 2. the Abyssal's mass
    if pid == "abyssal":
        abyssal_mass(me, rig, labels, cb, edges, s)
    # 3. suit
    # suit faces follow the face sets, so its edges are clean loops (wrist, neck base)
    fsuit = ~np.isin(flabels, list(SKIN_SETS))
    if not spec.get("suit", True):
        fsuit[:] = False             # Bell: bare skin under a separate gown
    lv0 = np.empty(len(me.loops), dtype=np.int64)
    me.loops.foreach_get("vertex_index", lv0)
    lt0 = np.empty(len(me.polygons), dtype=np.int64)
    me.polygons.foreach_get("loop_total", lt0)
    suit_v = np.zeros(len(me.vertices), dtype=bool)
    suit_v[lv0[np.repeat(fsuit, lt0)]] = True
    e_suit = suit_v[edges[:, 0]] != suit_v[edges[:, 1]]
    edge_verts = np.unique(np.where(suit_v[edges[e_suit, 0]], edges[e_suit, 0], edges[e_suit, 1]))
    sspec = dict(scale=s, edge_verts=edge_verts, shrink_sets=((13, 14), (25, 63)))
    if pid == "vanguard":
        plates = PP.vanguard_plates(cb, L)
        sspec.update(suit_offset=0.004, plate_h=dict(chest=0.009, abs=0.007, back=0.007, shoulder=0.013, lame=0.009,
                                                     upperarm=0.007, forearm=0.008, thigh=0.008, knee=0.011, shin=0.009,
                                                     tasset=0.008),
                     accent=("lame.L",), bevel=0.005, cuff_h=0.003)
    elif pid in FEMALE:
        plates = PP.vanguard_plates(cb, L_base)
        for k_ in [k_ for k_ in plates if k_.startswith(("tasset", "knee", "lame", "abs"))]:
            plates.pop(k_)
        sspec.update(suit_offset=0.0025, plate_h=dict(chest=0.003, back=0.003, shoulder=0.006, upperarm=0.003,
                                                      forearm=0.004, thigh=0.003, shin=0.004),
                     accent=(), bevel=0.004, cuff_h=0.002, groove_d=0.0009)
    else:
        plates = PP.abyssal_plates(cb, L)
        sspec.update(suit_offset=0.005, plate_h=dict(shoulder=0.02, chest=0.012, belly=0.01, forearm=0.01, thigh=0.01,
                                                     shin=0.01, spine=0.012),
                     bevel=0.008, cuff_h=0.004, ribs=(0.021, 0.0032), accent=())
    if suit_v.any():
        masks = PP.suit_displace(me, cb, labels, suit_v, plates, sspec)
    else:
        z0 = np.zeros(len(cb))
        masks = dict(plate=z0, accent=z0, groove=z0)
    PP.set_attr(me, "m_plate", masks["plate"])
    PP.set_attr(me, "m_accent", masks["accent"])
    PP.set_attr(me, "m_groove", masks["groove"])
    # 4. skin masks
    x, y, z = cb[:, 0], cb[:, 1], cb[:, 2]
    red = 0.8 * PP.gauss(np.c_[np.abs(x), y, z], (0.05, -0.11, 1.535), (0.025, 0.03, 0.022))
    red += 0.7 * PP.gauss(cb, (0.0, -0.162, 1.545), (0.016, 0.02, 0.016))
    red += 0.3 * np.isin(labels, (4, 5)) + 0.35 * np.isin(labels, (2, 3))
    red += 0.35 * np.isin(labels, list(range(64, 104)))
    PP.set_attr(me, "m_red", np.clip(red, 0, 1))
    lips = smooth01(1.0 - ((x / 0.027) ** 2 + ((z - 1.5115) / 0.0095) ** 2)) * smooth01((-y - 0.128) / 0.008)
    PP.set_attr(me, "m_lips", lips)
    beard = (0.0 if pid in FEMALE else 1.0) * np.isin(labels, (17, 7, 8, 22)) * smooth01((1.538 - z) / 0.012) * smooth01((-y - 0.04) / 0.03) * (1 - lips)
    beard *= smooth01((z - 1.43) / 0.02) * (1 - smooth01((np.abs(x) - 0.072) / 0.01))
    PP.set_attr(me, "m_beard", beard)
    PP.set_attr(me, "m_scalp", hairline_mask(cb, labels, recede=0.0, nape=-0.03 if pid == "vanguard" else 0.0))      # the Abyssal: a shaved-scalp shadow
    scar = np.zeros(len(cb))
    if pid == "vanguard":
        c, _t = seg_closest(cb, (0.041, -0.118, 1.567), (0.061, -0.101, 1.549))
        dd = np.linalg.norm(cb - c, axis=1)
        scar = np.exp(-(dd / 0.0011) ** 2) * np.isin(labels, (17,))
        co = get_co(me)
        co -= PP.vnormals(me) * (scar * 0.0005 * s)[:, None]
        set_co(me, co)
    PP.set_attr(me, "m_scar", scar)
    # 5. materials: 0 skin, 1 suit, 2 mouth
    if pid == "vanguard":
        skin = PP.mat_skin(f"PILOT_{pid}_skin", tone=(0.285, 0.19, 0.14), red=(0.32, 0.135, 0.10), beard=0.38, detail=1.25)
        suit = PP.mat_suit(f"PILOT_{pid}_suit")
    elif pid == "bell":
        # round 3: warm pale skin with colour in the cheeks and lips (no longer waxy)
        skin = PP.mat_skin(f"PILOT_{pid}_skin", tone=(0.40, 0.275, 0.205), red=(0.55, 0.20, 0.16), scar=False,
                           scalp_col=(0.48, 0.37, 0.20), red_amt=0.85, lip_col=(0.56, 0.20, 0.19), lip_amt=0.68,
                           sss=0.6)
        suit = PP.mat_suit(f"PILOT_{pid}_suit")     # unused (no suit faces); kept so slot indices match
    elif pid == "seer":
        # round 3: a cooler, olive tone; muted lips
        skin = PP.mat_skin(f"PILOT_{pid}_skin", tone=(0.25, 0.18, 0.105), red=(0.28, 0.15, 0.10), scar=False,
                           red_amt=0.30, lip_col=(0.30, 0.155, 0.12), lip_amt=0.45, mottle=0.34)
        suit = PP.mat_suit(f"PILOT_{pid}_suit", fabric=(0.0035, 0.0035, 0.0048), armour=(0.007, 0.0068, 0.0095),
                           accent=(0.06, 0.02, 0.11), armour_rough=0.28, metal=0.15, fabric_rough=0.78,
                           seam_emit=((0.55, 0.16, 1.0), 6.0), sheen=0.0, edge_col=(0.022, 0.02, 0.028), spec=0.15)
    else:
        skin = PP.mat_skin(f"PILOT_{pid}_skin", tone=(0.285, 0.19, 0.145), red=(0.40, 0.16, 0.12), scar=False, beard=0.26,
                           scalp_col=(0.17, 0.125, 0.10), scalp_amt=0.35, detail=1.9, mottle=0.6)
        suit = PP.mat_suit(f"PILOT_{pid}_suit", fabric=(0.014, 0.016, 0.015), armour=(0.022, 0.028, 0.026),
                           armour_rough=0.24, metal=0.25, fabric_rough=0.45)
    mouth = PP.mat_simple(f"PILOT_{pid}_mouth", (0.16, 0.035, 0.035), rough=0.35, sss=0.3)
    for m in (skin, suit, mouth):
        me.materials.append(m)
    fc = np.zeros((len(me.polygons), 3))
    me.polygons.foreach_get("center", fc.ravel())
    lv = np.empty(len(me.loops), dtype=np.int64)
    me.loops.foreach_get("vertex_index", lv)
    ls = np.empty(len(me.polygons), dtype=np.int64)
    me.polygons.foreach_get("loop_start", ls)
    fy = cb[lv[ls], 1]
    fmouth = np.isin(flabels, (7, 8)) & (fy > -0.126)
    mi = np.where(fsuit, 1, np.where(fmouth, 2, 0)).astype(np.int32)
    me.polygons.foreach_set("material_index", mi)
    me.polygons.foreach_set("use_smooth", np.ones(len(me.polygons), dtype=bool))
    # 6. eyes
    if pid == "vanguard":
        em = PP.mat_eye(f"PILOT_{pid}_eye", iris=(0.035, 0.04, 0.045), iris2=(0.10, 0.075, 0.05))
    elif pid == "bell":
        # pale gold irises (the portrait); same node layout (opening_bell.py finds Math.002/.003)
        em = PP.mat_eye(f"PILOT_{pid}_eye", iris=(0.26, 0.19, 0.08), iris2=(0.52, 0.41, 0.20))
    elif pid == "seer":
        em = PP.mat_eye(f"PILOT_{pid}_eye", iris=(0.03, 0.022, 0.018), iris2=(0.09, 0.06, 0.04),
                        glow=((0.55, 0.16, 1.0), 0.6))
    else:
        em = PP.mat_eye(f"PILOT_{pid}_eye", iris=(0.05, 0.045, 0.04), iris2=(0.11, 0.095, 0.075), sclera=(0.70, 0.64, 0.56))
    cm = PP.mat_cornea(f"PILOT_{pid}_cornea")
    for sd in ("L", "R"):
        eb = rig.data.bones[f"eye.{sd}"]
        er = 0.0119 * s * {"abyssal": 1.07}.get(pid, 1.0)
        eye, cor = PP.make_eye(f"PILOT_{pid}_eye.{sd}", eb.head_local.copy(), er, col, em, cm)
        bpy.context.view_layer.update()
        PP.bone_parent_keep(eye, rig, f"eye.{sd}")
        PP.bone_parent_keep(cor, rig, f"eye.{sd}")
    # 7. rigid gear and boots
    bvh_co = get_co(me)
    if pid == "vanguard":
        vanguard_gear(rig, body, col, cb, labels, L, s, suit, names, w)
    elif pid == "bell":
        bell_gown(rig, body, col, cb, labels, L, s, names, w)
    elif pid == "seer":
        seer_gear(rig, body, col, cb, labels, L, s, suit, names, w)
    else:
        abyssal_gear(rig, body, col, cb, labels, L, s, suit, names, w)
    # 8. hair (bone-bound to the head), brows and lashes (ribbons joined into the skin)
    groups = hair_and_brows(pid, body, col, cb, labels, s, rng)
    cb, labels = join_strips(body, rig, groups, cb, labels, names, w)
    me = body.data
    if pid == "seer":
        # the clavicles take part of the upper-arm rotation (drivers on the rotation channels, so no
        # dependency cycle), so raised arms don't crush the shoulders. rig["clavicle_follow"] scales it.
        rig["clavicle_follow"] = 0.3
        for sd in ("L", "R"):
            pb = rig.pose.bones[f"shoulder.{sd}"]
            for axis in (0, 2):
                fc = pb.driver_add("rotation_euler", axis)
                drv = fc.driver
                drv.type = "SCRIPTED"
                v = drv.variables.new()
                v.name = "a"
                v.type = "SINGLE_PROP"
                v.targets[0].id = rig
                v.targets[0].data_path = f'pose.bones["upper_arm.{sd}"].rotation_euler[{axis}]'
                k = drv.variables.new()
                k.name = "k"
                k.type = "SINGLE_PROP"
                k.targets[0].id = rig
                k.targets[0].data_path = '["clavicle_follow"]'
                drv.expression = "a * k"
    add_dq_blend(body, rig, s=s)
    # 9. expressions (the Abyssal's heavy lids are baked into his neutral first)
    if pid == "abyssal":
        d = np.zeros_like(cb)
        for sd in ("L", "R"):
            d += PP.lid_rotation(cb, labels, np.array(L_base[f"eye.{sd}"]), 0.0105, 3.0, 6.0, 1)
        set_co(me, get_co(me) + d * s)
    _hs, jaw = head_masks(cb, labels)
    bake = {"abyssal": {"brow_down": 1.0},
            "vanguard": {"brow_down": 0.85, "contemplative": 0.25},
            # round 3: open eyes and a gentle brow (brow_down stays listed at 0 so its slider keeps -1)
            "bell": {"contemplative": 0.38, "brow_down": 0.0},
            "seer": {"brow_down": 0.3, "focus": 0.2}}[pid]
    PP.build_face_keys(body, cb, labels, L_base, s, jaw, extras=GP.EXPR_EXTRA.get(pid, ()), bake=bake,
                       key_gain={"smile_cruel": 1.8, "contempt": 1.8})
    for p in me.polygons:
        p.use_smooth = True
    if save_dir is not None:
        save_pilot(pid, col, save_dir)
    return rig


def bone_rigid(obj, rig, bone):
    """Bind an object rigidly to one bone through a vertex group (keeps a single deform path)."""
    for vg in list(obj.vertex_groups):
        obj.vertex_groups.remove(vg)
    vg = obj.vertex_groups.new(name=bone)
    vg.add(list(range(len(obj.data.vertices))), 1.0, "REPLACE")
    obj.parent = rig
    mod = obj.modifiers.new("Armature", "ARMATURE")
    mod.object = rig
    i = obj.modifiers.find("Armature")
    if i > 0:
        obj.modifiers.move(i, 0)


def surface_point(bvh, p: Vector, out: float) -> Vector:
    hit = bvh.find_nearest(p)
    if hit[0] is None:
        return p
    q, n, _i, _d = hit
    return q + n * out


def vanguard_gear(rig, body, col, cb, labels, L, s, suit_mat, names, w):
    import pilot_parts as PP
    from mathutils.bvhtree import BVHTree
    bpy.context.view_layer.update()
    dg = bpy.context.evaluated_depsgraph_get()
    bvh = BVHTree.FromObject(body, dg)
    armour = PP.mat_simple("PILOT_vanguard_collar", (0.032, 0.038, 0.048), rough=0.28, metal=0.4, coat=0.6)
    hose_m = PP.mat_simple("PILOT_vanguard_hose", (0.05, 0.052, 0.055), rough=0.35, metal=0.6, coat=0.3)
    # stand-up collar: three stacked bands, low at the throat, flared at the top
    nb = Vector(L["neck_base"]) * s
    rings = []
    hs = [-0.030, -0.012, -0.008, 0.010, 0.014, 0.032, 0.036, 0.056]
    rs = [0.090, 0.084, 0.079, 0.076, 0.073, 0.072, 0.069, 0.074]
    for h, r in zip(hs, rs):
        rings.append((h * s, r * s, 0))
    collar = PP.lathe_ring("PILOT_vanguard_collar", nb + Vector((0, 0.004 * s, 0.004 * s)), (0, -0.55, 1), rings, seg=64,
                           col=col, mat=armour, front_dip=0.010 * s, squash=(1.08, 1.0))
    sol = collar.modifiers.new("Thick", "SOLIDIFY")
    sol.thickness = 0.006
    sol.offset = 1.0
    sub = collar.modifiers.new("Sub", "SUBSURF")
    sub.levels = 1
    sub.render_levels = 2
    bone_rigid(collar, rig, "chest")
    # ribbed cockpit tubing: over the left shoulder from the back of the collar to the chest plate
    def path(points, out):
        return [surface_point(bvh, Vector(p) * s, out) for p in points]

    hl = path([(0.055, 0.050, 1.445), (0.085, 0.030, 1.425), (0.110, -0.010, 1.410), (0.105, -0.060, 1.385),
               (0.085, -0.095, 1.340), (0.060, -0.112, 1.300)], 0.016 * s)
    PP.sweep_tube("PILOT_vanguard_hose.L", hl, 0.0105 * s, col, hose_m, ribs=0.16, rib_len=0.0075 * s, seg=14)
    hr = path([(-0.050, 0.055, 1.445), (-0.070, 0.075, 1.40), (-0.075, 0.090, 1.34), (-0.060, 0.095, 1.28)], 0.014 * s)
    PP.sweep_tube("PILOT_vanguard_hose.R", hr, 0.009 * s, col, hose_m, ribs=0.16, rib_len=0.0068 * s, seg=12)
    for o in col.objects:
        if o.name.startswith("PILOT_vanguard_hose"):
            bone_rigid(o, rig, "chest")
    # boots: hulls of each foot and lower shin
    boot_m = PP.mat_simple("PILOT_vanguard_boot", (0.02, 0.022, 0.026), rough=0.35, metal=0.2, coat=0.4)
    co = get_co(body.data)
    for sd, sets in (("L", (14, 25) + tuple(range(46, 64))), ("R", (13, 26) + tuple(range(27, 46)))):
        sh = 15 if sd == "L" else 16
        sel = np.isin(labels, sets) | ((labels == sh) & (cb[:, 2] < 0.19))
        boot = PP.convex_boot(f"PILOT_vanguard_boot.{sd}", co, sel, col, boot_m, inflate=0.0045 * s)
        boot.parent = rig
        copy_weights_nearest(boot, co, names, w, rig)


def _ring_support(co_xy: np.ndarray, centre: np.ndarray, angles: np.ndarray) -> np.ndarray:
    """Support function of a 2D point set around a centre: the hull radius in each direction."""
    d = co_xy - centre
    dirs = np.stack([np.cos(angles), np.sin(angles)], 1)
    return (d @ dirs.T).max(0)


def bell_gown(rig, body, col, cb, labels, L, s, names, w):
    """A simple flowing white shift: a skinned shell fitted to the body hull, A-line below the hips
    with soft folds, flat shoulder straps. Shape key `drape_float` lays the skirt out flat on the
    water for float_supine(); a disabled Cloth modifier (bodice pinned) is there for simulation."""
    import pilot_parts as PP
    from mathutils.bvhtree import BVHTree
    me_b = body.data
    co = get_co(me_b)
    trunk = np.isin(labels, [1, 18, 19, 23, 24, 15, 16])
    tco = co[trunk]
    z_top = (L["chest_top"].z - 0.075) * s
    z_hip = L["pelvis"].z * s
    z_crotch = (L["pelvis"].z - 0.09) * s
    z_hem = (L["ankle.L"].z + 0.10) * s
    na, nr = 96, 46
    ang = np.linspace(0, 2 * np.pi, na, endpoint=False)
    zs = np.linspace(z_top, z_hem, nr)
    rng = np.random.default_rng(23)
    phase = rng.random(4) * 6.28
    verts = []
    prof = []
    for k, z in enumerate(zs):
        band = tco[np.abs(tco[:, 2] - z) < 0.014 * s]
        if len(band) < 12:
            band = tco[np.argsort(np.abs(tco[:, 2] - z))[:200]]
        c = np.array([0.0, band[:, 1].mean()])
        h = _ring_support(band[:, :2], c, ang)
        # smooth the hull radius around the ring
        for _ in range(3):
            h = 0.5 * h + 0.25 * (np.roll(h, 1) + np.roll(h, -1))
        t = float(np.clip((z_hip - z) / (z_hip - z_hem), 0, 1))
        clear = (0.007 if z > z_hip else 0.012) * s + 0.17 * s * t ** 1.3
        folds = (0.004 + 0.03 * t ** 1.2) * s * (np.sin(9 * ang + phase[0] + 2.0 * t) * 0.7 + np.sin(5 * ang + phase[1] - 1.3 * t) * 0.3)
        r = h + clear + np.maximum(folds, -0.5 * clear)
        dz = -0.035 * s * np.maximum(0.0, -np.sin(ang)) ** 2 if k == 0 else 0.0   # a scooped front neckline
        for i in range(na):
            verts.append((c[0] + np.cos(ang[i]) * r[i], c[1] + np.sin(ang[i]) * r[i], z + (dz[i] if k == 0 else 0.0)))
        prof.append(t)
    faces = []
    for k in range(nr - 1):
        for i in range(na):
            a_ = k * na + i
            b_ = k * na + (i + 1) % na
            faces.append((a_, a_ + na, b_ + na, b_))       # outward normals (collisions need them)
    me = bpy.data.meshes.new("PILOT_bell_gown")
    me.from_pydata(verts, [], faces)
    gown_m = PP.mat_cloth("PILOT_bell_gown_mat")
    gown = PP.make_obj("PILOT_bell_gown", me, col, gown_m)
    gco = get_co(me)
    # shoulder straps: flat ribbons over each shoulder from the front neckline to the back
    bvh = BVHTree.FromPolygons([tuple(v) for v in co], [tuple(p.vertices) for p in me_b.polygons])
    strap_objs = []
    sj = L["shoulder_joint.L"]
    zs = sj.z
    for sg in (1, -1):
        sx = 0.55 * sj.x * sg
        pts = [Vector((sx, -0.20, z_top / s - 0.005)), Vector((sx, -0.06, zs - 0.02)), Vector((sx * 1.05, 0.0, zs + 0.02)),
               Vector((sx, 0.06, zs - 0.03)), Vector((sx, 0.20, z_top / s + 0.01))]
        path = []
        for p in pts:
            q, n, _i, _d = bvh.find_nearest(p * s)
            path.append((Vector(q) + Vector(n) * 0.005 * s, Vector(n)))
        sv, sf = [], []
        dense = []
        for j in range(len(path) - 1):
            for t in np.linspace(0, 1, 8, endpoint=False):
                dense.append((path[j][0].lerp(path[j + 1][0], t), path[j][1].lerp(path[j + 1][1], t).normalized()))
        dense.append(path[-1])
        for j, (p, n) in enumerate(dense):
            tng = (dense[min(j + 1, len(dense) - 1)][0] - dense[max(j - 1, 0)][0]).normalized()
            side = tng.cross(n).normalized()
            sv += [tuple(p + side * 0.017 * s), tuple(p - side * 0.017 * s)]
        for j in range(len(dense) - 1):
            sf.append((2 * j, 2 * j + 2, 2 * j + 3, 2 * j + 1))
        sme = bpy.data.meshes.new(f"PILOT_bell_strap.{'L' if sg > 0 else 'R'}")
        sme.from_pydata(sv, [], sf)
        so = PP.make_obj(sme.name, sme, col, gown_m)
        strap_objs.append(so)
    # weights: bodice copies the body; the skirt blends hips -> thighs by side
    for o in [gown] + strap_objs:
        copy_weights_nearest(o, co, names, w, rig)
    gw_ = {vg.name: vg for vg in gown.vertex_groups}
    for n_ in ("hips", "thigh.L", "thigh.R", "spine"):
        if n_ not in gw_:
            gw_[n_] = gown.vertex_groups.new(name=n_)
    for i, (x_, y_, z_) in enumerate(gco):
        if z_ >= z_crotch:
            continue
        t = float(np.clip((z_crotch - z_) / (z_crotch - z_hem), 0, 1))
        wl = float(smooth01(np.array([x_ / (0.16 * s) + 0.5]))[0])
        for vg in gown.vertex_groups:
            vg.remove([i])
        gw_["hips"].add([i], 1.0 - 0.55 * t, "REPLACE")
        gw_["thigh.L"].add([i], 0.55 * t * wl, "REPLACE")
        gw_["thigh.R"].add([i], 0.55 * t * (1 - wl), "REPLACE")
    # pin group for cloth: the bodice
    pin = gown.vertex_groups.new(name="pin")
    for i, (x_, y_, z_) in enumerate(gco):
        pin.add([i], float(smooth01(np.array([(z_ - z_hip - 0.05 * s) / (0.08 * s)]))[0]), "REPLACE")
    # the gown follows the trunk only: arm/shoulder/neck weights go to the chest (so the bodice edge
    # doesn't lift with the arms)
    for o in [gown] + strap_objs:
        remap_weights(o, ("upper_arm", "forearm", "hand", "shoulder", "neck", "head"), "chest")
    for o in [gown] + strap_objs:
        o.modifiers["Armature"].use_deform_preserve_volume = False    # plain LBS: invertible for the drape bake
    gown.parent = rig
    for o in strap_objs:
        o.parent = rig
    # drape_float: the gown floating on the water, simulated in the float_supine pose and baked back
    # into rest space as a shape key
    gown.shape_key_add(name="Basis", from_mix=False)
    kf = gown.shape_key_add(name="drape_float", from_mix=False)
    kf.value = 0.0
    kf.data.foreach_set("co", bell_float_drape(rig, body, gown, gco, nr, na, s).ravel())
    for o in [gown] + strap_objs:
        o.parent = rig
        sol = o.modifiers.new("Thick", "SOLIDIFY")
        sol.thickness = 0.0022 * s
        sol.offset = 0.0
        sub = o.modifiers.new("Smooth", "SUBSURF")
        sub.levels = 1
        sub.render_levels = 2
    cl = gown.modifiers.new("Cloth", "CLOTH")
    cl.settings.vertex_group_mass = "pin"
    cl.settings.mass = 0.15
    cl.settings.tension_stiffness = 12.0
    cl.settings.bending_stiffness = 0.3
    cl.show_viewport = False
    cl.show_render = False
    # modifier order: Armature, Cloth, Solidify, Subsurf
    for nm, idx in (("Armature", 0), ("Cloth", 1)):
        j = gown.modifiers.find(nm)
        if j != idx:
            gown.modifiers.move(j, idx)
    gown["gw_drape_key"] = "drape_float"


def remap_weights(obj, prefixes, target):
    tg = obj.vertex_groups.get(target) or obj.vertex_groups.new(name=target)
    move = [vg for vg in obj.vertex_groups if vg.name.startswith(prefixes) and vg.name != target]
    if not move:
        return
    mids = {vg.index for vg in move}
    for v in obj.data.vertices:
        add = sum(g.weight for g in v.groups if g.group in mids)
        if add > 0:
            cur = next((g.weight for g in v.groups if g.group == tg.index), 0.0)
            tg.add([v.index], min(1.0, cur + add), "REPLACE")
    for vg in move:
        obj.vertex_groups.remove(vg)


def _posed_mesh(obj):
    """Evaluated (posed) coordinates and polygons of obj, in the rig's space."""
    dg = bpy.context.evaluated_depsgraph_get()
    oe = obj.evaluated_get(dg)
    me = oe.to_mesh()
    co = get_co(me)
    mw = np.array(obj.matrix_world)
    co = co @ mw[:3, :3].T + mw[:3, 3]
    polys = [tuple(p.vertices) for p in me.polygons]
    oe.to_mesh_clear()
    return co, polys


FLOAT_WATER_Z = 0.0     # the float bakes are simulated in float_supine(rig, water_z=0) at its default depth


def bell_float_drape(rig, body, gown, gco, nr, na, s):
    """Simulate the skirt floating: in the float_supine pose the bodice stays pinned to the body;
    the skirt is buoyant below the surface and falls under gravity above it, collides with the
    body, and spreads into folds on the water. Returns rest-space coordinates for drape_float."""
    import pilot_sim as SIM
    GP.float_supine(rig, water_z=FLOAT_WATER_Z)
    bpy.context.view_layer.update()
    B, _ = SIM.lbs_matrices(gown, rig)
    X0 = SIM.apply_lbs(B, gco)
    bco, bpoly = _posed_mesh(body)
    bvh = SIM.bvh_from_meshes([(bco, bpoly)])
    pin = np.zeros(len(gco))
    g = gown.vertex_groups["pin"].index
    for v in gown.data.vertices:
        for e in v.groups:
            if e.group == g:
                pin[v.index] = e.weight
    rows = X0.reshape(nr, na, 3)
    bottom = (rows[:, :, 2] < rows[:, :, 2].mean(1, keepdims=True)).ravel().astype(float)
    wz = FLOAT_WATER_Z
    rng = np.random.default_rng(31)
    ph = rng.random(6) * 6.28

    def layer(X):
        x, y = X[:, 0], X[:, 1]
        bump = (np.sin(x * 23 + ph[0]) * np.sin(y * 17 + ph[1]) + 0.6 * np.sin(x * 41 + y * 29 + ph[2])
                + 0.5 * np.sin(x * 67 - y * 53 + ph[3])) / 2.1
        # the upper layer rides at the surface with soft air pockets; the under layer sits just beneath
        return wz + 0.008 * s - 0.014 * s * bottom + 0.009 * s * bump

    def accel(X, V):
        A = np.zeros_like(X)
        A[:, 2] = -4.0                                  # wet cloth on the water is mostly supported
        lz = layer(X)
        under = X[:, 2] < lz
        A[under, 2] += 4.0 + 120.0 * (lz[under] - X[under, 2]) - 6.0 * V[under, 2]
        wet = (X[:, 2] < wz + 0.012 * s) & (bottom > 0.5)
        A[wet, 0] += 0.6 * np.sign(X[wet, 0])          # the under layer drifts out from under the legs
        return A

    def damp(X):
        return np.where(X[:, 2] < wz, 0.90, 0.985)

    st, sh, bd = SIM.edges_grid(nr, na)
    cons = [(st, 1.0, 0.85), (sh, 0.5, 0.4), (bd, 0.06, 0.03)]     # stiff in compression: it buckles into folds
    steps = 80 if FAST else 260
    X = SIM.sim_cloth(X0, cons, steps, accel, pin, bvh=bvh, offset=0.004 * s, iters=6, damping_fn=damp)
    rest = SIM.inverse_lbs(B, X)
    GP.reset_pose(rig)
    bpy.context.view_layer.update()
    log("bell drape: sim done; max move", float(np.abs(X - X0).max()))
    return rest


def long_hair_strands(roots, normals, root_cb, hc, s, rng, bvh, lengths, npt, comb_fn, lift=0.08, stiff=0.55,
                      offset=0.0014, noise=0.1):
    import pilot_parts as PP
    return PP.grow_strands(roots, normals, comb_fn, lengths, npt, bvh, rng, lift=lift, stiff=stiff,
                           offset=offset * s, noise=noise)


def _polys(me):
    return [tuple(p.vertices) for p in me.polygons]


def _head_rigid(rig, bone="head"):
    """(to_world, to_rest) 4x4 numpy matrices for points riding rigidly on `bone` at the current pose."""
    import pilot_sim as SIM
    Tp = np.array(SIM.bone_tail_matrix(rig, bone))
    Tr = np.array(SIM.bone_rest_tail_matrix(rig, bone))
    to_world = Tp @ np.linalg.inv(Tr)
    return to_world, np.linalg.inv(to_world)


def _xf(M, P):
    sh = P.shape
    Q = P.reshape(-1, 3) @ M[:3, :3].T + M[:3, 3]
    return Q.reshape(sh)


def _push_out(P, bvh, off, upto=1.0):
    import pilot_sim as SIM
    S, N, _ = P.shape
    act = np.zeros((S, N), dtype=bool)
    act[:, 1:max(2, int(round(N * upto)))] = True
    SIM.collide(P, bvh, off, active=act)


def _resample_strands(P, n):
    """Resample (S, N, 3) polylines to n points evenly by arc length, then ease the old corners
    with two light Laplacian passes (roots and tips stay put)."""
    S, N, _ = P.shape
    seg = np.linalg.norm(P[:, 1:] - P[:, :-1], axis=2)
    arc = np.concatenate([np.zeros((S, 1)), np.cumsum(seg, 1)], 1)
    out = np.zeros((S, n, 3))
    for i in range(S):
        t = np.linspace(0.0, arc[i, -1], n)
        for c in range(3):
            out[i, :, c] = np.interp(t, arc[i], P[i, :, c])
    for _ in range(2):
        out[:, 1:-1] += 0.25 * (0.5 * (out[:, :-2] + out[:, 2:]) - out[:, 1:-1])
    return out


def _wave_strands(P, centre, phase, wavelength, amp, start, ramp):
    """Soft lock waves on hanging strands (S, N, 3): an S-curve across the hair sheet plus a little
    in/out of it, growing in from `start` metres along each strand over `ramp` metres. `phase` and
    `wavelength` are per strand (neighbours share them, so a lock waves as one); amp may be per strand."""
    S, N, _ = P.shape
    seg = np.linalg.norm(P[:, 1:] - P[:, :-1], axis=2)
    arc = np.concatenate([np.zeros((S, 1)), np.cumsum(seg, 1)], 1)
    t = np.gradient(P, axis=1)
    t /= np.maximum(np.linalg.norm(t, axis=2, keepdims=True), 1e-9)
    out = P[..., :2] - np.asarray(centre)[None, None, :2]
    out = np.concatenate([out, np.zeros((S, N, 1))], 2)
    out /= np.maximum(np.linalg.norm(out, axis=2, keepdims=True), 1e-9)
    b = np.cross(t, out)
    b /= np.maximum(np.linalg.norm(b, axis=2, keepdims=True), 1e-9)
    ph = 2 * np.pi * arc / np.asarray(wavelength).reshape(-1, 1) + np.asarray(phase).reshape(-1, 1)
    a = np.asarray(amp, float).reshape(-1, 1) * smooth01((arc - start) / ramp) * (0.75 + 0.25 * arc / np.maximum(arc[:, -1:], 1e-9))
    return P + a[..., None] * (np.sin(ph)[..., None] * b + 0.55 * np.sin(ph + 1.3)[..., None] * out)


def vanguard_hair(body, col, cb, labels, s, rng, bvh):
    """Messy dark hair (the approved portrait): short back and sides, longer on top, falling over the
    forehead in loose locks to the brows. Guides combed with per-lock randomness, settled under
    gravity with root shape memory (so it keeps its volume), then interpolated into fine clumped
    strands. On the head bone."""
    import pilot_parts as PP
    import pilot_sim as SIM
    me = body.data
    rig = body.parent
    bvh_c = SIM.bvh_from_meshes([(get_co(me), _polys(me))])
    scalp = hairline_mask(cb, labels, nape=-0.03)
    hair_m = PP.mat_hair("PILOT_vanguard_hair", melanin=1.0, redness=0.0, rough=0.40, color=(0.010, 0.009, 0.009))
    n_g, npt = (200, 10) if FAST else (620, 12)
    n_h = 8000 if FAST else 90000
    gp, gn, _a, _b, _c = PP.surface_sampler(me, lambda tv: (scalp[tv] > 0.5).all(1), rng, n_g)
    hp, hn, huv, _d, _e = PP.surface_sampler(me, lambda tv: (scalp[tv] > 0.3).all(1), rng, n_h)
    eye = np.array(rig.data.bones["eye.L"].head_local)

    def base(p):
        # male base units relative to the eyes (eye at z 1.5737, y -0.1218)
        return np.array([p[0] / s, (p[1] - eye[1]) / s - 0.1218, (p[2] - eye[2]) / s + 1.5737])

    def lock_noise(pb, k):
        # coherent per-lock direction noise: nearby roots share a lock
        return np.array([math.sin(pb[0] * 160 + pb[2] * 70 + k), math.sin(pb[1] * 150 - pb[0] * 60 + 2 * k),
                         math.sin(pb[2] * 140 + pb[1] * 50 + 3 * k)])

    def comb(p, n):
        pb = base(p)
        top = smooth01((pb[2] - 1.615) / 0.03)
        front = smooth01((-pb[1] - 0.06) / 0.04)
        side = np.sign(pb[0]) if abs(pb[0]) > 0.002 else 1.0
        fringe = np.array([-0.65, -0.65, -0.40])                     # swept across the forehead to his right
        crown = np.array([-0.35 + 0.25 * side, 0.10, -0.05])         # swept over to his right
        down = np.array([0.15 * side, 0.35, -1.0]) if pb[1] > -0.03 else np.array([0.25 * side, -0.1, -1.0])
        d = down * (1 - top) + (crown * (1 - front) + fringe * front) * top
        d = d + (0.10 + 0.26 * top) * lock_noise(pb, 0.0) * np.array([1.0, 1.0, 0.3])   # messy, never spiking up
        d[2] = min(d[2], -0.05)
        d = d - n * (d @ n) * (0.9 - 0.4 * top)
        return d / max(np.linalg.norm(d), 1e-6)

    glen = np.zeros(n_g)
    for i, p in enumerate(gp):
        pb = base(p)
        top = smooth01((pb[2] - 1.60) / 0.05)
        front = smooth01((-pb[1] - 0.04) / 0.05)
        L_ = 0.020 + 0.042 * top + 0.020 * top * front        # short back and sides; the fringe ends at the brows
        glen[i] = L_ * s * ((0.65 + 0.55 * rng.random()) if front > 0.5 else (0.75 + 0.5 * rng.random()))   # an uneven fringe
    topm = np.array([smooth01((base(p)[2] - 1.615) / 0.025) > 0.5 for p in gp])
    g0 = np.zeros((n_g, npt, 3))
    for m_, lift_, noise_ in ((topm, 0.30, 0.12), (~topm, 0.10, 0.06)):     # tousled top, close back and sides
        idx = np.nonzero(m_)[0]
        if len(idx):
            g0[idx] = np.array(PP.grow_strands([np.array(gp[i]) for i in idx], gn[idx], comb, list(glen[idx]), npt, bvh_c,
                                               rng, lift=lift_, stiff=0.6, offset=0.0014 * s, noise=noise_))
    u = np.linspace(0, 1, npt)
    anchor = np.clip(0.7 - 0.6 * u, 0.08, None)                     # short hair: springy, keeps its volume

    def keep_off_eyes(P):
        # the fringe stops at the brows: nothing hangs over the eyes in front of the face
        zb = (P[..., 2] - eye[2]) / s + 1.5737
        yb = (P[..., 1] - eye[1]) / s - 0.1218
        xb = P[..., 0] / s
        # soft: a fringe tip that would reach the eyes is lifted back toward the brow over a few mm
        face = (yb < -0.085) & (np.abs(xb) < 0.062)
        over = np.clip(1.592 - zb, 0, None)
        P[..., 2] = np.where(face, P[..., 2] + 0.6 * over * s, P[..., 2])

    def grav(P, V):
        A_ = np.zeros_like(P)
        A_[..., 2] = -9.8
        return A_

    off = (0.0016 + 0.003 * u)[None, :] * s * np.ones((n_g, 1))
    G = SIM.sim_strands(g0, 30 if FAST else 90, grav, bvh=bvh_c, offset=off, pin=2, anchor=anchor, smooth=0.06,
                        damping=0.85, post_fn=keep_off_eyes)
    log("vanguard hair: simulated", G.shape)
    kids = SIM.children(G, gp, hp, rng, clump_root=0.05, clump_tip=0.6, k_near=3, frizz=0.0007 * s, length_var=0.25,
                        clump_pow=0.8)
    _push_out(kids, bvh_c, 0.0011 * s, upto=0.6)
    hair = PP.make_hair_object("PILOT_vanguard_hair", list(kids), [0.00006 * s * (1 - 0.5 * u)] * len(kids), huv, body,
                               col, hair_m)
    hair.modifiers.clear()
    bpy.context.view_layer.update()
    PP.bone_parent_keep(hair, rig, "head")


def bell_hair(body, col, cb, labels, s, rng, bvh):
    """Long, flowing pale-gold hair, parted in the middle, with soft waves and volume, past her
    shoulders, and loose strands framing the face (the approved portrait). Two grooms on the head
    bone, both simulated:
      "normal": guides combed from the centre part, settled under gravity against the body and the
                gown, then given lock-coherent soft waves below the ears (round 3; it was dead
                straight), plus a few loose face-framing wisps;
      "float":  in the float_supine pose the guides are grown along a curl-noise water current on
                the surface and settled by the same strand sim with buoyancy, then interpolated
                into wet clumped locks; baked back into head space."""
    import pilot_parts as PP
    import pilot_sim as SIM
    me = body.data
    rig = body.parent
    garments = [o for o in col.objects if o.name.startswith(("PILOT_bell_gown", "PILOT_bell_strap"))]
    bvh_rest = SIM.bvh_from_meshes([(get_co(me), _polys(me))] + [(get_co(o.data), _polys(o.data)) for o in garments])
    scalp = hairline_mask(cb, labels, recede=-0.005)
    # round 3: pale GOLD (was near-platinum cream at melanin 0.085)
    hair_m = PP.mat_hair("PILOT_bell_hair", melanin=0.12, redness=0.26, rough=0.28, color=(0.68, 0.57, 0.35))
    head = rig.data.bones["head"]
    hc = np.array(head.head_local) + np.array([0, -0.005, 0.06]) * s
    n_g, npt = (160, 18) if FAST else (460, 24)
    n_h = 6000 if FAST else 60000
    gp, gn, _guv, _gtv, _gb = PP.surface_sampler(me, lambda tv: (scalp[tv] > 0.5).all(1), rng, n_g)
    hp, hn, huv, _htv, _hb = PP.surface_sampler(me, lambda tv: (scalp[tv] > 0.3).all(1), rng, n_h)

    def comb(p, n):
        rel = p - hc
        side = 1.0 if p[0] >= 0 else -1.0
        near = 0.35 + 0.65 * min(1.0, abs(p[0]) / (0.012 * s))     # strands lie across the parting edge
        if rel[1] < -0.02 * s:            # front: off the centre part, over the temples, down past the cheeks
            d = np.array([side * 0.85 * near, -0.10 - 0.3 * (1 - near), -0.55])
        elif rel[1] < 0.03 * s:
            d = np.array([side * 0.55 * near, 0.20, -0.80])
        else:                              # back: down her back, no parting behind the crown
            d = np.array([side * 0.20 * smooth01((0.06 * s - rel[1]) / (0.05 * s)) + 0.03 * rel[0] / s, 0.45, -0.85])
        d = d - n * (d @ n) * 0.85
        return d / np.linalg.norm(d)

    glen = np.array([(0.70 + 0.05 * rng.random()) * s for _ in range(n_g)])
    for i, p in enumerate(gp):            # the front locks are a little shorter (they fall over the chest)
        if (p - hc)[1] < -0.02 * s:
            glen[i] *= 0.88
    g0 = np.array(PP.grow_strands([np.array(p) for p in gp], gn, comb, list(glen), npt, bvh_rest, rng, lift=0.16,
                                  stiff=0.6, offset=0.0024 * s, noise=0.04, gravity_ramp=3.0))
    u = np.linspace(0, 1, npt)
    anchor = np.clip(0.6 * (1 - u / 0.22), 0, None)       # the part and the crown keep their comb
    off = (0.0024 + 0.0060 * u)[None, :] * s * np.ones((n_g, 1))     # round 3: more volume off the head

    def grav(P, V):
        A = np.zeros_like(P)
        A[..., 2] = -9.8
        return A

    side0 = np.where(gp[:, 0] >= 0, 1.0, -1.0)
    eye = np.array(rig.data.bones["eye.L"].head_local)

    def framer(sides, k=1.0):
        # groom guide: in front of the ears the hair is kept beside the face (framing it, as in the
        # portrait), never hanging across it: a minimum |x| that opens below the hairline. k < 1
        # lets the loose face-framing wisps lie a little further in, over the outer cheek.
        # (heights/depths relative to the eyes, written in male-base units: eye at z 1.5737, y -0.1218)
        def frame_face(P):
            pb = P / s
            zb = (P[..., 2] - eye[2]) / s + 1.5737
            yb = (P[..., 1] - eye[1]) / s - 0.1218
            xmin = k * np.interp(zb, [1.44, 1.47, 1.56, 1.60, 1.635], [0.0, 0.074, 0.076, 0.062, 0.0]) * smooth01((-0.03 - yb) / 0.02)
            ax = np.abs(pb[..., 0])
            bad = (ax < xmin) & (xmin > 0)
            P[..., 0] = np.where(bad, sides[:, None] * xmin * s, P[..., 0])
        return frame_face

    frame_face = framer(side0)
    G = SIM.sim_strands(g0, 40 if FAST else 150, grav, bvh=bvh_rest, offset=off, pin=2, anchor=anchor, smooth=0.12,
                        damping=0.9, post_fn=frame_face)
    log("bell hair: normal groom simulated", G.shape)
    # round 3: soft waves. The settled guides are resampled finer, then each lock gets an S-wave
    # (phase and wavelength shared with its neighbours, so locks wave as one) growing in below the
    # ears; kept beside the face and out of the body/gown.
    rng_w = np.random.default_rng(23)          # the waves and wisps draw from their own stream
    npw = 22 if FAST else 40
    Gw = _resample_strands(G, npw)
    rel0 = gp - hc
    ang = np.arctan2(rel0[:, 0], rel0[:, 1])
    ph = 2.6 * ang + 1.2 * rel0[:, 2] / s * 10 + rng_w.normal(0, 0.3, n_g)
    wl_ = (0.080 + 0.016 * rng_w.random(n_g)) * s
    Gw = _wave_strands(Gw, hc, ph, wl_, 0.0105 * s, 0.11 * s, 0.12 * s)
    frame_face(Gw)
    uw = np.linspace(0, 1, npw)
    _push_out(Gw, bvh_rest, (0.0024 + 0.0060 * uw)[None, :] * s * np.ones((n_g, 1)), upto=1.0)
    frame_face(Gw)
    # children keep to their side of the parting only toward the front; behind the crown the hair
    # is one sheet (no gap down her back)
    def part_group(P):
        return np.where((P - hc)[:, 1] < 0.03 * s, (P[:, 0] >= 0).astype(int), 2)

    gside = part_group(gp)
    hside = part_group(hp)
    kids = SIM.children(Gw, gp, hp, rng, clump_root=0.0, clump_tip=0.5, k_near=3, frizz=0.0008 * s, length_var=0.10,
                        gside=gside, cside=hside)
    _push_out(kids, bvh_rest, 0.0012 * s, upto=0.6)
    # loose face-framing wisps (round 3): a few thin locks from the front hairline by the part,
    # falling past the temples and over the outer cheeks, waving like the rest
    n_wl, n_wc = (8, 10) if FAST else (14, 22)
    wp, wn, _wuv, _wtv, _wb = PP.surface_sampler(
        me, lambda tv: ((scalp[tv] > 0.3).all(1) & (np.abs(cb[tv, 0]) > 0.022).all(1) & (np.abs(cb[tv, 0]) < 0.052).all(1)
                        & (cb[tv, 1] < -0.080).all(1)), rng_w, n_wl)
    wlen = list((0.34 + 0.16 * rng_w.random(n_wl)) * s)

    def comb_wisp(p, n):
        d = np.array([(1.0 if p[0] >= 0 else -1.0) * 0.45, -0.15, -0.88])
        d = d - n * (d @ n) * 0.85
        return d / np.linalg.norm(d)

    w0 = np.array(PP.grow_strands([np.array(p) for p in wp], wn, comb_wisp, wlen, 18, bvh_rest, rng_w, lift=0.2,
                                  stiff=0.6, offset=0.002 * s, noise=0.06, gravity_ramp=3.0))
    wside = np.where(wp[:, 0] >= 0, 1.0, -1.0)
    uw18 = np.linspace(0, 1, 18)
    WG = SIM.sim_strands(w0, 40 if FAST else 100, grav, bvh=bvh_rest, offset=(0.0018 + 0.004 * uw18)[None, :] * s * np.ones((n_wl, 1)),
                         pin=2, anchor=np.clip(0.5 * (1 - uw18 / 0.2), 0, None), smooth=0.12, damping=0.9,
                         post_fn=framer(wside, 0.9))
    WG = _resample_strands(WG, npw)
    rw = wp - hc
    WG = _wave_strands(WG, hc, 2.6 * np.arctan2(rw[:, 0], rw[:, 1]) + rng_w.normal(0, 0.5, n_wl),
                       (0.075 + 0.02 * rng_w.random(n_wl)) * s, 0.009 * s, 0.09 * s, 0.10 * s)
    framer(wside, 0.9)(WG)
    _push_out(WG, bvh_rest, 0.0018 * s, upto=1.0)
    # each wisp: a small clump of hairs rooted around its guide
    hp_kd = KDTree(len(hp))
    for i_, p_ in enumerate(hp):
        hp_kd.insert(p_, i_)
    hp_kd.balance()
    wroot_i = np.array([j for g_ in wp for (_c, j, _d) in hp_kd.find_n(g_, n_wc)])
    wkids = SIM.children(WG, wp, hp[wroot_i], rng_w, clump_root=0.25, clump_tip=0.85, k_near=1, frizz=0.0005 * s,
                         length_var=0.12, clump_pow=0.6)
    # flyaways and fine hairline hairs soften the edge of the scalp
    n_f = 600 if FAST else 3500
    fp, fn_, fuv, _ftv, _fb = PP.surface_sampler(me, lambda tv: ((scalp[tv] > 0.12) & (scalp[tv] < 0.75)).all(1), rng, n_f)
    flens = [(0.012 + 0.03 * rng.random()) * s for _ in range(n_f)]
    fly = PP.grow_strands([np.array(p) for p in fp], fn_, comb, flens, 6, bvh, rng, lift=0.15, stiff=0.6,
                          offset=0.0008 * s, noise=0.12)
    strands = list(kids) + list(wkids) + list(fly)
    radii = ([0.00006 * s * (1 - 0.5 * uw)] * len(kids) + [0.00005 * s * (1 - 0.5 * uw)] * len(wkids)
             + [0.00004 * s * (1 - 0.6 * np.linspace(0, 1, 6))] * len(fly))
    a = PP.make_hair_object("PILOT_bell_hair", strands, radii, np.concatenate([huv, huv[wroot_i], fuv]), body, col, hair_m)

    # ---- float groom: simulate in the float pose, bake into head space ----
    GP.float_supine(rig, water_z=FLOAT_WATER_Z)
    GP.set_drape(rig, 1.0)
    bpy.context.view_layer.update()
    to_w, to_r = _head_rigid(rig)
    parts = [_posed_mesh(body)] + [_posed_mesh(o) for o in garments]
    bvh_w = SIM.bvh_from_meshes(parts)
    wz = FLOAT_WATER_Z
    gw = _xf(to_w, gp)
    nw = gn @ to_w[:3, :3].T
    hcw = _xf(to_w, hc[None])[0]
    away = np.array([0.0, 1.0])            # float_supine lays the head toward +Y of the rig
    layer = wz + (0.0015 - 0.0045 * rng.random(n_g)) * s       # wet hair floats at the surface, breaking it
    flen = glen * (0.96 + 0.08 * rng.random(n_g))
    # leave the scalp along it (toward the current, sinking), not straight out along the normal
    rel = gw[:, :2] - hcw[:2]
    dir0 = np.c_[rel / np.maximum(np.linalg.norm(rel, axis=1, keepdims=True), 1e-6) + 0.4 * away, -0.8 * np.ones(n_g)]
    dir0 = dir0 - nw * (dir0 * nw).sum(1, keepdims=True) * 0.9
    F0 = SIM.flow_strands(gw, flen, npt, dir0, layer, hcw, away, curl_amp=2.4, seed=17, scale=0.32, settle=0.14)
    lay = layer[:, None] * np.ones((1, npt))

    def water(P, V):
        A = np.zeros_like(P)
        z = P[..., 2]
        above = z > wz
        A[..., 2] = np.where(above, -9.8, 0.0) + 40.0 * (lay - z) - 4.0 * V[..., 2]
        rel = P[..., :2] - hcw[:2]
        rn = rel / np.maximum(np.linalg.norm(rel, axis=-1, keepdims=True), 1e-6)
        A[..., :2] += 0.04 * (rn + 0.4 * away) * u[None, :, None]        # a slight outward drift
        return A

    offw = (0.0016 + 0.002 * u)[None, :] * s * np.ones((n_g, 1))
    # light shape memory keeps the current's meanders; the sim only settles contacts and the surface
    Fw = SIM.sim_strands(F0, 40 if FAST else 60, water, bvh=bvh_w, offset=offw, pin=2, smooth=0.01, damping=0.85,
                         anchor=np.full(npt, 0.03))
    log("bell hair: float groom simulated; z range", float(Fw[:, 8:, 2].min()), float(Fw[:, 8:, 2].max()))
    hw = _xf(to_w, hp)
    kw = SIM.children(Fw, gw, hw, rng, clump_root=0.15, clump_tip=0.9, k_near=2, frizz=0.0002 * s, length_var=0.05,
                      clump_pow=0.5, gside=gside, cside=hside)
    _push_out(kw, bvh_w, 0.0012 * s, upto=0.35)
    fan = _xf(to_r, kw)
    wet_m = PP.mat_hair("PILOT_bell_hair_wet", melanin=0.17, redness=0.26, rough=0.15, color=(0.55, 0.45, 0.27))
    b = PP.make_hair_object("PILOT_bell_hair_float", list(fan), [0.00007 * s * (1 - 0.4 * u)] * len(fan), huv, body,
                            col, wet_m)
    GP.set_drape(rig, 0.0)
    GP.reset_pose(rig)
    bpy.context.view_layer.update()
    for o in (a, b):
        o.modifiers.clear()
        bpy.context.view_layer.update()
        PP.bone_parent_keep(o, rig, "head")
    b.hide_render = True
    b.hide_viewport = True


def seer_gear(rig, body, col, cb, labels, L, s, suit_mat, names, w):
    """Slim collar and boots. (The blindfold is built after the hair, by seer_blindfold.)"""
    import pilot_parts as PP
    from mathutils.bvhtree import BVHTree
    armour = PP.mat_simple("PILOT_seer_collar", (0.016, 0.015, 0.02), rough=0.3, metal=0.3, coat=0.4)
    nb = Vector(L["neck_base"]) * s
    hs = [-0.022, -0.008, -0.004, 0.012, 0.016, 0.034, 0.038, 0.054]
    rs = [0.074, 0.069, 0.066, 0.064, 0.062, 0.061, 0.059, 0.061]
    collar = PP.lathe_ring("PILOT_seer_collar", nb + Vector((0, 0.004 * s, 0.004 * s)), (0, -0.5, 1),
                           [(h * s, r * s, 0) for h, r in zip(hs, rs)], seg=64, col=col, mat=armour,
                           front_dip=0.012 * s, squash=(1.05, 1.0))
    sol = collar.modifiers.new("Thick", "SOLIDIFY")
    sol.thickness = 0.004
    sol.offset = 1.0
    sub = collar.modifiers.new("Sub", "SUBSURF")
    sub.levels = 1
    sub.render_levels = 2
    bone_rigid(collar, rig, "chest")
    boot_m = PP.mat_simple("PILOT_seer_boot", (0.014, 0.013, 0.017), rough=0.35, metal=0.15, coat=0.3)
    co = get_co(body.data)
    for sd, sets in (("L", (14, 25) + tuple(range(46, 64))), ("R", (13, 26) + tuple(range(27, 46)))):
        sh = 15 if sd == "L" else 16
        sel = np.isin(labels, sets) | ((labels == sh) & (cb[:, 2] < 0.22))
        boot = PP.convex_boot(f"PILOT_seer_boot.{sd}", co, sel, col, boot_m, inflate=0.0035 * s)
        boot.parent = rig
        copy_weights_nearest(boot, co, names, w, rig)
    # the blindfold (built after the hair, which it ties over: see seer_blindfold)


_SEER_BAND = {}


def _bridge_rows(Rv, A, K):
    """Cloth pulled taut round the head can't follow hollows: per band row (columns of Rv, radius
    per angle A), lift each radius onto any chord between samples up to K apart (in the plane, not in
    polar terms), so the band spans the eye sockets and temples like the portrait's cloth."""
    na, nv = Rv.shape
    c, s_ = np.cos(A), np.sin(A)
    out = Rv.copy()
    for j in range(nv):
        P = np.c_[Rv[:, j] * c, Rv[:, j] * s_]
        best = Rv[:, j].copy()
        for k in range(1, K + 1):
            p1 = np.roll(P, k, axis=0)
            p2 = np.roll(P, -k, axis=0)
            e = p2 - p1
            den = c * e[:, 1] - s_ * e[:, 0]
            num = p1[:, 0] * e[:, 1] - p1[:, 1] * e[:, 0]
            r = np.where(np.abs(den) > 1e-9, num / np.where(np.abs(den) > 1e-9, den, 1.0), 0.0)
            best = np.maximum(best, np.clip(r, 0.0, best + 0.03))
        out[:, j] = best
    return out


def seer_band_profile(rig, body, s):
    """The blindfold's path around the head (round 3: a NARROW wrapped band that hugs the face,
    not a visor). Per angle a (about the vertical axis through `hcen`, direction (cos a, sin a);
    the front (-Y) is a = -pi/2) and per row v across the band (-1 bottom edge .. 1 top edge): the
    radius Rv, ray cast row by row so the band follows the brow above and the cheekbones below,
    then bridged across the eye sockets and temples as taut cloth would be; with room for a layer of
    hair at the sides and back. The band crosses the eyes at the front and rises over the temples to
    clear the ears (the portrait), and higher still over the occiput to the knot."""
    from mathutils.bvhtree import BVHTree
    co = get_co(body.data)
    bvh = BVHTree.FromPolygons([tuple(v) for v in co], [tuple(p.vertices) for p in body.data.polygons])
    e = rig.data.bones["eye.L"].head_local
    hcen = np.array([0.0, e.y + 0.085 * s, e.z])
    na, nv = 241, 9
    A = np.linspace(-math.pi, math.pi, na)
    V = np.linspace(-1.0, 1.0, nv)
    back = 0.5 * (1 + np.sin(A))                      # 0 at the front, 1 at the back
    zc = hcen[2] + s * (0.007 + 0.021 * smooth01((back - 0.08) / 0.40) + 0.006 * smooth01((back - 0.5) / 0.5)
                        + 0.0025 * np.cos(A))                # a slight tilt, up toward her left (the knot side)
    knot_a = math.pi / 2 - 0.55                        # back, toward her left (+X)
    dk = np.angle(np.exp(1j * (A - knot_a)))
    hh = (0.0182 - 0.0080 * np.exp(-(dk / 0.55) ** 2)) * s   # 36 mm at the front, gathering toward the knot
    Rv = np.zeros((na, nv))
    for i, a in enumerate(A):
        d = Vector((math.cos(a), math.sin(a), 0.0))
        for j, v in enumerate(V):
            o = Vector((hcen[0], hcen[1], zc[i] + v * hh[i] * 1.06))
            hit = bvh.ray_cast(o + d * 0.3, -d)
            Rv[i, j] = (hit[0] - o).length if hit[0] is not None else 0.08 * s
    Rv = _bridge_rows(Rv, A, 30)
    # across its width the cloth can't dip in between its edges
    for _ in range(2):
        for j in range(1, nv - 1):
            for j1 in range(0, j):
                for j2 in range(j + 1, nv):
                    f = (V[j] - V[j1]) / (V[j2] - V[j1])
                    Rv[:, j] = np.maximum(Rv[:, j], Rv[:, j1] * (1 - f) + Rv[:, j2] * f)
    for _ in range(3):
        Rv = 0.5 * Rv + 0.25 * (np.roll(Rv, 1, axis=0) + np.roll(Rv, -1, axis=0))
    clear = (0.0025 + 0.0105 * smooth01((back - 0.25) / 0.35)) * s
    Rv = Rv + clear[:, None]
    R = Rv.max(1)
    _SEER_BAND.update(hcen=hcen, A=A, V=V, Rv=Rv, R=R, zc=zc, hh=hh, knot_a=knot_a, s=s)
    return _SEER_BAND


def band_R(a, v):
    """The band's radius at angle(s) a and row(s) v (-1..1, clipped), bilinear in the Rv grid."""
    B = _SEER_BAND
    a, v = np.broadcast_arrays(np.asarray(a, float), np.asarray(v, float))
    shape = a.shape
    a = a.reshape(-1)
    v = np.clip(v.reshape(-1), -1.0, 1.0)
    nv = len(B["V"])
    cols = np.stack([np.interp(a, B["A"], B["Rv"][:, j]) for j in range(nv)], -1)
    x = (v + 1.0) / 2.0 * (nv - 1)
    i0 = np.clip(np.floor(x).astype(int), 0, nv - 2)
    f = x - i0
    k = np.arange(len(a))
    return (cols[k, i0] * (1 - f) + cols[k, i0 + 1] * f).reshape(shape)


def band_at(P):
    """(r, R(a, row of z), zc(a), hh(a), front) for points P (..., 3) against the blindfold path."""
    B = _SEER_BAND
    rel = P[..., :2] - B["hcen"][:2]
    a = np.arctan2(rel[..., 1], rel[..., 0])
    r = np.linalg.norm(rel, axis=-1)
    zc = np.interp(a, B["A"], B["zc"])
    hh = np.interp(a, B["A"], B["hh"])
    R = band_R(a, (P[..., 2] - zc) / np.maximum(hh, 1e-9))
    front = np.abs(np.angle(np.exp(1j * (a + math.pi / 2)))) < math.radians(55)
    return r, R, zc, hh, front


def seer_blindfold(rig, body, col, s, hair_pts=None):
    """A narrow, soft cloth blindfold wrapped twice round the head over the hair, hugging the face
    (round 3: it was a tall visor-like slab), gathered into a knot at the back (toward her left)
    with two tails trailing out. On the head bone; shown by default. Its material lets two violet
    eyes glow through the weave (the "Glow" value). Object names are part of the contract: the
    Sight hides the knot and tails by name and ties its own."""
    import pilot_parts as PP
    B = _SEER_BAND
    hcen, A, R, zc, hh, knot_a = B["hcen"], B["A"], B["R"], B["zc"], B["hh"], B["knot_a"]
    rng = np.random.default_rng(41)
    eyes = [np.array(rig.data.bones[f"eye.{sd}"].head_local) for sd in ("L", "R")]
    bf_m = PP.mat_blindfold("PILOT_seer_blindfold_mat", eyes)
    objs = []
    # two wraps: the main band, and a narrower second turn lying over it, a little lower at the
    # front and higher behind, so the two layers cross (the wrapped look) inside the band's height
    for w, (dz_front, dz_back, wfac, dr, nm) in enumerate(((0.0, 0.0, 1.0, 0.0, ""),
                                                          (-0.0045, 0.0035, 0.70, 0.0016, "_wrap2"))):
        na, nv = 220, 15
        ph = rng.random(6) * 6.28
        verts, uvs = [], []
        for j in range(nv):
            v = -1 + 2 * j / (nv - 1)
            for i in range(na + 1):
                a = knot_a + 2 * math.pi * i / na            # starts and ends at the knot
                a_w = math.atan2(math.sin(a), math.cos(a))
                back = 0.5 * (1 + math.sin(a_w))
                h0 = float(np.interp(a_w, A, hh))
                h = h0 * wfac
                h *= 1 + 0.07 * math.sin(a_w * 7 + ph[0]) + 0.045 * math.sin(a_w * 13 + ph[1]) + 0.03 * math.sin(a_w * 23 + ph[5])
                zc_i = float(np.interp(a_w, A, zc))
                z = zc_i + (dz_front * (1 - back) + dz_back * back) * s
                dk = abs(math.atan2(math.sin(a - knot_a), math.cos(a - knot_a)))
                gather = math.exp(-(dk / 0.6) ** 2)
                # soft folds along the band, deeper where it gathers into the knot
                amp = (0.0009 + 0.0024 * gather) * s
                fold = amp * math.sin(math.pi * (2.0 + 1.5 * gather) * v + ph[2] + 2.0 * math.sin(a_w * 3 + ph[3]))
                belly = 0.0009 * s * (1 - v * v)              # the cloth bows out a little between its edges
                sag = 0.0010 * s * math.sin(a_w * 5 + ph[4]) * (1 - gather)
                Ri = float(band_R(a_w, (z + v * h - zc_i) / h0)) + dr * s
                rr = Ri + fold + belly + 0.0010 * s * w
                verts.append((hcen[0] + math.cos(a) * rr, hcen[1] + math.sin(a) * rr, z + v * h + sag))
                uvs.append((i / na * 0.6 / 0.6, (v + 1) / 2))
        faces = []
        for j in range(nv - 1):
            for i in range(na):
                a_ = j * (na + 1) + i
                faces.append((a_, a_ + 1, a_ + 1 + na + 1, a_ + na + 1))
        me = bpy.data.meshes.new(f"PILOT_seer_blindfold{nm}")
        me.from_pydata(verts, [], faces)
        uvl = me.uv_layers.new(name="UVMap")
        lv = np.empty(len(me.loops), dtype=np.int64)
        me.loops.foreach_get("vertex_index", lv)
        uvl.data.foreach_set("uv", np.array(uvs)[lv].ravel())
        o = PP.make_obj(me.name, me, col, bf_m)
        so = o.modifiers.new("Thick", "SOLIDIFY")
        so.thickness = 0.0013 * s
        so.offset = 1.0
        sb = o.modifiers.new("Sub", "SUBSURF")
        sb.levels = 1
        sb.render_levels = 2
        objs.append(o)
    # the knot: a bunched loop of cloth at the back
    kr = float(np.interp(knot_a, A, R)) + 0.005 * s
    kd = np.array([math.cos(knot_a), math.sin(knot_a), 0.0])
    kt = np.array([-math.sin(knot_a), math.cos(knot_a), 0.0])
    kp = hcen + kd * kr
    kp[2] = float(np.interp(knot_a, A, zc))
    up = np.array([0, 0, 1.0])
    loop = []
    for k in range(13):
        th = 2 * math.pi * k / 12
        loop.append(Vector(kp + kt * 0.009 * s * math.cos(th) + up * 0.007 * s * math.sin(th) + kd * 0.005 * s * (1 + math.sin(th))))
    knot = PP.sweep_tube("PILOT_seer_blindfold_knot", loop, 0.0062 * s, col, bf_m, seg=14, ribs=0.25, rib_len=0.004 * s)
    objs.append(knot)
    # two tails trailing back and out to her left, twisting, with a slight flutter (narrower, to
    # match the band)
    for j, (L_, wd, dirv, tw) in enumerate(((0.24, 0.018, (0.75, 0.55, -0.38), 1.3), (0.18, 0.015, (0.55, 0.75, -0.55), -0.9))):
        dirv = np.array(dirv) / np.linalg.norm(dirv)
        side0 = np.cross(dirv, up)
        side0 /= np.linalg.norm(side0)
        n_s = 26
        tv, tf, tuv = [], [], []
        for k in range(n_s):
            tt = k / (n_s - 1)
            c = kp + kd * 0.006 * s + dirv * L_ * s * tt
            c = c + up * (-0.04 * s * tt * tt) + side0 * 0.018 * s * math.sin(tt * 7.0 + j * 1.7) * tt
            ang = tw * tt + 0.25 * math.sin(tt * 9 + j)
            wv = up * math.cos(ang) + side0 * math.sin(ang)
            width = wd * s * (1.0 - 0.35 * tt) * (0.75 if k == 0 else 1.0)
            ripple = dirv * 0.0
            tv += [tuple(c + wv * width / 2 + ripple), tuple(c - wv * width / 2)]
            tuv += [(tt, 1.0), (tt, 0.0)]
        for k in range(n_s - 1):
            tf.append((2 * k, 2 * k + 1, 2 * k + 3, 2 * k + 2))
        tme = bpy.data.meshes.new(f"PILOT_seer_blindfold_tail.{'L' if j == 0 else 'R'}")
        tme.from_pydata(tv, [], tf)
        uvl = tme.uv_layers.new(name="UVMap")
        lv = np.empty(len(tme.loops), dtype=np.int64)
        tme.loops.foreach_get("vertex_index", lv)
        uvl.data.foreach_set("uv", np.array(tuv)[lv].ravel())
        to = PP.make_obj(tme.name, tme, col, bf_m)
        tso = to.modifiers.new("Thick", "SOLIDIFY")
        tso.thickness = 0.0013 * s
        tsb = to.modifiers.new("Sub", "SUBSURF")
        tsb.levels = 2
        tsb.render_levels = 2
        objs.append(to)
    bpy.context.view_layer.update()
    for o in objs:
        PP.bone_parent_keep(o, rig, "head")


def seer_hair(body, col, cb, labels, s, rng, bvh):
    """Round 3 (James: "the girls are too similar"): SHORT, CHOPPY, TOUSLED dark hair, jaw to
    collarbone length, side-parted on her left and swept across to her right (the approved
    portrait): uneven, piecey locks, a few wisps falling over the blindfold, no blunt fringe and no
    long curtain. Guides are combed per zone with lock-coherent direction noise and layered (choppy)
    lengths, settled under gravity with root shape memory (short hair is springy and keeps its
    volume), the tips flicked; render strands clump hard into separate locks. The blindfold ties
    over the hair at the sides and back; the swept locks lie over its top edge at the front. On
    the head bone."""
    import pilot_parts as PP
    import pilot_sim as SIM
    me = body.data
    rig = body.parent
    gear = [o for o in col.objects if o.name.startswith("PILOT_seer_collar")]
    parts = [(get_co(me), _polys(me))]
    for o in gear:
        oc, op = _posed_mesh(o)
        parts.append((oc, op))
    bvh_c = SIM.bvh_from_meshes(parts)
    B = seer_band_profile(rig, body, s)
    scalp = hairline_mask(cb, labels, recede=-0.003)
    hair_m = PP.mat_hair("PILOT_seer_hair", melanin=1.0, redness=0.0, rough=0.38, color=(0.010, 0.009, 0.009),
                         random_color=0.0)
    head = rig.data.bones["head"]
    hc = np.array(head.head_local) + np.array([0, -0.005, 0.06]) * s
    eye = np.array(rig.data.bones["eye.L"].head_local)
    n_g, npt = (240, 12) if FAST else (760, 14)
    n_h = 6000 if FAST else 42000
    gp, gn, _a, _b, _c = PP.surface_sampler(me, lambda tv: (scalp[tv] > 0.5).all(1), rng, n_g)
    hp, hn, huv, _d, _e = PP.surface_sampler(me, lambda tv: (scalp[tv] > 0.35).all(1), rng, n_h)
    part_x = 0.032 * s           # a side part on her left (+X); the hair sweeps over to her right

    def base(p):
        # male-base units relative to the eyes (eye at z 1.5737, y -0.1218)
        p = np.asarray(p, float)
        return np.stack([p[..., 0] / s, (p[..., 1] - eye[1]) / s - 0.1218, (p[..., 2] - eye[2]) / s + 1.5737], -1)

    def zone(p):
        rel = p - hc
        if rel[1] < -0.03 * s:
            return "sweep" if p[0] < part_x else "small"
        return "side" if rel[1] < 0.03 * s else "back"

    def lock_noise(pb, k):
        # coherent per-lock direction noise: nearby roots share a lock
        return np.array([math.sin(pb[0] * 150 + pb[2] * 60 + k), math.sin(pb[1] * 140 - pb[0] * 55 + 2 * k),
                         math.sin(pb[2] * 130 + pb[1] * 45 + 3 * k)])

    def comb(p, n):
        z_ = zone(p)
        pb = base(p)
        side = 1.0 if p[0] >= part_x else -1.0
        near = 0.3 + 0.7 * min(1.0, abs(p[0] - part_x) / (0.012 * s))     # strands cross the parting's edge
        if z_ == "sweep":               # down over the forehead and across to her right, over the band
            far = smooth01((part_x - p[0]) / (0.07 * s))       # 0 at the part .. 1 at her right temple
            d = np.array([-0.95 + 0.45 * far, -0.25 * (1 - far), -0.38 - 0.50 * far])   # diagonal, steeper further over
        elif z_ == "small":             # the short side: down over her left temple
            d = np.array([0.70 * near, -0.15, -0.65])
        elif z_ == "side":
            d = np.array([side * 0.35, 0.10, -0.90])
        else:
            d = np.array([side * 0.25 * near + 0.03 * (p[0] - hc[0]) / s, 0.50, -0.85])
        d = d + 0.30 * lock_noise(pb, 0.0) * np.array([1.0, 1.0, 0.4])      # tousled
        d = d - n * (d @ n) * 0.75
        return d / max(np.linalg.norm(d), 1e-6)

    # layered, choppy lengths: each zone ends near a target height (base z: the jaw at the sides, the
    # nape/collar behind), varied per lock so neighbouring locks end at different lengths
    zend = {"small": 1.535, "side": 1.490, "back": 1.455}
    glen = np.zeros(n_g)
    wisp = np.zeros(n_g, dtype=bool)
    zones = [zone(p) for p in gp]
    for i, p in enumerate(gp):
        pb = base(p)
        lock = 0.5 + 0.5 * math.sin(pb[0] * 210 + pb[1] * 170 + pb[2] * 90)
        if zones[i] == "sweep":
            far = float(smooth01(np.array((part_x - p[0]) / (0.07 * s))))
            L_ = 0.070 + 0.060 * far + 0.030 * lock + 0.012 * rng.random()   # most end at or on the band, to her right
            if rng.random() < 0.12:
                L_ += 0.045                      # a wisp across the blindfold, down by the cheek
                wisp[i] = True
        else:
            drop = max(pb[2] - (zend[zones[i]] + 0.06 * (lock - 0.5) + 0.025 * (rng.random() - 0.5)), 0.03)
            L_ = 1.05 * drop + 0.015
            if rng.random() < 0.2:
                L_ *= 0.75                       # shorter layers: choppy, uneven ends
            if zones[i] == "small":
                L_ = min(L_, 0.12)
        glen[i] = L_ * s
    crown = np.array([base(p)[2] > 1.675 for p in gp])
    g0 = np.zeros((n_g, npt, 3))
    for m_, lift_ in ((crown, 0.36), (~crown, 0.12)):      # volume at the crown; the sides and back fall
        idx = np.nonzero(m_)[0]
        if len(idx):
            g0[idx] = np.array(PP.grow_strands([np.array(gp[i]) for i in idx], gn[idx], comb, list(glen[idx]), npt,
                                               bvh_c, rng, lift=lift_, stiff=0.6, offset=0.0020 * s, noise=0.12,
                                               gravity_ramp=1.2))
    u = np.linspace(0, 1, npt)
    anchor = np.clip(0.66 - 0.66 * u, 0.04, None)      # springy short hair keeps some of the comb's tousle
    off = (0.0026 + 0.0040 * u)[None, :] * s * np.ones((n_g, 1))
    side0 = np.where(gp[:, 0] >= part_x, 1.0, -1.0)

    def band_fix(P):
        # the blindfold: under the band at the sides and back, over its top edge at the front
        r, R, zc, hh, front = band_at(P)
        inband = np.abs(P[..., 2] - zc) < hh + 0.002 * s
        rel = P[..., :2] - B["hcen"][:2]
        rn = rel / np.maximum(r, 1e-9)[..., None]
        lo = inband & front & (r < R + 0.0025 * s)
        hi = inband & ~front & (r > R - 0.0015 * s)
        tgt = np.where(lo, R + 0.0025 * s, np.where(hi, R - 0.0015 * s, r))
        P[..., :2] = B["hcen"][:2] + rn * tgt[..., None]

    def constrainer(sides, k):
        def constrain(P):
            band_fix(P)
            # beside the face below the band (the swept locks are free over the forehead and band;
            # the wisps, k < 1, may lie a little further in, over the outer cheek)
            zb = (P[..., 2] - eye[2]) / s + 1.5737
            yb = (P[..., 1] - eye[1]) / s - 0.1218
            xmin = np.interp(zb, [1.44, 1.47, 1.535, 1.566], [0.0, 0.07, 0.072, 0.0]) * smooth01((-0.03 - yb) / 0.02)
            xmin = xmin * np.asarray(k).reshape(-1, 1)
            bad = (np.abs(P[..., 0]) < xmin) & (xmin > 0)
            P[..., 0] = np.where(bad, sides[:, None] * xmin * s, P[..., 0])
        return constrain

    constrain = constrainer(side0, np.where(wisp, 0.82, 1.0))

    def grav(P, V):
        A_ = np.zeros_like(P)
        A_[..., 2] = -9.8
        return A_

    G = SIM.sim_strands(g0, 40 if FAST else 120, grav, bvh=bvh_c, offset=off, pin=2, anchor=anchor, smooth=0.06,
                        damping=0.88, post_fn=constrain)
    # tousled: each lock bends a little along its length (own phase and wavelength), so the hair
    # doesn't hang in straight curtains
    rng_t = np.random.default_rng(31)
    G = _wave_strands(G, hc, rng_t.random(n_g) * 2 * np.pi, (0.05 + 0.04 * rng_t.random(n_g)) * s,
                      (0.002 + 0.0035 * rng_t.random(n_g)) * s, 0.03 * s, 0.04 * s)
    # flicked tips: most kick out a little, a few tuck under
    outd = np.concatenate([G[..., :2] - hc[None, None, :2], np.zeros((n_g, npt, 1))], 2)
    outd /= np.maximum(np.linalg.norm(outd, axis=2, keepdims=True), 1e-9)
    kick = (rng.random(n_g) * 1.0 - 0.3) * 0.006 * s
    lift_ = 0.003 * s * rng.random(n_g)
    wt = smooth01((u - 0.6) / 0.4) ** 1.5
    G = G + wt[None, :, None] * (kick[:, None, None] * outd + lift_[:, None, None] * np.array([0.0, 0.0, 1.0]))
    constrain(G)
    _push_out(G, bvh_c, off, upto=1.0)
    band_fix(G)
    log("seer hair: simulated", G.shape, "wisps", int(wisp.sum()))
    # children keep to their group: the swept front, the short side, her right side, and the back as
    # one sheet (a clean side part, no gap behind)
    def group(P):
        rel = P - hc
        g = np.where(rel[:, 1] >= 0.03 * s, 3, np.where(P[:, 0] >= part_x, 1, 0))
        return np.where((rel[:, 1] < -0.03 * s) & (P[:, 0] < part_x), 2, g)

    gside = group(gp)
    hside = group(hp)
    kids = SIM.children(G, gp, hp, rng, clump_root=0.05, clump_tip=0.72, k_near=2, frizz=0.0009 * s, length_var=0.16,
                        clump_pow=0.9, gside=gside, cside=hside)
    _push_out(kids, bvh_c, 0.0012 * s, upto=0.5)
    constrainer(np.where(hp[:, 0] >= part_x, 1.0, -1.0), 0.8)(kids)
    hair = PP.make_hair_object("PILOT_seer_hair", list(kids), [0.000065 * s * (1 - 0.45 * u)] * len(kids), huv, body,
                               col, hair_m)
    hair.modifiers.clear()
    bpy.context.view_layer.update()
    PP.bone_parent_keep(hair, rig, "head")
    seer_blindfold(rig, body, col, s)


def diffuse(field: np.ndarray, edges: np.ndarray, iters: int, alpha: float = 0.5) -> np.ndarray:
    nv = len(field)
    e0, e1 = edges[:, 0], edges[:, 1]
    deg = (np.bincount(e0, minlength=nv) + np.bincount(e1, minlength=nv)).astype(float) + 1e-9
    f = field.astype(float).copy()
    for _ in range(iters):
        acc = np.bincount(e0, weights=f[e1], minlength=nv) + np.bincount(e1, weights=f[e0], minlength=nv)
        f = (1 - alpha) * f + alpha * acc / deg
    return f


def abyssal_mass(me, rig, labels, cb, edges, s):
    """Fat: inflate the torso, limbs and neck around the rest bones; belly, chest, back, hips and
    buttock masses as smooth blobs. Region memberships are diffused so the seams stay smooth."""
    import pilot_parts as PP
    co = get_co(me)
    Bn = rig.data.bones

    def H(n):
        return np.array(Bn[n].head_local)

    def T(n):
        return np.array(Bn[n].tail_local)

    def member(sets, extra=None):
        m = np.isin(labels, sets).astype(float)
        if extra is not None:
            m = np.maximum(m, extra)
        return np.clip(diffuse(m, edges, 60), 0, 1)

    torso = member([1, 18, 19])
    neck = member([], ((labels == 17) & (cb[:, 2] < 1.47)).astype(float))
    disp = np.zeros_like(co)
    disp += PP.capsule_inflate(co, H("hips") - np.array([0, 0, 0.05 * s]), T("chest"),
                               [(0.0, 1.30), (0.3, 1.55), (0.6, 1.52), (0.9, 1.35), (1.0, 1.2)],
                               0.42 * s, torso, anis=(0.9, 1.3, 0.0))
    disp += PP.capsule_inflate(co, H("neck"), T("neck"), [(0, 1.9), (0.6, 1.7), (1, 1.4)], 0.15 * s, neck, anis=(1, 1, 0.2))
    blobs = PP.mirror([
        ((0.0, -0.10, 0.99), (0.17, 0.12, 0.15), (0, -1, -0.25), 0.17),
        ((0.0, -0.10, 0.90), (0.15, 0.10, 0.06), (0, -0.5, -1), 0.05),
        ((0.085, -0.10, 1.235), (0.07, 0.07, 0.06), (0.2, -1, -0.6), 0.05),
        ((0.15, 0.0, 1.02), (0.06, 0.08, 0.08), (1, 0, -0.2), 0.05),
        ((0.0, 0.09, 1.18), (0.16, 0.06, 0.14), (0, 1, 0), 0.04),
        ((0.08, 0.08, 0.86), (0.08, 0.07, 0.08), (0.2, 1, -0.3), 0.06),
        ((0.06, 0.07, 1.34), (0.06, 0.05, 0.05), (0.2, 0.8, 0.5), 0.03),
        ((0.075, 0.015, 1.405), (0.055, 0.050, 0.040), (0.2, 0.2, 1), 0.045),
        ((0.0, 0.050, 1.430), (0.060, 0.040, 0.050), (0, 1, 0.4), 0.040),
        ((0.0, 0.040, 1.470), (0.050, 0.030, 0.030), (0, 1, 0), 0.025),
    ])
    disp += PP.blob_field(cb, blobs) * (torso * s)[:, None]
    for sd, sgn in (("L", 1), ("R", -1)):
        ua = member([21 if sd == "L" else 20])
        fa = member([12 if sd == "L" else 11])
        hand = member([9 if sd == "L" else 10] + list(range(64, 84) if sd == "L" else range(84, 104)))
        th = member([24 if sd == "L" else 23])
        sh = member([15 if sd == "L" else 16])
        disp += PP.capsule_inflate(co, H(f"upper_arm.{sd}"), T(f"upper_arm.{sd}"), [(0, 1.55), (0.4, 1.85), (1, 1.4)], 0.17 * s, ua)
        disp += PP.capsule_inflate(co, H(f"forearm.{sd}"), T(f"forearm.{sd}"), [(0, 1.35), (1, 1.15)], 0.11 * s, fa)
        disp += PP.capsule_inflate(co, H(f"hand.{sd}"), T(f"middle.03.{sd}"), [(0, 1.12), (1, 1.08)], 0.07 * s, hand)
        dth = PP.capsule_inflate(co, H(f"thigh.{sd}"), T(f"thigh.{sd}"), [(0, 1.6), (0.5, 1.45), (1, 1.2)], 0.24 * s, th)
        inner = ((co[:, 0] - H(f"thigh.{sd}")[0]) * sgn) < 0
        dth[inner, 0] *= 0.35
        disp += dth
        disp += PP.capsule_inflate(co, H(f"shin.{sd}"), T(f"shin.{sd}"), [(0, 1.32), (0.6, 1.28), (1, 1.08)], 0.12 * s, sh)
    set_co(me, co + disp)
    log("abyssal mass: max displacement", float(np.linalg.norm(disp, axis=1).max()))


def abyssal_gear(rig, body, col, cb, labels, L, s, suit_mat, names, w):
    import pilot_parts as PP
    from mathutils.bvhtree import BVHTree
    bpy.context.view_layer.update()
    dg = bpy.context.evaluated_depsgraph_get()
    bvh = BVHTree.FromObject(body, dg)
    metal = PP.mat_simple("PILOT_abyssal_metal", (0.03, 0.035, 0.033), rough=0.25, metal=0.6, coat=0.5)
    cable_m = PP.mat_simple("PILOT_abyssal_cable", (0.022, 0.024, 0.023), rough=0.42, metal=0.3, coat=0.15)
    glow = PP.mat_simple("PILOT_abyssal_glow", (0.02, 0.2, 0.12), rough=0.3, emission=((0.15, 1.0, 0.55), 3.0))
    hole = PP.mat_simple("PILOT_abyssal_hole", (0.003, 0.003, 0.003), rough=0.6)
    chest_z = 1.255 * s
    # chest port: a round nozzle normal to the chest surface
    hit = bvh.ray_cast(Vector((0, -2, chest_z)), Vector((0, 1, 0)))
    pc, pn = hit[0], hit[1]
    rings = [(-0.02, 0.062, 0), (0.0, 0.060, 0), (0.008, 0.056, 0), (0.022, 0.046, 0), (0.034, 0.041, 0),
             (0.040, 0.036, 0), (0.036, 0.028, 0), (0.010, 0.026, 0), (-0.030, 0.024, 0)]
    port = PP.lathe_ring("PILOT_abyssal_port", pc, tuple(pn), [(h * s, r * s, 0) for h, r, _ in rings], seg=48, col=col, mat=metal)
    port.data.materials.append(hole)
    nseg = 48
    for f in port.data.polygons:
        ring = f.vertices[0] // nseg
        if ring >= 6:
            f.material_index = 1
    sub = port.modifiers.new("Sub", "SUBSURF")
    sub.levels = 1
    sub.render_levels = 2
    me = bpy.data.meshes.new("PILOT_abyssal_port_glow")
    bm = bmesh.new()
    bmesh.ops.create_circle(bm, cap_ends=True, radius=0.02 * s, segments=24)
    bm.to_mesh(me)
    bm.free()
    g = bpy.data.objects.new("PILOT_abyssal_port_glow", me)
    col.objects.link(g)
    me.materials.append(glow)
    g.matrix_world = Matrix.Translation(pc - pn * 0.02 * s) @ pn.to_track_quat("Z", "Y").to_matrix().to_4x4()
    for o in (port, g):
        bone_rigid(o, rig, "chest")
    # the collar: coiled segmented cables round the neck base
    nb = Vector(L["neck_base"]) * s
    nb.z -= 0.02 * s

    def neck_radius(theta, zz):
        o = Vector((nb.x, nb.y, zz))
        d = Vector((math.cos(theta), math.sin(theta), 0))
        far = o + d * 0.4
        h2 = bvh.ray_cast(far, -d)
        return (h2[0] - o).length if h2[0] is not None else 0.12

    coils = []
    for k, (dz, rr) in enumerate(((-0.004, 0.019), (0.026, 0.016))):
        pts = []
        zz = nb.z + dz * s
        for i in range(41):
            th = 2 * math.pi * i / 40
            r = neck_radius(th, zz) - 0.006 * s + rr * s
            pts.append(Vector((nb.x + math.cos(th) * r, nb.y + math.sin(th) * r, zz + 0.004 * s * math.sin(th * 3))))
        t = PP.sweep_tube(f"PILOT_abyssal_collar.{k}", pts, rr * s, col, cable_m, ribs=0.12, rib_len=0.011 * s,
                          seg=16, cap=False, rib_sharp=3.0)
        coils.append(t)
    # the teal band at the throat (neck seal)
    zb = nb.z + 0.040 * s
    pts = []
    for i in range(41):
        th = 2 * math.pi * i / 40
        r = neck_radius(th, zb) + 0.002 * s
        pts.append(Vector((nb.x + math.cos(th) * r, nb.y + math.sin(th) * r, zb)))
    band = PP.sweep_tube("PILOT_abyssal_band", pts, 0.0045 * s, col, glow, cap=False, seg=10)

    def path(points, out):
        return [surface_point(bvh, Vector(p) * s, out) for p in points]

    cab = []
    for sgn in (1, -1):
        cab.append(path([(0.06 * sgn, -0.10, 1.40), (0.075 * sgn, -0.16, 1.34), (0.05 * sgn, -0.20, 1.29),
                         (0.025 * sgn, -0.20, 1.265)], 0.02 * s))
        cab.append(path([(0.13 * sgn, -0.04, 1.385), (0.19 * sgn, -0.02, 1.37), (0.23 * sgn, 0.02, 1.32),
                         (0.22 * sgn, 0.10, 1.22), (0.12 * sgn, 0.17, 1.15)], 0.02 * s))
        cab.append(path([(0.11 * sgn, -0.10, 1.37), (0.17 * sgn, -0.14, 1.30), (0.20 * sgn, -0.16, 1.18),
                         (0.22 * sgn, -0.10, 1.08), (0.21 * sgn, -0.02, 1.02)], 0.02 * s))
    for i, pts in enumerate(cab):
        PP.sweep_tube(f"PILOT_abyssal_cable.{i}", pts, (0.014 if i % 3 else 0.012) * s, col, cable_m, ribs=0.12,
                      rib_len=0.012 * s, seg=14, rib_sharp=3.0)
    for o in list(col.objects):
        if o.name.startswith(("PILOT_abyssal_collar", "PILOT_abyssal_band", "PILOT_abyssal_cable")):
            bone_rigid(o, rig, "chest")
    boot_m = PP.mat_simple("PILOT_abyssal_boot", (0.018, 0.02, 0.019), rough=0.3, metal=0.2, coat=0.5)
    co = get_co(body.data)
    for sd, sets in (("L", (14, 25) + tuple(range(46, 64))), ("R", (13, 26) + tuple(range(27, 46)))):
        sh = 15 if sd == "L" else 16
        sel = np.isin(labels, sets) | ((labels == sh) & (cb[:, 2] < 0.17))
        boot = PP.convex_boot(f"PILOT_abyssal_boot.{sd}", co, sel, col, boot_m, inflate=0.006 * s)
        boot.parent = rig
        copy_weights_nearest(boot, co, names, w, rig)


def hair_and_brows(pid, body, col, cb, labels, s, rng):
    import pilot_parts as PP
    from mathutils.bvhtree import BVHTree
    me = body.data
    bpy.context.view_layer.update()
    co = get_co(me)
    bvh = BVHTree.FromPolygons([tuple(v) for v in co], [tuple(p.vertices) for p in me.polygons])
    x, y, z = cb[:, 0], cb[:, 1], cb[:, 2]
    if pid == "vanguard":
        vanguard_hair(body, col, cb, labels, s, rng, bvh)
        brow_count, brow_len, brow_w = 520, 0.0092, 0.0036
    elif pid == "bell":
        bell_hair(body, col, cb, labels, s, rng, bvh)
        brow_count, brow_len, brow_w = 300, 0.0075, 0.0022
    elif pid == "seer":
        seer_hair(body, col, cb, labels, s, rng, bvh)
        brow_count, brow_len, brow_w = 520, 0.0085, 0.0034
    else:
        brow_count, brow_len, brow_w = 420, 0.0085, 0.0036
    # brows: an arch above each eye
    def brow_mask(tv):
        ok = np.ones(len(tv), dtype=bool)
        for j in range(3):
            v = tv[:, j]
            ax = np.abs(x[v])
            arch = 0.0045 if pid == "bell" else 0.0075
            zc = 1.5955 + arch * np.sin(np.clip((ax - 0.010) / 0.050, 0, 1) * np.pi * 0.9) - 0.004 * smooth01((ax - 0.05) / 0.012)
            ok &= (ax > 0.011) & (ax < 0.060) & (np.abs(z[v] - zc) < brow_w * (1 - 0.5 * smooth01((ax - 0.042) / 0.02))) & (y[v] < -0.095)
            ok &= np.isin(labels[v], (17,))
        return ok

    bp, bn, buv, btv, bbary = PP.surface_sampler(me, brow_mask, rng, brow_count * 2)

    def brow_dir(p, n):
        pb = p / s
        sx = np.sign(pb[0])
        inner = smooth01((0.022 - abs(pb[0])) / 0.012)
        d = np.array([sx * 1.0, 0.0, 0.15]) * (1 - inner) + np.array([sx * 0.35, 0.0, 1.0]) * inner
        d = d - n * (d @ n)
        return d / np.linalg.norm(d)

    blen = [brow_len * s * (0.7 + 0.5 * rng.random()) for _ in range(len(bp))]
    brows = PP.grow_strands(bp, bn, brow_dir, blen, 5, bvh, rng, lift=0.25, stiff=0.7, offset=0.0006 * s, noise=0.15)
    brad = [(0.00011 if pid in ("bell", "abyssal") else 0.00013) * s * (1 - 0.7 * np.linspace(0, 1, 5)) for _ in brows]
    # lashes along the upper lid margins
    margin = np.isin(labels, (2, 3)) & (np.abs(y) > 0)

    def lash_mask(tv):
        ok = np.ones(len(tv), dtype=bool)
        for j in range(3):
            v = tv[:, j]
            ex = np.where(x[v] > 0, 0.0329, -0.0329)
            q = np.c_[x[v] - ex, y[v] + 0.1218, z[v] - 1.5737]
            dist = np.linalg.norm(q, axis=1)
            elev = np.degrees(np.arctan2(q[:, 2], -q[:, 1]))
            ok &= (dist > 0.0118) & (dist < 0.0145) & (elev > 18) & (elev < 60) & (np.abs(q[:, 0]) < 0.0125)
        return ok

    lp, ln, luv, ltv, lbary = PP.surface_sampler(me, lash_mask, rng, {"abyssal": 120, "bell": 280}.get(pid, 200))

    def lash_dir(p, n):
        pb = p / s
        d = np.array([np.sign(pb[0]) * 0.25 * (abs(pb[0]) - 0.03) / 0.015, -1.0, 0.55])
        return d / np.linalg.norm(d)

    llen = [(0.006 if pid == "abyssal" else (0.0125 if pid == "bell" else 0.0085)) * s * (0.7 + 0.5 * rng.random()) for _ in range(len(lp))]
    lashes = PP.grow_strands(lp, ln, lash_dir, llen, 5, bvh, rng, lift=0.1, stiff=0.55, offset=0.0, noise=0.08)
    lrad = [0.00009 * s * (1 - 0.7 * np.linspace(0, 1, 5)) for _ in lashes]
    bcol = {"abyssal": (0.075, 0.062, 0.052), "bell": (0.30, 0.215, 0.12)}.get(pid, (0.012, 0.009, 0.007))
    lcol = (0.10, 0.08, 0.065) if pid == "abyssal" else (0.01, 0.008, 0.007)
    return [("brows", brows, brad, bn, btv, bbary, PP.mat_simple(f"PILOT_{pid}_brows", bcol, rough=0.45)),
            ("lashes", lashes, lrad, ln, ltv, lbary, PP.mat_simple(f"PILOT_{pid}_lashes", lcol, rough=0.4))]


def join_strips(body, rig, groups, cb, labels, names, w):
    """Join brow/lash ribbons into the body mesh: each ribbon vertex copies its root's base
    coordinate, face set and weights, so armature and expr_* keys carry them with the skin."""
    import pilot_parts as PP
    cb_list, lab_list = [cb], [labels]
    for gname, strands, rad, nrm, tv, bary, mat in groups:
        me, owner = PP.strips_from_strands(f"strips_{gname}", strands, rad, nrm)
        root_cb = (cb[tv] * bary[:, :, None]).sum(1)
        root_w = (w[tv] * bary[:, :, None]).sum(1)
        root_lab = labels[tv[np.arange(len(tv)), bary.argmax(1)]]
        vcb = root_cb[owner]
        PP.set_attr(me, "base_co", vcb, "FLOAT_VECTOR")
        o = bpy.data.objects.new(f"strips_{gname}", me)
        body.users_collection[0].objects.link(o)
        me.materials.append(mat)
        for j, n in enumerate(names):
            vals = root_w[owner, j]
            idx = np.nonzero(vals > 0.001)[0]
            if len(idx):
                vg = o.vertex_groups.new(name=n)
                for i in idx.tolist():
                    vg.add([i], float(vals[i]), "REPLACE")
        cb_list.append(vcb)
        lab_list.append(root_lab[owner])
        for p in me.polygons:
            p.use_smooth = True
        with bpy.context.temp_override(active_object=body, object=body, selected_objects=[body, o],
                                       selected_editable_objects=[body, o]):
            bpy.ops.object.join()
    return np.concatenate(cb_list, 0), np.concatenate(lab_list, 0)


def save_pilot(pid: str, col, save_dir: Path) -> None:
    """Atomic: written to a temp file in the same folder, then renamed over pilot_<id>.blend, so a
    shot loading the pilot meanwhile never sees a half-written file. The previous file is copied to
    pilot_<id>.blend1 first (the old file stays in place until the rename)."""
    import os
    import shutil
    save_dir.mkdir(parents=True, exist_ok=True)
    path = save_dir / f"pilot_{pid}.blend"
    tmp = save_dir / f".pilot_{pid}.saving.blend"
    # keep only this pilot's data
    for o in list(bpy.data.objects):
        if o.name not in col.all_objects:
            bpy.data.objects.remove(o)
    bpy.data.orphans_purge(do_local_ids=True, do_linked_ids=True, do_recursive=True)
    for stale in (tmp, Path(str(tmp) + "1")):
        if stale.exists():
            stale.unlink()
    bpy.ops.wm.save_as_mainfile(filepath=str(tmp), compress=True, check_existing=False, copy=True)
    if path.exists():
        shutil.copy2(path, Path(str(path) + "1"))
    os.replace(tmp, path)
    log("saved", path, f"{path.stat().st_size / 1e6:.1f} MB")


def main():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    pid = argv[argv.index("--pilot") + 1] if "--pilot" in argv else "all"
    # --publish writes pilots/pilot_<id>.blend (what load_pilot() picks up); otherwise a dev copy
    if "--no-save" in argv:
        save_dir = None
    elif "--publish" in argv:
        save_dir = HERE
    else:
        save_dir = Path(argv[argv.index("--save-dir") + 1]) if "--save-dir" in argv else Path("/home/james/gwrev-render/pilots/dev")
    for p in (("vanguard", "abyssal") if pid == "all" else (pid,)):
        build(p, save_dir=save_dir)


if __name__ == "__main__":
    main()
