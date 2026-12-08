"""Model, rig and animate Vanguard design v2 from one scripted Blender source.

Run with Blender 5.2.0 from the repository root:
  blender --background --factory-startup --python art/source/blender/vanguard_model_v2.py
  blender ... --python art/source/blender/vanguard_model_v2.py -- --stills --poses guard,wall
  blender ... --python art/source/blender/vanguard_model_v2.py -- --clips idle,parry --check

Then compose the review sheets and GIFs with the system Python (needs Pillow):
  python3 art/source/blender/vanguard_model_v2_review.py

Design changes from canon v1 (art/reference/vanguard/README.md), requested 2026-12-07/08:
- the single left-shoulder wing is a jointed, curved wing of plates and primary feathers.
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

import json
import math
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Callable, Dict, List, Optional, Sequence, Tuple

import bmesh
import bpy
from mathutils import Euler, Matrix, Vector
from mathutils.bvhtree import BVHTree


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

Vec3 = Tuple[float, float, float]
Vec2 = Tuple[float, float]
Pose = Dict[str, Vec3]
Weights = Dict[str, float]

FRONT: Vec3 = (0.0, -1.0, 0.0)
BACK: Vec3 = (0.0, 1.0, 0.0)
UP: Vec3 = (0.0, 0.0, 1.0)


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
MATERIALS: Dict[str, bpy.types.Material] = {}
STYLE = "toon"

# Cel shading: bands multiply the base colour; shadows lean cool, like the painted sheets.
TOON_BANDS = ((0.0, (0.50, 0.56, 0.82)), (0.16, (0.78, 0.82, 0.95)), (0.48, (1.0, 1.0, 1.0)))
TOON_RIM = (0.10, 0.15, 0.28)
TOON_OUTLINE = "#0a0e1c"
TOON_OUTLINE_WIDTH = 0.009
TOON_BRIGHTEN = 1.18
NO_OUTLINE = ("glow", "energy", "energy_halo")


def rgba(hex_color: str) -> Tuple[float, float, float, float]:
    value = hex_color.lstrip("#")
    # Hex values are authored in sRGB; Blender material inputs are linear.
    channels = []
    for offset in (0, 2, 4):
        c = int(value[offset : offset + 2], 16) / 255.0
        channels.append(c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4)
    return (channels[0], channels[1], channels[2], 1.0)


def ramp(nodes, stops: Sequence[Tuple[float, Sequence[float]]]) -> bpy.types.Node:
    node = nodes.new("ShaderNodeValToRGB")
    node.color_ramp.interpolation = "CONSTANT"
    elements = node.color_ramp.elements
    elements[0].position, elements[0].color = stops[0][0], (*stops[0][1], 1.0)
    elements[1].position, elements[1].color = stops[-1][0], (*stops[-1][1], 1.0)
    for position, color in stops[1:-1]:
        elements.new(position).color = (*color, 1.0)
    return node


def add_colour(tree, current, colour_socket) -> bpy.types.NodeSocket:
    node = tree.nodes.new("ShaderNodeVectorMath")
    node.operation = "ADD"
    tree.links.new(current, node.inputs[0])
    tree.links.new(colour_socket, node.inputs[1])
    return node.outputs["Vector"]


def light_bands(tree, shader_type: str, stops) -> bpy.types.NodeSocket:
    """Quantise one light response (diffuse or gloss) into flat colour bands."""
    try:
        shader = tree.nodes.new(shader_type)
    except RuntimeError:
        # Blender 4+ merged Glossy into the Anisotropic node type.
        shader = tree.nodes.new("ShaderNodeBsdfAnisotropic")
    if "Color" in shader.inputs:
        shader.inputs["Color"].default_value = (1.0, 1.0, 1.0, 1.0)
    to_rgb = tree.nodes.new("ShaderNodeShaderToRGB")
    tree.links.new(shader.outputs[0], to_rgb.inputs[0])
    bands = ramp(tree.nodes, stops)
    tree.links.new(to_rgb.outputs["Color"], bands.inputs["Fac"])
    return bands.outputs["Color"], shader


def build_toon_material(name: str, spec: Dict[str, object]) -> bpy.types.Material:
    material = bpy.data.materials.new(name=f"VG_{name}")
    material.use_nodes = True
    material.diffuse_color = rgba(spec["base"])
    tree = material.node_tree
    tree.nodes.clear()
    output = tree.nodes.new("ShaderNodeOutputMaterial")
    emission = tree.nodes.new("ShaderNodeEmission")
    if "emission" in spec:
        # Glows stay flat and bright; cel shading only applies to lit surfaces.
        emission.inputs["Color"].default_value = rgba(spec["emission"])
        emission.inputs["Strength"].default_value = min(2.2, float(spec["strength"]))
        surface = emission.outputs[0]
        if "alpha" in spec:
            transparent = tree.nodes.new("ShaderNodeBsdfTransparent")
            mix = tree.nodes.new("ShaderNodeMixShader")
            mix.inputs[0].default_value = spec["alpha"]
            tree.links.new(transparent.outputs[0], mix.inputs[1])
            tree.links.new(emission.outputs[0], mix.inputs[2])
            surface = mix.outputs[0]
            material.surface_render_method = "BLENDED"
        tree.links.new(surface, output.inputs["Surface"])
        return material
    base = [min(1.0, c * TOON_BRIGHTEN) for c in rgba(spec["base"])[:3]]
    bands, _ = light_bands(tree, "ShaderNodeBsdfDiffuse", TOON_BANDS)
    tint = tree.nodes.new("ShaderNodeVectorMath")
    tint.operation = "MULTIPLY"
    tint.inputs[0].default_value = base
    tree.links.new(bands, tint.inputs[1])
    current = tint.outputs["Vector"]
    metallic = float(spec.get("metallic", 0.0))
    if metallic > 0.1:
        # One hard highlight band; brighter on steel than on painted armour.
        strength = 0.55 if metallic > 0.5 else 0.2
        gloss, shader = light_bands(tree, "ShaderNodeBsdfGlossy", ((0.0, (0.0, 0.0, 0.0)), (0.6, (strength, strength * 1.05, strength * 1.2))))
        shader.inputs["Roughness"].default_value = 0.28
        current = add_colour(tree, current, gloss)
    facing = tree.nodes.new("ShaderNodeLayerWeight")
    facing.inputs["Blend"].default_value = 0.35
    rim = ramp(tree.nodes, ((0.0, (0.0, 0.0, 0.0)), (0.82, TOON_RIM)))
    tree.links.new(facing.outputs["Facing"], rim.inputs["Fac"])
    current = add_colour(tree, current, rim.outputs["Color"])
    tree.links.new(current, emission.inputs["Color"])
    emission.inputs["Strength"].default_value = 1.0
    tree.links.new(emission.outputs[0], output.inputs["Surface"])
    return material


def build_outline_material() -> bpy.types.Material:
    material = bpy.data.materials.new(name="VG_outline")
    material.use_nodes = True
    material.use_backface_culling = True
    tree = material.node_tree
    tree.nodes.clear()
    output = tree.nodes.new("ShaderNodeOutputMaterial")
    emission = tree.nodes.new("ShaderNodeEmission")
    emission.inputs["Color"].default_value = rgba(TOON_OUTLINE)
    tree.links.new(emission.outputs[0], output.inputs["Surface"])
    return material


def apply_outlines() -> None:
    """Inverted-hull ink lines: a flipped, back-face-culled shell around each part.

    The shell renders but stays out of the viewport evaluation used by projection and
    the clipping check.
    """
    for obj in PARTS:
        if obj.data.materials[0].name.removeprefix("VG_") in NO_OUTLINE:
            continue
        outline = obj.modifiers.new("Outline", "SOLIDIFY")
        outline.thickness = TOON_OUTLINE_WIDTH
        outline.offset = 1.0
        outline.use_flip_normals = True
        outline.use_rim = False
        outline.material_offset = 1
        outline.show_viewport = False
        outline.show_render = True


def build_materials() -> None:
    if STYLE == "toon":
        for name, spec in PALETTE.items():
            MATERIALS[name] = build_toon_material(name, spec)
        MATERIALS["outline"] = build_outline_material()
        return
    for name, spec in PALETTE.items():
        material = bpy.data.materials.new(name=f"VG_{name}")
        material.use_nodes = True
        material.diffuse_color = rgba(spec["base"])
        shader = material.node_tree.nodes["Principled BSDF"]
        shader.inputs["Base Color"].default_value = rgba(spec["base"])
        shader.inputs["Metallic"].default_value = spec.get("metallic", 0.0)
        shader.inputs["Roughness"].default_value = spec.get("roughness", 0.5)
        if "emission" in spec:
            shader.inputs["Emission Color"].default_value = rgba(spec["emission"])
            shader.inputs["Emission Strength"].default_value = spec["strength"]
        if "alpha" in spec:
            shader.inputs["Alpha"].default_value = spec["alpha"]
            material.surface_render_method = "BLENDED"
        MATERIALS[name] = material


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
# Primary feathers hang from the last joint, offset across the wing (leading edge first).
FEATHER_OFFSETS: Tuple[float, ...] = (0.13, 0.05, -0.03)
FEATHER_LENGTH = 0.4

LANCE_DIRECTION = Vector((-0.12, -0.62, -0.78)).normalized()
# Blade tip, in metres from the grip along the lance.
LANCE_TIP_T = 1.46


@dataclass(frozen=True)
class BoneSpec:
    name: str
    head: Vec3
    tail: Vec3
    parent: Optional[str]
    roll_hint: Vec3


def mirrored(point: Vec3 | Vector, sign: int) -> Vec3:
    return (point[0] * sign, point[1], point[2])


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


def feather_root(index: int) -> Vector:
    _, u_axis, _, _ = wing_axes(2)
    return Vector(WING_POINTS[3]) + u_axis * FEATHER_OFFSETS[index]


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
    _, _, v_axis, _ = wing_axes(2)
    for index in range(len(FEATHER_OFFSETS)):
        root = feather_root(index)
        specs.append(BoneSpec(f"wing_feather_{index + 1}", tuple(root), tuple(root + v_axis * FEATHER_LENGTH), "wing_3", FRONT))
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
RIG: Optional[bpy.types.Object] = None
COLLECTION: Optional[bpy.types.Collection] = None
PARTS: List[bpy.types.Object] = []
FX_OBJECTS: List[bpy.types.Object] = []


def build_rig() -> bpy.types.Object:
    global RIG
    data = bpy.data.armatures.new("VanguardRig")
    data.display_type = "STICK"
    rig = bpy.data.objects.new("VanguardRig", data)
    COLLECTION.objects.link(rig)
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
    RIG = rig
    return rig


def calibrate_pole() -> None:
    """Pick the IK pole angle whose elbow matches the FK elbow in the hover pose."""
    best = (1e9, 0.0)
    for angle in (-180.0, -135.0, -90.0, -45.0, 0.0, 45.0, 90.0, 135.0):
        RIG.pose.bones["forearm.R"].constraints["IK"].pole_angle = math.radians(angle)
        fk_pose, _ = fk_hand_key(FLOAT_BASE)
        evaluate(merged(fk_pose, {"_ik": (0.0, 0.0, 0.0)}))
        fk_elbow = pose_bone_world("forearm.R").to_translation()
        evaluate(merged(fk_pose, {"_ik": (1.0, 0.0, 0.0)}))
        error = (pose_bone_world("forearm.R").to_translation() - fk_elbow).length
        best = min(best, (error, angle))
    RIG.pose.bones["forearm.R"].constraints["IK"].pole_angle = math.radians(best[1])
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


def finish_part(
    name: str,
    mesh: bpy.types.Mesh,
    material: str,
    bone: Optional[str],
    *,
    weights: Optional[Sequence[Weights]] = None,
    group: Optional[str] = None,
    smooth: bool = True,
    subsurf: int = 0,
    bevel: float = 0.0,
    flat_faces: Sequence[int] = (),
) -> bpy.types.Object:
    bm = bmesh.new()
    bm.from_mesh(mesh)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(mesh)
    bm.free()
    for polygon in mesh.polygons:
        polygon.use_smooth = smooth
    for index in flat_faces:
        mesh.polygons[index].use_smooth = False
    mesh.materials.append(MATERIALS[material])
    if "outline" in MATERIALS:
        mesh.materials.append(MATERIALS["outline"])
    obj = bpy.data.objects.new(name, mesh)
    COLLECTION.objects.link(obj)
    obj.parent = RIG
    if weights is None:
        vertex_group = obj.vertex_groups.new(name=bone)
        vertex_group.add(list(range(len(mesh.vertices))), 1.0, "REPLACE")
    else:
        groups: Dict[str, bpy.types.VertexGroup] = {}
        for index, vertex_weights in enumerate(weights):
            for bone_name, weight in vertex_weights.items():
                if weight <= 1e-4:
                    continue
                if bone_name not in groups:
                    groups[bone_name] = obj.vertex_groups.new(name=bone_name)
                groups[bone_name].add([index], weight, "REPLACE")
    armature = obj.modifiers.new("Armature", "ARMATURE")
    armature.object = RIG
    if bevel > 0.0:
        bevel_mod = obj.modifiers.new("Bevel", "BEVEL")
        bevel_mod.width = bevel
        bevel_mod.segments = 2
        bevel_mod.limit_method = "ANGLE"
        bevel_mod.angle_limit = math.radians(35.0)
        bevel_mod.harden_normals = True
    if subsurf > 0:
        sub = obj.modifiers.new("Subdivision", "SUBSURF")
        # Viewport level drives the (headless) clipping check; render level drives images.
        sub.levels = 1
        sub.render_levels = subsurf
    obj["gw_group"] = group or group_for_bone(bone)
    PARTS.append(obj)
    return obj


def part_from_data(name: str, verts, faces, material: str, bone: Optional[str], **kwargs) -> bpy.types.Object:
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata([tuple(v) for v in verts], [], faces)
    mesh.update()
    return finish_part(name, mesh, material, bone, **kwargs)


@dataclass(frozen=True)
class Sec:
    """One loft cross-section: position along the axis, half-width, half-depth, offsets, shape."""

    t: float
    w: float
    d: float
    fo: float = 0.0  # offset along the section's front axis
    so: float = 0.0  # offset along the section's lateral axis
    p: float = 2.0  # superellipse exponent: 1 diamond, 2 ellipse, >2 boxier


def section_frame(axis: Vector, front_hint: Vec3) -> Tuple[Vector, Vector]:
    """Front axis follows the hint; lateral completes the frame. Stable along bent chains."""
    front = Vector(front_hint) - axis * Vector(front_hint).dot(axis)
    if front.length < 0.2:
        front = Vector(UP) - axis * axis.z
    front.normalize()
    return front.cross(axis).normalized(), front


def ring(center: Vector, lat: Vector, front: Vector, sec: Sec, segments: int) -> List[Vector]:
    exponent = 2.0 / sec.p
    points = []
    for k in range(segments):
        theta = 2.0 * math.pi * k / segments
        c, s = math.cos(theta), math.sin(theta)
        x = sec.w * math.copysign(abs(c) ** exponent, c)
        z = sec.d * math.copysign(abs(s) ** exponent, s)
        points.append(center + lat * (x + sec.so) + front * (z + sec.fo))
    return points


def lofted_mesh(rings: Sequence[List[Vector]], centers: Sequence[Vector], axes: Sequence[Vector], radii: Tuple[float, float], cap: float):
    segments = len(rings[0])
    verts = [v for r in rings for v in r]
    faces: List[Tuple[int, ...]] = []
    for i in range(len(rings) - 1):
        for k in range(segments):
            k2 = (k + 1) % segments
            faces.append((i * segments + k, i * segments + k2, (i + 1) * segments + k2, (i + 1) * segments + k))
    verts.append(centers[0] - axes[0] * cap * radii[0])
    verts.append(centers[-1] + axes[-1] * cap * radii[1])
    start_cap, end_cap = len(verts) - 2, len(verts) - 1
    tail = (len(rings) - 1) * segments
    for k in range(segments):
        k2 = (k + 1) % segments
        faces.append((start_cap, k2, k))
        faces.append((end_cap, tail + k, tail + k2))
    return verts, faces


def loft(
    name: str,
    start: Vec3 | Vector,
    end: Vec3 | Vector,
    sections: Sequence[Sec],
    material: str,
    bone: str,
    *,
    segments: int = 20,
    front_hint: Vec3 = FRONT,
    cap: float = 0.45,
    subsurf: int = 2,
    smooth: bool = True,
) -> bpy.types.Object:
    """Rigid loft of superellipse rings along start->end. Section t is a fraction of the length."""
    a = Vector(start)
    axis_vec = Vector(end) - a
    length = axis_vec.length
    axis = axis_vec.normalized()
    lat, front = section_frame(axis, front_hint)
    rings, centers = [], []
    for sec in sections:
        center = a + axis * (sec.t * length)
        centers.append(center)
        rings.append(ring(center, lat, front, sec, segments))
    radii = (min(sections[0].w, sections[0].d), min(sections[-1].w, sections[-1].d))
    verts, faces = lofted_mesh(rings, centers, [axis] * len(rings), radii, cap)
    return part_from_data(name, verts, faces, material, bone, subsurf=subsurf, smooth=smooth)


def bone_loft(name: str, bone: str, sections: Sequence[Sec], material: str, **kwargs) -> bpy.types.Object:
    spec = BONES[bone]
    return loft(name, spec.head, spec.tail, sections, material, bone, **kwargs)


def smoothstep(x: float) -> float:
    x = min(1.0, max(0.0, x))
    return x * x * (3.0 - 2.0 * x)


def chain_loft(
    name: str,
    joints: Sequence[Vec3 | Vector],
    bones: Sequence[str],
    sections: Sequence[Sec],
    material: str,
    *,
    blends: Sequence[float],
    group: str,
    segments: int = 22,
    front_hint: Vec3 = FRONT,
    cap: float = 0.45,
    subsurf: int = 2,
) -> bpy.types.Object:
    """Continuous skin along a bone chain. Section t is metres along the chain.

    Each ring is weighted to its segment's bone and cross-fades to the next bone over
    +/- blends[k] metres around joint k, so the surface bends smoothly instead of gapping.
    """
    pts = [Vector(p) for p in joints]
    dirs = [(pts[i + 1] - pts[i]).normalized() for i in range(len(pts) - 1)]
    cumulative = [0.0]
    for i in range(len(pts) - 1):
        cumulative.append(cumulative[-1] + (pts[i + 1] - pts[i]).length)
    rings, centers, axes, ring_weights = [], [], [], []
    for sec in sections:
        index = 0
        for i in range(len(dirs)):
            if cumulative[i] <= sec.t:
                index = i
        center = pts[index] + dirs[index] * (sec.t - cumulative[index])
        axis = dirs[index]
        weights: Weights = {bones[index]: 1.0}
        for k in range(1, len(dirs)):
            width = blends[k - 1]
            offset = sec.t - cumulative[k]
            if abs(offset) < width:
                x = smoothstep((offset + width) / (2.0 * width))
                axis = dirs[k - 1].lerp(dirs[k], x).normalized()
                weights = {bones[k - 1]: 1.0 - x}
                weights[bones[k]] = weights.get(bones[k], 0.0) + x
        lat, front = section_frame(axis, front_hint)
        rings.append(ring(center, lat, front, sec, segments))
        centers.append(center)
        axes.append(axis)
        ring_weights.append(weights)
    radii = (min(sections[0].w, sections[0].d), min(sections[-1].w, sections[-1].d))
    verts, faces = lofted_mesh(rings, centers, axes, radii, cap)
    vertex_weights = [w for w in ring_weights for _ in range(segments)] + [ring_weights[0], ring_weights[-1]]
    return part_from_data(name, verts, faces, material, None, weights=vertex_weights, group=group, subsurf=subsurf)


ShapeFn = Callable[[float, float, float], Vec3]


def sculpt_sphere(
    name: str,
    center: Vec3 | Vector,
    radii: Vec3,
    material: str,
    bone: str,
    *,
    shape: Optional[ShapeFn] = None,
    box: float = 0.0,
    rotation: Vec3 = (0.0, 0.0, 0.0),
    cuts: int = 6,
    subsurf: int = 2,
) -> bpy.types.Object:
    """Quad-sphere deformed by an analytic shape function in unit space, then scaled."""
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=2.0)
    bmesh.ops.subdivide_edges(bm, edges=bm.edges[:], cuts=cuts, use_grid_fill=True)
    matrix = Euler(tuple(math.radians(v) for v in rotation)).to_matrix()
    origin = Vector(center)
    for vert in bm.verts:
        cube = vert.co.copy()
        unit = cube.normalized().lerp(cube, box)
        x, y, z = unit
        if shape is not None:
            x, y, z = shape(x, y, z)
        vert.co = origin + matrix @ Vector((x * radii[0], y * radii[1], z * radii[2]))
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    return finish_part(name, mesh, material, bone, subsurf=subsurf)


def polygon_area(points: Sequence[Vec2]) -> float:
    return 0.5 * sum(
        points[i][0] * points[(i + 1) % len(points)][1] - points[(i + 1) % len(points)][0] * points[i][1]
        for i in range(len(points))
    )


def inset_polygon(points: Sequence[Vec2], distance: float) -> List[Vec2]:
    """Mitred inward offset of a simple polygon."""
    pts = [Vector(p) for p in points]
    if polygon_area(points) < 0:
        pts.reverse()
    count = len(pts)
    lines = []
    for i in range(count):
        p0, p1 = pts[i], pts[(i + 1) % count]
        edge = (p1 - p0).normalized()
        lines.append((p0 + Vector((-edge.y, edge.x)) * distance, edge))
    result = []
    for i in range(count):
        (q0, d0), (q1, d1) = lines[i - 1], lines[i]
        denom = d0.x * d1.y - d0.y * d1.x
        if abs(denom) < 1e-9:
            result.append(tuple(q1))
            continue
        diff = q1 - q0
        t = (diff.x * d1.y - diff.y * d1.x) / denom
        result.append(tuple(q0 + d0 * t))
    return result


def subdivide_outline(points: Sequence[Vec2], samples: int) -> List[Vec2]:
    """Add points along each edge in proportion to its length, keeping every corner."""
    pts = [Vector(p) for p in points]
    lengths = [(pts[(i + 1) % len(pts)] - pts[i]).length for i in range(len(pts))]
    total = sum(lengths)
    result: List[Vec2] = []
    for i, p0 in enumerate(pts):
        p1 = pts[(i + 1) % len(pts)]
        steps = max(1, round(samples * lengths[i] / total))
        for step in range(steps):
            result.append(tuple(p0.lerp(p1, step / steps)))
    return result


RING_SCALES = (1.0, 0.68, 0.36)


def filled_polygon(outline: Sequence[Vec2], samples: int) -> Tuple[List[Tuple[float, float, float]], List[Tuple[int, ...]], int]:
    """Fill an outline with concentric rings toward its centroid: (a, b, ring scale) coords."""
    pts = subdivide_outline(outline, samples)
    cx = sum(p[0] for p in pts) / len(pts)
    cy = sum(p[1] for p in pts) / len(pts)
    coords = [(cx + (x - cx) * s, cy + (y - cy) * s, s) for s in RING_SCALES for x, y in pts]
    coords.append((cx, cy, 0.0))
    count = len(pts)
    center = len(coords) - 1
    faces: List[Tuple[int, ...]] = []
    for r in range(len(RING_SCALES) - 1):
        for k in range(count):
            faces.append((r * count + k, r * count + (k + 1) % count, (r + 1) * count + (k + 1) % count, (r + 1) * count + k))
    last = (len(RING_SCALES) - 1) * count
    for k in range(count):
        faces.append((last + k, last + (k + 1) % count, center))
    return coords, faces, count


def solid_from_layers(front: List[Vector], back: List[Vector], faces: List[Tuple[int, ...]], rim: int):
    """Join two filled layers into a closed solid; returns verts, faces and rim face indices."""
    offset = len(front)
    all_faces = list(faces) + [tuple(i + offset for i in face) for face in faces]
    rim_faces = []
    for k in range(rim):
        rim_faces.append(len(all_faces))
        all_faces.append((k, offset + k, offset + (k + 1) % rim, (k + 1) % rim))
    return front + back, all_faces, rim_faces


def plate(
    name: str,
    outline: Sequence[Vec2],
    origin: Vec3 | Vector,
    u_axis: Vector,
    v_axis: Vector,
    thickness: float,
    material: str,
    bone: str,
    *,
    normal_offset: float = 0.0,
    bevel: float = 0.003,
    taper: Optional[Tuple[str, float]] = None,
    curve: float = 0.0,
    curve_mid: Optional[float] = None,
    samples: int = 28,
) -> bpy.types.Object:
    """Plate from a 2D outline in the (u, v) plane, extruded along u x v.

    taper=("u" or "v", ratio) thins the plate toward the far end of that axis.
    curve bends the plate about the v axis, pulling its u edges back against the normal.
    """
    o = Vector(origin)
    normal = u_axis.cross(v_axis).normalized()
    us = [p[0] for p in outline]
    mid = curve_mid if curve_mid is not None else 0.5 * (min(us) + max(us))

    def local_thickness(a: float, b: float) -> float:
        if taper is None:
            return thickness
        axis = 0 if taper[0] == "u" else 1
        values = [p[axis] for p in outline]
        x = ((a, b)[axis] - min(values)) / max(1e-9, max(values) - min(values))
        return thickness * (1.0 + (taper[1] - 1.0) * min(1.0, max(0.0, x)))

    coords, faces, rim = filled_polygon(outline, samples)
    layers = []
    for side in (0.5, -0.5):
        layers.append(
            [o + u_axis * a + v_axis * b + normal * (normal_offset + side * local_thickness(a, b) - curve * (a - mid) ** 2) for a, b, _ in coords]
        )
    verts, all_faces, rim_faces = solid_from_layers(layers[0], layers[1], faces, rim)
    return part_from_data(name, verts, all_faces, material, bone, smooth=True, bevel=bevel, flat_faces=rim_faces)


class Projector:
    """Map 2D plate coordinates onto a part's evaluated surface by ray casting."""

    def __init__(self, target: bpy.types.Object, origin: Vec3, u_axis: Vec3, v_axis: Vec3, ray: Vec3):
        bpy.context.view_layer.update()
        depsgraph = bpy.context.evaluated_depsgraph_get()
        self.bvh = BVHTree.FromObject(target.evaluated_get(depsgraph), depsgraph)
        self.origin = Vector(origin)
        self.u = Vector(u_axis)
        self.v = Vector(v_axis)
        self.ray = Vector(ray).normalized()

    def __call__(self, a: float, b: float) -> Tuple[Vector, Vector]:
        start = self.origin + self.u * a + self.v * b
        hit, normal, _, _ = self.bvh.ray_cast(start, self.ray, 4.0)
        if hit is None:
            hit, normal, _, _ = self.bvh.find_nearest(start + self.ray * 1.0)
        if normal.dot(self.ray) > 0.0:
            normal = -normal
        return hit, normal


