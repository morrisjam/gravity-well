"""Model, rig and animate the Duelist, the Hollow, from one scripted Blender source.

Run with Blender 5.2.0 from the repository root:
  blender --background --factory-startup --python art/source/blender/duelist_model_v1.py
  blender ... --python art/source/blender/duelist_model_v1.py -- --stills --no-save
  blender ... --python art/source/blender/duelist_model_v1.py -- --poses cloak,flare --no-save
  blender ... --python art/source/blender/duelist_model_v1.py -- --check --export-glb --no-save

Design: art/reference/duelist/README.md (proposal v2, the Hollow), built with its
recommended answers: claws only, two matching ragged membrane wings, mostly organic with
relic iron and one relic pauldron on the right shoulder, a hinged jaw that gapes on the
pounce, no house crest, a Pressure Dash that reads as pure movement, and a glide with one
slow heavy wingbeat (workshop only).

Construction: a thin, weighted sinew bodysuit carries rigid bone, iron and claw parts,
each skinned to one bone. Rib and spine bones, rust sinew bands with ember cracks between
them and a burning chest core give the body its read. Each wing is a bat arm (arm,
forearm, three fingers) with membranes built as thin closed solids, skinned across the
fingers so they stretch and fold, with a torn hem and holes cut in the geometry.
Shared machinery lives in gw_rig_common.py. Nothing in this file is loaded by the game.
"""

from __future__ import annotations

import math
import random
import sys
from pathlib import Path
from typing import Callable, Dict, List, Optional, Sequence, Tuple

import bmesh
import bpy
from mathutils import Euler, Matrix, Vector

sys.path.insert(0, str(Path(__file__).resolve().parent))
from gw_rig_common import (  # noqa: E402  (the shared module sits beside this script)
    BACK, FRONT, UP, BoneSpec, Clip, Key, Pose, S, Sec, Shot, Vec2, Vec3, Weights,
    add_pose, apply_outlines, apply_pose, bake_clip, bezier, bone_loft, build_materials,
    chain_loft, check_clipping, clear_scene, evaluate, export_glb, finish_part,
    front_projector, merged, mirror_outline, mirrored, mix_pose, oval, parse_args,
    place_camera, render_clips, render_to, sculpt_sphere, setup_scene, shell_patch,
    side_projector, sweep, write_metrics,
)


ASSET_ID = "duelist_model_v1"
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
GLB_PATH = REPO_ROOT / "apps" / "game-web" / "src" / "view" / "fighter3d" / "generated" / "duelist-v1.glb"
FX_EVENTS_PATH = GLB_PATH.with_name("duelist-v1.fx.json")


# --------------------------------------------------------------------------------------
# Materials (review colours; the game recolours every role per palette)
# --------------------------------------------------------------------------------------

# Roles follow Vanguard's ten so the game's cel shader and palettes carry over:
# armor = bone, armor_dark = rust sinew bands, undersuit = dark sinew and the membranes,
# steel = claws, steel_dark = blackened relic iron, trim = crest paint, glow = ember
# cracks, eye = socket pinpoints, energy / energy_halo = the burning core.
PALETTE = {
    "armor": {"base": "#cbb894", "metallic": 0.05, "roughness": 0.6},
    "armor_dark": {"base": "#7a3418", "metallic": 0.05, "roughness": 0.55},
    "undersuit": {"base": "#2e110d", "metallic": 0.0, "roughness": 0.7},
    "glow": {"base": "#ff4a1c", "emission": "#ff4a1c", "strength": 4.0},
    "eye": {"base": "#ff6b2e", "emission": "#ff6b2e", "strength": 2.0, "roughness": 0.05},
    "trim": {"base": "#8a7a62", "metallic": 0.2, "roughness": 0.5},
    "steel": {"base": "#d9cfb8", "metallic": 0.6, "roughness": 0.3},
    "steel_dark": {"base": "#2a2624", "metallic": 0.7, "roughness": 0.5},
    "energy": {"base": "#ff6b2e", "emission": "#ff4a1c", "strength": 3.2},
    "energy_halo": {"base": "#c41e0a", "emission": "#c41e0a", "strength": 2.0, "alpha": 0.35},
}


# --------------------------------------------------------------------------------------
# Skeleton
# --------------------------------------------------------------------------------------

# Rest pose stands at the origin facing -Y, character left +X, 1.9 m tall (the game's
# scale and 1.0 m aim pivot assume it). It is upright for modelling; every clip hunches.
JOINTS_LEFT: Dict[str, Vec3] = {
    "clavicle": (0.035, 0.03, 1.47),
    "shoulder": (0.195, 0.045, 1.475),
    "elbow": (0.31, 0.07, 1.115),
    "wrist": (0.40, 0.03, 0.79),
    "hand_tip": (0.425, 0.0, 0.69),
    "hip": (0.095, 0.0, 0.93),
    "knee": (0.105, -0.04, 0.51),
    "ankle": (0.105, 0.03, 0.11),
    "toe": (0.105, -0.10, 0.035),
}
TORSO_JOINTS: Tuple[Vec3, ...] = ((0.0, 0.0, 0.84), (0.0, 0.0, 0.96), (0.0, 0.01, 1.12), (0.0, 0.0, 1.30), (0.0, 0.03, 1.53), (0.0, -0.01, 1.63))
HEAD: Tuple[Vec3, Vec3] = ((0.0, -0.01, 1.63), (0.0, -0.02, 1.86))
SKULL_CENTER: Vec3 = (0.0, -0.035, 1.745)
JAW: Tuple[Vec3, Vec3] = ((0.0, -0.025, 1.685), (0.0, -0.14, 1.625))

# Four claws per hand, knuckles spread front to back across the hanging hand; they reach
# the knees, which fits the Duelist's longer dunk reach.
CLAW_SPREAD: Tuple[float, ...] = (-0.03, -0.01, 0.01, 0.03)
CLAW_LENGTHS: Tuple[float, ...] = (0.17, 0.185, 0.175, 0.15)

# Bat wings on the shoulder blades, spread for modelling: root, shoulder, elbow, wrist,
# then three fingers from the wrist. The membrane's inner edge runs down the back and
# flank to the knee.
# The roots sit in from the shoulders and behind them, clear of the relic pauldron.
WING_JOINTS: Dict[str, Vec3] = {
    "root": (0.04, 0.14, 1.42),
    "shoulder": (0.12, 0.19, 1.50),
    "elbow": (0.33, 0.275, 1.67),
    "wrist": (0.67, 0.355, 1.52),
}
FINGER_TIPS: Tuple[Vec3, ...] = ((0.99, 0.415, 1.10), (0.81, 0.435, 0.82), (0.51, 0.395, 0.70))
# Down the back, then along the outside back of the thigh, off its surface.
WING_BODY_EDGE: Tuple[Vec3, ...] = ((0.12, 0.19, 1.50), (0.13, 0.17, 1.25), (0.15, 0.13, 0.98), (0.17, 0.10, 0.62))


def claw_points(index: int, sign: int) -> Tuple[Vector, Vector]:
    wrist = Vector(mirrored(JOINTS_LEFT["wrist"], sign))
    tip = Vector(mirrored(JOINTS_LEFT["hand_tip"], sign))
    down = (tip - wrist).normalized()
    knuckle = tip + Vector((0.0, CLAW_SPREAD[index], 0.0)) - down * 0.01
    end = knuckle + down * CLAW_LENGTHS[index] + Vector((0.0, -0.035, 0.0))
    return knuckle, end


def bone_specs() -> List[BoneSpec]:
    specs = [
        BoneSpec("root", (0.0, 0.0, 0.0), (0.0, 0.0, 0.3), None, FRONT),
        BoneSpec("hips", TORSO_JOINTS[1], TORSO_JOINTS[2], "root", FRONT),
        BoneSpec("spine", TORSO_JOINTS[2], TORSO_JOINTS[3], "hips", FRONT),
        BoneSpec("chest", TORSO_JOINTS[3], TORSO_JOINTS[4], "spine", FRONT),
        BoneSpec("neck", TORSO_JOINTS[4], HEAD[0], "chest", FRONT),
        BoneSpec("head", HEAD[0], HEAD[1], "neck", FRONT),
        BoneSpec("jaw", JAW[0], JAW[1], "head", UP),
    ]
    for side, sign in (("L", 1), ("R", -1)):
        j = {key: mirrored(value, sign) for key, value in JOINTS_LEFT.items()}
        specs += [
            BoneSpec(f"shoulder.{side}", j["clavicle"], j["shoulder"], "chest", FRONT),
            BoneSpec(f"upper_arm.{side}", j["shoulder"], j["elbow"], f"shoulder.{side}", FRONT),
            BoneSpec(f"forearm.{side}", j["elbow"], j["wrist"], f"upper_arm.{side}", FRONT),
            BoneSpec(f"hand.{side}", j["wrist"], j["hand_tip"], f"forearm.{side}", FRONT),
            BoneSpec(f"thigh.{side}", j["hip"], j["knee"], "hips", FRONT),
            BoneSpec(f"shin.{side}", j["knee"], j["ankle"], f"thigh.{side}", FRONT),
            BoneSpec(f"foot.{side}", j["ankle"], j["toe"], f"shin.{side}", UP),
        ]
        for index in range(4):
            knuckle, end = claw_points(index, sign)
            specs.append(BoneSpec(f"claw_{index + 1}.{side}", tuple(knuckle), tuple(end), f"hand.{side}", FRONT))
        w = {key: mirrored(value, sign) for key, value in WING_JOINTS.items()}
        specs += [
            BoneSpec(f"wing_root.{side}", w["root"], w["shoulder"], "chest", FRONT),
            BoneSpec(f"wing_arm.{side}", w["shoulder"], w["elbow"], f"wing_root.{side}", FRONT),
            BoneSpec(f"wing_fore.{side}", w["elbow"], w["wrist"], f"wing_arm.{side}", FRONT),
        ]
        for index, tip in enumerate(FINGER_TIPS):
            specs.append(BoneSpec(f"wing_finger_{index + 1}.{side}", w["wrist"], mirrored(tip, sign), f"wing_fore.{side}", FRONT))
    return specs


CONTROL_BONES = ("root",)
BONES: Dict[str, BoneSpec] = {spec.name: spec for spec in bone_specs()}


def build_rig() -> bpy.types.Object:
    data = bpy.data.armatures.new("DuelistRig")
    data.display_type = "STICK"
    rig = bpy.data.objects.new("DuelistRig", data)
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
        # Twist about the bone first, then abduct (Z), then swing (X), like a ball joint.
        pose_bone.rotation_mode = "YZX"
    S.rig = rig
    return rig


def group_for_bone(bone: str) -> str:
    """Body region used by the clipping check."""
    if bone.startswith("wing"):
        return f"wing.{bone[-1]}"
    if bone.startswith("claw"):
        return f"claw.{bone[-1]}"
    if bone in ("head", "jaw"):
        return "head"
    if bone in ("hips", "spine", "chest", "neck"):
        return "torso"
    if bone.split(".")[0] in ("shoulder", "upper_arm", "forearm", "hand"):
        return f"arm.{bone[-1]}"
    return f"leg.{bone[-1]}"


# --------------------------------------------------------------------------------------
# Body
# --------------------------------------------------------------------------------------

# (z, half-width, half-depth, front offset): a narrow pelvis, a wasp waist and a deep,
# keeled ribcage.
TORSO_SECTIONS: Tuple[Tuple[float, float, float, float], ...] = (
    (0.86, 0.050, 0.050, 0.0),
    (0.90, 0.098, 0.078, 0.004),
    (0.96, 0.112, 0.084, 0.004),
    (1.04, 0.098, 0.078, 0.0),
    (1.12, 0.084, 0.074, 0.0),
    (1.20, 0.098, 0.094, 0.010),
    (1.28, 0.128, 0.118, 0.018),
    (1.36, 0.148, 0.132, 0.024),
    (1.44, 0.156, 0.128, 0.020),
    (1.50, 0.140, 0.110, 0.010),
    (1.54, 0.090, 0.076, 0.0),
    (1.58, 0.054, 0.050, 0.0),
    (1.64, 0.048, 0.046, 0.0),
)


def torso_at(z: float) -> Tuple[float, float, float]:
    """Interpolated torso half-width, half-depth and front offset at height z."""
    rows = TORSO_SECTIONS
    if z <= rows[0][0]:
        return rows[0][1:]
    for (z0, *a), (z1, *b) in zip(rows, rows[1:]):
        if z0 <= z <= z1:
            t = (z - z0) / (z1 - z0)
            return tuple(x + (y - x) * t for x, y in zip(a, b))
    return rows[-1][1:]


def around_torso(z: float, angle_deg: float, lift: float) -> Vector:
    """Point on the torso surface at height z; angle 90 is the spine, -90 the sternum."""
    w, d, fo = torso_at(z)
    a = math.radians(angle_deg)
    return Vector(((w + lift) * math.cos(a), -fo + (d + lift) * math.sin(a), z))


def band_around(name: str, z: float, angles: Sequence[float], material: str, bone: str, *, lift: float, height: float, thickness: float, tilt: float = 0.0, taper: bool = True) -> None:
    """A flat band wrapped round the torso (ribs, sinew, cracks)."""
    count = len(angles)
    path = [around_torso(z + tilt * math.sin(math.radians(a)), a, lift) for a in angles]
    sizes = []
    for i in range(count):
        end = min(i, count - 1 - i) / max(1, (count - 1) / 2)
        scale = 0.45 + 0.55 * min(1.0, end * 2.0) if taper else 1.0
        sizes.append((thickness * (0.7 + 0.3 * scale), height * scale))
    sweep(name, path, sizes, material, bone, front_hint=UP, segments=8, subsurf=1)


