"""Model, rig and animate the Abyssal, the third fighter, from one scripted Blender source.

Run with Blender 5.2.0 from the repository root:
  blender --background --factory-startup --python art/source/blender/abyssal_model_v1.py
  blender ... --python art/source/blender/abyssal_model_v1.py -- --stills --no-save
  blender ... --python art/source/blender/abyssal_model_v1.py -- --poses idle,bud --no-save
  blender ... --python art/source/blender/abyssal_model_v1.py -- --check --clips reel --no-save
  blender ... --python art/source/blender/abyssal_model_v1.py -- --export-glb --no-save

Design: art/reference/abyssal/README.md (concept Abyssal B). An armoured cephalopod
war-machine that hunts mantle-first: a long arrowhead mantle with two swept fins, a
cluster of sea-green eyes where the mantle meets the arm crown, two long whip arms
ending in barbed hook-clubs, six shorter armoured tentacles trailing behind and three
teal jet nozzles round the crown.

Construction: rigid plates on smoothly skinned cores. The mantle is three overlapping
armour segments that step out like stacked cones, crest-etched on the flanks, ending in
a harpoon head: the two fins (with a dihedral, so they read from the game camera's low
side view) plus fixed dorsal and ventral barbs. Each tentacle and whip is a continuous
core lofted along its bone chain and weighted across the joints, carrying one rigid
armour sleeve per bone. The whip arms telescope: during the Reel each whip bone slides
out along its parent (`_reach.L` / `_reach.R`, baked as bone translation), opening the
sleeves and stretching the core between them. Chains are posed with a curve-following
solver (`follow`): each bone aims at the point on a body-space curve one bone length on.
The game counts every fighter against one triangle budget, so parts carry no subdivision
and the mesh stays under about 16,000 triangles.

Shared machinery lives in gw_rig_common.py. Nothing in this file is loaded by the game.
"""

from __future__ import annotations

import math
import sys
from pathlib import Path
from typing import Callable, Dict, Iterable, List, Optional, Sequence, Tuple

import bpy
from mathutils import Euler, Matrix, Vector
from mathutils.bvhtree import BVHTree

sys.path.insert(0, str(Path(__file__).resolve().parent))
import gw_rig_common as common  # noqa: E402  (the shared module sits beside this script)
from gw_rig_common import (  # noqa: E402
    FRONT, UP, BoneSpec, Clip, Key, Pose, Projector, S, Sec, Shot, Vec3,
    add_pose, apply_outlines, bezier, build_materials, chain_loft, clear_scene,
    clip_poses, export_glb, loft, merged, mirrored, parse_args, part_from_data, place_camera,
    plate, render_to, sculpt_sphere, setup_scene, sweep, write_metrics,
)


ASSET_ID = "abyssal_model_v1"
EXPECTED_BLENDER_VERSION = (5, 2, 0)

SCRIPT_PATH = Path(__file__).resolve()
REPO_ROOT = SCRIPT_PATH.parents[3]
SOURCE_BLEND_PATH = SCRIPT_PATH.with_suffix(".blend")
REVIEW_DIR = REPO_ROOT / "art" / "review" / ASSET_ID
STILLS_DIR = REVIEW_DIR / "stills"
POSES_DIR = REVIEW_DIR / "poses"
CLIPS_DIR = REVIEW_DIR / "clips"
METRICS_PATH = REVIEW_DIR / f"{ASSET_ID}.metrics.json"
CLIPPING_PATH = REVIEW_DIR / f"{ASSET_ID}.clipping.json"
# Real-time asset: loaded lazily by the experimental 3D fighter renderer and the workshop.
GLB_PATH = REPO_ROOT / "apps" / "game-web" / "src" / "view" / "fighter3d" / "generated" / "abyssal-v1.glb"
FX_EVENTS_PATH = GLB_PATH.with_name("abyssal-v1.fx.json")
# The other rigged fighters, imported read-only for the size comparison.
OTHER_FIGHTERS = (("Vanguard", "vanguard-v2.glb", "VG_idle"), ("Hollow", "duelist-v1.glb", "DU_idle"))


# --------------------------------------------------------------------------------------
# Materials (review colours; the game recolours every role per palette)
# --------------------------------------------------------------------------------------

# Roles follow Vanguard's ten so the game's cel shader and palettes carry over:
# armor = gunmetal mantle plate, armor_dark = blackened steel (head, crown, sleeves),
# undersuit = the dark cores between the sleeves, steel = hooks, barbs and blade edges,
# steel_dark = nozzles and eye bezels, trim = the etched crest lines, glow = seams between
# plates, eye = the eye cluster, energy / energy_halo = the jet cores.
PALETTE = {
    "armor": {"base": "#59636e", "metallic": 0.6, "roughness": 0.32},
    "armor_dark": {"base": "#2c323a", "metallic": 0.55, "roughness": 0.42},
    "undersuit": {"base": "#141b1f", "metallic": 0.1, "roughness": 0.6},
    "glow": {"base": "#2cf0b0", "emission": "#2cf0b0", "strength": 3.0},
    "eye": {"base": "#62ffc6", "emission": "#62ffc6", "strength": 2.0, "roughness": 0.05},
    "trim": {"base": "#a3b8b6", "metallic": 0.6, "roughness": 0.3},
    "steel": {"base": "#aab3bb", "metallic": 0.85, "roughness": 0.25},
    "steel_dark": {"base": "#383f48", "metallic": 0.6, "roughness": 0.4},
    "energy": {"base": "#7dffdc", "emission": "#3df5c0", "strength": 3.2},
    "energy_halo": {"base": "#12b88e", "emission": "#12b88e", "strength": 2.0, "alpha": 0.35},
}


# --------------------------------------------------------------------------------------
# Skeleton
# --------------------------------------------------------------------------------------

# The rest pose lies level, mantle pointing at the opponent (-Y), dorsal side up (+Z),
# its left toward +X, with the eye cluster on the game's 1.0 m aim pivot. Every clip
# tilts it. Body space: x to its left, s forward along the mantle, h dorsal, from the
# eye cluster.
PIVOT_Z = 1.0
PIVOT = Vector((0.0, 0.0, PIVOT_Z))
# Parts are built in design metres, then the whole squid shrinks about the pivot by this
# factor (`rescale`) to match the Hollow's presence; posing curves scale with it.
SCALE = 0.9


def scaled(point: Vector) -> Vector:
    return PIVOT + (Vector(point) - PIVOT) * SCALE


def bp(x: float, s: float, h: float) -> Vector:
    """Body-space point in the rest pose, in armature space."""
    return Vector((x, -s, PIVOT_Z + h))


AXIS_FORWARD = Vector((0.0, -1.0, 0.0))
AXIS_DORSAL = Vector((0.0, 0.0, 1.0))
AXIS_LEFT = Vector((1.0, 0.0, 0.0))

# Mantle chain joints along s: the base by the eyes, two plate hinges, the arrowhead point.
MANTLE_JOINTS: Tuple[float, ...] = (0.10, 0.50, 0.88, 1.26)
HEAD_RADII: Vec3 = (0.19, 0.205, 0.182)  # lateral, axial, dorsal
# The arm crown sits behind the head; six tentacles leave it round a ring, leaving the
# dorsal sector to the jets. Angles are measured from dorsal, positive to the left.
CROWN: Vec3 = (0.0, -0.36, -0.05)
CROWN_RING = 0.10
TENTACLE_ANGLES: Tuple[float, ...] = (88.0, 128.0, 166.0, -88.0, -128.0, -166.0)
TENTACLE_LENGTHS: Tuple[float, ...] = (0.32, 0.28, 0.24, 0.20)
TENTACLE_SPLAY = 16.0
# Whip arms leave the underside of the head, ahead of the crown, and hang straight down
# in the rest pose so their main bend (local X) is the body's own fore-and-aft plane.
WHIP_ROOT: Vec3 = (0.088, -0.13, -0.15)
WHIP_LENGTHS: Tuple[float, ...] = (0.22, 0.21, 0.20, 0.19, 0.18, 0.17, 0.16, 0.15)
CLUB_LENGTH = 0.28
# Fins: swept barbs at the arrowhead's base, canted up (dihedral) so their area shows
# from the game camera's low side view.
FIN_ROOT: Vec3 = (0.075, 0.98, 0.012)
FIN_DIHEDRAL = 32.0
FIN_SPAN = 0.40
FIN_SWEEP = 34.0
# Jet nozzles: (base, exit) in body space and the throat radius. The central one is big.
JETS: Dict[str, Tuple[Vec3, Vec3, float]] = {
    "C": ((0.0, -0.06, 0.19), (0.0, -0.66, 0.225), 0.07),
    "L": ((0.15, -0.08, 0.135), (0.175, -0.58, 0.13), 0.05),
}


def tentacle_index_side(k: int) -> int:
    return 1 if TENTACLE_ANGLES[k - 1] > 0 else -1


def radial(theta_deg: float) -> Vector:
    a = math.radians(theta_deg)
    return AXIS_LEFT * math.sin(a) + AXIS_DORSAL * math.cos(a)


def tentacle_joints(k: int) -> List[Vector]:
    theta = TENTACLE_ANGLES[k - 1]
    root = bp(*CROWN) + radial(theta) * CROWN_RING
    splay = math.radians(TENTACLE_SPLAY)
    direction = (-AXIS_FORWARD * math.cos(splay) + radial(theta) * math.sin(splay)).normalized()
    joints = [root]
    for length in TENTACLE_LENGTHS:
        joints.append(joints[-1] + direction * length)
    return joints


def whip_joints(sign: int) -> List[Vector]:
    root = bp(WHIP_ROOT[0] * sign, WHIP_ROOT[1], WHIP_ROOT[2])
    joints = [root]
    for length in WHIP_LENGTHS + (CLUB_LENGTH,):
        joints.append(joints[-1] + Vector((0.0, 0.0, -length)))
    return joints


def fin_axis(sign: int) -> Vector:
    """Unit span direction of a fin: outward, canted up, swept back."""
    dihedral, sweep_back = math.radians(FIN_DIHEDRAL), math.radians(FIN_SWEEP)
    out = AXIS_LEFT * sign * math.cos(dihedral) + AXIS_DORSAL * math.sin(dihedral)
    return (out * math.cos(sweep_back) - AXIS_FORWARD * math.sin(sweep_back)).normalized()


def jet_points(side: str) -> Tuple[Vector, Vector, float]:
    if side == "C":
        base, exit_, radius = JETS["C"]
        return bp(*base), bp(*exit_), radius
    sign = 1 if side == "L" else -1
    base, exit_, radius = JETS["L"]
    return bp(base[0] * sign, base[1], base[2]), bp(exit_[0] * sign, exit_[1], exit_[2]), radius


def side_of(sign: int) -> str:
    return "L" if sign > 0 else "R"


def whip_bones(side: str) -> List[str]:
    return [f"whip.{side}_{i + 1}" for i in range(len(WHIP_LENGTHS))] + [f"club.{side}"]


def tentacle_bones(k: int) -> List[str]:
    return [f"tentacle_{k}_{i + 1}" for i in range(len(TENTACLE_LENGTHS))]


TENTACLES = tuple(range(1, len(TENTACLE_ANGLES) + 1))


def bone_specs() -> List[BoneSpec]:
    specs = [
        BoneSpec("root", (0.0, 0.0, 0.0), (0.0, 0.0, 0.3), None, FRONT),
        BoneSpec("body", tuple(bp(0.0, -0.10, 0.0)), tuple(bp(0.0, 0.10, 0.0)), "root", UP),
        BoneSpec("eyes", tuple(bp(0.0, 0.0, 0.0)), tuple(bp(0.0, 0.12, 0.0)), "body", UP),
    ]
    parent = "body"
    for index in range(3):
        name = f"mantle_{index + 1}"
        specs.append(BoneSpec(name, tuple(bp(0.0, MANTLE_JOINTS[index], 0.0)), tuple(bp(0.0, MANTLE_JOINTS[index + 1], 0.0)), parent, UP))
        parent = name
    for sign in (1, -1):
        side = side_of(sign)
        root = bp(FIN_ROOT[0] * sign, FIN_ROOT[1], FIN_ROOT[2])
        specs.append(BoneSpec(f"fin.{side}", tuple(root), tuple(root + fin_axis(sign) * FIN_SPAN), "mantle_3", UP))
    for side in ("C", "L", "R"):
        base, exit_, _ = jet_points(side)
        specs.append(BoneSpec(f"jet.{side}", tuple(base), tuple(exit_), "body", UP))
    for sign in (1, -1):
        side = side_of(sign)
        joints = whip_joints(sign)
        parent = "body"
        for name, head, tail in zip(whip_bones(side), joints, joints[1:]):
            specs.append(BoneSpec(name, tuple(head), tuple(tail), parent, FRONT))
            parent = name
    for k in TENTACLES:
        joints = tentacle_joints(k)
        parent = "body"
        for name, head, tail in zip(tentacle_bones(k), joints, joints[1:]):
            specs.append(BoneSpec(name, tuple(head), tuple(tail), parent, UP))
            parent = name
    return specs


CONTROL_BONES = ("root",)
BONES: Dict[str, BoneSpec] = {spec.name: spec for spec in bone_specs()}
# Whip bones that slide out along their parent when the arms telescope (the first stays
# seated in the head).
REACH_BONES: Dict[str, List[str]] = {side: whip_bones(side)[1:] for side in ("L", "R")}


def build_rig() -> bpy.types.Object:
    data = bpy.data.armatures.new("AbyssalRig")
    data.display_type = "STICK"
    rig = bpy.data.objects.new("AbyssalRig", data)
    S.collection.objects.link(rig)
    bpy.context.view_layer.objects.active = rig
    rig.select_set(True)
    bpy.ops.object.mode_set(mode="EDIT")
    for spec in BONES.values():
        bone = data.edit_bones.new(spec.name)
        bone.head = spec.head
        bone.tail = spec.tail
        bone.align_roll(Vector(spec.roll_hint))
        if spec.parent:
            bone.parent = data.edit_bones[spec.parent]
            bone.use_connect = False
        bone.use_deform = spec.name not in CONTROL_BONES
    bpy.ops.object.mode_set(mode="OBJECT")
    for pose_bone in rig.pose.bones:
        # Twist about the bone first, then abduct (Z), then swing (X), like the others.
        pose_bone.rotation_mode = "YZX"
    S.rig = rig
    for bone in data.bones:
        REST[bone.name] = bone.matrix_local.copy()
    return rig


def group_for_bone(bone: str) -> str:
    """Body region used by the clipping check."""
    if bone.startswith(("whip.", "club.")):
        return f"whip.{bone.split('.')[1][0]}"
    if bone.startswith("tentacle_"):
        return f"tentacle_{bone.split('_')[1]}"
    if bone.startswith("fin."):
        return bone
    if bone.startswith("jet."):
        return "jets"
    return "hull"


# --------------------------------------------------------------------------------------
# Posing: forward kinematics, telescoping and the curve-following solver
# --------------------------------------------------------------------------------------

REST: Dict[str, Matrix] = {}
_apply_pose_base = common.apply_pose


def bone_location(pose: Pose, name: str) -> Vector:
    if name == "root":
        return Vector(common.root_location(pose.get("_loc", (0.0, 0.0, 0.0))))
    for side, names in REACH_BONES.items():
        if name in names:
            # Slide along the bone's own rest axis, which continues its parent's.
            return Vector((0.0, pose.get(f"_reach.{side}", (0.0, 0.0, 0.0))[0], 0.0))
    return Vector((0.0, 0.0, 0.0))


