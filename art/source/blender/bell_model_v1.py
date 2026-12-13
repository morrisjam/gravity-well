"""Model, rig and animate the Bell (working name; the reliquary bell from the opening) from
one scripted Blender source.

Run with Blender 5.2.0 from the repository root (on homebox only through
/home/james/gwrev-render/bin/hb_blender, and only for builds and checks):
  blender --background --factory-startup --python art/source/blender/bell_model_v1.py
  blender ... --python art/source/blender/bell_model_v1.py -- --check --no-save
  blender ... --python art/source/blender/bell_model_v1.py -- --check-only launch,parry --no-save
  blender ... --python art/source/blender/bell_model_v1.py -- --export-glb --no-save
  blender ... --python art/source/blender/bell_model_v1.py -- --stills --lineup --poses --no-save
  blender ... --python art/source/blender/bell_model_v1.py -- --clips launch,dunk --no-save
  blender ... --python art/source/blender/bell_model_v1.py -- --encode --frames-dir DIR --video-dir DIR
  python3 art/source/blender/bell_model_v1_review.py --renders DIR --out DIR --work DIR
Renders go to `--out DIR` (default art/review/bell_model_v1; desk_render.sh passes its job
folder); the reports (metrics, clipping, sizes) go to art/review/bell_model_v1/.
`--clips` renders every frame at showcase quality (1080 square, plus a 540 second view);
the review script derives the strips, GIFs and the showcase video's frames from them.

Design: art/reference/bell/README.md (proposal v0 and James's decisions of 2026-12-09), the
game rebuild of the opening's cinematic bell (cinematic/opening_bell_model.py, concept
Oracle A). A floating cathedral bell of dark iron with bronze bands and pewter straps: a
crown of eight spires over a gallery ring, one void eye in an almond socket behind two
heavy iron lids, a crest above it (and one on its back), lancet grooves round the upper
register; beneath the mouth an armoured spine that doubles as the clapper, four short
cables and three lantern censers on chains; four gold shards orbit it. Gold is its only
accent, a paler white-gold than Vanguard's amber. It is the zoner: the Toll (launch), the
Knell (dunk), Lidfall (parry), Peal (break) and the Shard (special).

Construction: every part is rigid on one bone except the spine core and the cables, which
are skinned along their chains. Chains hang by gravity (the `bell` pose helper solves them
with the curve-following solver used on the Abyssal and the Seer) and follow through on
damped springs. Parts carry no subdivision: the game counts every fighter against one
triangle budget (about 16,000).

Shared machinery lives in gw_rig_common.py (unchanged). Nothing in this file is loaded by
the game.

USING IT FROM ANOTHER SCRIPT (the v1 names and this API are stable)
  Load: main() runs only as __main__, and importing never reads argv, so exec the whole file
  under another name:
      ns = runpy.run_path(".../art/source/blender/bell_model_v1.py", run_name="bell")
      BL, common = ns, ns["common"]
  Build into the current scene (nothing is cleared) and bake the clips as BL_<name> actions:
      rig = BL["build_model"]("toon")
      actions = BL["bake_all_clips"]()
  Place it by moving rig (BL["S"].rig): rest pose at the origin facing -Y, real metres, the
  eye on the 1.0 m aim pivot. gw_rig_common.S is one shared state: one rigged fighter per
  Blender process.
  Pose it:
      BL["apply_clip"]("launch", 15.0)                  # any clip at a (fractional) frame
      pose = BL["clip_pose"]("launch", 15.0)            # the same as a dict
      BL["apply_pose"](pose)                            # (this module's: it also moves the shards)
      pose = BL["bell"](lean=-20, lids=0.4, pivot=BL["CROWN"])   # compose a pose
  Clips: idle 48, rest 48, intro 36, glide 48, boost 24, move_forward/back/up/down 48,
  launch 44 (Toll; impact 15), dunk 56 (Knell; impact 22), shard 20 (fires at 7),
  parry 26, break 14, helpless 48, dunked 17, recover 18, chain_cycle 72.
  Bones (39): root; body (the swing pivot at the crown); eye; lid.U, lid.D; halo; shard_1-4;
  spine_1-8; cable_1_1-cable_4_3; chain_L_1-2 and censer.L (likewise C and R). Rotation mode
  YZX, degrees in a pose dict. "_loc" moves the root in metres; "_out.shard_k" is
  (fly-out metres, shrink 0..1, 0) for shard k.
"""

from __future__ import annotations

import json
import math
import random
import os
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Callable, Dict, Iterable, List, Optional, Sequence, Tuple

import bmesh
import bpy
from mathutils import Euler, Matrix, Vector
from mathutils.bvhtree import BVHTree

sys.path.insert(0, str(Path(__file__).resolve().parent))
import gw_rig_common as common  # noqa: E402  (the shared module sits beside this script)
from gw_rig_common import (  # noqa: E402
    FRONT, UP, BoneSpec, Clip, Key, Pose, S, Shot, Vec2, Vec3, Weights,
    add_pose, apply_outlines, build_materials, clear_scene, merged, mix_pose, parse_args,
    part_from_data, place_camera, render_to, sample_keys, setup_scene, simulate_springs,
    sweep, write_metrics,
)


ASSET_ID = "bell_model_v1"
EXPECTED_BLENDER_VERSION = (5, 2, 0)

SCRIPT_PATH = Path(__file__).resolve()
REPO_ROOT = SCRIPT_PATH.parents[3]
SOURCE_BLEND_PATH = SCRIPT_PATH.with_suffix(".blend")
REVIEW_DIR = REPO_ROOT / "art" / "review" / ASSET_ID
METRICS_PATH = REVIEW_DIR / f"{ASSET_ID}.metrics.json"
CLIPPING_PATH = REVIEW_DIR / f"{ASSET_ID}.clipping.json"
SIZES_PATH = REVIEW_DIR / f"{ASSET_ID}.sizes.json"
# Real-time asset, beside the other fighters'. Nothing imports it yet: integration
# registers it in fighterRig.ts, clipMapping.ts and palettes.ts after the Void Seer's.
GLB_PATH = REPO_ROOT / "apps" / "game-web" / "src" / "view" / "fighter3d" / "generated" / "bell-v1.glb"
FX_EVENTS_PATH = GLB_PATH.with_name("bell-v1.fx.json")
# The other rigged fighters, imported read-only for the lineup and the thrust angles.
OTHER_FIGHTERS: Tuple[Tuple[str, str, str], ...] = (
    ("Vanguard", "vanguard-v2", "VG"),
    ("Hollow", "duelist-v1", "DU"),
    ("Abyssal", "abyssal-v1", "AB"),
    ("Void Seer", "void-seer-v1", "VS"),
)


OWN: Dict[str, object] = {"out": REVIEW_DIR, "encode": False, "lineup": False, "frames_dir": None, "video_dir": None, "check_only": None, "shared_explicit": False}
OUT_DIR: Path = REVIEW_DIR
STILLS_DIR = OUT_DIR / "stills"
POSES_DIR = OUT_DIR / "poses"
CLIPS_DIR = OUT_DIR / "clips"


def take_own_args() -> None:
    """Pull this script's own options out of argv before the shared parser sees them (only
    when run as a script: importing the module never touches argv)."""
    global OUT_DIR, STILLS_DIR, POSES_DIR, CLIPS_DIR
    if "--" in sys.argv:
        start = sys.argv.index("--") + 1
        args = sys.argv[start:]
        rest: List[str] = []
        index = 0
        while index < len(args):
            arg = args[index]
            if arg in ("--out", "--frames-dir", "--video-dir"):
                OWN[arg[2:].replace("-", "_")] = Path(args[index + 1]).resolve()
                index += 1
            elif arg in ("--encode", "--lineup"):
                OWN[arg[2:]] = True
            elif arg == "--check-only":
                OWN["check_only"] = [n for n in args[index + 1].split(",") if n]
                index += 1
            else:
                rest.append(arg)
            index += 1
        OWN["shared_explicit"] = any(a in rest for a in ("--stills", "--poses", "--clips", "--check", "--export-glb"))
        del sys.argv[start:]
        sys.argv.extend(rest)
    OUT_DIR = OWN["out"]  # type: ignore[assignment]
    STILLS_DIR, POSES_DIR, CLIPS_DIR = OUT_DIR / "stills", OUT_DIR / "poses", OUT_DIR / "clips"
    S.clips_dir = CLIPS_DIR


# --------------------------------------------------------------------------------------
# Materials (review colours; the game recolours every role per palette)
# --------------------------------------------------------------------------------------

# Roles follow Vanguard's ten so the game's cel shader and palettes carry over:
# armor = the blackened iron plate (body, lids, spires), armor_dark = bronze (the bands,
# the brow, the gallery ring), undersuit = the void eyeball, the bell's dark inside and the
# cables, steel = pewter (straps, rivets, chains, lid rims, censer rings), steel_dark = the
# spine, the lancet grooves and the censer frames, trim = the crests and finials (flat
# old gold), glow = the light inside the mouth, eye = the iris ring, energy = the iris core,
# the censer cores and the shard cores, energy_halo = the shard shells and the censer
# flames. The accent is a pale white-gold (#ffd98a, #fff1c8 core), clear of Vanguard's
# saturated amber (#ffb020, #ffc23a).
PALETTE = {
    # Painted-armour gloss (metallic <= 0.5): the steel-strength highlight made a large white
    # blob on the bell's broad smooth flank in the review renders.
    "armor": {"base": "#3d4049", "metallic": 0.45, "roughness": 0.4},
    "armor_dark": {"base": "#5f4b32", "metallic": 0.45, "roughness": 0.38},
    "undersuit": {"base": "#121216", "metallic": 0.05, "roughness": 0.65},
    "glow": {"base": "#ffd98a", "emission": "#ffd98a", "strength": 2.2},
    "eye": {"base": "#ffe29a", "emission": "#ffe29a", "strength": 1.8, "roughness": 0.05},
    "trim": {"base": "#b09a66", "emission": "#b09a66", "strength": 1.0, "roughness": 0.4},
    "steel": {"base": "#8a8983", "metallic": 0.85, "roughness": 0.28},
    "steel_dark": {"base": "#2a2b31", "metallic": 0.6, "roughness": 0.42},
    "energy": {"base": "#fff1c8", "emission": "#fff1c8", "strength": 2.2},
    "energy_halo": {"base": "#ffd98a", "emission": "#ffd98a", "strength": 1.8, "alpha": 0.35},
}
# The proposed default colourway for palettes.ts (sRGB; the other five are James's).
RUNTIME_PALETTE = {
    "id": "bell", "label": "Bell (working name)",
    "armor": "#3d4049", "armorDark": "#5f4b32", "undersuit": "#121216", "steel": "#8a8983", "steelDark": "#2a2b31",
    "trim": "#b09a66", "glow": "#ffd98a", "eye": "#ffe29a", "energy": "#fff1c8", "halo": "#ffd98a", "effect": "#ffd98a",
}


# --------------------------------------------------------------------------------------
# Proportions (game metres)
# --------------------------------------------------------------------------------------

# The cinematic bell's profiles (opening_bell_model.py: mouth at z = 0, a 6.85 tall body),
# reused for the game: scaled to a 1.5 m body (SV) and slimmed a little across the mouth
# (SR, 1.6 m) so the body fills the Bell's 2.6-unit collision circle (0.70 m) beside the
# others. The eye sits on the game's 1.0 m aim pivot.
CIN_OUTER: Tuple[Tuple[float, float], ...] = (
    (4.02, 0.0), (4.16, 0.05), (4.18, 0.18), (3.96, 0.34), (3.52, 0.62), (3.06, 0.98), (2.62, 1.45),
    (2.26, 2.0), (2.00, 2.6), (1.84, 3.25), (1.76, 4.0), (1.73, 5.0), (1.72, 6.0), (1.70, 6.66), (1.62, 6.85),
)
CIN_INNER: Tuple[Tuple[float, float], ...] = (
    (3.93, 0.0), (3.92, 0.12), (3.78, 0.34), (3.34, 0.62), (2.88, 0.98), (2.45, 1.45), (2.09, 2.0),
    (1.83, 2.6), (1.67, 3.25), (1.59, 4.0), (1.56, 5.0), (1.55, 6.0), (1.54, 6.66),
)
SV = 1.5 / 6.85
SR = 0.192
CIN_EYE_Z = 3.95
Z0 = 1.0 - CIN_EYE_Z * SV  # the mouth (bottom of the lip)


def _profile_r(points: Sequence[Tuple[float, float]], zc: float) -> float:
    if zc <= points[0][1]:
        return points[0][0]
    for (r0, z0), (r1, z1) in zip(points, points[1:]):
        if zc <= z1:
            return r0 + (r1 - r0) * (zc - z0) / max(z1 - z0, 1e-9)
    return points[-1][0]


def zg(zc: float) -> float:
    """Game height of a cinematic profile height."""
    return Z0 + zc * SV


def skin_r(z: float) -> float:
    """Outer radius of the bell at game height z."""
    return SR * _profile_r(CIN_OUTER, (z - Z0) / SV)


def hollow_r(z: float) -> float:
    """Inner (hollow) radius at game height z."""
    return SR * _profile_r(CIN_INNER, (z - Z0) / SV)


def around(angle: float, radius: float, z: float) -> Vector:
    """A point at `angle` degrees round the bell (0 front, -Y; +90 its left, +X)."""
    a = math.radians(angle)
    return Vector((radius * math.sin(a), -radius * math.cos(a), z))


def on_skin(x: float, z: float, lift: float = 0.0, turn: float = 0.0) -> Vector:
    """A point drawn flat on the bell (x across, to its left, as arc length on the skin; z up)
    wrapped onto the outer skin `lift` out, centred `turn` degrees round from the front."""
    r = skin_r(z)
    return around(turn + math.degrees(x / r), r + lift, z)


def on_cylinder(x: float, z: float, radius: float, lift: float = 0.0, turn: float = 0.0) -> Vector:
    return around(turn + math.degrees(x / radius), radius + lift, z)


LATHE = 48
STEP = 360.0 / LATHE

# The eye: a void eyeball in an almond socket on the front, behind two heavy iron lids.
EYE_Z = 1.0
# James (2026-12-10): the whole bell at 0.75 of the cinematic-derived size, about the eye (the
# 1.0 m aim pivot), so it fits its 2.6 collision circle. Every constant below stays in the
# unscaled design units; rescale() shrinks the built rig, parts and anchors, and apply_pose
# scales pose translations to match. The pose solver (fk, follow) works unscaled.
BELL_SCALE = 0.75
EYE_R = 0.145
EYE_C = Vector((0.0, -(skin_r(EYE_Z) - EYE_R), EYE_Z))
ALMOND_W = 0.175
ALMOND_H = 0.105
LID_IN = EYE_R + 0.008
LID_OUT = EYE_R + 0.022
# Opening the lids: the upper lid swings up and back, the lower down (degrees).
LID_OPEN_UP = 62.0
LID_OPEN_DOWN = 40.0
# The face patch round the socket: the skin there is built to fit the almond.
PATCH_ANGLE = 45.0
PATCH_ZC = (3.10, 4.80)

# The crown: a plate, a gallery ring and eight spires (four tall).
PIVOT_Z = zg(6.96)  # the top of the crown plate: the bell swings from here
CROWN = Vector((0.0, 0.0, PIVOT_Z))
CENTRE = Vector((0.0, 0.0, 0.95))  # the body's middle: most poses turn about it
GALLERY_R = 0.29
GALLERY_H = 0.20
SPIRE_TALL = 0.62
SPIRE_SHORT = 0.42

# Bands: (height, half-height, lift).
BANDS: Tuple[Tuple[float, float, float], ...] = (
    (0.19, 0.028, 0.014), (0.36, 0.022, 0.012), (zg(PATCH_ZC[0]), 0.030, 0.014), (zg(PATCH_ZC[1]), 0.026, 0.013), (1.585, 0.028, 0.014),
)

# The orbit: a halo bone at the bell's middle spins four shard bones, each running from the
# halo out to its shard's tip. Slots are (angle round the bell, elevation): two each side,
# one high and one low, the leading shard (1) front right, nearest the game camera.
HALO_Z = 1.05
SHARD_BASE = 0.58
SHARD_TIP = 1.04
SHARD_CENTRE = 0.80
SLOTS: Dict[int, Tuple[float, float]] = {1: (-45.0, 16.0), 2: (45.0, -16.0), 3: (135.0, 16.0), 4: (-135.0, -16.0)}
SHARDS = tuple(f"shard_{k}" for k in SLOTS)

# The spine hangs from the roof inside the crown: a long shank, then seven vertebrae, the
# last ones out of the mouth. It is the clapper.
SPINE_TOP = zg(6.60)
SPINE_LENGTHS: Tuple[float, ...] = (0.96, 0.14, 0.135, 0.13, 0.125, 0.12, 0.11, 0.10)
# Four short cables from the hollow just above the lip, hanging out of the mouth.
CABLE_ANGLES: Tuple[float, ...] = (20.0, -20.0, 125.0, -125.0)
CABLE_Z = 0.19
CABLE_LENGTHS: Tuple[float, ...] = (0.15, 0.15, 0.14)
# Three lantern censers on two-link chains: (angle round, chain length).
CENSERS: Dict[str, Tuple[float, float]] = {"L": (70.0, 0.34), "R": (-70.0, 0.42), "C": (180.0, 0.52)}
CENSER_Z = 0.21
CENSER_R = 0.52
CENSER_LENGTH = 0.26