def build_torso() -> bpy.types.Object:
    torso = chain_loft(
        "torso",
        TORSO_JOINTS,
        ("hips", "hips", "spine", "chest", "neck"),
        [Sec(z - TORSO_JOINTS[0][2], w, d, fo=fo) for z, w, d, fo in TORSO_SECTIONS],
        "undersuit",
        blends=(0.05, 0.06, 0.06, 0.04),
        group="torso",
    )
    # Ribs: bone bands from the spine round to the front, stepping down; the front ends
    # stop short of the sternum so the burning core shows between them.
    for index, z in enumerate((1.445, 1.395, 1.345, 1.295, 1.245)):
        angles = [95.0 - k * 19.0 for k in range(9)]
        bone = "chest" if z > 1.31 else "spine"
        for side, sign in (("L", 1), ("R", -1)):
            mirrored_angles = angles if sign > 0 else [180.0 - a for a in angles]
            band_around(f"rib_{index}.{side}", z, mirrored_angles, "armor", bone, lift=0.009, height=0.022, thickness=0.010, tilt=0.03)
    # Sternum keel and the burning core under it.
    w, d, fo = torso_at(1.36)
    sternum = [Vector((0.0, -fo - d - 0.012, z)) for z in (1.47, 1.43, 1.39, 1.35, 1.31, 1.27)]
    sweep("sternum", sternum, [(0.014, 0.010)] * 6, "armor", "chest", front_hint=FRONT, segments=8)
    core_at = Vector((0.0, -fo - d + 0.012, 1.34))
    sculpt_sphere("core", core_at, (0.042, 0.032, 0.05), "energy", "chest", cuts=4)
    sculpt_sphere("core_halo", core_at + Vector((0.0, -0.01, 0.0)), (0.07, 0.04, 0.08), "energy_halo", "chest", cuts=4, subsurf=1)
    # Spine knobs down the back.
    for index, z in enumerate([0.99 + 0.055 * k for k in range(10)]):
        w, d, fo = torso_at(z)
        bone = "hips" if z < 1.12 else ("spine" if z < 1.30 else "chest")
        sculpt_sphere(f"vertebra_{index}", (0.0, -fo + d + 0.006, z), (0.024, 0.02, 0.022), "armor", bone, box=0.3, cuts=4)
    # Rust sinew bands across the belly with ember cracks between them.
    front = [-15.0 - k * 18.75 for k in range(9)]
    for index, z in enumerate((1.185, 1.12, 1.055, 0.99)):
        band_around(f"belly_band_{index}", z, front, "armor_dark", "spine" if z > 1.1 else "hips", lift=0.006, height=0.026, thickness=0.007, tilt=-0.012)
    for index, z in enumerate((1.152, 1.087, 1.022)):
        band_around(f"belly_crack_{index}", z, front[1:-1], "glow", "spine" if z > 1.1 else "hips", lift=0.004, height=0.005, thickness=0.004, tilt=-0.012, taper=False)
    # Collarbones and neck cords.
    for side, sign in (("L", 1), ("R", -1)):
        clavicle = bezier((0.02 * sign, -0.115, 1.49), (0.09 * sign, -0.10, 1.515), (0.18 * sign, -0.02, 1.51), 6)
        sweep(f"clavicle.{side}", clavicle, [(0.012, 0.010)] * 6, "armor", "chest", segments=8)
        cord = bezier((0.035 * sign, -0.095, 1.50), (0.045 * sign, -0.07, 1.58), (0.042 * sign, -0.02, 1.665), 6)
        sweep(f"neck_cord.{side}", cord, [(0.013 - 0.001 * i, 0.011) for i in range(6)], "armor_dark", "neck", segments=8)
    # A relic iron fauld over the pelvis, rust-edged.
    chest_front = front_projector(torso)
    fauld = [(-0.085, 1.0), (0.085, 1.0), (0.07, 0.91), (0.0, 0.85), (-0.07, 0.91)]
    shell_patch("fauld", fauld, chest_front, "steel_dark", "hips", out=0.012)
    return torso


# --- Skull helm ---------------------------------------------------------------------
# The helm is built from signed-distance fields (approximate, in metres about
# SKULL_CENTER in the upright rest pose, mirrored across x): ellipsoids blended smoothly,
# flat plane cuts for the angular cheekbone and muzzle facets, and recesses for the
# sockets and nasal slit. Each part is meshed by marching rays out from an inner origin
# to the first surface crossing, so the quad sphere's vertices land on the field.

Field = Callable[[float, float, float], float]


def smin(a: float, b: float, k: float) -> float:
    """Polynomial smooth minimum (union) over a blend width k."""
    h = max(k - abs(a - b), 0.0) / k
    return min(a, b) - h * h * k * 0.25


def smax(a: float, b: float, k: float) -> float:
    """Smooth maximum (intersection, or subtraction with -b)."""
    return -smin(-a, -b, k)


def ellipsoid(centre: Vec3, radii: Vec3, tilt: float = 0.0, roll: float = 0.0) -> Field:
    """Ellipsoid distance bound; tilt (about X) raises the +Y end, roll (about Y) the +X end."""
    cx, cy, cz = centre
    rx, ry, rz = radii
    ct, st = math.cos(math.radians(tilt)), math.sin(math.radians(tilt))
    cr, sr = math.cos(math.radians(roll)), math.sin(math.radians(roll))

    def field(x: float, y: float, z: float) -> float:
        x, y, z = x - cx, y - cy, z - cz
        y, z = y * ct + z * st, -y * st + z * ct
        x, z = x * cr + z * sr, -x * sr + z * cr
        k0 = math.sqrt((x / rx) ** 2 + (y / ry) ** 2 + (z / rz) ** 2)
        k1 = math.sqrt((x / (rx * rx)) ** 2 + (y / (ry * ry)) ** 2 + (z / (rz * rz)) ** 2)
        return k0 * (k0 - 1.0) / k1 if k1 > 1e-12 else -min(radii)

    return field


def plane(normal: Vec3, through: Vec3) -> Field:
    """Half-space: positive beyond the plane, along its normal."""
    n = Vector(normal).normalized()
    d = n.dot(Vector(through))
    return lambda x, y, z: n.x * x + n.y * y + n.z * z - d


def march_shape(field: Field, origin: Vec3, limit: float = 0.4) -> Callable[[float, float, float], Vec3]:
    """Shape function for sculpt_sphere: each unit direction lands where a ray from the
    origin first leaves the field."""
    ox, oy, oz = origin
    assert field(ox, oy, oz) < 0.0, "march origin must be inside the field"

    def shape(dx: float, dy: float, dz: float) -> Vec3:
        length = math.sqrt(dx * dx + dy * dy + dz * dz)
        dx, dy, dz = dx / length, dy / length, dz / length
        inside, r = 0.0, 0.0
        while r < limit:
            value = field(ox + dx * r, oy + dy * r, oz + dz * r)
            if value > 0.0:
                break
            inside = r
            r += max(0.0008, -0.5 * value)
        outside = min(r, limit)
        for _ in range(14):
            mid = 0.5 * (inside + outside)
            if field(ox + dx * mid, oy + dy * mid, oz + dz * mid) > 0.0:
                outside = mid
            else:
                inside = mid
        r = 0.5 * (inside + outside)
        return ox + dx * r, oy + dy * r, oz + dz * r

    return shape


def column(centre: Vec2, ax: float, ay: float) -> Field:
    """Vertical elliptic column (x, y half-axes) about (x, y) centre; distance bound."""
    cx, cy = centre

    def field(x: float, y: float, z: float) -> float:
        u, v = (x - cx) / ax, (y - cy) / ay
        k0 = math.sqrt(u * u + v * v)
        k1 = math.sqrt((u / ax) ** 2 + (v / ay) ** 2)
        return k0 * (k0 - 1.0) / k1 if k1 > 1e-12 else -min(ax, ay)

    return field


# The dome: a long cranium swept back and up. Its rim is cut on a slant, low at the
# brow's inner corners and falling away behind, so it overhangs the face like a helm and
# the brow shelf ends in a hard edge over the sockets.
CRANIUM = ellipsoid((0.0, 0.03, 0.03), (0.077, 0.136, 0.085), tilt=22.0)
BROW = ellipsoid((0.03, -0.112, 0.032), (0.046, 0.03, 0.016), roll=13.0)
DOME_RIM = plane((0.3, -0.3, -1.0), (0.03, -0.12, 0.022))


def dome_field(x: float, y: float, z: float) -> float:
    x = abs(x)
    f = smin(CRANIUM(x, y, z), BROW(x, y, z), 0.012)
    return smax(f, DOME_RIM(x, y, z), 0.004)


# The face mask under it: deep, narrow sockets, a nasal slit and flat cheekbone planes
# over a ledge, below which the upper jaw narrows into a muzzle along the dental arc.
# The mask runs back to the skull base, with a round knob on each side under the rim.
DENTAL_ARC: Tuple[Vec2, float, float] = ((0.0, -0.05), 0.042, 0.075)  # centre, half-width, half-depth
LIP_Z = -0.062
FACE_MASS = ellipsoid((0.0, -0.05, -0.02), (0.066, 0.092, 0.08))
SKULL_BASE = ellipsoid((0.0, 0.03, -0.046), (0.044, 0.048, 0.034))
MUZZLE = column(DENTAL_ARC[0], DENTAL_ARC[1] + 0.005, DENTAL_ARC[2] + 0.006)
CHEEK_LEDGE_Z = -0.024
FACE_PLANES: Tuple[Field, ...] = (
    plane((0.0, -1.0, -0.1), (0.0, -0.122, 0.0)),  # the face
    plane((0.6, -0.45, -0.66), (0.054, -0.09, -0.012)),  # cheekbone plane
    plane((0.0, 0.0, -1.0), (0.0, 0.0, LIP_Z)),  # palate
    plane((1.0, 0.0, 0.0), (0.064, 0.0, 0.0)),  # flat sides under the dome
)
TEMPLE = ellipsoid((0.078, -0.005, 0.0), (0.02, 0.06, 0.022))
SOCKET = ellipsoid((0.033, -0.13, 0.008), (0.023, 0.03, 0.014), roll=14.0)
NASAL = ellipsoid((0.0, -0.135, -0.034), (0.005, 0.02, 0.022))


def mask_field(x: float, y: float, z: float) -> float:
    x = abs(x)
    f = smin(FACE_MASS(x, y, z), SKULL_BASE(x, y, z), 0.025)
    for cut in FACE_PLANES:
        f = smax(f, cut(x, y, z), 0.005)
    # Below the cheekbone ledge only the muzzle column and the skull base remain.
    f = smax(f, min(MUZZLE(x, y, z), SKULL_BASE(x, y, z), CHEEK_LEDGE_Z - z), 0.004)
    f = smax(f, -TEMPLE(x, y, z), 0.01)
    f = smax(f, -SOCKET(x, y, z), 0.004)
    return smax(f, -NASAL(x, y, z), 0.003)


# The dark mouth behind the teeth (on the head, so a gaping jaw shows a throat).
MOUTH = column(DENTAL_ARC[0], DENTAL_ARC[1] - 0.007, DENTAL_ARC[2] - 0.008)


def mouth_field(x: float, y: float, z: float) -> float:
    return max(MOUTH(abs(x), y, z), z - (LIP_Z + 0.006), -0.128 - z, y + 0.03)


# The mandible: a long chin wedge on the dental arc, narrowing to a point well below the
# muzzle, with its ramus rising to the hinge.
JAW_BODY = ellipsoid((0.0, -0.06, -0.12), (0.06, 0.12, 0.1))
JAW_ARC = column(DENTAL_ARC[0], DENTAL_ARC[1] - 0.002, DENTAL_ARC[2] + 0.002)
JAW_PLANES: Tuple[Field, ...] = (
    plane((0.0, -0.44, 1.0), (0.0, 0.01, -0.055)),  # tooth line, rising to the hinge
    plane((1.0, 0.0, -0.45), (0.035, 0.0, -0.115)),  # narrowing to the chin
    plane((1.0, 0.3, 0.0), (0.03, -0.03, 0.0)),  # and to the hinge, clear of the neck cords
    plane((0.0, 0.8, -1.0), (0.0, -0.135, -0.185)),  # underside, rising steeply to the hinge
    plane((0.0, 1.0, 0.0), (0.0, 0.005, 0.0)),
)


def jaw_field(x: float, y: float, z: float) -> float:
    x = abs(x)
    f = smax(JAW_BODY(x, y, z), JAW_ARC(x, y, z), 0.004)
    for cut in JAW_PLANES:
        f = smax(f, cut(x, y, z), 0.004)
    return f


# Filled in by build_head: the ember pinpoints, deep in each socket (sign +1 is left).
EYE_POINTS: Dict[int, Vector] = {}

# Teeth along the dental arc as (angle from the front in degrees, length): the upper row
# hangs from the lip, the second the long fang; the lower row rises between them.
UPPER_TEETH: Tuple[Tuple[float, float], ...] = ((7.0, 0.036), (22.0, 0.056), (38.0, 0.042), (54.0, 0.038), (70.0, 0.032))
LOWER_TEETH: Tuple[Tuple[float, float], ...] = ((14.0, 0.04), (30.0, 0.044), (46.0, 0.038), (62.0, 0.032))
SOCKET_OUTLINE: Tuple[Vec2, ...] = ((0.011, -0.004), (0.012, 0.02), (0.046, 0.032), (0.051, 0.017), (0.044, -0.005), (0.028, -0.011))