def apply_pose(pose: Pose) -> None:
    """The shared apply_pose, plus the telescoping whip channels."""
    _apply_pose_base(pose)
    for names in REACH_BONES.values():
        for name in names:
            S.rig.pose.bones[name].location = bone_location(pose, name)


# The shared helpers (clipping check, baking, evaluate) look apply_pose up in their own
# module at call time; point them at the version that also slides the whip bones.
common.apply_pose = apply_pose


def local_matrix(pose: Pose, name: str) -> Matrix:
    rx, ry, rz = pose.get(name, (0.0, 0.0, 0.0))
    rotation = Euler((math.radians(rx), math.radians(ry), math.radians(rz)), "YZX").to_matrix().to_4x4()
    return Matrix.Translation(bone_location(pose, name)) @ rotation


def rest_offset(name: str) -> Matrix:
    bone = S.rig.data.bones[name]
    if bone.parent is None:
        return REST[name]
    return REST[bone.parent.name].inverted() @ REST[name]


def fk(pose: Pose, name: str, cache: Optional[Dict[str, Matrix]] = None) -> Matrix:
    """Armature-space pose matrix of a bone, as Blender evaluates it (no constraints)."""
    cache = {} if cache is None else cache
    if name not in cache:
        bone = S.rig.data.bones[name]
        parent = fk(pose, bone.parent.name, cache) if bone.parent else Matrix.Identity(4)
        cache[name] = parent @ rest_offset(name) @ local_matrix(pose, name)
    return cache[name]


def body_space(pose: Pose) -> Callable[[Vec3], Vector]:
    """Map body-space points (x, s, h) through the posed body bone."""
    carry = fk(pose, "body") @ REST["body"].inverted()
    return lambda p: carry @ scaled(bp(*p))


def catmull(points: Sequence[Vector], samples: int = 14) -> List[Vector]:
    """Centripetal-ish Catmull-Rom through the points, densely sampled."""
    pts = [points[0] * 2 - points[1]] + list(points) + [points[-1] * 2 - points[-2]]
    out: List[Vector] = []
    for i in range(1, len(pts) - 2):
        p0, p1, p2, p3 = pts[i - 1], pts[i], pts[i + 1], pts[i + 2]
        for k in range(samples):
            t = k / samples
            t2, t3 = t * t, t * t * t
            out.append(0.5 * ((2 * p1) + (-p0 + p2) * t + (2 * p0 - 5 * p1 + 4 * p2 - p3) * t2 + (-p0 + 3 * p1 - 3 * p2 + p3) * t3))
    out.append(points[-1].copy())
    return out


def follow(pose: Pose, bones: Sequence[str], path: Sequence[Vector], compat: Optional[Pose] = None) -> Pose:
    """Aim each chain bone at the point on `path` one bone length on from its head.

    The path (armature space) is sampled densely; past its end the chain carries on
    along the last tangent. Each bone takes the smallest swing from where its parent
    leaves it, so the chain never twists, and `compat` keeps the Euler values continuous.
    """
    pose = dict(pose)
    parent = S.rig.data.bones[bones[0]].parent.name
    carried = fk(pose, parent)
    cursor = 0
    pts = list(path)
    for name in bones:
        start = carried @ rest_offset(name) @ Matrix.Translation(bone_location(pose, name))
        head = start.to_translation()
        length = S.rig.data.bones[name].length
        target = None
        while cursor < len(pts) - 1:
            a, b = pts[cursor], pts[cursor + 1]
            if (b - head).length >= length:
                # Bisect along the segment for the point one bone length away.
                lo, hi = 0.0, 1.0
                if (a - head).length >= length:
                    hi = 0.0
                for _ in range(24):
                    mid = 0.5 * (lo + hi)
                    if (a.lerp(b, mid) - head).length < length:
                        lo = mid
                    else:
                        hi = mid
                target = a.lerp(b, hi)
                break
            cursor += 1
        if target is None:
            tangent = (pts[-1] - pts[-2]).normalized() if len(pts) > 1 else start.to_3x3().col[1]
            target = head + tangent * length
        start3 = start.to_3x3().normalized()
        swing = start3.col[1].normalized().rotation_difference((target - head).normalized()).to_matrix()
        basis = start3.inverted() @ swing @ start3
        previous = (compat or {}).get(name)
        euler = basis.to_euler("YZX", Euler(tuple(math.radians(v) for v in previous), "YZX")) if previous else basis.to_euler("YZX")
        pose[name] = tuple(math.degrees(v) for v in euler)
        carried = start @ local_matrix(pose, name).to_3x3().to_4x4()
    return pose


def chain_path(pose: Pose, bones: Sequence[str], points: Sequence[Vec3]) -> List[Vector]:
    """A smooth path from the chain's root through body-space control points."""
    to_world = body_space(pose)
    head = (fk(pose, S.rig.data.bones[bones[0]].parent.name) @ rest_offset(bones[0])).to_translation()
    return catmull([head] + [to_world(p) for p in points])


def shape_chain(pose: Pose, bones: Sequence[str], points: Sequence[Vec3], compat: Optional[Pose] = None) -> Pose:
    return follow(pose, bones, chain_path(pose, bones, points), compat)


def mirror_points(points: Sequence[Vec3]) -> List[Vec3]:
    return [(-x, s, h) for x, s, h in points]


def whips(pose: Pose, left: Sequence[Vec3], right: Optional[Sequence[Vec3]] = None, compat: Optional[Pose] = None) -> Pose:
    """Shape both whips along body-space curves (left side given; right mirrors it)."""
    pose = shape_chain(pose, whip_bones("L"), left, compat)
    return shape_chain(pose, whip_bones("R"), right if right is not None else mirror_points(left), compat)


def curl(bones: Sequence[str], first: Vec3, per: Vec3, growth: float = 1.0) -> Pose:
    """FK curl: the first bone takes `first`, each later bone `per` scaled by growth^i."""
    out: Pose = {bones[0]: first}
    for index, name in enumerate(bones[1:]):
        g = growth ** index
        out[name] = (per[0] * g, per[1] * g, per[2] * g)
    return out


def flare(k: int, angle: float) -> Vec3:
    """Euler that swings tentacle k outward (radially, away from the axis) by angle."""
    theta = math.radians(TENTACLE_ANGLES[k - 1])
    return (angle * math.cos(theta), 0.0, -angle * math.sin(theta))


def tentacle_pose(first: float, per: float, *, down: float = 0.0, per_down: float = 0.0, growth: float = 1.0, twist: float = 0.0) -> Pose:
    """Every tentacle: flare radially (first bone `first`, later bones `per`), plus a
    downward curl in the body's own vertical plane (`down`, `per_down`)."""
    out: Pose = {}
    for k in TENTACLES:
        for index, name in enumerate(tentacle_bones(k)):
            g = growth ** max(0, index - 1)
            radial_angle = first if index == 0 else per * g
            x, y, z = flare(k, radial_angle)
            x -= down if index == 0 else per_down * g
            out[name] = (x, twist, z)
    return out


def both(pose: Dict[str, Vec3]) -> Pose:
    """Expand {name: (x, y, z)} given for the left side into mirrored .L and .R channels."""
    out: Pose = {}
    for name, (x, y, z) in pose.items():
        out[f"{name}.L"] = (x, y, z)
        out[f"{name}.R"] = (x, -y, -z)
    return out


# --------------------------------------------------------------------------------------
# Body: head, crown, mantle, fins, jets
# --------------------------------------------------------------------------------------

EYE_POINTS: Dict[int, Vector] = {}
# The eye cluster on each flank as (s, h, lens radius): a big lens at the centre.
EYE_LAYOUT: Tuple[Tuple[float, float, float], ...] = (
    (-0.05, -0.005, 0.046), (0.022, 0.058, 0.028), (0.027, -0.06, 0.03), (-0.125, 0.06, 0.028),
    (-0.123, -0.066, 0.028), (-0.05, 0.106, 0.023), (-0.045, -0.114, 0.023),
)


def on_head(x: float, s: float, h: float, lift: float = 0.0) -> Tuple[Vector, Vector]:
    """Point on the head ellipsoid in direction (x, s, h) from the eye centre, and its normal."""
    rx, rs, rh = HEAD_RADII
    d = Vector((x / rx, s / rs, h / rh)).normalized()
    p = Vector((d.x * rx, d.y * rs, d.z * rh))
    n = Vector((p.x / rx ** 2, p.y / rs ** 2, p.z / rh ** 2)).normalized()
    surface = bp(p.x, p.y, p.z)
    normal = Vector((n.x, -n.y, n.z))
    return surface + normal * lift, normal


def tube(name: str, start: Vector, end: Vector, sections: Sequence[Sec], material: str, bone: str, *, segments: int = 8, front_hint: Vec3 = UP, smooth: bool = True, tip: float = 0.0) -> bpy.types.Object:
    """Open-ended rigid tube of superellipse rings along start->end (section t is a fraction
    of the length). Sleeves, bezels and seams hide their ends, so they carry no caps;
    `tip` > 0 closes the far end in a point that far beyond the last ring."""
    a = Vector(start)
    axis_vec = Vector(end) - a
    length = axis_vec.length
    axis = axis_vec.normalized()
    lat, front = common.section_frame(axis, front_hint)
    rings = [common.ring(a + axis * (sec.t * length), lat, front, sec, segments) for sec in sections]
    verts = [v for r in rings for v in r]
    faces: List[Tuple[int, ...]] = []
    for i in range(len(rings) - 1):
        for k in range(segments):
            k2 = (k + 1) % segments
            faces.append((i * segments + k, i * segments + k2, (i + 1) * segments + k2, (i + 1) * segments + k))
    if tip > 0.0:
        verts.append(a + axis * (sections[-1].t * length + tip))
        last = (len(rings) - 1) * segments
        for k in range(segments):
            faces.append((len(verts) - 1, last + k, last + (k + 1) % segments))
    return part_from_data(name, verts, faces, material, bone, smooth=smooth)


def bone_tube(name: str, bone: str, sections: Sequence[Sec], material: str, **kwargs) -> bpy.types.Object:
    spec = BONES[bone]
    return tube(name, Vector(spec.head), Vector(spec.tail), sections, material, bone, **kwargs)


def disc(name: str, centre: Vector, normal: Vector, radius: float, depth: float, material: str, bone: str, *, segments: int = 10, lip: float = 0.0) -> bpy.types.Object:
    """A short open cylinder along `normal` (bezels, seam rings), with an inward lip."""
    sections = [Sec(0.0, radius, radius), Sec(1.0, radius, radius)]
    if lip > 0.0:
        sections.append(Sec(1.0, radius - lip, radius - lip))
    hint = UP if abs(normal.z) < 0.9 else FRONT
    return tube(name, centre - normal * depth * 0.5, centre + normal * depth * 0.5, sections, material, bone, segments=segments, front_hint=tuple(hint))


def build_head() -> None:
    # Head: the eye-band core, blackened steel, round the look pivot so the cluster rides
    # its surface when the eyes bone turns.
    sculpt_sphere("head", bp(0.0, 0.0, 0.0), (HEAD_RADII[0], HEAD_RADII[1], HEAD_RADII[2]), "armor_dark", "body", cuts=4, subsurf=0)
    # Eye clusters on both flanks, in the band between the mantle's rim and the crown
    # collar: one big lens ringed by smaller ones, each in a bezel.
    for sign in (1, -1):
        side = side_of(sign)
        for index, (s, h, r) in enumerate(EYE_LAYOUT):
            centre, normal = on_head(sign * HEAD_RADII[0], s, h)
            bezel = disc(f"eye_bezel_{index}.{side}", centre + normal * 0.008, normal, r + 0.01, 0.03, "steel_dark", "eyes", segments=8, lip=0.007)
            bezel["gw_group"] = "hull"
            lens = centre + normal * (0.012 + 0.25 * r)
            sculpt_sphere(f"eye_{index}.{side}", lens, (r, r, r), "eye", "eyes", cuts=1, subsurf=0)
            if index == 0:
                EYE_POINTS[sign] = lens + normal * r
    # Crown collar: the cone the arms leave, with a glowing seam under its front rim.
    collar = loft("crown", bp(0.0, -0.15, -0.01), bp(0.0, -0.42, -0.04), [
        Sec(0.0, 0.170, 0.164, p=2.2), Sec(0.10, 0.180, 0.172, p=2.2), Sec(0.17, 0.168, 0.160, p=2.2),
        Sec(0.55, 0.150, 0.140, p=2.2), Sec(0.85, 0.128, 0.120, p=2.2), Sec(1.0, 0.112, 0.104, p=2.2),
    ], "armor_dark", "body", segments=14, front_hint=UP, cap=0.15, subsurf=0, smooth=False)
    collar["gw_group"] = "crown"
    seam = tube("crown_seam", bp(0.0, -0.17, -0.01), bp(0.0, -0.14, -0.01), [Sec(0.0, 0.165, 0.158), Sec(1.0, 0.168, 0.161)], "glow", "body", segments=20)
    seam["gw_group"] = "crown"
    # Tentacle root seams: a teal ring where each arm leaves the collar.
    for k in TENTACLES:
        joints = tentacle_joints(k)
        direction = (joints[1] - joints[0]).normalized()
        ring = disc(f"tentacle_seam_{k}", joints[0] + direction * 0.07, direction, 0.054, 0.018, "glow", "body", segments=8)
        ring["gw_group"] = "crown"
    # Dorsal shroud: an armoured hump over the head from which the three nozzles emerge,
    # crested with swept-back spikes, the concept's spiny back.
    shroud = loft("shroud", bp(0.0, 0.08, 0.0), bp(0.0, -0.38, 0.0), [
        Sec(0.0, 0.07, 0.03, fo=0.17), Sec(0.12, 0.15, 0.06, fo=0.18), Sec(0.35, 0.205, 0.08, fo=0.19),
        Sec(0.7, 0.215, 0.085, fo=0.195), Sec(0.9, 0.19, 0.075, fo=0.195), Sec(1.0, 0.16, 0.06, fo=0.19),
    ], "armor", "body", segments=14, front_hint=UP, cap=0.2, subsurf=0, smooth=False)
    shroud["gw_group"] = "hull"
    for index, (s, height, rake) in enumerate(((0.02, 0.08, 0.08), (-0.08, 0.11, 0.11), (-0.18, 0.13, 0.14), (-0.28, 0.12, 0.17))):
        base = bp(0.0, s, 0.255)
        tip = base + Vector((0.0, rake, height))
        path = bezier(base, base + Vector((0.0, rake * 0.15, height * 0.7)), tip, 5)
        sizes = [(0.011 * (1.0 - t * 0.85) + 0.002, 0.05 * (1.0 - t) + 0.004) for t in (k / 4 for k in range(5))]
        sweep(f"dorsal_spike_{index}", path, sizes, "steel_dark", "body", front_hint=(0.0, 1.0, 0.0), p=1.4, segments=4, subsurf=0)
    # Shroud edge spikes, raking back and out over the flank nozzles.
    for sign in (1, -1):
        side = side_of(sign)
        for index, s in enumerate((-0.10, -0.24)):
            base = bp(sign * 0.18, s, 0.17)
            tip = base + Vector((sign * 0.08, 0.15, 0.04))
            path = bezier(base, base + Vector((sign * 0.03, 0.05, 0.02)), tip, 4)
            sizes = [(0.012, 0.034), (0.009, 0.024), (0.005, 0.012), (0.001, 0.002)]
            sweep(f"shroud_spike_{index}.{side}", path, sizes, "steel_dark", "body", front_hint=(0.0, 0.0, 1.0), p=1.4, segments=4, subsurf=0)