def front_projector(target: bpy.types.Object) -> Projector:
    return Projector(target, (0.0, -1.0, 0.0), (1.0, 0.0, 0.0), (0.0, 0.0, 1.0), BACK)


def back_projector(target: bpy.types.Object) -> Projector:
    return Projector(target, (0.0, 1.0, 0.0), (1.0, 0.0, 0.0), (0.0, 0.0, 1.0), FRONT)


def side_projector(target: bpy.types.Object, sign: int) -> Projector:
    """Outline coordinates are (y, z); sign +1 projects onto the character's left side."""
    return Projector(target, (sign * 1.0, 0.0, 0.0), (0.0, 1.0, 0.0), (0.0, 0.0, 1.0), (-sign * 1.0, 0.0, 0.0))


def shell_patch(
    name: str,
    outline: Sequence[Vec2],
    projector: Projector,
    material: str,
    bone: str,
    *,
    out: float = 0.01,
    inn: float = 0.01,
    bulge: float = 0.0,
    samples: int = 28,
) -> bpy.types.Object:
    """Raised plate conformed to a surface. bulge domes the centre outward (lens eyes)."""
    coords, faces, rim = filled_polygon(outline, samples)
    hits = [projector(a, b) for a, b, _ in coords]
    # Lean offsets toward the viewer on grazing surfaces so silhouette edges don't spike out.
    lift = [(normal - projector.ray).normalized() for _, normal in hits]
    front = [hit + d * (out + bulge * (1.0 - s * s)) for (hit, _), d, (_, _, s) in zip(hits, lift, coords)]
    back = [hit - d * inn for (hit, _), d in zip(hits, lift)]
    verts, all_faces, rim_faces = solid_from_layers(front, back, faces, rim)
    return part_from_data(name, verts, all_faces, material, bone, smooth=True, flat_faces=rim_faces)


