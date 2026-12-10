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
    topology (and face sets), so vertex i is the same anatomical point on both."""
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


def hairline_mask(cb: np.ndarray, labels: np.ndarray, recede: float = 0.0) -> np.ndarray:
    """Scalp (hair-bearing) mask on the base head, 0..1."""
    x, y, z = cb[:, 0], cb[:, 1], cb[:, 2]
    zt_side = np.interp(y, [-0.14, -0.11, -0.085, -0.06, -0.035, 0.0, 0.03, 0.06, 0.10],
                        [1.650, 1.646, 1.628, 1.590, 1.585, 1.560, 1.530, 1.508, 1.500])
    zt_mid = np.interp(y, [-0.14, -0.11, -0.08, 0.0], [1.648, 1.646, 1.640, 1.560])
    k = smooth01((np.abs(x) - 0.035) / 0.03)
    zt = zt_mid * (1 - k) + zt_side * k + recede
    zt += 0.004 * np.sin(x * 140.0) + 0.0025 * np.sin(x * 330.0 + 1.0)   # an irregular hairline
    m = smooth01((z - zt) / 0.006 + 0.5)
    m *= np.isin(labels, (17,)).astype(float)
    return m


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
        # female geometry; masks stay in the male base's coordinates (identical topology)
        s = spec["height"] / FEMALE_H
        l0f, hif = load_base(2, "GEO-body_female_realistic")
        L = transfer_landmarks(L, l0, l0f)
        for sd, sg in (("L", 1), ("R", -1)):
            L[f"eye.{sd}"] = Vector((FEMALE_EYE[0] * sg, FEMALE_EYE[1], FEMALE_EYE[2]))
        geom = get_co(hif)
        bpy.data.meshes.remove(hi)
        hi = hif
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
    else:
        cw = PP.sculpt_head(cb, labels, PP.VANGUARD_FACE)
        cw = cw + PP.face_grooves(cb, PP.VANGUARD_GROOVES) * np.isin(labels, PP.HEAD_SETS)[:, None]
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
    PP.set_attr(me, "m_scalp", hairline_mask(cb, labels) if pid != "abyssal" else np.zeros(len(cb)))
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
        skin = PP.mat_skin(f"PILOT_{pid}_skin", tone=(0.25, 0.155, 0.105), red=(0.29, 0.11, 0.08), beard=0.4)
        suit = PP.mat_suit(f"PILOT_{pid}_suit")
    elif pid == "bell":
        skin = PP.mat_skin(f"PILOT_{pid}_skin", tone=(0.40, 0.29, 0.235), red=(0.43, 0.21, 0.18), scar=False,
                           scalp_col=(0.50, 0.40, 0.24))
        suit = PP.mat_suit(f"PILOT_{pid}_suit")     # unused (no suit faces); kept so slot indices match
    elif pid == "seer":
        skin = PP.mat_skin(f"PILOT_{pid}_skin", tone=(0.29, 0.20, 0.155), red=(0.33, 0.14, 0.11), scar=False)
        suit = PP.mat_suit(f"PILOT_{pid}_suit", fabric=(0.010, 0.010, 0.013), armour=(0.018, 0.017, 0.024),
                           accent=(0.10, 0.03, 0.18), armour_rough=0.3, metal=0.25,
                           seam_emit=((0.55, 0.16, 1.0), 6.0))
    else:
        skin = PP.mat_skin(f"PILOT_{pid}_skin", tone=(0.33, 0.265, 0.195), red=(0.36, 0.19, 0.14), pale=True, scar=False)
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
        em = PP.mat_eye(f"PILOT_{pid}_eye", iris=(0.10, 0.14, 0.16), iris2=(0.20, 0.22, 0.20))
    elif pid == "seer":
        em = PP.mat_eye(f"PILOT_{pid}_eye", iris=(0.03, 0.022, 0.018), iris2=(0.09, 0.06, 0.04))
    else:
        em = PP.mat_eye(f"PILOT_{pid}_eye", iris=(0.05, 0.045, 0.04), iris2=(0.11, 0.095, 0.075), sclera=(0.70, 0.64, 0.56))
    cm = PP.mat_cornea(f"PILOT_{pid}_cornea")
    for sd in ("L", "R"):
        eb = rig.data.bones[f"eye.{sd}"]
        er = 0.0119 * s * (1.07 if pid == "abyssal" else 1.0)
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
            "bell": {"contemplative": 0.1},
            "seer": {"brow_down": 0.3}}[pid]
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
        pin.add([i], float(smooth01(np.array([(z_ - z_hip) / (0.08 * s)]))[0]), "REPLACE")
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
        bump = (np.sin(x * 23 + ph[0]) * np.sin(y * 17 + ph[1]) + 0.6 * np.sin(x * 41 + y * 29 + ph[2])) / 1.6
        # the upper layer rides at the surface with soft air pockets; the under layer sits just beneath
        return wz + 0.003 * s - 0.009 * s * bottom + 0.006 * s * bump

    def accel(X, V):
        A = np.zeros_like(X)
        A[:, 2] = -9.8
        lz = layer(X)
        under = X[:, 2] < lz
        A[under, 2] += 9.8 + 120.0 * (lz[under] - X[under, 2]) - 6.0 * V[under, 2]
        wet = X[:, 2] < wz + 0.01 * s
        A[wet, 0] += 0.8 * np.sign(X[wet, 0])          # the hem drifts outward on the surface
        A[wet, 1] -= 0.25
        return A

    def damp(X):
        return np.where(X[:, 2] < wz, 0.90, 0.985)

    st, sh, bd = SIM.edges_grid(nr, na)
    cons = [(st, 1.0, 0.35), (sh, 0.5, 0.2), (bd, 0.06, 0.02)]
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


def bell_hair(body, col, cb, labels, s, rng, bvh):
    """Waist-length pale-blonde hair, parted in the middle, falling straight past her shoulders and
    framing the face (the approved portrait). Two grooms on the head bone, both simulated:
      "normal": guides combed from the centre part, then settled under gravity against the body and
                the gown (so the ends lie down the gown instead of flicking out);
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
    hair_m = PP.mat_hair("PILOT_bell_hair", melanin=0.12, redness=0.22, rough=0.27, color=(0.66, 0.56, 0.37))
    head = rig.data.bones["head"]
    hc = np.array(head.head_local) + np.array([0, -0.005, 0.06]) * s
    n_g, npt = (160, 18) if FAST else (460, 24)
    n_h = 6000 if FAST else 52000
    gp, gn, _guv, _gtv, _gb = PP.surface_sampler(me, lambda tv: (scalp[tv] > 0.5).all(1), rng, n_g)
    hp, hn, huv, _htv, _hb = PP.surface_sampler(me, lambda tv: (scalp[tv] > 0.35).all(1), rng, n_h)

    def comb(p, n):
        rel = p - hc
        side = np.sign(rel[0]) if abs(rel[0]) > 0.0015 * s else (1.0 if rng.random() < 0.5 else -1.0)
        if rel[1] < -0.02 * s:            # front: off the centre part, over the temples, down past the cheeks
            d = np.array([side * 0.85, -0.10, -0.55])
        elif rel[1] < 0.03 * s:
            d = np.array([side * 0.55, 0.20, -0.80])
        else:                              # back: down her back
            d = np.array([side * 0.20, 0.45, -0.85])
        d = d - n * (d @ n) * 0.85
        return d / np.linalg.norm(d)

    glen = np.array([(0.70 + 0.05 * rng.random()) * s for _ in range(n_g)])
    for i, p in enumerate(gp):            # the front locks are a little shorter (they fall over the chest)
        if (p - hc)[1] < -0.02 * s:
            glen[i] *= 0.88
    g0 = np.array(PP.grow_strands([np.array(p) for p in gp], gn, comb, list(glen), npt, bvh_rest, rng, lift=0.10,
                                  stiff=0.6, offset=0.0016 * s, noise=0.04, gravity_ramp=3.0))
    u = np.linspace(0, 1, npt)
    anchor = np.clip(0.6 * (1 - u / 0.22), 0, None)       # the part and the crown keep their comb
    off = (0.0016 + 0.0035 * u)[None, :] * s * np.ones((n_g, 1))

    def grav(P, V):
        A = np.zeros_like(P)
        A[..., 2] = -9.8
        return A

    side0 = np.sign(g0[:, 3, 0] + 1e-9)

    def frame_face(P):
        # groom guide: in front of the ears the hair is kept beside the face (framing it, as in the
        # portrait), never hanging across it: a minimum |x| that opens below the hairline
        pb = P / s
        zb, yb = pb[..., 2], pb[..., 1]
        xmin = np.interp(zb, [1.44, 1.47, 1.56, 1.60, 1.635], [0.0, 0.074, 0.076, 0.062, 0.0]) * smooth01((-0.03 - yb) / 0.02)
        ax = np.abs(pb[..., 0])
        bad = (ax < xmin) & (xmin > 0)
        P[..., 0] = np.where(bad, side0[:, None] * xmin * s, P[..., 0])

    G = SIM.sim_strands(g0, 40 if FAST else 150, grav, bvh=bvh_rest, offset=off, pin=2, anchor=anchor, smooth=0.12,
                        damping=0.9, post_fn=frame_face)
    log("bell hair: normal groom simulated", G.shape)
    kids = SIM.children(G, gp, hp, rng, clump_root=0.0, clump_tip=0.3, k_near=3, frizz=0.0006 * s, length_var=0.06)
    _push_out(kids, bvh_rest, 0.0012 * s, upto=0.6)
    # flyaways and fine hairline hairs soften the edge of the scalp
    n_f = 600 if FAST else 3500
    fp, fn_, fuv, _ftv, _fb = PP.surface_sampler(me, lambda tv: ((scalp[tv] > 0.12) & (scalp[tv] < 0.75)).all(1), rng, n_f)
    flens = [(0.012 + 0.03 * rng.random()) * s for _ in range(n_f)]
    fly = PP.grow_strands([np.array(p) for p in fp], fn_, comb, flens, 6, bvh, rng, lift=0.15, stiff=0.6,
                          offset=0.0008 * s, noise=0.12)
    strands = list(kids) + list(fly)
    radii = [0.00006 * s * (1 - 0.5 * u)] * len(kids) + [0.00004 * s * (1 - 0.6 * np.linspace(0, 1, 6))] * len(fly)
    a = PP.make_hair_object("PILOT_bell_hair", strands, radii, np.concatenate([huv, fuv]), body, col, hair_m)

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
    F0 = SIM.flow_strands(gw, flen, npt, nw, layer, hcw, away, curl_amp=2.4, seed=17, scale=0.32, settle=0.22)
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
    Fw = SIM.sim_strands(F0, 40 if FAST else 120, water, bvh=bvh_w, offset=offw, pin=2, smooth=0.05, damping=0.85)
    log("bell hair: float groom simulated; z range", float(Fw[:, 8:, 2].min()), float(Fw[:, 8:, 2].max()))
    hw = _xf(to_w, hp)
    kw = SIM.children(Fw, gw, hw, rng, clump_root=0.15, clump_tip=0.9, k_near=2, frizz=0.0002 * s, length_var=0.05,
                      clump_pow=0.5)
    _push_out(kw, bvh_w, 0.0012 * s, upto=0.35)
    fan = _xf(to_r, kw)
    wet_m = PP.mat_hair("PILOT_bell_hair_wet", melanin=0.17, redness=0.24, rough=0.14, color=(0.50, 0.41, 0.25))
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
    """Slim collar, boots, and the blindfold: a cloth band at eye level, knotted at the back with two
    tails, on the head bone (hidden by default). Its material burns a single violet eye through the
    cloth; set_blindfold(rig, glow=0..1) drives it."""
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
    # blindfold band
    me_b = body.data
    bvh = BVHTree.FromPolygons([tuple(v) for v in co], [tuple(p.vertices) for p in me_b.polygons])
    eye_z = rig.data.bones["eye.L"].head_local.z
    hcen = Vector((0.0, rig.data.bones["eye.L"].head_local.y + 0.085 * s, eye_z))
    na, nv = 72, 7
    half_h = 0.021 * s
    # the band bridges the eye sockets: per angle, the largest head radius across its height
    hits = np.zeros((nv, na + 1))
    for j in range(nv):
        vz = -half_h * 1.3 + 2.6 * half_h * j / (nv - 1)
        for i in range(na + 1):
            a = 2 * math.pi * i / na + math.pi / 2          # i = na/2 is the front (-Y)
            d = Vector((math.cos(a), math.sin(a), 0.0))
            o = hcen + Vector((0, 0, vz))
            hit = bvh.ray_cast(o + d * 0.3, -d)
            hits[j, i] = (hit[0] - o).length if hit[0] is not None else 0.09
    rad = hits.max(0)
    for _ in range(4):
        rad = np.maximum(rad, 0.5 * rad + 0.25 * (np.roll(rad, 1) + np.roll(rad, -1)))
    verts, uvs = [], []
    for j in range(nv):
        vz = -half_h + 2 * half_h * j / (nv - 1)
        for i in range(na + 1):
            a = 2 * math.pi * i / na + math.pi / 2
            d = Vector((math.cos(a), math.sin(a), 0.0))
            o = hcen + Vector((0, 0, vz))
            bulge = 0.0025 * s * (1 - (vz / half_h) ** 2)
            verts.append(tuple(o + d * (rad[i] + 0.0035 * s + bulge)))
            uvs.append((i / na, j / (nv - 1)))
    faces = []
    for j in range(nv - 1):
        for i in range(na):
            a_ = j * (na + 1) + i
            faces.append((a_, a_ + 1, a_ + 1 + na + 1, a_ + na + 1))
    me = bpy.data.meshes.new("PILOT_seer_blindfold")
    me.from_pydata(verts, [], faces)
    uvl = me.uv_layers.new(name="UVMap")
    lv = np.empty(len(me.loops), dtype=np.int64)
    me.loops.foreach_get("vertex_index", lv)
    uvl.data.foreach_set("uv", np.array(uvs)[lv].ravel())
    bf_m = PP.mat_blindfold("PILOT_seer_blindfold_mat")
    bf = PP.make_obj("PILOT_seer_blindfold", me, col, bf_m)
    so = bf.modifiers.new("Thick", "SOLIDIFY")
    so.thickness = 0.0015
    so.offset = 1.0
    sb = bf.modifiers.new("Sub", "SUBSURF")
    sb.levels = 1
    sb.render_levels = 2
    # knot and tails at the back of the head
    back = hcen + Vector((0, 0.0, 0.0))
    hit = bvh.ray_cast(hcen + Vector((0, 0.3, 0)), Vector((0, -1, 0)))
    kp = (hit[0] if hit[0] is not None else hcen + Vector((0, 0.09 * s, 0))) + Vector((0, 0.012 * s, 0))
    knot = PP.sweep_tube("PILOT_seer_blindfold_knot", [kp + Vector((-0.012 * s, 0, 0)), kp + Vector((0, 0.006 * s, 0.003 * s)),
                                                       kp + Vector((0.012 * s, 0, 0))], 0.009 * s, col, bf_m, seg=12)
    tails = []
    for sg in (1, -1):
        pts = [kp, kp + Vector((0.012 * sg, 0.02, -0.05)) * 1.0, kp + Vector((0.02 * sg, 0.035, -0.12)),
               kp + Vector((0.025 * sg, 0.045, -0.19))]
        tv, tf = [], []
        for j, p in enumerate(pts):
            wdt = 0.016 * s * (1 - 0.25 * j / (len(pts) - 1))
            tv += [tuple(p + Vector((wdt, 0, 0))), tuple(p - Vector((wdt, 0, 0)))]
        for j in range(len(pts) - 1):
            tf.append((2 * j, 2 * j + 1, 2 * j + 3, 2 * j + 2))
        tme = bpy.data.meshes.new(f"PILOT_seer_blindfold_tail.{'L' if sg > 0 else 'R'}")
        tme.from_pydata(tv, [], tf)
        to = PP.make_obj(tme.name, tme, col, bf_m)
        tso = to.modifiers.new("Thick", "SOLIDIFY")
        tso.thickness = 0.0015
        tsb = to.modifiers.new("Sub", "SUBSURF")
        tsb.levels = 2
        tsb.render_levels = 2
        tails.append(to)
    bpy.context.view_layer.update()
    for o in [bf, knot] + tails:
        PP.bone_parent_keep(o, rig, "head")
        o.hide_render = True
        o.hide_viewport = True