# Mantle armour: three segments on the mantle bones, each stepping out over the one
# behind it like stacked cones and faceted like the concept's plate, so cel shading
# breaks each into flat tone bands. (bone, s0, s1, sections as (t along the span,
# half-width, half-depth, dorsal offset)).
MANTLE_SEGMENTS: Tuple[Tuple[str, float, float, Tuple[Tuple[float, float, float, float], ...]], ...] = (
    ("mantle_1", 0.07, 0.56, ((0.0, 0.200, 0.192, 0.0), (0.05, 0.222, 0.210, 0.004), (0.10, 0.230, 0.216, 0.008), (0.14, 0.222, 0.208, 0.008), (0.45, 0.208, 0.192, 0.012), (1.0, 0.170, 0.152, 0.008))),
    ("mantle_2", 0.50, 0.94, ((0.0, 0.180, 0.164, 0.008), (0.06, 0.188, 0.170, 0.010), (0.12, 0.176, 0.160, 0.008), (0.6, 0.140, 0.124, 0.004), (1.0, 0.112, 0.096, 0.0))),
    ("mantle_3", 0.88, 1.30, ((0.0, 0.124, 0.108, 0.002), (0.06, 0.130, 0.112, 0.004), (0.12, 0.118, 0.100, 0.002), (0.42, 0.090, 0.068, 0.0), (0.72, 0.054, 0.036, 0.0), (0.9, 0.024, 0.016, 0.0), (1.0, 0.006, 0.005, 0.0))),
)
MANTLE_FACETS = 12


def mantle_radius(s: float) -> Tuple[float, float, float]:
    """Outer half-width, half-depth and dorsal offset of the mantle armour at s."""
    best = (0.0, 0.0, 0.0)
    for _, s0, s1, rows in MANTLE_SEGMENTS:
        if not s0 <= s <= s1:
            continue
        t = (s - s0) / (s1 - s0)
        for (t0, w0, d0, o0), (t1, w1, d1, o1) in zip(rows, rows[1:]):
            if t0 <= t <= t1:
                f = (t - t0) / max(1e-9, t1 - t0)
                best = max(best, (w0 + (w1 - w0) * f, d0 + (d1 - d0) * f, o0 + (o1 - o0) * f))
    return best


MANTLE_PLATES: Dict[str, bpy.types.Object] = {}


def build_mantle() -> None:
    for bone, s0, s1, rows in MANTLE_SEGMENTS:
        # Ring vertices land on the dorsal and ventral centre lines, giving a keel.
        sections = [Sec(t, w, d, fo=fo, p=2.1) for t, w, d, fo in rows]
        MANTLE_PLATES[bone] = loft(f"{bone}_plate", bp(0.0, s0, 0.0), bp(0.0, s1, 0.0), sections, "armor", bone, segments=MANTLE_FACETS, front_hint=UP, cap=0.0 if bone != "mantle_3" else 0.4, subsurf=0, smooth=False)
    # Glowing seams under each plate's stepped rear rim.
    for bone, s, w, d in (("mantle_1", 0.09, 0.205, 0.196), ("mantle_2", 0.515, 0.176, 0.162), ("mantle_3", 0.895, 0.122, 0.108)):
        tube(f"{bone}_seam", bp(0.0, s - 0.015, 0.002), bp(0.0, s + 0.015, 0.002), [Sec(0.0, w, d, p=2.1), Sec(1.0, w, d, p=2.1)], "glow", bone, segments=18)
    build_crest()
    build_barbs()


def etch(name: str, points: Sequence[Tuple[float, float]], sign: int, bone: str, width: float = 0.007) -> None:
    """An etched crest line on a mantle flank: (s, h) points cast onto the faceted plate."""
    projector = Projector(MANTLE_PLATES[bone], tuple(bp(sign * 0.6, 0.0, 0.0)), tuple(AXIS_FORWARD), tuple(AXIS_DORSAL), (-sign * 1.0, 0.0, 0.0))
    path = []
    for s, h in points:
        hit, normal = projector(s, h)
        path.append(hit + normal * 0.005)
    sweep(name, path, [(width, 0.003)] * len(path), "trim", bone, front_hint=(sign * 1.0, 0.0, 0.0), p=2.0, segments=4, cap=0.2, subsurf=0)


def build_crest() -> None:
    """The house crest etched on both flanks of the first plate: an arrowhead with a ringed
    eye over three trailing tentacles, between two lines running along the plate."""
    for sign in (1, -1):
        side = side_of(sign)
        etch(f"crest_head.{side}", ((0.22, 0.075), (0.36, 0.105), (0.47, 0.06), (0.36, 0.015), (0.22, 0.04), (0.22, 0.075)), sign, "mantle_1")
        etch(f"crest_eye.{side}", ((0.31, 0.075), (0.345, 0.068), (0.345, 0.048), (0.31, 0.042), (0.29, 0.058), (0.31, 0.075)), sign, "mantle_1", width=0.005)
        for index, h in enumerate((0.068, 0.05, 0.032)):
            etch(f"crest_tentacle_{index}.{side}", ((0.22, h), (0.185, h - 0.02), (0.15, h - 0.004), (0.115, h - 0.028)), sign, "mantle_1", width=0.005)
        etch(f"crest_line_upper.{side}", ((0.13, 0.13), (0.34, 0.15), (0.52, 0.12)), sign, "mantle_1", width=0.005)
        etch(f"crest_line_lower.{side}", ((0.13, -0.05), (0.34, -0.06), (0.52, -0.055)), sign, "mantle_1", width=0.005)


def build_barbs() -> None:
    """The harpoon head: two canted, swept fins plus fixed dorsal and ventral barbs."""
    for sign in (1, -1):
        side = side_of(sign)
        root = bp(FIN_ROOT[0] * sign, FIN_ROOT[1], FIN_ROOT[2])
        span = fin_axis(sign)
        u_axis = (span - AXIS_FORWARD * span.dot(AXIS_FORWARD)).normalized()  # outward, in the fin plane
        v_axis = AXIS_FORWARD
        # Outline (u outward, v forward): a leading edge sweeping back to a hooked tip and
        # a notched trailing edge.
        outline = [(-0.02, 0.13), (0.09, 0.07), (0.23, -0.05), (0.33, -0.18), (0.355, -0.27), (0.29, -0.21), (0.20, -0.15), (0.15, -0.19), (0.07, -0.10), (-0.02, -0.06)]
        plate(f"fin.{side}", outline, root, u_axis, v_axis, 0.024, "armor", f"fin.{side}", bevel=0.0, taper=("u", 0.35), samples=18)
    for name, sign_h, scale in (("barb_dorsal", 1.0, 1.0), ("barb_ventral", -1.0, 0.65)):
        def out(s: float, extra: float = 0.0) -> float:
            _, d, fo = mantle_radius(s)
            return d + sign_h * fo - 0.012 + extra * scale

        # (s, distance out from the axis): rooted along the arrowhead's surface, raking
        # back to a hooked point above the plate seam.
        outline = [(1.10, out(1.10)), (1.02, out(1.02, 0.04)), (0.93, out(0.93, 0.095)), (0.80, out(0.9, 0.17)), (0.85, out(0.9, 0.11)), (0.90, out(0.90, 0.05)), (0.92, out(0.92))]
        plate(name, outline, bp(0.0, 0.0, 0.0), AXIS_FORWARD * 1.0, AXIS_DORSAL * sign_h, 0.022, "armor", "mantle_3", bevel=0.0, samples=16)


def build_jets() -> None:
    for side in ("C", "L", "R"):
        base, exit_, radius = jet_points(side)
        bone = f"jet.{side}"
        r = radius
        # A ribbed barrel flaring into a bell, recessed round a glowing core.
        sections = [
            Sec(0.0, r * 0.92, r * 0.92), Sec(0.40, r, r), Sec(0.43, r * 1.13, r * 1.13), Sec(0.50, r * 1.13, r * 1.13), Sec(0.53, r, r),
            Sec(0.66, r, r), Sec(0.69, r * 1.11, r * 1.11), Sec(0.75, r * 1.11, r * 1.11), Sec(0.78, r * 1.02, r * 1.02),
            Sec(0.96, r * 1.26, r * 1.26), Sec(1.0, r * 1.3, r * 1.3), Sec(0.99, r * 0.98, r * 0.98), Sec(0.90, r * 0.9, r * 0.9),
        ]
        loft(f"nozzle.{side}", base, exit_, sections, "steel_dark", bone, segments=12, front_hint=UP, cap=0.0, subsurf=0)
        axis = (exit_ - base).normalized()
        length = (exit_ - base).length
        disc(f"jet_core.{side}", base + axis * (length * 0.915), axis, r * 0.88, 0.012, "energy", bone, segments=12)
        # A pilot flame licking out of the mouth, so the nozzles glow in profile too.
        tube(f"jet_flame.{side}", base + axis * (length * 0.92), exit_ + axis * 0.02, [Sec(0.0, r * 0.84, r * 0.84), Sec(1.0, r * 0.6, r * 0.6)], "energy_halo", bone, segments=12, tip=r * 1.6)
        disc(f"jet_ring_a.{side}", base + axis * (length * 0.465), axis, r * 1.135, 0.03, "glow", bone, segments=12)
        disc(f"jet_ring_b.{side}", base + axis * (length * 0.72), axis, r * 1.125, 0.025, "glow", bone, segments=12)


def chain_core(name: str, joints: Sequence[Vector], bones: Sequence[str], inner: Vector, radii: Sequence[float], group: str, *, front_hint: Vec3, blend: float) -> None:
    """A smooth core skinned along a chain from a point inside the body: radii are per
    bone (start of bone), tapering to the last value at the tip."""
    cumulative = [(joints[0] - inner).length]
    for a, b in zip(joints, joints[1:]):
        cumulative.append(cumulative[-1] + (b - a).length)
    sections = [Sec(0.0, radii[0] * 1.1, radii[0] * 1.1)]
    for index in range(len(bones)):
        t0, t1 = cumulative[index], cumulative[index + 1]
        r0, r1 = radii[index], radii[index + 1]
        sections += [Sec(t0 + 0.2 * (t1 - t0), r0, r0), Sec(t0 + 0.8 * (t1 - t0), r0 + (r1 - r0) * 0.7, r0 + (r1 - r0) * 0.7)]
    sections.append(Sec(cumulative[-1] - 0.01, radii[-1], radii[-1]))
    chain_loft(name, [inner] + list(joints), ["body"] + list(bones), sections, "undersuit", blends=tuple([0.03] + [blend] * (len(bones) - 1)), group=group, segments=8, front_hint=front_hint, subsurf=0)


def sleeves(prefix: str, bone: str, r0: float, r1: float, count: int, *, front_hint: Vec3, segments: int = 8) -> None:
    """`count` overlapping armour collars along one bone, flaring at their bases and
    tapering from radius r0 to r1 along the bone."""
    for index in range(count):
        a = 0.04 + index / count * 0.92
        b = a + 0.92 / count - 0.02
        r = r0 + (r1 - r0) * index / count
        rb = r0 + (r1 - r0) * (index + 1) / count
        bone_tube(f"{prefix}_{index + 1}", bone, [Sec(a, r * 0.86, r * 0.84, p=2.3), Sec(a + 0.025, r * 1.08, r * 1.04, p=2.3), Sec(a + 0.08, r, r * 0.96, p=2.3), Sec(b, rb * 0.9, rb * 0.86, p=2.3)], "armor_dark", segments=segments, front_hint=front_hint)


def build_whip(sign: int) -> None:
    side = side_of(sign)
    names = whip_bones(side)
    joints = whip_joints(sign)
    inner = joints[0] + Vector((-0.02 * sign, -0.02, 0.07))
    chain_core(f"whip_core.{side}", joints, names, inner, [0.03 - 0.0012 * i for i in range(len(names))] + [0.02], f"whip.{side}", front_hint=FRONT, blend=0.045)
    # Armour sleeves, two collars per bone, a steel barb on every other bone and teal
    # studs toward the club.
    for index, name in enumerate(names[:-1]):
        r0 = 0.04 - 0.0014 * index
        sleeves(f"whip_sleeve_{index + 1}.{side}", name, r0, r0 - 0.0014, 2, front_hint=FRONT)
        head, tail = Vector(BONES[name].head), Vector(BONES[name].tail)
        if index % 2 == 1:
            base = head.lerp(tail, 0.45) + Vector((0.0, r0 * 0.9, 0.0))
            tip = base + Vector((0.0, 0.07, 0.035))
            sweep(f"whip_barb_{index + 1}.{side}", bezier(base, base + Vector((0.0, 0.04, -0.005)), tip, 4), [(0.011, 0.007), (0.008, 0.005), (0.004, 0.003), (0.001, 0.001)], "steel", name, front_hint=(1.0, 0.0, 0.0), p=1.6, segments=4, subsurf=0)
        if index in (3, 5, 7):
            stud = head.lerp(tail, 0.5) + Vector((sign * r0 * 1.0, 0.0, 0.0))
            sculpt_sphere(f"whip_stud_{index + 1}.{side}", stud, (0.012, 0.014, 0.014), "glow", name, cuts=1, subsurf=0)
            stud = head.lerp(tail, 0.5) - Vector((sign * r0 * 1.0, 0.0, 0.0))
            sculpt_sphere(f"whip_stud_{index + 1}_inner.{side}", stud, (0.012, 0.014, 0.014), "glow", name, cuts=1, subsurf=0)
    build_club(side, sign, names[-1])


def build_club(side: str, sign: int, bone: str) -> None:
    """The barbed hook-club: an armoured spindle with a teal eye on each side, back-swept
    barbs round it and a big sickle hook out of its point, curving back toward the arm
    like a harpoon's barb so it catches when the arm hauls in."""
    head, tail = Vector(BONES[bone].head), Vector(BONES[bone].tail)
    axis = (tail - head).normalized()  # down in the rest pose
    front = Vector((0.0, -1.0, 0.0))  # the whip's curl side (its bone Z)
    lateral = axis.cross(front).normalized()
    loft(f"club_body.{side}", head - axis * 0.02, tail + axis * 0.02, [Sec(0.0, 0.034, 0.034, p=2.0), Sec(0.12, 0.056, 0.05, p=2.2), Sec(0.36, 0.078, 0.066, p=2.3), Sec(0.58, 0.072, 0.06, p=2.3), Sec(0.82, 0.046, 0.038, p=2.2), Sec(1.0, 0.018, 0.016, p=2.0)], "armor", bone, segments=10, front_hint=FRONT, cap=0.3, subsurf=0, smooth=False)
    for flank in (1, -1):
        eye = head.lerp(tail, 0.46) + lateral * flank * 0.07
        sculpt_sphere(f"club_eye_{'a' if flank > 0 else 'b'}.{side}", eye, (0.018, 0.024, 0.024), "eye", bone, cuts=1, subsurf=0)
    # Barbs raking back along the arm, set in the club's own fore-and-aft plane so they
    # read in profile from the game camera and stay narrow across.
    back = -front
    for index, direction in enumerate((back, (back + lateral * 0.55).normalized(), (back - lateral * 0.55).normalized(), (front + lateral * 0.5).normalized(), (front - lateral * 0.5).normalized())):
        base = head.lerp(tail, 0.30 if index < 3 else 0.62) + direction * 0.05
        tip = base + direction * 0.075 - axis * 0.10
        sweep(f"club_barb_{index}.{side}", bezier(base, base + direction * 0.05 - axis * 0.03, tip, 4), [(0.016, 0.009), (0.011, 0.006), (0.006, 0.003), (0.001, 0.001)], "steel", bone, front_hint=tuple(axis.cross(direction)), p=1.5, segments=4, subsurf=0)
    # The sickle: out of the point, round toward the front and back along the arm.
    path = bezier(tail - axis * 0.04, tail + axis * 0.16 + front * 0.02, tail + axis * 0.07 + front * 0.17, 7)
    path += [tail - axis * 0.02 + front * 0.2, tail - axis * 0.08 + front * 0.2]
    sizes = [(0.013, 0.034), (0.013, 0.04), (0.012, 0.04), (0.011, 0.036), (0.010, 0.031), (0.008, 0.025), (0.006, 0.018), (0.004, 0.010), (0.001, 0.002)]
    sweep(f"club_hook.{side}", path, sizes, "steel", bone, front_hint=tuple(lateral), p=1.4, segments=6, subsurf=0)
    # A shorter counter-hook on the back, so the head reads as a grapnel from either side.
    path = bezier(tail - axis * 0.02, tail + axis * 0.08 - front * 0.02, tail + axis * 0.03 - front * 0.10, 5) + [tail - axis * 0.03 - front * 0.11]
    sweep(f"club_counter_hook.{side}", path, [(0.011, 0.026), (0.010, 0.028), (0.008, 0.022), (0.005, 0.014), (0.003, 0.007), (0.001, 0.002)], "steel", bone, front_hint=tuple(lateral), p=1.4, segments=6, subsurf=0)