def mirror_outline(points: Sequence[Vec2]) -> List[Vec2]:
    return [(-x, y) for x, y in points]


def oval(center: Vec2, axis: Vec2, half_length: float, half_width: float, *, points: int = 16, squareness: float = 2.4, taper: float = 1.0) -> List[Vec2]:
    """Rounded plate outline laid along a 2D axis, like a muscle lobe.

    squareness is the superellipse exponent (2 ellipse, higher boxier); taper < 1 narrows
    the outline toward the +axis end.
    """
    c, a = Vector(center), Vector(axis).normalized()
    n = Vector((-a.y, a.x))
    exponent = 2.0 / squareness
    outline = []
    for k in range(points):
        theta = 2.0 * math.pi * k / points
        u = half_length * math.copysign(abs(math.cos(theta)) ** exponent, math.cos(theta))
        w = half_width * math.copysign(abs(math.sin(theta)) ** exponent, math.sin(theta))
        w *= 1.0 + (taper - 1.0) * (u / half_length + 1.0) * 0.5
        outline.append(tuple(c + a * u + n * w))
    return outline


def bezier(p0: Vec3, p1: Vec3, p2: Vec3, samples: int) -> List[Vector]:
    """Quadratic Bezier from p0 to p2 pulled toward p1."""
    a, b, c = Vector(p0), Vector(p1), Vector(p2)
    return [a * (1 - t) ** 2 + b * 2 * (1 - t) * t + c * t * t for t in (i / (samples - 1) for i in range(samples))]