def seer_hair(body, col, cb, labels, s, rng, bvh):
    """Dark hair combed back flat to a tie at the nape, then a long braid down her back. Scalp hair is
    on the head bone; the braid is skinned head -> neck -> chest so it follows turns without
    swinging through her back."""
    import pilot_parts as PP
    me = body.data
    rig = body.parent
    scalp = hairline_mask(cb, labels, recede=-0.002)
    hair_m = PP.mat_hair("PILOT_seer_hair", melanin=0.96, redness=0.1, rough=0.33, color=(0.012, 0.010, 0.009))
    head = rig.data.bones["head"]
    hc = np.array(head.head_local) + np.array([0, -0.005, 0.06]) * s
    hit = bvh.ray_cast(Vector((0.0, 0.4, float(hc[2] - 0.075 * s))), Vector((0, -1, 0)))
    tie = np.array(hit[0]) + np.array([0, 0.012 * s, 0]) if hit[0] is not None else hc + np.array([0, 0.09, -0.07]) * s
    n_h, npt = 30000, 10
    hp, hn, huv, htv, hb = PP.surface_sampler(me, lambda tv: (scalp[tv] > 0.45).all(1), rng, n_h)
    strands, radii = [], []
    u = np.linspace(0, 1, npt)
    for i in range(n_h):
        p0 = hp[i]
        n = hn[i]
        pts = [p0.copy()]
        dist = np.linalg.norm(tie - p0)
        L_ = dist * (1.05 + 0.1 * rng.random())
        step = L_ / (npt - 1)
        p = p0.copy()
        for k in range(1, npt):
            d = tie - p
            d = d / max(np.linalg.norm(d), 1e-6)
            front = float(smooth01(np.array([(hc[1] - p[1]) / (0.05 * s)]))[0])
            d = d + np.array([0.0, 0.6, 1.4]) * front          # go up over the crown, never down the face
            d = d / max(np.linalg.norm(d), 1e-6)
            hq = bvh.find_nearest(Vector(p))
            if hq[0] is not None:
                nn = np.array(hq[1])
                d = d - nn * (d @ nn) * 0.9
                d /= max(np.linalg.norm(d), 1e-6)
            p = p + d * step
            hq = bvh.find_nearest(Vector(p))
            if hq[0] is not None:
                q, nn, _ii, _dd = hq
                hgt = (p - np.array(q)) @ np.array(nn)
                need = 0.0012 * s * (1 + 1.5 * u[k])
                if hgt < need:
                    p = p + np.array(nn) * (need - hgt)
            pts.append(p.copy())
        pts = np.array(pts)
        pts[-1] = pts[-1] * 0.6 + tie * 0.4
        pts += rng.normal(0, 0.0006 * s, pts.shape) * u[:, None]
        pts[0] = p0
        strands.append(pts)
        radii.append(0.00007 * s * (1 - 0.4 * u))
    hair = PP.make_hair_object("PILOT_seer_hair", strands, radii, huv, body, col, hair_m)
    hair.modifiers.clear()
    bpy.context.view_layer.update()
    PP.bone_parent_keep(hair, rig, "head")
    # the braid: three tubes twisted around a path that hangs down her back, plus a tie
    co = get_co(me)
    from mathutils.bvhtree import BVHTree
    bvh_b = BVHTree.FromPolygons([tuple(v) for v in co], [tuple(p.vertices) for p in me.polygons])
    axis = [Vector(tie)]
    for k in range(1, 14):
        p = Vector(tie) + Vector((0, 0.01 * s, -0.035 * s * k))
        hq = bvh_b.find_nearest(p)
        if hq[0] is not None:
            p = hq[0] + hq[1] * 0.017 * s
        axis.append(p)
    braid_m = hair_m
    braid_parts = []
    for strand in range(3):
        pts = []
        tot = len(axis)
        for j in range(tot - 1):
            for t in np.linspace(0, 1, 6, endpoint=False):
                c = axis[j].lerp(axis[j + 1], t)
                f = (j + t) / (tot - 1)
                ph = 2 * math.pi * strand / 3 + f * 26.0
                rad = 0.008 * s * (1 - 0.45 * f)
                tng = (axis[j + 1] - axis[j]).normalized()
                side = tng.cross(Vector((0, 1, 0))).normalized()
                fwd = side.cross(tng).normalized()
                pts.append(c + side * math.cos(ph) * rad + fwd * math.sin(ph) * rad * 0.6)
        tube = PP.sweep_tube(f"PILOT_seer_braid.{strand}", pts, 0.0075 * s, col, braid_m, seg=10, taper=(1.0, 0.55),
                             ribs=0.08, rib_len=0.012 * s)
        braid_parts.append(tube)
    tie_obj = PP.sweep_tube("PILOT_seer_braid_tie", [Vector(tie) + Vector((0, 0, 0.004 * s)), Vector(tie) - Vector((0, 0, 0.004 * s))],
                            0.012 * s, col, PP.mat_simple("PILOT_seer_tie", (0.06, 0.02, 0.10), rough=0.4), seg=16)
    braid_parts.append(tie_obj)
    # skin: head at the tie, blending to neck then chest down the braid
    zt = float(tie[2])
    for o in braid_parts:
        bco = get_co(o.data)
        for vg in list(o.vertex_groups):
            o.vertex_groups.remove(vg)
        gh, gn_, gc = o.vertex_groups.new(name="head"), o.vertex_groups.new(name="neck"), o.vertex_groups.new(name="chest")
        for i, v in enumerate(bco):
            f = float(np.clip((zt - v[2]) / (0.40 * s), 0, 1))
            wh = max(0.0, 1 - 3 * f)
            wc = min(1.0, max(0.0, (f - 0.15) / 0.5))
            wn = max(0.0, 1 - wh - wc)
            gh.add([i], wh, "REPLACE")
            gn_.add([i], wn, "REPLACE")
            gc.add([i], wc, "REPLACE")
        o.parent = rig
        mod = o.modifiers.new("Armature", "ARMATURE")
        mod.object = rig
        j = o.modifiers.find("Armature")
        if j > 0:
            o.modifiers.move(j, 0)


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
        hair_m = PP.mat_hair("PILOT_vanguard_hair", melanin=0.98, redness=0.06, rough=0.4, color=(0.014, 0.011, 0.009))
        scalp = hairline_mask(cb, labels)
        crown = np.array([0.0, 0.035, 1.682])

        def comb(p, n):
            pb = p / s
            top = smooth01((pb[2] - 1.615) / 0.03)
            front = smooth01((-pb[1] - 0.07) / 0.03)
            part = 0.028
            if pb[0] < part:
                sweep = np.array([-0.75, -0.45, -0.15])          # over to the character's right
            else:
                sweep = np.array([0.6, -0.15, -0.35])            # short side of the part
            fringe = np.array([-0.35, -0.55, -0.75])              # tumbling over the forehead
            down = np.array([0.0, 0.35, -1.0]) if pb[1] > -0.02 else np.array([0.15 * np.sign(pb[0]), -0.1, -1.0])
            lock = 1.0 if math.sin(pb[0] * 260.0 + pb[2] * 90.0) > 0.2 else 0.0   # only some locks fall forward
            d = down * (1 - top) + (sweep * (1 - front * lock) + fringe * front * lock) * top
            d = d - n * (d @ n)
            return d / max(np.linalg.norm(d), 1e-6)

        n_guides = 380
        pts, nrm, uvs, _tv, _b = PP.surface_sampler(me, lambda tv: (scalp[tv] > 0.6).all(1), rng, n_guides)
        lens = []
        for p in pts:
            pb = p / s
            top = smooth01((pb[2] - 1.60) / 0.05)
            front = smooth01((-pb[1] - 0.04) / 0.05)
            L_ = 0.017 + 0.030 * top + 0.022 * top * front
            lens.append(L_ * s * (0.8 + 0.4 * rng.random()))
        lift_fn = None
        guides = PP.grow_strands(pts, nrm, comb, lens, 8, bvh, rng, lift=0.18, stiff=0.5, offset=0.0010 * s, noise=0.12)
        n_hair = 70000
        hp, hn, huv, _tv, _b = PP.surface_sampler(me, lambda tv: (scalp[tv] > 0.5).all(1), rng, n_hair)
        from mathutils.kdtree import KDTree
        kd = KDTree(len(pts))
        for i, p in enumerate(pts):
            kd.insert(p, i)
        kd.balance()
        strands, radii = [], []
        u = np.linspace(0, 1, 8)
        for i in range(n_hair):
            _c, gi, _d = kd.find(hp[i])
            g = guides[gi]
            clump = 0.3 + 0.3 * rng.random()
            sc = 0.75 + 0.5 * rng.random()
            shape = (g - g[0]) * sc
            own = hp[i] + shape
            tipward = (g[0] + shape) * (clump * u[:, None] ** 1.5) + own * (1 - clump * u[:, None] ** 1.5)
            tipward += rng.normal(0, 0.0008 * s, (8, 3)) * u[:, None]
            tipward[0] = hp[i]
            # keep off the scalp
            for k in range(1, 8):
                hit = bvh.find_nearest(Vector(tipward[k]))
                if hit[0] is not None:
                    q, nn, _ii, _dd = hit
                    hgt = (tipward[k] - np.array(q)) @ np.array(nn)
                    need = 0.0010 * s * (1 + 1.2 * u[k])
                    if hgt < need:
                        tipward[k] += np.array(nn) * (need - hgt)
            strands.append(tipward)
            radii.append(0.00008 * s * (1 - 0.45 * u))
        hair = PP.make_hair_object("PILOT_vanguard_hair", strands, radii, huv, body, col, hair_m)
        hair.modifiers.clear()
        bpy.context.view_layer.update()
        PP.bone_parent_keep(hair, body.parent, "head")
        brow_m = PP.mat_hair("PILOT_vanguard_brows", rough=0.38, color=(0.012, 0.009, 0.007))
        brow_count, brow_len, brow_w = 650, 0.0105, 0.0042
    elif pid == "bell":
        bell_hair(body, col, cb, labels, s, rng, bvh)
        brow_count, brow_len, brow_w = 300, 0.0075, 0.0022
    elif pid == "seer":
        seer_hair(body, col, cb, labels, s, rng, bvh)
        brow_count, brow_len, brow_w = 520, 0.0085, 0.0034
    else:
        brow_m = PP.mat_hair("PILOT_abyssal_brows", rough=0.4, color=(0.10, 0.085, 0.07))
        brow_count, brow_len, brow_w = 330, 0.008, 0.0036
    # brows: an arch above each eye
    def brow_mask(tv):
        ok = np.ones(len(tv), dtype=bool)
        for j in range(3):
            v = tv[:, j]
            ax = np.abs(x[v])
            arch = 0.0105 if pid == "bell" else 0.0075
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
    brad = [(0.00011 if pid == "bell" else 0.00016) * s * (1 - 0.7 * np.linspace(0, 1, 5)) for _ in brows]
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
    bcol = {"abyssal": (0.06, 0.05, 0.042), "bell": (0.42, 0.31, 0.17)}.get(pid, (0.012, 0.009, 0.007))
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
    save_dir.mkdir(parents=True, exist_ok=True)
    path = save_dir / f"pilot_{pid}.blend"
    # keep only this pilot's data
    for o in list(bpy.data.objects):
        if o.name not in col.all_objects:
            bpy.data.objects.remove(o)
    bpy.data.orphans_purge(do_local_ids=True, do_linked_ids=True, do_recursive=True)
    bpy.ops.wm.save_as_mainfile(filepath=str(path), compress=True, check_existing=False)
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