def arc_point(angle: float, sign: int, inset: float = 0.0) -> Tuple[float, float]:
    (cx, cy), ax, ay = DENTAL_ARC
    a = math.radians(angle)
    return sign * (ax - inset) * math.sin(a), cy - (ay - inset) * math.cos(a)


def tooth(name: str, base: Vector, tip: Vector, bend: Vector, radius: float, bone: str) -> None:
    path = bezier(base, base.lerp(tip, 0.5) + bend, tip, 6)
    sizes = [(radius * (1.0 - 0.86 * t) + 0.0006, radius * (1.0 - 0.86 * t) + 0.0006) for t in (k / 5 for k in range(6))]
    sweep(name, path, sizes, "armor", bone, segments=6, subsurf=0)


def build_head() -> bpy.types.Object:
    cz = SKULL_CENTER[2]
    centre = Vector(SKULL_CENTER)
    skull = sculpt_sphere("skull", SKULL_CENTER, (1.0, 1.0, 1.0), "armor", "head", shape=march_shape(dome_field, (0.0, 0.03, 0.05)), cuts=11)
    mask = sculpt_sphere("face_mask", SKULL_CENTER, (1.0, 1.0, 1.0), "armor", "head", shape=march_shape(mask_field, (0.0, -0.03, -0.03)), cuts=13)
    sculpt_sphere("mouth", SKULL_CENTER, (1.0, 1.0, 1.0), "undersuit", "head", shape=march_shape(mouth_field, (0.0, -0.06, -0.09)), cuts=4, subsurf=1)
    face = front_projector(mask)
    socket = [(x, cz + z) for x, z in SOCKET_OUTLINE]
    for side, sign in (("L", 1), ("R", -1)):
        outline = socket if sign > 0 else mirror_outline(socket)
        shell_patch(f"socket.{side}", outline, face, "undersuit", "head", out=0.0015, inn=0.008, samples=24)
        hit, normal = face(0.033 * sign, cz + 0.006)
        EYE_POINTS[sign] = hit + normal * 0.0045
        sculpt_sphere(f"pinpoint.{side}", EYE_POINTS[sign], (0.0052, 0.0052, 0.0052), "eye", "head", cuts=3, subsurf=1)
    for side, sign in (("L", 1), ("R", -1)):
        sculpt_sphere(f"skull_knob.{side}", centre + Vector((0.06 * sign, 0.052, -0.03)), (0.012, 0.018, 0.018), "armor", "head", cuts=3, subsurf=1)
    slit = [(0.0, cz - 0.014), (0.0045, cz - 0.032), (0.003, cz - 0.048), (0.0, cz - 0.054), (-0.003, cz - 0.048), (-0.0045, cz - 0.032)]
    shell_patch("nasal", slit, face, "undersuit", "head", out=0.0015, inn=0.008, samples=12)
    sculpt_sphere("jaw", SKULL_CENTER, (1.0, 1.0, 1.0), "armor", "jaw", shape=march_shape(jaw_field, (0.0, -0.07, -0.13)), cuts=8)
    # Long teeth round the dental arc: the upper row from the lip, the lower from the jaw.
    for side, sign in (("L", 1), ("R", -1)):
        for index, (angle, length) in enumerate(UPPER_TEETH):
            x, y = arc_point(angle, sign, 0.003)
            base = centre + Vector((x, y, LIP_Z + 0.006))
            tooth(f"tooth_upper_{index}.{side}", base, base + Vector((0.0, 0.004, -length)), Vector((0.0, -0.004, 0.0)), 0.0048 if index == 1 else 0.0038, "head")
        for index, (angle, length) in enumerate(LOWER_TEETH):
            # Rooted just under the jaw's tooth line, which rises toward the hinge.
            x, y = arc_point(angle, sign, 0.005)
            base = centre + Vector((x, y, -0.118 + 0.22 * (y + 0.125)))
            tooth(f"tooth_lower_{index}.{side}", base, base + Vector((0.0, -0.002, length)), Vector((0.0, -0.004, 0.0)), 0.0036, "jaw")
    return skull


def spiral_band(name: str, start: Vector, end: Vector, radius: float, turns: float, phase: float, material: str, bone: str, *, height: float, thickness: float) -> None:
    """A sinew band wound round a limb segment."""
    axis = (end - start).normalized()
    lat = axis.cross(Vector(UP if abs(axis.z) < 0.9 else FRONT)).normalized()
    front = axis.cross(lat).normalized()
    path = []
    for k in range(12):
        t = k / 11
        angle = phase + 2.0 * math.pi * turns * t
        path.append(start.lerp(end, t) + (lat * math.cos(angle) + front * math.sin(angle)) * radius)
    sizes = [(thickness, height * (0.5 + 0.5 * math.sin(math.pi * k / 11))) for k in range(12)]
    sweep(name, path, sizes, material, bone, front_hint=tuple(axis), segments=8)


def build_arm(side: str, sign: int) -> None:
    j = {key: Vector(mirrored(value, sign)) for key, value in JOINTS_LEFT.items()}
    shoulder, upper, fore, hand = f"shoulder.{side}", f"upper_arm.{side}", f"forearm.{side}", f"hand.{side}"
    wrist_end = j["wrist"] + (j["wrist"] - j["elbow"]).normalized() * 0.03
    chain_loft(
        f"arm.{side}",
        (j["clavicle"], j["shoulder"], j["elbow"], j["wrist"], wrist_end),
        (shoulder, upper, fore, hand),
        [
            Sec(0.10, 0.060, 0.060),
            Sec(0.17, 0.060, 0.064),
            Sec(0.26, 0.052, 0.056, fo=0.006),
            Sec(0.36, 0.046, 0.050, fo=0.006),
            Sec(0.46, 0.040, 0.042),
            Sec(0.53, 0.038, 0.040),
            Sec(0.60, 0.044, 0.046),
            Sec(0.70, 0.040, 0.042),
            Sec(0.80, 0.032, 0.034),
            Sec(0.88, 0.028, 0.030),
            Sec(0.90, 0.026, 0.028),
        ],
        "undersuit",
        blends=(0.06, 0.05, 0.02),
        group=f"arm.{side}",
    )
    spiral_band(f"arm_band_0.{side}", j["shoulder"].lerp(j["elbow"], 0.12), j["shoulder"].lerp(j["elbow"], 0.85), 0.05, 0.7, 0.3 * sign, "armor_dark", upper, height=0.024, thickness=0.007)
    spiral_band(f"arm_band_1.{side}", j["shoulder"].lerp(j["elbow"], 0.3), j["shoulder"].lerp(j["elbow"], 0.95), 0.047, -0.5, 2.2 * sign, "armor_dark", upper, height=0.02, thickness=0.006)
    sculpt_sphere(f"elbow_knob.{side}", j["elbow"] + Vector((0.006 * sign, 0.038, 0.0)), (0.03, 0.026, 0.036), "armor", fore, box=0.3, cuts=4)
    # Relic iron fused into the forearm, rust ringing it.
    bone_loft(f"vambrace.{side}", fore, [Sec(0.16, 0.048, 0.050, p=2.6), Sec(0.32, 0.055, 0.058, p=2.8), Sec(0.62, 0.050, 0.052, p=2.8), Sec(0.80, 0.040, 0.043, p=2.6)], "steel_dark", cap=0.2)
    bone_loft(f"vambrace_rust.{side}", fore, [Sec(0.45, 0.058, 0.061, p=2.4), Sec(0.50, 0.059, 0.062, p=2.4), Sec(0.55, 0.058, 0.061, p=2.4)], "armor_dark", cap=0.0)
    bone_loft(f"palm.{side}", hand, [Sec(-0.05, 0.026, 0.034), Sec(0.35, 0.030, 0.044, p=2.4), Sec(0.85, 0.024, 0.046, p=2.6), Sec(1.05, 0.016, 0.040)], "undersuit")
    bone_loft(f"knuckles.{side}", hand, [Sec(0.62, 0.030, 0.050, p=3.0), Sec(0.82, 0.031, 0.052, p=3.0), Sec(0.98, 0.026, 0.048, p=3.0)], "steel_dark", cap=0.2)
    for index in range(4):
        bone = f"claw_{index + 1}.{side}"
        head, tail = Vector(BONES[bone].head), Vector(BONES[bone].tail)
        length = (tail - head).length
        down = (tail - head).normalized()
        path = bezier(head - down * 0.012, head + down * 0.5 * length + Vector((0.0, 0.012, 0.0)), tail, 8)
        sizes = [(0.0105 * (1.0 - 0.88 * t) + 0.001, 0.0125 * (1.0 - 0.88 * t) + 0.001) for t in (k / 7 for k in range(8))]
        sweep(f"claw_{index + 1}_blade.{side}", path, sizes, "steel", bone, front_hint=FRONT, p=1.6, segments=8)
    if sign < 0:
        build_pauldron(j)


def build_pauldron(j: Dict[str, Vector]) -> None:
    """The one relic pauldron, heavy iron on the near (right) shoulder, crest plate scraped bare."""
    centre = j["shoulder"] + Vector((-0.03, 0.0, 0.035))
    pauldron = sculpt_sphere("pauldron.R", centre + Vector((0.0, -0.012, 0.0)), (0.11, 0.108, 0.09), "steel_dark", "upper_arm.R", box=0.35, rotation=(0.0, 24.0, 0.0), cuts=6)
    pauldron["gw_group"] = "pauldron"
    outer = side_projector(pauldron, -1)
    for index, (z_low, z_high) in enumerate(((1.44, 1.468), (1.478, 1.502))):
        lower = [(y, z_low + 0.016 * (1.0 - (y / 0.085) ** 2)) for y in (-0.085 + 0.017 * k for k in range(11))]
        upper_edge = [(y, z_high + 0.016 * (1.0 - (y / 0.085) ** 2)) for y, _ in reversed(lower)]
        lame = shell_patch(f"pauldron_lame_{index}.R", lower + upper_edge, outer, "armor_dark", "upper_arm.R", out=0.008, samples=24)
        lame["gw_group"] = "pauldron"
    crest = shell_patch("pauldron_crest.R", oval((0.0, 1.54), (1.0, 0.0), 0.05, 0.028, squareness=2.4), outer, "trim", "upper_arm.R", out=0.006, samples=20)
    crest["gw_group"] = "pauldron"
    for index, (y, z) in enumerate(((-0.05, 1.585), (0.0, 1.6), (0.05, 1.585))):
        base = centre + Vector((-0.02, y, z - centre.z))
        spike = bezier(base, base + Vector((-0.012, 0.004, 0.035)), base + Vector((-0.03, 0.01, 0.065)), 5)
        part = sweep(f"pauldron_spike_{index}.R", spike, [(0.012, 0.012), (0.009, 0.009), (0.006, 0.006), (0.003, 0.003), (0.001, 0.001)], "armor", "upper_arm.R", segments=6)
        part["gw_group"] = "pauldron"


def build_leg(side: str, sign: int) -> None:
    j = {key: Vector(mirrored(value, sign)) for key, value in JOINTS_LEFT.items()}
    thigh, shin, foot = f"thigh.{side}", f"shin.{side}", f"foot.{side}"
    chain_loft(
        f"leg.{side}",
        (Vector((0.09 * sign, 0.0, 1.04)), j["hip"], j["knee"], j["ankle"]),
        ("hips", thigh, shin),
        [
            Sec(0.02, 0.058, 0.064),
            Sec(0.10, 0.072, 0.078, fo=0.004),
            Sec(0.20, 0.070, 0.076, fo=0.008),
            Sec(0.32, 0.060, 0.064, fo=0.006),
            Sec(0.44, 0.048, 0.050),
            Sec(0.52, 0.042, 0.044),
            Sec(0.60, 0.045, 0.050, fo=-0.01),
            Sec(0.70, 0.046, 0.052, fo=-0.01),
            Sec(0.82, 0.036, 0.038),
            Sec(0.93, 0.030, 0.032),
        ],
        "undersuit",
        blends=(0.07, 0.045),
        group=f"leg.{side}",
    )
    spiral_band(f"thigh_band_0.{side}", j["hip"].lerp(j["knee"], 0.1), j["hip"].lerp(j["knee"], 0.8), 0.068, 0.6, 1.0 * sign, "armor_dark", thigh, height=0.026, thickness=0.008)
    spiral_band(f"thigh_band_1.{side}", j["hip"].lerp(j["knee"], 0.35), j["hip"].lerp(j["knee"], 0.95), 0.06, -0.45, 3.0 * sign, "armor_dark", thigh, height=0.022, thickness=0.007)
    sculpt_sphere(f"kneecap.{side}", j["knee"] + Vector((0.0, -0.045, 0.012)), (0.036, 0.026, 0.044), "armor", shin, box=0.3, cuts=4)
    leg_front = front_projector(bpy.data.objects[f"leg.{side}"])
    x = j["knee"].x
    greave = [(x - 0.035, 0.18), (x + 0.035, 0.18), (x + 0.045, 0.36), (x, 0.44), (x - 0.045, 0.36)]
    shell_patch(f"greave.{side}", greave, leg_front, "steel_dark", shin, out=0.01)
    shell_patch(f"greave_rust.{side}", oval((x, 0.27), (1.0, 0.0), 0.04, 0.008, squareness=3.0), leg_front, "armor_dark", shin, out=0.013, samples=16)
    bone_loft(f"foot_skin.{side}", foot, [Sec(-0.2, 0.030, 0.032), Sec(0.2, 0.032, 0.030), Sec(0.7, 0.026, 0.020), Sec(1.0, 0.018, 0.014)], "undersuit", front_hint=UP)
    ankle, toe = j["ankle"], j["toe"]
    forward = (toe - ankle).normalized()
    for index, spread in enumerate((-0.022, 0.0, 0.022)):
        base = toe + Vector((spread, 0.0, 0.0)) - forward * 0.01
        tip = base + forward * 0.075 + Vector((spread * 0.6, 0.0, -0.035))
        talon = bezier(base, base + forward * 0.05 + Vector((0.0, 0.0, 0.004)), tip, 6)
        sweep(f"talon_{index}.{side}", talon, [(0.009, 0.009), (0.008, 0.008), (0.006, 0.006), (0.004, 0.004), (0.002, 0.002), (0.0008, 0.0008)], "steel", foot, segments=6)
    spur_base = ankle + Vector((0.0, 0.03, -0.05))
    spur = bezier(spur_base, spur_base + Vector((0.0, 0.03, -0.01)), spur_base + Vector((0.0, 0.055, -0.035)), 5)
    sweep(f"spur.{side}", spur, [(0.008, 0.008), (0.006, 0.006), (0.004, 0.004), (0.002, 0.002), (0.0008, 0.0008)], "steel", foot, segments=6)