def sweep(
    name: str,
    path: Sequence[Vector],
    sizes: Sequence[Tuple[float, float]],
    material: str,
    bone: str,
    *,
    front_hint: Vec3 = FRONT,
    p: float = 2.0,
    segments: int = 12,
    cap: float = 0.3,
    subsurf: int = 1,
) -> bpy.types.Object:
    """Rigid tube along a curved path; sizes are (half-width, half-depth) per path point."""
    rings, centers, axes = [], [], []
    last = len(path) - 1
    for index, point in enumerate(path):
        axis = (path[min(index + 1, last)] - path[max(index - 1, 0)]).normalized()
        lat, front = section_frame(axis, front_hint)
        w, d = sizes[index]
        rings.append(ring(point, lat, front, Sec(0.0, w, d, p=p), segments))
        centers.append(point)
        axes.append(axis)
    verts, faces = lofted_mesh(rings, centers, axes, (min(sizes[0]), min(sizes[-1])), cap)
    return part_from_data(name, verts, faces, material, bone, subsurf=subsurf)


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
    fist = PARTS[-1]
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
# as the one above ends, and the last ends at the outer primaries' edges, so the outline
# tapers without steps into the point.
FEATHER_HALF_WIDTH = 0.046
PRIMARY_SPAN = (FEATHER_OFFSETS[-1] - FEATHER_HALF_WIDTH, FEATHER_OFFSETS[0] + FEATHER_HALF_WIDTH)
WING_PLATE_EDGES: Tuple[Tuple[float, float, float, float], ...] = (
    (-0.05, 0.28, -0.12, 0.27),
    (-0.12, 0.27, -0.10, 0.23),
    (-0.10, 0.23, PRIMARY_SPAN[0], PRIMARY_SPAN[1]),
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


# Primaries: three blades below the last plate whose tops follow its seam and whose tips
# lean in to meet in one point under the seam apexes. The middle one is longest.
FEATHER_LENGTHS: Tuple[float, ...] = (0.45, 0.50, 0.45)


def feather_outline(index: int) -> List[Vec2]:
    offset, length, w = FEATHER_OFFSETS[index], FEATHER_LENGTHS[index], FEATHER_HALF_WIDTH
    lean = SEAM_APEX_U - offset  # tip offset across the wing, toward the shared point
    top = [(u - offset, v) for u, v in seam_edge(segment_length(2), offset - w, offset + w, -segment_length(2) - SEAM_OVERLAP)]
    return top + [
        (w * 0.92 + lean * 0.45, length * 0.45),
        (lean + 0.008, length - 0.03),
        (lean, length),
        (lean - 0.008, length - 0.03),
        (-w * 0.92 + lean * 0.45, length * 0.45),
    ]


def feather_tip(index: int) -> Vector:
    _, u_axis, v_axis, _ = wing_axes(2)
    return feather_root(index) + u_axis * (SEAM_APEX_U - FEATHER_OFFSETS[index]) + v_axis * (FEATHER_LENGTHS[index] - 0.02)


WING_CURVE = 0.9  # plate edges wrap forward around the body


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
    _, u_axis, v_axis, _ = wing_axes(2)
    for index in range(len(FEATHER_OFFSETS)):
        outline = feather_outline(index)
        root = feather_root(index)
        # Feather coordinates start at the feather root, so shift the shared curve centre.
        local_mid = curve_mid - FEATHER_OFFSETS[index]
        wing_plate(f"wing_feather_{index + 1}", outline, root, u_axis, v_axis, f"wing_feather_{index + 1}", 0.08 + 0.02 * index, local_mid)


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
    ("fx_wing_tip", "wing_feather_1", lambda: feather_tip(0)),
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
        COLLECTION.objects.link(anchor)
        anchor.empty_display_type = "SPHERE"
        anchor.empty_display_size = 0.03
        anchor.parent = RIG
        anchor.parent_type = "BONE"
        anchor.parent_bone = bone
        bpy.context.view_layer.update()
        anchor.matrix_world = Matrix.Translation(where())
        FX_OBJECTS.append(anchor)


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
#   wing_feather_*: Z fans a feather within the wing's plane.
#   foot: -X points the toes. lance: +X raises the tip, Y spins it, Z swings it sideways.
#   "_loc" offsets the whole body in world metres.


def merged(base: Pose, overrides: Pose) -> Pose:
    pose = dict(base)
    pose.update(overrides)
    return pose


def add_pose(a: Pose, b: Pose) -> Pose:
    result = dict(a)
    for name, offset in b.items():
        result[name] = tuple(x + y for x, y in zip(result.get(name, (0.0, 0.0, 0.0)), offset))
    return result


WING_CAPE: Pose = {"wing_1": (0.0, 0.0, 9.0), "wing_2": (0.0, 0.0, -3.0)}
WING_TUCK: Pose = {"wing_1": (-28.0, 0.0, -2.0), "wing_2": (6.0, 0.0, 0.0), "wing_3": (6.0, 0.0, 0.0)}
WING_GUARD: Pose = {
    "wing_1": (115.0, 0.0, 18.0),
    "wing_2": (-120.0, 35.0, 0.0),
    "wing_3": (8.0, 0.0, 0.0),
    "wing_feather_1": (0.0, 0.0, -6.0),
    "wing_feather_2": (0.0, 0.0, -14.0),
    "wing_feather_3": (0.0, 0.0, -22.0),
}
# Wall: the wing arches up over the shoulder, then its outer segments drop in front.
WING_WALL: Pose = {
    "wing_1": (122.0, -90.0, 50.0),
    "wing_2": (-40.0, 0.0, 30.0),
    "wing_3": (-10.0, 0.0, 24.0),
    "wing_feather_1": (0.0, 0.0, 6.0),
    "wing_feather_2": (0.0, 0.0, 14.0),
    "wing_feather_3": (0.0, 0.0, 22.0),
}
# Spread: the wing rises above and behind the body (relative to the torso) and stands on
# its leading edge, so the game camera sees the full span like a bird's upstroke.
WING_SPREAD_UP: Pose = {
    "wing_1": (-112.0, -70.0, 24.0),
    "wing_2": (0.0, 0.0, 10.0),
    "wing_3": (0.0, 0.0, 12.0),
    "wing_feather_1": (0.0, 0.0, -15.0),
    "wing_feather_2": (0.0, 0.0, 12.0),
    "wing_feather_3": (0.0, 0.0, 41.0),
}
# Upright spread: out, back and a little up, so it reads from the game camera and his left.
WING_SPREAD_OPEN: Pose = {
    "wing_1": (-20.0, -60.0, 100.0),
    "wing_2": (0.0, 0.0, 8.0),
    "wing_3": (0.0, 0.0, 10.0),
    "wing_feather_1": (0.0, 0.0, -13.0),
    "wing_feather_2": (0.0, 0.0, 12.0),
    "wing_feather_3": (0.0, 0.0, 39.0),
}
WING_SPREAD_DOWN: Pose = {
    "wing_1": (-28.0, -70.0, 28.0),
    "wing_2": (0.0, 0.0, 14.0),
    "wing_3": (0.0, 0.0, 12.0),
    "wing_feather_1": (0.0, 0.0, -7.0),
    "wing_feather_2": (0.0, 0.0, 8.0),
    "wing_feather_3": (0.0, 0.0, 25.0),
}

FLOAT_BASE: Pose = merged(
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
    "wing_feather_1": (0.0, 0.0, -6.0),
    "wing_feather_2": (0.0, 0.0, 10.0),
    "wing_feather_3": (0.0, 0.0, 26.0),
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
        "wing_feather_2": (0.0, 0.0, 3.0),
        "wing_feather_3": (0.0, 0.0, 6.0),
        "thigh.L": (3.0, 0.0, 0.0),
        "shin.R": (-6.0, 0.0, 0.0),
    },
)