def spine_bones() -> List[str]:
    return [f"spine_{i + 1}" for i in range(len(SPINE_LENGTHS))]


def cable_bones(k: int) -> List[str]:
    return [f"cable_{k}_{i + 1}" for i in range(len(CABLE_LENGTHS))]


def censer_bones(side: str) -> List[str]:
    return [f"chain_{side}_1", f"chain_{side}_2", f"censer.{side}"]


def spine_joints() -> List[Vector]:
    joints = [Vector((0.0, 0.0, SPINE_TOP))]
    for length in SPINE_LENGTHS:
        joints.append(joints[-1] + Vector((0.0, 0.0, -length)))
    return joints


def cable_root(k: int) -> Vector:
    return around(CABLE_ANGLES[k - 1], hollow_r(CABLE_Z) - 0.015, CABLE_Z)


def cable_joints(k: int) -> List[Vector]:
    joints = [cable_root(k)]
    for length in CABLE_LENGTHS:
        joints.append(joints[-1] + Vector((0.0, 0.0, -length)))
    return joints


def censer_anchor(side: str) -> Vector:
    return around(CENSERS[side][0], CENSER_R, CENSER_Z)


def censer_joints(side: str) -> List[Vector]:
    anchor = censer_anchor(side)
    half = CENSERS[side][1] * 0.5
    return [anchor, anchor - Vector((0, 0, half)), anchor - Vector((0, 0, 2 * half)), anchor - Vector((0, 0, 2 * half + CENSER_LENGTH))]


def shard_direction(k: int) -> Vector:
    return around(SLOTS[k][0], 1.0, 0.0)


def shard_tangent(k: int) -> Vector:
    return Vector((0.0, 0.0, 1.0)).cross(shard_direction(k)).normalized()


# --------------------------------------------------------------------------------------
# Skeleton
# --------------------------------------------------------------------------------------


def bone_specs() -> List[BoneSpec]:
    eye_tail = tuple(EYE_C + Vector((0.0, -0.12, 0.0)))
    specs = [
        BoneSpec("root", (0.0, 0.0, 0.0), (0.0, 0.0, 0.3), None, FRONT),
        # The body hangs from the crown: +X swings the mouth forward (the bell leans back).
        BoneSpec("body", tuple(CROWN), (0.0, 0.0, Z0), "root", FRONT),
        BoneSpec("eye", tuple(EYE_C), eye_tail, "body", UP),
        BoneSpec("lid.U", tuple(EYE_C), eye_tail, "body", UP),
        BoneSpec("lid.D", tuple(EYE_C), eye_tail, "body", UP),
        BoneSpec("halo", (0.0, 0.0, HALO_Z), (0.0, 0.0, HALO_Z + 0.2), "body", FRONT),
    ]
    for k in SLOTS:
        tip = Vector((0.0, 0.0, HALO_Z)) + shard_direction(k) * SHARD_TIP
        # Z along the orbit's tangent puts X straight up: X turns the shard round the orbit.
        specs.append(BoneSpec(f"shard_{k}", (0.0, 0.0, HALO_Z), tuple(tip), "halo", tuple(shard_tangent(k))))
    parent = "body"
    joints = spine_joints()
    for name, head, tail in zip(spine_bones(), joints, joints[1:]):
        specs.append(BoneSpec(name, tuple(head), tuple(tail), parent, FRONT))
        parent = name
    for k in range(1, len(CABLE_ANGLES) + 1):
        parent = "body"
        joints = cable_joints(k)
        for name, head, tail in zip(cable_bones(k), joints, joints[1:]):
            specs.append(BoneSpec(name, tuple(head), tuple(tail), parent, FRONT))
            parent = name
    for side in CENSERS:
        parent = "body"
        joints = censer_joints(side)
        for name, head, tail in zip(censer_bones(side), joints, joints[1:]):
            specs.append(BoneSpec(name, tuple(head), tuple(tail), parent, FRONT))
            parent = name
    return specs


CONTROL_BONES = ("root",)
BONES: Dict[str, BoneSpec] = {spec.name: spec for spec in bone_specs()}
REST: Dict[str, Matrix] = {}


def build_rig() -> bpy.types.Object:
    data = bpy.data.armatures.new("BellRig")
    data.display_type = "STICK"
    rig = bpy.data.objects.new("BellRig", data)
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
        pose_bone.rotation_mode = "YZX"
    S.rig = rig
    for bone in data.bones:
        REST[bone.name] = bone.matrix_local.copy()
    return rig


def group_for_bone(bone: str) -> str:
    """Body region used by the clipping check."""
    if bone.startswith("shard_"):
        return bone
    if bone.startswith("spine_"):
        return "spine"
    if bone.startswith("cable_"):
        return f"cable_{bone.split('_')[1]}"
    if bone.startswith(("chain_", "censer.")):
        return f"censer.{bone.split('.')[-1] if bone.startswith('censer.') else bone.split('_')[1]}"
    return "hull"


# --------------------------------------------------------------------------------------
# Posing: forward kinematics, the shards' fly-out and the curve-following solver
# --------------------------------------------------------------------------------------

_apply_pose_base = common.apply_pose


def shard_offset(pose: Pose, name: str) -> Tuple[Vector, float]:
    """Translation (in the bone's rest axes) and scale of a shard bone: it flies out along
    its own pointing direction and shrinks about its crystal's centre, not the halo."""
    out, shrink, _ = pose.get(f"_out.{name}", (0.0, 0.0, 0.0))
    scale = max(0.001, 1.0 - shrink)
    rx, ry, rz = pose.get(name, (0.0, 0.0, 0.0))
    rotation = Euler((math.radians(rx), math.radians(ry), math.radians(rz)), "YZX").to_matrix()
    return rotation @ Vector((0.0, (1.0 - scale) * SHARD_CENTRE + out, 0.0)), scale


def apply_pose(pose: Pose) -> None:
    """The shared apply_pose, plus the shards' fly-out and scale; translations are in
    design units, so they shrink with the model (BELL_SCALE)."""
    _apply_pose_base(pose)
    root = S.rig.pose.bones["root"]
    root.location = Vector(root.location) * BELL_SCALE
    for name in SHARDS:
        location, scale = shard_offset(pose, name)
        bone = S.rig.pose.bones[name]
        bone.location = location * BELL_SCALE
        bone.scale = (scale, scale, scale)


# The shared helpers look apply_pose up in their own module at call time.
common.apply_pose = apply_pose


def local_matrix(pose: Pose, name: str) -> Matrix:
    rx, ry, rz = pose.get(name, (0.0, 0.0, 0.0))
    rotation = Euler((math.radians(rx), math.radians(ry), math.radians(rz)), "YZX").to_matrix().to_4x4()
    if name == "root":
        return Matrix.Translation(Vector(common.root_location(pose.get("_loc", (0.0, 0.0, 0.0))))) @ rotation
    if name in SHARDS:
        location, scale = shard_offset(pose, name)
        return Matrix.Translation(location) @ rotation @ Matrix.Diagonal((scale, scale, scale, 1.0))
    return rotation


def rest_offset(name: str) -> Matrix:
    bone = S.rig.data.bones[name]
    if bone.parent is None:
        return REST[name]
    return REST[bone.parent.name].inverted() @ REST[name]


def fk(pose: Pose, name: str, cache: Optional[Dict[str, Matrix]] = None) -> Matrix:
    """Armature-space pose matrix of a bone, as Blender evaluates it."""
    cache = {} if cache is None else cache
    if name not in cache:
        bone = S.rig.data.bones[name]
        parent = fk(pose, bone.parent.name, cache) if bone.parent else Matrix.Identity(4)
        cache[name] = parent @ rest_offset(name) @ local_matrix(pose, name)
    return cache[name]


def body_carry(pose: Pose) -> Matrix:
    """Map rest-pose points through the posed body (root motion included)."""
    return fk(pose, "body") @ REST["body"].inverted()


def follow(pose: Pose, bones: Sequence[str], path: Sequence[Vector], compat: Optional[Pose] = None) -> Pose:
    """Aim each chain bone at the point on `path` one bone length on from its head, with
    the smallest swing from where its parent leaves it (as on the Abyssal and the Seer)."""
    pose = dict(pose)
    parent = S.rig.data.bones[bones[0]].parent.name
    carried = fk(pose, parent)
    cursor = 0
    pts = list(path)
    for name in bones:
        start = carried @ rest_offset(name)
        head = start.to_translation()
        length = S.rig.data.bones[name].length
        target = None
        while cursor < len(pts) - 1:
            a, b = pts[cursor], pts[cursor + 1]
            if (b - head).length >= length:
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
        carried = start @ local_matrix(pose, name)
    return pose


# --------------------------------------------------------------------------------------
# Mesh helpers
# --------------------------------------------------------------------------------------


def grid(rings: Sequence[Sequence[Vector]], *, wrap_rings: bool, wrap_points: bool, caps: bool = False) -> Tuple[List[Vector], List[Tuple[int, ...]]]:
    """Quads between consecutive rings of equal length. `wrap_rings` joins the last ring
    to the first (a revolved closed profile); `caps` closes both ends with fans."""
    verts = [Vector(v) for ring in rings for v in ring]
    n, m = len(rings[0]), len(rings)
    faces: List[Tuple[int, ...]] = []
    for j in range(m if wrap_rings else m - 1):
        j2 = (j + 1) % m
        for i in range(n if wrap_points else n - 1):
            i2 = (i + 1) % n
            faces.append((j * n + i, j * n + i2, j2 * n + i2, j2 * n + i))
    if caps:
        for ring_index in (0, m - 1):
            centre = sum((Vector(v) for v in rings[ring_index]), Vector()) / n
            verts.append(centre)
            c = len(verts) - 1
            base = ring_index * n
            for i in range(n):
                faces.append((base + i, base + (i + 1) % n, c))
    return verts, faces


def revolve(profile: Sequence[Tuple[float, float]], segments: int, *, turn: float = 0.0) -> Tuple[List[Vector], List[Tuple[int, ...]]]:
    """Revolve a closed (r, z) profile about the bell's axis into a ring-shaped solid."""
    rings = [[around(turn + 360.0 * j / segments, r, z) for r, z in profile] for j in range(segments)]
    return grid(rings, wrap_rings=True, wrap_points=True)


def solid(name: str, verts, faces, material: str, bone: str, *, smooth: bool = True, flat_faces: Sequence[int] = ()) -> bpy.types.Object:
    return part_from_data(name, verts, faces, material, bone, smooth=smooth, flat_faces=flat_faces)


def mesh_part(name: str, verts: Sequence[Vector], faces: Sequence[Tuple[int, ...]], material: str, bone: str, *, flat_faces: Sequence[int] = ()) -> bpy.types.Object:
    """A part from the faces given, keeping only the vertices they use."""
    used = sorted({i for face in faces for i in face})
    remap = {old: new for new, old in enumerate(used)}
    return solid(name, [verts[i] for i in used], [tuple(remap[i] for i in face) for face in faces], material, bone, flat_faces=flat_faces)


def orient(obj: bpy.types.Object, want: Callable[[Vector], Vector]) -> None:
    """Flip an open surface whose (consistent) normals face away from `want` overall."""
    mesh = obj.data
    score = sum(p.normal.dot(want(p.center)) * p.area for p in mesh.polygons)
    if score < 0.0:
        bm = bmesh.new()
        bm.from_mesh(mesh)
        bmesh.ops.reverse_faces(bm, faces=bm.faces)
        bm.to_mesh(mesh)
        bm.free()
        mesh.update()


def bm_part(name: str, bm: bmesh.types.BMesh, material: str, bone: str, *, smooth: bool = False) -> bpy.types.Object:
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    return common.finish_part(name, mesh, material, bone, smooth=smooth)


def plate_on(name: str, outline: Sequence[Vec2], place: Callable[[float, float, float], Vector], material: str, bone: str, *, front: float, back: float, centre: Optional[Vec2] = None, smooth: bool = True) -> bpy.types.Object:
    """A thin closed plate from a 2D outline (star-shaped about `centre`), each point placed
    by place(x, z, lift): front layer at `front`, back at `back`."""
    cx, cz = centre if centre is not None else (sum(p[0] for p in outline) / len(outline), sum(p[1] for p in outline) / len(outline))
    n = len(outline)
    verts = [place(x, z, front) for x, z in outline] + [place(cx, cz, front)]
    verts += [place(x, z, back) for x, z in outline] + [place(cx, cz, back)]
    faces: List[Tuple[int, ...]] = []
    for i in range(n):
        i2 = (i + 1) % n
        faces.append((i, i2, n))
        faces.append((n + 1 + i2, n + 1 + i, 2 * n + 1))
        faces.append((i, n + 1 + i, n + 1 + i2, i2))
    return solid(name, verts, faces, material, bone, smooth=smooth)


def strip_along(name: str, path: Sequence[Tuple[float, float]], place: Callable[[float, float, float], Vector], half_width: float, lift: float, material: str, bone: str, *, sink: float = 0.004) -> bpy.types.Object:
    """A raised strap following a 2D path (x, z) drawn on a surface: a closed four-sided
    section (flanks sunk into the surface), capped at both ends."""
    rings = []
    for index, (x, z) in enumerate(path):
        a = path[max(0, index - 1)]
        b = path[min(len(path) - 1, index + 1)]
        tx, tz = b[0] - a[0], b[1] - a[1]
        length = math.hypot(tx, tz) or 1.0
        nx, nz = -tz / length, tx / length
        w, w2 = half_width, half_width * 0.75
        rings.append([
            place(x - nx * w, z - nz * w, -sink), place(x - nx * w2, z - nz * w2, lift),
            place(x + nx * w2, z + nz * w2, lift), place(x + nx * w, z + nz * w, -sink),
        ])
    verts, faces = grid(rings, wrap_rings=False, wrap_points=True, caps=True)
    return solid(name, verts, faces, material, bone)


def octahedron(centre: Vector, axes: Tuple[Vector, Vector, Vector], radii: Vec3) -> Tuple[List[Vector], List[Tuple[int, ...]]]:
    a, b, c = (axes[i].normalized() * radii[i] for i in range(3))
    verts = [centre + a, centre - a, centre + b, centre - b, centre + c, centre - c]
    faces = [(0, 2, 4), (2, 1, 4), (1, 3, 4), (3, 0, 4), (2, 0, 5), (1, 2, 5), (3, 1, 5), (0, 3, 5)]
    return verts, faces


def merge_meshes(parts: Sequence[Tuple[List[Vector], List[Tuple[int, ...]]]]) -> Tuple[List[Vector], List[Tuple[int, ...]]]:
    verts: List[Vector] = []
    faces: List[Tuple[int, ...]] = []
    for v, f in parts:
        base = len(verts)
        verts.extend(v)
        faces.extend(tuple(base + i for i in face) for face in f)
    return verts, faces


def frustum(a: Vector, b: Vector, ra: float, rb: float, sides: int, *, front: Vector = Vector((0.0, -1.0, 0.0)), turn: float = 0.0) -> Tuple[List[Vector], List[Tuple[int, ...]]]:
    """A capped n-sided frustum from a (radius ra) to b (radius rb); rb 0 makes a cone."""
    axis = (b - a).normalized()
    lat, fwd = common.section_frame(axis, tuple(front))
    rings = []
    for centre, radius in ((a, ra), (b, max(rb, 1e-4))):
        ring = []
        for k in range(sides):
            t = math.radians(turn) + 2.0 * math.pi * k / sides
            ring.append(centre + (lat * math.cos(t) + fwd * math.sin(t)) * radius)
        rings.append(ring)
    return grid(rings, wrap_rings=False, wrap_points=True, caps=True)


def chain_weights(bones: Sequence[str], lengths: Sequence[float], s: float, blend: float) -> Weights:
    cumulative = [0.0]
    for length in lengths:
        cumulative.append(cumulative[-1] + length)
    index = max(i for i in range(len(bones)) if cumulative[i] <= s + 1e-9)
    weights: Weights = {bones[min(index, len(bones) - 1)]: 1.0}
    for k in range(1, len(bones)):
        offset = s - cumulative[k]
        if abs(offset) < blend:
            x = common.smoothstep((offset + blend) / (2.0 * blend))
            weights = {bones[k - 1]: 1.0 - x, bones[k]: x}
    return weights


def skinned_tube(name: str, path: Sequence[Vector], radii: Sequence[float], weights: Sequence[Weights], material: str, group: str, *, segments: int = 6) -> bpy.types.Object:
    """A tube whose rings carry their own bone weights, so it bends with a chain."""
    rings, centers, axes = [], [], []
    last = len(path) - 1
    for index, point in enumerate(path):
        axis = (path[min(index + 1, last)] - path[max(index - 1, 0)]).normalized()
        lat, front = common.section_frame(axis, FRONT)
        rings.append(common.ring(point, lat, front, common.Sec(0.0, radii[index], radii[index]), segments))
        centers.append(point)
        axes.append(axis)
    verts, faces = common.lofted_mesh(rings, centers, axes, (radii[0], radii[-1]), 0.3)
    vertex_weights = [w for w in weights for _ in range(segments)] + [weights[0], weights[-1]]
    return part_from_data(name, verts, faces, material, None, weights=vertex_weights, group=group)