# --------------------------------------------------------------------------------------
# Wings
# --------------------------------------------------------------------------------------


def polyline(points: Sequence[Vector]) -> Callable[[float], Vector]:
    """Arc-length parametrised polyline, t in [0, 1]."""
    lengths = [(b - a).length for a, b in zip(points, points[1:])]
    total = sum(lengths)

    def at(t: float) -> Vector:
        target = max(0.0, min(1.0, t)) * total
        for (a, b), length in zip(zip(points, points[1:]), lengths):
            if target <= length:
                return a.lerp(b, target / length if length else 0.0)
            target -= length
        return points[-1].copy()

    return at


def blend_weights(a: Weights, b: Weights, x: float) -> Weights:
    out: Weights = {}
    for name, w in a.items():
        out[name] = out.get(name, 0.0) + w * (1.0 - x)
    for name, w in b.items():
        out[name] = out.get(name, 0.0) + w * x
    return out


def ladder(names: Sequence[str]) -> Callable[[float], Weights]:
    """Weights that step along a chain of bones, blending at each change."""
    count = len(names)

    def at(t: float) -> Weights:
        x = max(0.0, min(1.0, t)) * (count - 1)
        i = min(count - 2, int(x)) if count > 1 else 0
        if count == 1:
            return {names[0]: 1.0}
        f = x - i
        return blend_weights({names[i]: 1.0}, {names[i + 1]: 1.0}, f * f * (3.0 - 2.0 * f))

    return at


def membrane(
    name: str,
    edge_a: Callable[[float], Vector],
    edge_b: Callable[[float], Vector],
    weight_a: Callable[[float], Weights],
    weight_b: Callable[[float], Weights],
    *,
    group: str,
    cols: int = 8,
    rows: int = 10,
    t0: float = 0.03,
    t1: float = 1.0,
    scallop: float = 0.0,
    jag: float = 0.0,
    holes: Sequence[Tuple[int, int]] = (),
    tears: Sequence[int] = (),
    seed: int = 0,
    thickness: float = 0.005,
) -> bpy.types.Object:
    """Membrane between two edges, as a thin closed solid skinned across both.

    The hem (t = t1) scallops inward between the edges; jag roughens it, tears cut notches
    up from the hem in the listed columns and holes drop interior cells, all in geometry so
    the ink outline follows the rips.
    """
    rng = random.Random(seed)
    grid: List[List[Vector]] = []
    weights: List[List[Weights]] = []
    for r in range(rows + 1):
        row, row_w = [], []
        for c in range(cols + 1):
            s = c / cols
            reach = r / rows
            if r == rows:
                reach *= 1.0 - jag * rng.random()
            # The hem scallops in between the two edges; the root row stays put.
            t = t0 + (t1 - t0) * reach * (1.0 - scallop * math.sin(math.pi * s))
            row.append(edge_a(t).lerp(edge_b(t), s))
            row_w.append(blend_weights(weight_a(t), weight_b(t), s))
        grid.append(row)
        weights.append(row_w)
    cells = set()
    for r in range(rows):
        for c in range(cols):
            if (r, c) in holes:
                continue
            if c in tears and r >= rows - 2 - (c % 2):
                continue
            cells.add((r, c))
    used = sorted({(r + dr, c + dc) for r, c in cells for dr in (0, 1) for dc in (0, 1)})
    index = {key: i for i, key in enumerate(used)}
    # Per-vertex normal from the grid tangents, for the thickness.
    normals = []
    for r, c in used:
        du = grid[r][min(c + 1, cols)] - grid[r][max(c - 1, 0)]
        dv = grid[min(r + 1, rows)][c] - grid[max(r - 1, 0)][c]
        n = du.cross(dv)
        normals.append(n.normalized() if n.length > 1e-9 else Vector((0.0, 1.0, 0.0)))
    half = thickness * 0.5
    verts = [grid[r][c] + n * half for (r, c), n in zip(used, normals)] + [grid[r][c] - n * half for (r, c), n in zip(used, normals)]
    count = len(used)
    faces: List[Tuple[int, ...]] = []
    edge_use: Dict[Tuple[int, int], int] = {}
    for r, c in sorted(cells):
        quad = (index[(r, c)], index[(r, c + 1)], index[(r + 1, c + 1)], index[(r + 1, c)])
        faces.append(quad)
        faces.append(tuple(i + count for i in reversed(quad)))
        for a, b in zip(quad, quad[1:] + quad[:1]):
            key = (min(a, b), max(a, b))
            edge_use[key] = edge_use.get(key, 0) + 1
    # Close the rim along every boundary edge, including tears and holes.
    for r, c in sorted(cells):
        quad = (index[(r, c)], index[(r, c + 1)], index[(r + 1, c + 1)], index[(r + 1, c)])
        for a, b in zip(quad, quad[1:] + quad[:1]):
            if edge_use[(min(a, b), max(a, b))] == 1:
                faces.append((b, a, a + count, b + count))
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata([tuple(v) for v in verts], [], faces)
    mesh.update()
    vertex_weights = [weights[r][c] for r, c in used] * 2
    return finish_part(name, mesh, "undersuit", None, weights=vertex_weights, group=group, smooth=True)


def build_wing(side: str, sign: int) -> None:
    w = {key: Vector(mirrored(value, sign)) for key, value in WING_JOINTS.items()}
    tips = [Vector(mirrored(tip, sign)) for tip in FINGER_TIPS]
    root, arm, fore = f"wing_root.{side}", f"wing_arm.{side}", f"wing_fore.{side}"
    fingers = [f"wing_finger_{index + 1}.{side}" for index in range(3)]
    group = f"wing.{side}"
    # Bone struts: the bat arm and three long fingers, bone-coloured and knuckled.
    for name, bone, a, b, r0, r1 in (
        ("wing_scapula", root, w["root"], w["shoulder"], 0.022, 0.02),
        ("wing_humerus", arm, w["shoulder"], w["elbow"], 0.021, 0.016),
        ("wing_radius", fore, w["elbow"], w["wrist"], 0.016, 0.012),
    ):
        path = [a.lerp(b, t) for t in (0.0, 0.25, 0.5, 0.75, 1.0)]
        sweep(f"{name}.{side}", path, [(r0, r0), (r0 * 0.8, r0 * 0.8), (r0 * 0.7, r0 * 0.7), (r1 * 0.8, r1 * 0.8), (r1, r1)], "armor", bone, segments=8)
    for index, tip in enumerate(tips):
        path = [w["wrist"].lerp(tip, t) for t in (0.0, 0.3, 0.6, 0.85, 1.0)]
        sweep(f"wing_finger_{index + 1}_bone.{side}", path, [(0.011, 0.011), (0.009, 0.009), (0.007, 0.007), (0.005, 0.005), (0.002, 0.002)], "armor", fingers[index], segments=6)
    sculpt_sphere(f"wing_wrist_knuckle.{side}", w["wrist"], (0.022, 0.022, 0.022), "armor", fore, cuts=4)
    # The hooked wrist claw stands above the shoulders when the wing folds.
    hook_dir = (w["wrist"] - w["elbow"]).normalized()
    hook = bezier(w["wrist"], w["wrist"] + hook_dir * 0.05 + Vector((0.0, -0.01, 0.04)), w["wrist"] + hook_dir * 0.06 + Vector((0.0, -0.045, 0.075)), 6)
    sweep(f"wing_hook.{side}", hook, [(0.012, 0.012), (0.010, 0.010), (0.008, 0.008), (0.005, 0.005), (0.003, 0.003), (0.001, 0.001)], "steel", fore, segments=6)
    # Membranes: arm to fingers, between the fingers, and last finger down the flank to the
    # knee. Holes and tears differ per side so turned and mirrored views stay distinct.
    left = sign > 0
    arm_line = polyline([w["shoulder"], w["elbow"], w["wrist"]])
    chord = polyline([w["shoulder"], w["wrist"]])
    arm_weights = ladder([arm, arm, fore, fore])
    membrane(f"membrane_arm.{side}", arm_line, chord, arm_weights, arm_weights, group=group, cols=4, rows=10, t0=0.0, seed=11 * sign)
    finger_lines = [polyline([w["wrist"], tip]) for tip in tips]
    for index in range(2):
        a, b = finger_lines[index], finger_lines[index + 1]
        holes = ((6, 3),) if (index == 1) == left else ()
        tears = (2,) if index == 0 else ((5,) if left else (1, 6))
        membrane(
            f"membrane_finger_{index + 1}.{side}",
            a,
            b,
            ladder([fingers[index]]),
            ladder([fingers[index + 1]]),
            group=group,
            cols=8,
            rows=10,
            scallop=0.22,
            jag=0.05,
            holes=holes,
            tears=tears,
            seed=index * 7 + (1 if left else 2),
        )
    body = polyline([Vector(mirrored(p, sign)) for p in WING_BODY_EDGE])
    body_weights = ladder([root, "chest", "spine", "hips", f"thigh.{side}"])
    membrane(
        f"membrane_flank.{side}",
        finger_lines[2],
        body,
        ladder([fingers[2]]),
        body_weights,
        group=group,
        cols=9,
        rows=12,
        scallop=0.18,
        jag=0.08,
        holes=((7, 5), (4, 2)) if left else ((8, 3), (5, 6)),
        tears=(3, 7) if left else (2, 5, 8),
        seed=31 if left else 37,
    )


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


def pinpoint(sign: int) -> Vector:
    return EYE_POINTS[sign].copy()


# The runtime's anchor names (shared with Vanguard) mapped onto the Hollow, plus extras:
# the "lance" is the right hand's leading claw, from the wrist; the wing anchors ride the
# far (left) wing.
FX_ANCHORS: Tuple[Tuple[str, str, Callable[[], Vector]], ...] = (
    ("fx_lance_tip", "claw_1.R", lambda: Vector(BONES["claw_1.R"].tail)),
    ("fx_lance_butt", "hand.R", lambda: Vector(BONES["hand.R"].head)),
    ("fx_wing_tip", "wing_finger_1.L", lambda: Vector(BONES["wing_finger_1.L"].tail)),
    ("fx_wing_mid", "wing_fore.L", lambda: Vector(BONES["wing_fore.L"].tail)),
    ("fx_wing_root", "wing_arm.L", lambda: Vector(BONES["wing_arm.L"].head)),
    ("fx_back", "chest", lambda: Vector((0.0, 0.15, 1.42))),
    ("fx_chest", "chest", lambda: Vector((0.0, -0.13, 1.34))),
    ("fx_foot_l", "foot.L", lambda: Vector(mirrored(JOINTS_LEFT["toe"], 1)) + Vector((0.0, -0.06, -0.035))),
    ("fx_foot_r", "foot.R", lambda: Vector(mirrored(JOINTS_LEFT["toe"], -1)) + Vector((0.0, -0.06, -0.035))),
    ("fx_eye_l", "head", lambda: pinpoint(1)),
    ("fx_eye_r", "head", lambda: pinpoint(-1)),
    ("fx_claw_l", "claw_1.L", lambda: Vector(BONES["claw_1.L"].tail)),
    ("fx_wrist_l", "hand.L", lambda: Vector(BONES["hand.L"].head)),
    ("fx_wing_tip_r", "wing_finger_1.R", lambda: Vector(BONES["wing_finger_1.R"].tail)),
    ("fx_wing_hook_l", "wing_fore.L", lambda: Vector(BONES["wing_fore.L"].tail) + Vector((0.0, -0.045, 0.075))),
    ("fx_wing_hook_r", "wing_fore.R", lambda: Vector(BONES["wing_fore.R"].tail) + Vector((0.0, -0.045, 0.075))),
)


def build_character() -> None:
    build_torso()
    build_head()
    for side, sign in (("L", 1), ("R", -1)):
        build_arm(side, sign)
        build_leg(side, sign)
        build_wing(side, sign)
    build_fx_anchors()


# --------------------------------------------------------------------------------------
# Poses and clips
# --------------------------------------------------------------------------------------
# Bone axes follow Vanguard: rotation order YZX; +X swings a bone's tip forward (knee
# bend is -X, head +X looks down); +Z abducts .L and adducts .R. The jaw points forward
# with its Z up, so -X opens it. Wing bones point outward with their Z to the front:
# +X sweeps a wing segment forward, +Z lifts a left segment (lowers a right one), Y twists.
#   "_loc" offsets the whole body in world metres.


def both(pose: Dict[str, Vec3]) -> Pose:
    """Expand {name: (x, y, z)} given for the left side into mirrored .L and .R channels."""
    out: Pose = {}
    for name, (x, y, z) in pose.items():
        out[f"{name}.L"] = (x, y, z)
        out[f"{name}.R"] = (x, -y, -z)
    return out