# Boost: a powered dash. Steeper than the glide, wing swept back tight like a stooping
# falcon with the primaries flared, legs together and the lance couched forward.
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
    "wing_feather_1": (0.0, 0.0, -4.0),
    "wing_feather_2": (0.0, 0.0, 6.0),
    "wing_feather_3": (0.0, 0.0, 14.0),
}
# Buffeting at speed: small, fast, uneven shakes rather than a smooth cycle.
BOOST_SHAKE_A: Pose = add_pose(BOOST, {"hips": (2.0, 0.0, 1.5), "wing_1": (3.0, 0.0, -3.0), "wing_feather_3": (0.0, 0.0, 4.0), "shin.L": (5.0, 0.0, 0.0), "_loc": (0.0, 0.0, 0.02)})
BOOST_SHAKE_B: Pose = add_pose(BOOST, {"hips": (-1.5, 0.0, -1.0), "wing_1": (-2.0, 0.0, 2.0), "wing_feather_2": (0.0, 0.0, -3.0), "shin.R": (4.0, 0.0, 0.0), "_loc": (0.0, 0.0, -0.015)})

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
        "thigh.L": (60.0, 0.0, 5.0),
        "shin.L": (-100.0, 0.0, 0.0),
        "thigh.R": (46.0, 0.0, -4.0),
        "shin.R": (-85.0, 0.0, 0.0),
        "wing_1": (-12.0, 0.0, 16.0),
        "_loc": (0.0, 0.05, 0.0),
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
        "thigh.L": (-12.0, 0.0, 3.0),
        "shin.L": (-25.0, 0.0, 0.0),
        "foot.L": (-50.0, 0.0, 0.0),
        "thigh.R": (-28.0, 0.0, -3.0),
        "shin.R": (-12.0, 0.0, 0.0),
        "foot.R": (-50.0, 0.0, 0.0),
        **WING_TUCK,
        "_loc": (0.0, -0.14, 0.02),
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
        "thigh.L": (70.0, 0.0, 8.0),
        "shin.L": (-110.0, 0.0, 0.0),
        "thigh.R": (44.0, 0.0, -2.0),
        "shin.R": (-80.0, 0.0, 0.0),
        **WING_SPREAD_UP,
        "_loc": (0.0, 0.0, 0.10),
    },
)
DUNK_THRUST_BODY: Pose = merged(
    FLOAT_BASE,
    {
        # Unwound past square into the dive, so the stab rides the whole body's turn.
        "hips": (62.0, 22.0, -10.0),
        "spine": (8.0, 10.0, -4.0),
        "chest": (6.0, 16.0, -6.0),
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
        **WING_TUCK,
        "_loc": (0.0, 0.0, -0.12),
    },
)

# Thrust lines: wrist position at the chamber (relative to the right shoulder, metres)
# and the lance direction. The thrust drives the wrist straight along that direction.
LAUNCH_WRIST: Vec3 = (-0.05, 0.14, -0.30)
LAUNCH_DIRECTION = Vector((0.0, -1.0, 0.12)).normalized()
# Out to his side and a little forward, so the wound-up body turns inside the lance line.
DUNK_WRIST: Vec3 = (-0.34, -0.16, 0.20)
DUNK_DIRECTION = Vector((0.0, -0.3, -1.0)).normalized()
IK_REACH = 0.55

KEY_POSES: Dict[str, Pose] = {
    "rest": {},
    "float": FLOAT_BASE,
    "spread": merged(FLOAT_BASE, WING_SPREAD_OPEN),
    "guard": GUARD,
    "wall": WALL,
    "glide": GLIDE,
}


def mix_pose(a: Pose, b: Pose, weight: float) -> Pose:
    result: Pose = {}
    for name in set(a) | set(b):
        va = a.get(name, (0.0, 0.0, 0.0))
        vb = b.get(name, (0.0, 0.0, 0.0))
        result[name] = tuple(x + (y - x) * weight for x, y in zip(va, vb))
    return result


def ease(kind: str, x: float) -> float:
    if kind == "linear":
        return x
    if kind == "in":
        return x * x * x
    if kind == "out":
        return 1.0 - (1.0 - x) ** 3
    if kind == "back":
        # Ease out with a small overshoot that settles back onto the key.
        c1 = 1.4
        return 1.0 + (c1 + 1.0) * (x - 1.0) ** 3 + c1 * (x - 1.0) ** 2
    return x * x * (3.0 - 2.0 * x)


@dataclass(frozen=True)
class Key:
    frame: float
    pose: Pose
    ease: str = "spline"  # spline flows through keys; inout/in/out/back/linear ease per segment


def key_slope(v0: Optional[float], v1: float, v2: Optional[float], t0: float, t1: float, t2: float) -> float:
    """Monotone slope at a key: zero at extrema and holds, so motion never overshoots a key.

    Overshoot is authored as explicit keys instead, which keeps holds perfectly still.
    """
    if v0 is None or v2 is None:
        return 0.0
    s0 = (v1 - v0) / (t1 - t0)
    s1 = (v2 - v1) / (t2 - t1)
    if s0 * s1 <= 0.0:
        return 0.0
    slope = 0.5 * (s0 + s1)
    return math.copysign(min(abs(slope), 3.0 * min(abs(s0), abs(s1))), slope)


def sample_keys(keys: Sequence[Key], frame: float, loop: bool = False) -> Pose:
    if frame <= keys[0].frame:
        return keys[0].pose
    if frame >= keys[-1].frame:
        return keys[-1].pose
    index = max(i for i in range(len(keys) - 1) if keys[i].frame <= frame)
    a, b = keys[index], keys[index + 1]
    x = (frame - a.frame) / (b.frame - a.frame)
    if b.ease != "spline":
        return mix_pose(a.pose, b.pose, ease(b.ease, x))
    period = keys[-1].frame - keys[0].frame
    before = keys[index - 1] if index > 0 else (Key(keys[-2].frame - period, keys[-2].pose) if loop else None)
    after = keys[index + 2] if index + 2 < len(keys) else (Key(keys[1].frame + period, keys[1].pose) if loop else None)
    duration = b.frame - a.frame
    h00, h10 = 2 * x**3 - 3 * x**2 + 1, x**3 - 2 * x**2 + x
    h01, h11 = -2 * x**3 + 3 * x**2, x**3 - x**2
    zero = (0.0, 0.0, 0.0)
    result: Pose = {}
    for name in set(a.pose) | set(b.pose):
        p1, p2 = a.pose.get(name, zero), b.pose.get(name, zero)
        p0 = before.pose.get(name, zero) if before else None
        p3 = after.pose.get(name, zero) if after else None
        values = []
        for c in range(3):
            m1 = key_slope(p0[c] if p0 else None, p1[c], p2[c], before.frame if before else 0.0, a.frame, b.frame)
            m2 = key_slope(p1[c], p2[c], p3[c] if p3 else None, a.frame, b.frame, after.frame if after else 0.0)
            values.append(h00 * p1[c] + h10 * m1 * duration + h01 * p2[c] + h11 * m2 * duration)
        result[name] = tuple(values)
    return result


