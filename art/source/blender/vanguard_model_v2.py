"""Model, rig and animate Vanguard design v2 from one scripted Blender source.

Run with Blender 5.2.0 from the repository root:
  blender --background --factory-startup --python art/source/blender/vanguard_model_v2.py
  blender ... --python art/source/blender/vanguard_model_v2.py -- --stills --poses guard,wall
  blender ... --python art/source/blender/vanguard_model_v2.py -- --clips idle,parry --check

Then compose the review sheets and GIFs with the system Python (needs Pillow):
  python3 art/source/blender/vanguard_model_v2_review.py

Design changes from canon v1 (art/reference/vanguard/README.md), requested 2026-12-07/08:
- the single left-shoulder wing is a jointed wing with one tapered end plate.
  It drapes over the shoulder like a half cape, wraps forward over the left forearm to
  guard, extends forward as a wall, tucks back in a dive and spreads like a bird wing in
  flight;
- a sharper, more angular helmet with wide, bulging, sharp-cornered lens eyes;
- a lance between physical and energy: a sleek haft with energy conduits, two metal
  prongs and an energy blade. Launch and dunk are straight lance thrusts: the right hand
  follows an IK target that travels along the lance's own axis.

Construction: a continuous, smoothly weighted bodysuit (torso, arms, legs) carries rigid
armour plates, each skinned to one bone, so joints bend without gaps and the rig exports
cleanly to a skinned glTF for later cutscene or real-time use. The default look is cel
shaded (--style toon): banded key light, a hard highlight, a rim, and inverted-hull ink
outlines, all techniques that carry over to a real-time renderer. --style plain renders
the untextured review look. Nothing in this file is loaded by the game.
"""

from __future__ import annotations

import math
import sys
from pathlib import Path
from typing import Callable, Dict, List, Optional, Sequence, Tuple

import bpy
from mathutils import Euler, Matrix, Vector

sys.path.insert(0, str(Path(__file__).resolve().parent))
from gw_rig_common import (  # noqa: E402  (the shared module sits beside this script)
    BACK, FRONT, UP, BoneSpec, Clip, IkChain, Key, Pose, S, Sec, Shot, Vec2, Vec3,
    add_pose, apply_outlines, apply_pose, back_projector, bake_clip, bezier, bone_loft,
    build_materials, chain_loft, check_clipping, clear_scene, ease, evaluate, export_glb,
    front_projector, inset_polygon, loft, merged, mirror_outline, mirrored, mix_pose, oval,
    parse_args, place_camera, plate, pose_bone_world, render_clips, render_to, ring,
    part_from_data, sample_keys, sculpt_sphere, section_frame, setup_scene, shell_patch, side_projector,
    sweep, write_metrics,
)


ASSET_ID = "vanguard_model_v2"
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
GLB_PATH = REPO_ROOT / "apps" / "game-web" / "src" / "view" / "fighter3d" / "generated" / "vanguard-v2.glb"
FX_EVENTS_PATH = GLB_PATH.with_name("vanguard-v2.fx.json")




# --------------------------------------------------------------------------------------
# Materials
# --------------------------------------------------------------------------------------

PALETTE = {
    "armor": {"base": "#2c4276", "metallic": 0.25, "roughness": 0.36},
    "armor_dark": {"base": "#1c294d", "metallic": 0.15, "roughness": 0.45},
    "undersuit": {"base": "#0e1324", "metallic": 0.0, "roughness": 0.62},
    "glow": {"base": "#ffc23a", "emission": "#ffc23a", "strength": 4.0},
    "eye": {"base": "#ffb51f", "emission": "#ffb01a", "strength": 1.8, "roughness": 0.05},
    "trim": {"base": "#ffb020", "emission": "#ffb020", "strength": 1.0, "roughness": 0.45},
    "steel": {"base": "#aeb6c4", "metallic": 0.9, "roughness": 0.28},
    "steel_dark": {"base": "#3a4150", "metallic": 0.6, "roughness": 0.45},
    "energy": {"base": "#ffc04a", "emission": "#ffb02e", "strength": 3.2},
    "energy_halo": {"base": "#ff9a1a", "emission": "#ff9a1a", "strength": 2.0, "alpha": 0.35},
}



















# --------------------------------------------------------------------------------------
# Skeleton
# --------------------------------------------------------------------------------------

# Rest pose is a relaxed A-pose standing at the origin, facing -Y. Character left is +X.
# Vanguard never touches a floor in game; the standing rest pose exists only for modelling.
JOINTS_LEFT: Dict[str, Vec3] = {
    "clavicle": (0.04, 0.02, 1.50),
    "shoulder": (0.232, 0.025, 1.505),
    "elbow": (0.365, 0.045, 1.225),
    "wrist": (0.47, 0.01, 0.97),
    "hand_tip": (0.51, -0.005, 0.86),
    "hip": (0.11, 0.0, 0.97),
    "knee": (0.125, -0.02, 0.53),
    "ankle": (0.125, 0.025, 0.105),
    "toe": (0.125, -0.14, 0.03),
}
TORSO_JOINTS: Tuple[Vec3, ...] = ((0.0, 0.0, 0.88), (0.0, 0.0, 1.0), (0.0, 0.01, 1.14), (0.0, 0.0, 1.32), (0.0, 0.02, 1.565), (0.0, 0.01, 1.67))

# Wing hinge line: mount on top of the left shoulder, then three segments down the back.
WING_MOUNT: Vec3 = (0.16, 0.15, 1.55)
WING_POINTS: Tuple[Vec3, ...] = (
    (0.245, 0.20, 1.60),
    (0.33, 0.245, 1.19),
    (0.37, 0.26, 0.81),
    (0.385, 0.27, 0.53),
)
LANCE_DIRECTION = Vector((-0.12, -0.62, -0.78)).normalized()
# Blade tip, in metres from the grip along the lance.
LANCE_TIP_T = 1.46






def lance_grip() -> Vector:
    wrist = Vector(mirrored(JOINTS_LEFT["wrist"], -1))
    tip = Vector(mirrored(JOINTS_LEFT["hand_tip"], -1))
    return wrist.lerp(tip, 0.55) + Vector((0.006, 0.0, 0.0))


def wing_axes(index: int) -> Tuple[Vector, Vector, Vector, Vector]:
    """Hinge point, outward (u) axis, down-the-segment (v) axis and plate normal (back)."""
    a, b = Vector(WING_POINTS[index]), Vector(WING_POINTS[index + 1])
    v_axis = (b - a).normalized()
    normal = Vector(BACK) - v_axis * v_axis.dot(Vector(BACK))
    u_axis = normal.cross(v_axis).normalized()
    if u_axis.x < 0.0:
        u_axis = -u_axis
    return a, u_axis, v_axis, u_axis.cross(v_axis).normalized()