def build_tentacle(k: int) -> None:
    names = tentacle_bones(k)
    joints = tentacle_joints(k)
    direction = (joints[1] - joints[0]).normalized()
    chain_core(f"tentacle_core_{k}", joints, names, joints[0] - direction * 0.06, (0.046, 0.039, 0.031, 0.023, 0.008), f"tentacle_{k}", front_hint=UP, blend=0.05)
    # Sleeves: two overlapping collars per bone tapering down the arm; the tip bone ends
    # in a pointed sheath with a steel hook underneath.
    radii = (0.062, 0.052, 0.042, 0.032)
    for index, name in enumerate(names[:-1]):
        sleeves(f"tentacle_sleeve_{k}_{index + 1}", name, radii[index], radii[index + 1], 2, front_hint=UP)
    r = radii[-1]
    bone_tube(f"tentacle_tip_{k}", names[-1], [Sec(0.04, r * 0.86, r * 0.84, p=2.2), Sec(0.07, r * 1.08, r * 1.02, p=2.2), Sec(0.14, r, r * 0.95, p=2.2), Sec(0.5, r * 0.66, r * 0.62, p=2.1), Sec(0.85, r * 0.34, r * 0.32, p=2.0), Sec(1.05, r * 0.16, r * 0.15, p=2.0)], "armor_dark", segments=8, front_hint=UP, tip=0.14)


def build_fx_anchors() -> None:
    for name, bone, where in FX_ANCHORS:
        anchor = bpy.data.objects.new(name, None)
        S.collection.objects.link(anchor)
        anchor.empty_display_type = "SPHERE"
        anchor.empty_display_size = 0.03
        anchor.parent = S.rig
        anchor.parent_type = "BONE"
        anchor.parent_bone = bone
        bpy.context.view_layer.update()
        anchor.matrix_world = Matrix.Translation(where())
        S.fx_objects.append(anchor)


def club_tip(side: str) -> Vector:
    """The club's striking point: the outside of the sickle hook's curve."""
    return Vector(BONES[f"club.{side}"].tail) + Vector((0.0, 0.0, -0.10))


def fin_point(side: str, fraction: float) -> Vector:
    spec = BONES[f"fin.{side}"]
    return Vector(spec.head).lerp(Vector(spec.tail), fraction)


# The runtime's anchor names (shared with Vanguard and the Hollow) mapped onto the squid:
# the "lance" is the near (right) whip, from its root to the club's hook; the back
# thruster is the central jet and the "foot" jets are the flank nozzles; the wing anchors
# ride the near fin; the chest glow is the eye cluster's core. Extras name both clubs.
FX_ANCHORS: Tuple[Tuple[str, str, Callable[[], Vector]], ...] = (
    ("fx_lance_tip", "club.R", lambda: club_tip("R")),
    ("fx_lance_butt", "whip.R_1", lambda: Vector(BONES["whip.R_1"].head)),
    ("fx_chest", "eyes", lambda: bp(0.0, 0.0, 0.0) + Vector((0.0, -0.06, -0.06))),
    ("fx_back", "jet.C", lambda: jet_points("C")[1]),
    ("fx_foot_l", "jet.L", lambda: jet_points("L")[1]),
    ("fx_foot_r", "jet.R", lambda: jet_points("R")[1]),
    ("fx_wing_tip", "fin.R", lambda: fin_point("R", 1.0)),
    ("fx_wing_mid", "fin.R", lambda: fin_point("R", 0.5)),
    ("fx_eye_l", "eyes", lambda: EYE_POINTS[1].copy()),
    ("fx_eye_r", "eyes", lambda: EYE_POINTS[-1].copy()),
    ("fx_club_l", "club.L", lambda: club_tip("L")),
    ("fx_whip_root_l", "whip.L_1", lambda: Vector(BONES["whip.L_1"].head)),
    ("fx_mantle_tip", "mantle_3", lambda: Vector(BONES["mantle_3"].tail)),
)


def rescale() -> None:
    """Shrink the built squid about the aim pivot: every part, every bone but the root,
    and the effect anchors, so the skinning and the anchors still line up."""
    anchors = {obj.name: scaled(obj.matrix_world.translation) for obj in S.fx_objects}
    for obj in S.parts:
        for vertex in obj.data.vertices:
            vertex.co = scaled(vertex.co)
        obj.data.update()
    bpy.context.view_layer.objects.active = S.rig
    bpy.ops.object.mode_set(mode="EDIT")
    for bone in S.rig.data.edit_bones:
        if bone.name != "root":
            bone.head, bone.tail = scaled(bone.head), scaled(bone.tail)
    bpy.ops.object.mode_set(mode="OBJECT")
    for bone in S.rig.data.bones:
        REST[bone.name] = bone.matrix_local.copy()
    bpy.context.view_layer.update()
    for obj in S.fx_objects:
        obj.matrix_world = Matrix.Translation(anchors[obj.name])
    bpy.context.view_layer.update()


def build_character(*, game_detail: bool = False) -> None:
    build_head()
    build_mantle()
    build_jets()
    for sign in (1, -1):
        build_whip(sign)
    for k in TENTACLES:
        build_tentacle(k)
    build_fx_anchors()
    if game_detail:
        from abyssal_detail import build_game_armour
        build_game_armour(EYE_LAYOUT, HEAD_RADII[0], on_head, jet_points)
    rescale()


# --------------------------------------------------------------------------------------
# Poses and clips
# --------------------------------------------------------------------------------------
# Bone axes: rotation order YZX. body, eyes and mantle bones point forward with Z up, so
# +X pitches the mantle up. Tentacles point back with Z up: +X curls a tentacle up, +Z
# swings it to the squid's right; `flare` turns a radial swing into both. Whips hang
# down with Z forward: +X swings a whip's tip forward; .R mirrors .L as (x, -y, -z).
# Fins point out along their span with Z up: +X flaps the tip down, +Z sweeps it forward.
# "_loc" offsets the whole body in world metres; "_reach.L" / "_reach.R" slide each whip
# bone out along its parent by that many metres.

KEY_POSES: Dict[str, Pose] = {"rest": {}}

# Secondary motion: each listed channel chases its keyed target as a damped spring
# (frequency in Hz, damping ratio), stiffer at the roots and looser toward the tips so
# the arms follow through. The body, eyes and root motion are driven directly; the club
# is damped hard so the hook lands where it is keyed.
SPRINGS: Dict[str, Tuple[float, float]] = {
    "mantle_1": (5.0, 0.75),
    "mantle_2": (4.4, 0.7),
    "mantle_3": (4.0, 0.65),
    "fin.L": (3.0, 0.5),
    "fin.R": (3.0, 0.5),
    **{f"jet.{side}": (6.0, 0.8) for side in "CLR"},
    **{name: spring for side in "LR" for name, spring in zip(whip_bones(side), ((4.6, 0.75), (4.2, 0.7), (3.8, 0.65), (3.5, 0.6), (3.2, 0.56), (3.0, 0.52), (2.8, 0.5), (2.6, 0.48), (3.2, 0.6)))},
    **{name: spring for k in TENTACLES for name, spring in zip(tentacle_bones(k), ((3.4, 0.62), (2.8, 0.52), (2.3, 0.44), (1.9, 0.38)))},
    "_reach.L": (6.0, 0.5),
    "_reach.R": (6.0, 0.5),
}


def hover_motion(phase: float, amount: float) -> Pose:
    """Additive hover: a slow bob and roll, the mantle flexing, fins sculling, a wave
    running down every tentacle out of step with its neighbours and the clubs flexing.
    Whole-number harmonics keep the loops seamless."""

    def wave(harmonic: int, offset: float, amplitude: float) -> float:
        return amount * amplitude * math.sin(2.0 * math.pi * harmonic * phase - offset)

    pose: Pose = {
        "_loc": (wave(1, 1.1, 0.006), wave(1, 2.2, 0.01), wave(1, 0.0, 0.028) + wave(2, 0.6, 0.006)),
        "body": (wave(1, 0.5, 2.0), wave(1, 2.0, 1.5), wave(1, 1.2, 1.0)),
        "mantle_1": (wave(1, 0.9, 1.0), 0.0, 0.0),
        "mantle_2": (wave(1, 1.3, 1.4), 0.0, wave(1, 2.5, 0.8)),
        "mantle_3": (wave(1, 1.7, 1.8), 0.0, wave(1, 2.9, 1.0)),
        "eyes": (wave(2, 0.3, 1.5), 0.0, wave(3, 1.0, 1.2)),
        "fin.L": (wave(2, 0.4, 7.0), wave(2, 1.2, 5.0), 0.0),
        "fin.R": (wave(2, 0.9, 7.0), wave(2, 1.7, -5.0), 0.0),
    }
    for k in TENTACLES:
        for index, name in enumerate(tentacle_bones(k)):
            # The wave travels down the arm and round the crown.
            offset = index * 0.95 + k * 1.05
            x, _, z = flare(k, wave(1, offset, 3.0 + 2.0 * index))
            pose[name] = (x + wave(1, offset + 0.6, 2.5 + 1.5 * index), 0.0, z + wave(1, offset + 1.7, 1.5 + index))
    for side, shift in (("L", 0.0), ("R", 2.1)):
        for index, name in enumerate(whip_bones(side)):
            pose[name] = (wave(1, shift + index * 0.7, 1.0 + 0.25 * index), 0.0, wave(1, shift + index * 0.7 + 1.4, 0.6))
    return pose


# --- Pose helpers ----------------------------------------------------------------------


def cyl(s: float, r: float, theta: float, h0: float = 0.0) -> Vec3:
    """Body-space point at distance r from the mantle axis, at angle theta from dorsal."""
    a = math.radians(theta)
    return (r * math.sin(a), s, h0 + r * math.cos(a))


def compose(body: Pose, *, whip_l: Optional[Sequence[Vec3]] = None, whip_r: Optional[Sequence[Vec3]] = None, tentacles: Optional[Pose] = None, tentacle_paths: Optional[Dict[int, Sequence[Vec3]]] = None, extra: Optional[Pose] = None) -> Pose:
    """A full pose: body channels, tentacles (FK or curves) and both whips along body-space
    curves (the right mirrors the left unless given). Chains are solved in the body's own
    space, so the body may pitch and roll freely on top."""
    pose = merged(body, tentacles or {})
    if extra:
        pose.update(extra)
    compat = IDLE or None
    if tentacle_paths:
        for k, points in tentacle_paths.items():
            pose = shape_chain(pose, tentacle_bones(k), points, compat)
    if whip_l is not None:
        pose = shape_chain(pose, whip_bones("L"), whip_l, compat)
        pose = shape_chain(pose, whip_bones("R"), whip_r if whip_r is not None else mirror_points(whip_l), compat)
    return pose


def tentacle_fan(spread: float, curl: float, *, down: float = 0.0, growth: float = 1.4, per_spread: float = -2.0, pairs: Optional[Dict[int, Tuple[float, float]]] = None) -> Pose:
    """Tentacles as a fan: each flares out by `spread` at the root and curls down by
    `curl` per bone (growing toward the tip); `pairs` overrides (down, curl) for the
    dorsal (1), middle (2) and ventral (3) pairs."""
    out: Pose = {}
    for k in TENTACLES:
        pair = (k - 1) % 3 + 1
        d, c = (pairs or {}).get(pair, (down, curl))
        for index, name in enumerate(tentacle_bones(k)):
            x, y, z = flare(k, spread if index == 0 else per_spread)
            out[name] = (x - (d if index == 0 else c * (1.0 + (growth - 1.0) * (index - 1))), y, z)
    return out


def jets_aim(pitch: float, spread: float = 0.0) -> Pose:
    """Gimbal the nozzles: +pitch tilts the exits up, spread swings the flanks outward."""
    return {"jet.C": (pitch, 0.0, 0.0), "jet.L": (pitch, 0.0, -spread), "jet.R": (pitch, 0.0, spread)}


def fins(flap: float, sweep_back: float, feather: float = 0.0) -> Pose:
    """Both fins: +flap raises the tips, +sweep_back folds them back along the arrowhead."""
    return both({"fin": (-flap, feather, sweep_back)})


def reach(amount: float, right: Optional[float] = None) -> Pose:
    return {"_reach.L": (amount, 0.0, 0.0), "_reach.R": (amount if right is None else right, 0.0, 0.0)}


def shudder(pose: Pose, amount: float, seed: int) -> Pose:
    """A small tremor on the body and tentacles, for tense holds."""
    rng = [math.sin(seed * 12.9898 + i * 78.233) * 43758.5453 % 1.0 - 0.5 for i in range(32)]
    out = dict(pose)
    out["body"] = tuple(v + amount * rng[i] for i, v in enumerate(out.get("body", (0.0, 0.0, 0.0))))
    for i, k in enumerate(TENTACLES):
        name = tentacle_bones(k)[1]
        x, y, z = out.get(name, (0.0, 0.0, 0.0))
        out[name] = (x + amount * 3.0 * rng[i + 4], y, z + amount * 3.0 * rng[i + 12])
    return out


# --- Body poses ------------------------------------------------------------------------

# Idle: hovering with the mantle angled up toward the opponent and the eyes held level on
# them. The whip arms hang in loaded S-curves under the body, clubs cocked forward under
# the arrowhead like a mantis's arms (the near one higher, ready to lash); the tentacles
# stream back in a drooping fan, the tips coiling under.
IDLE_BODY: Pose = {
    "body": (18.0, 0.0, 0.0),
    "mantle_2": (2.0, 0.0, 0.0),
    "mantle_3": (3.0, 0.0, 0.0),
    "eyes": (-12.0, 0.0, 0.0),
    "_loc": (0.0, 0.08, 0.0),
    **fins(4.0, 0.0),
}
IDLE_WHIP_L: Tuple[Vec3, ...] = ((0.12, -0.16, -0.34), (0.16, -0.02, -0.60), (0.18, 0.28, -0.66), (0.19, 0.52, -0.53), (0.19, 0.74, -0.43), (0.18, 0.98, -0.41))
IDLE_WHIP_R: Tuple[Vec3, ...] = ((-0.12, -0.15, -0.34), (-0.16, 0.04, -0.58), (-0.18, 0.34, -0.62), (-0.19, 0.58, -0.50), (-0.18, 0.80, -0.40), (-0.17, 1.00, -0.36))