# Secondary motion: each listed bone chases its keyed target as a damped spring
# (frequency in Hz, damping ratio). Stiff, well-damped springs keep the spine tight;
# loose ones give the wing and feathers overshoot and settle. Unlisted channels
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
    # through the pauldron; the outer segments and feathers stay loose.
    "wing_1": (3.0, 0.7),
    "wing_2": (2.2, 0.38),
    "wing_3": (1.9, 0.34),
    "wing_feather_1": (1.7, 0.3),
    "wing_feather_2": (1.6, 0.3),
    "wing_feather_3": (1.5, 0.3),
}


def simulate_springs(targets: Sequence[Pose], loop: bool, snap: float) -> List[Pose]:
    """Run each sprung channel through a damped spring chasing its per-frame target.

    Loops run three cycles and keep the last, so the springs have settled into the cycle.
    """
    substeps = 8
    h = 1.0 / (24.0 * substeps)
    state: Dict[str, Tuple[List[float], List[float]]] = {
        name: (list(targets[0].get(name, (0.0, 0.0, 0.0))), [0.0, 0.0, 0.0]) for name in SPRINGS
    }
    result: List[Pose] = []
    for cycle in range(3 if loop else 1):
        result = []
        for target in targets:
            pose = dict(target)
            for name, (frequency, damping) in SPRINGS.items():
                goal = target.get(name, (0.0, 0.0, 0.0))
                position, velocity = state[name]
                omega = 2.0 * math.pi * frequency * snap
                for _ in range(substeps):
                    for c in range(3):
                        velocity[c] += (omega * omega * (goal[c] - position[c]) - 2.0 * damping * omega * velocity[c]) * h
                        position[c] += velocity[c] * h
                pose[name] = tuple(position)
            result.append(pose)
    return result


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
        "wing_feather_2": (0.0, 0.0, wave(2, 1.1, 1.5)),
        "wing_feather_3": (0.0, 0.0, wave(1, 2.6, 3.0)),
        "lance": (wave(1, 1.8, 2.0), wave(2, 0.4, 2.0), 0.0),
    }


@dataclass(frozen=True)
class Clip:
    name: str
    frames: int
    keys: Tuple[Key, ...]
    loop: bool = False
    camera_azimuth: float = -62.0
    camera_elevation: float = 8.0
    hover: float = 1.0
    hover_cycles: float = 1.0
    snap: float = 1.0  # scales spring stiffness; above 1 keeps fast moves crisp
    notes: str = ""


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
        "wing_feather_1": (0.0, 0.0, -10.0),
        "wing_feather_2": (0.0, 0.0, 14.0),
        "wing_feather_3": (0.0, 0.0, 34.0),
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
        **WING_TUCK,
        "_loc": (0.0, 0.0, -0.05),
    },
)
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


CLIPS: Tuple[Clip, ...] = ()


def pose_bone_world(name: str) -> Matrix:
    return RIG.matrix_world @ RIG.pose.bones[name].matrix


def evaluate(pose: Pose) -> None:
    apply_pose(pose)
    bpy.context.view_layer.update()


def lance_frame(direction: Vector, up_hint: Vec3) -> Matrix:
    """Orthonormal frame with the lance axis as Y and the blade's broad side facing X."""
    lat, front = section_frame(direction, up_hint)
    return Matrix((lat, direction, front)).transposed()


def hand_ik_channels(world: Matrix, compat: Optional[Euler]) -> Tuple[Pose, Euler]:
    basis = RIG.data.bones["hand_ik.R"].matrix_local.inverted() @ world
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
    hand_rest = RIG.data.bones["hand.R"].matrix_local.to_3x3()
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
    return RIG.matrix_world @ RIG.pose.bones["upper_arm.R"].head


def thrust_line(chamber: Pose, extended: Pose, wrist_offset: Vec3, direction: Vector) -> Tuple[Vector, float]:
    """Chamber wrist point and how far along the lance axis the arm can drive from it."""
    wrist = shoulder_world(chamber) + Vector(wrist_offset)
    to_wrist = wrist - shoulder_world(extended)
    b = 2.0 * to_wrist.dot(direction)
    c = to_wrist.dot(to_wrist) - IK_REACH**2
    return wrist, (-b + math.sqrt(max(0.0, b * b - 4.0 * c))) / 2.0


def build_clips() -> None:
    global CLIPS
    glide, e = ik_key(GLIDE, shoulder_world(GLIDE) + Vector(GLIDE_WRIST), GLIDE_LANCE, UP, None)
    glide_drift, _ = ik_key(GLIDE_DRIFT, shoulder_world(GLIDE_DRIFT) + Vector(GLIDE_WRIST), GLIDE_LANCE, UP, e)
    boost_keys = []
    for body in (BOOST, BOOST_SHAKE_A, BOOST, BOOST_SHAKE_B):
        key, e = ik_key(body, shoulder_world(body) + Vector(GLIDE_WRIST), GLIDE_LANCE, UP, e)
        boost_keys.append(key)

    start, e = fk_hand_key(FLOAT_BASE)

    wrist, reach = thrust_line(LAUNCH_CHAMBER_BODY, LAUNCH_EXTEND_BODY, LAUNCH_WRIST, LAUNCH_DIRECTION)
    launch_chamber, e = ik_key(LAUNCH_CHAMBER_BODY, wrist, LAUNCH_DIRECTION, UP, e)
    coil_body = add_pose(LAUNCH_CHAMBER_BODY, {"chest": (0.0, -4.0, 0.0), "_loc": (0.0, 0.02, 0.0)})
    launch_coil, e = ik_key(coil_body, wrist - LAUNCH_DIRECTION * 0.04, LAUNCH_DIRECTION, UP, e)
    lunge_body = add_pose(LAUNCH_EXTEND_BODY, {"hips": (4.0, 0.0, 0.0), "_loc": (0.0, -0.03, 0.0)})
    launch_strike, e = ik_key(lunge_body, wrist + LAUNCH_DIRECTION * reach, LAUNCH_DIRECTION, UP, e)
    launch_extend, e = ik_key(LAUNCH_EXTEND_BODY, wrist + LAUNCH_DIRECTION * (reach - 0.05), LAUNCH_DIRECTION, UP, e)
    launch_end, _ = fk_hand_key(FLOAT_BASE, e)

    dunk_start, e = fk_hand_key(FLOAT_BASE)
    dunk_dip, e = fk_hand_key(DUNK_ANTICIPATION, e)
    wrist, reach = thrust_line(DUNK_CHAMBER_BODY, DUNK_THRUST_BODY, DUNK_WRIST, DUNK_DIRECTION)
    dunk_chamber, e = ik_key(DUNK_CHAMBER_BODY, wrist, DUNK_DIRECTION, FRONT, e)
    peak_body = add_pose(DUNK_CHAMBER_BODY, {"spine": (-4.0, 0.0, 0.0), "_loc": (0.0, 0.0, 0.03)})
    dunk_peak, e = ik_key(peak_body, wrist - DUNK_DIRECTION * 0.06, DUNK_DIRECTION, FRONT, e)
    drive_body = add_pose(DUNK_THRUST_BODY, {"hips": (6.0, 0.0, 0.0), "_loc": (0.0, 0.0, -0.04)})
    dunk_drive, e = ik_key(drive_body, wrist + DUNK_DIRECTION * reach, DUNK_DIRECTION, FRONT, e)
    dunk_thrust, e = ik_key(DUNK_THRUST_BODY, wrist + DUNK_DIRECTION * (reach - 0.04), DUNK_DIRECTION, FRONT, e)
    recoil_body = add_pose(DUNK_THRUST_BODY, {"hips": (-6.0, 0.0, 0.0), "_loc": (0.0, 0.0, 0.03)})
    dunk_recoil, e = ik_key(recoil_body, wrist + DUNK_DIRECTION * (reach - 0.12), DUNK_DIRECTION, FRONT, e)
    dunk_end, _ = fk_hand_key(FLOAT_BASE, e)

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
    CLIPS = (
        Clip("idle", 48, (Key(1, FLOAT_BASE), Key(49, FLOAT_BASE)), loop=True, notes="hover loop, wing draped as a half cape"),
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
            (
                Key(1, FLOAT_BASE),
                Key(4, GUARD_PASS),
                Key(8, GUARD_OVERSHOOT),
                Key(11, guard_settle(GUARD)),
                Key(14, GUARD),
                Key(28, GUARD),
                Key(33, GUARD_PASS),
                Key(40, FLOAT_BASE),
            ),
            hover=0.5,
            snap=1.5,
            notes="wing whips over the shoulder and wraps the left forearm, holds, returns",
        ),
        Clip(
            "launch",
            36,
            (
                Key(1, start),
                Key(7, launch_chamber),
                Key(10, launch_coil),
                Key(13, launch_strike),
                Key(16, launch_extend),
                Key(26, launch_extend),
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
                Key(6, dunk_dip),
                Key(13, dunk_chamber),
                Key(17, dunk_peak),
                Key(20, dunk_drive),
                Key(23, dunk_thrust),
                Key(27, dunk_recoil),
                Key(31, dunk_thrust),
                Key(37, dunk_thrust),
                Key(48, dunk_end),
            ),
            hover=0.3,
            snap=1.3,
            notes="dip, wing lifts him as the lance is raised point-down, then a straight downward stab into a dive",
        ),
        Clip(
            "wing_cycle",
            112,
            (
                Key(1, FLOAT_BASE),
                Key(8, SPREAD_PASS),
                Key(16, merged(FLOAT_BASE, WING_SPREAD_OPEN)),
                Key(30, merged(FLOAT_BASE, WING_SPREAD_OPEN)),
                Key(36, GUARD_PASS),
                Key(42, GUARD_OVERSHOOT),
                Key(46, GUARD),
                Key(56, GUARD),
                Key(63, GUARD_PASS),
                Key(74, WALL),
                Key(88, WALL),
                Key(97, WALL_RETURN),
                Key(106, FLOAT_BASE),
                Key(112, FLOAT_BASE),
            ),
            camera_azimuth=40.0,
            hover=0.6,
            hover_cycles=2.0,
            notes="half cape -> spread -> guard -> wall -> half cape, seen from his left",
        ),
        Clip(
            "bastion",
            44,
            (
                Key(1, FLOAT_BASE),
                Key(4, BASTION_PASS),
                Key(7, BASTION_PLANT),
                Key(10, BASTION),
                Key(28, BASTION),
                Key(36, WALL_RETURN),
                Key(44, FLOAT_BASE),
            ),
            hover=0.3,
            snap=1.5,
            notes="Guard Bastion special: the wing swings over and plants as a wall, holds, returns",
        ),
        Clip(
            "break",
            22,
            (Key(1, FLOAT_BASE), Key(3, BREAK_HIT), Key(6, add_pose(BREAK_HIT, {"chest": (-4.0, 0.0, 0.0), "wing_1": (-8.0, 0.0, 6.0)})), Key(14, STAGGER), Key(22, FLOAT_BASE)),
            hover=0.2,
            snap=1.4,
            notes="guard knocked open: head snaps back, wing flung wide, then a hunched stagger",
        ),
        Clip(
            "helpless",
            48,
            tuple(
                Key(1 + 12 * i, add_pose(HELPLESS_SPLAY if i % 2 == 0 else HELPLESS_FLAIL, {"hips": (90.0 * i, 0.0, 12.0 * math.sin(i * 1.7))}), "linear")
                for i in range(5)
            ),
            loop=True,
            hover=0.0,
            notes="launched and tumbling end over end, limbs and wing loose",
        ),
        Clip(
            "dunked",
            24,
            (Key(1, FLOAT_BASE), Key(3, DUNKED_HIT), Key(6, add_pose(DUNKED_HIT, {"spine": (6.0, 0.0, 0.0), "_loc": (0.0, 0.0, -0.04)})), Key(18, CRUMPLED), Key(24, CRUMPLED)),
            hover=0.0,
            snap=1.3,
            notes="slammed into the well: jackknife on impact, then curled tight",
        ),
        Clip(
            "recover",
            30,
            (Key(1, CRUMPLED), Key(9, UNFURL), Key(17, add_pose(FLOAT_BASE, {"wing_1": (0.0, 0.0, 10.0), "_loc": (0.0, 0.0, 0.03)})), Key(30, FLOAT_BASE)),
            hover=0.4,
            notes="the wing snaps open to catch him and he rights himself into the hover",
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
    "glide": [{"type": "trail", "start": 1, "end": 48}],
    "boost": [{"type": "boost", "start": 1, "end": 24}],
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
    "dunked": [{"type": "slam", "frame": 3}, {"type": "exposed", "start": 1, "end": 24}],
    "recover": [{"type": "exposed", "start": 1, "end": 8}, {"type": "unfurl", "frame": 9}, {"type": "trail", "start": 6, "end": 16}],
}