WING_BONES: Tuple[str, ...] = ("wing_root", "wing_arm", "wing_fore", "wing_finger_1", "wing_finger_2", "wing_finger_3")

# Wing states as aims: the direction each wing bone points, for the left wing, in the
# chest's frame (x out, y back, z up along the spine), so they ride the body's hunch.
# The cloak folds each wing over its shoulder with the wrist hook standing beside the
# skull and the fingers hanging down the back; shut clamps the wings to the back as a
# spike; flared throws them high and back, the biggest shape the Hollow makes.
WING_CLOAK_AIMS: Dict[str, Vec3] = {
    "wing_arm": (0.20, 0.55, 0.81),
    "wing_fore": (0.18, -0.70, 0.69),
    "wing_finger_1": (0.30, 0.30, -0.90),
    "wing_finger_2": (0.20, 0.42, -0.88),
    "wing_finger_3": (0.10, 0.52, -0.85),
}
WING_SHUT_AIMS: Dict[str, Vec3] = {
    "wing_arm": (0.26, 0.84, 0.48),
    "wing_fore": (0.10, 0.42, -0.90),
    "wing_finger_1": (0.20, 0.60, -0.77),
    "wing_finger_2": (0.16, 0.57, -0.81),
    "wing_finger_3": (0.12, 0.53, -0.84),
}
WING_FLARE_AIMS: Dict[str, Vec3] = {
    "wing_arm": (0.55, 0.45, 0.70),
    "wing_fore": (0.85, 0.35, 0.40),
    "wing_finger_1": (0.88, 0.30, 0.37),
    "wing_finger_2": (0.80, 0.40, -0.25),
    "wing_finger_3": (0.40, 0.40, -0.83),
}
WING_GLIDE_AIMS: Dict[str, Vec3] = {
    "wing_arm": (0.78, 0.30, 0.55),
    "wing_fore": (0.97, 0.15, -0.05),
    "wing_finger_1": (0.95, 0.10, -0.28),
    "wing_finger_2": (0.75, 0.15, -0.64),
    "wing_finger_3": (0.35, 0.20, -0.92),
}


def aim_pose(body: Pose, aims: Dict[str, Vec3], compat: Optional[Pose] = None, frame_bone: str = "chest") -> Pose:
    """Body pose plus wing rotations that point each wing bone along its aim.

    Aims are given for the left wing in `frame_bone`'s rest frame and mirrored for the
    right. Each bone takes the smallest swing from where its parent leaves it; `compat`
    keeps the Euler values continuous with another pose so keys don't spin.
    """
    pose = dict(body)
    for side, sign in (("L", 1), ("R", -1)):
        for base in WING_BONES:
            if base not in aims:
                continue
            name = f"{base}.{side}"
            evaluate(pose)
            pose_bone = S.rig.pose.bones[name]
            bone, parent = pose_bone.bone, pose_bone.parent
            rest = parent.bone.matrix_local.inverted() @ bone.matrix_local
            start = (parent.matrix @ rest).to_3x3()
            frame = S.rig.pose.bones[frame_bone]
            frame_rotation = frame.matrix.to_3x3() @ frame.bone.matrix_local.to_3x3().inverted()
            x, y, z = aims[base]
            target = (frame_rotation @ Vector((x * sign, y, z))).normalized()
            swing = start.col[1].normalized().rotation_difference(target).to_matrix()
            basis = start.inverted() @ swing @ start
            previous = (compat or {}).get(name)
            euler = basis.to_euler("YZX", Euler(tuple(math.radians(v) for v in previous), "YZX")) if previous else basis.to_euler("YZX")
            pose[name] = tuple(math.degrees(a) for a in euler)
    return pose


# The upper back curls over and the neck reaches forward and down, so the skull rides
# ahead of the chest at the height of the shoulders; the head counters the curl to stay
# locked on, and the arms counter it to hang where the rake starts.
HUNCH_BODY: Pose = {
    "hips": (26.0, 0.0, 0.0),
    "spine": (15.0, 0.0, 0.0),
    "chest": (15.0, 0.0, 0.0),
    "neck": (36.0, 0.0, 0.0),
    "head": (-74.0, 0.0, 0.0),
    "upper_arm.L": (46.0, 0.0, 10.0),
    "forearm.L": (22.0, 0.0, 0.0),
    "hand.L": (10.0, 0.0, 0.0),
    "upper_arm.R": (32.0, 0.0, -8.0),
    "forearm.R": (36.0, 0.0, 0.0),
    "hand.R": (-12.0, 0.0, 0.0),
    **both({"claw_1": (8.0, 0.0, 0.0), "claw_2": (10.0, 0.0, 0.0), "claw_3": (10.0, 0.0, 0.0), "claw_4": (8.0, 0.0, 0.0)}),
    "thigh.L": (-46.0, 0.0, 4.0),
    "shin.L": (-38.0, 0.0, 0.0),
    "foot.L": (-34.0, 0.0, 0.0),
    "thigh.R": (-58.0, 0.0, -3.0),
    "shin.R": (-26.0, 0.0, 0.0),
    "foot.R": (-40.0, 0.0, 0.0),
}
# Filled in by build_clips once the rig exists (wing aims need it).
HUNCH: Pose = {}

KEY_POSES: Dict[str, Pose] = {"rest": {}}

# Secondary motion: each listed bone chases its keyed target as a damped spring
# (frequency in Hz, damping ratio). The neck and head are stiffer than Vanguard's so the
# skull leads instead of bobbing; the wing arm is damped hard so it never swings through
# the pauldron or skull; the fingers are loose so the torn hem whips. Claws, jaw, hips and
# root motion are driven directly so rakes and pounces land on their frames.
SPRINGS: Dict[str, Tuple[float, float]] = {
    "spine": (4.5, 0.75),
    "chest": (3.8, 0.65),
    "neck": (4.0, 0.7),
    "head": (3.6, 0.65),
    "shoulder.L": (4.0, 0.7),
    "shoulder.R": (4.0, 0.7),
    "upper_arm.L": (3.0, 0.55),
    "forearm.L": (2.8, 0.5),
    "hand.L": (2.8, 0.5),
    "upper_arm.R": (3.4, 0.6),
    "forearm.R": (3.2, 0.55),
    "hand.R": (3.2, 0.6),
    "thigh.L": (2.8, 0.55),
    "thigh.R": (2.6, 0.55),
    "shin.L": (2.2, 0.45),
    "shin.R": (2.1, 0.45),
    "foot.L": (2.0, 0.4),
    "foot.R": (1.9, 0.4),
    **{f"wing_root.{side}": (4.0, 0.65) for side in "LR"},
    **{f"wing_arm.{side}": (3.2, 0.7) for side in "LR"},
    **{f"wing_fore.{side}": (2.6, 0.5) for side in "LR"},
    **{f"wing_finger_1.{side}": (1.9, 0.34) for side in "LR"},
    **{f"wing_finger_2.{side}": (1.7, 0.3) for side in "LR"},
    **{f"wing_finger_3.{side}": (1.5, 0.28) for side in "LR"},
}


def hover_motion(phase: float, amount: float) -> Pose:
    """Additive hover: a slow breath that heaves the ribs, a bob, the hem stirring and
    the claws flexing. Whole-number harmonics keep the loops seamless."""

    def wave(harmonic: int, offset: float, amplitude: float) -> float:
        return amount * amplitude * math.sin(2.0 * math.pi * harmonic * phase - offset)

    pose: Pose = {
        "_loc": (wave(1, 1.1, 0.006), 0.0, wave(1, 0.0, 0.025) + wave(2, 0.6, 0.006)),
        "hips": (wave(1, 0.3, 1.0), wave(1, 2.0, 1.2), 0.0),
        "spine": (wave(1, 0.2, 1.2), 0.0, 0.0),
        "chest": (wave(1, 0.4, 2.6) + wave(3, 0.2, 0.4), wave(1, 2.4, -1.2), wave(2, 1.3, -0.5)),
        "neck": (wave(1, 0.8, -1.0), 0.0, 0.0),
        "head": (wave(1, 0.9, -1.6), wave(2, 3.0, 1.5), wave(2, 2.0, 0.8)),
        "upper_arm.L": (wave(1, 1.0, 3.0), 0.0, wave(2, 0.3, 1.5)),
        "upper_arm.R": (wave(1, 1.3, 2.0), 0.0, wave(2, 0.9, -1.0)),
        "forearm.L": (wave(1, 1.4, 4.0), 0.0, 0.0),
        "forearm.R": (wave(1, 1.7, 2.5), 0.0, 0.0),
        "thigh.L": (wave(1, 1.2, 4.0), 0.0, wave(2, 0.5, 1.0)),
        "thigh.R": (wave(1, 1.8, 3.5), 0.0, 0.0),
        "shin.L": (wave(1, 1.6, -5.0), 0.0, 0.0),
        "shin.R": (wave(1, 2.2, -4.0), 0.0, 0.0),
        "claw_2.R": (wave(2, 0.4, 5.0), 0.0, 0.0),
        "claw_3.R": (wave(2, 0.9, 5.0), 0.0, 0.0),
        "claw_1.L": (wave(2, 1.6, 4.0), 0.0, 0.0),
    }
    for side, sign in (("L", 1), ("R", -1)):
        pose[f"wing_arm.{side}"] = (wave(1, 1.0, 1.5), 0.0, sign * wave(1, 1.4, 1.5))
        pose[f"wing_finger_2.{side}"] = (wave(2, 1.1 + (1.0 if side == "R" else 0.0), 2.5), 0.0, 0.0)
        pose[f"wing_finger_3.{side}"] = (wave(1, 2.6, 3.5), 0.0, sign * wave(2, 0.4, 2.0))
    return pose

# Real-time effect cues per clip, in clip frames (24 fps, first frame 1), using the cue
# types the game already draws (see vanguard_model_v2.py). The game maps each gameplay
# phase onto these clips' frame ranges (src/view/fighter3d/clipMapping.ts).
FX_EVENTS: Dict[str, List[Dict[str, object]]] = {
    "idle": [],
    "glide": [{"type": "trail", "start": 1, "end": 48}],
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
        {"type": "charge", "start": 6, "end": 18},
        {"type": "lift", "start": 8, "end": 18},
        {"type": "thrust", "start": 18, "end": 23},
        {"type": "impact", "frame": 20},
        {"type": "exposed", "start": 24, "end": 46},
    ],
    "dash": [{"type": "boost", "start": 2, "end": 10}, {"type": "trail", "start": 3, "end": 12}, {"type": "exposed", "start": 16, "end": 26}],
    "parry": [{"type": "shield", "start": 2, "end": 24}, {"type": "flare", "frame": 6}],
    "break": [{"type": "shatter", "frame": 3}, {"type": "exposed", "start": 4, "end": 20}],
    "helpless": [{"type": "tumble", "start": 1, "end": 48}, {"type": "exposed", "start": 1, "end": 48}],
    "dunked": [{"type": "slam", "frame": 2}, {"type": "exposed", "start": 1, "end": 17}],
    "recover": [{"type": "exposed", "start": 1, "end": 3}, {"type": "unfurl", "frame": 4}, {"type": "trail", "start": 5, "end": 14}],
    "wing_cycle": [],
}
CHECK_PAIRS: Tuple[Tuple[str, str], ...] = (
    ("wing.L", "wing.R"),
    ("wing.L", "head"),
    ("wing.R", "head"),
    ("wing.R", "pauldron"),
    ("wing.L", "arm.L"),
    ("wing.R", "arm.R"),
    ("wing.L", "leg.L"),
    ("wing.R", "leg.R"),
    ("claw.L", "leg.L"),
    ("claw.R", "leg.R"),
    ("claw.L", "head"),
    ("claw.R", "head"),
    ("claw.L", "torso"),
    ("claw.R", "torso"),
    ("arm.L", "head"),
    ("arm.R", "head"),
    ("leg.L", "leg.R"),
)


# --- Body poses (wings are added by aim) --------------------------------------------

def body(base: Pose, overrides: Pose) -> Pose:
    return merged(base, overrides)


def claws(side: str, curl: float, spread: float = 0.0) -> Pose:
    """Curl (+X) and fan (Z) a hand's four claws."""
    sign = 1 if side == "L" else -1
    return {f"claw_{i + 1}.{side}": (curl, 0.0, sign * spread * (i - 1.5)) for i in range(4)}