# Per tentacle S-curves for the idle: (flare, then the downward curl of each bone; a
# negative curl lifts). They droop out of the crown and lift again toward the tips, each
# a little different so the bundle reads as living arms, not a comb.
IDLE_CURLS: Dict[int, Tuple[float, Tuple[float, float, float, float]]] = {
    1: (6.0, (12.0, 16.0, -12.0, -18.0)),
    2: (4.0, (18.0, 18.0, -8.0, -22.0)),
    3: (2.0, (24.0, 14.0, -14.0, -16.0)),
    4: (7.0, (10.0, 18.0, -6.0, -22.0)),
    5: (3.0, (20.0, 14.0, -12.0, -18.0)),
    6: (1.0, (26.0, 10.0, -10.0, -20.0)),
}


def idle_tentacles() -> Pose:
    out: Pose = {}
    for k, (spread, curls) in IDLE_CURLS.items():
        for index, (name, c) in enumerate(zip(tentacle_bones(k), curls)):
            x, y, z = flare(k, spread if index == 0 else -2.0)
            out[name] = (x - c, y, z)
    return out


IDLE: Pose = {}

# Boost: a mantle-first dart. Level, fins folded back, tentacles bunched into a streamline
# and the whips laid back along the belly between them.
BOOST_BODY: Pose = {"body": (2.0, 0.0, 0.0), "eyes": (0.0, 0.0, 0.0), "mantle_2": (0.0, 0.0, 0.0), "mantle_3": (0.0, 0.0, 0.0), **fins(-6.0, 26.0), **jets_aim(0.0), "_loc": (0.0, 0.0, 0.0)}
BOOST_WHIP: Tuple[Vec3, ...] = ((0.12, -0.24, -0.27), (0.15, -0.50, -0.26), (0.16, -0.80, -0.23), (0.16, -1.10, -0.20), (0.15, -1.40, -0.17), (0.14, -1.70, -0.15))
BOOST_TENTACLES = tentacle_fan(-9.0, 1.0, per_spread=-1.0, pairs={1: (-1.0, 0.0), 2: (1.0, 1.0), 3: (3.0, 1.5)})

# Directional swimming: crown strokes (tentacles open for the recovery, then snap shut
# for the power stroke) with a jet pulse, the body leaning into the heading.
SWIM_OPEN = tentacle_fan(26.0, 4.0, per_spread=6.0, pairs={1: (0.0, 4.0), 2: (4.0, 6.0), 3: (8.0, 8.0)})
SWIM_SHUT = tentacle_fan(-8.0, 2.0, per_spread=-2.0, pairs={1: (-2.0, 1.0), 2: (2.0, 2.0), 3: (4.0, 3.0)})
MOVE_FORWARD_BODY: Pose = {"body": (4.0, 0.0, 0.0), "eyes": (-2.0, 0.0, 0.0), **fins(-2.0, 18.0), "_loc": (0.0, -0.02, 0.0)}
MOVE_FORWARD_WHIP: Tuple[Vec3, ...] = ((0.13, -0.22, -0.31), (0.16, -0.42, -0.42), (0.17, -0.70, -0.44), (0.17, -0.98, -0.36), (0.16, -1.22, -0.28), (0.14, -1.45, -0.22))
MOVE_BACK_BODY: Pose = {"body": (34.0, 0.0, 0.0), "eyes": (-26.0, 0.0, 0.0), **fins(16.0, -8.0), **jets_aim(10.0, 6.0), "_loc": (0.0, 0.06, 0.0)}
MOVE_BACK_WHIP_L: Tuple[Vec3, ...] = ((0.16, -0.06, -0.31), (0.20, 0.18, -0.46), (0.22, 0.44, -0.48), (0.22, 0.66, -0.42), (0.21, 0.82, -0.34), (0.20, 0.96, -0.30))
MOVE_BACK_WHIP_R: Tuple[Vec3, ...] = ((-0.16, -0.02, -0.29), (-0.20, 0.22, -0.42), (-0.22, 0.48, -0.42), (-0.22, 0.70, -0.36), (-0.21, 0.86, -0.30), (-0.20, 1.00, -0.27))
MOVE_UP_BODY: Pose = {"body": (44.0, 0.0, 0.0), "eyes": (-34.0, 0.0, 0.0), **fins(-6.0, 20.0), "_loc": (0.0, 0.1, -0.04)}
MOVE_DOWN_BODY: Pose = {"body": (-12.0, 0.0, 0.0), "eyes": (14.0, 0.0, 0.0), **fins(10.0, 10.0), "_loc": (0.0, -0.02, 0.06)}

# Lash: the whips draw back low behind the crown (the body rearing), then crack forward:
# the loop rolls under the body and unrolls into a straight line at the opponent, the
# clubs whipping through a wide rising arc and snapping up past it.
LASH_COIL_BODY: Pose = {"body": (32.0, 0.0, 0.0), "eyes": (-26.0, 0.0, 0.0), **fins(14.0, -6.0), "_loc": (0.0, 0.10, -0.02)}
LASH_COIL_L: Tuple[Vec3, ...] = ((0.16, -0.26, -0.30), (0.21, -0.50, -0.40), (0.24, -0.78, -0.42), (0.25, -1.02, -0.32), (0.24, -1.20, -0.16), (0.22, -1.26, 0.02))
LASH_COIL_R: Tuple[Vec3, ...] = ((-0.16, -0.24, -0.32), (-0.21, -0.48, -0.44), (-0.24, -0.76, -0.48), (-0.25, -1.02, -0.40), (-0.24, -1.22, -0.24), (-0.22, -1.32, -0.06))
LASH_LOOP_BODY: Pose = {"body": (14.0, 0.0, 0.0), "eyes": (-10.0, 0.0, 0.0), **fins(0.0, 10.0), "_loc": (0.0, -0.04, 0.0)}
LASH_LOOP_L: Tuple[Vec3, ...] = ((0.14, 0.04, -0.36), (0.18, 0.10, -0.64), (0.20, -0.14, -0.84), (0.20, -0.44, -0.80), (0.19, -0.66, -0.62), (0.17, -0.78, -0.42))
LASH_ROLL_L: Tuple[Vec3, ...] = ((0.12, 0.22, -0.30), (0.15, 0.50, -0.46), (0.17, 0.62, -0.72), (0.17, 0.44, -0.94), (0.16, 0.16, -0.98), (0.14, -0.06, -0.88))
LASH_STRIKE_BODY: Pose = {"body": (6.0, 0.0, 0.0), "eyes": (-2.0, 0.0, 0.0), **fins(-4.0, 22.0), "_loc": (0.0, -0.12, 0.0)}
LASH_STRIKE_L: Tuple[Vec3, ...] = ((0.13, 0.20, -0.33), (0.15, 0.56, -0.38), (0.15, 0.96, -0.36), (0.13, 1.36, -0.30), (0.10, 1.74, -0.22), (0.07, 2.10, -0.14))
LASH_SNAP_L: Tuple[Vec3, ...] = ((0.13, 0.22, -0.33), (0.15, 0.60, -0.37), (0.15, 1.00, -0.33), (0.12, 1.36, -0.20), (0.09, 1.56, 0.02), (0.06, 1.60, 0.26))
LASH_SAG_BODY: Pose = {"body": (10.0, 0.0, 0.0), "eyes": (-6.0, 0.0, 0.0), **fins(2.0, 8.0), "_loc": (0.0, -0.10, 0.0)}
LASH_SAG_L: Tuple[Vec3, ...] = ((0.13, 0.16, -0.36), (0.15, 0.46, -0.56), (0.16, 0.80, -0.66), (0.16, 1.12, -0.64), (0.15, 1.38, -0.56), (0.13, 1.58, -0.46))

# Embrace: dips, then lunges up and over with the tentacles thrown open like an umbrella
# and the whips spread; then everything clamps round the target under its head (EMBRACE_AT)
# and the mantle drives down toward the Well; then it lets go.
EMBRACE_AT: Vec3 = (0.0, 0.12, -0.62)
EMBRACE_DIP_BODY: Pose = {"body": (30.0, 0.0, 0.0), "eyes": (-22.0, 0.0, 0.0), **fins(10.0, 0.0), "_loc": (0.0, 0.08, -0.06)}
EMBRACE_OPEN_BODY: Pose = {"body": (-8.0, 0.0, 0.0), "eyes": (10.0, 0.0, 0.0), **fins(18.0, -10.0), **jets_aim(-8.0, 8.0), "_loc": (0.0, -0.12, 0.14)}
EMBRACE_OPEN_L: Tuple[Vec3, ...] = ((0.24, -0.06, -0.26), (0.44, 0.06, -0.36), (0.56, 0.26, -0.46), (0.59, 0.50, -0.54), (0.57, 0.74, -0.62), (0.53, 0.96, -0.70))
EMBRACE_CLAMP_BODY: Pose = {"body": (-36.0, 0.0, 0.0), "eyes": (24.0, 0.0, 0.0), **fins(-6.0, 24.0), **jets_aim(-6.0), "_loc": (0.0, -0.14, 0.04)}
EMBRACE_DRIVE_BODY: Pose = {"body": (-62.0, 0.0, 0.0), "eyes": (30.0, 0.0, 0.0), **fins(-8.0, 30.0), **jets_aim(-4.0), "_loc": (0.0, -0.10, -0.12)}
EMBRACE_SETTLE_L: Tuple[Vec3, ...] = ((0.20, -0.10, -0.36), (0.32, 0.02, -0.56), (0.38, 0.22, -0.70), (0.39, 0.46, -0.74), (0.37, 0.70, -0.70), (0.33, 0.92, -0.62))
EMBRACE_RELEASE_BODY: Pose = {"body": (-20.0, 0.0, 0.0), "eyes": (12.0, 0.0, 0.0), **fins(12.0, -4.0), "_loc": (0.0, -0.02, -0.06)}


def embrace_wrap(tightness: float) -> Tuple[List[Vec3], List[Vec3], Dict[int, List[Vec3]]]:
    """Whip coils and tentacle curves wrapped round EMBRACE_AT; tightness 0..1 closes them."""
    ex, es, eh = EMBRACE_AT
    radius = 0.30 - 0.08 * tightness
    whip_l: List[Vec3] = [(0.10, es - 0.20, -0.32)]
    for i in range(7):
        a = math.radians(160.0 - 62.0 * i)  # round the target, from behind over the top
        whip_l.append((0.11 + 0.025 * i, es + radius * math.cos(a), eh + radius * math.sin(a) * (0.9 + 0.1 * tightness)))
    whip_r = [(-x, s, h) for x, s, h in whip_l]
    # Tentacles reach down round the target from behind, their tips curling under it.
    paths: Dict[int, List[Vec3]] = {}
    for k in TENTACLES:
        theta = TENTACLE_ANGLES[k - 1]
        side = math.copysign(1.0, theta)
        lateral = math.sin(math.radians(theta)) * (0.30 - 0.06 * tightness)
        paths[k] = [
            (lateral * 0.9, CROWN[1] - 0.12, CROWN[2] - 0.12),
            (lateral * 1.2, es - 0.30, eh + 0.10),
            (lateral * (1.25 - 0.3 * tightness), es - 0.12, eh - 0.12 + 0.03 * abs(math.cos(math.radians(theta)))),
            (lateral * (0.9 - 0.4 * tightness), es + 0.06, eh - radius * 0.95),
            (side * 0.02, es + 0.22, eh - radius * 0.6),
        ]
    return whip_l, whip_r, paths


# Abyssal Reel: the arms rear back high (the telegraph), shoot forward to their full,
# telescoped length, the hooks catch, then haul in hand over hand until the target is
# yanked to its front.
REEL_REAR_BODY: Pose = {"body": (38.0, 0.0, 0.0), "eyes": (-30.0, 0.0, 0.0), **fins(16.0, -8.0), **jets_aim(6.0, 4.0), "_loc": (0.0, 0.12, 0.02)}
REEL_REAR_L: Tuple[Vec3, ...] = ((0.22, -0.26, -0.26), (0.34, -0.44, -0.14), (0.38, -0.58, 0.08), (0.38, -0.58, 0.34), (0.35, -0.44, 0.54), (0.30, -0.22, 0.64))
REEL_REAR_R: Tuple[Vec3, ...] = ((-0.22, -0.24, -0.28), (-0.34, -0.44, -0.18), (-0.39, -0.62, 0.02), (-0.39, -0.64, 0.28), (-0.36, -0.52, 0.50), (-0.31, -0.32, 0.62))
# The overarm swing between the telegraph and the shot: high and wide past the flanks.
REEL_SWING_BODY: Pose = {"body": (22.0, 0.0, 0.0), "eyes": (-14.0, 0.0, 0.0), **fins(4.0, 10.0), "_loc": (0.0, 0.0, 0.01)}
REEL_SWING_L: Tuple[Vec3, ...] = ((0.24, -0.20, -0.25), (0.37, -0.10, -0.06), (0.40, 0.06, 0.18), (0.39, 0.32, 0.38), (0.35, 0.62, 0.48), (0.30, 0.92, 0.46))
REEL_SHOOT_BODY: Pose = {"body": (4.0, 0.0, 0.0), "eyes": (2.0, 0.0, 0.0), **fins(-6.0, 24.0), **jets_aim(0.0), "_loc": (0.0, -0.14, 0.0)}
REEL_SHOOT_L: Tuple[Vec3, ...] = ((0.20, 0.02, -0.24), (0.31, 0.40, -0.17), (0.34, 0.90, -0.12), (0.32, 1.50, -0.08), (0.27, 2.20, -0.05), (0.21, 3.00, -0.02))
REEL_HAUL_BODY: Pose = {"body": (24.0, 0.0, 0.0), "eyes": (-18.0, 0.0, 0.0), **fins(8.0, 4.0), **jets_aim(4.0, 4.0), "_loc": (0.0, 0.06, 0.0)}
REEL_HAUL_L: Tuple[Vec3, ...] = ((0.18, 0.04, -0.30), (0.26, 0.36, -0.40), (0.29, 0.72, -0.42), (0.28, 1.08, -0.36), (0.24, 1.40, -0.30), (0.18, 1.66, -0.26))
REEL_IN_BODY: Pose = {"body": (22.0, 0.0, 0.0), "eyes": (-16.0, 0.0, 0.0), **fins(6.0, 2.0), "_loc": (0.0, 0.04, 0.0)}
REEL_IN_L: Tuple[Vec3, ...] = ((0.14, -0.08, -0.36), (0.18, 0.08, -0.60), (0.19, 0.34, -0.70), (0.19, 0.62, -0.66), (0.17, 0.86, -0.56), (0.14, 1.04, -0.50))

# Ink Shroud: every arm snaps forward round the head into a closed bud, tips meeting on
# the mantle ahead of the eyes; the whips fold up under the belly to close its base.
SHROUD_BODY: Pose = {"body": (12.0, 0.0, 0.0), "eyes": (-8.0, 0.0, 0.0), **fins(-10.0, 30.0), **jets_aim(-4.0), "_loc": (0.0, 0.02, 0.0)}
SHROUD_WHIP_L: Tuple[Vec3, ...] = ((0.16, -0.04, -0.32), (0.22, 0.14, -0.42), (0.25, 0.34, -0.45), (0.26, 0.52, -0.42), (0.25, 0.66, -0.38), (0.24, 0.78, -0.35))