# --------------------------------------------------------------------------------------
# The bell's body: one closed lathe, with the face patch fitted round the eye socket
# --------------------------------------------------------------------------------------


def almond_radius(phi: float) -> float:
    """Distance from the eye's centre to the almond (a vesica of two arcs) at polar angle
    phi (radians, 0 toward the bell's left, flat on the skin)."""
    rv = (ALMOND_W ** 2 + ALMOND_H ** 2) / (2.0 * ALMOND_H)
    c = rv - ALMOND_H
    return -c * abs(math.sin(phi)) + math.sqrt(rv * rv - (c * math.cos(phi)) ** 2)


PATCH_PHIS: List[float] = []  # the polar angles of the face patch's boundary points


def almond_point(phi: float, sx: float = 1.0, sz: float = 1.0) -> Tuple[float, float]:
    t = almond_radius(phi)
    return (t * math.cos(phi) * sx, EYE_Z + t * math.sin(phi) * sz)


OUTER_ZC: Tuple[float, ...] = (0.0, 0.05, 0.18, 0.34, 0.62, 0.98, 1.45, 2.0, 2.6, PATCH_ZC[0], 3.6, 4.0, 4.4, PATCH_ZC[1], 5.4, 6.0, 6.66)
INNER_ZC: Tuple[float, ...] = (6.66, 5.0, 4.0, 2.6, 2.0, 1.45, 0.98, 0.62, 0.34, 0.12, 0.0)


def build_body() -> None:
    profile: List[Tuple[float, float]] = [(0.0, zg(6.66))]
    profile += [(SR * _profile_r(CIN_INNER, zc), zg(zc)) for zc in INNER_ZC]
    inner_end = len(profile) - 1
    outer_start = len(profile)
    profile += [(SR * _profile_r(CIN_OUTER, zc), zg(zc)) for zc in OUTER_ZC]
    profile += [(SR * 1.64, zg(6.80)), (SR * 1.68, zg(6.80)), (SR * 1.68, zg(6.96)), (0.0, zg(6.96))]
    count = len(profile)
    lo = outer_start + OUTER_ZC.index(PATCH_ZC[0])
    hi = outer_start + OUTER_ZC.index(PATCH_ZC[1])
    verts: List[Vector] = []
    index: Dict[Tuple[int, int], int] = {}
    for p, (r, z) in enumerate(profile):
        if r < 1e-6:
            index[(p, -1)] = len(verts)
            verts.append(Vector((0.0, 0.0, z)))
            continue
        for j in range(LATHE):
            index[(p, j)] = len(verts)
            verts.append(around(j * STEP, r, z))
    patch_segments = {j for j in range(LATHE) if abs(((j + 0.5) * STEP + 180.0) % 360.0 - 180.0) < PATCH_ANGLE}
    faces: List[Tuple[int, ...]] = []
    flat: List[int] = []
    inner_faces: List[Tuple[int, ...]] = []
    for p in range(count - 1):
        a_axis, b_axis = profile[p][0] < 1e-6, profile[p + 1][0] < 1e-6
        sharp = p in (0, inner_end, count - 4, count - 2)
        for j in range(LATHE):
            j2 = (j + 1) % LATHE
            if a_axis:
                face = (index[(p, -1)], index[(p + 1, j)], index[(p + 1, j2)])
            elif b_axis:
                face = (index[(p, j)], index[(p, j2)], index[(p + 1, -1)])
            else:
                if lo <= p < hi and j in patch_segments:
                    continue
                face = (index[(p, j)], index[(p, j2)], index[(p + 1, j2)], index[(p + 1, j)])
            if p < inner_end:
                inner_faces.append(face)
                continue
            if sharp:
                flat.append(len(faces))
            faces.append(face)
    # The face patch: loops from the almond's edge out to the hole left in the lathe.
    js = [round((a % 360.0) / STEP) % LATHE for a in [-PATCH_ANGLE + STEP * i for i in range(int(2 * PATCH_ANGLE / STEP) + 1)]]
    boundary: List[Tuple[int, int]] = [(lo, j) for j in js]
    boundary += [(p, js[-1]) for p in range(lo + 1, hi)]
    boundary += [(hi, j) for j in reversed(js)]
    boundary += [(p, js[0]) for p in range(hi - 1, lo, -1)]
    rect = []
    PATCH_PHIS.clear()
    for p, j in boundary:
        r, z = profile[p]
        angle = (j * STEP + 180.0) % 360.0 - 180.0
        x = skin_r(z) * math.radians(angle)
        rect.append((x, z))
        PATCH_PHIS.append(math.atan2(z - EYE_Z, x))
    loops: List[List[int]] = []
    for s in (0.0, 0.3, 0.64):
        loop = []
        for (x, z), phi in zip(rect, PATCH_PHIS):
            ax, az = almond_point(phi)
            loop.append(len(verts))
            verts.append(on_skin(ax + (x - ax) * s, az + (z - az) * s))
        loops.append(loop)
    loops.append([index[key] for key in boundary])
    n = len(boundary)
    for a, b in zip(loops, loops[1:]):
        for i in range(n):
            faces.append((a[i], a[(i + 1) % n], b[(i + 1) % n], b[i]))
    # Two parts: the iron outside (lip, skin, crown plate, face patch) and the dark hollow
    # inside, each facing its own way (back faces are culled in the game).
    radial = lambda c: Vector((c.x, c.y, 0.0)).normalized() if Vector((c.x, c.y)).length > 1e-6 else Vector((0.0, 0.0, 0.0))  # noqa: E731
    outside = mesh_part("bell_body", verts, faces, "armor", "body", flat_faces=flat)
    orient(outside, radial)
    hollow = mesh_part("bell_hollow", verts, inner_faces, "undersuit", "body", flat_faces=list(range(LATHE)))
    orient(hollow, lambda c: -radial(c))
    # Inside the crown: a ring of light round the spine's root.
    z = zg(6.60)
    ring = revolve([(0.05, z - 0.006), (0.25, z - 0.006), (0.25, z), (0.05, z)], 24)
    solid("mouth_glow", *ring, "glow", "body")


def build_bands() -> None:
    for number, (z, half, lift) in enumerate(BANDS):
        zb, zt = z - half, z + half
        profile = [(skin_r(zb) - 0.003, zb), (skin_r(zb) + lift, zb), (skin_r(zt) + lift, zt), (skin_r(zt) - 0.003, zt)]
        verts, faces = revolve(profile, LATHE)
        flat = [j * len(profile) + i for j in range(LATHE) for i in (0, 2)]
        solid(f"band_{number + 1}", verts, faces, "armor_dark", "body", flat_faces=flat)
        if number in (0, 2, 4):
            parts = []
            for k in range(12):
                angle = 15.0 + 30.0 * k
                if number == 2 and abs((angle + 180.0) % 360.0 - 180.0) < 20.0:
                    continue
                base = around(angle, skin_r(z) + lift, z)
                out = around(angle, 1.0, 0.0)
                side = Vector((0.0, 0.0, 1.0)).cross(out).normalized()
                up = Vector((0.0, 0.0, 1.0))
                s = 0.009
                quad = [base + (side * sx + up * sz) * s for sx, sz in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
                apex = base + out * 0.009
                parts.append((quad + [apex], [(0, 1, 4), (1, 2, 4), (2, 3, 4), (3, 0, 4), (3, 2, 1, 0)]))
            solid(f"rivets_{number + 1}", *merge_meshes(parts), "steel", "body")


def strap_path(angle: float, z_from: float, z_to: float) -> List[Tuple[float, float]]:
    heights = [z_from] + [zg(zc) for zc in OUTER_ZC if z_from < zg(zc) < z_to] + [z_to]
    return [(skin_r(z) * math.radians(angle), z) for z in heights]


def build_straps() -> None:
    """Fourteen pewter straps; the front pair stop under the eye and start again over it,
    the back pair stop under the back crest. A dark seam runs down the cheek."""
    top = BANDS[4][0]
    lip = BANDS[0][0]
    spans: List[Tuple[float, float, float]] = []
    for sign in (1, -1):
        spans += [(25.0 * sign, lip, BANDS[2][0]), (25.0 * sign, BANDS[3][0], top)]
        spans += [(a * sign, lip, top) for a in (50.0, 75.0, 100.0, 125.0, 145.0)]
        spans.append((165.0 * sign, lip, BANDS[3][0]))
    place = lambda x, z, lift: on_skin(x, z, lift)  # noqa: E731
    for number, (angle, z_from, z_to) in enumerate(spans):
        strip_along(f"strap_{number + 1}", strap_path(angle, z_from, z_to), place, 0.012, 0.008, "steel", "body")
    strip_along("cheek_seam", strap_path(0.0, BANDS[0][0], EYE_Z - ALMOND_H * 1.5 + 0.004), place, 0.006, 0.007, "steel_dark", "body")


def build_eye() -> None:
    """The socket cup, the brow frame, the void eyeball with its gold iris, and the lids."""
    phis = PATCH_PHIS
    n = len(phis)
    # Socket: a closed cup behind the almond, its inside facing out through the hole.
    depth = 0.085
    inner_front = [on_skin(*almond_point(phi)) for phi in phis]
    outer_front = [on_skin(*almond_point(phi, 1.1, 1.1), -0.004) for phi in phis]

    def back(points: List[Vector], extra: float) -> List[Vector]:
        return [EYE_C.lerp(Vector((p.x, EYE_C.y, p.z)), 0.85) + Vector((0.0, p.y - EYE_C.y + depth + extra, 0.0)) for p in points]

    rings = [inner_front, back(inner_front, 0.0)]
    verts, faces = grid(rings, wrap_rings=False, wrap_points=True)
    outer_rings = [outer_front, back(outer_front, 0.006)]
    v2, f2 = grid(outer_rings, wrap_rings=False, wrap_points=True)
    verts, faces = merge_meshes([(verts, faces), (v2, f2)])
    # Rim between the two front loops, and a fan over each back loop.
    for i in range(n):
        i2 = (i + 1) % n
        faces.append((i, 2 * n + i, 2 * n + i2, i2))
    for base in (n, 3 * n):
        centre = sum((verts[base + i] for i in range(n)), Vector()) / n
        verts.append(centre)
        c = len(verts) - 1
        for i in range(n):
            faces.append((base + i, base + (i + 1) % n, c))
    solid("eye_socket", verts, faces, "undersuit", "body")
    # Brow: a heavy almond frame, deepest over the eye, its inner edge over the hole's.
    loops_front = [(0.97, 0.94, 0.010), (1.16, 1.30, 0.022), (1.34, 1.50, 0.004)]
    rings = []
    for sx, sz, lift in loops_front:
        ring = []
        for phi in phis:
            x, z = almond_point(phi, sx, sz)
            extra = 0.016 * max(0.0, math.sin(phi)) ** 1.5 if lift > 0.02 else 0.0
            ring.append(on_skin(x, z, lift + extra))
        rings.append(ring)
    back_rings = [[on_skin(*almond_point(phi, sx, sz), -0.006) for phi in phis] for sx, sz, _ in (loops_front[0], loops_front[2])]
    verts = [v for ring in rings for v in ring] + [v for ring in back_rings for v in ring]
    faces = []
    for r in range(2):
        for i in range(n):
            i2 = (i + 1) % n
            faces.append((r * n + i, r * n + i2, (r + 1) * n + i2, (r + 1) * n + i))
    b0, b2 = 3 * n, 4 * n
    for i in range(n):
        i2 = (i + 1) % n
        faces.append((b0 + i2, b0 + i, b2 + i, b2 + i2))
        faces.append((i, b0 + i, b0 + i2, i2))
        faces.append((2 * n + i2, b2 + i2, b2 + i, 2 * n + i))
    solid("brow", verts, faces, "armor_dark", "body")
    # The eyeball, black, and its iris: a molten white-gold ring round a hot core.
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=16, v_segments=10, radius=EYE_R)
    bmesh.ops.translate(bm, vec=EYE_C, verts=bm.verts)
    bm_part("eyeball", bm, "undersuit", "eye", smooth=True)

    def iris_ring(name: str, r0: float, r1: float, material: str) -> None:
        rings = []
        for lift in (0.0025, -0.0015):
            for radius in (r0, r1):
                ring = []
                for k in range(20):
                    t = 2.0 * math.pi * k / 20
                    depth_y = math.sqrt(max(0.0, EYE_R ** 2 - radius ** 2)) + lift
                    ring.append(EYE_C + Vector((radius * math.cos(t), -depth_y, radius * math.sin(t))))
                rings.append(ring)
        # front inner, front outer, back inner, back outer -> a closed annulus
        verts = [v for ring in rings for v in ring]
        faces = []
        for a, b in ((0, 1), (1, 3), (3, 2), (2, 0)):
            for k in range(20):
                k2 = (k + 1) % 20
                faces.append((a * 20 + k, a * 20 + k2, b * 20 + k2, b * 20 + k))
        solid(name, verts, faces, material, "eye")

    iris_ring("iris_core", 0.30 * EYE_R, 0.42 * EYE_R, "energy")
    iris_ring("iris", 0.42 * EYE_R, 0.70 * EYE_R, "eye")
    for bone, sign in (("lid.U", 1.0), ("lid.D", -1.0)):
        build_lid(bone, sign)


def build_lid(bone: str, sign: float) -> None:
    """A heavy iron lid: a thick quarter-sphere shell over the front of the eye, closing
    on the horizontal (shut at rest), with a pewter lip on its closing edge."""
    thetas = [-90.0 + 180.0 * i / 12 for i in range(13)]
    phis = [0.0, 20.0, 42.0, 64.0, 86.0]

    def point(theta: float, phi: float, radius: float) -> Vector:
        t, p = math.radians(theta), math.radians(phi)
        return EYE_C + Vector((math.sin(t) * math.cos(p), -math.cos(t) * math.cos(p), sign * math.sin(p))) * radius

    outer = [[point(t, p, LID_OUT) for t in thetas] for p in phis]
    inner = [[point(t, p, LID_IN) for t in thetas] for p in phis]
    v1, f1 = grid(outer, wrap_rings=False, wrap_points=False)
    v2, f2 = grid(inner, wrap_rings=False, wrap_points=False)
    verts, faces = merge_meshes([(v1, f1), (v2, f2)])
    rows, cols = len(phis), len(thetas)
    off = rows * cols
    boundary = [(0, c) for c in range(cols)] + [(r, cols - 1) for r in range(1, rows)] + [(rows - 1, c) for c in range(cols - 2, -1, -1)] + [(r, 0) for r in range(rows - 2, 0, -1)]
    for k, (r, c) in enumerate(boundary):
        r2, c2 = boundary[(k + 1) % len(boundary)]
        a, b = r * cols + c, r2 * cols + c2
        faces.append((a, b, off + b, off + a))
    solid(f"lid_{bone[-1]}", verts, faces, "armor", bone)
    lip = [point(t, sign * 2.0, LID_OUT + 0.002) for t in [-86.0 + 172.0 * i / 10 for i in range(11)]]
    sweep(f"lid_lip_{bone[-1]}", lip, [(0.007, 0.007)] * len(lip), "steel", bone, front_hint=(0.0, 0.0, 1.0), segments=6, subsurf=0)


def shield_outline(w: float, h: float, n: int = 7) -> List[Vec2]:
    pts: List[Vec2] = [(w, h * 0.5)]
    for i in range(1, n + 1):
        t = i / n
        a = math.pi * 0.5 * t
        pts.append((w * math.cos(a) * (1 - 0.15 * t), h * 0.5 - h * math.sin(a)))
    for i in range(1, n + 1):
        t = 1 - i / n
        a = math.pi * 0.5 * t
        pts.append((-w * math.cos(a) * (1 - 0.15 * t), h * 0.5 - h * math.sin(a)))
    return pts


def build_crest(turn: float, label: str, rings: Sequence[float]) -> None:
    """A heater shield, crowned and charged with the well rings, wrapped on the skin."""
    cz = 1.372
    w, h = 0.082, 0.13

    def place(x: float, z: float, lift: float) -> Vector:
        return on_skin(x, z, lift, turn)

    plate_on(f"crest_{label}", [(x, cz + z) for x, z in shield_outline(w, h)], place, "trim", "body", front=0.012, back=-0.004)
    crown = [(-0.055, 0.062), (0.055, 0.062), (0.058, 0.094), (0.03, 0.078), (0.0, 0.104), (-0.03, 0.078), (-0.058, 0.094)]
    plate_on(f"crest_crown_{label}", [(x, cz + z) for x, z in crown], place, "trim", "body", front=0.011, back=-0.004, centre=(0.0, cz + 0.071))
    for number, radius in enumerate(rings):
        loop = []
        for k in range(16):
            t = 2.0 * math.pi * k / 16
            loop.append((radius * math.cos(t), cz - 0.008 + radius * math.sin(t)))
        loop.append(loop[0])
        strip_along(f"crest_ring_{label}_{number + 1}", loop, place, 0.0035, 0.018, "steel_dark", "body", sink=-0.008)