def root_location(world: Vec3) -> Vec3:
    # Root bone: local X = world X, local Y = world Z, local Z = world -Y.
    return (world[0], world[2], -world[1])


def apply_pose(pose: Pose) -> None:
    for pose_bone in RIG.pose.bones:
        rx, ry, rz = pose.get(pose_bone.name, (0.0, 0.0, 0.0))
        pose_bone.rotation_euler = (math.radians(rx), math.radians(ry), math.radians(rz))
        pose_bone.location = (0.0, 0.0, 0.0)
    RIG.pose.bones["root"].location = root_location(pose.get("_loc", (0.0, 0.0, 0.0)))
    RIG.pose.bones["hand_ik.R"].location = pose.get("_ik_loc", (0.0, 0.0, 0.0))
    ik = pose.get("_ik", (0.0, 0.0, 0.0))[0]
    RIG.pose.bones["forearm.R"].constraints["IK"].influence = ik
    RIG.pose.bones["hand.R"].constraints["Copy Rotation"].influence = ik


_CLIP_POSES: Dict[str, List[Pose]] = {}


def clip_poses(clip: Clip) -> List[Pose]:
    """Per-frame poses: keyed targets plus hover, then run through the springs."""
    if clip.name not in _CLIP_POSES:
        targets = []
        for frame in range(1, clip.frames + 1):
            phase = clip.hover_cycles * (frame - 1) / clip.frames
            targets.append(add_pose(sample_keys(clip.keys, frame, clip.loop), hover_motion(phase, clip.hover)))
        _CLIP_POSES[clip.name] = simulate_springs(targets, clip.loop, clip.snap)
    return _CLIP_POSES[clip.name]


def bake_clip(clip: Clip) -> bpy.types.Action:
    RIG.animation_data_create()
    action = bpy.data.actions.new(f"VG_{clip.name}")
    action.use_fake_user = True
    RIG.animation_data.action = action
    for frame, pose in enumerate(clip_poses(clip), start=1):
        apply_pose(pose)
        for pose_bone in RIG.pose.bones:
            pose_bone.keyframe_insert("rotation_euler", frame=frame)
        RIG.pose.bones["root"].keyframe_insert("location", frame=frame)
        RIG.pose.bones["hand_ik.R"].keyframe_insert("location", frame=frame)
        RIG.pose.bones["forearm.R"].constraints["IK"].keyframe_insert("influence", frame=frame)
        RIG.pose.bones["hand.R"].constraints["Copy Rotation"].keyframe_insert("influence", frame=frame)
    return action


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


def region_trees() -> Dict[str, BVHTree]:
    bpy.context.view_layer.update()
    depsgraph = bpy.context.evaluated_depsgraph_get()
    data: Dict[str, Tuple[List[Vector], List[Tuple[int, ...]]]] = {}
    for obj in PARTS:
        group = obj["gw_group"]
        if group == "mount":
            continue
        evaluated = obj.evaluated_get(depsgraph)
        mesh = evaluated.to_mesh()
        verts, polys = data.setdefault(group, ([], []))
        base = len(verts)
        matrix = obj.matrix_world
        verts.extend(matrix @ v.co for v in mesh.vertices)
        polys.extend(tuple(base + i for i in p.vertices) for p in mesh.polygons)
        evaluated.to_mesh_clear()
    return {group: BVHTree.FromPolygons(verts, polys) for group, (verts, polys) in data.items()}


def overlaps() -> Dict[str, int]:
    trees = region_trees()
    return {f"{a} x {b}": len(trees[a].overlap(trees[b])) for a, b in CHECK_PAIRS}


def check_clipping(names: Sequence[str]) -> Dict[str, Dict[str, object]]:
    """Report frames where body regions interpenetrate, above the rest-pose baseline."""
    apply_pose({})
    baseline = overlaps()
    report: Dict[str, Dict[str, object]] = {}
    for clip in CLIPS:
        if names and clip.name not in names:
            continue
        per_pair: Dict[str, List[Tuple[int, int]]] = {}
        poses = clip_poses(clip)
        for frame in range(1, clip.frames + 1, 2):
            apply_pose(poses[frame - 1])
            for pair, count in overlaps().items():
                excess = count - baseline[pair]
                if excess > 0:
                    per_pair.setdefault(pair, []).append((frame, excess))
        report[clip.name] = {
            pair: {"frames": f"{hits[0][0]}-{hits[-1][0]}", "sampledFrames": len(hits), "maxTriangles": max(c for _, c in hits)}
            for pair, hits in per_pair.items()
        }
    for name, pose in KEY_POSES.items():
        apply_pose(pose)
        hits = {pair: count - baseline[pair] for pair, count in overlaps().items() if count > baseline[pair]}
        report[f"pose:{name}"] = hits
    apply_pose({})
    report["baseline"] = baseline
    CLIPPING_PATH.parent.mkdir(parents=True, exist_ok=True)
    CLIPPING_PATH.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    for name, value in report.items():
        if name != "baseline":
            print(f"CLIPPING {name}: {json.dumps(value)}")
    return report