def bone_specs() -> List[BoneSpec]:
    specs = [
        BoneSpec("root", (0.0, 0.0, 0.0), (0.0, 0.0, 0.3), None, FRONT),
        BoneSpec("hips", TORSO_JOINTS[1], TORSO_JOINTS[2], "root", FRONT),
        BoneSpec("spine", TORSO_JOINTS[2], TORSO_JOINTS[3], "hips", FRONT),
        BoneSpec("chest", TORSO_JOINTS[3], TORSO_JOINTS[4], "spine", FRONT),
        BoneSpec("neck", TORSO_JOINTS[4], (0.0, 0.01, 1.635), "chest", FRONT),
        BoneSpec("head", (0.0, 0.01, 1.635), (0.0, 0.01, 1.87), "neck", FRONT),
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
    specs.append(BoneSpec("wing_root", WING_MOUNT, WING_POINTS[0], "chest", UP))
    parent = "wing_root"
    for index in range(3):
        name = f"wing_{index + 1}"
        specs.append(BoneSpec(name, WING_POINTS[index], WING_POINTS[index + 1], parent, FRONT))
        parent = name
    grip = lance_grip()
    specs.append(BoneSpec("lance", tuple(grip), tuple(grip + LANCE_DIRECTION * 0.3), "hand.R", UP))
    # Thrust controls: the right hand can follow an IK target so the lance travels in a
    # straight line along its own axis, with the elbow aimed at a pole behind the arm.
    right = {key: mirrored(value, -1) for key, value in JOINTS_LEFT.items()}
    specs.append(BoneSpec("hand_ik.R", right["wrist"], right["hand_tip"], None, FRONT))
    pole = Vector(right["elbow"]) + Vector((-0.25, 0.35, -0.05))
    specs.append(BoneSpec("elbow_pole.R", tuple(pole), tuple(pole + Vector((0.0, 0.0, 0.1))), "chest", FRONT))
    return specs


CONTROL_BONES = ("root", "hand_ik.R", "elbow_pole.R")


BONES: Dict[str, BoneSpec] = {spec.name: spec for spec in bone_specs()}


def build_rig() -> bpy.types.Object:
    data = bpy.data.armatures.new("VanguardRig")
    data.display_type = "STICK"
    rig = bpy.data.objects.new("VanguardRig", data)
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
    ik = rig.pose.bones["forearm.R"].constraints.new("IK")
    ik.name = "IK"
    ik.target = rig
    ik.subtarget = "hand_ik.R"
    ik.chain_count = 2
    ik.pole_target = rig
    ik.pole_subtarget = "elbow_pole.R"
    ik.use_stretch = False
    ik.influence = 0.0
    copy = rig.pose.bones["hand.R"].constraints.new("COPY_ROTATION")
    copy.name = "Copy Rotation"
    copy.target = rig
    copy.subtarget = "hand_ik.R"
    copy.influence = 0.0
    S.rig = rig
    return rig


def calibrate_pole() -> None:
    """Pick the IK pole angle whose elbow matches the FK elbow in the hover pose."""
    best = (1e9, 0.0)
    for angle in (-180.0, -135.0, -90.0, -45.0, 0.0, 45.0, 90.0, 135.0):
        S.rig.pose.bones["forearm.R"].constraints["IK"].pole_angle = math.radians(angle)
        fk_pose, _ = fk_hand_key(FLOAT_BASE)
        evaluate(merged(fk_pose, {"_ik": (0.0, 0.0, 0.0)}))
        fk_elbow = pose_bone_world("forearm.R").to_translation()
        evaluate(merged(fk_pose, {"_ik": (1.0, 0.0, 0.0)}))
        error = (pose_bone_world("forearm.R").to_translation() - fk_elbow).length
        best = min(best, (error, angle))
    S.rig.pose.bones["forearm.R"].constraints["IK"].pole_angle = math.radians(best[1])
    print(f"IK pole angle {best[1]} (elbow error {best[0]:.4f} m)")


# --------------------------------------------------------------------------------------
# Geometry helpers
# --------------------------------------------------------------------------------------


def group_for_bone(bone: str) -> str:
    """Body region used by the clipping check."""
    if bone == "wing_root":
        return "mount"
    if bone.startswith("wing"):
        return "wing"
    if bone in ("lance", "head"):
        return bone
    if bone in ("hips", "spine", "chest", "neck"):
        return "torso"
    side = bone[-1]
    if bone.startswith("hand.R"):
        return "hand.R"
    if bone.split(".")[0] in ("shoulder", "upper_arm", "forearm", "hand"):
        return f"arm.{side}"
    return f"leg.{side}"


























































# --------------------------------------------------------------------------------------
# Body
# --------------------------------------------------------------------------------------


def torso_section(z: float, w: float, d: float, **kwargs) -> Sec:
    # The torso chain is near-vertical from the crotch at z 0.88, so arc length ~ z - 0.88.
    return Sec(z - TORSO_JOINTS[0][2], w, d, **kwargs)


def build_torso() -> bpy.types.Object:
    torso = chain_loft(
        "torso",
        TORSO_JOINTS,
        ("hips", "hips", "spine", "chest", "neck"),
        [
            torso_section(0.895, 0.050, 0.060, fo=0.012),
            torso_section(0.94, 0.122, 0.096, fo=0.006),
            torso_section(1.00, 0.152, 0.108),
            torso_section(1.07, 0.146, 0.104),
            torso_section(1.14, 0.136, 0.100),
            torso_section(1.20, 0.135, 0.099, fo=0.004),
            torso_section(1.27, 0.156, 0.106, fo=0.006),
            torso_section(1.32, 0.176, 0.116, fo=0.008, p=2.3),
            torso_section(1.37, 0.208, 0.128, fo=0.012, p=2.5),
            torso_section(1.43, 0.226, 0.132, fo=0.012, p=2.7),
            torso_section(1.49, 0.232, 0.124, fo=0.004, p=2.9),
            torso_section(1.54, 0.200, 0.108, p=2.6),
            torso_section(1.575, 0.120, 0.084, fo=-0.004),
            torso_section(1.605, 0.070, 0.066),
            torso_section(1.67, 0.064, 0.062),
        ],
        "armor_dark",
        blends=(0.05, 0.06, 0.06, 0.04),
        group="torso",
    )
    chest_front = front_projector(torso)
    # Armour reads as domed, muscle-like cells with dark gaps between them (early concept art).
    pec_upper = [(0.018, 1.462), (0.07, 1.457), (0.135, 1.466), (0.19, 1.481), (0.213, 1.50), (0.199, 1.519), (0.13, 1.527), (0.06, 1.521), (0.016, 1.505)]
    pec_lower = [(0.016, 1.392), (0.06, 1.378), (0.115, 1.375), (0.165, 1.391), (0.197, 1.42), (0.19, 1.448), (0.13, 1.452), (0.06, 1.448), (0.016, 1.44)]
    for side, flip in (("L", False), ("R", True)):
        shape = mirror_outline if flip else list
        shell_patch(f"pec_upper.{side}", shape(pec_upper), chest_front, "armor", "chest", out=0.015, bulge=0.007)
        shell_patch(f"pec_lower.{side}", shape(pec_lower), chest_front, "armor", "chest", out=0.017, bulge=0.009)
    sternum = [(-0.006, 1.405), (0.0, 1.392), (0.006, 1.405), (0.005, 1.488), (0.0, 1.498), (-0.005, 1.488)]
    shell_patch("glow_sternum", sternum, chest_front, "glow", "chest", out=0.006, samples=16)
    slits = (
        [(0.112, 1.343), (0.162, 1.364), (0.164, 1.372), (0.112, 1.352)],
        [(0.118, 1.322), (0.158, 1.338), (0.159, 1.345), (0.118, 1.331)],
    )
    for side, flip in (("L", False), ("R", True)):
        for index, slit in enumerate(slits):
            pts = mirror_outline(slit) if flip else slit
            shell_patch(f"glow_flank_{index}.{side}", pts, chest_front, "glow", "chest", out=0.005, samples=12)
    for row, (z0, z1, x_outer) in enumerate(((1.278, 1.318, 0.092), (1.228, 1.268, 0.086), (1.178, 1.218, 0.080), (1.128, 1.168, 0.072))):
        cell = oval((0.5 * (0.010 + x_outer), 0.5 * (z0 + z1)), (1.0, 0.0), 0.5 * (x_outer - 0.010), 0.5 * (z1 - z0), squareness=3.2)
        shell_patch(f"abs_{row}.L", cell, chest_front, "armor", "spine", out=0.011, bulge=0.006)
        shell_patch(f"abs_{row}.R", mirror_outline(cell), chest_front, "armor", "spine", out=0.011, bulge=0.006)
    belt = [(-0.078, 1.07), (0.078, 1.07), (0.064, 0.985), (0.0, 0.922), (-0.064, 0.985)]
    shell_patch("pelvis_plate", belt, chest_front, "armor", "hips", out=0.012, bulge=0.004)
    iliac = oval((0.118, 1.062), (1.0, 0.45), 0.034, 0.018, squareness=2.6)
    oblique = (oval((-0.012, 1.268), (1.0, 0.18), 0.062, 0.020, squareness=2.6), oval((-0.016, 1.198), (1.0, 0.14), 0.058, 0.021, squareness=2.6))
    torso_back = back_projector(torso)
    scapula = [(0.02, 1.40), (0.10, 1.375), (0.165, 1.41), (0.18, 1.47), (0.16, 1.53), (0.07, 1.54), (0.02, 1.52)]
    lower_back = oval((0.075, 1.245), (0.0, 1.0), 0.058, 0.036, squareness=3.0)
    glute = [(0.012, 0.93), (0.12, 0.95), (0.135, 1.05), (0.012, 1.07)]
    for side, sign, flip in (("L", 1, False), ("R", -1, True)):
        shape = mirror_outline if flip else list
        shell_patch(f"iliac.{side}", shape(iliac), chest_front, "armor", "hips", out=0.011, bulge=0.004)
        flank = side_projector(torso, sign)
        for index, outline in enumerate(oblique):
            shell_patch(f"oblique_{index}.{side}", outline, flank, "armor", "spine", out=0.010, bulge=0.004)
        shell_patch(f"scapula.{side}", shape(scapula), torso_back, "armor", "chest", out=0.015, bulge=0.007)
        shell_patch(f"lower_back.{side}", shape(lower_back), torso_back, "armor", "spine", out=0.011, bulge=0.005)
        shell_patch(f"glute_plate.{side}", shape(glute), torso_back, "armor", "hips", out=0.012, bulge=0.005)
    # Vertebra segments down the spine between the back plates.
    for index in range(5):
        z = 1.20 + 0.034 * index
        vertebra = [(-0.020, z), (0.020, z), (0.024, z + 0.022), (0.0, z + 0.029), (-0.024, z + 0.022)]
        shell_patch(f"vertebra_{index}", vertebra, torso_back, "armor", "spine" if z < 1.32 else "chest", out=0.013, samples=14)
    loft(
        "collar",
        (0.0, 0.02, 1.545),
        (0.0, 0.012, 1.62),
        [Sec(0.0, 0.150, 0.100, p=2.4), Sec(0.45, 0.115, 0.095, p=2.4), Sec(1.0, 0.090, 0.083, p=2.4)],
        "armor",
        "chest",
        cap=0.0,
    )
    return torso


HEAD_CENTER: Vec3 = (0.0, 0.008, 1.748)
HEAD_RADII: Vec3 = (0.098, 0.115, 0.122)


def helmet_shape(x: float, y: float, z: float) -> Vec3:
    front = max(0.0, -y)
    # Recede the sides of the face so the centre line forms a hard keel.
    y += 0.62 * front * abs(x)
    # Forehead slopes back toward the crown.
    up = max(0.0, z)
    y += 0.22 * front * up * up
    # Jaw narrows toward a pointed chin that projects forward and down.
    low = max(0.0, -z)
    x *= 1.0 - 0.62 * low * (0.4 + 0.6 * front)
    y -= 0.36 * front * low**1.3
    z -= 0.30 * front * low * low
    # Lift the underside at the back so the neck clears it.
    if y > 0.0 and z < 0.0:
        z *= 1.0 - 0.35 * y
    # Brow overhang just above the eye line.
    brow = math.exp(-(((z - 0.16) / 0.10) ** 2))
    y -= 0.12 * front * brow * (1.0 - 0.5 * abs(x))
    return x, y, z


def head_outline(points: Sequence[Vec2]) -> List[Vec2]:
    """Face outlines are authored as (x, z above the head centre)."""
    return [(x, HEAD_CENTER[2] + z) for x, z in points]


def build_head() -> bpy.types.Object:
    helmet = sculpt_sphere("helmet", HEAD_CENTER, HEAD_RADII, "armor", "head", shape=helmet_shape, box=0.12, cuts=8)
    face = front_projector(helmet)
    # Wide, bulging lens eyes with hard corners: inner corner low, outer corner swept up.
    eye = head_outline([(0.010, -0.014), (0.028, -0.019), (0.048, -0.012), (0.060, 0.004), (0.065, 0.022), (0.048, 0.016), (0.028, 0.009), (0.010, -0.002)])
    brow = head_outline([(0.004, 0.004), (0.028, 0.013), (0.048, 0.020), (0.068, 0.027), (0.075, 0.039), (0.048, 0.032), (0.028, 0.027), (0.002, 0.018)])
    cheek = head_outline([(0.058, -0.016), (0.066, -0.022), (0.026, -0.088)])
    for side, flip in (("L", False), ("R", True)):
        shape = mirror_outline if flip else list
        shell_patch(f"eye.{side}", shape(eye), face, "eye", "head", out=0.002, inn=0.008, bulge=0.016, samples=24)
        shell_patch(f"brow.{side}", shape(brow), face, "armor", "head", out=0.010, samples=18)
        shell_patch(f"cheek_ridge.{side}", shape(cheek), face, "armor", "head", out=0.005, samples=12)

    cz = HEAD_CENTER[2]
    # A low keel down the crown; the horns carry the silhouette.
    crest = [(-0.08, 0.075), (-0.04, 0.115), (0.01, 0.148), (0.05, 0.150), (0.09, 0.118), (0.10, 0.085), (0.0, 0.065)]
    plate("crest", crest, (0.0, 0.0, cz), Vector((0.0, 1.0, 0.0)), Vector((0.0, 0.0, 1.0)), 0.022, "armor", "head", taper=("v", 0.35))
    # Two long horns in a V from the brow, sweeping up, out and back (early concept art).
    for side, sign in (("L", 1), ("R", -1)):
        path = bezier((0.034 * sign, -0.03, cz + 0.085), (0.075 * sign, 0.02, cz + 0.25), (0.135 * sign, 0.165, cz + 0.345), 10)
        sizes = [(0.027 * (1.0 - 0.9 * t) + 0.002, 0.018 * (1.0 - 0.9 * t) + 0.0015) for t in (i / 9 for i in range(10))]
        sweep(f"horn.{side}", path, sizes, "armor", "head", front_hint=(0.0, -1.0, 0.4), p=1.6, segments=10)
    fins = (
        ((0.086, 0.0, 0.03), 8.0, 0.018, [(-0.036, -0.008), (0.0, 0.016), (0.048, 0.04), (0.152, 0.112), (0.16, 0.10), (0.08, 0.0), (0.048, -0.028)]),
        ((0.09, 0.03, -0.02), 15.0, 0.014, [(-0.02, -0.005), (0.04, 0.015), (0.18, 0.04), (0.185, 0.028), (0.07, -0.025)]),
    )
    for side, sign in (("L", 1), ("R", -1)):
        for index, (base, tilt, thickness, outline) in enumerate(fins):
            angle = math.radians(tilt)
            plate(
                f"fin_{index}.{side}",
                outline,
                (base[0] * sign, base[1], cz + base[2]),
                Vector((0.0, 1.0, 0.0)),
                Vector((math.sin(angle) * sign, 0.0, math.cos(angle))),
                thickness,
                "armor",
                "head",
                taper=("u", 0.3),
            )
    return helmet


def pauldron_shape(x: float, y: float, z: float) -> Vec3:
    if z < -0.25:
        z = -0.25 + (z + 0.25) * 0.35
    return x, y, z


def wing_side_pauldron_shape(x: float, y: float, z: float) -> Vec3:
    """Flatter at the back and top, where the wing root sweeps past."""
    x, y, z = pauldron_shape(x, y, z)
    if y > 0.1:
        y = 0.1 + (y - 0.1) * 0.4
    if z > 0.45:
        z = 0.45 + (z - 0.45) * 0.6
    return x, y, z


def build_arm(side: str, sign: int) -> None:
    j = {key: Vector(mirrored(value, sign)) for key, value in JOINTS_LEFT.items()}
    shoulder, upper, fore, hand = f"shoulder.{side}", f"upper_arm.{side}", f"forearm.{side}", f"hand.{side}"
    wrist_end = j["wrist"] + (j["wrist"] - j["elbow"]).normalized() * 0.04
    arm = chain_loft(
        f"arm.{side}",
        (j["clavicle"], j["shoulder"], j["elbow"], j["wrist"], wrist_end),
        (shoulder, upper, fore, hand),
        [
            Sec(0.12, 0.074, 0.074),
            Sec(0.19, 0.082, 0.086),
            Sec(0.26, 0.086, 0.092, fo=0.008),
            Sec(0.34, 0.080, 0.088, fo=0.012),
            Sec(0.42, 0.070, 0.074),
            Sec(0.50, 0.062, 0.064),
            Sec(0.56, 0.070, 0.072, fo=-0.004),
            Sec(0.63, 0.072, 0.072),
            Sec(0.71, 0.062, 0.060),
            Sec(0.79, 0.048, 0.048),
            Sec(0.81, 0.044, 0.044),
        ],
        "armor_dark",
        blends=(0.06, 0.045, 0.02),
        group=f"arm.{side}",
    )
    # The wing side carries a slimmer pauldron so the wing root can sweep past it.
    pauldron_radii = (0.104, 0.112, 0.088) if sign < 0 else (0.092, 0.096, 0.080)
    pauldron = sculpt_sphere(
        f"pauldron.{side}",
        j["shoulder"] + Vector((0.032 * sign, 0.0 if sign > 0 else 0.004, 0.026 if sign > 0 else 0.03)),
        pauldron_radii,
        "armor",
        upper,
        shape=wing_side_pauldron_shape if sign > 0 else pauldron_shape,
        box=0.38,
        rotation=(0.0, -22.0 * sign, 0.0),
    )
    # Two arched lames layered over the pauldron's outer face, knight-style. Only on the
    # lance side: the wing root sweeps over the left pauldron.
    pauldron_side = side_projector(pauldron, sign)
    for index, (z_low, z_high, bow) in enumerate(((1.500, 1.524, 0.012), (1.536, 1.556, 0.014)) if sign < 0 else ()):
        lower = [(y, z_low + bow * (1.0 - (y / 0.075) ** 2)) for y in (-0.075 + 0.015 * k for k in range(11))]
        upper_edge = [(y, z_high + bow * (1.0 - (y / 0.075) ** 2)) for y, _ in reversed(lower)]
        shell_patch(f"pauldron_lame_{index}.{side}", lower + upper_edge, pauldron_side, "armor", upper, out=0.008, bulge=0.002, samples=24)
    upper_plate = [(-0.04, 1.43), (0.035, 1.43), (0.045, 1.34), (0.0, 1.29), (-0.04, 1.34)]
    shell_patch(f"upper_arm_plate.{side}", upper_plate, side_projector(arm, sign), "armor", upper, out=0.012, bulge=0.004)
    arm_axis = (j["elbow"].x - j["shoulder"].x, j["elbow"].z - j["shoulder"].z)
    muscle_centre = j["shoulder"].lerp(j["elbow"], 0.48)
    muscle = oval((muscle_centre.x, muscle_centre.z), arm_axis, 0.085, 0.04, taper=0.75)
    # The haft runs along the lance arm in the thrusts, so it carries no biceps lobe and
    # flatter cells; the camera sees this arm most, so it still gets them.
    lift = (0.012, 0.007) if sign > 0 else (0.006, 0.002)
    if sign > 0:
        shell_patch(f"bicep.{side}", muscle, front_projector(arm), "armor", upper, out=lift[0], bulge=lift[1])
    shell_patch(f"tricep.{side}", muscle, back_projector(arm), "armor", upper, out=lift[0], bulge=lift[1])
    sculpt_sphere(f"elbow_cap.{side}", j["elbow"] + Vector((0.012 * sign, 0.05, 0.0)), (0.048, 0.04, 0.058), "armor", fore, box=0.45, cuts=4)
    gauntlet = bone_loft(
        f"gauntlet.{side}",
        fore,
        [Sec(0.32, 0.074, 0.074, p=2.8), Sec(0.52, 0.084, 0.082, p=3.0), Sec(0.86, 0.076, 0.072, p=3.0), Sec(1.02, 0.068, 0.066, p=2.8)],
        "armor",
        cap=0.2,
    )
    # Segmented vambrace cells on the outer forearm.
    fore_axis = (j["wrist"].y - j["elbow"].y, j["wrist"].z - j["elbow"].z)
    # Raised cells on the wing arm. The lance arm's haft rests against its forearm in the
    # thrusts, so there near-flush dark seams on the outside split the gauntlet instead.
    for index, t in enumerate((0.48, 0.78)):
        centre = j["elbow"].lerp(j["wrist"], t)
        if sign > 0:
            cell = oval((centre.y, centre.z), fore_axis, 0.05, 0.035, squareness=2.8)
            shell_patch(f"vambrace_{index}.{side}", cell, side_projector(gauntlet, sign), "armor", fore, out=0.010, bulge=0.004)
            continue
        seam_centre = j["elbow"].lerp(j["wrist"], t + 0.14)
        across_side = (fore_axis[1], -fore_axis[0])
        shell_patch(f"vambrace_seam_{index}.{side}", oval((seam_centre.y, seam_centre.z), across_side, 0.05, 0.0045, squareness=4.0), side_projector(gauntlet, sign), "armor_dark", fore, out=0.0015, inn=0.004, samples=20)
    # A swept blade fin on the outer forearm, raking back past the elbow (early concept art).
    toward_elbow = (j["elbow"] - j["wrist"]).normalized()
    outward = Vector((sign, 0.0, 0.0)) * 0.6 + Vector((0.0, 1.0, 0.0)) * 0.8
    outward = (outward - toward_elbow * outward.dot(toward_elbow)).normalized()
    fin_origin = j["elbow"].lerp(j["wrist"], 0.32) + outward * 0.058
    fin = [(-0.11, -0.004), (0.02, -0.004), (0.11, 0.05), (0.0, 0.032), (-0.08, 0.012)]
    if sign > 0:
        plate(f"forearm_fin.{side}", fin, fin_origin, toward_elbow, outward, 0.012, "armor", fore, taper=("u", 0.3))
    bone_loft(
        f"fist.{side}",
        hand,
        [Sec(-0.06, 0.036, 0.052), Sec(0.30, 0.042, 0.064, p=2.6), Sec(0.72, 0.047, 0.066, p=2.8), Sec(1.0, 0.037, 0.056, p=2.6)],
        "armor_dark",
    )
    fist = S.parts[-1]
    knuckles = [(-0.05, j["wrist"].z - 0.035), (0.035, j["wrist"].z - 0.035), (0.03, j["hand_tip"].z + 0.012), (-0.045, j["hand_tip"].z + 0.012)]
    shell_patch(f"knuckle_guard.{side}", knuckles, side_projector(fist, sign), "armor", hand, out=0.008, samples=16)
    thumb_base = j["wrist"].lerp(j["hand_tip"], 0.3) + Vector((0.0, -0.055, 0.0))
    loft(
        f"thumb.{side}",
        thumb_base,
        thumb_base + Vector((0.012 * sign, -0.012, -0.05)),
        [Sec(0.0, 0.016, 0.018), Sec(0.6, 0.015, 0.016), Sec(1.0, 0.012, 0.013)],
        "armor_dark",
        hand,
    )


def build_leg(side: str, sign: int) -> None:
    j = {key: Vector(mirrored(value, sign)) for key, value in JOINTS_LEFT.items()}
    thigh, shin, foot = f"thigh.{side}", f"shin.{side}", f"foot.{side}"
    out = 0.008 * sign  # lateral axis is +X for both legs; push mass outward
    leg = chain_loft(
        f"leg.{side}",
        (Vector((0.10 * sign, 0.0, 1.07)), j["hip"], j["knee"], j["ankle"]),
        ("hips", thigh, shin),
        [
            Sec(0.02, 0.078, 0.088, so=out),
            Sec(0.10, 0.098, 0.110, fo=0.004, so=out),
            Sec(0.18, 0.108, 0.116, fo=0.012, so=out),
            Sec(0.30, 0.106, 0.110, fo=0.014, so=out),
            Sec(0.42, 0.090, 0.092, fo=0.006, so=out * 0.5),
            Sec(0.51, 0.074, 0.076),
            Sec(0.57, 0.070, 0.072),
            Sec(0.65, 0.078, 0.086, fo=-0.014),
            Sec(0.75, 0.074, 0.080, fo=-0.010),
            Sec(0.87, 0.062, 0.064),
            Sec(0.96, 0.058, 0.060),
        ],
        "armor_dark",
        blends=(0.07, 0.045),
        group=f"leg.{side}",
    )
    hip_plate = [(-0.08, 0.98), (0.07, 0.98), (0.065, 0.87), (0.0, 0.80), (-0.07, 0.87)]
    shell_patch(f"hip_plate.{side}", hip_plate, side_projector(leg, sign), "armor", thigh, out=0.010)
    x = j["knee"].x
    leg_front = front_projector(leg)
    # Thigh muscle lobes: rectus down the front, medialis above the inner knee, lateralis outside.
    rectus = shell_patch(f"thigh_rectus.{side}", oval((x + 0.004 * sign, 0.765), (0.0, -1.0), 0.11, 0.042, taper=0.7), leg_front, "armor", thigh, out=0.014, bulge=0.008)
    shell_patch(f"thigh_medialis.{side}", oval((x - 0.052 * sign, 0.628), (0.0, -1.0), 0.05, 0.03, taper=0.8), leg_front, "armor", thigh, out=0.013, bulge=0.006)
    shell_patch(f"thigh_lateralis.{side}", oval((-0.005, 0.70), (0.12, -1.0), 0.085, 0.038), side_projector(leg, sign), "armor", thigh, out=0.012, bulge=0.006)
    slit = [(0.022, 0.70), (0.028, 0.69), (0.032, 0.80), (0.026, 0.81)]
    slit = [(x + sx * sign, sz) for sx, sz in slit]
    shell_patch(f"glow_thigh.{side}", slit, front_projector(rectus), "glow", thigh, out=0.004, samples=12)
    sculpt_sphere(f"kneecap.{side}", j["knee"] + Vector((0.0, -0.056, 0.014)), (0.064, 0.044, 0.078), "armor", shin, box=0.4)
    # Segmented shin with a raised keel, twin calf lobes and an ankle guard.
    for index, (z0, z1, half) in enumerate(((0.40, 0.48, 0.048), (0.31, 0.39, 0.044), (0.22, 0.30, 0.040))):
        shell_patch(f"shin_{index}.{side}", oval((x, 0.5 * (z0 + z1)), (1.0, 0.0), half, 0.5 * (z1 - z0), squareness=3.0), leg_front, "armor", shin, out=0.012, bulge=0.005)
    keel = [(x - 0.006, 0.23), (x + 0.006, 0.23), (x + 0.007, 0.47), (x, 0.49), (x - 0.007, 0.47)]
    shell_patch(f"shin_keel.{side}", keel, leg_front, "armor", shin, out=0.02, samples=14)
    leg_back = back_projector(leg)
    for index, offset in enumerate((-0.024, 0.024)):
        shell_patch(f"calf_{index}.{side}", oval((x + offset, 0.39), (0.0, -1.0), 0.075, 0.024, taper=0.7), leg_back, "armor", shin, out=0.012, bulge=0.006)
    sculpt_sphere(f"ankle_guard.{side}", j["ankle"] + Vector((0.052 * sign, 0.0, 0.015)), (0.018, 0.042, 0.036), "armor", shin, box=0.5, cuts=4)
    hamstring = [(x - 0.06, 0.64), (x + 0.06, 0.64), (x + 0.07, 0.80), (x - 0.07, 0.80)]
    shell_patch(f"hamstring_plate.{side}", hamstring, leg_back, "armor", thigh, out=0.011)
    bone_loft(
        f"boot_cuff.{side}",
        shin,
        [Sec(0.72, 0.066, 0.072, p=2.6), Sec(0.88, 0.071, 0.076, p=2.8), Sec(1.04, 0.067, 0.072, p=2.6)],
        "armor",
        cap=0.2,
    )
    bone_loft(
        f"boot.{side}",
        foot,
        [Sec(-0.25, 0.050, 0.052), Sec(0.08, 0.058, 0.058, fo=0.006), Sec(0.55, 0.048, 0.036, fo=-0.008), Sec(1.10, 0.012, 0.008, fo=-0.02)],
        "armor",
        front_hint=UP,
    )


# --------------------------------------------------------------------------------------
# Wing
# --------------------------------------------------------------------------------------

# Plate outlines are in (u outward, v down the segment) metres, relative to each hinge.
# Every seam is the same downward chevron: the plate above ends just below it and the
# plate below starts just above it, so the plates nest with an overlap that stays closed
# as the hinges flex, and read as one interlocking shield from either face.
SEAM_APEX_U = 0.06
SEAM_HALF_WIDTH = 0.21
SEAM_DEPTH = 0.05
SEAM_OVERLAP = 0.025


def segment_length(index: int) -> float:
    return (Vector(WING_POINTS[index + 1]) - Vector(WING_POINTS[index])).length


def seam(u: float, v0: float) -> float:
    """Chevron seam across the wing at v0: lowest at the apex, rising toward both edges."""
    return v0 + SEAM_DEPTH * (0.5 - abs(u - SEAM_APEX_U) / SEAM_HALF_WIDTH)


def seam_edge(v0: float, start: float, end: float, shift: float) -> List[Vec2]:
    """Seam points from u=start to u=end, shifted along v, through the apex when crossed."""
    us = [start] + ([SEAM_APEX_U] if min(start, end) < SEAM_APEX_U < max(start, end) else []) + [end]
    return [(u, seam(u, v0) + shift) for u in us]


# (trailing u, leading u) at each plate's top and bottom. Each plate starts exactly as wide
# as the plate above it. The cap follows the last plate without its own hinge.
CAP_SPAN = (-0.076, 0.176)
CAP_POINT = (0.070, 0.478)
CAP_LAYER = 0.083
WING_PLATE_EDGES: Tuple[Tuple[float, float, float, float], ...] = (
    (-0.05, 0.28, -0.12, 0.27),
    (-0.12, 0.27, -0.10, 0.23),
    (-0.10, 0.23, CAP_SPAN[0], CAP_SPAN[1]),
)
SHOULDER_CAP: List[Vec2] = [(-0.05, -0.03), (0.04, -0.10), (0.18, -0.19), (0.28, -0.06)]


def wing_plate_outline(index: int) -> List[Vec2]:
    top_trail, top_lead, bottom_trail, bottom_lead = WING_PLATE_EDGES[index]
    if index == 0:
        top = SHOULDER_CAP
    else:
        # This plate's v=0 is the previous seam's hinge.
        top = seam_edge(segment_length(index - 1), top_trail, top_lead, -segment_length(index - 1) - SEAM_OVERLAP)
    bottom = seam_edge(segment_length(index), bottom_lead, bottom_trail, SEAM_OVERLAP)
    side = [(-0.15, 0.20)] if index == 0 else []
    return top + bottom + side


WING_CURVE = 0.9  # plate edges wrap forward around the body


def cap_position(u: float, v: float, depth: float = 0.0) -> Vector:
    _, across, along, normal = wing_axes(2)
    offset = CAP_LAYER - WING_CURVE * (u - SEAM_APEX_U) ** 2 + depth
    return Vector(WING_POINTS[3]) + across * u + along * v + normal * offset


def build_wing_cap() -> None:
    """One closed shell. Both navy faces share their perimeter with the amber rim."""
    top = seam_edge(0.0, *CAP_SPAN, -SEAM_OVERLAP)
    outer = top + [(0.151, 0.192), CAP_POINT, (-0.050, 0.166)]
    inner = inset_polygon(outer, 0.015)
    count = len(outer)
    verts, faces, border, sides = [], [], [], []
    # The cap tucks behind the last chevron and follows its curve on both sides.
    for side in (1, -1):
        start = len(verts)
        for ring, depth in ((outer, 0.0105), (inner, 0.014)):
            verts.extend(cap_position(u, v, side * depth) for u, v in ring)
        center = len(verts)
        verts.append(cap_position(0.055, 0.152, side * 0.016))
        for k in range(count):
            a, b = start + k, start + (k + 1) % count
            border.append(len(faces))
            faces.append((a, b, b + count, a + count))
            faces.append((a + count, b + count, center))
    back = count * 2 + 1
    for k in range(count):
        j = (k + 1) % count
        sides.append(len(faces))
        faces.append((k, k + back, j + back, j))
    cap = part_from_data("wing_end_plate", verts, faces, "armor", "wing_3",
                         flat_faces=sides, bevel=0.002)
    mesh = cap.data
    if "outline" in S.materials:
        mesh.materials[1] = S.materials["trim"]
        mesh.materials.append(S.materials["outline"])
    else:
        mesh.materials.append(S.materials["trim"])
    for face in border + sides:
        mesh.polygons[face].material_index = 1


def wing_plate(name: str, outline: Sequence[Vec2], origin: Vector, u_axis: Vector, v_axis: Vector, bone: str, layer: float, curve_mid: float) -> None:
    common = {"normal_offset": layer, "curve": WING_CURVE, "curve_mid": curve_mid}
    plate(f"{name}_trim", outline, origin, u_axis, v_axis, 0.016, "trim", bone, **common)
    plate(f"{name}_plate", inset_polygon(outline, 0.016), origin, u_axis, v_axis, 0.028, "armor", bone, **common)


def build_wing() -> None:
    sculpt_sphere("wing_mount", (0.20, 0.175, 1.575), (0.07, 0.065, 0.06), "armor", "wing_root", box=0.5)
    # A shared curve centre keeps every plate on one continuous wrapped surface.
    curve_mid = 0.06
    for index in range(3):
        bone = f"wing_{index + 1}"
        a, u_axis, v_axis, normal = wing_axes(index)
        layer = 0.03 * index
        wing_plate(f"wing_{index + 1}", wing_plate_outline(index), a, u_axis, v_axis, bone, layer, curve_mid)
        length = (Vector(WING_POINTS[index + 1]) - a).length
        rib = [(0.04, 0.0), (0.056, 0.0), (0.052, length * 0.8), (0.044, length * 0.8)]
        plate(f"wing_rib_{index + 1}", rib, a, u_axis, v_axis, 0.036, "armor_dark", bone, normal_offset=layer, curve=WING_CURVE, curve_mid=curve_mid)
        loft(
            f"wing_hinge_{index + 1}",
            a - u_axis * 0.035,
            a + u_axis * 0.06,
            [Sec(0.0, 0.026, 0.026), Sec(1.0, 0.026, 0.026)],
            "steel_dark",
            bone,
            front_hint=tuple(normal),
            cap=0.2,
            subsurf=1,
        )
    build_wing_cap()


# --------------------------------------------------------------------------------------
# Lance: between physical and energy
# --------------------------------------------------------------------------------------


def build_lance() -> None:
    grip = lance_grip()
    tip = grip + LANCE_DIRECTION
    lat, front = section_frame(LANCE_DIRECTION, UP)

    # The loft axis is one metre long, so section t is metres from the grip.
    def lance_loft(name: str, sections: Sequence[Sec], material: str, **kwargs) -> bpy.types.Object:
        kwargs.setdefault("cap", 0.0)
        return loft(name, grip, tip, sections, material, "lance", front_hint=UP, subsurf=0, segments=18, **kwargs)

    lance_loft("lance_haft", [Sec(-0.36, 0.015, 0.015), Sec(0.72, 0.014, 0.014)], "armor_dark")
    lance_loft("lance_grip", [Sec(-0.08, 0.0185, 0.0185), Sec(0.10, 0.0185, 0.0185)], "undersuit")
    for index, t in enumerate((-0.15, 0.15, 0.42)):
        lance_loft(f"lance_band_{index}", [Sec(t - 0.012, 0.016, 0.016), Sec(t - 0.006, 0.020, 0.020, p=3.0), Sec(t + 0.006, 0.020, 0.020, p=3.0), Sec(t + 0.012, 0.016, 0.016)], "steel")
    # Two energy conduits run along the haft on the faces the game camera sees.
    for index, sign in enumerate((1, -1)):
        start = grip + LANCE_DIRECTION * 0.16 + lat * (0.0145 * sign)
        loft(f"lance_conduit_{index}", start, start + LANCE_DIRECTION * 0.54, [Sec(0.0, 0.003, 0.006), Sec(1.0, 0.003, 0.006)], "glow", "lance", front_hint=UP, subsurf=0, segments=8, cap=0.5)
    # Butt spike with a glowing ring.
    lance_loft("lance_butt_ring", [Sec(-0.38, 0.016, 0.016), Sec(-0.37, 0.019, 0.019), Sec(-0.355, 0.019, 0.019), Sec(-0.345, 0.016, 0.016)], "glow")
    lance_loft("lance_butt", [Sec(-0.36, 0.017, 0.017, p=3.0), Sec(-0.40, 0.022, 0.022, p=1.4), Sec(-0.50, 0.001, 0.001, p=1.0)], "steel", smooth=False)
    # Emitter collar and a short steel cradle holding the blade's forked base.
    lance_loft("lance_collar", [Sec(0.70, 0.016, 0.018, p=3.0), Sec(0.72, 0.026, 0.034, p=3.0), Sec(0.78, 0.024, 0.040, p=3.0), Sec(0.80, 0.014, 0.020, p=3.0)], "steel", smooth=False)
    cradle = [(0.012, 0.74), (0.030, 0.74), (0.048, 0.80), (0.044, 0.87), (0.020, 0.81)]
    for index, sign in enumerate((1, -1)):
        outline = [(x * sign, t) for x, t in cradle]
        plate(f"lance_prong_{index}", outline, grip, front, LANCE_DIRECTION, 0.016, "steel", "lance", taper=("v", 0.5))
    # A long crystal blade with a swallowtail base, after the early concept art: a flat
    # energy slab, a faceted ridge down its centre and a wide halo.
    blade = [(0.0, 0.88), (0.022, 0.79), (0.035, 0.80), (0.053, 0.90), (0.051, 1.00), (0.041, 1.14), (0.025, 1.30), (0.0, LANCE_TIP_T)]
    blade = blade + [(-x, t) for x, t in reversed(blade[1:-1])]
    plate("lance_blade", blade, grip, front, LANCE_DIRECTION, 0.012, "energy", "lance", bevel=0.0, samples=48)
    lance_loft(
        "lance_blade_ridge",
        [Sec(0.86, 0.004, 0.004, p=1.0), Sec(0.92, 0.012, 0.016, p=1.0), Sec(1.10, 0.010, 0.014, p=1.0), Sec(1.32, 0.006, 0.008, p=1.0), Sec(LANCE_TIP_T - 0.01, 0.001, 0.001, p=1.0)],
        "energy",
        smooth=False,
    )
    halo = [(x * 1.55, 0.78 + (t - 0.78) * 1.06) for x, t in blade]
    plate("lance_blade_halo", halo, grip, front, LANCE_DIRECTION, 0.004, "energy_halo", "lance", bevel=0.0, samples=48)


# Effect anchors: empties that ride bones and export as glTF nodes, so real-time
# effects (thrust streaks, shields, thrusters, glows) follow the animation exactly.
# Names avoid dots, which three.js strips from node names.
FX_ANCHORS: Tuple[Tuple[str, str, Callable[[], Vector]], ...] = (
    ("fx_lance_tip", "lance", lambda: lance_grip() + LANCE_DIRECTION * (LANCE_TIP_T - 0.02)),
    ("fx_lance_butt", "lance", lambda: lance_grip() - LANCE_DIRECTION * 0.48),
    ("fx_wing_tip", "wing_3", lambda: cap_position(*CAP_POINT)),
    ("fx_wing_mid", "wing_2", lambda: Vector(WING_POINTS[1]).lerp(Vector(WING_POINTS[2]), 0.5) + wing_axes(1)[1] * 0.06),
    ("fx_wing_root", "wing_1", lambda: Vector(WING_POINTS[0])),
    ("fx_back", "chest", lambda: Vector((0.0, 0.16, 1.42))),
    ("fx_chest", "chest", lambda: Vector((0.0, -0.14, 1.45))),
    ("fx_foot_l", "foot.L", lambda: Vector(mirrored(JOINTS_LEFT["toe"], 1))),
    ("fx_foot_r", "foot.R", lambda: Vector(mirrored(JOINTS_LEFT["toe"], -1))),
    ("fx_eye_l", "head", lambda: Vector((0.037, -0.095, HEAD_CENTER[2] + 0.004))),
    ("fx_eye_r", "head", lambda: Vector((-0.037, -0.095, HEAD_CENTER[2] + 0.004))),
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


def build_character() -> None:
    build_torso()
    build_head()
    for side, sign in (("L", 1), ("R", -1)):
        build_arm(side, sign)
        build_leg(side, sign)
    build_wing()
    build_lance()
    build_fx_anchors()


# --------------------------------------------------------------------------------------
# Poses and clips
# --------------------------------------------------------------------------------------
# Bone axis conventions (all limbs, spine and wing bones have local Z facing the front).
# Rotation order is YZX: twist about the bone, then abduct, then swing.
#   +X bends the bone's tip forward (hip/shoulder flexion, elbow flexion; knee bend is -X).
#   +Z swings the tip toward character left on the left side and toward the body on the
#      right side, so abduction is +Z on .L and -Z on .R. +Y on the spine turns the chest
#      toward his left, so -Y brings the left (wing) shoulder forward.
#   wing_1: +X swings the wing forward over the shoulder, -X sweeps it back, +Z lifts it
#      out sideways; Y -90 stands the panel on its leading edge. With Y -70 (flight),
#      -110 holds the wing straight up and -30 sweeps it back and low behind him.
#   foot: -X points the toes. lance: +X raises the tip, Y spins it, Z swings it sideways.
#   "_loc" offsets the whole body in world metres.






def sail(shoulder: Vec3, middle: float, tip: float, yaw: float = 3) -> Pose:
    return {"wing_1": shoulder, "wing_2": (middle, -3, yaw), "wing_3": (tip, 0, yaw)}


WING_CAPE: Pose = {"wing_1": (0.0, 0.0, 9.0), "wing_2": (0.0, 0.0, -3.0)}
WING_TUCK: Pose = {"wing_1": (-28.0, 0.0, -2.0), "wing_2": (6.0, 0.0, 0.0), "wing_3": (6.0, 0.0, 0.0)}
WING_GUARD: Pose = {
    "wing_1": (115.0, 0.0, 18.0),
    "wing_2": (-120.0, 35.0, 0.0),
    "wing_3": (8.0, 0.0, 0.0),
}
# Wall: the wing arches up over the shoulder, then its outer segments drop in front.
WING_WALL: Pose = {
    "wing_1": (122.0, -90.0, 50.0),
    "wing_2": (-40.0, 0.0, 30.0),
    "wing_3": (-10.0, 0.0, 24.0),
}
# Spread: the wing rises above and behind the body (relative to the torso) and stands on
# its leading edge, so the game camera sees the full span like a bird's upstroke.
WING_SPREAD_UP: Pose = {
    "wing_1": (-112.0, -70.0, 24.0),
    "wing_2": (0.0, 0.0, 10.0),
    "wing_3": (0.0, 0.0, 12.0),
}
# Upright spread: out, back and a little up, so it reads from the game camera and his left.
WING_SPREAD_OPEN: Pose = {
    "wing_1": (-20.0, -60.0, 100.0),
    "wing_2": (0.0, 0.0, 8.0),
    "wing_3": (0.0, 0.0, 10.0),
}
WING_SPREAD_DOWN: Pose = {
    "wing_1": (-28.0, -70.0, 28.0),
    "wing_2": (0.0, 0.0, 14.0),
    "wing_3": (0.0, 0.0, 12.0),
}

# The upright hover he keeps only when completely at rest (James, 2026-12-08: the upright
# stance made him look wrong in a fight).
REST_FLOAT: Pose = merged(
    {
        # Hips and chest counter-rotate and the head tilts, so he never stands square.
        "hips": (6.0, 3.0, -1.5),
        "spine": (3.0, 0.0, 1.0),
        "chest": (3.0, -4.0, 1.5),
        "neck": (-4.0, 2.0, 0.0),
        "head": (-5.0, 6.0, -3.0),
        "upper_arm.L": (10.0, 0.0, -4.0),
        "forearm.L": (28.0, 0.0, 0.0),
        "hand.L": (5.0, 0.0, 0.0),
        "upper_arm.R": (14.0, 0.0, 4.0),
        "forearm.R": (38.0, 0.0, 0.0),
        "hand.R": (-8.0, 0.0, 0.0),
        "lance": (-22.0, 0.0, 0.0),
        "thigh.L": (28.0, 0.0, 3.0),
        "shin.L": (-48.0, 0.0, 0.0),
        "foot.L": (-38.0, 0.0, 0.0),
        "thigh.R": (8.0, 0.0, -3.0),
        "shin.R": (-26.0, 0.0, 0.0),
        "foot.R": (-42.0, 0.0, 0.0),
    },
    WING_CAPE,
)

# His fighting hover: a floating squat. Knees bent, spread and turned out, the near one
# tucked higher, hips rolled under him and the chest leaning in over them, guard arm up,
# lance ready.
FLOAT_BASE: Pose = merged(
    {
        "hips": (14.0, 4.0, -2.0),
        "spine": (6.0, 0.0, 1.0),
        "chest": (7.0, -6.0, 1.5),
        "neck": (-8.0, 3.0, 0.0),
        "head": (-12.0, 8.0, -3.0),
        "upper_arm.L": (22.0, 0.0, -12.0),
        "forearm.L": (55.0, 0.0, 0.0),
        "hand.L": (5.0, 0.0, 0.0),
        "upper_arm.R": (14.0, 0.0, 4.0),
        "forearm.R": (38.0, 0.0, 0.0),
        "hand.R": (-8.0, 0.0, 0.0),
        "lance": (-22.0, 0.0, 0.0),
        "thigh.L": (64.0, 18.0, 30.0),
        "shin.L": (-98.0, 0.0, 0.0),
        "foot.L": (-18.0, 0.0, 0.0),
        "thigh.R": (38.0, -18.0, -30.0),
        "shin.R": (-74.0, 0.0, 0.0),
        "foot.R": (-26.0, 0.0, 0.0),
        "_loc": (0.0, 0.0, -0.03),
    },
    WING_CAPE,
)

GUARD: Pose = merged(
    FLOAT_BASE,
    {
        "hips": (14.0, 0.0, 0.0),
        "spine": (8.0, -8.0, 0.0),
        "chest": (8.0, -14.0, 0.0),
        "neck": (0.0, 8.0, 0.0),
        "head": (2.0, 10.0, 0.0),
        "upper_arm.L": (62.0, 0.0, -38.0),
        "forearm.L": (100.0, 0.0, 0.0),
        "hand.L": (0.0, 0.0, 0.0),
        "upper_arm.R": (-25.0, 0.0, 18.0),
        "forearm.R": (75.0, 0.0, 0.0),
        "lance": (-10.0, 0.0, 0.0),
        "thigh.L": (55.0, 0.0, 6.0),
        "shin.L": (-95.0, 0.0, 0.0),
        "thigh.R": (40.0, 0.0, -4.0),
        "shin.R": (-85.0, 0.0, 0.0),
        **WING_GUARD,
    },
)

WALL: Pose = merged(
    FLOAT_BASE,
    {
        "spine": (4.0, -6.0, 0.0),
        "chest": (4.0, -10.0, 0.0),
        "head": (-2.0, 8.0, 0.0),
        "upper_arm.L": (40.0, 0.0, -34.0),
        "forearm.L": (70.0, 0.0, 0.0),
        **WING_WALL,
    },
)

# Glide: prone, banked so the far (left) side lifts, wing held out flat like a soaring bird.
GLIDE: Pose = {
    "hips": (82.0, 4.0, 0.0),
    "spine": (2.0, 0.0, 0.0),
    "chest": (0.0, 0.0, 0.0),
    "neck": (-28.0, 0.0, 0.0),
    "head": (-26.0, 0.0, 0.0),
    "upper_arm.R": (62.0, 0.0, 8.0),
    "forearm.R": (20.0, 0.0, 0.0),
    "hand.R": (-8.0, 0.0, 0.0),
    "lance": (40.0, 0.0, 0.0),
    "upper_arm.L": (-22.0, 0.0, 24.0),
    "forearm.L": (18.0, 0.0, 0.0),
    "thigh.L": (-4.0, 0.0, 3.0),
    "shin.L": (-12.0, 0.0, 0.0),
    "foot.L": (-55.0, 0.0, 0.0),
    "thigh.R": (-8.0, 0.0, -3.0),
    "shin.R": (-20.0, 0.0, 0.0),
    "foot.R": (-55.0, 0.0, 0.0),
    # The root plate twists away from the raised head; the outer wing twists back flat.
    "wing_1": (-22.0, 30.0, 100.0),
    "wing_2": (0.0, -30.0, -6.0),
    "wing_3": (0.0, 0.0, -6.0),
}
GLIDE_WRIST: Vec3 = (-0.04, -0.34, -0.10)
GLIDE_LANCE = Vector((0.0, -1.0, -0.12)).normalized()
# Second glide key: a slow rise, a little more bank and a lifting wingtip. No flapping.
GLIDE_DRIFT: Pose = add_pose(
    GLIDE,
    {
        "_loc": (0.0, 0.0, 0.035),
        "hips": (-2.0, 5.0, 0.0),
        "wing_1": (0.0, 0.0, 4.0),
        "wing_3": (0.0, 0.0, 3.0),
        "thigh.L": (3.0, 0.0, 0.0),
        "shin.R": (-6.0, 0.0, 0.0),
    },
)

# Boost: a powered dash. Steeper than the glide, wing swept back tight like a stooping
# falcon with the wing extended, legs together and the lance couched forward.
BOOST: Pose = {
    "hips": (70.0, 0.0, 0.0),
    "spine": (2.0, 0.0, 0.0),
    "chest": (-2.0, 0.0, 0.0),
    "neck": (-26.0, 0.0, 0.0),
    "head": (-24.0, 0.0, 0.0),
    "upper_arm.L": (24.0, 0.0, -8.0),
    "forearm.L": (46.0, 0.0, 0.0),
    "thigh.L": (-6.0, 0.0, 2.0),
    "shin.L": (-8.0, 0.0, 0.0),
    "foot.L": (-60.0, 0.0, 0.0),
    "thigh.R": (-10.0, 0.0, -2.0),
    "shin.R": (-14.0, 0.0, 0.0),
    "foot.R": (-60.0, 0.0, 0.0),
    "wing_1": (-22.0, 0.0, 28.0),
    "wing_2": (0.0, 0.0, 6.0),
    "wing_3": (0.0, 0.0, 8.0),
}
# Directional movement, blended in game by the direction he is moving relative to his
# facing (src/view/fighter3d/riggedFighter.ts), so every heading reads at a glance and the
# thrusters fire from where they would push him: the back thruster forward and diving,
# the soles of his feet retreating and climbing.
#   forward: leaning in, legs trailing, wing swept back;
#   back:    pulling away, torso back but eyes on the opponent, legs swung forward with
#            the soles toward the enemy, lance levelled to keep distance, the wing raised
#            and beating back to its full span;
#   up:      stretched and rising, legs trailing straight beneath, wing swept tight;
#   down:    sinking, knees drawn up, wing raised and spread to drag.
MOVE_FORWARD: Pose = merged(
    FLOAT_BASE,
    {
        "hips": (30.0, 0.0, 0.0),
        "spine": (4.0, 0.0, 0.0),
        "chest": (0.0, -4.0, 0.0),
        "neck": (-14.0, 0.0, 0.0),
        "head": (-16.0, 4.0, 0.0),
        "upper_arm.L": (-12.0, 0.0, 10.0),
        "forearm.L": (30.0, 0.0, 0.0),
        "thigh.L": (-8.0, 0.0, 3.0),
        "shin.L": (-28.0, 0.0, 0.0),
        "foot.L": (-50.0, 0.0, 0.0),
        "thigh.R": (-16.0, 0.0, -3.0),
        "shin.R": (-20.0, 0.0, 0.0),
        "foot.R": (-52.0, 0.0, 0.0),
        "wing_1": (-16.0, 0.0, 20.0),
        "wing_2": (0.0, 0.0, 4.0),
        "wing_3": (0.0, 0.0, 6.0),
    },
)
MOVE_BACK: Pose = merged(
    FLOAT_BASE,
    {
        "hips": (-18.0, 0.0, 0.0),
        "spine": (-8.0, 0.0, 0.0),
        "chest": (-6.0, -4.0, 0.0),
        "neck": (14.0, 0.0, 0.0),
        "head": (12.0, 4.0, 0.0),
        "upper_arm.L": (48.0, 0.0, 6.0),
        "forearm.L": (62.0, 0.0, 0.0),
        "upper_arm.R": (40.0, 0.0, 4.0),
        "forearm.R": (28.0, 0.0, 0.0),
        "lance": (-10.0, 0.0, 0.0),
        "thigh.L": (58.0, 0.0, 6.0),
        "shin.L": (-34.0, 0.0, 0.0),
        "foot.L": (12.0, 0.0, 0.0),
        "thigh.R": (44.0, 0.0, -6.0),
        "shin.R": (-46.0, 0.0, 0.0),
        "foot.R": (8.0, 0.0, 0.0),
        "wing_1": (-20.0, -60.0, 100.0),
        "wing_2": (0.0, 0.0, 12.0),
        "wing_3": (0.0, 0.0, 12.0),
    },
)
# The beat's other end: the wing swept back to its full span. On the far side of the
# body it only shows from the game camera raised or swept back; held forward it hides
# behind him, or wraps in front and reads as his guard.
MOVE_BACK_STROKE: Pose = merged(add_pose(MOVE_BACK, {"hips": (-3.0, 0.0, 0.0), "_loc": (0.0, 0.0, 0.02)}), WING_SPREAD_UP)
MOVE_UP: Pose = merged(
    FLOAT_BASE,
    {
        "hips": (-2.0, 0.0, 0.0),
        "spine": (-4.0, 0.0, 0.0),
        "chest": (-4.0, 0.0, 0.0),
        "neck": (-4.0, 0.0, 0.0),
        "head": (-6.0, 4.0, 0.0),
        "upper_arm.L": (-14.0, 0.0, 8.0),
        "forearm.L": (16.0, 0.0, 0.0),
        "thigh.L": (2.0, 0.0, 2.0),
        "shin.L": (-8.0, 0.0, 0.0),
        "foot.L": (-58.0, 0.0, 0.0),
        "thigh.R": (-4.0, 0.0, -2.0),
        "shin.R": (-6.0, 0.0, 0.0),
        "foot.R": (-60.0, 0.0, 0.0),
        **WING_TUCK,
        "_loc": (0.0, 0.0, 0.03),
    },
)
MOVE_DOWN: Pose = merged(
    FLOAT_BASE,
    {
        "hips": (16.0, 0.0, 0.0),
        "spine": (8.0, 0.0, 0.0),
        "chest": (6.0, 0.0, 0.0),
        "neck": (-6.0, 0.0, 0.0),
        "head": (-10.0, 4.0, 0.0),
        "upper_arm.L": (30.0, 0.0, 24.0),
        "forearm.L": (40.0, 0.0, 0.0),
        "thigh.L": (64.0, 0.0, 4.0),
        "shin.L": (-80.0, 0.0, 0.0),
        "foot.L": (-30.0, 0.0, 0.0),
        "thigh.R": (52.0, 0.0, -4.0),
        "shin.R": (-70.0, 0.0, 0.0),
        "foot.R": (-30.0, 0.0, 0.0),
        **WING_SPREAD_OPEN,
        "_loc": (0.0, 0.0, -0.03),
    },
)

# Buffeting at speed: small, fast, uneven shakes rather than a smooth cycle.
BOOST_SHAKE_A: Pose = add_pose(BOOST, {"hips": (2.0, 0.0, 1.5), "wing_1": (3.0, 0.0, -3.0), "shin.L": (5.0, 0.0, 0.0), "_loc": (0.0, 0.0, 0.02)})
BOOST_SHAKE_B: Pose = add_pose(BOOST, {"hips": (-1.5, 0.0, -1.0), "wing_1": (-2.0, 0.0, 2.0), "shin.R": (4.0, 0.0, 0.0), "_loc": (0.0, 0.0, -0.015)})

# Thrust bodies. The right arm is posed by IK from the lance line, not by these angles.
LAUNCH_CHAMBER_BODY: Pose = merged(
    FLOAT_BASE,
    {
        "hips": (12.0, -16.0, 2.0),
        "spine": (4.0, -12.0, 2.0),
        "chest": (4.0, -26.0, 3.0),
        "neck": (0.0, 16.0, 0.0),
        "head": (-4.0, 26.0, -4.0),
        "upper_arm.L": (50.0, 0.0, -24.0),
        "forearm.L": (85.0, 0.0, 0.0),
        # Wind back with the wing cocked above the far shoulder.
        **sail((-50, -48, 61), -8, -10),
        "thigh.L": (86, 12, 14), "shin.L": (-110, 0, 0),
        "thigh.R": (23, -9, -14), "shin.R": (-70, 0, 0),
        "_loc": (0, .084, -.072),
    },
)
LAUNCH_EXTEND_BODY: Pose = merged(
    FLOAT_BASE,
    {
        "hips": (28.0, 14.0, -3.0),
        "spine": (4.0, 12.0, -2.0),
        "chest": (2.0, 22.0, -3.0),
        "neck": (-10.0, -14.0, 0.0),
        "head": (-12.0, -16.0, 4.0),
        "upper_arm.L": (-35.0, 0.0, 18.0),
        "forearm.L": (30.0, 0.0, 0.0),
        "foot.L": (-50.0, 0.0, 0.0),
        "foot.R": (-50.0, 0.0, 0.0),
        "_loc": (0.0, -0.14, 0.02),
        # Fan aft as the body drives forward. Keep the two boots distinct.
        **sail((-25, -50, -12), 6, 5),
        "thigh.L": (8, 0, 8), "shin.L": (-42, 0, 0),
        "thigh.R": (-26, 0, -6), "shin.R": (-14, 0, 0),
    },
)
DUNK_ANTICIPATION: Pose = merged(
    FLOAT_BASE,
    {
        # Counter-move: dip and turn left before winding up to the right.
        "hips": (16.0, 10.0, -3.0),
        "spine": (6.0, 6.0, 0.0),
        "chest": (5.0, 10.0, -2.0),
        "head": (0.0, -8.0, 0.0),
        "upper_arm.R": (-12.0, 0.0, 10.0),
        "forearm.R": (62.0, 0.0, 0.0),
        "lance": (-30.0, 0.0, 0.0),
        "thigh.L": (52.0, 0.0, 5.0),
        "shin.L": (-82.0, 0.0, 0.0),
        "thigh.R": (36.0, 0.0, -4.0),
        "shin.R": (-62.0, 0.0, 0.0),
        "wing_1": (-6.0, 0.0, 4.0),
        "_loc": (0.0, 0.0, -0.05),
    },
)
DUNK_CHAMBER_BODY: Pose = merged(
    FLOAT_BASE,
    {
        # Wound up: arched back and corkscrewed right, the right shoulder high and back,
        # eyes held on the target below.
        "hips": (-12.0, -28.0, 6.0),
        "spine": (-6.0, -10.0, 4.0),
        "chest": (-8.0, -18.0, 6.0),
        "neck": (6.0, 14.0, 0.0),
        "head": (18.0, 30.0, -6.0),
        "upper_arm.L": (22.0, 0.0, 4.0),
        "forearm.L": (72.0, 0.0, 0.0),
        "shin.L": (-110.0, 0.0, 0.0),
        "_loc": (0.0, 0.0, 0.10),
        **sail((-58, -51, 25), -10, -9, 1),
        "thigh.R": (12, -7, -10), "shin.R": (-54, 0, 0),
        "thigh.L": (80, 12, 14),
    },
)
DUNK_THRUST_BODY: Pose = merged(
    FLOAT_BASE,
    {
        # Unwound past square into the dive, so the stab rides the whole body's turn.
        "hips": (37.0, 16.0, -6.0),
        "spine": (6.0, 8.0, -2.0),
        "chest": (3.0, 13.0, -4.0),
        "neck": (-16.0, -10.0, 0.0),
        "head": (-6.0, -12.0, 4.0),
        # Left arm flung out to the side for balance, clear of the tucking wing.
        "upper_arm.L": (24.0, 0.0, 40.0),
        "forearm.L": (28.0, 0.0, 0.0),
        "thigh.L": (-14.0, 0.0, 6.0),
        "shin.L": (-10.0, 0.0, 0.0),
        "foot.L": (-50.0, 0.0, 0.0),
        "thigh.R": (12.0, 0.0, -4.0),
        "shin.R": (-48.0, 0.0, 0.0),
        "foot.R": (-50.0, 0.0, 0.0),
        "_loc": (0.0, 0.0, -0.12),
        **sail((-28, -49, -14), 5, -3, 1),
    },
)

# Thrust lines: wrist position at the chamber (relative to the right shoulder, metres)
# and the lance direction. The thrust drives the wrist straight along that direction.
LAUNCH_WRIST: Vec3 = (-0.15, 0.14, -0.30)
LAUNCH_DIRECTION = Vector((0.0, -1.0, 0.12)).normalized()
IK_REACH = 0.55

KEY_POSES: Dict[str, Pose] = {
    "rest": {},
    "rest_float": REST_FLOAT,
    "float": FLOAT_BASE,
    "spread": merged(FLOAT_BASE, WING_SPREAD_OPEN),
    "guard": GUARD,
    "wall": WALL,
    "glide": GLIDE,
    "move_forward": MOVE_FORWARD,
    "move_back": MOVE_BACK,
    "move_up": MOVE_UP,
    "move_down": MOVE_DOWN,
}












# Secondary motion: each listed bone chases its keyed target as a damped spring
# (frequency in Hz, damping ratio). Stiff, well-damped springs keep the spine tight;
# loose ones give the wing overshoot and settle. Unlisted channels
# (hips, root motion and the IK lance target) drive the motion directly.
SPRINGS: Dict[str, Tuple[float, float]] = {
    "spine": (4.5, 0.75),
    "chest": (3.8, 0.65),
    "neck": (3.2, 0.6),
    "head": (2.8, 0.55),
    "shoulder.L": (4.0, 0.7),
    "shoulder.R": (4.0, 0.7),
    "upper_arm.L": (3.0, 0.55),
    "forearm.L": (2.6, 0.5),
    "hand.L": (2.6, 0.5),
    "upper_arm.R": (3.2, 0.6),
    "forearm.R": (3.0, 0.55),
    "hand.R": (3.0, 0.6),
    "lance": (3.4, 0.6),
    "thigh.L": (2.8, 0.55),
    "thigh.R": (2.6, 0.55),
    "shin.L": (2.2, 0.45),
    "shin.R": (2.1, 0.45),
    "foot.L": (2.0, 0.4),
    "foot.R": (1.9, 0.4),
    "wing_root": (4.0, 0.6),
    # The wing's shoulder joint is damped harder so its overshoot never swings
    # through the pauldron; the outer segments stay loose.
    "wing_1": (3.0, 0.7),
    "wing_2": (2.2, 0.38),
    "wing_3": (1.9, 0.34),
}




def hover_motion(phase: float, amount: float) -> Pose:
    """Additive hover: bob, breathing, weight shifts and small head looks.

    Rhythms layer whole-number harmonics of the loop, so they stay seamless without
    every part moving in lockstep.
    """

    def wave(harmonic: int, offset: float, amplitude: float) -> float:
        return amount * amplitude * math.sin(2.0 * math.pi * harmonic * phase - offset)

    return {
        "_loc": (wave(1, 1.3, 0.008), 0.0, wave(1, 0.0, 0.03) + wave(2, 0.7, 0.008)),
        "hips": (wave(1, 0.4, 1.2), wave(1, 2.0, 1.5), wave(2, 1.0, 0.8)),
        "chest": (wave(1, 0.5, 1.5) + wave(3, 0.2, 0.4), wave(1, 2.4, -1.5), wave(2, 1.4, -0.6)),
        "head": (wave(1, 0.9, -1.2), wave(1, 3.0, 4.0), wave(2, 2.0, 1.2)),
        "upper_arm.L": (wave(1, 1.0, 3.0), 0.0, wave(2, 0.3, 1.5)),
        "upper_arm.R": (wave(1, 1.2, 2.5), 0.0, wave(2, 0.9, -1.0)),
        "forearm.L": (wave(1, 1.4, 4.0), 0.0, 0.0),
        "forearm.R": (wave(1, 1.6, 3.0), 0.0, 0.0),
        "thigh.L": (wave(1, 1.2, 4.0), 0.0, wave(2, 0.5, 1.0)),
        "thigh.R": (wave(1, 1.8, 3.5) + wave(2, 0.2, 1.0), 0.0, 0.0),
        "shin.L": (wave(1, 1.6, -5.0), 0.0, 0.0),
        "shin.R": (wave(1, 2.2, -4.0) + wave(3, 1.0, 1.0), 0.0, 0.0),
        "foot.L": (wave(1, 2.0, -4.0), 0.0, 0.0),
        "foot.R": (wave(1, 2.6, -4.0), 0.0, 0.0),
        "wing_1": (wave(1, 1.0, 1.5), 0.0, wave(1, 1.3, 1.5)),
        "wing_2": (wave(1, 1.5, 2.5) + wave(2, 0.4, 0.8), 0.0, 0.0),
        "wing_3": (wave(1, 2.0, 3.0), 0.0, 0.0),
        "lance": (wave(1, 1.8, 2.0), wave(2, 0.4, 2.0), 0.0),
    }




def guard_settle(pose: Pose) -> Pose:
    return add_pose(pose, {"wing_1": (-4.0, 0.0, 0.0), "chest": (-3.0, 0.0, 0.0)})


# Leaving the wall, the wing swings out wide before draping back over the shoulder.
WALL_RETURN: Pose = merged(mix_pose(WALL, FLOAT_BASE, 0.6), {"wing_1": (40.0, -40.0, 78.0), "wing_2": (-20.0, 0.0, 10.0), "wing_3": (0.0, 0.0, 10.0)})
SPREAD_PASS: Pose = merged(FLOAT_BASE, {"wing_1": (2.0, -10.0, 72.0), "head": (-5.0, 0.0, 12.0), "neck": (0.0, 0.0, 6.0)})
GUARD_OVERSHOOT: Pose = add_pose(GUARD, {"wing_1": (6.0, 0.0, 0.0), "wing_2": (-8.0, 0.0, 0.0), "chest": (4.0, 0.0, 0.0), "spine": (2.0, 0.0, 0.0)})


# Between wing poses the wing arcs up and out so it clears the arm and legs.
# The left arm waits low until the wing has passed over the shoulder.
GUARD_PASS: Pose = merged(
    mix_pose(FLOAT_BASE, GUARD, 0.45),
    {
        "wing_1": (78.0, 0.0, 80.0),
        "wing_2": (-45.0, 10.0, 0.0),
        "wing_3": (0.0, 0.0, 0.0),
        "upper_arm.L": FLOAT_BASE["upper_arm.L"],
        "forearm.L": FLOAT_BASE["forearm.L"],
    },
)


# --- Gameplay reaction and special clips ----------------------------------------------

# Guard Bastion (special): the wing swings out wide over the shoulder and plants as the
# wall, bracing the body behind it.
BASTION_PASS: Pose = merged(mix_pose(FLOAT_BASE, WALL, 0.5), {"wing_1": (60.0, -45.0, 82.0), "wing_2": (-30.0, 0.0, 8.0), "wing_3": (0.0, 0.0, 8.0)})
BASTION: Pose = add_pose(WALL, {"hips": (8.0, 0.0, 0.0), "thigh.L": (14.0, 0.0, 0.0), "shin.L": (-20.0, 0.0, 0.0), "thigh.R": (10.0, 0.0, 0.0)})
BASTION_PLANT: Pose = add_pose(BASTION, {"wing_1": (6.0, 0.0, 0.0), "chest": (4.0, 0.0, 0.0), "_loc": (0.0, 0.02, 0.0)})

# Break: the guard is knocked open. Head snaps back, wing and arms fling wide, then a
# hunched stagger before he steadies.
BREAK_HIT: Pose = merged(
    FLOAT_BASE,
    {
        "hips": (-18.0, 0.0, 4.0),
        "spine": (-12.0, 0.0, 0.0),
        "chest": (-14.0, 8.0, 0.0),
        "neck": (14.0, 0.0, 0.0),
        "head": (20.0, -10.0, 0.0),
        "upper_arm.L": (40.0, 0.0, 60.0),
        "forearm.L": (10.0, 0.0, 0.0),
        "upper_arm.R": (-30.0, 0.0, -50.0),
        "forearm.R": (20.0, 0.0, 0.0),
        "lance": (40.0, 0.0, 0.0),
        "thigh.L": (50.0, 0.0, 6.0),
        "shin.L": (-60.0, 0.0, 0.0),
        "thigh.R": (30.0, 0.0, -6.0),
        "shin.R": (-40.0, 0.0, 0.0),
        "wing_1": (-40.0, 0.0, 70.0),
        "wing_2": (20.0, 0.0, 0.0),
        "wing_3": (25.0, 0.0, 0.0),
        "_loc": (0.0, 0.08, 0.0),
    },
)
STAGGER: Pose = merged(
    FLOAT_BASE,
    {
        "hips": (24.0, 0.0, -4.0),
        "spine": (10.0, 0.0, 0.0),
        "chest": (12.0, -6.0, 0.0),
        "head": (8.0, 6.0, 4.0),
        "upper_arm.L": (5.0, 0.0, 10.0),
        "forearm.L": (20.0, 0.0, 0.0),
        "upper_arm.R": (0.0, 0.0, -4.0),
        "forearm.R": (30.0, 0.0, 0.0),
        "lance": (-35.0, 0.0, 0.0),
        "thigh.L": (20.0, 0.0, 0.0),
        "shin.L": (-40.0, 0.0, 0.0),
        "thigh.R": (14.0, 0.0, 0.0),
        "shin.R": (-50.0, 0.0, 0.0),
        "wing_1": (8.0, 0.0, 14.0),
        "wing_2": (-10.0, 0.0, 0.0),
        "_loc": (0.0, 0.04, -0.04),
    },
)

# Helpless: launched and tumbling end over end, limbs and wing loose. The hips drive a
# constant flip; the springs leave everything else flailing behind it.
HELPLESS_SPLAY: Pose = merged(
    FLOAT_BASE,
    {
        "spine": (-6.0, 0.0, 6.0),
        "chest": (-8.0, 10.0, 0.0),
        "neck": (10.0, 0.0, 0.0),
        "head": (16.0, -8.0, 10.0),
        "upper_arm.L": (60.0, 0.0, 70.0),
        "forearm.L": (30.0, 0.0, 0.0),
        "upper_arm.R": (40.0, 0.0, -60.0),
        "forearm.R": (20.0, 0.0, 0.0),
        "lance": (-20.0, 0.0, 0.0),
        "thigh.L": (30.0, 0.0, 25.0),
        "shin.L": (-50.0, 0.0, 0.0),
        "thigh.R": (-10.0, 0.0, -30.0),
        "shin.R": (-30.0, 0.0, 0.0),
        "wing_1": (-20.0, 0.0, 60.0),
        "wing_2": (10.0, 0.0, 0.0),
        "wing_3": (10.0, 0.0, 0.0),
    },
)
HELPLESS_FLAIL: Pose = add_pose(
    HELPLESS_SPLAY,
    {
        "upper_arm.L": (-40.0, 0.0, -20.0),
        "upper_arm.R": (30.0, 0.0, 25.0),
        "thigh.L": (-40.0, 0.0, 0.0),
        "thigh.R": (45.0, 0.0, 10.0),
        "shin.R": (-40.0, 0.0, 0.0),
        "wing_1": (30.0, 0.0, -25.0),
        "head": (-20.0, 14.0, 0.0),
    },
)

# Dunked: slammed into the well. Jackknifed on impact with arms and wing thrown up,
# then curled tight around the hit.
DUNKED_HIT: Pose = merged(
    FLOAT_BASE,
    {
        "hips": (70.0, 0.0, 6.0),
        "spine": (30.0, 0.0, 0.0),
        "chest": (25.0, 0.0, 0.0),
        "neck": (20.0, 0.0, 0.0),
        "head": (30.0, 0.0, 0.0),
        "upper_arm.L": (150.0, 0.0, 40.0),
        "forearm.L": (20.0, 0.0, 0.0),
        "upper_arm.R": (140.0, 0.0, -40.0),
        "forearm.R": (20.0, 0.0, 0.0),
        "lance": (30.0, 0.0, 0.0),
        "thigh.L": (80.0, 0.0, 6.0),
        "shin.L": (-20.0, 0.0, 0.0),
        "thigh.R": (70.0, 0.0, -6.0),
        "shin.R": (-30.0, 0.0, 0.0),
        "wing_1": (-90.0, 0.0, 20.0),
        "wing_2": (-40.0, 0.0, 0.0),
        "wing_3": (-30.0, 0.0, 0.0),
        "_loc": (0.0, 0.0, -0.1),
    },
)
CRUMPLED: Pose = merged(
    FLOAT_BASE,
    {
        "hips": (40.0, 0.0, 8.0),
        "spine": (20.0, 0.0, 0.0),
        "chest": (20.0, 0.0, 0.0),
        "neck": (10.0, 0.0, 0.0),
        "head": (25.0, 8.0, 6.0),
        "upper_arm.L": (60.0, 0.0, -20.0),
        "forearm.L": (110.0, 0.0, 0.0),
        "upper_arm.R": (40.0, 0.0, 16.0),
        "forearm.R": (90.0, 0.0, 0.0),
        "lance": (-40.0, 0.0, 0.0),
        "thigh.L": (90.0, 0.0, 4.0),
        "shin.L": (-120.0, 0.0, 0.0),
        "thigh.R": (80.0, 0.0, -4.0),
        "shin.R": (-115.0, 0.0, 0.0),
        **sail((-8, -47, 17), 22, 26),
        "_loc": (0.0, 0.0, -0.05),
    },
)
# Dunked: the blow lands in his stomach and drives him back down the well. The stomach
# leads; head, arms, legs and wing are all thrown forward at the dunker, a V opening
# toward the blow, and flail as he falls. Read in game turned toward the camera, his back
# to the well (src/view/fighter3d/dunkMotion.ts).
GUT_HIT: Pose = merged(
    FLOAT_BASE,
    {
        "hips": (10.0, 0.0, 4.0),
        "spine": (15.0, 0.0, 0.0),
        "chest": (12.0, 0.0, 0.0),
        "neck": (10.0, 0.0, 0.0),
        "head": (15.0, 0.0, 0.0),
        "upper_arm.L": (96.0, 0.0, 6.0),
        "forearm.L": (14.0, 0.0, 0.0),
        "hand.L": (12.0, 0.0, 0.0),
        "upper_arm.R": (92.0, 0.0, -26.0),
        "forearm.R": (20.0, 0.0, 0.0),
        "lance": (12.0, 0.0, 0.0),
        "thigh.L": (88.0, 0.0, 14.0),
        "shin.L": (-10.0, 0.0, 0.0),
        "foot.L": (-24.0, 0.0, 0.0),
        "thigh.R": (80.0, 0.0, -12.0),
        "shin.R": (-24.0, 0.0, 0.0),
        "foot.R": (-30.0, 0.0, 0.0),
        # The wing flares out and forward off the shoulder, clear of the body.
        "wing_1": (24.0, -50.0, 88.0),
        "wing_2": (0.0, 0.0, 16.0),
        "wing_3": (0.0, 0.0, 14.0),
        "_loc": (0.0, 0.0, -0.08),
    },
)
# The fold peaks a beat after the hit, then the limbs flail out of step as he falls.
GUT_HIT_PEAK: Pose = add_pose(GUT_HIT, {
    "spine": (6.0, 0.0, 0.0), "head": (10.0, 0.0, 0.0),
    "upper_arm.L": (14.0, 0.0, -4.0), "upper_arm.R": (12.0, 0.0, -8.0),
    "thigh.L": (10.0, 0.0, 4.0), "thigh.R": (12.0, 0.0, -4.0),
    "wing_1": (4.0, 0.0, 11.0),
})
GUT_FLAIL_A: Pose = add_pose(GUT_HIT, {
    "upper_arm.L": (22.0, 0.0, -4.0), "forearm.L": (-10.0, 0.0, 0.0),
    "upper_arm.R": (-10.0, 0.0, -6.0),
    "thigh.L": (-16.0, 0.0, 0.0), "shin.L": (-18.0, 0.0, 0.0),
    "thigh.R": (14.0, 0.0, 0.0),
    "head": (-10.0, 6.0, 4.0),
    "wing_1": (-12.0, 0.0, 6.0), "wing_2": (8.0, 0.0, 0.0),
})
GUT_FLAIL_B: Pose = add_pose(GUT_HIT, {
    "upper_arm.L": (-12.0, 0.0, -8.0),
    "upper_arm.R": (16.0, 0.0, 10.0), "forearm.R": (-8.0, 0.0, 0.0),
    "thigh.L": (12.0, 0.0, 0.0),
    "thigh.R": (-16.0, 0.0, 0.0), "shin.R": (-16.0, 0.0, 0.0),
    "head": (6.0, -6.0, -4.0),
    "wing_1": (10.0, 0.0, -6.0), "wing_2": (-8.0, 0.0, 0.0),
})

# Recover: the wing snaps open to catch him and he rights himself into the hover.
UNFURL: Pose = merged(
    FLOAT_BASE,
    {
        "hips": (-6.0, 0.0, 0.0),
        "spine": (-6.0, 0.0, 0.0),
        "chest": (-8.0, 0.0, 0.0),
        "head": (-10.0, 0.0, 0.0),
        "upper_arm.L": (20.0, 0.0, 40.0),
        "forearm.L": (20.0, 0.0, 0.0),
        "upper_arm.R": (20.0, 0.0, -30.0),
        "forearm.R": (30.0, 0.0, 0.0),
        "thigh.L": (10.0, 0.0, 8.0),
        "shin.L": (-30.0, 0.0, 0.0),
        "thigh.R": (0.0, 0.0, -8.0),
        "shin.R": (-20.0, 0.0, 0.0),
        **WING_SPREAD_OPEN,
        "_loc": (0.0, 0.0, 0.06),
    },
)
# Climbing back out on his thrusters: upright and stretched, legs trailing together,
# arms swept back and the wing held wide (sweeping it up behind would pass the horns),
# looking up to where the fight is.
CLIMB: Pose = merged(
    FLOAT_BASE,
    {
        "hips": (-4.0, 0.0, 0.0),
        "spine": (-6.0, 0.0, 0.0),
        "chest": (-8.0, 0.0, 0.0),
        "neck": (-5.0, 0.0, 0.0),
        "head": (-8.0, 0.0, 0.0),
        "upper_arm.L": (-18.0, 0.0, 22.0),
        "forearm.L": (16.0, 0.0, 0.0),
        "upper_arm.R": (-8.0, 0.0, -16.0),
        "forearm.R": (26.0, 0.0, 0.0),
        "thigh.L": (4.0, 0.0, 4.0),
        "shin.L": (-10.0, 0.0, 0.0),
        "foot.L": (-50.0, 0.0, 0.0),
        "thigh.R": (-2.0, 0.0, -4.0),
        "shin.R": (-8.0, 0.0, 0.0),
        "foot.R": (-52.0, 0.0, 0.0),
        **WING_SPREAD_OPEN,
        "_loc": (0.0, 0.0, 0.05),
    },
)








def lance_frame(direction: Vector, up_hint: Vec3) -> Matrix:
    """Orthonormal frame with the lance axis as Y and the blade's broad side facing X."""
    lat, front = section_frame(direction, up_hint)
    return Matrix((lat, direction, front)).transposed()


def hand_ik_channels(world: Matrix, compat: Optional[Euler]) -> Tuple[Pose, Euler]:
    basis = S.rig.data.bones["hand_ik.R"].matrix_local.inverted() @ world
    euler = basis.to_euler("YZX", compat) if compat is not None else basis.to_euler("YZX")
    return {"hand_ik.R": tuple(math.degrees(a) for a in euler), "_ik_loc": tuple(basis.to_translation())}, euler


def fk_hand_key(body: Pose, compat: Optional[Euler] = None) -> Tuple[Pose, Euler]:
    """IK target placed exactly on the FK hand.

    Thrust clips stay on IK from first frame to last: blending the solver in and out
    mid-clip bends the wrist and drags the shaft through the forearm.
    """
    evaluate(merged(body, {"_ik": (0.0, 0.0, 0.0)}))
    channels, euler = hand_ik_channels(pose_bone_world("hand.R"), compat)
    return merged(body, {**channels, "_ik": (1.0, 0.0, 0.0)}), euler


def ik_key(body: Pose, wrist: Vector, direction: Vector, up_hint: Vec3, compat: Optional[Euler]) -> Tuple[Pose, Euler]:
    """Pose whose right hand holds the lance at `wrist`, pointing along `direction`.

    The hand is rolled about the lance axis so it lines up with the shoulder-to-wrist
    reach. The wrist then stays nearly straight and the shaft passes beside the forearm
    instead of through it.
    """
    hand_rest = S.rig.data.bones["hand.R"].matrix_local.to_3x3()
    lance_in_hand = hand_rest.inverted() @ lance_frame(LANCE_DIRECTION, UP)
    reach = (wrist - shoulder_world(body)).normalized()
    a = section_frame(direction, up_hint)[1]
    b = direction.cross(a)
    best = None
    for step in range(36):
        angle = math.radians(step * 10.0)
        up = a * math.cos(angle) + b * math.sin(angle)
        rotation = lance_frame(direction, tuple(up)) @ lance_in_hand.inverted()
        score = (rotation @ hand_rest.col[1]).dot(reach)
        if best is None or score > best[0]:
            best = (score, rotation)
    channels, euler = hand_ik_channels(Matrix.Translation(wrist) @ best[1].to_4x4(), compat)
    return merged(body, {**channels, "_ik": (1.0, 0.0, 0.0)}), euler


def shoulder_world(body: Pose) -> Vector:
    evaluate(merged(body, {"_ik": (0.0, 0.0, 0.0)}))
    return S.rig.matrix_world @ S.rig.pose.bones["upper_arm.R"].head


def thrust_line(chamber: Pose, extended: Pose, wrist_offset: Vec3, direction: Vector) -> Tuple[Vector, float]:
    """Chamber wrist point and how far along the lance axis the arm can drive from it."""
    wrist = shoulder_world(chamber) + Vector(wrist_offset)
    to_wrist = wrist - shoulder_world(extended)
    b = 2.0 * to_wrist.dot(direction)
    c = to_wrist.dot(to_wrist) - IK_REACH**2
    return wrist, (-b + math.sqrt(max(0.0, b * b - 4.0 * c))) / 2.0



def vigil_idle_keys() -> Tuple[Key, ...]:
    # Coiled hover. Keep the lifted knee and clear the far boot. The hanging
    # plates open just enough for their outline to clear the fighter's back.
    # The trunk rises first, then the boot and outer plate follow through.
    ready = merged(FLOAT_BASE, {
        "hips": (14,5,-2), "spine": (7,0,1), "chest": (11,-12,2),
        "head": (-12,11,-3), "neck": (-9,3,0),
        "wing_1": (-29,-52,-15), "wing_2": (15,-5,7), "wing_3": (16,-4,3),
        "upper_arm.L": (49,0,-8), "forearm.L": (89,0,0), "hand.L": (2,0,0),
        "upper_arm.R": (4,0,8), "forearm.R": (49,0,0), "lance": (-11,0,0),
        "thigh.L": (88,13,18), "shin.L": (-78,0,0), "foot.L": (-27,0,0),
        "thigh.R": (-6,-8,-11), "shin.R": (-37,0,0), "foot.R": (-30,0,0),
    })
    def key(frame, y, z, hip, spine, chest, turn, neck, guard, elbow, arm, wrist,
            front, tuck, trail, calf, foot, wing, mid, tip):
        return Key(frame,add_pose(ready,{
            "_loc": (0,y,z), "hips": (hip,turn * -0.6,0),
            "spine": (spine,0,0), "chest": (chest,turn,0),
            "neck": (neck,0,0), "head": (-0.85*(hip + spine + chest + neck), -0.4*turn, 0),
            "upper_arm.L": (guard,0,0), "forearm.L": (elbow,0,0),
            "upper_arm.R": (arm,0,0), "forearm.R": (0.6*(hip+spine+chest)-arm+0.3*wrist,0,0),
            "lance": (0.10*(hip+spine+chest),0,0),
            "thigh.L": (front,0,0), "shin.L": (tuck,0,0),
            "thigh.R": (trail,0,0), "shin.R": (calf,0,0), "foot.R": (foot,0,0),
            "wing_1": (wing*0.72, mid*0.43,0), "wing_2": (mid,0,0), "wing_3": (tip,0,0),
        }))
    low=key(1,-.016,-.038,2,1,1,-1,-2, 3,2, -2,0, 2,-1, 5,-7,1, -2,-3,-4)
    return (
        low,
        key(8,-.018,-.017,1,0,-1,-2,-1, 2,1,-1,-1,2,-2,6,-8,-1, -4,-5,-6),
        key(17,.006,.032,-1,-1,-2,-1,1, -2,-2,1,0,0,-1,-1,-2,-4, 0,-3,-4),
        key(23,.015,.043,-2,-1,-1,1,2, -3,-1,2,1,-1,1,-5,4,-3, 3,0,-1),
        key(30,.014,.029,-1,0,1,2,1, -1,1,2,2,-2,2,-7,7,0, 4,4,3),
        key(40,-.005,-.013,1,1,1,1,-1, 1,2,0,0,0,2,-1,2,3, 1,3,4),
        Key(49,low.pose),
    )

def shield_keys(bastion: bool) -> Tuple[Key, ...]:
    # Keep the rear boot, guard arm and wing moving from the actual fighting hover.
    # The shoulder drives the turn. The tip trails it, then folds back below the knee.
    ready = vigil_idle_keys()[0].pose
    closed = merged(ready, {
        "hips": (17, -3, -5), "spine": (10, -18, 2), "chest": (9, -34, 1),
        "neck": (-8, 18, 0), "head": (-7, 25, -4),
        "upper_arm.L": (37, 0, -14), "forearm.L": (105, 0, 0), "hand.L": (0, 0, 0),
        "upper_arm.R": (-22, 11, 18), "forearm.R": (58, 0, 0), "hand.R": (-1, -20, -13),
        "lance": (7, 0, 49),
        "thigh.L": (83, 13, 13), "shin.L": (-109, 0, 0), "foot.L": (-29, 0, 0),
        "thigh.R": (35, -13, -19), "shin.R": (-76, 0, 0), "foot.R": (-16, 0, 0),
        "_loc": (0, 0.035, -0.065),
        "wing_1": (135, 5, 14), "wing_2": (-93, -5, -4), "wing_3": (-27, 1, 3),
    })
    if not bastion:
        # Quicker deflection with a higher elbow and a longer rear leg.
        closed = add_pose(closed, {
            "thigh.R": (-31, 0, 0), "shin.R": (16, 0, 0),
            "hips": (-4, 0, 0), "upper_arm.L": (-2, 0, 0),
            "wing_1": (-3, 0, 9), "wing_2": (12, 0, 1), "wing_3": (1, 0, 0),
            "_loc": (0, -0.06, 0.06),
        })
    sweep = merged(mix_pose(ready, closed, 0.47), {
        "wing_1": (65, -27, 89), "wing_2": (-24, -2, 4), "wing_3": (0, 0, 3),
        "upper_arm.L": (25, 0, -12), "forearm.L": (80, 0, 0),
        "head": (-10, 18, -1),
    })
    anticipate = merged(mix_pose(ready, sweep, .38), {
        "wing_1": (8, -40, 63), "wing_2": (7, -4, 5), "wing_3": (12, -2, 3),
    })
    plant = add_pose(closed, {
        "wing_1": (2, -2, 1), "wing_2": (13, 0, 0), "wing_3": (10, 0, 0),
        "hips": (2, 0, 0), "neck": (-1, 0, 0),
        "_loc": (0, -.055, -.02),
    })
    brace = add_pose(closed, {
        "hips": (-1, 0, 0), "chest": (1, 0, 0), "head": (2, 0, 0),
        "wing_1": (-1, 0, 0), "wing_3": (-2, 0, 0),
        "shin.R": (-4, 0, 0), "_loc": (0, .027, -.016),
    })
    breathe = add_pose(closed, {
        "head": (-2, 0, 0), "thigh.R": (-3, 0, 0), "foot.R": (-3, 0, 0),
        "wing_1": (1, 0, 0), "wing_3": (1, 0, 0), "_loc": (0, -.008, .016),
    })
    release = merged(mix_pose(ready, closed, .55), {
        "wing_1": (65, -16, 91), "wing_2": (-28, -4, 1), "wing_3": (-4, 1, 1),
        "upper_arm.L": (28, 0, -12), "forearm.L": (77, 0, 0),
    })
    settle = add_pose(ready, {
        "wing_1": (15, 5, 33), "wing_2": (-6, 0, 2), "wing_3": (-13, 0, 0),
        "thigh.R": (8, 0, 0), "shin.R": (-12, 0, 0),
    })
    end = 44 if bastion else 40
    return (
        Key(1, ready), Key(2, anticipate), Key(3, sweep),
        Key(6 if bastion else 5, plant), Key(9, brace), Key(13, closed), Key(21, breathe), Key(28, closed),
        Key(end - 10 if bastion else 32, release), Key(end - 6, settle), Key(end - 2, ready), Key(end, ready),
    )


def travel_keys(body: Pose, beat: Pose, follow: Pose, *, count: int = 24, peak: int = 10) -> Tuple[Key, ...]:
    """A drive and release, with a delayed peak for boots and outer plates."""
    lag = max(2, count // 8)
    phase = (Key(1, {}), Key(peak, beat), Key(count + 1, {}))
    secondary = (Key(1, {}), Key(peak + lag, follow), Key(count + 1, {}))
    return tuple(
        Key(f, add_pose(add_pose(body, sample_keys(phase, f, True)), sample_keys(secondary, f, True)))
        for f in sorted({1, peak - lag, peak, peak + lag, count - lag, count + 1})
    )


def travel_clips() -> Tuple[Clip, ...]:
    # The countdown keeps its upright posture. Drape the armour beside the leg,
    # then let the tip float just after the chest rises.
    rest = merged(REST_FLOAT, {
        **sail((-19, -47, -23), 7, 7, 1),
        "thigh.R": (4, -4, -7), "shin.R": (-21, 0, 0),
        "thigh.L": (32, 4, 7), "shin.L": (-48, 0, 0),
    })
    rest_keys = travel_keys(rest, {
        "_loc": (0, 0, .026), "chest": (-2, -2, 0), "head": (-2, 3, 0),
        "upper_arm.L": (3, 0, 0), "wing_1": (-3, -3, -2),
    }, {"wing_2": (2, 0, 1), "wing_3": (4, 0, 2), "foot.R": (-5, 0, 0)}, count=48, peak=22)

    # The guard hand leads the approach. The bent near leg stays separate from
    # the straight trailing leg even at the game's small match scale.
    approach = merged(MOVE_FORWARD, {
        **sail((-33, -48, -18), 9, 10),
        "hips": (32, 5, -3), "chest": (6, -12, 2), "head": (-18, 8, 0),
        "upper_arm.L": (33, 0, -6), "forearm.L": (72, 0, 0),
        "upper_arm.R": (-6, 0, 8), "forearm.R": (54, 0, 0), "lance": (-8, 0, 0),
        "thigh.L": (55, 9, 12), "shin.L": (-75, 0, 0),
        "thigh.R": (-16, -6, -8), "shin.R": (-25, 0, 0),
    })
    forward = travel_keys(approach, {
        "_loc": (0, -.046, .04), "hips": (3, -3, 0), "neck": (-3, 0, 0),
        "thigh.L": (-10, 0, 0), "upper_arm.L": (-7, 0, 2), "wing_1": (7, 2, -2),
    }, {"wing_2": (5, 0, 0), "wing_3": (7, 0, -1), "shin.L": (8, 0, 0), "foot.R": (-6, 0, 0)})

    # In retreat the wing brakes the body in one measured stroke. It stays
    # behind the helmet throughout the beat, keeping the guard silhouette free.
    retreat = merged(MOVE_BACK, {
        **sail((-92, -59, 8), -6, -8, 2),
        "hips": (-18, 5, 0), "spine": (-8, 7, 0), "chest": (-6, 2, 0),
        "neck": (14, -7, 0), "head": (12, -5, 0),
        "thigh.L": (67, 6, 10), "thigh.R": (44, -8, -9),
        "shin.L": (-42, 0, 0), "shin.R": (-56, 0, 0),
    })
    back = travel_keys(retreat, {
        "hips": (-4, 3, 0), "chest": (3, 0, 0), "upper_arm.L": (9, 0, 0),
        "wing_1": (29, 8, -10), "thigh.L": (8, 0, 0), "_loc": (0, .05, .052),
    }, {"wing_2": (17, 0, -4), "wing_3": (21, 0, -4), "shin.R": (-10, 0, 0), "foot.L": (7, 0, 0)}, peak=9)

    climb = merged(MOVE_UP, {
        **sail((-46, -65, -26), 6, 8, 1),
        # Turn the chest into the climb so the wing clears the body even when retreating.
        "hips": (-2, 6, 0), "spine": (-4, 9, 0), "chest": (-4, 7, 0), "neck": (-4, -8, 0),
        "thigh.R": (-9, -4, -7), "shin.R": (-13, 0, 0),
        "thigh.L": (20, 4, 6), "shin.L": (-29, 0, 0),
        "upper_arm.L": (-5, 0, 5), "forearm.L": (30, 0, 0),
        "head": (-10, -5, 0),
    })
    up = travel_keys(climb, {
        "_loc": (0, .01, .056), "hips": (-3, 2, 0), "head": (2, 0, 0),
        "thigh.L": (-8, 0, 0), "wing_1": (5, 3, -3), "upper_arm.L": (-6, 0, 0),
    }, {"wing_2": (3, 0, 0), "wing_3": (5, 0, 0), "foot.R": (7, 0, 0), "shin.L": (6, 0, 0)})
    drop = merged(MOVE_DOWN, {
        **sail((-89, -60, -22), -12, -12, 2),
        "upper_arm.L": (45, 0, 13), "forearm.L": (48, 0, 0),
        "thigh.L": (88, 10, 15), "shin.L": (-104, 0, 0),
        "thigh.R": (41, -9, -10), "shin.R": (-81, 0, 0),
        "head": (-6, 8, 0),
    })
    down = travel_keys(drop, {
        "_loc": (0, -.02, -.052), "hips": (4, -2, 0), "neck": (-2, 0, 0),
        "thigh.R": (17, 0, 0), "thigh.L": (6, 0, 0), "wing_1": (12, -3, 4),
    }, {"wing_2": (3, 0, 2), "wing_3": (4, 0, 2), "shin.R": (-12, 0, 0), "foot.L": (-6, 0, 0)}, peak=14)
    return (
        Clip("rest", 48, rest_keys, loop=True, hover=.48, notes="Quiet countdown hover with draped plates"),
        Clip("move_forward", 24, forward, loop=True, hover=0, notes="Drive forward, leading knee unfolds"),
        Clip("move_back", 24, back, loop=True, hover=0, notes="Recoil behind a raised hand and one braking stroke"),
        Clip("move_up", 24, up, loop=True, hover=0, notes="Long climbing line, boots trailing"),
        Clip("move_down", 24, down, loop=True, hover=0, notes="Knees compress under a raised wing"),
    )


def loss_of_balance(ready: Pose) -> Tuple[Key, ...]:
    # Recoil at the shoulder. The last plate continues opening after the chest stops.
    hit = merged(BREAK_HIT, sail((-55, -50, -10), 10, 6))
    fling = merged(add_pose(hit, {
        "chest": (-4, 0, 0), "head": (5, 0, -3), "shin.R": (15, 0, 0),
    }), sail((-81, -44, -5), -10, -10))
    slump = merged(STAGGER, {**sail((-23, -50, -21), 10, 12),
        "thigh.L": (54, 0, 7), "shin.L": (-91, 0, 0),
        "thigh.R": (6, 0, -8), "shin.R": (-36, 0, 0),
    })
    return (
        Key(1, ready), Key(3, hit), Key(6, fling), Key(14, slump),
        Key(17, add_pose(slump, {"wing_3": (13, 0, 0), "head": (-7, 0, 0)})), Key(22, ready),
    )


def tumble_keys() -> Tuple[Key, ...]:
    # Open to slow the turn, tuck to accelerate. Close on a full revolution.
    wide = merged(HELPLESS_SPLAY, {**sail((-53, -52, -10), -5, -9), "hips": (0, 0, 0)})
    roll = merged(HELPLESS_FLAIL, {**sail((-29, -43, -5), 11, 7), "hips": (72, 0, 10)})
    tuck = merged(HELPLESS_SPLAY, {**sail((-27, -43, -18), 5, 13),
        "hips": (174, 0, 0), "spine": (11, 0, 3), "head": (19, -6, 7),
        "thigh.L": (71, 0, 19), "shin.L": (-82, 0, 0), "shin.R": (-20, 0, 0),
        "upper_arm.L": (38, 0, 34), "forearm.L": (58, 0, 0),
    })
    spill = merged(HELPLESS_FLAIL, {**sail((-64, -49, -5), -9, 0),
        "hips": (286, 0, -10), "upper_arm.L": (68, 0, 44), "head": (-8, 14, -6),
        "thigh.R": (48, 0, -29), "shin.R": (-53, 0, 0),
    })
    return (
        Key(1, wide, "linear"), Key(13, roll, "linear"), Key(25, tuck, "linear"),
        Key(37, spill, "linear"), Key(49, merged(wide, {"hips": (360, 0, 0)})),
    )


def climb_keys(ready: Pose) -> Tuple[Key, ...]:
    # Lead with the root. The outer plates finish opening as the feet trail.
    catch = merged(UNFURL, {**sail((-5, -55, 68), 9, 12),
        "thigh.L": (48, 0, 13), "shin.L": (-83, 0, 0),
        "thigh.R": (23, 0, -6), "shin.R": (-45, 0, 0),
    })
    rise = merged(CLIMB, {**sail((0, -52, 93), -6, -5), "shin.L": (-21, 0, 0)})
    crest = merged(CLIMB, {**sail((-9, -53, 55), 3, 5),
        "spine": (-2, 0, 0), "head": (-4, 0, 0), "_loc": (0, 0, -.02),
        "upper_arm.L": (13, 0, 12), "forearm.L": (39, 0, 0),
        "thigh.L": (24, 3, 8), "shin.L": (-44, 0, 0),
    })
    return (
        Key(1, CRUMPLED), Key(4, catch, "out"), Key(8, rise), Key(12, crest),
        Key(17, ready), Key(18, ready),
    )


def wing_demo(ready: Pose) -> Tuple[Key, ...]:
    # Show the same two shield motions and timings used by the playable clips.
    open_wing = merged(ready, sail((-76, -54, -8), -5, -8))
    parry = shield_keys(bastion=False)
    wall = shield_keys(bastion=True)
    return (
        Key(1, ready), Key(16, open_wing), Key(24, add_pose(open_wing, {"wing_3": (9, 0, 0)})),
        Key(32, ready), *(Key(32 + k.frame, k.pose, k.ease) for k in parry if k.frame <= 34),
        *(Key(68 + k.frame, k.pose, k.ease) for k in wall),
    )


def build_clips() -> None:
    # Bank the shoulder clear of the collar. The plates move little in steady flight.
    cruise = merged(GLIDE, {
        **sail((-28, -54, -14), 1, -6, -1),
        "thigh.L": (6, 0, 7), "shin.L": (-30, 0, 0),
        "thigh.R": (-10, 0, -6), "shin.R": (-14, 0, 0),
        "upper_arm.L": (-7, 0, 12), "forearm.L": (32, 0, 0),
    })
    bank = add_pose(cruise, {
        "_loc": (0, -.025, .05), "hips": (-3, 7, 1), "head": (2, -3, 0),
        "wing_1": (-9, -5, 3), "wing_2": (4, 0, 0), "wing_3": (7, 0, 0),
        "shin.L": (9, 0, 0), "foot.R": (6, 0, 0),
    })
    dash = merged(BOOST, {
        **sail((-25, -42, -28), 15, 10, 2),
        "thigh.L": (6, 3, 5), "shin.L": (-22, 0, 0),
        "thigh.R": (-14, 0, -4), "shin.R": (-9, 0, 0),
        "upper_arm.L": (-8, 0, 8), "forearm.L": (28, 0, 0),
    })
    glide, e = ik_key(cruise, shoulder_world(cruise) + Vector(GLIDE_WRIST), GLIDE_LANCE, UP, None)
    glide_drift, _ = ik_key(bank, shoulder_world(bank) + Vector(GLIDE_WRIST), GLIDE_LANCE, UP, e)
    boost_keys = []
    for body in (
        dash,
        add_pose(dash, {"hips": (3, 2, 1), "head": (-2, 0, 0), "wing_1": (3, 0, 2), "wing_3": (5, 0, 1), "_loc": (0, -.02, .024)}),
        add_pose(dash, {"wing_2": (-5, 0, 0), "wing_3": (-7, 0, 0), "shin.L": (7, 0, 0)}),
        add_pose(dash, {"hips": (-2, -2, -1), "wing_1": (-4, -3, 0), "foot.R": (6, 0, 0), "_loc": (0, .01, -.018)}),
    ):
        key, e = ik_key(body, shoulder_world(body) + Vector(GLIDE_WRIST), GLIDE_LANCE, UP, e)
        boost_keys.append(key)

    ready = vigil_idle_keys()[0].pose
    start, e = fk_hand_key(ready)

    wrist, reach = thrust_line(LAUNCH_CHAMBER_BODY, LAUNCH_EXTEND_BODY, LAUNCH_WRIST, LAUNCH_DIRECTION)
    launch_chamber, e = ik_key(LAUNCH_CHAMBER_BODY, wrist, LAUNCH_DIRECTION, UP, e)
    coil_body = add_pose(LAUNCH_CHAMBER_BODY, {"chest": (0.0, -4.0, 0.0), "_loc": (0.0, 0.02, 0.0)})
    launch_coil, e = ik_key(coil_body, wrist - LAUNCH_DIRECTION * 0.04, LAUNCH_DIRECTION, UP, e)
    lunge_body = add_pose(LAUNCH_EXTEND_BODY, {"hips": (4.0, 0.0, 0.0), "_loc": (0.0, -0.03, 0.0)})
    launch_strike, e = ik_key(lunge_body, wrist + LAUNCH_DIRECTION * reach, LAUNCH_DIRECTION, UP, e)
    launch_extend, e = ik_key(LAUNCH_EXTEND_BODY, wrist + LAUNCH_DIRECTION * (reach - 0.05), LAUNCH_DIRECTION, UP, e)
    launch_end, _ = fk_hand_key(ready, e)
    launch_push = add_pose(launch_extend, {
        "wing_1": (7, 0, 0), "wing_2": (8, 0, 0), "wing_3": (7, 0, 0),
        "shin.L": (9, 0, 0), "foot.R": (-6, 0, 0),
    })
    launch_load = add_pose(launch_coil, {
        "wing_1": (-9, 0, 4), "wing_2": (-7, 0, 0), "wing_3": (4, 0, 0),
        "head": (-3, 0, 0),
    })

    lift = sample_keys((Key(1, start), Key(7, launch_chamber), Key(10, launch_load)), 4, False)
    launch_lift = merged(lift, sail((-78, -48, 3), -4, 3))

    dunk_start, e = fk_hand_key(ready)
    dunk_dip, e = fk_hand_key(merged(DUNK_ANTICIPATION, {"thigh.R": (18, -6, -8)}), e)
    # The hand rises before travelling out and down. Gameplay samples the impact
    # at frame 20 to aim the whole clip, so give the actor a forward reach there.
    def arc_key(body: Pose, offset: Vec3, elevation: float, prev: Euler) -> Tuple[Pose, Euler]:
        angle = math.radians(elevation)
        direction = Vector((0, -math.cos(angle), math.sin(angle)))
        return ik_key(body, shoulder_world(body) + Vector(offset), direction, UP, prev)

    dunk_chamber, e = arc_key(DUNK_CHAMBER_BODY, (-.38, -.17, .27), 42, e)
    peak_body = add_pose(DUNK_CHAMBER_BODY, {"spine": (-4, 0, 0), "_loc": (0, 0, .03)})
    dunk_peak, e = arc_key(peak_body, (-.26, -.12, .42), 63, e)
    drive_body = add_pose(DUNK_THRUST_BODY, {"hips": (3, 0, 0), "_loc": (0, -.03, -.03)})
    # A hit can jump directly from 17 to 21. Start the downswing in startup.
    sweep_body = merged(mix_pose(peak_body, drive_body, .51), sail((-85, -48, -6), -8, -4))
    dunk_sweep, e = arc_key(sweep_body, (-.28, -.4, .14), 6, e)
    dunk_drive, e = arc_key(drive_body, (-.14, -.48, -.18), -31, e)
    dunk_thrust, e = arc_key(DUNK_THRUST_BODY, (-.17, -.42, -.29), -44, e)
    recoil_body = add_pose(DUNK_THRUST_BODY, {"hips": (-4, 0, 0), "_loc": (0, 0, .03)})
    dunk_recoil, e = arc_key(recoil_body, (-.23, -.36, -.22), -41, e)
    dunk_end, _ = fk_hand_key(ready, e)
    dip = merged(dunk_dip, sail((-34, -45, -16), 12, 8))
    wind = sample_keys((Key(1, dunk_start), Key(6, dip), Key(12, dunk_chamber), Key(14, dunk_peak)), 10, False)
    dunk_lift = merged(wind, sail((-99, -49, 13), -12, -8))

    KEY_POSES.update(
        {
            "glide": glide,
            "boost": boost_keys[0],
            "launch_chamber": launch_chamber,
            "launch_extend": launch_extend,
            "dunk_chamber": dunk_chamber,
            "dunk_thrust": dunk_thrust,
        }
    )
    S.clips = (
        Clip("idle", 48, vigil_idle_keys(), loop=True, hover=0.18, notes="coiled hover, left wing half open, boot and outer plate follow the rise"),
        *travel_clips(),
        Clip(
            "glide",
            48,
            (Key(1, glide), Key(25, glide_drift), Key(49, glide)),
            loop=True,
            hover=0.0,
            camera_elevation=22.0,
            notes="soaring glide loop, wing held out flat like a bird, no flapping",
        ),
        Clip(
            "boost",
            24,
            tuple(Key(1 + 6 * i, pose) for i, pose in enumerate(boost_keys)) + (Key(25, boost_keys[0]),),
            loop=True,
            hover=0.0,
            notes="powered dash loop, wing swept back tight, buffeting at speed",
        ),
        Clip(
            "parry",
            40,
            shield_keys(bastion=False),
            hover=0.12,
            snap=1.85,
            notes="short wing deflection, high guard, return",
        ),
        Clip(
            "launch",
            36,
            (
                Key(1, start),
                Key(4, launch_lift),
                Key(7, launch_chamber),
                Key(10, launch_load),
                Key(13, launch_strike),
                Key(16, launch_push),
                Key(21, launch_extend),
                Key(26, add_pose(launch_extend, {"thigh.L": (10, 0, 0), "wing_3": (-7, 0, 0)})),
                Key(36, launch_end),
            ),
            hover=0.3,
            snap=1.4,
            notes="draw the lance back, then a straight forward lunge along its axis, hold, recover",
        ),
        Clip(
            "dunk",
            48,
            (
                Key(1, dunk_start),
                Key(6, dip),
                Key(10, dunk_lift),
                Key(12, dunk_chamber),
                Key(14, add_pose(dunk_peak, {"wing_1": (-8, 0, 2), "wing_3": (14, 0, 0)})),
                Key(17, dunk_sweep),
                Key(20, dunk_drive),
                Key(23, add_pose(dunk_thrust, {"wing_2": (13, 0, 0), "wing_3": (15, 0, 0), "shin.R": (10, 0, 0)})),
                Key(27, add_pose(dunk_recoil, {"wing_1": (-11, 0, 0), "wing_2": (-5, 0, 0), "shin.R": (-12, 0, 0)})),
                Key(31, dunk_thrust),
                Key(37, add_pose(dunk_thrust, {"wing_1": (-8, 0, 0), "thigh.L": (14, 0, 0)})),
                Key(48, dunk_end),
            ),
            hover=0.3,
            snap=1.3,
            notes="dip, lift over the shoulder and arc diagonally forward through the dunk",
        ),
        Clip(
            "wing_cycle",
            112,
            wing_demo(ready),
            camera_azimuth=40.0,
            hover=0.12,
            hover_cycles=2.0,
            snap=1.85,
            notes="open the wing, parry, brace in Bastion, return to hover",
        ),
        Clip(
            "bastion",
            44,
            shield_keys(bastion=True),
            hover=0.12,
            snap=1.85,
            notes="Guard Bastion: shoulder turn into a closed wing shield, brace, release",
        ),
        Clip(
            "break",
            22,
            loss_of_balance(ready),
            hover=0.2,
            snap=1.4,
            notes="guard knocked open: head snaps back, wing flung wide, then a hunched stagger",
        ),
        Clip(
            "helpless",
            48,
            tumble_keys(),
            loop=True,
            hover=0.0,
            notes="launched and tumbling end over end, limbs and wing loose",
        ),
        # The dunk plays these at their own pace: dunked over the plunge, recover over the
        # climb (0.675 s each of the game's 1.35 s recovery). Reviewed from the dunk view,
        # turned toward the camera.
        Clip(
            "dunked",
            17,
            (Key(1, ready), Key(2, GUT_HIT, "out"), Key(4, GUT_HIT_PEAK), Key(7, GUT_FLAIL_A), Key(10, GUT_FLAIL_B), Key(13, GUT_FLAIL_A), Key(17, CRUMPLED)),
            hover=0.0,
            snap=1.4,
            camera_azimuth=-30.0,
            camera_elevation=22.0,
            notes="gut-punched down the well: folded around the blow, limbs and wing thrown at the dunker, flailing, then tucking",
        ),
        Clip(
            "recover",
            18,
            climb_keys(ready),
            hover=0.4,
            camera_azimuth=-30.0,
            camera_elevation=22.0,
            notes="the wing snaps open to catch him, he drives back up on his thrusters and settles into the hover",
        ),
    )


# Real-time effect cues per clip, in clip frames (24 fps, first frame 1). Windows are
# inclusive; single-frame cues fire once when playback crosses them. The game maps each
# gameplay phase onto a frame range of these clips (src/view/fighter3d/clipMapping.ts),
# so the cues double as the fighter's readability language:
#   charge  - wind-up tell: light gathers into the lance tip (startup frames)
#   thrust, impact, lift - the attack is live
#   shield, wall, flare  - guard and Guard Bastion
#   exposed - vulnerable: blade sputters, eyes dim, rim goes cold (recovery, stagger, launched)
#   boost, trail, tumble, shatter, slam, unfurl - movement and reactions
FX_EVENTS: Dict[str, List[Dict[str, object]]] = {
    "idle": [],
    "rest": [],
    "glide": [{"type": "trail", "start": 1, "end": 48}],
    "boost": [{"type": "boost", "start": 1, "end": 24}],
    "move_forward": [],
    "move_back": [],
    "move_up": [],
    "move_down": [],
    "launch": [
        {"type": "charge", "start": 3, "end": 10},
        {"type": "thrust", "start": 10, "end": 16},
        {"type": "impact", "frame": 13},
        {"type": "exposed", "start": 17, "end": 36},
    ],
    "dunk": [
        {"type": "charge", "start": 6, "end": 17},
        {"type": "lift", "start": 9, "end": 17},
        {"type": "thrust", "start": 17, "end": 23},
        {"type": "impact", "frame": 20},
        {"type": "exposed", "start": 24, "end": 48},
    ],
    "parry": [{"type": "shield", "start": 4, "end": 30}, {"type": "flare", "frame": 8}],
    "wing_cycle": [
        {"type": "trail", "start": 8, "end": 32},
        {"type": "shield", "start": 36, "end": 64},
        {"type": "flare", "frame": 42},
        {"type": "wall", "start": 70, "end": 94},
    ],
    "bastion": [
        {"type": "wall", "start": 4, "end": 32},
        {"type": "flare", "frame": 8},
        {"type": "exposed", "start": 34, "end": 44},
    ],
    "break": [{"type": "shatter", "frame": 3}, {"type": "exposed", "start": 4, "end": 22}],
    "helpless": [{"type": "tumble", "start": 1, "end": 48}, {"type": "exposed", "start": 1, "end": 48}],
    "dunked": [{"type": "slam", "frame": 2}, {"type": "exposed", "start": 1, "end": 17}],
    "recover": [{"type": "exposed", "start": 1, "end": 3}, {"type": "unfurl", "frame": 4}, {"type": "trail", "start": 5, "end": 14}],
}












# --------------------------------------------------------------------------------------
# Clipping check
# --------------------------------------------------------------------------------------

CHECK_PAIRS: Tuple[Tuple[str, str], ...] = (
    ("wing", "torso"),
    ("wing", "head"),
    ("wing", "arm.L"),
    ("wing", "arm.R"),
    ("wing", "leg.L"),
    ("wing", "leg.R"),
    ("lance", "torso"),
    ("lance", "head"),
    ("lance", "arm.L"),
    ("lance", "arm.R"),
    ("lance", "leg.L"),
    ("lance", "leg.R"),
    ("lance", "wing"),
    ("arm.L", "head"),
    ("arm.R", "head"),
    ("hand.R", "head"),
    ("hand.R", "torso"),
    ("leg.L", "leg.R"),
)








# --------------------------------------------------------------------------------------
# Scene, camera and rendering
# --------------------------------------------------------------------------------------














GAME_VIEW = -62.0
TURNAROUND = (Shot("front", 0.0), Shot("three_quarter", -40.0), Shot("side", -90.0), Shot("back", 180.0))
WING_STATES: Dict[str, Pose] = {
    "cape": FLOAT_BASE,
    "spread": merged(FLOAT_BASE, WING_SPREAD_OPEN),
    "guard": GUARD,
    "wall": WALL,
}


def render_stills(camera: bpy.types.Object) -> None:
    apply_pose({})
    for shot in TURNAROUND:
        place_camera(camera, shot)
        render_to(STILLS_DIR / f"turnaround_{shot.name}.png")
    for shot in (
        Shot("face_front", 0.0, 0.0, (0.0, -0.02, 1.76), None, 85.0, (800, 800), 1.0),
        Shot("face_three_quarter", -38.0, 4.0, (0.0, -0.02, 1.76), None, 85.0, (800, 800), 1.0),
        Shot("face_side", -90.0, 0.0, (0.0, 0.02, 1.77), None, 85.0, (800, 800), 1.0),
        Shot("bust_front", 0.0, 4.0, (0.0, 0.0, 1.36), 0.95, size=(900, 900)),
        Shot("bust_game", GAME_VIEW, 6.0, (0.0, 0.0, 1.36), 0.95, size=(900, 900)),
        Shot("bust_back", 180.0, 4.0, (0.0, 0.0, 1.36), 0.95, size=(900, 900)),
        Shot("legs_game", GAME_VIEW, 4.0, (0.0, 0.0, 0.55), 1.2, size=(900, 900)),
    ):
        place_camera(camera, shot)
        render_to(STILLS_DIR / f"{shot.name}.png")
    lance = Shot("lance", -90.0, 4.0, tuple(lance_grip() + LANCE_DIRECTION * 0.45), 1.9, size=(900, 900))
    place_camera(camera, lance)
    render_to(STILLS_DIR / "lance.png")
    for state, pose in WING_STATES.items():
        apply_pose(pose)
        for label, azimuth in (("game", GAME_VIEW), ("left", 40.0)):
            place_camera(camera, Shot(label, azimuth, 8.0, (0.0, 0.0, 1.05), 3.2, size=(800, 800)))
            render_to(STILLS_DIR / f"wing_{state}_{label}.png")
        place_camera(camera, Shot("back", 150.0, 8.0, (0.25, 0.2, 1.05), 1.7, size=(800, 900)))
        render_to(STILLS_DIR / f"wing_{state}_back.png")
    for state in ("float", "glide", "launch_extend", "dunk_thrust", "guard", "wall"):
        apply_pose(KEY_POSES[state])
        place_camera(camera, Shot("lineup", GAME_VIEW, 8.0, (0.0, -0.1, 0.95), 3.0, size=(360, 360)))
        render_to(STILLS_DIR / f"lineup_{state}.png")
    apply_pose({})


def render_poses(camera: bpy.types.Object, names: Sequence[str] = ()) -> None:
    for name, pose in KEY_POSES.items():
        if names and name not in names:
            continue
        apply_pose(pose)
        for label, azimuth in (("game", GAME_VIEW), ("front", -20.0), ("left", 40.0)):
            place_camera(camera, Shot(label, azimuth, 8.0, (0.0, 0.0, 1.0), 3.4, size=(420, 420)))
            render_to(POSES_DIR / f"{name}_{label}.png")
    apply_pose({})










S.prefix = "VG"
S.asset_id = ASSET_ID
S.collection_name = "Vanguard"
S.palette = PALETTE
S.bones = BONES
S.group_for_bone = group_for_bone
S.springs = SPRINGS
S.hover_motion = hover_motion
S.ik_chains = (IkChain("hand_ik.R", "forearm.R", "hand.R", "_ik", "_ik_loc"),)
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
        # The opening calls build_character() directly. Keep its approved
        # silhouette and surfaces independent of the in-game close-ups.
        from vanguard_detail import build_game_armour
        build_game_armour(HEAD_CENTER, wing_axes, segment_length, WING_CURVE)
    if S.style == "toon":
        apply_outlines()
        # The cap uses two surface materials before its ink slot.
        bpy.data.objects["wing_end_plate"].modifiers["Outline"].material_offset = 2
    S.rig.data.pose_position = "POSE"
    calibrate_pole()
    build_clips()
    for clip in S.clips:
        bake_clip(clip)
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