def shroud_paths(closure: float) -> Dict[int, List[Vec3]]:
    """Tentacle curves sweeping forward round the head: closure 1 meets on the mantle."""
    paths: Dict[int, List[Vec3]] = {}
    for k in TENTACLES:
        theta = TENTACLE_ANGLES[k - 1]
        out = 0.40
        # The dorsal pair dips under the flank nozzles before sweeping forward.
        start = theta + math.copysign(30.0, theta) if abs(theta) < 90.0 else theta
        paths[k] = [
            cyl(CROWN[1] - 0.10, 0.22, start),
            cyl(CROWN[1] + 0.02, out, theta),
            cyl(-0.10, out + 0.01, theta),
            cyl(0.10 + 0.08 * (1.0 - closure), out - 0.03 * closure, theta),
            cyl(0.30, 0.34 - 0.02 * closure + 0.12 * (1.0 - closure), theta * (1.0 - 0.15 * closure)),
            cyl(0.46, 0.31 + 0.22 * (1.0 - closure), theta * (1.0 - 0.3 * closure)),
        ]
    return paths


# Jet Burst: all three jets fire at once and the tentacles flare open wide; the whips are
# flung out to the sides.
BURST_BODY: Pose = {"body": (10.0, 0.0, 0.0), "eyes": (-6.0, 0.0, 0.0), **fins(20.0, -14.0), **jets_aim(4.0, 14.0), "_loc": (0.0, -0.10, 0.02)}
BURST_WHIP_L: Tuple[Vec3, ...] = ((0.20, -0.14, -0.32), (0.42, -0.10, -0.40), (0.66, -0.06, -0.44), (0.90, -0.08, -0.48), (1.10, -0.16, -0.52), (1.24, -0.28, -0.54))
BURST_TENTACLES = tentacle_fan(62.0, -6.0, per_spread=10.0, growth=1.0)

# Launched: tumbling end over end, tentacles and whips flung loose.
TUMBLE_A = tentacle_fan(40.0, -10.0, per_spread=12.0, growth=1.0)
TUMBLE_B = tentacle_fan(14.0, 22.0, per_spread=-8.0, growth=1.2)

# Dunked: jackknifed by the blow, mantle thrown down, arms flung up at the dunker, then a
# spinning plunge; recover fires the jets downward and rights it.
DUNKED_HIT_BODY: Pose = {"body": (-48.0, 0.0, 0.0), "eyes": (20.0, 0.0, 0.0), **fins(24.0, -16.0), "_loc": (0.0, 0.0, -0.08)}
DUNKED_FLUNG = tentacle_fan(34.0, -14.0, per_spread=8.0, growth=1.0, down=-30.0, pairs={1: (-4.0, -10.0)})
DUNKED_FLUNG_WHIP_L: Tuple[Vec3, ...] = ((0.20, -0.30, -0.10), (0.32, -0.46, 0.14), (0.40, -0.54, 0.42), (0.42, -0.56, 0.72), (0.38, -0.52, 1.00), (0.32, -0.44, 1.26))
DUNKED_CURL = tentacle_fan(-6.0, 26.0, per_spread=-6.0, growth=1.3, down=6.0)
DUNKED_CURL_WHIP_L: Tuple[Vec3, ...] = ((0.15, -0.20, -0.34), (0.21, -0.10, -0.56), (0.25, 0.10, -0.66), (0.28, 0.30, -0.64), (0.30, 0.42, -0.52), (0.31, 0.44, -0.40))
RECOVER_FIRE_BODY: Pose = {"body": (64.0, 0.0, 0.0), "eyes": (-50.0, 0.0, 0.0), **fins(16.0, -10.0), **jets_aim(-4.0, 12.0), "_loc": (0.0, 0.04, 0.10)}
RECOVER_RIGHT_BODY: Pose = {"body": (26.0, 0.0, 0.0), "eyes": (-18.0, 0.0, 0.0), **fins(8.0, 0.0), **jets_aim(-6.0, 4.0), "_loc": (0.0, 0.06, 0.04)}


def build_clips() -> None:
    global IDLE
    IDLE = {}
    IDLE = compose(IDLE_BODY, tentacles=idle_tentacles(), whip_l=IDLE_WHIP_L, whip_r=IDLE_WHIP_R)
    idle = IDLE
    mirror = mirror_points

    # Boost and swimming.
    boost = compose(BOOST_BODY, tentacles=BOOST_TENTACLES, whip_l=BOOST_WHIP)
    boost_a = add_pose(boost, {"body": (1.5, 0.0, 1.2), "_loc": (0.0, 0.0, 0.015), **{tentacle_bones(k)[2]: (3.0, 0.0, 0.0) for k in TENTACLES}})
    boost_b = add_pose(boost, {"body": (-1.0, 0.0, -1.0), "_loc": (0.0, 0.0, -0.012), **{tentacle_bones(k)[2]: (-3.0, 0.0, 0.0) for k in TENTACLES}})

    def swim(body: Pose, whip_l: Sequence[Vec3], whip_r: Optional[Sequence[Vec3]], surge: Vec3, open_extra: Pose, shut_extra: Pose) -> Tuple[Pose, Pose]:
        opened = compose(body, tentacles=add_pose(SWIM_OPEN, open_extra), whip_l=whip_l, whip_r=whip_r)
        shut = compose(add_pose(body, {"_loc": surge, "mantle_2": (-2.0, 0.0, 0.0), "mantle_3": (-3.0, 0.0, 0.0)}), tentacles=add_pose(SWIM_SHUT, shut_extra), whip_l=whip_l, whip_r=whip_r)
        return opened, shut

    trail_down = {name: (-24.0 if i == 0 else -8.0, 0.0, 0.0) for k in TENTACLES for i, name in enumerate(tentacle_bones(k))}
    trail_up = {name: ((8.0 if (k - 1) % 3 == 0 else 24.0) if i == 0 else 6.0, 0.0, 0.0) for k in TENTACLES for i, name in enumerate(tentacle_bones(k))}
    sweep_forward = {name: (-46.0 if i == 0 else -12.0, 0.0, 0.0) for k in TENTACLES for i, name in enumerate(tentacle_bones(k))}
    # Spread the crown on intake and trail its tips after the mantle pushes.
    spread = tentacle_fan(14.0, 2.0, per_spread=2.0, down=-6.0)
    fwd_open, fwd_shut = swim(MOVE_FORWARD_BODY, MOVE_FORWARD_WHIP, None, (0, -.064, 0), spread, {})
    fwd_open = add_pose(fwd_open, {"body": (-8, 0, -3), "mantle_2": (3, 0, 0)})
    fwd_shut = add_pose(fwd_shut, {"body": (4, 0, 2)})
    flick = add_pose(fwd_shut, {tentacle_bones(k)[-1]: (-11 if k % 2 else 8, 0, 0) for k in TENTACLES})
    back_open, back_shut = swim(MOVE_BACK_BODY, MOVE_BACK_WHIP_L, MOVE_BACK_WHIP_R, (0.0, 0.04, 0.0), {}, sweep_forward)
    up_open, up_shut = swim(MOVE_UP_BODY, MOVE_FORWARD_WHIP, None, (0.0, 0.0, 0.03), trail_down, trail_down)
    down_open, down_shut = swim(MOVE_DOWN_BODY, IDLE_WHIP_L, IDLE_WHIP_R, (0.0, 0.0, -0.03), trail_up, trail_up)

    # Rear up before the reverse stroke. The clubs stay cocked.
    back_open = add_pose(back_open, {"body": (-9, 0, 4), "mantle_3": (4, 0, 0)})
    back_shut = add_pose(back_shut, {"body": (5, 0, -4)})
    up_open = add_pose(up_open, {"body": (-8, 0, 0), "mantle_2": (-5, 0, 0)})
    down_shut = add_pose(down_shut, {"body": (10, 0, 0), "mantle_2": (5, 0, 0)})

    # Lash.
    tentacles_back = tentacle_fan(16.0, 6.0, per_spread=2.0, growth=1.2)
    lash_coil = compose(LASH_COIL_BODY, tentacles=tentacles_back, whip_l=LASH_COIL_L, whip_r=LASH_COIL_R)
    lash_loop = compose(LASH_LOOP_BODY, tentacles=tentacles_back, whip_l=LASH_LOOP_L)
    lash_roll = compose(add_pose(LASH_LOOP_BODY, {"body": (-4.0, 0.0, 0.0), "_loc": (0.0, -0.04, 0.0)}), tentacles=SWIM_SHUT, whip_l=LASH_ROLL_L)
    lash_strike = compose(LASH_STRIKE_BODY, tentacles=SWIM_SHUT, whip_l=LASH_STRIKE_L)
    lash_snap = compose(LASH_STRIKE_BODY, tentacles=SWIM_SHUT, whip_l=LASH_SNAP_L)
    lash_sag = compose(LASH_SAG_BODY, tentacles=idle_tentacles(), whip_l=LASH_SAG_L)
    lash_settle = compose(add_pose(IDLE_BODY, {"_loc": (0.0, -0.04, 0.0)}), tentacles=idle_tentacles(), whip_l=[(x, s + 0.12, h - 0.04) for x, s, h in IDLE_WHIP_L], whip_r=[(x, s + 0.12, h - 0.04) for x, s, h in IDLE_WHIP_R])
    # The near (right) arm leads the crack by a frame; the far one follows.
    lash_strike_lead = compose(LASH_STRIKE_BODY, tentacles=SWIM_SHUT, whip_l=LASH_ROLL_L, whip_r=mirror(LASH_STRIKE_L))
    lash_snap_lead = compose(LASH_STRIKE_BODY, tentacles=SWIM_SHUT, whip_l=LASH_STRIKE_L, whip_r=mirror(LASH_SNAP_L))

    # Embrace.
    dip = compose(EMBRACE_DIP_BODY, tentacles=tentacle_fan(-4.0, 14.0, growth=1.3), whip_l=[(x + 0.012 * i, s - 0.06, h + 0.04) for i, (x, s, h) in enumerate(IDLE_WHIP_L)], whip_r=[(x - 0.012 * i, s - 0.06, h + 0.04) for i, (x, s, h) in enumerate(IDLE_WHIP_R)])
    umbrella = tentacle_fan(58.0, -14.0, per_spread=6.0, growth=1.0, down=-8.0, pairs={1: (10.0, 2.0)})
    opened = compose(EMBRACE_OPEN_BODY, tentacles=umbrella, whip_l=EMBRACE_OPEN_L)
    opened_wide = compose(add_pose(EMBRACE_OPEN_BODY, {"body": (-14.0, 0.0, 0.0), "_loc": (0.0, -0.04, 0.02)}), tentacles=tentacle_fan(70.0, -18.0, per_spread=4.0, growth=1.0, down=-12.0, pairs={1: (12.0, 2.0)}), whip_l=[(x * 1.1, s + 0.06, h) for x, s, h in EMBRACE_OPEN_L])
    loose_l, loose_r, loose_paths = embrace_wrap(0.0)
    tight_l, tight_r, tight_paths = embrace_wrap(1.0)
    closing = compose(EMBRACE_CLAMP_BODY, tentacle_paths=loose_paths, whip_l=loose_l, whip_r=loose_r)
    clamp = compose(EMBRACE_CLAMP_BODY, tentacle_paths=tight_paths, whip_l=tight_l, whip_r=tight_r)
    drive = compose(EMBRACE_DRIVE_BODY, tentacle_paths=tight_paths, whip_l=tight_l, whip_r=tight_r)
    release = compose(EMBRACE_RELEASE_BODY, tentacles=tentacle_fan(48.0, -10.0, per_spread=6.0, growth=1.0), whip_l=EMBRACE_OPEN_L)

    # Reel.
    rear = compose(REEL_REAR_BODY, tentacles=tentacle_fan(22.0, 4.0, per_spread=4.0), whip_l=REEL_REAR_L, whip_r=REEL_REAR_R)
    rear_tense = shudder(compose(add_pose(REEL_REAR_BODY, {"body": (4.0, 0.0, 0.0), "_loc": (0.0, 0.03, 0.0)}), tentacles=tentacle_fan(28.0, 2.0, per_spread=4.0), whip_l=[(x, s - 0.05, h + 0.04) for x, s, h in REEL_REAR_L], whip_r=[(x, s - 0.05, h + 0.04) for x, s, h in REEL_REAR_R]), 1.5, 3)
    swing = compose(REEL_SWING_BODY, tentacles=tentacle_fan(8.0, 3.0), whip_l=REEL_SWING_L, extra=reach(0.02))
    shoot = compose(REEL_SHOOT_BODY, tentacles=SWIM_SHUT, whip_l=REEL_SHOOT_L, extra=reach(0.07))
    hooked = merged(shoot, {"club.L": (-38.0, 0.0, 6.0), "club.R": (-38.0, 0.0, -6.0), **reach(0.075)})
    haul = compose(REEL_HAUL_BODY, tentacles=tentacle_fan(14.0, 8.0), whip_l=REEL_HAUL_L, extra=reach(0.03))
    haul = merged(haul, {"club.L": (-30.0, 0.0, 4.0), "club.R": (-30.0, 0.0, -4.0)})
    reeled = compose(REEL_IN_BODY, tentacles=tentacle_fan(4.0, 14.0, growth=1.3), whip_l=REEL_IN_L, extra=reach(0.0))
    reeled = merged(reeled, {"club.L": (-20.0, 0.0, 0.0), "club.R": (-20.0, 0.0, 0.0)})

    # Ink Shroud.
    # The clubs close the bud's base side by side, the near one a little further forward.
    shroud_whip_r = [(-x, s + 0.12 * i / 5, h + 0.02 * i / 5) for i, (x, s, h) in enumerate(SHROUD_WHIP_L)]
    bud = compose(SHROUD_BODY, tentacle_paths=shroud_paths(1.0), whip_l=SHROUD_WHIP_L, whip_r=shroud_whip_r)
    bud_almost = compose(SHROUD_BODY, tentacle_paths=shroud_paths(0.85), whip_l=SHROUD_WHIP_L, whip_r=shroud_whip_r)
    bud_closing = compose(SHROUD_BODY, tentacle_paths=shroud_paths(0.55), whip_l=[(x, s - 0.06, h - 0.06) for x, s, h in SHROUD_WHIP_L], whip_r=[(x, s - 0.06, h - 0.06) for x, s, h in shroud_whip_r])
    bud_hold = shudder(bud, 1.2, 7)
    # The first frame of the snap: every arm drops and flares, the dorsal pair ducking
    # under the flank nozzles before they all sweep forward.
    bud_start = merged(idle, add_pose(tentacle_fan(16.0, 4.0, pairs={1: (22.0, 4.0)}), {}))
    bud_open = compose(add_pose(SHROUD_BODY, {"body": (4.0, 0.0, 0.0)}), tentacle_paths=shroud_paths(0.35), whip_l=[(x, s - 0.1, h - 0.12) for x, s, h in SHROUD_WHIP_L], whip_r=[(x, s - 0.1, h - 0.12) for x, s, h in shroud_whip_r])

    # Jet Burst.
    burst = compose(BURST_BODY, tentacles=BURST_TENTACLES, whip_l=BURST_WHIP_L)
    burst_peak = compose(add_pose(BURST_BODY, {"body": (6.0, 0.0, 0.0), "_loc": (0.0, -0.06, 0.02)}), tentacles=tentacle_fan(70.0, -10.0, per_spread=12.0, growth=1.0), whip_l=[(x * 1.06, s - 0.04, h + 0.06) for x, s, h in BURST_WHIP_L])
    burst_settle = compose(add_pose(IDLE_BODY, {"_loc": (0.0, -0.04, 0.0)}), tentacles=tentacle_fan(28.0, 2.0, per_spread=4.0), whip_l=[(x * 0.6 + 0.05, s * 0.5 + 0.3, h) for x, s, h in BURST_WHIP_L])

    # Helpless: end over end, arms flung loose and flailing out of step.
    tumble = []
    for i in range(5):
        spin = {"body": (18.0 - 90.0 * i, 6.0 * math.sin(i * 1.7), 8.0 * math.sin(i * 2.3)), "_loc": (0.0, 0.0, 0.0), **fins(14.0 * (-1) ** i, 0.0)}
        flail = TUMBLE_A if i % 2 == 0 else TUMBLE_B
        # Flung outward, never toward each other.
        whips_flail = {name: ((24.0 if (i + j) % 2 == 0 else -18.0), 0.0, (12.0 if i % 2 == 0 else 3.0) * (1 if name.startswith("whip.L") or name == "club.L" else -1)) for j, name in enumerate(whip_bones("L") + whip_bones("R"))}
        tumble.append(merged(merged(spin, flail), whips_flail))

    # Dunked and recover.
    hit = compose(DUNKED_HIT_BODY, tentacles=DUNKED_FLUNG, whip_l=DUNKED_FLUNG_WHIP_L)
    spin_a = compose(add_pose(DUNKED_HIT_BODY, {"body": (-12.0, 120.0, 0.0), "_loc": (0.0, 0.0, -0.06)}), tentacles=add_pose(DUNKED_FLUNG, tentacle_fan(-6.0, 6.0)), whip_l=[(x * 1.1, s, h * 0.9) for x, s, h in DUNKED_FLUNG_WHIP_L])
    spin_b = compose(add_pose(DUNKED_HIT_BODY, {"body": (-20.0, 240.0, 0.0), "_loc": (0.0, 0.0, -0.10)}), tentacles=add_pose(DUNKED_CURL, tentacle_fan(10.0, -8.0)), whip_l=DUNKED_CURL_WHIP_L)
    curled = compose(add_pose(DUNKED_HIT_BODY, {"body": (-24.0, 360.0, 0.0), "_loc": (0.0, 0.0, -0.12)}), tentacles=DUNKED_CURL, whip_l=DUNKED_CURL_WHIP_L)
    curled_start = merged(curled, {"body": (curled["body"][0], 0.0, curled["body"][2])})
    fire = compose(RECOVER_FIRE_BODY, tentacles=tentacle_fan(44.0, -8.0, per_spread=6.0, growth=1.0, down=-20.0, pairs={1: (14.0, 4.0), 2: (0.0, -4.0)}), whip_l=BURST_WHIP_L)
    righting = compose(RECOVER_RIGHT_BODY, tentacles=tentacle_fan(18.0, 6.0, per_spread=2.0, pairs={1: (10.0, 8.0)}), whip_l=[(x * 0.7 + 0.04, s * 0.6 + 0.2, h) for x, s, h in BURST_WHIP_L])

    KEY_POSES.update({
        "idle": idle, "boost": boost, "swim_open": fwd_open, "swim_shut": fwd_shut, "back_shut": back_shut,
        "lash_coil": lash_coil, "lash_loop": lash_loop, "lash_roll": lash_roll, "lash_strike": lash_strike, "lash_snap": lash_snap,
        "embrace_open": opened_wide, "embrace_clamp": clamp, "embrace_drive": drive,
        "reel_rear": rear, "reel_shoot": hooked, "reel_haul": haul, "reel_in": reeled,
        "bud": bud, "burst": burst_peak, "tumble": tumble[1], "dunked_hit": hit, "recover_fire": fire,
    })

    def flex(tentacle: Vec3, whip: Vec3) -> Pose:
        """Every chain bone bent the same way: the review flex of the skinning."""
        pose: Pose = dict(PARTED)
        pose.update({name: tentacle for k in TENTACLES for name in tentacle_bones(k)})
        for side in "LR":
            # The whips hang straight down at rest with identical bone frames, so the same
            # values bend both the same way and they never swing into each other.
            for name in whip_bones(side)[1:]:
                pose[name] = whip
        pose.update(both({"fin": (tentacle[0] * 0.8, 0.0, tentacle[2] * 0.8)}))
        return pose

    def loop(frames: int, poses: Sequence[Pose], ease: str = "spline") -> Tuple[Key, ...]:
        step = frames / len(poses)
        return tuple(Key(1 + round(step * i), pose, ease) for i, pose in enumerate(poses)) + (Key(frames + 1, poses[0], ease),)

    S.clips = (
        Clip("idle", 48, (Key(1, idle), Key(49, idle)), loop=True, notes="coiled hover: mantle up at the opponent, whips cocked forward under the arrowhead, tentacles undulating"),
        Clip("boost", 24, loop(24, (boost, boost_a, boost, boost_b)), loop=True, hover=0.0, notes="mantle-first dart: level, fins folded, tentacles and whips streamlined behind, buffeting"),
        Clip("move_forward", 24, (Key(1, fwd_open), Key(10, fwd_shut, "out"), Key(15, flick), Key(25, fwd_open)), loop=True, hover=0.0, snap=1.3, notes="swimming at the opponent: mantle level, a crown stroke and a jet pulse per loop"),
        Clip("move_back", 24, (Key(1, back_open), Key(10, back_shut, "out"), Key(16, back_shut), Key(25, back_open)), loop=True, hover=0.0, snap=1.3, notes="backing off: reared up, clubs raised, the crown sweeping forward to shove it back"),
        Clip("move_up", 24, (Key(1, up_open), Key(10, up_shut, "out"), Key(16, up_shut), Key(25, up_open)), loop=True, hover=0.0, snap=1.3, notes="climbing: mantle steeply up, tentacles stroking down beneath it"),
        Clip("move_down", 24, (Key(1, down_open), Key(10, down_shut, "out"), Key(16, down_shut), Key(25, down_open)), loop=True, hover=0.0, snap=1.3, notes="dropping: mantle tipped down, tentacles streaming up behind"),
        Clip(
            "launch",
            36,
            (
                Key(1, idle),
                Key(3, idle),
                Key(7, lash_coil, "out"),
                Key(8, lash_loop, "in"),
                # The crack is keyed early inside the active frames so that, with the
                # springs' lag, the near arm lies level at the impact cue (frame 10).
                Key(8.7, lash_roll, "linear"),
                Key(9.3, lash_strike_lead, "linear"),
                Key(10.3, lash_snap_lead, "out"),
                Key(11.5, lash_snap),
                Key(17, lash_sag),
                Key(25, lash_settle),
                Key(32, idle),
                Key(36, idle),
            ),
            hover=0.3,
            snap=2.1,
            notes="Lash: whips draw back low as it rears, then crack forward, the loop rolling under the body into a straight line; the clubs snap up past the target",
        ),
        Clip(
            "dunk",
            48,
            (
                Key(1, idle),
                Key(2, idle),
                Key(6, dip),
                Key(12, opened, "out"),
                Key(16, opened_wide),
                Key(18, closing, "in"),
                Key(20, clamp, "out"),
                Key(22, merged(clamp, {"body": (-46.0, 0.0, 0.0), "_loc": (0.0, -0.13, -0.02)})),
                Key(28, drive),
                Key(31, merged(drive, {"_loc": (0.0, -0.08, -0.16)})),
                Key(35, release, "out"),
                Key(38, compose(add_pose(EMBRACE_RELEASE_BODY, {"body": (10.0, 0.0, 0.0)}), tentacles=tentacle_fan(30.0, 0.0, pairs={1: (8.0, 4.0)}), whip_l=EMBRACE_SETTLE_L)),
                Key(42, compose(add_pose(IDLE_BODY, {"body": (-6.0, 0.0, 0.0)}), tentacles=tentacle_fan(18.0, 4.0, pairs={1: (8.0, 6.0)}), whip_l=[(x + 0.015 * i, s, h) for i, (x, s, h) in enumerate(IDLE_WHIP_L)], whip_r=[(x - 0.015 * i, s, h) for i, (x, s, h) in enumerate(IDLE_WHIP_R)])),
                Key(48, idle),
            ),
            hover=0.2,
            snap=1.5,
            notes="Embrace: a dip, then it lunges up and over with the tentacles thrown open like an umbrella; arms and tentacles clamp round the target under its head and the mantle drives down toward the Well; then it lets go",
        ),
        Clip(
            "reel",
            48,
            (
                Key(1, idle),
                Key(6, rear, "out"),
                Key(11, rear_tense),
                Key(13, swing, "in"),
                Key(15, shoot, "out"),
                Key(16, hooked),
                Key(19, haul),
                Key(25, compose(add_pose(REEL_HAUL_BODY, {"body": (4.0, 0.0, 0.0), "_loc": (0.0, 0.04, 0.0)}), tentacles=tentacle_fan(10.0, 10.0), whip_l=[(x, s * 0.75 + 0.1, h - 0.06) for x, s, h in REEL_HAUL_L], extra=reach(0.01))),
                Key(32, reeled),
                Key(40, merged(reeled, {"body": (20.0, 0.0, 0.0)})),
                Key(48, idle),
            ),
            hover=0.25,
            snap=1.8,
            notes="Abyssal Reel: arms rear back high (telegraph), shoot to full telescoped length, the hooks catch, then it hauls the target in to its front",
        ),
        Clip(
            "parry",
            28,
            (Key(1, idle), Key(2, bud_start, "linear"), Key(3, bud_closing, "linear"), Key(4, bud_almost, "linear"), Key(5, bud, "out"), Key(12, bud_hold), Key(20, bud), Key(26, bud_open), Key(28, bud_open)),
            hover=0.2,
            snap=2.0,
            notes="Ink Shroud: every arm snaps forward round the head into a closed bud, tips meeting on the mantle; then it slowly opens",
        ),
        Clip(
            "break",
            14,
            (Key(1, idle), Key(3, burst, "out"), Key(5, burst_peak), Key(9, burst_settle), Key(14, burst_settle)),
            hover=0.0,
            snap=1.6,
            notes="Jet Burst: all three jets fire at once, the tentacles flare wide and the whips are flung out",
        ),
        Clip("helpless", 48, tuple(Key(1 + 12 * i, pose, "linear") for i, pose in enumerate(tumble)), loop=True, hover=0.0, notes="launched: tumbling end over end, arms flung loose"),
        Clip(
            "dunked",
            17,
            (Key(1, idle), Key(2, hit, "out"), Key(6, spin_a, "linear"), Key(11, spin_b, "linear"), Key(17, curled)),
            hover=0.0,
            snap=1.4,
            camera_azimuth=-40.0,
            camera_elevation=20.0,
            notes="dunked: jackknifed mantle-down, arms flung up at the dunker, spinning as it plunges, then curling in",
        ),
        Clip(
            "recover",
            18,
            (Key(1, curled_start), Key(4, fire, "out"), Key(10, righting), Key(18, idle)),
            hover=0.4,
            camera_azimuth=-40.0,
            camera_elevation=20.0,
            notes="recover: the jets swing down and fire, the arms flare and it rights itself into the hover",
        ),
        Clip(
            "tentacle_cycle",
            96,
            (
                Key(1, PARTED),
                Key(20, flex((22.0, 0.0, 0.0), (10.0, 0.0, 0.0))),
                Key(44, flex((-22.0, 0.0, 0.0), (-8.0, 0.0, 0.0))),
                Key(64, flex((0.0, 0.0, 22.0), (0.0, 0.0, 9.0))),
                Key(84, flex((0.0, 25.0, -18.0), (0.0, 20.0, -9.0))),
                Key(96, PARTED),
            ),
            hover=0.0,
            camera_azimuth=-60.0,
            camera_elevation=14.0,
            notes="review only: every chain curls up, down, sideways and twists, to check the skinning",
        ),
    )