# Rake: the right claw drops low behind the hip, then tears up and forward through the
# target and on over the shoulder.
RAKE_LOAD = body(HUNCH_BODY, {
    "hips": (20.0, -8.0, 0.0), "spine": (10.0, -8.0, 0.0), "chest": (6.0, -16.0, 0.0), "head": (-60.0, 20.0, 0.0),
    "upper_arm.R": (-42.0, 0.0, -14.0), "forearm.R": (34.0, 0.0, 0.0), "hand.R": (-16.0, 0.0, 0.0), **claws("R", 22.0, 6.0),
    "upper_arm.L": (40.0, 0.0, 18.0), "forearm.L": (30.0, 0.0, 0.0),
    "_loc": (0.0, 0.03, -0.02),
})
RAKE_SWING = body(RAKE_LOAD, {
    "chest": (8.0, -2.0, 0.0), "spine": (12.0, -2.0, 0.0), "head": (-62.0, 6.0, 0.0),
    "upper_arm.R": (30.0, 0.0, -10.0), "forearm.R": (36.0, 0.0, 0.0), "hand.R": (-6.0, 0.0, 0.0), **claws("R", 10.0, 8.0),
    "_loc": (0.0, -0.01, 0.0),
})
RAKE_THROUGH = body(RAKE_LOAD, {
    "hips": (26.0, 6.0, 0.0), "spine": (14.0, 6.0, 0.0), "chest": (10.0, 14.0, 0.0), "head": (-66.0, -14.0, 0.0),
    "upper_arm.R": (92.0, 0.0, -12.0), "forearm.R": (10.0, 0.0, 0.0), "hand.R": (-8.0, 0.0, 0.0), **claws("R", 0.0, 10.0),
    "upper_arm.L": (10.0, 0.0, 24.0), "forearm.L": (40.0, 0.0, 0.0),
    "_loc": (0.0, -0.06, 0.02),
})
RAKE_FOLLOW = body(RAKE_THROUGH, {
    "chest": (6.0, 22.0, 0.0), "head": (-64.0, -18.0, 0.0),
    "upper_arm.R": (136.0, 0.0, -20.0), "forearm.R": (26.0, 0.0, 0.0), "hand.R": (8.0, 0.0, 0.0), **claws("R", 28.0, 6.0),
    "_loc": (0.0, -0.08, 0.04),
})
# Recovery turns straight into the chase: leaning after the launched opponent.
CHASE = body(HUNCH_BODY, {
    "hips": (36.0, 0.0, 0.0), "spine": (14.0, 0.0, 0.0), "chest": (10.0, 6.0, 0.0), "head": (-72.0, -4.0, 0.0),
    "upper_arm.R": (56.0, 0.0, -14.0), "forearm.R": (30.0, 0.0, 0.0), "upper_arm.L": (20.0, 0.0, 16.0),
    "thigh.L": (-60.0, 0.0, 4.0), "thigh.R": (-70.0, 0.0, -3.0),
    "_loc": (0.0, -0.04, 0.02),
})

# Pounce: wings flare and lift it over the target, jaw parting, claws raised; then the
# wings snap shut and it dives, both claws driven down together.
DUNK_DIP = body(HUNCH_BODY, {"hips": (32.0, 0.0, 0.0), "spine": (16.0, 0.0, 0.0), "thigh.L": (-30.0, 0.0, 4.0), "thigh.R": (-40.0, 0.0, -3.0), "shin.L": (-60.0, 0.0, 0.0), "shin.R": (-50.0, 0.0, 0.0), "_loc": (0.0, 0.0, -0.05)})
DUNK_RISE = body(HUNCH_BODY, {
    "hips": (10.0, 0.0, 0.0), "spine": (4.0, 0.0, 0.0), "chest": (-4.0, 0.0, 0.0), "neck": (18.0, 0.0, 0.0), "head": (-24.0, 0.0, 0.0), "jaw": (-18.0, 0.0, 0.0),
    **both({"upper_arm": (140.0, 0.0, 16.0), "forearm": (24.0, 0.0, 0.0), "hand": (10.0, 0.0, 0.0)}), **claws("L", 14.0, 8.0), **claws("R", 14.0, 8.0),
    "thigh.L": (-24.0, 0.0, 4.0), "thigh.R": (-36.0, 0.0, -3.0), "shin.L": (-56.0, 0.0, 0.0), "shin.R": (-44.0, 0.0, 0.0),
    "_loc": (0.0, 0.02, 0.12),
})
DUNK_APEX = body(DUNK_RISE, {
    "chest": (-10.0, 0.0, 0.0), "head": (-10.0, 0.0, 0.0), "jaw": (-30.0, 0.0, 0.0),
    **both({"upper_arm": (166.0, 0.0, 10.0), "forearm": (30.0, 0.0, 0.0)}),
    "_loc": (0.0, 0.03, 0.16),
})
DUNK_FOLD = body(HUNCH_BODY, {
    "hips": (45.0, 0.0, 0.0), "spine": (14.0, 0.0, 0.0), "chest": (6.0, 0.0, 0.0), "neck": (10.0, 0.0, 0.0), "head": (-30.0, 0.0, 0.0), "jaw": (-30.0, 0.0, 0.0),
    **both({"upper_arm": (144.0, 0.0, 10.0), "forearm": (16.0, 0.0, 0.0), "hand": (0.0, 0.0, 0.0)}), **claws("L", 4.0, 4.0), **claws("R", 4.0, 4.0),
    "thigh.L": (-70.0, 0.0, 4.0), "thigh.R": (-76.0, 0.0, -3.0), "shin.L": (-16.0, 0.0, 0.0), "shin.R": (-12.0, 0.0, 0.0),
    "_loc": (0.0, -0.02, 0.08),
})
DUNK_STRIKE = body(DUNK_FOLD, {
    "hips": (37.0, 0.0, 0.0), "spine": (16.0, 0.0, 0.0), "head": (-26.0, 0.0, 0.0), "jaw": (-22.0, 0.0, 0.0),
    **both({"upper_arm": (99.0, 0.0, 6.0), "forearm": (2.0, 0.0, 0.0), "hand": (-4.0, 0.0, 0.0)}), "upper_arm.L": (95.0, 0.0, 9.0), **claws("L", 0.0, 3.0), **claws("R", 0.0, 3.0),
    "_loc": (0.0, -0.03, -0.06),
})
DUNK_RECOIL = body(DUNK_STRIKE, {"hips": (43.0, 0.0, 0.0), **both({"upper_arm": (92.0, 0.0, 8.0), "forearm": (16.0, 0.0, 0.0)}), "jaw": (-8.0, 0.0, 0.0), "_loc": (0.0, -0.02, -0.02)})
DUNK_TUMBLE = body(HUNCH_BODY, {"hips": (46.0, 0.0, 6.0), "chest": (4.0, 10.0, 0.0), **both({"upper_arm": (40.0, 0.0, 40.0), "forearm": (30.0, 0.0, 0.0)}), "_loc": (0.0, 0.0, 0.02)})

# Pressure Dash: head down, claws swept back, a straight dart; then the wings flare as
# airbrakes and the claws open toward the opponent without striking.
DART_COIL = body(HUNCH_BODY, {
    "hips": (44.0, 0.0, 0.0), "spine": (12.0, 0.0, 0.0), "chest": (8.0, 0.0, 0.0), "neck": (16.0, 0.0, 0.0), "head": (-44.0, 0.0, 0.0),
    # With the body pitched over, arms hanging along it already sweep back to the feet;
    # swinging them further back would drive them into the shut wings.
    **both({"upper_arm": (4.0, 0.0, 6.0), "forearm": (16.0, 0.0, 0.0), "hand": (-10.0, 0.0, 0.0)}), **claws("L", 4.0), **claws("R", 4.0),
    "thigh.L": (-56.0, 0.0, 2.0), "thigh.R": (-62.0, 0.0, -2.0), "shin.L": (-20.0, 0.0, 0.0), "shin.R": (-16.0, 0.0, 0.0),
    "_loc": (0.0, 0.03, 0.0),
})
DART = body(DART_COIL, {
    "hips": (68.0, 0.0, 0.0), "spine": (8.0, 0.0, 0.0), "chest": (4.0, 0.0, 0.0), "neck": (8.0, 0.0, 0.0), "head": (-52.0, 0.0, 0.0),
    **both({"upper_arm": (8.0, 0.0, 4.0), "forearm": (8.0, 0.0, 0.0)}),
    "thigh.L": (-74.0, 0.0, 2.0), "thigh.R": (-78.0, 0.0, -2.0), "shin.L": (-8.0, 0.0, 0.0), "shin.R": (-6.0, 0.0, 0.0), "foot.L": (-50.0, 0.0, 0.0), "foot.R": (-50.0, 0.0, 0.0),
    "_loc": (0.0, -0.04, 0.0),
})
BRAKE = body(HUNCH_BODY, {
    "hips": (4.0, 0.0, 0.0), "spine": (2.0, 0.0, 0.0), "chest": (-8.0, 0.0, 0.0), "neck": (20.0, 0.0, 0.0), "head": (-30.0, 0.0, 0.0), "jaw": (-10.0, 0.0, 0.0),
    **both({"upper_arm": (70.0, 0.0, 32.0), "forearm": (22.0, 0.0, 0.0), "hand": (-10.0, 0.0, 0.0)}), **claws("L", -6.0, 12.0), **claws("R", -6.0, 12.0),
    "thigh.L": (14.0, 0.0, 6.0), "thigh.R": (4.0, 0.0, -6.0), "shin.L": (-50.0, 0.0, 0.0), "shin.R": (-40.0, 0.0, 0.0),
    "_loc": (0.0, 0.05, 0.03),
})

# Parry: claws snap up crossed in front of the skull while the wings flare wide behind,
# a threat display; the long recovery lowers the arms slowly.
GUARD_CROSS = body(HUNCH_BODY, {
    "hips": (16.0, 0.0, 0.0), "spine": (12.0, 0.0, 0.0), "chest": (-4.0, 0.0, 0.0), "neck": (16.0, 0.0, 0.0), "head": (-36.0, 0.0, 0.0), "jaw": (-12.0, 0.0, 0.0),
    "upper_arm.L": (96.0, 0.0, -22.0), "forearm.L": (72.0, 0.0, 0.0), "hand.L": (14.0, 0.0, 0.0),
    "upper_arm.R": (90.0, 0.0, 26.0), "forearm.R": (70.0, 0.0, 0.0), "hand.R": (14.0, 0.0, 0.0),
    **claws("L", 6.0, 8.0), **claws("R", 6.0, 8.0),
    "_loc": (0.0, 0.03, 0.02),
})
GUARD_SETTLE = add_pose(GUARD_CROSS, {"chest": (2.0, 0.0, 0.0), "upper_arm.L": (-4.0, 0.0, 0.0), "upper_arm.R": (-4.0, 0.0, 0.0)})

# Break: heat blows out of every crack, then a flat spin with the wings flared and a long
# stagger.
BLOWOUT = body(HUNCH_BODY, {
    "hips": (6.0, 0.0, 0.0), "spine": (-4.0, 0.0, 0.0), "chest": (-14.0, 0.0, 0.0), "neck": (-6.0, 0.0, 0.0), "head": (-30.0, 0.0, 0.0), "jaw": (-26.0, 0.0, 0.0),
    **both({"upper_arm": (40.0, 0.0, 70.0), "forearm": (16.0, 0.0, 0.0)}), **claws("L", -8.0, 14.0), **claws("R", -8.0, 14.0),
    "thigh.L": (-20.0, 0.0, 14.0), "thigh.R": (-30.0, 0.0, -14.0),
})
STAGGER = body(HUNCH_BODY, {
    "hips": (34.0, 0.0, 4.0), "spine": (18.0, 0.0, 0.0), "chest": (12.0, 0.0, 0.0), "neck": (26.0, 0.0, 0.0), "head": (-36.0, 0.0, -8.0),
    **both({"upper_arm": (10.0, 0.0, 6.0), "forearm": (10.0, 0.0, 0.0)}),
    "_loc": (0.0, 0.0, -0.03),
})

# Launched: limp and tumbling end over end, wings trailing like torn rags, arms whipping.
TUMBLE_SPLAY = body(HUNCH_BODY, {
    "hips": (0.0, 0.0, 0.0), "spine": (-8.0, 0.0, 0.0), "chest": (-10.0, 0.0, 0.0), "neck": (-10.0, 0.0, 0.0), "head": (-10.0, 0.0, 0.0), "jaw": (-20.0, 0.0, 0.0),
    "upper_arm.L": (120.0, 0.0, 40.0), "forearm.L": (20.0, 0.0, 0.0), "upper_arm.R": (-30.0, 0.0, -50.0), "forearm.R": (40.0, 0.0, 0.0),
    "thigh.L": (30.0, 0.0, 20.0), "shin.L": (-40.0, 0.0, 0.0), "thigh.R": (-40.0, 0.0, -16.0), "shin.R": (-20.0, 0.0, 0.0),
})
TUMBLE_FLAIL = body(HUNCH_BODY, {
    "hips": (0.0, 0.0, 0.0), "spine": (16.0, 0.0, 0.0), "chest": (14.0, 0.0, 0.0), "neck": (20.0, 0.0, 0.0), "head": (-20.0, 0.0, 0.0), "jaw": (-6.0, 0.0, 0.0),
    "upper_arm.L": (-40.0, 0.0, 60.0), "forearm.L": (50.0, 0.0, 0.0), "upper_arm.R": (110.0, 0.0, -30.0), "forearm.R": (10.0, 0.0, 0.0),
    "thigh.L": (-50.0, 0.0, 10.0), "shin.L": (-70.0, 0.0, 0.0), "thigh.R": (40.0, 0.0, -24.0), "shin.R": (-50.0, 0.0, 0.0),
})

# Dunked: jackknifed by the impact, wings flung, then curled tight; recover cracks the
# wings open and rights it.
DUNKED_HIT = body(HUNCH_BODY, {
    "hips": (58.0, 0.0, 0.0), "spine": (22.0, 0.0, 0.0), "chest": (16.0, 0.0, 0.0), "neck": (30.0, 0.0, 0.0), "head": (-10.0, 0.0, 0.0), "jaw": (-20.0, 0.0, 0.0),
    **both({"upper_arm": (150.0, 0.0, 30.0), "forearm": (10.0, 0.0, 0.0)}),
    "thigh.L": (50.0, 0.0, 10.0), "thigh.R": (40.0, 0.0, -10.0), "shin.L": (-20.0, 0.0, 0.0), "shin.R": (-30.0, 0.0, 0.0),
    "_loc": (0.0, 0.0, -0.05),
})
CRUMPLED = body(HUNCH_BODY, {
    "hips": (44.0, 0.0, 0.0), "spine": (26.0, 0.0, 0.0), "chest": (20.0, 0.0, 0.0), "neck": (26.0, 0.0, 0.0), "head": (0.0, 0.0, 0.0), "jaw": (0.0, 0.0, 0.0),
    **both({"upper_arm": (60.0, 0.0, -16.0), "forearm": (110.0, 0.0, 0.0), "hand": (20.0, 0.0, 0.0)}), **claws("L", 30.0), **claws("R", 30.0),
    "thigh.L": (70.0, 0.0, 6.0), "thigh.R": (64.0, 0.0, -6.0), "shin.L": (-120.0, 0.0, 0.0), "shin.R": (-110.0, 0.0, 0.0),
})
UNFURL = body(HUNCH_BODY, {
    "hips": (-8.0, 0.0, 0.0), "spine": (-6.0, 0.0, 0.0), "chest": (-10.0, 0.0, 0.0), "neck": (6.0, 0.0, 0.0), "head": (-30.0, 0.0, 0.0), "jaw": (-16.0, 0.0, 0.0),
    **both({"upper_arm": (40.0, 0.0, 60.0), "forearm": (20.0, 0.0, 0.0)}), **claws("L", -6.0, 12.0), **claws("R", -6.0, 12.0),
    "thigh.L": (-20.0, 0.0, 10.0), "thigh.R": (-34.0, 0.0, -10.0),
    "_loc": (0.0, 0.0, 0.04),
})