# --------------------------------------------------------------------------------------
# Scene, camera and rendering
# --------------------------------------------------------------------------------------


def clear_scene() -> None:
    for obj in list(bpy.data.objects):
        bpy.data.objects.remove(obj, do_unlink=True)
    for collection in (bpy.data.meshes, bpy.data.materials, bpy.data.armatures, bpy.data.cameras, bpy.data.lights, bpy.data.actions):
        for block in list(collection):
            collection.remove(block)


def aim(obj: bpy.types.Object, direction: Vector) -> None:
    obj.rotation_euler = direction.normalized().to_track_quat("-Z", "Y").to_euler()


def setup_scene() -> bpy.types.Object:
    global COLLECTION
    scene = bpy.context.scene
    COLLECTION = bpy.data.collections.new("Vanguard")
    scene.collection.children.link(COLLECTION)
    scene.render.engine = "BLENDER_EEVEE"
    scene.eevee.taa_render_samples = 32
    scene.render.film_transparent = True
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGBA"
    scene.render.fps = 24
    scene.view_settings.view_transform = "Standard" if STYLE == "toon" else "AgX"
    world = bpy.data.worlds.new("VG_World")
    world.use_nodes = True
    background = world.node_tree.nodes["Background"]
    background.inputs["Color"].default_value = (0.16, 0.18, 0.23, 1.0)
    # Toon bands read one key light only, so the world adds no ambient light.
    background.inputs["Strength"].default_value = 0.0 if STYLE == "toon" else 0.9
    scene.world = world
    if STYLE == "toon":
        # Strength pi makes a white diffuse surface read 1.0 facing the light.
        lights = (("key", math.pi, 1.0, (1.0, 1.0, 1.0), Vector((0.4, 1.0, -0.9))),)
    else:
        lights = (
            ("key", 3.2, 1.0, (1.0, 0.96, 0.9), Vector((0.5, 1.0, -1.2))),
            ("rim", 4.0, 1.0, (0.75, 0.85, 1.0), Vector((-0.7, -1.0, -0.6))),
            ("bounce", 0.8, 0.0, (1.0, 0.7, 0.45), Vector((0.0, 1.0, 0.35))),
        )
    for name, energy, specular, color, direction in lights:
        light_data = bpy.data.lights.new(name, "SUN")
        light_data.energy = energy
        light_data.specular_factor = specular
        light_data.color = color
        light_data.use_shadow = STYLE != "toon"
        light_data.angle = math.radians(6.0)
        light = bpy.data.objects.new(name, light_data)
        scene.collection.objects.link(light)
        aim(light, direction)
    camera_data = bpy.data.cameras.new("VG_Camera")
    camera = bpy.data.objects.new("VG_Camera", camera_data)
    scene.collection.objects.link(camera)
    scene.camera = camera
    return camera


@dataclass(frozen=True)
class Shot:
    name: str
    azimuth: float  # 0 = front, -90 = his right side (faces screen right), 180 = back
    elevation: float = 6.0
    target: Vec3 = (0.0, 0.0, 1.0)
    ortho: Optional[float] = 2.5  # None = perspective
    lens: float = 85.0
    size: Tuple[int, int] = (600, 900)
    distance: float = 8.0


def place_camera(camera: bpy.types.Object, shot: Shot) -> None:
    az, el = math.radians(shot.azimuth), math.radians(shot.elevation)
    target = Vector(shot.target)
    offset = Vector((math.sin(az) * math.cos(el), -math.cos(az) * math.cos(el), math.sin(el))) * shot.distance
    camera.location = target + offset
    aim(camera, -offset)
    if shot.ortho is not None:
        camera.data.type = "ORTHO"
        camera.data.ortho_scale = shot.ortho
    else:
        camera.data.type = "PERSP"
        camera.data.lens = shot.lens
    camera.data.sensor_fit = "AUTO"
    camera.data.clip_end = 100.0
    scene = bpy.context.scene
    scene.render.resolution_x, scene.render.resolution_y = shot.size
    scene.render.resolution_percentage = 100


def render_to(path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    bpy.context.scene.render.filepath = str(path)
    bpy.ops.render.render(write_still=True)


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


def render_clips(camera: bpy.types.Object, names: Sequence[str]) -> None:
    scene = bpy.context.scene
    for clip in CLIPS:
        if names and clip.name not in names:
            continue
        RIG.animation_data.action = bpy.data.actions[f"VG_{clip.name}"]
        scene.frame_start, scene.frame_end = 1, clip.frames
        place_camera(camera, Shot(clip.name, clip.camera_azimuth, clip.camera_elevation, (0.0, -0.1, 1.0), 3.5, size=(512, 512)))
        out_dir = CLIPS_DIR / clip.name
        out_dir.mkdir(parents=True, exist_ok=True)
        for old in out_dir.glob("*.png"):
            old.unlink()
        scene.render.filepath = str(out_dir / "####")
        bpy.ops.render.render(animation=True)
    RIG.animation_data.action = None
    apply_pose({})


def export_glb() -> None:
    """Skinned glTF with every baked action, for the three.js character workshop.

    Run with --style plain so materials export as standard PBR colours; the workshop
    rebuilds the cel look in its own shaders.
    """
    RIG.animation_data.action = None
    apply_pose({})
    bpy.ops.object.select_all(action="DESELECT")
    for obj in (RIG, *PARTS, *FX_OBJECTS):
        obj.select_set(True)
    bpy.context.view_layer.objects.active = RIG
    GLB_PATH.parent.mkdir(parents=True, exist_ok=True)
    bpy.ops.export_scene.gltf(
        filepath=str(GLB_PATH),
        export_format="GLB",
        use_selection=True,
        export_apply=True,
        export_animations=True,
        export_animation_mode="ACTIONS",
        export_force_sampling=True,
        export_cameras=False,
        export_lights=False,
        export_yup=True,
    )
    print(f"GLB {GLB_PATH} {GLB_PATH.stat().st_size} bytes")
    events = {"fps": 24, "clips": {f"VG_{name}": cues for name, cues in FX_EVENTS.items()}}
    FX_EVENTS_PATH.write_text(json.dumps(events, indent=2) + "\n", encoding="utf-8")


def write_metrics() -> None:
    bpy.context.view_layer.update()
    depsgraph = bpy.context.evaluated_depsgraph_get()
    triangles = 0
    for obj in PARTS:
        mesh = obj.evaluated_get(depsgraph).to_mesh()
        mesh.calc_loop_triangles()
        triangles += len(mesh.loop_triangles)
        obj.evaluated_get(depsgraph).to_mesh_clear()
    metrics = {
        "assetId": ASSET_ID,
        "blenderVersion": bpy.app.version_string,
        "parts": len(PARTS),
        "bones": len(RIG.data.bones),
        "viewportTriangles": triangles,
        "clips": {clip.name: {"frames": clip.frames, "fps": 24, "loop": clip.loop, "notes": clip.notes} for clip in CLIPS},
    }
    METRICS_PATH.parent.mkdir(parents=True, exist_ok=True)
    METRICS_PATH.write_text(json.dumps(metrics, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(metrics, indent=2))


def parse_args(argv: Sequence[str]) -> Dict[str, object]:
    args = list(argv[argv.index("--") + 1 :]) if "--" in argv else []
    options: Dict[str, object] = {"stills": False, "poses": False, "pose_names": [], "clips": None, "check": False, "save": True, "style": "toon", "export": False}
    explicit = False

    def names_after(index: int) -> Tuple[int, List[str]]:
        if index + 1 < len(args) and not args[index + 1].startswith("--"):
            return index + 1, [name for name in args[index + 1].split(",") if name]
        return index, []

    index = 0
    while index < len(args):
        arg = args[index]
        if arg == "--stills":
            options["stills"] = explicit = True
        elif arg == "--poses":
            options["poses"] = explicit = True
            index, options["pose_names"] = names_after(index)
        elif arg == "--clips":
            index, options["clips"] = names_after(index)
            explicit = True
        elif arg == "--check":
            options["check"] = explicit = True
        elif arg == "--no-save":
            options["save"] = False
        elif arg == "--style":
            index += 1
            options["style"] = args[index]
        elif arg == "--export-glb":
            options["export"] = explicit = True
            options["style"] = "plain"
        else:
            raise SystemExit(f"Unknown argument {arg!r}")
        index += 1
    if not explicit:
        options.update({"stills": True, "poses": True, "clips": [], "check": True})
    return options


def main() -> None:
    if tuple(bpy.app.version) != EXPECTED_BLENDER_VERSION:
        print(f"WARNING: expected Blender {EXPECTED_BLENDER_VERSION}, running {bpy.app.version_string}")
    options = parse_args(sys.argv)
    global STYLE
    STYLE = options["style"]
    clear_scene()
    camera = setup_scene()
    build_materials()
    build_rig()
    RIG.data.pose_position = "REST"
    build_character()
    if STYLE == "toon":
        apply_outlines()
    RIG.data.pose_position = "POSE"
    calibrate_pole()
    build_clips()
    for clip in CLIPS:
        bake_clip(clip)
    RIG.animation_data.action = None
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