# Real-time effect cues per clip, in clip frames (24 fps, first frame 1), using the cue
# types the game already draws (see vanguard_model_v2.py). The game maps each gameplay
# phase onto these clips' frame ranges (src/view/fighter3d/clipMapping.ts).
FX_EVENTS: Dict[str, List[Dict[str, object]]] = {
    "idle": [],
    "boost": [{"type": "boost", "start": 1, "end": 24}],
    "move_forward": [],
    "move_back": [],
    "move_up": [],
    "move_down": [],
    "launch": [
        {"type": "charge", "start": 3, "end": 8},
        {"type": "thrust", "start": 8, "end": 13},
        {"type": "impact", "frame": 10},
        {"type": "exposed", "start": 14, "end": 30},
    ],
    "dunk": [
        {"type": "charge", "start": 4, "end": 18},
        {"type": "lift", "start": 8, "end": 17},
        {"type": "thrust", "start": 18, "end": 23},
        {"type": "impact", "frame": 20},
        {"type": "exposed", "start": 26, "end": 46},
    ],
    "reel": [
        {"type": "charge", "start": 1, "end": 13},
        {"type": "thrust", "start": 13, "end": 19},
        {"type": "impact", "frame": 16},
        {"type": "exposed", "start": 22, "end": 46},
    ],
    "parry": [{"type": "shield", "start": 3, "end": 24}, {"type": "flare", "frame": 4}],
    "break": [{"type": "boost", "start": 1, "end": 8}, {"type": "shatter", "frame": 3}, {"type": "exposed", "start": 4, "end": 14}],
    "helpless": [{"type": "tumble", "start": 1, "end": 48}, {"type": "exposed", "start": 1, "end": 48}],
    "dunked": [{"type": "slam", "frame": 2}, {"type": "exposed", "start": 1, "end": 17}],
    "recover": [{"type": "exposed", "start": 1, "end": 3}, {"type": "boost", "start": 3, "end": 12}, {"type": "unfurl", "frame": 4}, {"type": "trail", "start": 5, "end": 14}],
    "tentacle_cycle": [],
}
CHECK_PAIRS: Tuple[Tuple[str, str], ...] = (
    ("whip.L", "hull"),
    ("whip.R", "hull"),
    ("whip.L", "whip.R"),
    ("whip.L", "jets"),
    ("whip.R", "jets"),
    ("whip.L", "fin.L"),
    ("whip.R", "fin.R"),
    *((f"tentacle_{k}", "hull") for k in TENTACLES),
    *((f"tentacle_{k}", "jets") for k in TENTACLES),
)


# --------------------------------------------------------------------------------------
# Clipping check
# --------------------------------------------------------------------------------------

# The arms are seated in the head and crown, so their first few centimetres always sit
# inside the body and turn in their sockets: overlaps there are ignored.
ROOT_ZONE = 0.12
# The bind pose hangs the whips straight down 16 cm apart, so their clubs touch; the
# check's baseline (and the rest stills) part them so no real contact hides in it.
PARTED: Pose = {"whip.L_1": (0.0, 0.0, 20.0), "whip.R_1": (0.0, 0.0, -20.0)}
# Frames that must be clean: the reads each clip exists for.
HERO_FRAMES: Dict[str, Tuple[int, ...]] = {
    "idle": (1, 13, 25, 37),
    "boost": (1, 13),
    "launch": (7, 10, 11, 12),
    "dunk": (12, 16, 20, 28),
    "reel": (6, 11, 15, 16, 19, 32),
    "parry": (5, 12, 20),
    "break": (3, 5),
    "recover": (10, 18),
}


def chain_roots() -> Dict[str, Vector]:
    roots = {f"whip.{side}": (S.rig.matrix_world @ S.rig.pose.bones[f"whip.{side}_1"].head) for side in "LR"}
    roots.update({f"tentacle_{k}": (S.rig.matrix_world @ S.rig.pose.bones[tentacle_bones(k)[0]].head) for k in TENTACLES})
    return roots