# Dunked, as played in game (src/view/fighter3d/dunkMotion.ts): the blow lands in the
# gut and drives it back down the well. The gut leads; the skull, claws, legs and wings
# are all thrown forward at the dunker, a V opening toward the blow, jaw gaping, flailing
# as it falls, then it tucks. Recover: the wings crack open, it climbs back out on its
# thrusters upright and stretched, then sinks back into the hunch.
GUT_HIT = body(HUNCH_BODY, {
    "hips": (6.0, 0.0, 0.0), "spine": (24.0, 0.0, 0.0), "chest": (18.0, 0.0, 0.0), "neck": (16.0, 0.0, 0.0), "head": (-10.0, 0.0, 0.0), "jaw": (-30.0, 0.0, 0.0),
    "upper_arm.L": (100.0, 0.0, 22.0), "forearm.L": (10.0, 0.0, 0.0), "hand.L": (-10.0, 0.0, 0.0),
    "upper_arm.R": (88.0, 0.0, -4.0), "forearm.R": (16.0, 0.0, 0.0), "hand.R": (-10.0, 0.0, 0.0),
    **claws("L", -10.0, 18.0), **claws("R", -10.0, 18.0),
    "thigh.L": (98.0, 0.0, 12.0), "shin.L": (-8.0, 0.0, 0.0), "foot.L": (-20.0, 0.0, 0.0),
    "thigh.R": (90.0, 0.0, -10.0), "shin.R": (-20.0, 0.0, 0.0), "foot.R": (-24.0, 0.0, 0.0),
    "_loc": (0.0, 0.0, -0.08),
})
GUT_HIT_PEAK = add_pose(GUT_HIT, {
    "spine": (6.0, 0.0, 0.0), "head": (8.0, 0.0, 0.0), "jaw": (-6.0, 0.0, 0.0),
    "upper_arm.L": (12.0, 0.0, 6.0), "upper_arm.R": (12.0, 0.0, 2.0),
    "thigh.L": (10.0, 0.0, 4.0), "thigh.R": (12.0, 0.0, -4.0),
})
GUT_FLAIL_A = add_pose(GUT_HIT, {
    "upper_arm.L": (22.0, 0.0, 10.0), "forearm.L": (-8.0, 0.0, 0.0), "upper_arm.R": (-4.0, 0.0, 8.0),
    "thigh.L": (-16.0, 0.0, 0.0), "shin.L": (-18.0, 0.0, 0.0), "thigh.R": (14.0, 0.0, 0.0),
    "head": (-8.0, 6.0, 4.0), "jaw": (8.0, 0.0, 0.0),
})
GUT_FLAIL_B = add_pose(GUT_HIT, {
    "upper_arm.L": (-12.0, 0.0, -8.0), "upper_arm.R": (18.0, 0.0, 2.0), "forearm.R": (-8.0, 0.0, 0.0),
    "thigh.L": (12.0, 0.0, 0.0), "thigh.R": (-16.0, 0.0, 0.0), "shin.R": (-16.0, 0.0, 0.0),
    "head": (6.0, -6.0, -4.0), "jaw": (-6.0, 0.0, 0.0),
})
CLIMB = body(HUNCH_BODY, {
    "hips": (-4.0, 0.0, 0.0), "spine": (-6.0, 0.0, 0.0), "chest": (-8.0, 0.0, 0.0), "neck": (12.0, 0.0, 0.0), "head": (-44.0, 0.0, 0.0), "jaw": (-6.0, 0.0, 0.0),
    "upper_arm.L": (-26.0, 0.0, 24.0), "forearm.L": (30.0, 0.0, 0.0), "upper_arm.R": (-20.0, 0.0, -24.0), "forearm.R": (34.0, 0.0, 0.0),
    **claws("L", 20.0), **claws("R", 20.0),
    "thigh.L": (-8.0, 0.0, 4.0), "shin.L": (-14.0, 0.0, 0.0), "foot.L": (-52.0, 0.0, 0.0),
    "thigh.R": (-12.0, 0.0, -4.0), "shin.R": (-10.0, 0.0, 0.0), "foot.R": (-54.0, 0.0, 0.0),
    "_loc": (0.0, 0.0, 0.05),
})
# Directional movement, blended in game by the direction it is moving relative to its
# facing (src/view/fighter3d/riggedFighter.ts), so every heading reads at a glance:
#   forward: hunched low into a dart, legs trailing, wings half open behind;
#   back:    leaning away with the skull still level on the enemy, claws raised in a
#            raking guard, legs swung forward, wings beating forward to shove it back;
#   up:      stretched, legs trailing straight, wings flapping down hard to climb;
#   down:    knees tucked, wings held high as it drops.
MOVE_FORWARD = body(HUNCH_BODY, {
    "hips": (40.0, 0.0, 0.0), "neck": (40.0, 0.0, 0.0), "head": (-86.0, 0.0, 0.0),
    **both({"upper_arm": (-8.0, 0.0, 12.0), "forearm": (40.0, 0.0, 0.0)}),
    "thigh.L": (-50.0, 0.0, 4.0), "shin.L": (-34.0, 0.0, 0.0), "foot.L": (-44.0, 0.0, 0.0),
    "thigh.R": (-58.0, 0.0, -3.0), "shin.R": (-26.0, 0.0, 0.0), "foot.R": (-46.0, 0.0, 0.0),
})
MOVE_BACK = body(HUNCH_BODY, {
    "hips": (-12.0, 0.0, 0.0), "spine": (-6.0, 0.0, 0.0), "chest": (0.0, 0.0, 0.0), "neck": (44.0, 0.0, 0.0), "head": (-50.0, 0.0, 0.0), "jaw": (-10.0, 0.0, 0.0),
    "upper_arm.L": (72.0, 0.0, 16.0), "forearm.L": (46.0, 0.0, 0.0), "upper_arm.R": (64.0, 0.0, -12.0), "forearm.R": (52.0, 0.0, 0.0),
    **claws("L", 24.0, 10.0), **claws("R", 24.0, 10.0),
    "thigh.L": (52.0, 0.0, 6.0), "shin.L": (-50.0, 0.0, 0.0), "foot.L": (6.0, 0.0, 0.0),
    "thigh.R": (42.0, 0.0, -6.0), "shin.R": (-58.0, 0.0, 0.0), "foot.R": (2.0, 0.0, 0.0),
})
MOVE_UP = body(HUNCH_BODY, {
    "hips": (12.0, 0.0, 0.0), "spine": (2.0, 0.0, 0.0), "neck": (30.0, 0.0, 0.0), "head": (-62.0, 0.0, 0.0),
    **both({"upper_arm": (8.0, 0.0, 28.0), "forearm": (30.0, 0.0, 0.0)}),
    "thigh.L": (-10.0, 0.0, 3.0), "shin.L": (-16.0, 0.0, 0.0), "foot.L": (-52.0, 0.0, 0.0),
    "thigh.R": (-16.0, 0.0, -3.0), "shin.R": (-12.0, 0.0, 0.0), "foot.R": (-54.0, 0.0, 0.0),
    "_loc": (0.0, 0.0, 0.03),
})
MOVE_DOWN = body(HUNCH_BODY, {
    "hips": (30.0, 0.0, 0.0), "spine": (22.0, 0.0, 0.0), "neck": (30.0, 0.0, 0.0), "head": (-80.0, 0.0, 0.0),
    **both({"upper_arm": (30.0, 0.0, 24.0), "forearm": (50.0, 0.0, 0.0)}),
    "thigh.L": (30.0, 0.0, 4.0), "shin.L": (-90.0, 0.0, 0.0), "foot.L": (-30.0, 0.0, 0.0),
    "thigh.R": (20.0, 0.0, -4.0), "shin.R": (-84.0, 0.0, 0.0), "foot.R": (-30.0, 0.0, 0.0),
    "_loc": (0.0, 0.0, -0.03),
})

# Wings thrown forward and up by the fall, and a second set out of step for the flail.
WING_FLUNG_AIMS: Dict[str, Vec3] = {
    "wing_arm": (0.60, 0.25, 0.76),
    "wing_fore": (0.80, -0.45, 0.40),
    "wing_finger_1": (0.75, -0.55, 0.36),
    "wing_finger_2": (0.70, -0.60, -0.10),
    "wing_finger_3": (0.45, -0.45, -0.77),
}
WING_FLUNG_B_AIMS: Dict[str, Vec3] = {
    "wing_arm": (0.66, 0.30, 0.69),
    "wing_fore": (0.86, -0.30, 0.42),
    "wing_finger_1": (0.82, -0.40, 0.40),
    "wing_finger_2": (0.80, -0.45, -0.05),
    "wing_finger_3": (0.55, -0.35, -0.76),
}

# Glide (workshop only): spread and soaring with one slow, heavy beat per loop.
GLIDE_BODY = body(HUNCH_BODY, {
    "hips": (52.0, 0.0, 0.0), "spine": (8.0, 0.0, 0.0), "chest": (4.0, 0.0, 0.0), "neck": (10.0, 0.0, 0.0), "head": (-56.0, 0.0, 0.0),
    **both({"upper_arm": (24.0, 0.0, 8.0), "forearm": (46.0, 0.0, 0.0), "hand": (10.0, 0.0, 0.0)}),
    "thigh.L": (-64.0, 0.0, 4.0), "thigh.R": (-70.0, 0.0, -4.0), "shin.L": (-18.0, 0.0, 0.0), "shin.R": (-14.0, 0.0, 0.0), "foot.L": (-40.0, 0.0, 0.0), "foot.R": (-40.0, 0.0, 0.0),
})
WING_DOWNSTROKE_AIMS: Dict[str, Vec3] = {
    "wing_arm": (0.75, 0.15, 0.05),
    "wing_fore": (0.78, -0.05, -0.62),
    "wing_finger_1": (0.60, -0.10, -0.79),
    "wing_finger_2": (0.42, 0.0, -0.91),
    "wing_finger_3": (0.18, 0.12, -0.98),
}
WING_UPSTROKE_AIMS: Dict[str, Vec3] = {
    "wing_arm": (0.50, 0.40, 0.77),
    "wing_fore": (0.60, 0.45, 0.66),
    "wing_finger_1": (0.70, 0.45, 0.55),
    "wing_finger_2": (0.70, 0.55, 0.20),
    "wing_finger_3": (0.45, 0.55, -0.70),
}
# Boost: wings snapped shut, claws swept back along the flanks, legs together.
BOOST_BODY = body(DART_COIL, {"hips": (56.0, 0.0, 0.0), **both({"upper_arm": (-38.0, 0.0, 8.0), "forearm": (12.0, 0.0, 0.0)}), "_loc": (0.0, 0.0, 0.0)})
BOOST_SHAKE_A = add_pose(BOOST_BODY, {"hips": (2.0, 0.0, 1.5), "shin.L": (5.0, 0.0, 0.0), "_loc": (0.0, 0.0, 0.02)})
BOOST_SHAKE_B = add_pose(BOOST_BODY, {"hips": (-1.5, 0.0, -1.0), "shin.R": (4.0, 0.0, 0.0), "_loc": (0.0, 0.0, -0.015)})

# Wing aims for the reactions: half open for the chase, and trailing like rags when limp.
WING_HALF_AIMS: Dict[str, Vec3] = {name: tuple((a + b) * 0.5 for a, b in zip(WING_CLOAK_AIMS[name], WING_FLARE_AIMS[name])) for name in WING_CLOAK_AIMS}
WING_TRAIL_AIMS: Dict[str, Vec3] = {
    "wing_arm": (0.35, 0.80, 0.48),
    "wing_fore": (0.45, 0.88, -0.15),
    "wing_finger_1": (0.40, 0.90, -0.17),
    "wing_finger_2": (0.30, 0.92, -0.25),
    "wing_finger_3": (0.15, 0.90, -0.40),
}