def lancet(width: float, bottom: float, spring: float) -> List[Vec2]:
    half = width * 0.5
    pts: List[Vec2] = [(-half, bottom), (half, bottom), (half, spring)]
    for i in range(1, 5):
        t = math.radians(60.0 * i / 4)
        pts.append((-half + width * math.cos(t), spring + width * math.sin(t)))
    for i in range(3, 0, -1):
        t = math.radians(60.0 * i / 4)
        pts.append((half - width * math.cos(t), spring + width * math.sin(t)))
    pts.append((-half, spring))
    return pts


def build_tracery() -> None:
    """Lancet grooves round the upper register (between the eye band and the shoulder),
    dark and ink-lined, skipping the crests front and back."""
    outline = lancet(0.06, 1.262, 1.40)
    for number, angle in enumerate((55.0, 90.0, 125.0, -55.0, -90.0, -125.0)):
        def place(x: float, z: float, lift: float, angle: float = angle) -> Vector:
            return on_skin(x, z, lift, angle)

        plate_on(f"lancet_{number + 1}", outline, place, "steel_dark", "body", front=0.006, back=-0.004, centre=(0.0, 1.33))


def build_crown() -> None:
    zb = PIVOT_Z - 0.004
    zt = PIVOT_Z + GALLERY_H
    r = GALLERY_R
    profile = [(r - 0.016, zb), (r + 0.016, zb), (r + 0.016, zt - 0.022), (r + 0.027, zt - 0.022), (r + 0.027, zt), (r - 0.016, zt)]
    verts, faces = revolve(profile, 24)
    flat = [j * len(profile) + i for j in range(24) for i in (0, 2, 4)]
    solid("gallery", verts, faces, "armor_dark", "body", flat_faces=flat)
    slot = lancet(0.05, PIVOT_Z + 0.03, PIVOT_Z + 0.115)
    for k in range(8):
        angle = 22.5 + 45.0 * k

        def place(x: float, z: float, lift: float, angle: float = angle) -> Vector:
            return on_cylinder(x, z, r + 0.016, lift, angle)

        plate_on(f"gallery_slot_{k + 1}", slot, place, "steel_dark", "body", front=0.005, back=-0.006, centre=(0.0, PIVOT_Z + 0.09))
    finials = []
    for k in range(8):
        angle = 45.0 * k
        tall = k % 2 == 0
        height = SPIRE_TALL if tall else SPIRE_SHORT
        w = 0.072 if tall else 0.056
        base = around(angle, r, PIVOT_Z - 0.004)
        out = around(angle, 1.0, 0.0)
        side = Vector((0.0, 0.0, 1.0)).cross(out).normalized()
        up = Vector((0.0, 0.0, 1.0))
        shaft_top = base.z + height * 0.42
        parts = []

        def box(centre: Vector, sx: float, sy: float, sz: float) -> Tuple[List[Vector], List[Tuple[int, ...]]]:
            corners = [centre + side * (sx * a) + out * (sy * b) + up * (sz * c) for c in (-1, 1) for b in (-1, 1) for a in (-1, 1)]
            return corners, [(0, 2, 3, 1), (4, 5, 7, 6), (0, 1, 5, 4), (2, 6, 7, 3), (0, 4, 6, 2), (1, 3, 7, 5)]

        parts.append(box(Vector((base.x, base.y, (base.z + shaft_top) * 0.5)), w * 0.5, w * 0.5, (shaft_top - base.z) * 0.5))
        parts.append(box(Vector((base.x, base.y, shaft_top + 0.009)), w * 0.66, w * 0.66, 0.009))
        apex = Vector((base.x, base.y, base.z + height))
        b = w * 0.42
        ring = [Vector((base.x, base.y, shaft_top + 0.018)) + side * sx * b + out * sy * b for sx, sy in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
        parts.append((ring + [apex], [(0, 1, 4), (1, 2, 4), (2, 3, 4), (3, 0, 4), (3, 2, 1, 0)]))
        if tall:
            # Four small pinnacles on the cap's corners.
            for sx, sy in ((-1, -1), (1, -1), (1, 1), (-1, 1)):
                c = Vector((base.x, base.y, shaft_top + 0.018)) + side * sx * w * 0.6 + out * sy * w * 0.6
                q = [c + side * ax * 0.008 + out * ay * 0.008 for ax, ay in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
                parts.append((q + [c + up * 0.07], [(0, 1, 4), (1, 2, 4), (2, 3, 4), (3, 0, 4), (3, 2, 1, 0)]))
        solid(f"spire_{k + 1}", *merge_meshes(parts), "armor", "body", smooth=False)
        finials.append(octahedron(apex + up * 0.012, (side, out, up), (0.012, 0.012, 0.022)))
    solid("finials", *merge_meshes(finials), "trim", "body", smooth=False)


# --------------------------------------------------------------------------------------
# Underside: the spine (clapper), cables and censers
# --------------------------------------------------------------------------------------


def build_spine() -> None:
    joints = spine_joints()
    bones = spine_bones()
    lengths = list(SPINE_LENGTHS)
    # The core, skinned along the whole chain.
    path, radii, weights = [], [], []
    total = sum(lengths)
    samples = [0.0, 0.3, 0.6, 0.85] + [sum(lengths[:i]) + f * lengths[i] for i in range(1, len(lengths)) for f in (0.0, 0.5)] + [total - 0.01]
    for s in sorted(set(round(v, 4) for v in samples)):
        path.append(Vector((0.0, 0.0, SPINE_TOP - s)))
        radii.append(0.024 if s < lengths[0] else 0.02 - 0.008 * (s - lengths[0]) / (total - lengths[0]))
        weights.append(chain_weights(bones, lengths, s, 0.03))
    skinned_tube("spine_core", path, radii, weights, "undersuit", "spine", segments=6)
    # The mount under the roof and the shank's collar.
    solid("spine_mount", *frustum(joints[0] + Vector((0, 0, 0.01)), joints[0] - Vector((0, 0, 0.08)), 0.06, 0.03, 6), "steel_dark", "spine_1")
    for i in range(1, len(bones)):
        head, tail = joints[i], joints[i + 1]
        r = 0.056 - 0.026 * (i - 1) / (len(bones) - 2)
        length = (head - tail).length
        a = head - Vector((0.0, 0.0, length * 0.12))
        b = head - Vector((0.0, 0.0, length * 0.78))
        parts = [frustum(a, b, r, r * 0.72, 6)]
        # A spike front and back, swept down; side hooks on every other vertebra.
        mid = head - Vector((0.0, 0.0, length * 0.4))
        for direction in (Vector((0.0, 1.0, 0.0)), Vector((0.0, -1.0, 0.0))):
            base = mid + direction * r * 0.7
            tip = mid + direction * r * 1.9 + Vector((0.0, 0.0, -r * 0.9))
            parts.append(frustum(base, tip, r * 0.3, 0.0, 4))
        if i % 2 == 1:
            for direction in (Vector((1.0, 0.0, 0.0)), Vector((-1.0, 0.0, 0.0))):
                base = mid + direction * r * 0.7
                tip = mid + direction * r * 1.6 + Vector((0.0, 0.0, r * 0.5))
                parts.append(frustum(base, tip, r * 0.22, 0.0, 4))
        solid(f"vertebra_{i + 1}", *merge_meshes(parts), "steel_dark", bones[i])
    # The clapper's head: a heavy hooked point.
    tip = joints[-1]
    solid("clapper", *frustum(tip + Vector((0.0, 0.0, 0.03)), tip - Vector((0.0, 0.0, 0.07)), 0.034, 0.0, 6), "steel_dark", bones[-1])


def build_cables() -> None:
    for k in range(1, len(CABLE_ANGLES) + 1):
        joints = cable_joints(k)
        bones = cable_bones(k)
        total = sum(CABLE_LENGTHS)
        path, radii, weights = [], [], []
        for step in range(13):
            s = total * step / 12
            path.append(joints[0] - Vector((0.0, 0.0, s)))
            radii.append(0.017 if step else 0.022)
            weights.append(chain_weights(bones, CABLE_LENGTHS, s, 0.035))
        skinned_tube(f"cable_{k}", path, radii, weights, "undersuit", f"cable_{k}", segments=5)
        end = joints[-1]
        solid(f"cable_plug_{k}", *frustum(end + Vector((0, 0, 0.012)), end - Vector((0, 0, 0.03)), 0.024, 0.018, 6), "steel_dark", bones[-1])


def build_censer(side: str) -> None:
    joints = censer_joints(side)
    bones = censer_bones(side)
    # Chains: flat diamond links, alternately turned, and a bracket in the hollow.
    links = []
    for bone, (head, tail) in zip(bones[:2], zip(joints, joints[1:])):
        length = (head - tail).length
        count = max(3, round(length / 0.034))
        parts = []
        for i in range(count):
            centre = head.lerp(tail, (i + 0.5) / count)
            wide = Vector((1.0, 0.0, 0.0)) if (i + (0 if bone.endswith("_1") else count)) % 2 == 0 else Vector((0.0, 1.0, 0.0))
            thin = Vector((0.0, 0.0, 1.0)).cross(wide)
            parts.append(octahedron(centre, (Vector((0.0, 0.0, 1.0)), wide, thin), (0.5 * length / count + 0.004, 0.011, 0.004)))
        links.append((bone, parts))
    for bone, parts in links:
        solid(f"chain_{bone}", *merge_meshes(parts), "steel", bone)
    # A hanger arm from the hollow's wall in to the chain, so the censer swings clear of the lip.
    anchor = joints[0]
    out = Vector((anchor.x, anchor.y, 0.0)).normalized()
    wall = out * (hollow_r(CENSER_Z + 0.02) + 0.01) + Vector((0.0, 0.0, CENSER_Z + 0.02))
    arm = merge_meshes([frustum(wall, anchor + Vector((0.0, 0.0, 0.004)), 0.016, 0.011, 4, front=Vector((0.0, 0.0, 1.0)), turn=45.0), frustum(anchor + Vector((0, 0, 0.012)), anchor - Vector((0, 0, 0.012)), 0.014, 0.014, 6)])
    solid(f"censer_arm_{side}", *arm, "steel_dark", "body")
    # The lantern: roof, cage rings and bars, cup and point; a core and its flame.
    top = joints[2]
    bone = bones[2]
    down = Vector((0.0, 0.0, -1.0))
    z = lambda d: top + down * d  # noqa: E731
    dark = [
        frustum(z(0.0), z(0.006), 0.012, 0.012, 6),
        frustum(z(0.062), z(0.006), 0.078, 0.0, 6, turn=30.0),
        frustum(z(0.178), z(0.216), 0.072, 0.024, 6, turn=30.0),
        frustum(z(0.216), z(0.26), 0.024, 0.0, 6, turn=30.0),
    ]
    for k in range(6):
        t = math.radians(60.0 * k + 30.0)
        offset = Vector((math.cos(t), math.sin(t), 0.0)) * 0.066
        dark.append(frustum(z(0.064) + offset, z(0.176) + offset, 0.0075, 0.0075, 4, turn=45.0))
    solid(f"censer_frame_{side}", *merge_meshes(dark), "steel_dark", bone)
    rings = merge_meshes([frustum(z(0.06), z(0.074), 0.074, 0.074, 6, turn=30.0), frustum(z(0.168), z(0.182), 0.074, 0.074, 6, turn=30.0)])
    solid(f"censer_rings_{side}", *rings, "steel", bone)
    core = octahedron(z(0.122), (Vector((1, 0, 0)), Vector((0, 1, 0)), Vector((0, 0, 1))), (0.034, 0.034, 0.044))
    solid(f"censer_core_{side}", *core, "energy", bone)
    flame_rings = []
    for d, radius in ((0.15, 0.04), (0.118, 0.05), (0.09, 0.036)):
        flame_rings.append([z(d) + Vector((math.cos(2 * math.pi * k / 6), math.sin(2 * math.pi * k / 6), 0.0)) * radius for k in range(6)])
    verts, faces = grid(flame_rings, wrap_rings=False, wrap_points=True, caps=True)
    verts[-2], verts[-1] = z(0.172), z(0.066)  # pull the caps out into points
    solid(f"censer_flame_{side}", verts, faces, "energy_halo", bone)


def build_shards() -> None:
    """Four crystals: a translucent faceted shell round a bright core, along each shard
    bone from SHARD_BASE to the tip."""
    rng = random.Random(7)
    centre = Vector((0.0, 0.0, HALO_Z))
    for k in SLOTS:
        axis = shard_direction(k)
        tangent = shard_tangent(k)
        up = axis.cross(tangent).normalized()

        def ring(distance: float, radius: float, phase: float, jitter: float) -> List[Vector]:
            pts = []
            for i in range(6):
                t = phase + 2.0 * math.pi * i / 6 + rng.uniform(-jitter, jitter)
                rr = radius * rng.uniform(0.82, 1.08)
                pts.append(centre + axis * distance + (tangent * math.cos(t) + up * math.sin(t) * 0.8) * rr)
            return pts

        for label, material, scale in (("shell", "energy_halo", 1.0), ("core", "energy", 0.5)):
            base = centre + axis * (SHARD_BASE + (1 - scale) * 0.05)
            tip = centre + axis * (SHARD_TIP - (1 - scale) * 0.08)
            r1 = ring(0.68, 0.075 * scale, 0.0, 0.12)
            r2 = ring(0.79, 0.058 * scale, 0.5, 0.1)
            verts = r1 + r2 + [tip, base]
            faces = []
            for i in range(6):
                i2 = (i + 1) % 6
                faces.append((i, i2, 6 + i2, 6 + i))
                faces.append((6 + i, 6 + i2, 12))
                faces.append((i2, i, 13))
            solid(f"shard_{k}_{label}", verts, faces, material, f"shard_{k}")


# --------------------------------------------------------------------------------------
# Effect anchors
# --------------------------------------------------------------------------------------


def bone_point(bone: str, fraction: float) -> Vector:
    spec = BONES[bone]
    return Vector(spec.head).lerp(Vector(spec.tail), fraction)


def tallest_spire_tip() -> Vector:
    return around(0.0, GALLERY_R, PIVOT_Z - 0.004 + SPIRE_TALL)


# The runtime's anchor names (shared with the other fighters) mapped onto the bell, plus
# extras. fx_lance_tip / fx_lance_butt are the front lip (where the Toll strikes) and the
# crown pivot; fx_wing_* the leading shard's tip and the tallest spire; fx_foot_* the left
# and right censers; fx_eye_l / _r two points on the iris, so their glows merge.
FX_ANCHORS: Tuple[Tuple[str, str, Callable[[], Vector]], ...] = (
    ("fx_lance_tip", "body", lambda: around(0.0, skin_r(Z0 + 0.012) + 0.01, Z0 + 0.012)),
    ("fx_lance_butt", "body", lambda: CROWN.copy()),
    ("fx_chest", "body", lambda: Vector((0.0, -0.06, 0.97))),
    ("fx_back", "body", lambda: Vector((0.0, 0.0, Z0))),
    ("fx_foot_l", "censer.L", lambda: bone_point("censer.L", 1.0)),
    ("fx_foot_r", "censer.R", lambda: bone_point("censer.R", 1.0)),
    ("fx_wing_tip", "shard_1", lambda: bone_point("shard_1", 1.0)),
    ("fx_wing_mid", "body", tallest_spire_tip),
    ("fx_eye_l", "eye", lambda: EYE_C + Vector((0.018, -EYE_R - 0.01, 0.0))),
    ("fx_eye_r", "eye", lambda: EYE_C + Vector((-0.018, -EYE_R - 0.01, 0.0))),
    ("fx_eye", "eye", lambda: EYE_C + Vector((0.0, -EYE_R - 0.012, 0.0))),
    ("fx_mouth", "body", lambda: Vector((0.0, 0.0, Z0))),
    ("fx_ring", "body", lambda: Vector((0.0, 0.0, BANDS[0][0]))),
    ("fx_shard_launch", "shard_1", lambda: bone_point("shard_1", 1.0)),
    ("fx_shard_1", "shard_1", lambda: bone_point("shard_1", 1.0)),
    ("fx_shard_2", "shard_2", lambda: bone_point("shard_2", 1.0)),
    ("fx_shard_3", "shard_3", lambda: bone_point("shard_3", 1.0)),
    ("fx_shard_4", "shard_4", lambda: bone_point("shard_4", 1.0)),
    ("fx_censer_l", "censer.L", lambda: bone_point("censer.L", 0.47)),
    ("fx_censer_c", "censer.C", lambda: bone_point("censer.C", 0.47)),
    ("fx_censer_r", "censer.R", lambda: bone_point("censer.R", 0.47)),
    ("fx_mantle_tip", "body", tallest_spire_tip),
)


def scale_matrix() -> Matrix:
    pivot = Vector((0.0, 0.0, EYE_Z))
    return Matrix.Translation(pivot) @ Matrix.Diagonal((BELL_SCALE, BELL_SCALE, BELL_SCALE, 1.0)) @ Matrix.Translation(-pivot)


def scaled_z(z: float) -> float:
    return EYE_Z + BELL_SCALE * (z - EYE_Z)


def rescale() -> None:
    """Shrink the built bones and parts by BELL_SCALE about the eye (see BELL_SCALE)."""
    if BELL_SCALE == 1.0:
        return
    m = scale_matrix()
    bpy.context.view_layer.objects.active = S.rig
    bpy.ops.object.mode_set(mode="EDIT")
    for bone in S.rig.data.edit_bones:
        bone.transform(m, scale=True, roll=True)
    bpy.ops.object.mode_set(mode="OBJECT")
    bpy.context.view_layer.update()
    for obj in S.parts:
        world = obj.matrix_world.copy()
        obj.data.transform(world.inverted() @ m @ world)
    bpy.context.view_layer.update()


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
        anchor.matrix_world = Matrix.Translation(scale_matrix() @ where())
        S.fx_objects.append(anchor)


def build_character(*, game_detail: bool = False) -> None:
    build_body()
    build_bands()
    build_straps()
    build_eye()
    build_crest(0.0, "front", (0.042, 0.026))
    build_crest(180.0, "back", (0.034,))
    build_tracery()
    build_crown()
    build_spine()
    build_cables()
    for side in CENSERS:
        build_censer(side)
    build_shards()
    if game_detail:
        from bell_detail import build_game_armour
        build_game_armour(on_skin, almond_point)
    rescale()
    build_fx_anchors()


S.prefix = "BL"
S.asset_id = ASSET_ID
S.collection_name = "Bell"
S.palette = PALETTE
S.bones = BONES
S.group_for_bone = group_for_bone
S.ik_chains = ()
S.glb_path = GLB_PATH
S.fx_events_path = FX_EVENTS_PATH
S.metrics_path = METRICS_PATH
S.clipping_path = CLIPPING_PATH
S.clips_dir = CLIPS_DIR


def build_model(style: str = "toon") -> bpy.types.Object:
    """Build the Bell (materials, rig, parts, outlines, anchors) into a new collection of
    the current scene without clearing it; returns the armature."""
    S.style = style
    S.parts, S.fx_objects, S.materials = [], [], {}
    build_materials()
    S.collection = bpy.data.collections.new(S.collection_name)
    bpy.context.scene.collection.children.link(S.collection)
    build_rig()
    S.rig.data.pose_position = "REST"
    build_character()
    if S.style == "toon":
        apply_outlines()
    S.rig.data.pose_position = "POSE"
    return S.rig


def build_scene(style: str, *, game_detail: bool = False) -> bpy.types.Object:
    """A fresh review scene (clears everything) with the Bell in it; returns the camera."""
    S.style = style
    clear_scene()
    camera = setup_scene()
    build_materials()
    build_rig()
    S.rig.data.pose_position = "REST"
    build_character(game_detail=game_detail)
    if S.style == "toon":
        apply_outlines()
    S.rig.data.pose_position = "POSE"
    return camera


# --------------------------------------------------------------------------------------
# Poses
# --------------------------------------------------------------------------------------
# The body hangs from the crown pivot. `bell` composes a whole pose from readable terms:
# lean (degrees, + tips the crown toward the opponent), roll (+ crown to its left), yaw
# (+ turns the face to its left), turned about `pivot` (the body's middle by default; the
# crown for a true bell swing); the eye's look (up, left), the lids (0 shut, 1 open), the
# shards (offsets from their slots), and how the chains hang: gravity plus `drag` (world
# metres-ish; +Y trails them back), or flung out along the bell (`splay`, `along`) when it
# tumbles. Chains are solved as they hang at each key; damped springs add the swing.

LID_CHANNELS = ("lid.U", "lid.D")
IDLE: Pose = {}
KEY_POSES: Dict[str, Pose] = {"bind": {}}
# How far down the spine gravity wins over the bell's own axis (the shank stays inside).
SPINE_GRAVITY: Tuple[float, ...] = (0.12, 0.3, 0.42, 0.55, 0.65, 0.74, 0.8, 0.85)
DOWN = Vector((0.0, 0.0, -1.0))


def body_channels(lean: float, roll: float, yaw: float) -> Vec3:
    return (-lean, -yaw, -roll)


def shard_channels(k: int, *, dyaw: float = 0.0, delev: float = 0.0, twist: float = 0.0) -> Vec3:
    return (dyaw, twist, -(SLOTS[k][1] + delev))


def bell(
    lean: float = 0.0,
    roll: float = 0.0,
    yaw: float = 0.0,
    *,
    pivot: Optional[Vector] = None,
    loc: Vec3 = (0.0, 0.0, 0.0),
    look: Tuple[float, float] = (0.0, 0.0),
    lids: float = 1.0,
    rise: float = 0.0,
    out: float = 0.0,
    twist: float = 0.0,
    shards: Optional[Dict[int, Dict[str, float]]] = None,
    drag: Vec3 = (0.0, 0.0, 0.0),
    splay: float = 0.0,
    along: float = 0.0,
    world: float = 1.0,
    flail: float = 0.0,
    seed: int = 1,
    spine_gravity: float = 1.0,
    spine_reach: float = 0.0,
    cable_drag: float = 0.0,
    compat: Optional[Pose] = None,
) -> Pose:
    """A full pose (see the section note). `shards` overrides per shard: dyaw, delev, twist,
    out, shrink. `spine_reach` swings the spine's lower half toward the front lip (the
    clapper's strike)."""
    pose: Pose = {"body": body_channels(lean, roll, yaw)}
    centre = (pivot if pivot is not None else CENTRE).copy()
    moved = body_carry(pose) @ centre
    pose["_loc"] = tuple(centre - moved + Vector(loc))
    pose["eye"] = (look[0], 0.0, look[1])
    pose["lid.U"] = (LID_OPEN_UP * lids, 0.0, 0.0)
    pose["lid.D"] = (-LID_OPEN_DOWN * lids, 0.0, 0.0)
    for k in SLOTS:
        o = dict(dyaw=0.0, delev=rise, twist=twist, out=out, shrink=0.0)
        o.update((shards or {}).get(k, {}))
        pose[f"shard_{k}"] = shard_channels(k, dyaw=o["dyaw"], delev=o["delev"], twist=o["twist"])
        pose[f"_out.shard_{k}"] = (o["out"], o["shrink"], 0.0)
    compat = compat if compat is not None else (IDLE or None)
    carry = body_carry(pose).to_3x3()
    axis_down = (carry @ DOWN).normalized()
    rng = random.Random(seed)

    def jitter(amount: float) -> Vector:
        return Vector((rng.uniform(-1, 1), rng.uniform(-1, 1), rng.uniform(-0.3, 0.3))) * amount

    gravity = (DOWN + Vector((drag[0], drag[1], min(drag[2], 0.6)))).normalized()
    spine_gravity_dir = (DOWN + Vector((drag[0], drag[1], min(drag[2], 0.35)))).normalized()
    # The spine: the shank follows the bell; gravity takes over toward the clapper's head.
    joints = spine_joints()
    head = (body_carry(pose) @ joints[0])
    path = [head]
    reach = (carry @ Vector((0.0, -1.0, 0.0))).normalized()
    for index, length in enumerate(SPINE_LENGTHS):
        g = min(1.0, SPINE_GRAVITY[index] * spine_gravity)
        d = axis_down.lerp(spine_gravity_dir, g * world)
        if spine_reach and index >= 3:
            d = d + reach * spine_reach * (index - 2) / 5.0
        if flail:
            d = d + jitter(flail * 0.6 * index / 7.0)
        path.append(path[-1] + d.normalized() * length)
    pose = follow(pose, spine_bones(), path, compat)
    # The censers: gravity and drag, or flung out round the mouth.
    for side, (angle, _) in CENSERS.items():
        radial = around(angle, 1.0, 0.0)
        d = gravity * world + carry @ (radial * splay + DOWN * along) * (1.0 - world)
        bones = censer_bones(side)
        start = body_carry(pose) @ censer_joints(side)[0]
        path = [start]
        for i, bone in enumerate(bones):
            step = d + (jitter(flail) if flail else Vector())
            path.append(path[-1] + step.normalized() * S.rig.data.bones[bone].length)
        pose = follow(pose, bones, path, compat)
    # The cables: their own curl, in the bell's frame, eased toward hanging with the drag.
    for k in range(1, len(CABLE_ANGLES) + 1):
        radial = around(CABLE_ANGLES[k - 1], 1.0, 0.0)
        root = cable_joints(k)[0]
        shape = [root, root + radial * -0.035 + DOWN * 0.15, root + radial * -0.15 + DOWN * 0.27, root + radial * -0.31 + DOWN * 0.29, root + radial * -0.43 + DOWN * 0.21]
        posed = [body_carry(pose) @ p for p in shape]
        if cable_drag > 0.0 or world < 1.0:
            hang_dir = (gravity * world + carry @ (radial * splay + DOWN * along) * (1.0 - world)).normalized()
            hung = [posed[0] + hang_dir * (p - shape[0]).length for p in shape]
            w = cable_drag if world >= 1.0 else max(cable_drag, 0.6)
            posed = [a.lerp(b, w) for a, b in zip(posed, hung)]
        if flail:
            posed = [p + jitter(flail * 0.5 * i / 4.0) for i, p in enumerate(posed)]
        pose = follow(pose, cable_bones(k), catmull(posed), compat)
    return pose


def catmull(points: Sequence[Vector], samples: int = 12) -> List[Vector]:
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


def shudder(pose: Pose, amount: float, seed: int) -> Pose:
    """A ringing tremor through the body, the eye and the shards, for tense holds."""
    rng = [math.sin(seed * 12.9898 + i * 78.233) * 43758.5453 % 1.0 - 0.5 for i in range(24)]
    out = dict(pose)
    x, y, z = out.get("body", (0.0, 0.0, 0.0))
    out["body"] = (x + amount * rng[0], y + amount * 0.4 * rng[1], z + amount * rng[2])
    for i, name in enumerate(SHARDS):
        sx, sy, sz = out.get(name, (0.0, 0.0, 0.0))
        out[name] = (sx + amount * 1.5 * rng[3 + i], sy, sz + amount * 1.5 * rng[8 + i])
    return out


def with_lids(pose: Pose, lids: float) -> Pose:
    out = dict(pose)
    out["lid.U"] = (LID_OPEN_UP * lids, 0.0, 0.0)
    out["lid.D"] = (-LID_OPEN_DOWN * lids, 0.0, 0.0)
    return out


# Secondary motion: each listed channel chases its keyed target as a damped spring
# (frequency in Hz, damping ratio): the spine stiff at its root, the censers' chains slow
# and lightly damped so they swing on after the bell stops.
SPRINGS: Dict[str, Tuple[float, float]] = {
    **{name: (5.2 - 0.36 * i, 0.82 - 0.05 * i) for i, name in enumerate(spine_bones())},
    **{name: spring for k in range(1, 5) for name, spring in zip(cable_bones(k), ((3.6, 0.6), (3.0, 0.5), (2.6, 0.42)))},
    **{name: spring for side in CENSERS for name, spring in zip(censer_bones(side), ((1.7, 0.3), (2.0, 0.32), (2.4, 0.36)))},
}


def hover_motion(phase: float, amount: float) -> Pose:
    """Additive hover: a slow bob and regal sway, the eye drifting, the shards bobbing out
    of step, the chains countering the sway a beat late (their springs carry it on) and a
    wave down the spine and cables. Whole-number harmonics keep loops seamless."""

    def wave(harmonic: int, offset: float, amplitude: float) -> float:
        return amount * amplitude * math.sin(2.0 * math.pi * harmonic * phase - offset)

    lean = wave(1, 0.4, 1.4)
    roll = wave(1, 1.9, 1.1)
    pose: Pose = {
        "_loc": (wave(1, 1.2, 0.006), wave(1, 2.6, 0.004), wave(1, 0.0, 0.022) + wave(2, 0.7, 0.005)),
        "body": body_channels(lean, roll, wave(1, 2.8, 1.6)),
        "eye": (wave(2, 0.5, 1.5), 0.0, wave(1, 1.0, 4.0)),
    }
    for side, shift in (("L", 0.0), ("C", 1.1), ("R", 2.0)):
        pose[f"chain_{side}_1"] = (lean + wave(1, 0.6 + shift, 2.5), 0.0, roll + wave(1, 2.1 + shift, 2.0))
        pose[f"censer.{side}"] = (wave(1, 1.3 + shift, 2.0), wave(1, shift, 6.0), wave(1, 2.6 + shift, 1.5))
    for index, name in enumerate(spine_bones()):
        share = 0.1 + 0.08 * index
        pose[name] = (lean * share + wave(1, 0.5 * index, 0.4 + 0.5 * index), 0.0, roll * share + wave(1, 0.5 * index + 1.6, 0.3 + 0.45 * index))
    for k in range(1, 5):
        for index, name in enumerate(cable_bones(k)):
            pose[name] = (wave(1, 0.8 * index + k * 1.3, 2.0 + 1.5 * index), 0.0, wave(1, 0.8 * index + k * 1.3 + 1.5, 1.5 + index))
    for k in SLOTS:
        pose[f"shard_{k}"] = (wave(1, 1.7 * k, 2.0), wave(1, 0.9 * k, 14.0), wave(2, 1.3 * k, 3.0))
    return pose


@dataclass(frozen=True)
class BellClip(Clip):
    """A clip whose halo turns `spin` degrees across it on top of its keys (linearly, so
    every hover loop turns the orbit in step: one turn per 48 frames)."""

    spin: float = 0.0


ORBIT_PER_FRAME = 360.0 / 48.0
_CLIP_POSES: Dict[str, List[Pose]] = {}


def clip_poses(clip: Clip) -> List[Pose]:
    """Per-frame poses: keyed targets plus hover and the orbit's spin, through the springs."""
    if clip.name not in _CLIP_POSES:
        spin = getattr(clip, "spin", 0.0)
        targets = []
        for frame in range(1, clip.frames + 1):
            phase = clip.hover_cycles * (frame - 1) / clip.frames
            pose = add_pose(sample_keys(clip.keys, frame, clip.loop), S.hover_motion(phase, clip.hover))
            if spin:
                pose = add_pose(pose, {"halo": (0.0, spin * (frame - 1) / clip.frames, 0.0)})
            targets.append(pose)
        _CLIP_POSES[clip.name] = simulate_springs(targets, clip.loop, clip.snap)
    return _CLIP_POSES[clip.name]


common.clip_poses = clip_poses


def bake_clip(clip: Clip) -> bpy.types.Action:
    """The shared bake, plus the shards' translation and scale."""
    S.rig.animation_data_create()
    action = bpy.data.actions.new(f"{S.prefix}_{clip.name}")
    action.use_fake_user = True
    S.rig.animation_data.action = action
    for frame, pose in enumerate(clip_poses(clip), start=1):
        apply_pose(pose)
        for pose_bone in S.rig.pose.bones:
            pose_bone.keyframe_insert("rotation_euler", frame=frame)
        S.rig.pose.bones["root"].keyframe_insert("location", frame=frame)
        for name in SHARDS:
            S.rig.pose.bones[name].keyframe_insert("location", frame=frame)
            S.rig.pose.bones[name].keyframe_insert("scale", frame=frame)
    return action


common.bake_clip = bake_clip


def build_key_poses() -> Dict[str, Pose]:
    global IDLE
    IDLE = {}
    IDLE = bell(3.0, 1.0, look=(-3.0, -4.0), drag=(0.0, 0.04, 0.0))
    poses: Dict[str, Pose] = {"idle": IDLE}
    poses["idle_b"] = bell(1.0, -1.5, 2.0, look=(-1.0, 6.0), lids=0.94, loc=(0.0, 0.0, 0.01), drag=(0.03, -0.03, 0.0))
    poses["dormant"] = bell(0.0, 0.0, lids=0.0, rise=-12.0, out=-0.05, look=(-6.0, 0.0))
    # The shards sweep back into a cone round the bell, all at one elevation, like fins.
    swept = {1: dict(delev=-38.0), 3: dict(delev=-38.0), 2: dict(delev=-6.0), 4: dict(delev=-6.0)}
    poses["boost"] = bell(70.0, look=(28.0, 0.0), lids=0.85, out=-0.04, shards=swept, drag=(0.0, 1.6, 0.2), cable_drag=0.85)
    poses["move_forward"] = bell(13.0, look=(10.0, 0.0), drag=(0.0, 0.45, 0.0), cable_drag=0.3, rise=-4.0)
    poses["move_back"] = bell(-11.0, look=(-9.0, 0.0), drag=(0.0, -0.4, 0.0), cable_drag=0.3, rise=4.0)
    poses["toll_rear"] = bell(-26.0, pivot=CROWN, loc=(0.0, 0.04, 0.05), look=(-20.0, 0.0), lids=1.05, rise=8.0, out=-0.08, drag=(0.0, -0.1, 0.0))
    poses["toll_strike"] = bell(20.0, pivot=CROWN, loc=(0.0, -0.03, 0.02), look=(14.0, 0.0), lids=1.1, rise=6.0, out=0.12, twist=60.0, spine_reach=0.12, spine_gravity=0.7)
    poses["knell_apex"] = bell(-16.0, loc=(0.0, -0.12, 0.32), look=(-30.0, 0.0), lids=0.7, rise=18.0, out=0.04, drag=(0.0, 0.2, 0.0))
    poses["knell_drop"] = bell(-8.0, loc=(0.0, -0.1, -0.12), look=(-25.0, 0.0), lids=1.08, rise=24.0, out=0.08, drag=(0.0, 0.0, 1.2), cable_drag=0.7)
    poses["shard_aim"] = bell(-5.0, loc=(0.0, 0.02, 0.0), look=(4.0, 0.0), lids=1.15, shards={1: dict(dyaw=45.0, delev=-16.0, twist=180.0, out=-0.05), 2: dict(dyaw=10.0), 4: dict(dyaw=-10.0)})
    poses["shard_fire"] = bell(-9.0, loc=(0.0, 0.05, 0.0), look=(2.0, 0.0), lids=1.05, shards={1: dict(dyaw=45.0, delev=-16.0, twist=200.0, out=0.35, shrink=0.2), 2: dict(dyaw=10.0), 4: dict(dyaw=-10.0)})
    poses["lidfall"] = bell(2.0, loc=(0.0, 0.0, -0.07), lids=0.0, rise=-8.0, out=-0.16, drag=(0.0, 0.0, 0.5))
    poses["peal"] = bell(8.0, -3.0, loc=(0.0, 0.0, 0.02), lids=1.1, out=0.1)
    poses["tumble"] = bell(-135.0, 12.0, lids=0.3, out=0.08, world=0.0, splay=0.7, along=1.0, flail=0.25, seed=3, cable_drag=0.7)
    poses["dunked_hit"] = bell(-50.0, 16.0, loc=(0.0, 0.0, -0.14), lids=0.0, rise=25.0, out=0.1, world=0.0, splay=0.6, along=1.0, flail=0.2, seed=5)
    poses["crumpled"] = bell(-150.0, 10.0, loc=(0.0, 0.0, -0.26), lids=0.0, rise=-20.0, out=-0.06, world=0.0, splay=0.6, along=1.0, seed=9)
    return poses


def build_clips() -> None:
    poses = build_key_poses()
    KEY_POSES.clear()
    KEY_POSES["bind"] = {}
    KEY_POSES.update(poses)
    idle, idle_b = poses["idle"], poses["idle_b"]

    def loop2(frames: int, a: Pose, b: Pose) -> Tuple[Key, ...]:
        half = frames // 2
        return (Key(1, a), Key(1 + half, b), Key(frames + 1, a))

    # Rest (the countdown) and the intro: dormant with the lids shut, then the wake.
    dormant = poses["dormant"]
    dormant_b = bell(0.0, -0.8, 1.0, lids=0.0, rise=-14.0, out=-0.05, look=(-6.0, 0.0), loc=(0.0, 0.0, -0.008))
    wake_tense = shudder(dormant, 1.2, 4)
    crack = with_lids(dormant, 0.22)
    catch = with_lids(dormant, 0.16)
    crack_hold = with_lids(dormant, 0.2)
    wide = bell(1.0, 0.0, look=(-1.0, 0.0), lids=1.08, rise=-2.0, out=0.02, loc=(0.0, 0.0, 0.03))
    wide_settle = bell(2.5, 0.6, look=(-2.0, -2.0), lids=0.98, loc=(0.0, 0.0, 0.012))

    # Movement.
    glide = bell(8.0, look=(-6.0, 0.0), drag=(0.0, 0.35, 0.05), cable_drag=0.3)
    glide_b = bell(6.0, 2.0, look=(-5.0, 3.0), drag=(0.04, 0.3, 0.05), cable_drag=0.3, loc=(0.0, 0.0, 0.015))
    boost = poses["boost"]
    boost_a = add_pose(boost, {"body": body_channels(1.5, 1.0, 0.0), "_loc": (0.0, 0.0, 0.015)})
    boost_b = add_pose(boost, {"body": body_channels(-1.5, -1.0, 0.0), "_loc": (0.0, 0.0, -0.012)})
    fwd_a = poses["move_forward"]
    # A heavy pendulum. Lead with the crown and let the chains trail.
    fwd_b = bell(24.0, 4.0, look=(12.0, 0.0), drag=(0.05, 0.55, 0.05), cable_drag=0.35, rise=-5.0, loc=(0.0, -0.03, 0.0))
    back_a = poses["move_back"]
    back_b = bell(-21.0, -4.0, look=(-10.0, 0.0), drag=(-0.04, -0.5, 0.0), cable_drag=0.35, rise=5.0, loc=(0.0, 0.03, 0.0))
    up_a = bell(2.0, look=(-3.0, 0.0), drag=(0.0, 0.15, -0.6), cable_drag=0.4, rise=-8.0)
    up_b = bell(10.0, 3.0, out=0.075, twist=8, look=(-4.0, 2.0), drag=(0.03, 0.2, -0.7), cable_drag=0.45, rise=-26.0, loc=(0.0, 0.0, 0.066))
    down_a = bell(-3.0, look=(-6.0, 0.0), drag=(0.0, 0.3, 0.55), cable_drag=0.4, rise=10.0)
    down_b = bell(-11.0, -4.0, out=0.09, twist=-8, look=(-7.0, -2.0), drag=(-0.03, 0.34, 0.6), cable_drag=0.45, rise=29.0, loc=(0.0, 0.0, -0.065))

    # The Toll: rears back on the crown, swings through, the clapper strikes, it rings.
    gather = bell(4.0, loc=(0.0, 0.0, -0.03), look=(-4.0, 0.0), lids=0.9, out=-0.06)
    rear = poses["toll_rear"]
    rear_top = shudder(bell(-29.0, pivot=CROWN, loc=(0.0, 0.045, 0.055), look=(-22.0, 0.0), lids=1.06, rise=9.0, out=-0.09, drag=(0.0, -0.12, 0.0)), 1.4, 2)
    strike = poses["toll_strike"]
    jolt_a = shudder(bell(17.0, pivot=CROWN, loc=(0.0, -0.025, 0.02), look=(12.0, 0.0), lids=1.1, rise=6.0, out=0.13, twist=70.0, spine_reach=0.12, spine_gravity=0.7), 3.0, 6)
    jolt_b = shudder(bell(18.0, pivot=CROWN, loc=(0.0, -0.025, 0.02), look=(12.0, 0.0), lids=1.08, rise=6.0, out=0.12, twist=80.0, spine_reach=0.08, spine_gravity=0.8), 2.4, 8)
    swing_back = bell(-11.0, pivot=CROWN, loc=(0.0, 0.01, 0.01), look=(-8.0, 0.0), out=0.05, twist=40.0)
    swing_2 = bell(7.0, pivot=CROWN, look=(4.0, 0.0), out=0.02, twist=20.0)
    swing_3 = bell(-2.0, pivot=CROWN, look=(-3.0, -2.0), twist=8.0)
    swing_4 = bell(3.0, 0.8, look=(-3.0, -3.0))
    idle_spun = idle

    # The Knell: rises over the target, tips its mouth onto it, drops, drives, rights itself.
    dip = bell(-4.0, loc=(0.0, 0.02, -0.07), lids=0.9, rise=-6.0, out=-0.06, drag=(0.0, 0.0, 0.3))
    rise = bell(-6.0, loc=(0.0, -0.06, 0.22), look=(-18.0, 0.0), rise=8.0, drag=(0.0, 0.1, -0.3))
    apex = poses["knell_apex"]
    apex_tense = shudder(bell(-18.0, loc=(0.0, -0.13, 0.33), look=(-31.0, 0.0), lids=0.66, rise=19.0, out=0.05, drag=(0.0, 0.2, 0.0)), 1.5, 3)
    drop = poses["knell_drop"]
    press = shudder(bell(-6.0, loc=(0.0, -0.08, -0.2), look=(-22.0, 0.0), lids=1.0, rise=20.0, out=0.06, drag=(0.0, 0.0, 0.8), cable_drag=0.5), 2.0, 11)
    drive = bell(-4.0, loc=(0.0, -0.06, -0.26), look=(-18.0, 0.0), rise=12.0, out=0.03, drag=(0.0, 0.0, 0.4))
    right = bell(6.0, loc=(0.0, -0.02, -0.06), look=(-6.0, 0.0), lids=0.95, rise=-4.0, drag=(0.0, 0.0, -0.2))
    settle = bell(0.0, loc=(0.0, 0.0, 0.02), look=(-4.0, 0.0), rise=2.0)

    # The Shard: the leading shard swings round to the front, points, fires, re-forms.
    aim = poses["shard_aim"]
    aim_half = bell(-2.0, look=(0.0, 0.0), lids=1.05, shards={1: dict(dyaw=22.0, delev=-8.0, twist=90.0), 2: dict(dyaw=5.0), 4: dict(dyaw=-5.0)})
    fire = poses["shard_fire"]
    gone = bell(-9.0, loc=(0.0, 0.05, 0.0), look=(2.0, 0.0), lids=1.0, shards={1: dict(dyaw=45.0, delev=-16.0, twist=220.0, out=0.75, shrink=1.0), 2: dict(dyaw=10.0), 4: dict(dyaw=-10.0)})
    hidden = bell(-6.0, loc=(0.0, 0.03, 0.0), look=(0.0, 0.0), shards={1: dict(shrink=1.0, twist=-60.0), 2: dict(dyaw=6.0), 4: dict(dyaw=-6.0)})
    reform = bell(-1.0, look=(-2.0, -1.0), shards={1: dict(shrink=0.6, twist=-30.0)})
    reformed = merged(idle, {})

    # Lidfall: the lids slam, the bell drops a hand's breadth and rings dull; the shards
    # close in round it.
    slam_a = with_lids(idle, 0.45)
    shut = bell(2.0, loc=(0.0, 0.0, -0.05), lids=0.0, rise=-6.0, out=-0.14, drag=(0.0, 0.0, 0.4))
    lidfall = poses["lidfall"]
    bounce = shudder(with_lids(lidfall, 0.07), 2.5, 2)
    dull = shudder(lidfall, 1.8, 5)
    dull_b = shudder(lidfall, 0.8, 7)
    hold = bell(1.5, loc=(0.0, 0.0, -0.06), lids=0.0, rise=-8.0, out=-0.16)
    peek = bell(2.0, loc=(0.0, 0.0, -0.05), lids=0.32, rise=-6.0, out=-0.12, look=(-4.0, 0.0))
    opening = bell(2.5, loc=(0.0, 0.0, -0.025), lids=0.72, rise=-3.0, out=-0.06, look=(-3.0, -2.0))

    # Peal: from a tumble it snaps upright and rings; heavy, it stops dead.
    tumbled = bell(-70.0, 20.0, lids=0.2, out=0.1, world=0.0, splay=0.7, along=1.0, flail=0.2, seed=13)
    snap = bell(-20.0, 6.0, lids=0.6, out=0.06, drag=(0.0, 0.0, 0.4))
    peal = poses["peal"]
    peal_ring = shudder(bell(-4.0, 1.0, lids=1.0, out=0.04), 1.6, 9)
    peal_settle = bell(2.0, look=(-3.0, 0.0))

    # Helpless: tumbling mouth over crown, the lids blinking, everything flung.
    blinks = (0.2, 0.9, 0.05, 0.0, 0.85, 1.0, 0.3, 0.0)
    tumble_keys = []
    for i in range(9):
        index = i % 8
        pose = bell(-45.0 * i, 12.0 * math.sin(i * 1.3) if i < 8 else 0.0, lids=blinks[index], out=0.08, rise=10.0 * math.sin(i * 2.1) if i < 8 else 0.0, twist=45.0 * index,
                    world=0.0, splay=0.7, along=1.0, flail=0.22 if i < 8 else 0.22, seed=20 + index, cable_drag=0.7)
        if i == 8:
            pose = merged(tumble_keys[0].pose, {"body": body_channels(-360.0, 0.0, 0.0)})
        tumble_keys.append(Key(1 + 6 * i, pose, "linear"))

    # Dunked and recover.
    hit = bell(-35.0, 10.0, loc=(0.0, 0.0, -0.08), lids=0.0, rise=25.0, out=0.1, world=0.0, splay=0.6, along=1.0, flail=0.2, seed=4)
    hit_peak = poses["dunked_hit"]
    spin_a = bell(-95.0, 8.0, loc=(0.0, 0.0, -0.2), lids=0.2, rise=15.0, out=0.08, world=0.0, splay=0.6, along=1.0, flail=0.25, seed=6)
    spin_b = bell(-125.0, -6.0, loc=(0.0, 0.0, -0.24), lids=0.0, rise=0.0, out=0.04, world=0.0, splay=0.6, along=1.0, flail=0.2, seed=7)
    crumpled = poses["crumpled"]
    wake = bell(-140.0, 8.0, loc=(0.0, 0.0, -0.22), lids=1.1, out=0.05, world=0.0, splay=0.6, along=1.0, seed=10)
    righting = bell(-50.0, 3.0, loc=(0.0, 0.0, -0.1), lids=1.0, out=0.02, world=0.4, splay=0.3, along=1.0, seed=12)
    overshoot = bell(10.0, -2.0, loc=(0.0, 0.0, 0.02), lids=1.0, drag=(0.0, -0.2, 0.0))

    # Review: flex every chain.
    cycle = (
        Key(1, idle),
        Key(12, bell(28.0, lids=0.5, drag=(0.0, 0.5, 0.0), out=0.08)),
        Key(24, bell(-28.0, lids=1.0, drag=(0.0, -0.5, 0.0), out=-0.08)),
        Key(36, bell(0.0, 24.0, lids=0.0, drag=(-0.5, 0.0, 0.0), rise=12.0)),
        Key(48, bell(0.0, -24.0, lids=1.0, drag=(0.5, 0.0, 0.0), rise=-12.0)),
        Key(60, bell(-90.0, lids=0.4, world=0.0, splay=0.6, along=1.0, flail=0.2, seed=30)),
        Key(72, idle),
    )

    KEY_POSES.update({
        "rear_top": rear_top, "strike_jolt": jolt_a, "knell_press": press, "shard_gone": gone,
        "lidfall_hold": hold, "tumbled": tumbled, "wake": wake, "glide": glide, "move_up": up_b, "move_down": down_b,
    })

    S.clips = (
        BellClip("idle", 48, loop2(48, idle, idle_b), loop=True, spin=360.0, notes="a slow, regal tilt; the censers swing on their chains, the shards orbit once, the eye scans"),
        BellClip("rest", 48, loop2(48, dormant, dormant_b), loop=True, hover=0.45, spin=360.0, notes="the countdown: lids shut, hanging still, the shards low and dormant in their slow orbit"),
        BellClip(
            "intro",
            36,
            (Key(1, dormant), Key(6, wake_tense), Key(9, crack, "out"), Key(11, catch), Key(13, crack_hold), Key(17, wide, "out"), Key(21, wide_settle), Key(36, idle)),
            hover=0.5,
            spin=270.0,
            notes="on Engage: the lids part with a hitch, catch, then open wide; the eye flares and the shards rise into their slots",
        ),
        BellClip("glide", 48, loop2(48, glide, glide_b), loop=True, hover=0.5, spin=360.0, camera_elevation=14.0, notes="drifting level, leaning a little into the heading, the censers trailing"),
        BellClip("boost", 24, (Key(1, boost), Key(7, boost_a), Key(13, boost), Key(19, boost_b), Key(25, boost)), loop=True, hover=0.0, spin=180.0, notes="crown first, the mouth trailing, the shards swept back round the bell like fins, the underside streaming behind"),
        BellClip("move_forward", 48, loop2(48, fwd_a, fwd_b), loop=True, hover=0.4, spin=360.0, snap=1.1, notes="toward the opponent: the crown tilts into the heading, the eye stays level, the censers lag behind"),
        BellClip("move_back", 48, loop2(48, back_a, back_b), loop=True, hover=0.4, spin=360.0, snap=1.1, notes="pulling away: leaning back, the eye on the enemy, the censers swinging forward"),
        BellClip("move_up", 48, loop2(48, up_a, up_b), loop=True, hover=0.4, spin=360.0, snap=1.1, notes="climbing: the chains hang long, the shards trail low"),
        BellClip("move_down", 48, loop2(48, down_a, down_b), loop=True, hover=0.4, spin=360.0, snap=1.1, notes="dropping: the censers float up behind, the shards trail high"),
        BellClip(
            "launch",
            44,
            (
                Key(1, idle), Key(3, gather, "out"), Key(8, rear), Key(11, rear_top), Key(13, rear_top),
                Key(15, strike, "in"), Key(16, jolt_a), Key(17, jolt_b),
                Key(21, swing_back), Key(27, swing_2), Key(33, swing_3), Key(39, swing_4), Key(44, idle_spun),
            ),
            hover=0.2,
            snap=1.6,
            notes="Toll: rears back on its crown, swings through, and the clapper strikes the lip; the shards flare, the bell shudders and swings on, ringing",
        ),
        BellClip(
            "dunk",
            56,
            (
                Key(1, idle), Key(4, dip, "out"), Key(10, rise), Key(16, apex, "out"), Key(19, apex_tense), Key(20, apex_tense),
                Key(22, drop, "in"), Key(24, press, "out"), Key(30, drive), Key(38, right), Key(46, settle), Key(56, idle),
            ),
            hover=0.2,
            snap=1.5,
            notes="Knell: dips, rises over the target, tips its mouth onto it and drops, swallowing it; drives it down, then rights itself",
        ),
        BellClip(
            "shard",
            20,
            (
                Key(1, idle), Key(3, aim_half), Key(5, aim, "out"), Key(6, aim),
                Key(7, fire, "in"), Key(8, gone, "linear"), Key(10, hidden, "linear"), Key(14, reform), Key(20, reformed),
            ),
            hover=0.3,
            snap=1.8,
            notes="Shard: the leading shard swings round to the front and points as the eye flares, then fires; it re-forms in its slot",
        ),
        BellClip(
            "parry",
            26,
            (
                Key(1, idle), Key(2, slam_a, "linear"), Key(3, shut, "in"), Key(4, bounce), Key(5, dull), Key(7, dull_b),
                Key(10, hold), Key(14, hold), Key(18, peek), Key(22, opening), Key(26, idle),
            ),
            hover=0.25,
            snap=1.6,
            notes="Lidfall: the iron lids slam shut, the bell drops a hand's breadth and rings dull, the shards close in; then the lids peek open",
        ),
        BellClip(
            "break",
            14,
            (Key(1, tumbled), Key(3, snap, "out"), Key(5, peal), Key(7, peal_ring), Key(10, peal_settle), Key(14, idle)),
            hover=0.2,
            snap=1.6,
            notes="Peal: from the tumble it snaps upright with a short, high peal; heavy, it stops dead",
        ),
        BellClip("helpless", 48, tuple(tumble_keys), loop=True, hover=0.0, spin=360.0, notes="launched: tumbling mouth over crown, the lids blinking, the censers and cables flung"),
        BellClip(
            "dunked",
            17,
            (Key(1, idle), Key(2, hit, "out"), Key(4, hit_peak), Key(7, spin_a), Key(11, spin_b), Key(17, crumpled)),
            hover=0.0,
            snap=1.4,
            camera_azimuth=-30.0,
            camera_elevation=18.0,
            notes="driven down toward the Well: knocked over, lids shut, everything flung, tipping over and over",
        ),
        BellClip(
            "recover",
            18,
            (Key(1, crumpled), Key(4, wake, "out"), Key(9, righting, "out"), Key(13, overshoot), Key(18, idle)),
            hover=0.3,
            camera_azimuth=-30.0,
            camera_elevation=18.0,
            notes="the eye opens and the bell rights itself into the hover",
        ),
        BellClip("chain_cycle", 72, cycle, hover=0.4, spin=540.0, camera_azimuth=-120.0, notes="review only: tips and rolls every way and tumbles, to flex the spine, cables and chains"),
    )


def bake_all_clips() -> Dict[str, bpy.types.Action]:
    """Build the clips (if not yet) and bake each as the action BL_<name>; returns them."""
    if not S.clips:
        build_clips()
    actions = {}
    for clip in S.clips:
        actions[clip.name] = bpy.data.actions.get(f"{S.prefix}_{clip.name}") or bake_clip(clip)
    S.rig.animation_data.action = None
    apply_pose({})
    return actions


def clip_pose(name: str, frame: float) -> Pose:
    """A clip's pose at a (fractional) frame from 1, as baked, springs included."""
    if not S.clips:
        build_clips()
    poses = clip_poses(next(clip for clip in S.clips if clip.name == name))
    f = min(max(float(frame), 1.0), float(len(poses)))
    index = int(math.floor(f))
    a, b = poses[index - 1], poses[min(index, len(poses) - 1)]
    return mix_pose(a, b, f - index)


def apply_clip(name: str, frame: float) -> None:
    apply_pose(clip_pose(name, frame))


# Real-time effect cues per clip, in clip frames (24 fps, first frame 1), using the cue
# types the game already draws, plus new ones for integration: `toll` (the Toll's ring, at
# fx_ring, drawn at the launch's reach), `shard` (the shot leaves fx_shard_launch), `peal`
# (the break's small ring) and `wake` (the eye opening). Unknown cue types are ignored by
# the runtime today. The Toll has no thrust cue on purpose: it is radial, so no attack lean.
FX_EVENTS: Dict[str, List[Dict[str, object]]] = {
    "idle": [],
    "rest": [],
    "intro": [{"type": "wake", "frame": 9}, {"type": "charge", "start": 13, "end": 22}, {"type": "wake", "frame": 17}],
    "glide": [{"type": "trail", "start": 1, "end": 48}],
    "boost": [{"type": "boost", "start": 1, "end": 24}],
    "move_forward": [],
    "move_back": [],
    "move_up": [],
    "move_down": [],
    "launch": [
        {"type": "charge", "start": 3, "end": 13},
        {"type": "toll", "frame": 15},
        {"type": "impact", "frame": 15},
        {"type": "exposed", "start": 18, "end": 42},
    ],
    "dunk": [
        {"type": "charge", "start": 4, "end": 20},
        {"type": "lift", "start": 8, "end": 19},
        {"type": "thrust", "start": 20, "end": 25},
        {"type": "impact", "frame": 22},
        {"type": "exposed", "start": 27, "end": 54},
    ],
    "shard": [
        {"type": "charge", "start": 1, "end": 6},
        {"type": "shard", "frame": 7},
        {"type": "exposed", "start": 9, "end": 19},
    ],
    "parry": [{"type": "shield", "start": 2, "end": 24}, {"type": "flare", "frame": 3}],
    "break": [{"type": "shatter", "frame": 4}, {"type": "peal", "frame": 5}, {"type": "exposed", "start": 6, "end": 13}],
    "helpless": [{"type": "tumble", "start": 1, "end": 48}, {"type": "exposed", "start": 1, "end": 48}],
    "dunked": [{"type": "slam", "frame": 2}, {"type": "exposed", "start": 1, "end": 17}],
    "recover": [{"type": "exposed", "start": 1, "end": 3}, {"type": "wake", "frame": 4}, {"type": "boost", "start": 4, "end": 11}, {"type": "trail", "start": 5, "end": 14}],
    "chain_cycle": [],
}
# Gameplay segments for clipMapping.ts at integration (24 fps clip frames). The hover loops
# (idle, rest, moves) are all 48 frames so the orbit turns in step whichever blends in.
SEGMENTS: Dict[str, Dict[str, object]] = {
    "idle": {"clip": "BL_idle", "frames": 48},
    "rest": {"clip": "BL_rest", "frames": 48},
    "boost": {"clip": "BL_boost", "frames": 24},
    "helpless": {"clip": "BL_helpless", "frames": 48},
    "launch": {"clip": "BL_launch", "startup": [1, 13], "active": [13, 17], "recovery": [17, 44]},
    "dunk": {"clip": "BL_dunk", "startup": [2, 20], "active": [20, 24], "recovery": [24, 56]},
    "special": {"clip": "BL_shard", "startup": [1, 6], "active": [6, 8], "recovery": [8, 20]},
    "parry": {"clip": "BL_parry", "active": [1, 10], "hold": [10, 26]},
    "break": {"clip": "BL_break", "active": [1, 14]},
    "dunked": {"clip": "BL_dunked", "range": [1, 17]},
    "recover": {"clip": "BL_recover", "range": [1, 18]},
    "move": {"forward": "BL_move_forward", "back": "BL_move_back", "up": "BL_move_up", "down": "BL_move_down", "frames": 48},
    "intro": {"clip": "BL_intro", "shut": [1, 8], "open": [8, 21], "settle": [21, 36]},
}
GROUPS_CENSERS = tuple(f"censer.{side}" for side in CENSERS)
GROUPS_CABLES = tuple(f"cable_{k}" for k in range(1, 5))
CHECK_PAIRS: Tuple[Tuple[str, str], ...] = (
    ("spine", "hull"),
    *((g, "hull") for g in GROUPS_CABLES),
    *((g, "hull") for g in GROUPS_CENSERS),
    *((s, "hull") for s in SHARDS),
    *((g, "spine") for g in GROUPS_CENSERS),
    *((g, "spine") for g in GROUPS_CABLES),
    *((a, b) for i, a in enumerate(GROUPS_CENSERS) for b in GROUPS_CENSERS[i + 1:]),
    *((a, b) for a in GROUPS_CENSERS for b in GROUPS_CABLES),
    *((s, g) for s in SHARDS for g in GROUPS_CENSERS),
    *(("shard_1", s) for s in SHARDS[1:]),
)


# --------------------------------------------------------------------------------------
# Clipping check
# --------------------------------------------------------------------------------------

# Chains are seated in the bell (the spine's mount under the roof, the cables' roots in the
# hollow, the chain brackets), so their first centimetres always touch it.
ROOT_ZONE = 0.10 * BELL_SCALE
HERO_FRAMES: Dict[str, Tuple[int, ...]] = {
    "idle": (1, 13, 25, 37),
    "rest": (1, 25),
    "intro": (1, 13, 21, 36),
    "boost": (1, 13),
    "launch": (8, 13, 15, 17, 24),
    "dunk": (16, 20, 22, 30),
    "shard": (5, 7),
    "parry": (4, 10),
    "break": (5, 10),
    "recover": (9, 18),
}


def chain_roots() -> Dict[str, List[Vector]]:
    world = S.rig.matrix_world
    bones = S.rig.pose.bones
    roots = {"spine": [world @ bones["spine_1"].head]}
    for k in range(1, 5):
        roots[f"cable_{k}"] = [world @ bones[f"cable_{k}_1"].head]
    for side in CENSERS:
        roots[f"censer.{side}"] = [world @ bones[f"chain_{side}_1"].head]
    return roots


def region_data() -> Dict[str, Tuple[BVHTree, List[Vector]]]:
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

    def near_root(group: str, point: Vector) -> bool:
        return any((point - root).length < ROOT_ZONE for root in roots.get(group, ()))

    counts = {}
    for a, b in CHECK_PAIRS:
        (tree_a, cent_a), (tree_b, cent_b) = regions[a], regions[b]
        hits = 0
        for i, j in tree_a.overlap(tree_b):
            if near_root(a, cent_a[i]) or near_root(b, cent_b[j]):
                continue
            hits += 1
        counts[f"{a} x {b}"] = hits
    return counts


def check_clipping(names: Sequence[str]) -> Dict[str, object]:
    """Report frames where parts interpenetrate above the bind pose. Every frame is
    sampled; hero frames are listed and must be clean."""
    apply_pose({})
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
    for name, pose in KEY_POSES.items():
        apply_pose(pose)
        report[f"pose:{name}"] = {pair: count - baseline[pair] for pair, count in overlaps().items() if count > baseline[pair]}
    apply_pose({})
    report["heroFrames"] = {clip: list(frames) for clip, frames in HERO_FRAMES.items()}
    report["heroFrameHits"] = hero_hits
    report["rootZoneMetres"] = ROOT_ZONE
    report["baseline"] = baseline
    S.clipping_path.parent.mkdir(parents=True, exist_ok=True)
    S.clipping_path.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    total = 0
    for name, value in report.items():
        if name not in ("baseline", "heroFrames", "rootZoneMetres"):
            brief = {pair: (v["frames"], v["framesHit"], v["maxTriangles"]) if isinstance(v, dict) and "frames" in v else v for pair, v in value.items()} if isinstance(value, dict) else value
            if isinstance(value, dict) and value:
                total += 1
            print(f"CLIPPING {name}: {json.dumps(brief)}")
    print(f"CLIPPING summary: {total} entries with hits")
    return report


# --------------------------------------------------------------------------------------
# Thrust angles, measured as the runtime measures them (see void_seer_model_v1.py)
# --------------------------------------------------------------------------------------

GAME_TURN = math.radians(62.0)


def runtime_angle(tip: Vector, butt: Vector) -> float:
    d = tip - butt
    gx, gy, gz = d.x, d.z, -d.y
    sx = gx * math.cos(GAME_TURN) + gz * math.sin(GAME_TURN)
    return math.degrees(math.atan2(gy, sx))


def thrust_angles() -> Dict[str, float]:
    out: Dict[str, float] = {}
    tip = bpy.data.objects["fx_lance_tip"]
    butt = bpy.data.objects["fx_lance_butt"]
    for clip in S.clips:
        cues = FX_EVENTS.get(clip.name, [])
        impact = next((c["frame"] for c in cues if c["type"] == "impact"), None)
        if impact is None or not any(c["type"] == "thrust" for c in cues):
            continue
        apply_pose(clip_poses(clip)[impact - 1])
        bpy.context.view_layer.update()
        out[clip.name] = round(runtime_angle(tip.matrix_world.translation, butt.matrix_world.translation), 1)
    apply_pose({})
    return out


# --------------------------------------------------------------------------------------
# Review renders
# --------------------------------------------------------------------------------------

GAME_VIEW = -62.0
HERO_TARGET: Vec3 = (0.0, -0.02, 0.9)
VIEWS: Tuple[Tuple[str, float, float], ...] = (("game", GAME_VIEW, 8.0), ("front", 0.0, 6.0), ("three_quarter", -38.0, 14.0), ("side", -90.0, 4.0), ("back", 150.0, 10.0), ("top", -70.0, 58.0))
CLIP_FRAMING: Dict[str, Tuple[Vec3, float]] = {
    "boost": ((0.0, 0.25, 0.95), 3.8),
    "launch": ((0.0, -0.2, 0.95), 4.0),
    "dunk": ((0.0, -0.15, 0.95), 4.2),
    "helpless": ((0.0, 0.0, 0.95), 4.0),
    "break": ((0.0, 0.0, 0.95), 3.9),
    "dunked": ((0.0, 0.0, 0.85), 4.2),
    "recover": ((0.0, 0.0, 0.85), 4.2),
    "chain_cycle": ((0.0, 0.0, 0.95), 4.0),
}
DEFAULT_FRAMING: Tuple[Vec3, float] = ((0.0, -0.05, 0.92), 3.6)
CLIP_MAIN_SIZE = 1080
CLIP_ALT_SIZE = 540
# The bind pose with the eye open and the shards in their slots, for turnarounds.
def open_bind() -> Pose:
    pose: Pose = {"lid.U": (LID_OPEN_UP, 0.0, 0.0), "lid.D": (-LID_OPEN_DOWN, 0.0, 0.0)}
    for k in SLOTS:
        pose[f"shard_{k}"] = shard_channels(k)
    return pose


def render_stills(camera: bpy.types.Object) -> None:
    apply_pose(open_bind())
    for name, azimuth, elevation in (("front", 0.0, 6.0), ("three_quarter", -40.0, 10.0), ("side", -90.0, 4.0), ("back", 180.0, 6.0)):
        place_camera(camera, Shot(name, azimuth, elevation, (0.0, 0.0, 0.9), 3.2, size=(700, 900)))
        render_to(STILLS_DIR / f"rest_{name}.png")
    # Matching the cinematic turnaround's five views (opening_bell_model.py --turnaround).
    for name, azimuth, elevation in (("front", 0.0, 0.0), ("three_quarter", -40.0, 0.0), ("side", -90.0, 0.0), ("back", 180.0, 0.0), ("below", 20.0, -62.0)):
        place_camera(camera, Shot(name, azimuth, elevation, (0.0, 0.0, 0.9), 3.2, size=(640, 900)))
        render_to(STILLS_DIR / f"cine_{name}.png")
    apply_pose(IDLE)
    for name, azimuth, elevation in VIEWS:
        place_camera(camera, Shot(name, azimuth, elevation, HERO_TARGET, 3.2, size=(900, 900)))
        render_to(STILLS_DIR / f"idle_{name}.png")
    apply_pose(open_bind())
    bpy.context.view_layer.update()
    eye = tuple(EYE_C + Vector((0.0, -0.1, 0.03)))
    for name, shot, pose in (
        ("eye_open", Shot("eye_open", -24.0, 6.0, eye, None, 85.0, (800, 800), 2.2), open_bind()),
        ("eye_shut", Shot("eye_shut", -24.0, 6.0, eye, None, 85.0, (800, 800), 2.2), with_lids(open_bind(), 0.0)),
        ("crest", Shot("crest", -10.0, 4.0, (0.0, -0.3, 1.3), None, 85.0, (800, 800), 2.4), open_bind()),
        ("crown", Shot("crown", -40.0, 16.0, (0.0, 0.0, 1.85), 1.1, size=(800, 800)), open_bind()),
        ("underside", Shot("underside", -40.0, -40.0, (0.0, 0.0, 0.0), 2.0, size=(800, 800)), IDLE),
        ("censer", Shot("censer", -70.0, 2.0, tuple(bone_point("censer.R", 0.5)), 0.6, size=(700, 700)), open_bind()),
        ("shard", Shot("shard", -110.0, 8.0, tuple(Vector((0.0, 0.0, HALO_Z)) + shard_direction(1) * 0.8), 0.7, size=(700, 700)), open_bind()),
        ("back_crest", Shot("back_crest", 165.0, 6.0, (0.0, 0.3, 1.3), None, 85.0, (800, 800), 2.4), open_bind()),
    ):
        apply_pose(pose)
        place_camera(camera, shot)
        render_to(STILLS_DIR / f"detail_{name}.png")
    apply_pose(IDLE)
    # The far game camera: about the size it shows in a match (60 px a metre).
    place_camera(camera, Shot("far", GAME_VIEW, 8.0, (0.0, 0.0, 0.9), 3.6, size=(216, 216)))
    render_to(STILLS_DIR / "far_game.png")
    apply_pose({})


def render_poses(camera: bpy.types.Object, names: Sequence[str] = ()) -> None:
    for name, pose in KEY_POSES.items():
        if names and name not in names:
            continue
        apply_pose(pose)
        for label, azimuth, elevation in (("game", GAME_VIEW, 8.0), ("front", -20.0, 8.0)):
            place_camera(camera, Shot(label, azimuth, elevation, (0.0, -0.05, 0.9), 3.8, size=(480, 480)))
            render_to(POSES_DIR / f"{name}_{label}.png")
    apply_pose({})


def render_clips(camera: bpy.types.Object, names: Sequence[str]) -> None:
    """Every frame of each clip: the clip's own camera at 1080 square, and a second view,
    swung round toward the front, at 540."""
    scene = bpy.context.scene
    for clip in S.clips:
        if names and clip.name not in names:
            continue
        S.rig.animation_data.action = bpy.data.actions[f"{S.prefix}_{clip.name}"]
        scene.frame_start, scene.frame_end = 1, clip.frames
        target, scale = CLIP_FRAMING.get(clip.name, DEFAULT_FRAMING)
        alt_azimuth = -10.0 if clip.camera_azimuth > -90.0 else GAME_VIEW
        for label, azimuth, elevation, size in (("main", clip.camera_azimuth, clip.camera_elevation, CLIP_MAIN_SIZE), ("alt", alt_azimuth, 10.0, CLIP_ALT_SIZE)):
            place_camera(camera, Shot(clip.name, azimuth, elevation, target, scale, size=(size, size)))
            out_dir = CLIPS_DIR / clip.name / label
            out_dir.mkdir(parents=True, exist_ok=True)
            for old in out_dir.glob("*.png"):
                old.unlink()
            scene.render.filepath = str(out_dir / "####")
            bpy.ops.render.render(animation=True)
    S.rig.animation_data.action = None
    apply_pose({})


# --------------------------------------------------------------------------------------
# Lineup with the other fighters: size, silhouette, thrust angles and the gold check
# --------------------------------------------------------------------------------------

GAME_PX_PER_METRE = 60
LINEUP_SPACING = 2.6
# Collision radii in model metres (world units over the model scale 3.72): the Bell's 2.6,
# everyone else's 2.25.
MODEL_SCALE = 3.72
RADIUS_BELL = 2.6 / MODEL_SCALE
RADIUS_OTHERS = 2.25 / MODEL_SCALE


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


def extent(points: Sequence[Vector], origin: Vector) -> Dict[str, object]:
    lo = Vector((min(p.x for p in points), min(p.y for p in points), min(p.z for p in points)))
    hi = Vector((max(p.x for p in points), max(p.y for p in points), max(p.z for p in points)))
    size = hi - lo
    az = math.radians(GAME_VIEW)
    right = Vector((math.cos(az), math.sin(az), 0.0))
    pivot = origin + Vector((0.0, 0.0, 1.0))
    reach = max(math.hypot((p - pivot).dot(right), p.z - pivot.z) for p in points)
    return {
        "width": round(size.x, 3), "length": round(size.y, 3), "height": round(size.z, 3),
        "bottom": round(lo.z, 3), "top": round(hi.z, 3), "boxVolume": round(size.x * size.y * size.z, 3),
        "gameViewReachFromPivot": round(reach, 3),
    }


def toon_from_principled(material: bpy.types.Material) -> bpy.types.Material:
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
    if node.inputs["Alpha"].default_value < 0.99:
        spec["alpha"] = node.inputs["Alpha"].default_value
    return common.build_toon_material(f"lineup_{material.name}", spec)


def set_action(armature: bpy.types.Object, action: Optional[bpy.types.Action], frame: int) -> None:
    armature.animation_data_create()
    armature.animation_data.action = action
    if hasattr(armature.animation_data, "action_slot") and action is not None and len(action.slots):
        armature.animation_data.action_slot = action.slots[0]
    bpy.context.scene.frame_set(frame)


def collision_ring(name: str, radius: float, azimuth: float) -> bpy.types.Object:
    """A thin ring in the game's view plane round the aim pivot, the collision circle."""
    view_right = Vector((math.cos(math.radians(azimuth)), math.sin(math.radians(azimuth)), 0.0))
    up = Vector((0.0, 0.0, 1.0))
    pts = [Vector((0.0, 0.0, 1.0)) + (view_right * math.cos(t) + up * math.sin(t)) * radius for t in (2 * math.pi * k / 64 for k in range(65))]
    mesh_obj = sweep(name, pts, [(0.006, 0.006)] * len(pts), "steel", "root", segments=4, subsurf=0)
    S.parts.remove(mesh_obj)
    mesh_obj.modifiers.clear()
    mesh_obj.parent = None
    mesh_obj.vertex_groups.clear()
    return mesh_obj


def render_lineup(camera: bpy.types.Object) -> Dict[str, object]:
    """Import the other fighters' GLBs (read-only), pose each at the first frame of its
    idle beside the Bell's, render them in a row from the game camera at match size and
    enlarged; record extents, thrust angles, and render the gold check (the Bell beside
    Vanguard)."""
    report: Dict[str, object] = {"sizes": {}, "thrustAnglesDegrees": {}}
    order = [name for name, _, _ in OTHER_FIGHTERS] + ["Bell"]
    report["thrustAnglesDegrees"]["Bell"] = thrust_angles()
    apply_pose(IDLE)
    report["sizes"]["Bell"] = extent(evaluated_points(S.parts), Vector())
    report["sizes"]["Bell"]["collisionRadiusMetres"] = round(RADIUS_BELL, 3)
    imported_all: List[bpy.types.Object] = []
    placed: Dict[str, bpy.types.Object] = {"Bell": S.rig}
    for name, stem, prefix in OTHER_FIGHTERS:
        glb = GLB_PATH.with_name(f"{stem}.glb")
        cues = json.loads(GLB_PATH.with_name(f"{stem}.fx.json").read_text(encoding="utf-8"))["clips"]
        before = set(bpy.data.objects)
        bpy.ops.import_scene.gltf(filepath=str(glb))
        imported = [obj for obj in bpy.data.objects if obj not in before]
        imported_all += imported
        armature = next(obj for obj in imported if obj.type == "ARMATURE")
        tip = next(obj for obj in imported if obj.name.startswith("fx_lance_tip"))
        butt = next(obj for obj in imported if obj.name.startswith("fx_lance_butt"))
        angles = {}
        for clip, clip_cues in cues.items():
            impact = next((c["frame"] for c in clip_cues if c["type"] == "impact"), None)
            action = bpy.data.actions.get(clip)
            if impact is None or action is None or not any(c["type"] == "thrust" for c in clip_cues):
                continue
            set_action(armature, action, impact)
            bpy.context.view_layer.update()
            angles[clip.split("_", 1)[1]] = round(runtime_angle(tip.matrix_world.translation, butt.matrix_world.translation), 1)
        report["thrustAnglesDegrees"][name] = angles
        set_action(armature, bpy.data.actions.get(f"{prefix}_idle"), 1)
        placed[name] = armature
        meshes = [obj for obj in imported if obj.type == "MESH" and any(m.type == "ARMATURE" for m in obj.modifiers)]
        for obj in imported:
            if obj.type == "MESH" and obj not in meshes:
                obj.hide_render = True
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
        armature.location = (0.0, 0.0, 0.0)
        report["sizes"][name] = extent(evaluated_points(meshes), Vector())
        report["sizes"][name]["collisionRadiusMetres"] = round(RADIUS_OTHERS, 3)
    meshes_of = {name: [obj for obj in imported_all if obj.type == "MESH" and obj.parent == arm] for name, arm in placed.items() if name != "Bell"}
    span = LINEUP_SPACING * len(order)
    height = 3.2
    rings = []
    for label, azimuth, elevation, scale in (("game", GAME_VIEW, 8.0, 1), ("game_x4", GAME_VIEW, 8.0, 4), ("front", 0.0, 6.0, 4)):
        view_right = Vector((math.cos(math.radians(azimuth)), math.sin(math.radians(azimuth)), 0.0))
        for i, name in enumerate(order):
            placed[name].location = view_right * (LINEUP_SPACING * (i - (len(order) - 1) / 2))
        px = GAME_PX_PER_METRE * scale
        place_camera(camera, Shot(label, azimuth, elevation, (0.0, 0.0, 0.95), span, size=(round(span * px), round(height * px))))
        render_to(STILLS_DIR / f"lineup_{label}.png")
        if label == "game_x4":
            # The same with each fighter's collision circle drawn in the view plane.
            for i, name in enumerate(order):
                ring = collision_ring(f"ring_{i}", RADIUS_BELL if name == "Bell" else RADIUS_OTHERS, azimuth)
                ring.location = placed[name].location
                rings.append(ring)
            render_to(STILLS_DIR / "lineup_game_x4_circles.png")
            for ring in rings:
                bpy.data.objects.remove(ring, do_unlink=True)
            rings = []
    # The gold check: the Bell beside Vanguard, nothing else, at game size and enlarged.
    view_right = Vector((math.cos(math.radians(GAME_VIEW)), math.sin(math.radians(GAME_VIEW)), 0.0))
    hidden = []
    for name, arm in placed.items():
        if name in ("Bell", "Vanguard"):
            continue
        for obj in meshes_of.get(name, []):
            if not obj.hide_render:
                obj.hide_render = True
                hidden.append(obj)
    placed["Vanguard"].location = view_right * -1.2
    placed["Bell"].location = view_right * 1.2
    for label, scale in (("game", 1), ("x4", 4)):
        px = GAME_PX_PER_METRE * scale
        place_camera(camera, Shot(label, GAME_VIEW, 8.0, (0.0, 0.0, 0.95), 5.0, size=(round(5.0 * px), round(height * px))))
        render_to(STILLS_DIR / f"gold_pair_{label}.png")
    for obj in hidden:
        obj.hide_render = False
    report["order"] = order
    report["pxPerMetreAtGameSize"] = GAME_PX_PER_METRE
    for obj in imported_all:
        bpy.data.objects.remove(obj, do_unlink=True)
    for action in [a for a in bpy.data.actions if not a.name.startswith(f"{S.prefix}_")]:
        bpy.data.actions.remove(action)
    S.rig.location = (0.0, 0.0, 0.0)
    bpy.context.scene.frame_set(1)
    apply_pose({})
    SIZES_PATH.parent.mkdir(parents=True, exist_ok=True)
    SIZES_PATH.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    (STILLS_DIR / "lineup.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print("LINEUP", json.dumps(report))
    return report


# --------------------------------------------------------------------------------------
# Showcase encoding (frames composed by bell_model_v1_review.py)
# --------------------------------------------------------------------------------------


def encode(frames_dir: Path, video_dir: Path) -> None:
    """Encode the composed 1920x1080 showcase frames into a review MP4 (1080p) and a share
    copy (720p) with Blender's sequencer; there is no audio."""
    files = sorted(frames_dir.glob("*.png"))
    if not files:
        raise SystemExit(f"no frames in {frames_dir}")
    video_dir.mkdir(parents=True, exist_ok=True)
    # The sequencer's frame cache grew past hb_blender's 6 GB cap over both passes (OOM in the
    # 720p pass), so keep it small; GW_ENCODE_ONLY=review|share runs a single pass.
    bpy.context.preferences.system.memory_cache_limit = 512
    only = os.environ.get("GW_ENCODE_ONLY", "")
    for share in [s for s in (False, True) if not only or (only == "share") == s]:
        sc = bpy.data.scenes.new("encode_share" if share else "encode_review")
        sc.render.fps = 24
        sc.frame_start, sc.frame_end = 1, len(files)
        sc.render.resolution_x, sc.render.resolution_y = (1280, 720) if share else (1920, 1080)
        sc.render.resolution_percentage = 100
        sc.view_settings.view_transform = "Standard"
        se = sc.sequence_editor_create()
        try:
            strip = se.strips.new_image("frames", str(files[0]), 1, 1, fit_method="FIT")
        except TypeError:
            strip = se.strips.new_image("frames", str(files[0]), 1, 1)
        for f in files[1:]:
            strip.elements.append(f.name)
        r = sc.render
        try:
            r.image_settings.media_type = "VIDEO"
        except (AttributeError, TypeError):
            pass
        r.image_settings.file_format = "FFMPEG"
        ff = r.ffmpeg
        ff.format, ff.codec = "MPEG4", "H264"
        ff.constant_rate_factor = "CUSTOM"
        ff.custom_constant_rate_factor = 28 if share else 16
        ff.ffmpeg_preset = "GOOD" if share else "BEST"
        ff.gopsize = 24
        ff.audio_codec = "NONE"
        r.use_sequencer, r.use_compositing = True, False
        target = video_dir / ("bell_v1_showcase_share_720p.mp4" if share else "bell_v1_showcase_review_1080p.mp4")
        r.filepath = str(target)
        bpy.ops.render.render(animation=True, scene=sc.name)
        for candidate in sorted(video_dir.glob(target.stem + "*")):
            if candidate != target and candidate.suffix == ".mp4":
                candidate.rename(target)
        print(f"ENCODED {target} {target.stat().st_size} bytes")


S.springs = SPRINGS
S.hover_motion = hover_motion
S.key_poses = KEY_POSES
S.check_pairs = CHECK_PAIRS
S.fx_events = FX_EVENTS


def group_triangles() -> Dict[str, int]:
    bpy.context.view_layer.update()
    depsgraph = bpy.context.evaluated_depsgraph_get()
    counts: Dict[str, int] = {}
    for obj in S.parts:
        mesh = obj.evaluated_get(depsgraph).to_mesh()
        mesh.calc_loop_triangles()
        key = obj.data.materials[0].name.removeprefix(f"{S.prefix}_")
        counts[key] = counts.get(key, 0) + len(mesh.loop_triangles)
        obj.evaluated_get(depsgraph).to_mesh_clear()
    return counts


def write_runtime_notes() -> None:
    """Add what integration needs to the metrics: segments, thrust angles, anchors."""
    metrics = json.loads(METRICS_PATH.read_text(encoding="utf-8"))
    metrics["clipPrefix"] = S.prefix
    metrics["segments"] = SEGMENTS
    metrics["thrustAnglesDegrees"] = thrust_angles()
    metrics["fxAnchors"] = {name: bone for name, bone, _ in FX_ANCHORS}
    metrics["trianglesByMaterial"] = group_triangles()
    metrics["boneNames"] = [bone.name for bone in S.rig.data.bones]
    metrics["collisionRadius"] = {"worldUnits": 2.6, "modelMetres": round(RADIUS_BELL, 3)}
    metrics["proposedDefaultPalette"] = RUNTIME_PALETTE
    metrics["eyePivotMetres"] = EYE_Z
    metrics["modelScale"] = BELL_SCALE
    metrics["bodyMetres"] = {"mouth": round(scaled_z(Z0), 3), "crownPlate": round(scaled_z(PIVOT_Z), 3), "mouthWidth": round(2 * BELL_SCALE * skin_r(Z0 + 0.01), 3), "tallSpireTop": round(scaled_z(PIVOT_Z - 0.004 + SPIRE_TALL), 3)}
    METRICS_PATH.write_text(json.dumps(metrics, indent=2) + "\n", encoding="utf-8")
    print("RUNTIME", json.dumps({"thrustAnglesDegrees": metrics["thrustAnglesDegrees"], "trianglesByMaterial": metrics["trianglesByMaterial"]}))


def main() -> None:
    if tuple(bpy.app.version) != EXPECTED_BLENDER_VERSION:
        print(f"WARNING: expected Blender {EXPECTED_BLENDER_VERSION}, running {bpy.app.version_string}")
    take_own_args()
    options = parse_args(sys.argv)
    if OWN["encode"]:
        encode(OWN["frames_dir"] or OUT_DIR / "showcase_frames", OWN["video_dir"] or OUT_DIR)
        return
    if (OWN["lineup"] or OWN["check_only"]) and not OWN["shared_explicit"]:
        options.update({"stills": False, "poses": False, "clips": None, "check": False})
    camera = build_scene(options["style"], game_detail=options["export"])
    build_clips()
    for clip in S.clips:
        bake_clip(clip)
    if S.rig.animation_data:
        S.rig.animation_data.action = None
    apply_pose({})
    write_metrics()
    write_runtime_notes()
    if options["check"] or OWN["check_only"]:
        check_clipping(OWN["check_only"] or options["clips"] or [])
    if options["stills"]:
        render_stills(camera)
    if OWN["lineup"] or (options["stills"] and not OWN["shared_explicit"]):
        render_lineup(camera)
    if options["poses"]:
        render_poses(camera, options["pose_names"])
    if options["clips"] is not None:
        render_clips(camera, options["clips"])
    if options["export"]:
        export_glb()
    if options["save"]:
        bpy.ops.wm.save_as_mainfile(filepath=str(SOURCE_BLEND_PATH), compress=True)


def export_glb() -> None:
    """The shared export, with the bind pose (lids shut, the shards in place) restored."""
    common.export_glb()


if __name__ == "__main__":
    main()