def region_data() -> Dict[str, Tuple[object, List[Vector]]]:
    bpy.context.view_layer.update()
    depsgraph = bpy.context.evaluated_depsgraph_get()
    data: Dict[str, Tuple[List[Vector], List[Tuple[int, ...]]]] = {}
    for obj in S.parts:
        evaluated = obj.evaluated_get(depsgraph)
        mesh = evaluated.to_mesh()
        verts, polys = data.setdefault(obj["gw_group"], ([], []))
        base = len(verts)
        verts.extend(obj.matrix_world @ v.co for v in mesh.vertices)
        polys.extend(tuple(base + i for i in p.vertices) for p in mesh.polygons)
        evaluated.to_mesh_clear()
    out = {}
    for group, (verts, polys) in data.items():
        centroids = [sum((verts[i] for i in poly), Vector()) / len(poly) for poly in polys]
        out[group] = (BVHTree.FromPolygons(verts, polys), centroids)
    return out


def overlaps() -> Dict[str, int]:
    regions = region_data()
    roots = chain_roots()
    counts = {}
    for a, b in CHECK_PAIRS:
        (tree_a, cent_a), (tree_b, cent_b) = regions[a], regions[b]
        hits = 0
        for i, j in tree_a.overlap(tree_b):
            if a in roots and (cent_a[i] - roots[a]).length < ROOT_ZONE:
                continue
            if b in roots and (cent_b[j] - roots[b]).length < ROOT_ZONE:
                continue
            hits += 1
        counts[f"{a} x {b}"] = hits
    return counts


def check_clipping(names: Sequence[str]) -> Dict[str, object]:
    """Report frames where the arms pass into the body, the jets, the fins or each other,
    above the rest pose. Every frame is sampled; hero frames are listed and must be clean."""
    apply_pose(PARTED)
    baseline = overlaps()
    report: Dict[str, object] = {}
    hero_hits: Dict[str, Dict[str, int]] = {}
    for clip in S.clips:
        if names and clip.name not in names:
            continue
        per_pair: Dict[str, List[Tuple[int, int]]] = {}
        for frame, pose in enumerate(clip_poses(clip), start=1):
            apply_pose(pose)
            for pair, count in overlaps().items():
                excess = count - baseline[pair]
                if excess > 0:
                    per_pair.setdefault(pair, []).append((frame, excess))
                    if frame in HERO_FRAMES.get(clip.name, ()):
                        hero_hits.setdefault(f"{clip.name}:{frame}", {})[pair] = excess
        report[clip.name] = {
            pair: {"frames": f"{hits[0][0]}-{hits[-1][0]}", "framesHit": len(hits), "of": clip.frames, "maxTriangles": max(c for _, c in hits), "perFrame": {str(f): c for f, c in hits}}
            for pair, hits in per_pair.items()
        }
    for name, pose in S.key_poses.items():
        apply_pose(pose)
        report[f"pose:{name}"] = {pair: count - baseline[pair] for pair, count in overlaps().items() if count > baseline[pair]}
    apply_pose({})
    report["heroFrames"] = {clip: list(frames) for clip, frames in HERO_FRAMES.items()}
    report["heroFrameHits"] = hero_hits
    report["rootZoneMetres"] = ROOT_ZONE
    report["baseline"] = baseline
    S.clipping_path.parent.mkdir(parents=True, exist_ok=True)
    S.clipping_path.write_text(common.json.dumps(report, indent=2) + "\n", encoding="utf-8")
    for name, value in report.items():
        if name not in ("baseline", "heroFrames"):
            print(f"CLIPPING {name}: {common.json.dumps(value)}")
    return report


# --------------------------------------------------------------------------------------
# Baking and review renders
# --------------------------------------------------------------------------------------


def bake_clip(clip: Clip) -> bpy.types.Action:
    """The shared bake, plus the telescoping whip bones' translation."""
    S.rig.animation_data_create()
    action = bpy.data.actions.new(f"{S.prefix}_{clip.name}")
    action.use_fake_user = True
    S.rig.animation_data.action = action
    for frame, pose in enumerate(clip_poses(clip), start=1):
        apply_pose(pose)
        for pose_bone in S.rig.pose.bones:
            pose_bone.keyframe_insert("rotation_euler", frame=frame)
        S.rig.pose.bones["root"].keyframe_insert("location", frame=frame)
        for names in REACH_BONES.values():
            for name in names:
                S.rig.pose.bones[name].keyframe_insert("location", frame=frame)
    return action


GAME_VIEW = -62.0
# Where the review camera looks and how much it frames (orthographic metres) per clip.
CLIP_FRAMING: Dict[str, Tuple[Vec3, float]] = {
    "launch": ((0.0, -0.45, 0.95), 4.2),
    "reel": ((0.0, -0.75, 0.95), 4.8),
    "dunk": ((0.0, -0.2, 0.85), 3.8),
    "helpless": ((0.0, 0.0, 1.0), 3.8),
    "break": ((0.0, -0.1, 0.95), 3.8),
    "tentacle_cycle": ((0.0, 0.0, 0.95), 3.6),
}
DEFAULT_FRAMING: Tuple[Vec3, float] = ((0.0, -0.1, 0.95), 3.4)


def render_clips(camera: bpy.types.Object, names: Sequence[str]) -> None:
    scene = bpy.context.scene
    for clip in S.clips:
        if names and clip.name not in names:
            continue
        S.rig.animation_data.action = bpy.data.actions[f"{S.prefix}_{clip.name}"]
        scene.frame_start, scene.frame_end = 1, clip.frames
        target, scale = CLIP_FRAMING.get(clip.name, DEFAULT_FRAMING)
        place_camera(camera, Shot(clip.name, clip.camera_azimuth, clip.camera_elevation, target, scale, size=(512, 512)))
        out_dir = S.clips_dir / clip.name
        out_dir.mkdir(parents=True, exist_ok=True)
        for old in out_dir.glob("*.png"):
            old.unlink()
        scene.render.filepath = str(out_dir / "####")
        bpy.ops.render.render(animation=True)
    S.rig.animation_data.action = None
    apply_pose({})


HERO_TARGET: Vec3 = (0.0, -0.08, 0.95)
VIEWS: Tuple[Tuple[str, float, float], ...] = (("game", GAME_VIEW, 8.0), ("front", 0.0, 6.0), ("three_quarter", -38.0, 16.0), ("side", -90.0, 4.0), ("top", -90.0, 62.0), ("back", 150.0, 10.0))


def render_stills(camera: bpy.types.Object) -> None:
    apply_pose(PARTED)
    for name, azimuth, elevation in (("front", 0.0, 6.0), ("three_quarter", -40.0, 12.0), ("side", -90.0, 4.0), ("back", 180.0, 6.0)):
        place_camera(camera, Shot(name, azimuth, elevation, (0.0, 0.0, 0.85), 3.0, size=(700, 700)))
        render_to(STILLS_DIR / f"rest_{name}.png")
    apply_pose(IDLE)
    for name, azimuth, elevation in VIEWS:
        place_camera(camera, Shot(name, azimuth, elevation, HERO_TARGET, 2.9, size=(900, 900)))
        render_to(STILLS_DIR / f"hero_{name}.png")
    for name, azimuth, elevation, target, scale in (
        ("eyes", -70.0, 6.0, (0.0, 0.0, 1.0), 0.75),
        ("club", -75.0, 6.0, None, 0.7),
        ("jets", 140.0, 14.0, (0.0, 0.35, 1.15), 0.8),
        ("arrowhead", -60.0, 20.0, None, 0.9),
    ):
        if target is None:
            bone = "club.R" if name == "club" else "mantle_3"
            centre = (S.rig.matrix_world @ S.rig.pose.bones[bone].matrix).translation
            target = tuple(centre)
        place_camera(camera, Shot(name, azimuth, elevation, target, scale, size=(700, 700)))
        render_to(STILLS_DIR / f"detail_{name}.png")
    # The far game camera: about the size it shows in a match.
    place_camera(camera, Shot("far", GAME_VIEW, 8.0, (0.0, 0.0, 1.0), 3.6, size=(180, 180)))
    render_to(STILLS_DIR / "far_game.png")
    apply_pose({})


def render_poses(camera: bpy.types.Object, names: Sequence[str] = ()) -> None:
    for name, pose in KEY_POSES.items():
        if names and name not in names:
            continue
        apply_pose(pose)
        for label, azimuth, elevation in (("game", GAME_VIEW, 8.0), ("front", -20.0, 8.0), ("top", -90.0, 60.0)):
            place_camera(camera, Shot(label, azimuth, elevation, HERO_TARGET, 3.6, size=(480, 480)))
            render_to(POSES_DIR / f"{name}_{label}.png")
    apply_pose({})


# --------------------------------------------------------------------------------------
# Size comparison with the other fighters
# --------------------------------------------------------------------------------------


def evaluated_points(objects: Iterable[bpy.types.Object]) -> List[Vector]:
    bpy.context.view_layer.update()
    depsgraph = bpy.context.evaluated_depsgraph_get()
    points: List[Vector] = []
    for obj in objects:
        if obj.type != "MESH":
            continue
        evaluated = obj.evaluated_get(depsgraph)
        mesh = evaluated.to_mesh()
        points.extend(obj.matrix_world @ v.co for v in mesh.vertices)
        evaluated.to_mesh_clear()
    return points


def extent(points: Sequence[Vector]) -> Dict[str, object]:
    lo = Vector((min(p.x for p in points), min(p.y for p in points), min(p.z for p in points)))
    hi = Vector((max(p.x for p in points), max(p.y for p in points), max(p.z for p in points)))
    size = hi - lo
    # Reach from the aim pivot in the game camera's view plane (turned 62 degrees).
    az = math.radians(GAME_VIEW)
    right = Vector((math.cos(az), math.sin(az), 0.0))
    pivot = Vector((0.0, 0.0, 1.0))
    reach = max(math.hypot((p - pivot).dot(right), p.z - pivot.z) for p in points)
    return {
        "width": round(size.x, 3), "length": round(size.y, 3), "height": round(size.z, 3),
        "bottom": round(lo.z, 3), "top": round(hi.z, 3), "boxVolume": round(size.x * size.y * size.z, 3),
        "gameViewReachFromPivot": round(reach, 3),
    }


def toon_from_principled(material: bpy.types.Material) -> bpy.types.Material:
    """A cel material matching an imported glTF material's colour, for the lineup."""
    node = material.node_tree.nodes.get("Principled BSDF") if material.node_tree else None
    if node is None:
        return S.materials["armor"]
    def to_hex(colour) -> str:
        channels = []
        for c in colour[:3]:
            c = max(0.0, min(1.0, c))
            channels.append(round(255 * (c * 12.92 if c <= 0.0031308 else 1.055 * c ** (1 / 2.4) - 0.055)))
        return "#" + "".join(f"{c:02x}" for c in channels)
    spec: Dict[str, object] = {"base": to_hex(node.inputs["Base Color"].default_value), "metallic": node.inputs["Metallic"].default_value}
    if node.inputs["Emission Strength"].default_value > 0.0:
        spec.update({"emission": to_hex(node.inputs["Emission Color"].default_value), "strength": node.inputs["Emission Strength"].default_value})
    return common.build_toon_material(f"lineup_{material.name}", spec)


def compare_sizes(camera: bpy.types.Object) -> Dict[str, Dict[str, object]]:
    """Import the other fighters' GLBs (read-only), pose each at the first frame of its
    idle, and render all three alone from the same cameras; record their extents."""
    report: Dict[str, Dict[str, object]] = {}
    apply_pose(IDLE)
    own = [S.rig, *S.parts]
    report["Abyssal"] = extent(evaluated_points(S.parts))
    shots = (("game", GAME_VIEW, 8.0), ("front", 0.0, 6.0))
    for label, azimuth, elevation in shots:
        place_camera(camera, Shot(label, azimuth, elevation, (0.0, 0.0, 1.0), 3.6, size=(600, 600)))
        render_to(STILLS_DIR / f"size_Abyssal_{label}.png")
    for obj in own:
        obj.hide_render = True
    for name, filename, action_name in OTHER_FIGHTERS:
        before = set(bpy.data.objects)
        bpy.ops.import_scene.gltf(filepath=str(GLB_PATH.with_name(filename)))
        imported = [obj for obj in bpy.data.objects if obj not in before]
        armature = next(obj for obj in imported if obj.type == "ARMATURE")
        action = bpy.data.actions.get(action_name)
        armature.animation_data_create()
        armature.animation_data.action = action
        if hasattr(armature.animation_data, "action_slot") and action is not None and len(action.slots):
            armature.animation_data.action_slot = action.slots[0]
        bpy.context.scene.frame_set(1)
        meshes = [obj for obj in imported if obj.type == "MESH" and any(m.type == "ARMATURE" for m in obj.modifiers)]
        for obj in meshes:
            for slot in obj.material_slots:
                if slot.material is not None:
                    slot.material = toon_from_principled(slot.material)
            if "outline" not in S.materials:
                continue
            obj.data.materials.append(S.materials["outline"])
            outline = obj.modifiers.new("Outline", "SOLIDIFY")
            outline.thickness = common.TOON_OUTLINE_WIDTH
            outline.offset = 1.0
            outline.use_flip_normals = True
            outline.use_rim = False
            outline.material_offset = len(obj.material_slots) - 1
            outline.show_viewport = False
        report[name] = extent(evaluated_points(meshes))
        for label, azimuth, elevation in shots:
            place_camera(camera, Shot(label, azimuth, elevation, (0.0, 0.0, 1.0), 3.6, size=(600, 600)))
            render_to(STILLS_DIR / f"size_{name}_{label}.png")
        for obj in imported:
            bpy.data.objects.remove(obj, do_unlink=True)
    for action in [a for a in bpy.data.actions if not a.name.startswith(f"{S.prefix}_")]:
        bpy.data.actions.remove(action)
    for obj in own:
        obj.hide_render = False
    bpy.context.scene.frame_set(1)
    apply_pose({})
    (REVIEW_DIR / f"{ASSET_ID}.sizes.json").write_text(common.json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print("SIZES", common.json.dumps(report))
    return report


S.prefix = "AB"
S.asset_id = ASSET_ID
S.collection_name = "Abyssal"
S.palette = PALETTE
S.bones = BONES
S.group_for_bone = group_for_bone
S.springs = SPRINGS
S.hover_motion = hover_motion
S.ik_chains = ()
S.key_poses = KEY_POSES
S.check_pairs = CHECK_PAIRS
S.fx_events = FX_EVENTS
S.glb_path = GLB_PATH
S.fx_events_path = FX_EVENTS_PATH
S.metrics_path = METRICS_PATH
S.clipping_path = CLIPPING_PATH
S.clips_dir = CLIPS_DIR


def main() -> None:
    if tuple(bpy.app.version) != EXPECTED_BLENDER_VERSION:
        print(f"WARNING: expected Blender {EXPECTED_BLENDER_VERSION}, running {bpy.app.version_string}")
    options = parse_args(sys.argv)
    S.style = options["style"]
    clear_scene()
    camera = setup_scene()
    build_materials()
    build_rig()
    S.rig.data.pose_position = "REST"
    build_character(game_detail=options["export"])
    if S.style == "toon":
        apply_outlines()
    S.rig.data.pose_position = "POSE"
    build_clips()
    for clip in S.clips:
        bake_clip(clip)
    if S.rig.animation_data:
        S.rig.animation_data.action = None
    apply_pose({})
    write_metrics()
    if options["check"]:
        check_clipping(options["clips"] or [])
    if options["stills"]:
        render_stills(camera)
        compare_sizes(camera)
    if options["poses"]:
        render_poses(camera, options["pose_names"])
    if options["clips"] is not None:
        render_clips(camera, options["clips"])
    if options["export"]:
        export_glb()
    if options["save"]:
        bpy.ops.wm.save_as_mainfile(filepath=str(SOURCE_BLEND_PATH), compress=True)


main()