def build_clips() -> None:
    global HUNCH
    HUNCH = aim_pose(HUNCH_BODY, WING_CLOAK_AIMS)

    def wings(pose: Pose, aims: Dict[str, Vec3]) -> Pose:
        return aim_pose(pose, aims, HUNCH)

    shut, flare, half, trail = WING_SHUT_AIMS, WING_FLARE_AIMS, WING_HALF_AIMS, WING_TRAIL_AIMS
    glide = wings(GLIDE_BODY, WING_GLIDE_AIMS)
    rake_through = wings(RAKE_THROUGH, WING_CLOAK_AIMS)
    dunk_apex = wings(DUNK_APEX, flare)
    dunk_strike = wings(DUNK_STRIKE, shut)
    dart = wings(DART, shut)
    brake = wings(BRAKE, flare)
    guard = wings(GUARD_CROSS, flare)
    crumpled = wings(CRUMPLED, shut)
    KEY_POSES.update(
        {
            "hunch": HUNCH,
            "cloak": aim_pose({}, WING_CLOAK_AIMS),
            "shut": aim_pose({}, shut, HUNCH),
            "flare": aim_pose({}, flare, HUNCH),
            "glide": glide,
            "rake_through": rake_through,
            "dunk_apex": dunk_apex,
            "dunk_strike": dunk_strike,
            "dart": dart,
            "brake": brake,
            "guard": guard,
        }
    )
    tumble = [wings(add_pose(TUMBLE_SPLAY if i % 2 == 0 else TUMBLE_FLAIL, {"hips": (90.0 * i, 0.0, 10.0 * math.sin(i * 1.7))}), trail) for i in range(5)]
    # Keep the two legs readable under the cloak. Flare, drive and then
    # gather the wing fingers instead of holding the same closed dart as boost.
    reach = wings(add_pose(MOVE_FORWARD, {
        "thigh.L": (34, 4, 10), "shin.L": (-29, 0, 0),
        "upper_arm.L": (26, 0, 5), "forearm.L": (14, 0, 0),
        "hips": (-6, 0, 0), "head": (6, 0, 0),
    }), WING_TRAIL_AIMS)
    push = wings(add_pose(MOVE_FORWARD, {
        "hips": (3, 0, 0), "thigh.L": (20, 0, 8), "shin.L": (-13, 0, 0),
        "upper_arm.L": (12, 0, 0), "_loc": (0, -.052, .02),
    }), half)
    withdraw = wings(add_pose(MOVE_BACK, {
        "thigh.L": (20, 0, 6), "shin.L": (12, 0, 0),
        "thigh.R": (-20, 0, -4), "shin.R": (-11, 0, 0),
    }), flare)
    recoil = wings(add_pose(MOVE_BACK, {
        "hips": (-7, 0, 0), "head": (5, 0, 0), "thigh.R": (-18, 0, -5),
        "upper_arm.L": (16, 0, 0), "_loc": (0, .04, .035),
    }), WING_FLUNG_AIMS)
    # An asymmetric knee and a faster power stroke distinguish the climb.
    rise = wings(add_pose(MOVE_UP, {"thigh.L": (27, 0, 8), "shin.L": (-24, 0, 0)}), WING_UPSTROKE_AIMS)
    climb = wings(add_pose(MOVE_UP, {
        "hips": (-6, 0, 0), "thigh.L": (12, 0, 0), "upper_arm.L": (-13, 0, 0),
        "_loc": (0, 0, .074),
    }), WING_DOWNSTROKE_AIMS)
    S.clips = (
        Clip("idle", 36, (Key(1, HUNCH), Key(37, HUNCH)), loop=True, notes="hunched hover in the cloak fold, ribs heaving, right claw cocked"),
        Clip(
            "glide",
            48,
            (Key(1, glide), Key(13, wings(add_pose(GLIDE_BODY, {"_loc": (0.0, 0.0, 0.03), "chest": (-4.0, 0.0, 0.0)}), WING_DOWNSTROKE_AIMS)), Key(25, wings(GLIDE_BODY, WING_UPSTROKE_AIMS)), Key(37, glide), Key(49, glide)),
            loop=True,
            hover=0.0,
            camera_elevation=22.0,
            notes="spread and soaring, one slow heavy wingbeat per loop",
        ),
        Clip(
            "boost",
            24,
            tuple(Key(1 + 6 * i, wings(b, shut)) for i, b in enumerate((BOOST_BODY, BOOST_SHAKE_A, BOOST_BODY, BOOST_SHAKE_B))) + (Key(25, wings(BOOST_BODY, shut)),),
            loop=True,
            hover=0.0,
            notes="wings snapped shut, claws swept back, buffeting at speed",
        ),
        Clip(
            "launch",
            32,
            (
                Key(1, HUNCH),
                Key(3, HUNCH),
                Key(6, wings(RAKE_LOAD, WING_CLOAK_AIMS)),
                Key(8, wings(RAKE_SWING, WING_CLOAK_AIMS)),
                Key(10, rake_through),
                Key(12, wings(RAKE_FOLLOW, half)),
                Key(16, wings(add_pose(RAKE_FOLLOW, {"chest": (-2.0, 0.0, 0.0)}), half)),
                Key(24, wings(CHASE, half)),
                Key(32, HUNCH),
            ),
            hover=0.3,
            snap=1.5,
            notes="right claw drops low behind the hip, rakes up and forward through the target, recovers into the chase",
        ),
        Clip(
            "dunk",
            48,
            (
                Key(1, HUNCH),
                Key(4, wings(DUNK_DIP, WING_CLOAK_AIMS)),
                Key(9, wings(DUNK_RISE, flare)),
                Key(15, dunk_apex),
                Key(18, wings(DUNK_FOLD, shut)),
                Key(20, dunk_strike),
                Key(22, wings(add_pose(DUNK_STRIKE, {"_loc": (0.0, 0.0, -0.02)}), shut)),
                Key(28, wings(DUNK_RECOIL, shut)),
                Key(34, wings(DUNK_TUMBLE, half)),
                Key(48, HUNCH),
            ),
            hover=0.2,
            snap=1.4,
            notes="wings flare and lift it, jaw gaping, then snap shut as it drives both claws forward and down",
        ),
        Clip(
            "dash",
            26,
            (
                Key(1, HUNCH),
                Key(3, wings(DART_COIL, shut)),
                Key(5, dart),
                Key(9, wings(add_pose(DART, {"_loc": (0.0, -0.02, 0.0)}), shut)),
                Key(12, brake),
                Key(16, wings(add_pose(BRAKE, {"chest": (-2.0, 0.0, 0.0)}), half)),
                Key(26, HUNCH),
            ),
            hover=0.2,
            snap=2.2,
            notes="Pressure Dash: head down and wings shut for a straight dart, then wings flare as airbrakes, claws open without striking",
        ),
        Clip(
            "parry",
            26,
            (Key(1, HUNCH), Key(3, guard), Key(6, wings(GUARD_SETTLE, flare)), Key(12, guard), Key(20, wings(GUARD_SETTLE, half)), Key(26, HUNCH)),
            hover=0.4,
            snap=1.6,
            notes="claws snap up crossed before the skull while the wings flare wide behind",
        ),
        Clip(
            "break",
            22,
            (
                Key(1, HUNCH),
                Key(3, wings(BLOWOUT, flare)),
                Key(8, wings(add_pose(BLOWOUT, {"hips": (0.0, 150.0, 0.0)}), flare), "linear"),
                Key(14, wings(add_pose(BLOWOUT, {"hips": (0.0, 360.0, 0.0)}), flare), "linear"),
                Key(22, wings(add_pose(STAGGER, {"hips": (0.0, 360.0, 0.0)}), half)),
            ),
            hover=0.2,
            snap=1.4,
            notes="heat blows out of every crack, a flat spin with the wings flared, then a stagger",
        ),
        # Directional movement loops (see MOVE_FORWARD).
        Clip("move_forward", 24, (Key(1, reach), Key(10, push), Key(15, push), Key(25, reach)), loop=True, hover=0.0, notes="moving toward the opponent: a low dart, wings half open behind"),
        Clip("move_back", 24, (Key(1, withdraw), Key(10, recoil), Key(25, withdraw)), loop=True, hover=0.0, notes="pulling away: leaning back, claws raised, wings beating forward to shove it back"),
        Clip("move_up", 24, (Key(1, rise), Key(9, climb), Key(12, climb), Key(25, rise)), loop=True, hover=0.0, notes="climbing: stretched, wings flapping down hard"),
        Clip("move_down", 24, (Key(1, wings(MOVE_DOWN, WING_UPSTROKE_AIMS)), Key(13, wings(add_pose(MOVE_DOWN, {"_loc": (0.0, 0.0, -0.015)}), flare)), Key(25, wings(MOVE_DOWN, WING_UPSTROKE_AIMS))), loop=True, hover=0.0, notes="dropping: knees tucked, wings held high"),
        Clip("helpless", 48, tuple(Key(1 + 12 * i, pose, "linear") for i, pose in enumerate(tumble)), loop=True, hover=0.0, notes="launched and tumbling end over end, wings trailing like torn rags"),
        # The dunk plays these at their own pace: dunked over the plunge, recover over the
        # climb (0.675 s each of the game's 1.35 s recovery). Reviewed from the dunk view,
        # turned toward the camera.
        Clip(
            "dunked",
            17,
            (
                Key(1, HUNCH),
                Key(2, wings(GUT_HIT, WING_FLUNG_AIMS), "out"),
                Key(4, wings(GUT_HIT_PEAK, WING_FLUNG_AIMS)),
                Key(7, wings(GUT_FLAIL_A, WING_FLUNG_B_AIMS)),
                Key(10, wings(GUT_FLAIL_B, WING_FLUNG_AIMS)),
                Key(13, wings(GUT_FLAIL_A, WING_FLUNG_B_AIMS)),
                Key(17, crumpled),
            ),
            hover=0.0,
            snap=1.4,
            camera_azimuth=-30.0,
            camera_elevation=22.0,
            notes="gut-punched down the well: folded around the blow, skull, claws, legs and wings thrown at the dunker, jaw gaping, flailing, then tucking",
        ),
        Clip(
            "recover",
            18,
            (
                Key(1, crumpled),
                Key(4, wings(UNFURL, flare), "out"),
                Key(8, wings(CLIMB, flare)),
                Key(13, wings(add_pose(CLIMB, {"spine": (4.0, 0.0, 0.0), "hips": (8.0, 0.0, 0.0), "_loc": (0.0, 0.0, -0.02)}), half)),
                Key(18, HUNCH),
            ),
            hover=0.4,
            camera_azimuth=-30.0,
            camera_elevation=22.0,
            notes="the wings crack open, the pinpoints relight, it climbs back out on its thrusters and sinks into the hunch",
        ),
        Clip(
            "wing_cycle",
            72,
            (Key(1, HUNCH), Key(12, wings(HUNCH_BODY, shut)), Key(24, wings(HUNCH_BODY, shut)), Key(40, wings(HUNCH_BODY, flare)), Key(56, wings(HUNCH_BODY, flare)), Key(72, HUNCH)),
            camera_azimuth=150.0,
            hover=0.6,
            notes="cloak -> shut -> flare -> cloak, seen from behind",
        ),
    )


# --------------------------------------------------------------------------------------
# Review renders
# --------------------------------------------------------------------------------------

GAME_VIEW = -62.0
TURNAROUND = (Shot("front", 0.0), Shot("three_quarter", -40.0), Shot("side", -90.0), Shot("back", 180.0))


def render_stills(camera: bpy.types.Object) -> None:
    apply_pose({})
    for shot in TURNAROUND:
        place_camera(camera, Shot(shot.name, shot.azimuth, 6.0, (0.0, 0.0, 1.05), 2.9))
        render_to(STILLS_DIR / f"turnaround_{shot.name}.png")
    for shot in (
        Shot("face_front", 0.0, 0.0, (0.0, -0.03, 1.72), None, 85.0, (800, 800), 1.0),
        Shot("face_three_quarter", -38.0, 4.0, (0.0, -0.03, 1.72), None, 85.0, (800, 800), 1.0),
        Shot("face_side", -90.0, 0.0, (0.0, 0.0, 1.73), None, 85.0, (800, 800), 1.0),
        Shot("bust_front", 0.0, 4.0, (0.0, 0.0, 1.36), 0.95, size=(900, 900)),
        Shot("bust_game", GAME_VIEW, 6.0, (0.0, 0.0, 1.36), 0.95, size=(900, 900)),
        Shot("hand_game", GAME_VIEW, 4.0, tuple(Vector(mirrored(JOINTS_LEFT["hand_tip"], -1)) + Vector((0.0, 0.0, -0.05))), 0.6, size=(700, 700)),
    ):
        place_camera(camera, shot)
        render_to(STILLS_DIR / f"{shot.name}.png")
    for state in ("hunch", "cloak", "shut", "flare", "glide", "rake_through", "dunk_strike", "brake", "guard"):
        apply_pose(KEY_POSES[state])
        for label, azimuth in (("game", GAME_VIEW), ("back", 160.0), ("front", -20.0)):
            place_camera(camera, Shot(label, azimuth, 8.0, (0.0, 0.0, 1.1), 3.2, size=(700, 700)))
            render_to(STILLS_DIR / f"state_{state}_{label}.png")
    apply_pose({})


def render_poses(camera: bpy.types.Object, names: Sequence[str] = ()) -> None:
    for name, pose in KEY_POSES.items():
        if names and name not in names:
            continue
        apply_pose(pose)
        for label, azimuth in (("game", GAME_VIEW), ("front", -20.0), ("back", 160.0)):
            place_camera(camera, Shot(label, azimuth, 8.0, (0.0, 0.0, 1.05), 3.4, size=(420, 420)))
            render_to(POSES_DIR / f"{name}_{label}.png")
    apply_pose({})


S.prefix = "DU"
S.asset_id = ASSET_ID
S.collection_name = "Duelist"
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
    build_character()
    if options["export"]:
        from duelist_detail import build_game_armour
        build_game_armour()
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
    if options["poses"]:
        render_poses(camera, options["pose_names"])
    if options["clips"] is not None:
        render_clips(camera, options["clips"])
    if options["export"]:
        export_glb()
    if options["save"]:
        bpy.ops.wm.save_as_mainfile(filepath=str(SOURCE_BLEND_PATH), compress=True)


main()
