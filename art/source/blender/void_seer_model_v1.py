"""Model, rig and animate the Void Seer (working name; the purple cyclops) from one
scripted Blender source.

Run with Blender 5.2.0 from the repository root:
  blender --background --factory-startup --python art/source/blender/void_seer_model_v1.py
  blender ... --python art/source/blender/void_seer_model_v1.py -- --stills --no-save
  blender ... --python art/source/blender/void_seer_model_v1.py -- --poses idle,veil --no-save
  blender ... --python art/source/blender/void_seer_model_v1.py -- --check-only launch,parry --no-save
  blender ... --python art/source/blender/void_seer_model_v1.py -- --export-glb --no-save
  blender ... --python art/source/blender/void_seer_model_v1.py -- --lineup --no-save
  blender ... --python art/source/blender/void_seer_model_v1.py -- --clips launch,dunk --no-save
  blender ... --python art/source/blender/void_seer_model_v1.py -- --encode --frames-dir DIR --video-dir DIR
  python3 art/source/blender/void_seer_model_v1_review.py --renders DIR --out DIR
Renders go to `--out DIR` (default art/review/void_seer_model_v1; desk_render.sh passes
its job folder); the reports (metrics, clipping, sizes) go to art/review/void_seer_model_v1/.
`--clips` renders every frame at showcase quality (1080 square, plus a 540 second view);
the review script derives the strips, GIFs and the showcase video's frames from them.

Design: art/reference/void_seer/README.md, refined concept take 2
(art/reference/void_seer/concept-refined.png). James: "keep to A but more slender, with
a hint of C's insect-lizardness, assassin for sure". A whip-thin, dark bottle-green knight
with violet energy seams: a narrow crested helm with a slightly reptilian snout and one
great violet eye, a violet energy talon-blade on the right forearm, two pairs of long,
narrow, translucent violet fin-vanes on its back (not bat wings), chitin scales on the
forearms and shins, digitigrade legs, a thin segmented tail ending in a barb, and a violet
chest core. Name, house and pilot are James's call.

Construction: a thin, smoothly weighted bodysuit carries rigid armour plates, each skinned
to one bone. The fin-vanes are thin closed solids skinned along three bones each, with a
dark leading spar and glowing veins and trailing edge; the tail is a continuous core along
eight bones under one chitin collar per bone. Vanes and tail are posed with a
curve-following solver (`follow`, as on the Abyssal), in the chest's and hips' own frames,
so they ride the body's hunch; the vanes can also feather (twist about their span) so the
Fin Veil wraps the body like a cloak. Parts carry no subdivision: the game counts every
fighter against one triangle budget (about 16,000).

Shared machinery lives in gw_rig_common.py (unchanged). Nothing in this file is loaded by
the game.

USING IT FROM ANOTHER SCRIPT (the v1 names and this API are stable)
  Load: main() runs only as __main__, and importing never reads argv, so exec the whole file
  under another name (do not strip any line):
      ns = runpy.run_path(".../art/source/blender/void_seer_model_v1.py", run_name="void_seer")
      VS, common = ns, ns["common"]                     # common is gw_rig_common
  Build into the current scene (nothing is cleared) and bake the clips as VS_<name> actions:
      rig = VS["build_model"]("toon")                   # the armature; parts parent to it
      actions = VS["bake_all_clips"]()                  # {"launch": bpy action VS_launch, ...}
  Place it by moving rig (VS["S"].rig): rest pose at the origin facing -Y, 1.9 m, real
  metres. gw_rig_common.S is one shared state: build one rigged fighter per Blender process.
  Pose it:
      rig.animation_data.action = actions["dunk"]       # 24 fps, frames 1..N, or:
      VS["apply_clip"]("dunk", 19.5)                    # any clip at a (fractional) frame
      pose = VS["clip_pose"]("dunk", 19.5)              # the same as a dict, to mix or offset
      common.apply_pose(pose)                           # apply any pose dict; then key it with
                                                        # pose_bone.keyframe_insert as you like
  Clips: idle 48, glide 48, boost 24, move_forward/back/up/down 24, launch 32 (impact 10),
  dunk 48 (impact 20), void_step 40, parry 26, break 22, helpless 48, dunked 17, recover 18,
  fin_cycle 72, taichi 200. KEY_POSES holds the named key poses (idle, lunge_thrust, veil...).
  Bones (51): root; hips spine chest neck head; shoulder upper_arm forearm hand thigh shin
  foot toe (.L/.R); claw_1-3 (.L/.R); talon.R; wing_root (.L/.R); fin_upper_1-3 and
  fin_lower_1-3 (.L/.R); tail_1-8. Rotation mode YZX, degrees in a pose dict; +X swings a
  limb's tip forward (torso bones: pitch forward); "_loc" moves the root in metres.
  Pilot bone map (cinematic/pilots/gw_pilots.py rigs): hips spine chest neck head, shoulder
  upper_arm forearm hand thigh (.L/.R) copy the pilot bone of the same name by orientation;
  shin and foot follow the pilot's knee-to-ball line (digitigrade); toe follows toe.
      pose = VS["pose_from_pilot"](pilot_rig, mirror=True)       # one frame
      VS["bake_pilot_action"](pilot_rig, 1, 240, name="VS_mirror", mirror=True)
  Eye: VS["set_eye_glow"](level, frame=None): 1 normal, 3 a hard flare (adds a halo), 0 dark.
  Vanes and tail (laid on top of a body pose; the springs in baked clips add follow-through):
      pose = VS["compose"](body, VS["FIN_FLARE"], VS["TAIL_IDLE"])   # body + vanes + tail
      pose = VS["vanes"](pose, *VS["FIN_VEIL"], feather=VS["FIN_VEIL_FEATHER"])
      pose = VS["tail"](pose, VS["TAIL_CALM"])                        # offsets from its root
  Vane states: FIN_REST_IDLE, FIN_CALM, FIN_TRAIL, FIN_TIGHT, FIN_HALF, FIN_FLARE,
  FIN_RAISED, FIN_VEIL (+FIN_VEIL_FEATHER), FIN_LIMP, FIN_FLUNG, FIN_DOWNSTROKE,
  FIN_UPSTROKE; mix_aims(a, b, w) blends two. Tail curves: TAIL_IDLE(_B), TAIL_CALM,
  TAIL_STREAM(_B), TAIL_COIL, TAIL_HANG, TAIL_HIGH, TAIL_LASH*, TAIL_FLAIL_A/B; tail_sway().
  Arms by points: arm_to(pose, side, elbow, wrist, knuckle); t'ai chi forms: taichi_poses().
"""

from __future__ import annotations

import json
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
    FRONT, UP, BoneSpec, Clip, Key, Pose, S, Sec, Shot, Vec2, Vec3, Weights,
    add_pose, apply_outlines, bezier, bone_loft, build_materials, chain_loft, clear_scene,
    clip_poses, export_glb, front_projector, loft, merged, mirror_outline, mirrored,
    mix_pose, oval, parse_args, part_from_data, place_camera, plate, render_to,
    sculpt_sphere, setup_scene, shell_patch, side_projector, sweep, write_metrics,
)


ASSET_ID = "void_seer_model_v1"
EXPECTED_BLENDER_VERSION = (5, 2, 0)

SCRIPT_PATH = Path(__file__).resolve()
REPO_ROOT = SCRIPT_PATH.parents[3]
SOURCE_BLEND_PATH = SCRIPT_PATH.with_suffix(".blend")
REVIEW_DIR = REPO_ROOT / "art" / "review" / ASSET_ID
METRICS_PATH = REVIEW_DIR / f"{ASSET_ID}.metrics.json"
CLIPPING_PATH = REVIEW_DIR / f"{ASSET_ID}.clipping.json"
SIZES_PATH = REVIEW_DIR / f"{ASSET_ID}.sizes.json"
# Real-time asset, beside the other fighters'. Nothing imports it yet: integration
# registers it in fighterRig.ts, clipMapping.ts and palettes.ts.
GLB_PATH = REPO_ROOT / "apps" / "game-web" / "src" / "view" / "fighter3d" / "generated" / "void-seer-v1.glb"
FX_EVENTS_PATH = GLB_PATH.with_name("void-seer-v1.fx.json")
# The other rigged fighters, imported read-only for the lineup and the thrust angles.
OTHER_FIGHTERS: Tuple[Tuple[str, str, str], ...] = (
    ("Vanguard", "vanguard-v2", "VG"),
    ("Hollow", "duelist-v1", "DU"),
    ("Abyssal", "abyssal-v1", "AB"),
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
        # Our own modes count as an explicit request: the shared parser's default ("do
        # everything") then only applies when nothing at all was asked for (see main).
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
# armor = bottle-green plate, armor_dark = chitin scales, collars and the abdomen ribs,
# undersuit = the near-black bodysuit, steel = claws, barbs and the tail hook, steel_dark =
# the talon emitter, vane spars and sockets, trim = the engraved crests, glow = the violet
# seams and vane veins, eye = the great eye, energy = the talon blade and chest core,
# energy_halo = the translucent vanes and the talon's glow.
PALETTE = {
    "armor": {"base": "#2d4a3a", "metallic": 0.45, "roughness": 0.34},
    "armor_dark": {"base": "#18291f", "metallic": 0.45, "roughness": 0.42},
    "undersuit": {"base": "#0d1411", "metallic": 0.05, "roughness": 0.65},
    "glow": {"base": "#9d4dff", "emission": "#9d4dff", "strength": 2.2},
    "eye": {"base": "#b066ff", "emission": "#b066ff", "strength": 1.8, "roughness": 0.05},
    "trim": {"base": "#97a89d", "emission": "#97a89d", "strength": 1.0, "roughness": 0.4},
    "steel": {"base": "#aeb8b2", "metallic": 0.85, "roughness": 0.25},
    "steel_dark": {"base": "#262d29", "metallic": 0.6, "roughness": 0.42},
    "energy": {"base": "#c8a0ff", "emission": "#a35cff", "strength": 2.2},
    "energy_halo": {"base": "#7a33ff", "emission": "#7a33ff", "strength": 1.8, "alpha": 0.35},
}


# --------------------------------------------------------------------------------------
# Skeleton
# --------------------------------------------------------------------------------------

# Rest pose stands at the origin facing -Y, character left +X, about 1.9 m to the top of
# the crest (the Hollow's presence; the game's 1.0 m aim pivot assumes it). Upright for
# modelling; every clip crouches it low and horizontal.
JOINTS_LEFT: Dict[str, Vec3] = {
    "clavicle": (0.03, 0.02, 1.465),
    "shoulder": (0.165, 0.03, 1.47),
    "elbow": (0.26, 0.065, 1.14),
    "wrist": (0.33, 0.03, 0.835),
    "hand_tip": (0.35, 0.0, 0.745),
    # Digitigrade: the knee juts forward, the hock (the heel, raised) back, and the long
    # metatarsal stands on the ball of the foot.
    "hip": (0.085, 0.0, 0.95),
    "knee": (0.10, -0.12, 0.63),
    "hock": (0.105, 0.07, 0.25),
    "ball": (0.105, -0.035, 0.05),
    "toe": (0.105, -0.135, 0.025),
}
TORSO_JOINTS: Tuple[Vec3, ...] = ((0.0, 0.0, 0.87), (0.0, 0.0, 0.97), (0.0, 0.01, 1.13), (0.0, 0.0, 1.30), (0.0, 0.025, 1.52), (0.0, 0.0, 1.615))
HEAD: Tuple[Vec3, Vec3] = ((0.0, 0.0, 1.615), (0.0, -0.02, 1.80))

# Three claws per hand, knuckles spread front to back across the hanging hand.
CLAW_SPREAD: Tuple[float, ...] = (-0.02, 0.0, 0.02)
CLAW_LENGTHS: Tuple[float, ...] = (0.105, 0.12, 0.10)

# The talon: a blade of violet energy out of an emitter on the outside of the right
# forearm, parallel to it and 4 cm out from it, so the fist sits beside its base.
TALON_LENGTH = 0.85
TALON_OFFSET = 0.042

# Fin-vanes: a mount on each shoulder blade carries two vanes of three bones each. The
# upper vane rises up and back, the lower one sweeps back; both are flat blades whose
# faces look sideways, so they read from the game camera's side view.
WING_ROOT: Tuple[Vec3, Vec3] = ((0.035, 0.095, 1.405), (0.075, 0.145, 1.425))
VANES: Dict[str, Dict[str, object]] = {
    "upper": {"start": (0.075, 0.145, 1.425), "dir": (0.35, 0.50, 0.79), "lengths": (0.30, 0.34, 0.36), "chord": (0.0, 0.55, -0.83), "width": 0.13},
    "lower": {"start": (0.068, 0.152, 1.385), "dir": (0.40, 0.85, -0.34), "lengths": (0.25, 0.27, 0.28), "chord": (0.0, -0.25, -0.97), "width": 0.105},
}

# The tail leaves the back of the pelvis; eight bones, thinning toward the barb.
TAIL_ROOT: Vec3 = (0.0, 0.085, 0.965)
TAIL_LENGTHS: Tuple[float, ...] = (0.17, 0.165, 0.16, 0.155, 0.15, 0.145, 0.14, 0.13)


def side_of(sign: int) -> str:
    return "L" if sign > 0 else "R"


def vane_bones(side: str, which: str) -> List[str]:
    return [f"fin_{which}_{i + 1}.{side}" for i in range(3)]


def tail_bones() -> List[str]:
    return [f"tail_{i + 1}" for i in range(len(TAIL_LENGTHS))]


def vane_joints(sign: int, which: str) -> List[Vector]:
    spec = VANES[which]
    direction = Vector(mirrored(spec["dir"], sign)).normalized()
    joints = [Vector(mirrored(spec["start"], sign))]
    for length in spec["lengths"]:
        joints.append(joints[-1] + direction * length)
    return joints


def vane_chord(sign: int, which: str) -> Vector:
    """Unit direction from the leading spar across the vane to its trailing edge (rest)."""
    spec = VANES[which]
    span = Vector(mirrored(spec["dir"], sign)).normalized()
    hint = Vector(mirrored(spec["chord"], sign))
    return (hint - span * hint.dot(span)).normalized()


def tail_joints() -> List[Vector]:
    """A gentle curve down and back, levelling out toward the barb (rest only)."""
    joints = [Vector(TAIL_ROOT)]
    count = len(TAIL_LENGTHS)
    for index, length in enumerate(TAIL_LENGTHS):
        angle = math.radians(-62.0 + 58.0 * (index + 0.5) / count)  # from +Y (back), negative down
        joints.append(joints[-1] + Vector((0.0, math.cos(angle), math.sin(angle))) * length)
    return joints


def claw_points(index: int, sign: int) -> Tuple[Vector, Vector]:
    wrist = Vector(mirrored(JOINTS_LEFT["wrist"], sign))
    tip = Vector(mirrored(JOINTS_LEFT["hand_tip"], sign))
    down = (tip - wrist).normalized()
    knuckle = tip + Vector((0.0, CLAW_SPREAD[index], 0.0)) - down * 0.008
    end = knuckle + down * CLAW_LENGTHS[index] + Vector((0.0, -0.03, 0.0))
    return knuckle, end


def talon_points() -> Tuple[Vector, Vector]:
    """Base (at the wrist, out from the forearm) and tip of the right talon, at rest."""
    elbow = Vector(mirrored(JOINTS_LEFT["elbow"], -1))
    wrist = Vector(mirrored(JOINTS_LEFT["wrist"], -1))
    axis = (wrist - elbow).normalized()
    base = wrist + Vector((-TALON_OFFSET, 0.0, 0.0)) - axis * 0.06
    return base, base + axis * TALON_LENGTH


def bone_specs() -> List[BoneSpec]:
    specs = [
        BoneSpec("root", (0.0, 0.0, 0.0), (0.0, 0.0, 0.3), None, FRONT),
        BoneSpec("hips", TORSO_JOINTS[1], TORSO_JOINTS[2], "root", FRONT),
        BoneSpec("spine", TORSO_JOINTS[2], TORSO_JOINTS[3], "hips", FRONT),
        BoneSpec("chest", TORSO_JOINTS[3], TORSO_JOINTS[4], "spine", FRONT),
        BoneSpec("neck", TORSO_JOINTS[4], HEAD[0], "chest", FRONT),
        BoneSpec("head", HEAD[0], HEAD[1], "neck", FRONT),
    ]
    for side, sign in (("L", 1), ("R", -1)):
        j = {key: mirrored(value, sign) for key, value in JOINTS_LEFT.items()}
        specs += [
            BoneSpec(f"shoulder.{side}", j["clavicle"], j["shoulder"], "chest", FRONT),
            BoneSpec(f"upper_arm.{side}", j["shoulder"], j["elbow"], f"shoulder.{side}", FRONT),
            BoneSpec(f"forearm.{side}", j["elbow"], j["wrist"], f"upper_arm.{side}", FRONT),
            BoneSpec(f"hand.{side}", j["wrist"], j["hand_tip"], f"forearm.{side}", FRONT),
            BoneSpec(f"thigh.{side}", j["hip"], j["knee"], "hips", FRONT),
            BoneSpec(f"shin.{side}", j["knee"], j["hock"], f"thigh.{side}", FRONT),
            BoneSpec(f"foot.{side}", j["hock"], j["ball"], f"shin.{side}", FRONT),
            BoneSpec(f"toe.{side}", j["ball"], j["toe"], f"foot.{side}", UP),
        ]
        for index in range(len(CLAW_SPREAD)):
            knuckle, end = claw_points(index, sign)
            specs.append(BoneSpec(f"claw_{index + 1}.{side}", tuple(knuckle), tuple(end), f"hand.{side}", FRONT))
        specs.append(BoneSpec(f"wing_root.{side}", mirrored(WING_ROOT[0], sign), mirrored(WING_ROOT[1], sign), "chest", FRONT))
        for which in VANES:
            joints = vane_joints(sign, which)
            parent = f"wing_root.{side}"
            for name, head, tail in zip(vane_bones(side, which), joints, joints[1:]):
                specs.append(BoneSpec(name, tuple(head), tuple(tail), parent, tuple(vane_chord(sign, which))))
                parent = name
    base, tip = talon_points()
    specs.append(BoneSpec("talon.R", tuple(base), tuple(tip), "forearm.R", FRONT))
    joints = tail_joints()
    parent = "hips"
    for name, head, tail in zip(tail_bones(), joints, joints[1:]):
        specs.append(BoneSpec(name, tuple(head), tuple(tail), parent, UP))
        parent = name
    return specs


CONTROL_BONES = ("root",)
BONES: Dict[str, BoneSpec] = {spec.name: spec for spec in bone_specs()}
REST: Dict[str, Matrix] = {}


def build_rig() -> bpy.types.Object:
    data = bpy.data.armatures.new("VoidSeerRig")
    data.display_type = "STICK"
    rig = bpy.data.objects.new("VoidSeerRig", data)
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
    if bone.startswith(("wing_root", "fin_")):
        return f"fin.{bone[-1]}"
    if bone.startswith("claw"):
        return f"claw.{bone[-1]}"
    if bone == "talon.R":
        return "talon"
    if bone.startswith("tail"):
        return "tail"
    if bone == "head":
        return "head"
    if bone in ("hips", "spine", "chest", "neck"):
        return "torso"
    if bone.split(".")[0] in ("shoulder", "upper_arm", "forearm", "hand"):
        return f"arm.{bone[-1]}"
    return f"leg.{bone[-1]}"


# --------------------------------------------------------------------------------------
# Posing: forward kinematics and the curve-following solver (as on the Abyssal)
# --------------------------------------------------------------------------------------


def local_matrix(pose: Pose, name: str) -> Matrix:
    rx, ry, rz = pose.get(name, (0.0, 0.0, 0.0))
    rotation = Euler((math.radians(rx), math.radians(ry), math.radians(rz)), "YZX").to_matrix().to_4x4()
    if name == "root":
        return Matrix.Translation(Vector(common.root_location(pose.get("_loc", (0.0, 0.0, 0.0))))) @ rotation
    return rotation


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


def frame_space(pose: Pose, bone: str) -> Callable[[Vec3], Vector]:
    """Map rest-pose points through a posed bone, as if they were fixed to it."""
    carry = fk(pose, bone) @ REST[bone].inverted()
    return lambda p: carry @ Vector(p)


def frame_rotation(pose: Pose, bone: str) -> Matrix:
    return (fk(pose, bone) @ REST[bone].inverted()).to_3x3()


def catmull(points: Sequence[Vector], samples: int = 14) -> List[Vector]:
    """Catmull-Rom through the points, densely sampled."""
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


def follow(pose: Pose, bones: Sequence[str], path: Sequence[Vector], compat: Optional[Pose] = None, feather: Optional[Callable[[str], Optional[Tuple[Vector, Vector]]]] = None) -> Pose:
    """Aim each chain bone at the point on `path` one bone length on from its head.

    Each bone takes the smallest swing from where its parent leaves it, so the chain never
    twists; `feather(bone)` may return (chord in the bone's rest frame, goal direction in
    armature space) to twist that bone about its own axis until its chord points as close
    to the goal as it can. `compat` keeps the Euler values continuous with another pose.
    """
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
        twist = feather(name) if feather else None
        if twist is not None:
            chord_local, goal = twist
            g = (start3 @ basis).inverted() @ goal
            delta = math.atan2(g.x, g.z) - math.atan2(chord_local.x, chord_local.z)
            basis = basis @ Matrix.Rotation(delta, 3, "Y")
        previous = (compat or {}).get(name)
        euler = basis.to_euler("YZX", Euler(tuple(math.radians(v) for v in previous), "YZX")) if previous else basis.to_euler("YZX")
        pose[name] = tuple(math.degrees(v) for v in euler)
        carried = start @ local_matrix(pose, name)
    return pose


def mirror_points(points: Sequence[Vec3]) -> List[Vec3]:
    return [(-x, y, z) for x, y, z in points]


def both(pose: Dict[str, Vec3]) -> Pose:
    """Expand {name: (x, y, z)} given for the left side into mirrored .L and .R channels."""
    out: Pose = {}
    for name, (x, y, z) in pose.items():
        out[f"{name}.L"] = (x, y, z)
        out[f"{name}.R"] = (x, -y, -z)
    return out


# --------------------------------------------------------------------------------------
# Part helpers
# --------------------------------------------------------------------------------------


def tube(name: str, start: Vector, end: Vector, sections: Sequence[Sec], material: str, bone: str, *, segments: int = 8, front_hint: Vec3 = UP, smooth: bool = True, tip: float = 0.0) -> bpy.types.Object:
    """Open-ended rigid tube of superellipse rings along start->end (section t is a fraction
    of the length); collars and seams hide their ends. `tip` > 0 closes the far end in a
    point that far beyond the last ring."""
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


def skinned_tube(name: str, path: Sequence[Vector], sizes: Sequence[Tuple[float, float]], weights: Sequence[Weights], material: str, group: str, *, front_hint: Vec3 = UP, segments: int = 6, p: float = 2.0, cap: float = 0.3) -> bpy.types.Object:
    """A tube along a path whose rings carry their own bone weights, so it bends with a
    chain instead of breaking at the joints (spars, veins, edges)."""
    rings, centers, axes = [], [], []
    last = len(path) - 1
    for index, point in enumerate(path):
        axis = (path[min(index + 1, last)] - path[max(index - 1, 0)]).normalized()
        lat, front = common.section_frame(axis, front_hint)
        w, d = sizes[index]
        rings.append(common.ring(point, lat, front, Sec(0.0, w, d, p=p), segments))
        centers.append(point)
        axes.append(axis)
    verts, faces = common.lofted_mesh(rings, centers, axes, (min(sizes[0]), min(sizes[-1])), cap)
    vertex_weights = [w for w in weights for _ in range(segments)] + [weights[0], weights[-1]]
    return part_from_data(name, verts, faces, material, None, weights=vertex_weights, group=group)


def sheet(name: str, grid: Sequence[Sequence[Vector]], weights: Sequence[Sequence[Weights]], material: str, group: str, thickness: float) -> bpy.types.Object:
    """A thin closed solid over a (rows x cols) grid of points, skinned per vertex."""
    rows, cols = len(grid) - 1, len(grid[0]) - 1
    used = [(r, c) for r in range(rows + 1) for c in range(cols + 1)]
    index = {key: i for i, key in enumerate(used)}
    normals = []
    for r, c in used:
        du = grid[r][min(c + 1, cols)] - grid[r][max(c - 1, 0)]
        dv = grid[min(r + 1, rows)][c] - grid[max(r - 1, 0)][c]
        n = du.cross(dv)
        normals.append(n.normalized() if n.length > 1e-9 else Vector((1.0, 0.0, 0.0)))
    half = thickness * 0.5
    verts = [grid[r][c] + n * half for (r, c), n in zip(used, normals)] + [grid[r][c] - n * half for (r, c), n in zip(used, normals)]
    count = len(used)
    faces: List[Tuple[int, ...]] = []
    for r in range(rows):
        for c in range(cols):
            quad = (index[(r, c)], index[(r, c + 1)], index[(r + 1, c + 1)], index[(r + 1, c)])
            faces.append(quad)
            faces.append(tuple(i + count for i in reversed(quad)))
    boundary = [(r, 0) for r in range(rows)] + [(rows, c) for c in range(cols)] + [(r, cols) for r in range(rows, 0, -1)] + [(0, c) for c in range(cols, 0, -1)]
    for k, key in enumerate(boundary):
        a, b = index[key], index[boundary[(k + 1) % len(boundary)]]
        faces.append((b, a, a + count, b + count))
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata([tuple(v) for v in verts], [], faces)
    mesh.update()
    vertex_weights = [weights[r][c] for r, c in used] * 2
    return common.finish_part(name, mesh, material, None, weights=vertex_weights, group=group, smooth=True)


def chain_core(name: str, joints: Sequence[Vector], bones: Sequence[str], inner: Vector, inner_bone: str, radii: Sequence[float], group: str, *, front_hint: Vec3, blend: float, segments: int = 8) -> None:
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
    chain_loft(name, [inner] + list(joints), [inner_bone] + list(bones), sections, "undersuit", blends=tuple([0.03] + [blend] * (len(bones) - 1)), group=group, segments=segments, front_hint=front_hint, subsurf=0)


def spike(name: str, base: Vector, tip: Vector, bend: Vector, width: float, material: str, bone: str, *, flat: Optional[Vector] = None, points: int = 4) -> bpy.types.Object:
    """A tapering horn or blade from base to tip; `flat` gives the thin axis of a blade."""
    path = bezier(base, base.lerp(tip, 0.5) + bend, tip, points)
    sizes = []
    for k in range(points):
        t = k / (points - 1)
        r = width * (1.0 - 0.92 * t) + 0.0006
        sizes.append((r, r * (0.35 if flat is not None else 1.0)))
    hint = tuple(flat) if flat is not None else UP
    return sweep(name, path, sizes, material, bone, front_hint=hint, p=1.6 if flat is not None else 2.0, segments=4 if flat is not None else 5, subsurf=0)


def smoothstep(x: float) -> float:
    x = min(1.0, max(0.0, x))
    return x * x * (3.0 - 2.0 * x)


def chain_weights(bones: Sequence[str], lengths: Sequence[float], s: float, blend: float = 0.05) -> Weights:
    """Weights along a chain at distance s (metres from its root), cross-fading over
    +/- blend metres round each joint."""
    cumulative = [0.0]
    for length in lengths:
        cumulative.append(cumulative[-1] + length)
    weights: Weights = {bones[min(len(bones) - 1, max(i for i in range(len(bones)) if cumulative[i] <= s + 1e-9))]: 1.0}
    for k in range(1, len(bones)):
        offset = s - cumulative[k]
        if abs(offset) < blend:
            x = smoothstep((offset + blend) / (2.0 * blend))
            weights = {bones[k - 1]: 1.0 - x, bones[k]: x}
    return weights


# --------------------------------------------------------------------------------------
# Body
# --------------------------------------------------------------------------------------

# (z, half-width, half-depth, front offset): a narrow pelvis, a wasp waist and a slim,
# deep chest.
TORSO_SECTIONS: Tuple[Tuple[float, float, float, float], ...] = (
    (0.87, 0.050, 0.048, 0.0),
    (0.91, 0.084, 0.066, 0.0),
    (0.97, 0.094, 0.072, 0.0),
    (1.04, 0.078, 0.062, 0.0),
    (1.11, 0.062, 0.054, 0.0),
    (1.19, 0.074, 0.066, 0.006),
    (1.27, 0.104, 0.088, 0.012),
    (1.35, 0.122, 0.098, 0.016),
    (1.43, 0.130, 0.096, 0.014),
    (1.49, 0.116, 0.086, 0.008),
    (1.53, 0.068, 0.056, 0.0),
    (1.57, 0.040, 0.040, 0.0),
    (1.62, 0.036, 0.036, 0.0),
)
# The cuirass over the ribs: (z, half-width, half-depth, front offset).
CUIRASS_ROWS: Tuple[Tuple[float, float, float, float], ...] = (
    (1.245, 0.096, 0.084, 0.012),
    (1.27, 0.120, 0.102, 0.016),
    (1.33, 0.140, 0.116, 0.020),
    (1.40, 0.144, 0.116, 0.019),
    (1.46, 0.136, 0.106, 0.014),
    (1.50, 0.118, 0.094, 0.008),
    (1.515, 0.104, 0.082, 0.006),
)


def rows_at(rows: Sequence[Tuple[float, ...]], z: float) -> Tuple[float, ...]:
    if z <= rows[0][0]:
        return rows[0][1:]
    for (z0, *a), (z1, *b) in zip(rows, rows[1:]):
        if z0 <= z <= z1:
            t = (z - z0) / (z1 - z0)
            return tuple(x + (y - x) * t for x, y in zip(a, b))
    return rows[-1][1:]


def around_torso(z: float, angle_deg: float, lift: float) -> Vector:
    """Point on the torso surface at height z; angle 90 is the spine, -90 the sternum."""
    w, d, fo = rows_at(TORSO_SECTIONS, z)
    a = math.radians(angle_deg)
    return Vector(((w + lift) * math.cos(a), -fo + (d + lift) * math.sin(a), z))


def band_around(name: str, z: float, angles: Sequence[float], material: str, bone: str, *, lift: float, height: float, thickness: float, tilt: float = 0.0, taper: bool = True) -> None:
    """A flat band wrapped round the torso (abdomen ribs and the seams between them)."""
    count = len(angles)
    path = [around_torso(z + tilt * math.sin(math.radians(a)), a, lift) for a in angles]
    sizes = []
    for i in range(count):
        end = min(i, count - 1 - i) / max(1, (count - 1) / 2)
        scale = 0.45 + 0.55 * min(1.0, end * 2.0) if taper else 1.0
        sizes.append((thickness * (0.7 + 0.3 * scale), height * scale))
    sweep(name, path, sizes, material, bone, front_hint=UP, segments=6, subsurf=0)


CORE_AT = Vector((0.0, -0.083, 1.212))


def build_torso() -> None:
    chain_loft(
        "torso",
        TORSO_JOINTS,
        ("hips", "hips", "spine", "chest", "neck"),
        [Sec(z - TORSO_JOINTS[0][2], w, d, fo=fo) for z, w, d, fo in TORSO_SECTIONS],
        "undersuit",
        blends=(0.05, 0.06, 0.06, 0.04),
        group="torso",
        segments=12,
        subsurf=0,
    )
    z0, z1 = CUIRASS_ROWS[0][0], CUIRASS_ROWS[-1][0]
    cuirass = loft("cuirass", (0.0, 0.0, z0), (0.0, 0.0, z1), [Sec((z - z0) / (z1 - z0), w, d, fo=fo, p=2.3) for z, w, d, fo in CUIRASS_ROWS], "armor", "chest", segments=16, cap=0.0, subsurf=0)
    # The keel down the sternum and the violet seams either side of it.
    keel = []
    for z in (1.505, 1.47, 1.42, 1.37, 1.32, 1.27, 1.25):
        w, d, fo = rows_at(CUIRASS_ROWS, z)
        keel.append(Vector((0.0, -fo - d - 0.002, z)))
    sweep("keel", keel, [(0.012, 0.008)] * len(keel), "armor_dark", "chest", front_hint=FRONT, segments=6, subsurf=0)
    front = front_projector(cuirass)
    for sign in (1, -1):
        side = side_of(sign)
        shell_patch(f"chest_seam_a.{side}", oval((0.042 * sign, 1.37), (0.0, 1.0), 0.07, 0.0075, points=10), front, "glow", "chest", out=0.002, inn=0.006, samples=12)
        shell_patch(f"chest_seam_b.{side}", oval((0.086 * sign, 1.355), (0.25 * sign, 1.0), 0.05, 0.006, points=10), front, "glow", "chest", out=0.002, inn=0.006, samples=12)
    # A seam glowing under the cuirass's lower rim.
    w, d, fo = rows_at(CUIRASS_ROWS, z0)
    tube("cuirass_seam", Vector((0.0, 0.0, z0 - 0.012)), Vector((0.0, 0.0, z0 + 0.004)), [Sec(0.0, w - 0.006, d - 0.006, fo=fo, p=2.3), Sec(1.0, w - 0.004, d - 0.004, fo=fo, p=2.3)], "glow", "chest", segments=16, front_hint=FRONT)
    # The chest core under the cuirass, in a dark bezel.
    sculpt_sphere("core", CORE_AT, (0.028, 0.02, 0.032), "energy", "spine", cuts=2, subsurf=0)
    sculpt_sphere("core_halo", CORE_AT + Vector((0.0, -0.006, 0.0)), (0.044, 0.024, 0.05), "energy_halo", "spine", cuts=2, subsurf=0)
    disc("core_bezel", CORE_AT + Vector((0.0, 0.004, 0.0)), Vector((0.0, -1.0, 0.0)), 0.038, 0.02, "armor_dark", "spine", segments=10, lip=0.008)
    # Abdomen: chitin ribs round the front and flanks with violet seams between them.
    front_arc = [-12.0 - k * 19.5 for k in range(9)]
    for index, z in enumerate((1.163, 1.112, 1.061, 1.010)):
        band_around(f"rib_{index}", z, front_arc, "armor_dark", "spine" if z > 1.12 else "hips", lift=0.004, height=0.022, thickness=0.008, tilt=-0.01)
    for index, z in enumerate((1.1375, 1.0865, 1.0355)):
        band_around(f"rib_seam_{index}", z, front_arc[1:-1], "glow", "spine" if z > 1.12 else "hips", lift=0.002, height=0.0045, thickness=0.004, tilt=-0.01, taper=False)
    # Spine knobs down the back of the waist, and the housing the tail leaves.
    for index, z in enumerate((1.07, 1.13, 1.19, 1.245)):
        w, d, fo = rows_at(TORSO_SECTIONS, z)
        sculpt_sphere(f"vertebra_{index}", (0.0, -fo + d + 0.006, z), (0.018, 0.016, 0.02), "armor_dark", "hips" if z < 1.13 else "spine", box=0.3, cuts=1, subsurf=0)
    sculpt_sphere("tail_housing", (0.0, 0.07, 0.975), (0.05, 0.045, 0.058), "armor_dark", "hips", box=0.35, cuts=2, subsurf=0)
    # A pointed fauld over the pelvis.
    torso = bpy.data.objects["torso"]
    pelvis = front_projector(torso)
    shell_patch("fauld", [(-0.07, 1.025), (0.07, 1.025), (0.062, 0.95), (0.0, 0.875), (-0.062, 0.95)], pelvis, "armor", "hips", out=0.012, samples=16)
    # Neck: two chitin rings.
    neck = BONES["neck"]
    for index, (a, b, r) in enumerate(((0.05, 0.40, 0.046), (0.45, 0.85, 0.042))):
        bone_tube(f"neck_ring_{index}", "neck", [Sec(a, r * 0.9, r * 0.9), Sec(a + 0.06, r * 1.04, r * 1.04), Sec(b, r, r)], "armor_dark", segments=10, front_hint=FRONT)


# --- Helm ---------------------------------------------------------------------------
# A narrow helm leaning back like an insect's: a blunt cranium whose front face carries the
# great eye, a reptilian snout jutting low under it, and a blade crest sweeping far back.
# Rows: (y, half-width, half-height, centre height).
CRANIUM_ROWS: Tuple[Tuple[float, float, float, float], ...] = (
    (-0.118, 0.010, 0.012, 1.714),
    (-0.113, 0.034, 0.038, 1.715),
    (-0.100, 0.048, 0.054, 1.718),
    (-0.078, 0.056, 0.064, 1.722),
    (-0.040, 0.060, 0.072, 1.728),
    (0.005, 0.060, 0.074, 1.736),
    (0.050, 0.054, 0.066, 1.748),
    (0.090, 0.043, 0.051, 1.760),
    (0.125, 0.027, 0.031, 1.770),
    (0.150, 0.010, 0.012, 1.776),
    (0.160, 0.003, 0.003, 1.777),
)
SNOUT_ROWS: Tuple[Tuple[float, float, float, float], ...] = (
    (-0.218, 0.004, 0.004, 1.650),
    (-0.204, 0.012, 0.010, 1.651),
    (-0.174, 0.020, 0.017, 1.655),
    (-0.134, 0.028, 0.023, 1.661),
    (-0.094, 0.034, 0.029, 1.668),
    (-0.054, 0.038, 0.032, 1.674),
    (-0.030, 0.034, 0.028, 1.677),
)
HELM_AXIS_Z = 1.70
EYE_Z = 1.716
EYE: Dict[str, Vector] = {}


def row_loft(name: str, rows: Sequence[Tuple[float, float, float, float]], material: str, *, p: float, segments: int) -> bpy.types.Object:
    """A loft front to back (along +Y) through (y, half-width, half-height, centre) rows."""
    y0, y1 = rows[0][0], rows[-1][0]
    return loft(name, (0.0, y0, HELM_AXIS_Z), (0.0, y1, HELM_AXIS_Z), [Sec((y - y0) / (y1 - y0), w, h, fo=zc - HELM_AXIS_Z, p=p) for y, w, h, zc in rows], material, "head", segments=segments, front_hint=UP, cap=0.0, subsurf=0)


def build_head() -> None:
    cranium = row_loft("cranium", CRANIUM_ROWS, "armor", p=2.3, segments=16)
    row_loft("snout", SNOUT_ROWS, "armor", p=2.6, segments=12)
    # The throat, joining the neck to the underside of the helm.
    tube("throat", Vector((0.0, 0.005, 1.585)), Vector((0.0, -0.025, 1.69)), [Sec(0.0, 0.036, 0.038), Sec(0.5, 0.034, 0.04), Sec(1.0, 0.03, 0.036)], "undersuit", "head", segments=10, front_hint=FRONT)
    # The great eye: one wide violet lens bulging from a dark visor across the face.
    face = front_projector(cranium)
    shell_patch("visor", oval((0.0, EYE_Z), (1.0, 0.0), 0.05, 0.03, points=18, squareness=2.3), face, "steel_dark", "head", out=0.003, inn=0.006, samples=16)
    hit, normal = face(0.0, EYE_Z)
    EYE["centre"] = hit + normal * 0.006
    EYE["normal"] = normal
    tilt = math.degrees(math.atan2(normal.z, -normal.y))
    sculpt_sphere("eye", EYE["centre"], (0.036, 0.013, 0.022), "eye", "head", rotation=(-tilt, 0.0, 0.0), cuts=3, subsurf=0)
    # The crest: a blade along the crown sweeping far back past the skull.
    crest = [(-0.095, 1.768), (-0.04, 1.826), (0.04, 1.862), (0.13, 1.89), (0.23, 1.915), (0.33, 1.94), (0.255, 1.896), (0.18, 1.85), (0.135, 1.80), (0.06, 1.806), (0.0, 1.80), (-0.075, 1.762)]
    plate("crest", crest, (0.0, 0.0, 0.0), Vector((0.0, 1.0, 0.0)), Vector((0.0, 0.0, 1.0)), 0.016, "armor", "head", bevel=0.0, taper=("u", 0.35), samples=24)
    # The jaw under the snout.
    tube("jaw", Vector((0.0, -0.19, 1.642)), Vector((0.0, -0.025, 1.636)), [Sec(0.0, 0.006, 0.006), Sec(0.2, 0.016, 0.01), Sec(0.5, 0.027, 0.014), Sec(0.8, 0.034, 0.018), Sec(1.0, 0.03, 0.016)], "armor_dark", "head", segments=10, front_hint=UP)
    for sign in (1, -1):
        side = side_of(sign)
        hull = side_projector(cranium, sign)
        shell_patch(f"cheek.{side}", [(-0.085, 1.70), (-0.03, 1.712), (0.04, 1.722), (0.10, 1.73), (0.125, 1.716), (0.07, 1.69), (0.0, 1.676), (-0.06, 1.68)], hull, "armor_dark", "head", out=0.007, samples=14)
        spike(f"cheek_spike.{side}", Vector((0.044 * sign, 0.105, 1.722)), Vector((0.05 * sign, 0.19, 1.742)), Vector((0.004 * sign, 0.0, -0.008)), 0.011, "steel_dark", "head")
        # A brow ridge over the eye, raked back.
        spike(f"brow.{side}", Vector((0.01 * sign, -0.118, 1.744)), Vector((0.058 * sign, -0.062, 1.77)), Vector((0.01 * sign, -0.01, 0.004)), 0.011, "armor", "head")


# --- Arms -----------------------------------------------------------------------------


def build_arm(side: str, sign: int) -> None:
    j = {key: Vector(mirrored(value, sign)) for key, value in JOINTS_LEFT.items()}
    shoulder, upper, fore, hand = f"shoulder.{side}", f"upper_arm.{side}", f"forearm.{side}", f"hand.{side}"
    axis = (j["wrist"] - j["elbow"]).normalized()
    wrist_end = j["wrist"] + axis * 0.03
    group = f"arm.{side}"
    chain_loft(
        f"arm.{side}",
        (j["clavicle"], j["shoulder"], j["elbow"], j["wrist"], wrist_end),
        (shoulder, upper, fore, hand),
        [
            Sec(0.04, 0.036, 0.036), Sec(0.12, 0.036, 0.038), Sec(0.20, 0.036, 0.038), Sec(0.30, 0.034, 0.036),
            Sec(0.40, 0.031, 0.033), Sec(0.48, 0.029, 0.031), Sec(0.56, 0.032, 0.034), Sec(0.66, 0.030, 0.032),
            Sec(0.76, 0.025, 0.027), Sec(0.80, 0.022, 0.024), Sec(0.82, 0.021, 0.023),
        ],
        "undersuit",
        blends=(0.05, 0.045, 0.02),
        group=group,
        segments=10,
        subsurf=0,
    )
    # A rounded pauldron with an engraved crest plate, and a lame under it.
    centre = j["shoulder"] + Vector((0.018 * sign, -0.004, 0.032))
    pauldron = sculpt_sphere(f"pauldron.{side}", centre, (0.066, 0.072, 0.054), "armor", upper, box=0.5, rotation=(0.0, 26.0 * sign, 0.0), cuts=3, subsurf=0)
    outer = side_projector(pauldron, sign)
    shell_patch(f"pauldron_crest.{side}", oval((0.0, centre.z + 0.002), (1.0, 0.1), 0.038, 0.022, points=14, squareness=2.4), outer, "trim", upper, out=0.004, samples=16)
    lower = [(y, centre.z - 0.052 + 0.01 * (1.0 - (y / 0.06) ** 2)) for y in (-0.06 + 0.012 * k for k in range(11))]
    upper_edge = [(y, z + 0.02) for y, z in reversed(lower)]
    shell_patch(f"pauldron_lame.{side}", lower + upper_edge, outer, "armor_dark", upper, out=0.006, samples=14)
    bone_loft(f"bicep_plate.{side}", upper, [Sec(0.35, 0.040, 0.043, fo=0.004, p=2.4), Sec(0.55, 0.041, 0.044, fo=0.004, p=2.4), Sec(0.86, 0.035, 0.038, p=2.4)], "armor", segments=10, cap=0.2, subsurf=0)
    sculpt_sphere(f"elbow_cop.{side}", j["elbow"] + Vector((0.004 * sign, 0.028, 0.0)), (0.028, 0.026, 0.034), "armor_dark", fore, box=0.3, cuts=2, subsurf=0)
    # Forearm chitin: overlapping scales, each flaring over the next toward the hand.
    for k in range(3):
        a = 0.08 + 0.26 * k
        b = a + 0.3
        r = 0.04 - 0.003 * k
        bone_tube(f"forearm_scale_{k}.{side}", fore, [Sec(a, r * 0.86, r * 0.9, p=2.3), Sec(b - 0.05, r * 1.06, r * 1.1, p=2.3), Sec(b, r * 1.12, r * 1.14, p=2.3), Sec(b + 0.012, r * 0.92, r * 0.96, p=2.3)], "armor", segments=10, front_hint=FRONT)
    if sign > 0:
        # A swept chitin blade along the outside of the free forearm, raking back.
        base = j["elbow"].lerp(j["wrist"], 0.78) + Vector((0.038, 0.0, 0.0))
        tip = j["elbow"] + Vector((0.07, 0.06, 0.06))
        spike(f"forearm_blade.{side}", base, tip, Vector((0.02, 0.01, 0.0)), 0.02, "armor_dark", fore, flat=Vector((1.0, 0.0, 0.0)), points=5)
    else:
        build_talon(j)
    bone_loft(f"palm.{side}", hand, [Sec(-0.05, 0.022, 0.03), Sec(0.4, 0.026, 0.036), Sec(0.9, 0.02, 0.034), Sec(1.05, 0.014, 0.028)], "undersuit", segments=8, subsurf=0)
    bone_loft(f"knuckles.{side}", hand, [Sec(0.5, 0.026, 0.04, p=3.0), Sec(0.8, 0.027, 0.042, p=3.0), Sec(0.98, 0.022, 0.038, p=3.0)], "armor_dark", segments=8, cap=0.2, subsurf=0)
    for index in range(len(CLAW_SPREAD)):
        bone = f"claw_{index + 1}.{side}"
        head, tail = Vector(BONES[bone].head), Vector(BONES[bone].tail)
        length = (tail - head).length
        down = (tail - head).normalized()
        path = bezier(head - down * 0.01, head + down * 0.5 * length + Vector((0.0, 0.012, 0.0)), tail, 5)
        sizes = [(0.0095 * (1.0 - 0.9 * t) + 0.0008, 0.011 * (1.0 - 0.9 * t) + 0.0008) for t in (k / 4 for k in range(5))]
        sweep(f"claw_{index + 1}_blade.{side}", path, sizes, "steel", bone, front_hint=FRONT, p=1.6, segments=5, subsurf=0)


# The talon's outline in its own plane: u along the blade from its base, v toward its
# front edge. A long, narrow energy blade with two barbs raking back near the base.
TALON_OUTLINE: Tuple[Vec2, ...] = (
    (0.0, -0.015), (0.045, -0.021), (0.052, -0.07), (0.11, -0.029), (0.30, -0.023), (0.55, -0.015),
    (0.75, -0.0075), (0.85, 0.0), (0.72, 0.009), (0.45, 0.017), (0.22, 0.022), (0.135, 0.026),
    (0.065, 0.064), (0.06, 0.02), (0.0, 0.013),
)


def talon_frame() -> Tuple[Vector, Vector, Vector]:
    base, tip = talon_points()
    u = (tip - base).normalized()
    v = Vector(FRONT) - u * Vector(FRONT).dot(u)
    return base, u, v.normalized()


def build_talon(j: Dict[str, Vector]) -> None:
    base, u, v = talon_frame()
    plate("talon_blade", TALON_OUTLINE, base, u, v, 0.010, "energy", "talon.R", bevel=0.0, samples=26)
    halo = common.inset_polygon(TALON_OUTLINE, -0.011)
    plate("talon_halo", halo, base, u, v, 0.026, "energy_halo", "talon.R", bevel=0.0, samples=26)
    # The emitter: a dark housing on the outside of the forearm, its mouth ringed in violet.
    tube("talon_emitter", base - u * 0.17, base + u * 0.035, [Sec(0.0, 0.016, 0.02, p=2.4), Sec(0.3, 0.022, 0.028, p=2.4), Sec(0.85, 0.024, 0.032, p=2.4), Sec(1.0, 0.027, 0.036, p=2.4), Sec(1.0, 0.016, 0.022, p=2.4)], "steel_dark", "forearm.R", segments=10, front_hint=tuple(v))
    tube("talon_mouth", base + u * 0.018, base + u * 0.03, [Sec(0.0, 0.025, 0.034, p=2.4), Sec(1.0, 0.025, 0.034, p=2.4)], "glow", "forearm.R", segments=10, front_hint=tuple(v))
    # A strut from the emitter back into the forearm.
    tube("talon_strut", j["elbow"].lerp(j["wrist"], 0.55), base - u * 0.1 + Vector((0.01, 0.0, 0.0)), [Sec(0.0, 0.012, 0.016), Sec(1.0, 0.012, 0.016)], "steel_dark", "forearm.R", segments=6, front_hint=tuple(v))


# --- Legs -----------------------------------------------------------------------------


def build_leg(side: str, sign: int) -> None:
    j = {key: Vector(mirrored(value, sign)) for key, value in JOINTS_LEFT.items()}
    thigh, shin, foot, toe = f"thigh.{side}", f"shin.{side}", f"foot.{side}", f"toe.{side}"
    group = f"leg.{side}"
    chain_loft(
        f"leg.{side}",
        (Vector((0.08 * sign, 0.0, 1.03)), j["hip"], j["knee"], j["hock"], j["ball"]),
        ("hips", thigh, shin, foot),
        [
            Sec(0.02, 0.055, 0.06), Sec(0.09, 0.064, 0.068), Sec(0.18, 0.062, 0.066, fo=0.004), Sec(0.30, 0.052, 0.056),
            Sec(0.40, 0.043, 0.047), Sec(0.44, 0.040, 0.044), Sec(0.52, 0.042, 0.048, fo=-0.008), Sec(0.64, 0.036, 0.04, fo=-0.004),
            Sec(0.76, 0.029, 0.032), Sec(0.85, 0.026, 0.028), Sec(0.95, 0.024, 0.026), Sec(1.06, 0.021, 0.022),
        ],
        "undersuit",
        blends=(0.06, 0.05, 0.04),
        group=group,
        segments=10,
        subsurf=0,
    )
    bone_loft(f"thigh_plate.{side}", thigh, [Sec(0.06, 0.072, 0.078, fo=0.006, p=2.4), Sec(0.35, 0.074, 0.08, fo=0.008, p=2.4), Sec(0.72, 0.062, 0.066, fo=0.006, p=2.4), Sec(0.93, 0.05, 0.054, fo=0.004, p=2.4)], "armor", segments=10, cap=0.15, subsurf=0)
    # Knee cop with a forward point.
    knee_axis = (j["hock"] - j["knee"]).normalized()
    knee_front = (Vector(FRONT) - knee_axis * Vector(FRONT).dot(knee_axis)).normalized()
    cop = j["knee"] + knee_front * 0.036 + Vector((0.0, 0.0, 0.012))
    sculpt_sphere(f"knee_cop.{side}", cop, (0.038, 0.03, 0.046), "armor", shin, box=0.35, cuts=2, subsurf=0)
    spike(f"knee_spike.{side}", cop + knee_front * 0.02 + Vector((0.0, 0.0, 0.02)), cop + knee_front * 0.055 + Vector((0.0, 0.0, 0.06)), Vector((0.0, 0.0, 0.0)), 0.014, "steel_dark", shin)
    # Shin chitin: overlapping scales, each with a spine raking back off the calf.
    for k in range(3):
        a = 0.10 + 0.27 * k
        b = a + 0.3
        r = 0.05 - 0.006 * k
        bone_tube(f"shin_scale_{k}.{side}", shin, [Sec(a, r * 0.84, r * 0.86, fo=0.004, p=2.3), Sec(b - 0.05, r * 1.04, r * 1.06, fo=0.004, p=2.3), Sec(b, r * 1.1, r * 1.12, fo=0.004, p=2.3), Sec(b + 0.012, r * 0.9, r * 0.92, p=2.3)], "armor_dark", segments=10, front_hint=FRONT)
        point = j["knee"].lerp(j["hock"], b - 0.02) - knee_front * (r * 1.05)
        spike(f"shin_spine_{k}.{side}", point, point - knee_front * 0.06 + knee_axis * 0.05, -knee_front * 0.01, 0.012, "steel_dark", shin, flat=Vector((1.0, 0.0, 0.0)))
    spike(f"hock_spur.{side}", j["hock"] + Vector((0.0, 0.02, 0.0)), j["hock"] + Vector((0.0, 0.085, 0.02)), Vector((0.0, 0.0, -0.012)), 0.013, "steel", foot)
    bone_loft(f"metatarsal_plate.{side}", foot, [Sec(0.04, 0.032, 0.034, fo=0.006, p=2.4), Sec(0.5, 0.031, 0.033, fo=0.007, p=2.4), Sec(0.96, 0.027, 0.029, fo=0.004, p=2.4)], "armor", segments=8, cap=0.2, subsurf=0)
    bone_loft(f"toe_cap.{side}", toe, [Sec(-0.15, 0.03, 0.022), Sec(0.4, 0.032, 0.02), Sec(1.0, 0.02, 0.012)], "armor_dark", segments=8, front_hint=UP, subsurf=0)
    ball, tip = j["ball"], j["toe"]
    forward = (tip - ball).normalized()
    for index, spread in enumerate((-0.02, 0.0, 0.02)):
        base = tip + Vector((spread, 0.0, 0.0)) - forward * 0.012
        end = base + forward * 0.06 + Vector((spread * 0.6, 0.0, -0.03))
        path = bezier(base, base + forward * 0.04 + Vector((0.0, 0.0, 0.004)), end, 5)
        sweep(f"toe_claw_{index}.{side}", path, [(0.0085, 0.0085), (0.007, 0.007), (0.005, 0.005), (0.003, 0.003), (0.0008, 0.0008)], "steel", toe, segments=5, subsurf=0)
    spike(f"dew_claw.{side}", ball + Vector((0.0, 0.025, 0.01)), ball + Vector((0.0, 0.07, -0.03)), Vector((0.0, 0.0, -0.006)), 0.009, "steel", foot)


# --- Tail -----------------------------------------------------------------------------

TAIL_RADII: Tuple[float, ...] = (0.036, 0.032, 0.028, 0.025, 0.022, 0.019, 0.016, 0.013, 0.008)


def build_tail() -> None:
    names = tail_bones()
    joints = tail_joints()
    inner = joints[0] + Vector((0.0, -0.05, 0.03))
    chain_core("tail_core", joints, names, inner, "hips", TAIL_RADII, "tail", front_hint=UP, blend=0.035, segments=8)
    for index, name in enumerate(names):
        r = TAIL_RADII[index] + 0.006
        bone_tube(f"tail_collar_{index + 1}", name, [Sec(0.04, r * 0.9, r * 0.86, p=2.3), Sec(0.12, r * 1.18, r * 1.1, p=2.3), Sec(0.78, r * 1.06, r * 0.98, p=2.3), Sec(1.0, r * 0.88, r * 0.84, p=2.3)], "armor_dark", segments=8, front_hint=UP)
        head, tail = Vector(BONES[name].head), Vector(BONES[name].tail)
        axis = (tail - head).normalized()
        dorsal = (Vector(UP) - axis * axis.z).normalized()
        if index < len(names) - 1:
            base = head.lerp(tail, 0.72) + dorsal * (r * 0.95)
            spike(f"tail_spine_{index + 1}", base, base + axis * 0.05 + dorsal * 0.035, axis * 0.004, 0.011 - 0.0008 * index, "steel_dark", name, flat=axis.cross(dorsal).normalized())
    build_barb(names[-1])


def build_barb(bone: str) -> None:
    """The barb: a sickle hook out of the tail's tip, curving up and back toward the body
    like a scorpion's, with a short counter-barb under it."""
    head, tail = Vector(BONES[bone].head), Vector(BONES[bone].tail)
    axis = (tail - head).normalized()
    dorsal = (Vector(UP) - axis * axis.z).normalized()
    lateral = axis.cross(dorsal).normalized()
    path = bezier(tail - axis * 0.04, tail + axis * 0.13 + dorsal * 0.01, tail + axis * 0.1 + dorsal * 0.14, 7) + [tail + axis * 0.03 + dorsal * 0.18]
    sizes = [(0.024, 0.009), (0.03, 0.01), (0.028, 0.009), (0.024, 0.008), (0.018, 0.006), (0.012, 0.004), (0.006, 0.003), (0.001, 0.001)]
    sweep("barb_hook", path, sizes, "steel", bone, front_hint=tuple(lateral), p=1.5, segments=6, subsurf=0)
    path = bezier(tail - axis * 0.01, tail + axis * 0.04 - dorsal * 0.03, tail - axis * 0.02 - dorsal * 0.08, 5)
    sweep("barb_counter", path, [(0.014, 0.006), (0.012, 0.005), (0.008, 0.004), (0.004, 0.002), (0.001, 0.001)], "steel", bone, front_hint=tuple(lateral), p=1.5, segments=6, subsurf=0)
    bone_tube("barb_socket", bone, [Sec(0.55, 0.016, 0.016), Sec(0.85, 0.024, 0.022), Sec(1.04, 0.02, 0.018), Sec(1.1, 0.01, 0.01)], "armor", segments=8, front_hint=UP)


# --- Fin-vanes ------------------------------------------------------------------------


def vane_profile(s: float) -> float:
    """Chord at s (0 root, 1 tip) as a fraction of the vane's widest: narrow at the root,
    widest past the middle, then a long taper to a point."""
    if s < 0.42:
        return 0.24 + 0.76 * smoothstep(s / 0.42)
    if s < 0.6:
        return 1.0
    x = (s - 0.6) / 0.4
    return max(0.05, (1.0 - x) ** 0.8)


VANE_ROWS = 12
VANE_THICKNESS = 0.004


def build_vane(side: str, sign: int, which: str) -> None:
    spec = VANES[which]
    joints = vane_joints(sign, which)
    bones = vane_bones(side, which)
    lengths = spec["lengths"]
    total = sum(lengths)
    span = (joints[-1] - joints[0]).normalized()
    chord = vane_chord(sign, which)
    width = spec["width"]
    group = f"fin.{side}"

    def lead(s: float) -> Vector:
        return joints[0] + span * (s * total)

    def weights(s: float) -> Weights:
        return chain_weights(bones, lengths, s * total, 0.05)

    rows = [k / VANE_ROWS for k in range(VANE_ROWS + 1)]
    cols = 3
    grid = [[lead(s) + chord * (width * vane_profile(s) * c / cols) for c in range(cols + 1)] for s in rows]
    sheet(f"vane_{which}.{side}", grid, [[weights(s)] * (cols + 1) for s in rows], "energy_halo", group, VANE_THICKNESS)
    # The leading spar, dark and outlined, thinning to the tip.
    path = [lead(s) for s in rows]
    sizes = [(0.0105 * (1.0 - 0.6 * s), 0.0075 * (1.0 - 0.5 * s)) for s in rows]
    skinned_tube(f"vane_spar_{which}.{side}", path, sizes, [weights(s) for s in rows], "steel_dark", group, front_hint=tuple(chord), segments=6)
    # Glowing veins and trailing edge, standing proud of both faces.
    for index, fraction in enumerate((0.45,)):
        vs = [s for s in rows if 0.08 <= s <= 0.92]
        skinned_tube(f"vane_vein_{which}_{index}.{side}", [lead(s) + chord * (width * vane_profile(s) * fraction) for s in vs], [(0.0032, 0.0032)] * len(vs), [weights(s) for s in vs], "glow", group, front_hint=tuple(chord), segments=4)
    skinned_tube(f"vane_edge_{which}.{side}", [lead(s) + chord * (width * vane_profile(s)) for s in rows], [(0.0034, 0.0034)] * len(rows), [weights(s) for s in rows], "glow", group, front_hint=tuple(chord), segments=4)
    sculpt_sphere(f"vane_knuckle_{which}.{side}", joints[0], (0.022, 0.022, 0.026), "steel_dark", bones[0], cuts=2, subsurf=0)


def build_vanes(side: str, sign: int) -> None:
    head, tail = Vector(BONES[f"wing_root.{side}"].head), Vector(BONES[f"wing_root.{side}"].tail)
    tube(f"vane_mount.{side}", head, tail + (tail - head).normalized() * 0.01, [Sec(0.0, 0.03, 0.036), Sec(0.6, 0.028, 0.034), Sec(1.0, 0.02, 0.026)], "steel_dark", f"wing_root.{side}", segments=8, front_hint=UP, tip=0.0)
    for which in VANES:
        build_vane(side, sign, which)


# --------------------------------------------------------------------------------------
# Effect anchors
# --------------------------------------------------------------------------------------


def bone_point(bone: str, fraction: float) -> Vector:
    spec = BONES[bone]
    return Vector(spec.head).lerp(Vector(spec.tail), fraction)


# The runtime's anchor names (shared with Vanguard, the Hollow and the Abyssal) mapped onto
# the Seer, plus extras: the "lance" is the talon, from its base at the wrist to its tip;
# the wing anchors ride the far (left) upper vane; the eyes are both in the one great eye,
# either side of its centre, so their two glows merge into one.
FX_ANCHORS: Tuple[Tuple[str, str, Callable[[], Vector]], ...] = (
    ("fx_lance_tip", "talon.R", lambda: bone_point("talon.R", 1.0)),
    ("fx_lance_butt", "talon.R", lambda: bone_point("talon.R", 0.0)),
    ("fx_wing_tip", "fin_upper_3.L", lambda: bone_point("fin_upper_3.L", 1.0)),
    ("fx_wing_mid", "fin_upper_2.L", lambda: bone_point("fin_upper_2.L", 0.5)),
    ("fx_wing_root", "wing_root.L", lambda: bone_point("wing_root.L", 1.0)),
    ("fx_wing_tip_r", "fin_upper_3.R", lambda: bone_point("fin_upper_3.R", 1.0)),
    ("fx_back", "chest", lambda: Vector((0.0, 0.13, 1.41))),
    ("fx_chest", "spine", lambda: CORE_AT + Vector((0.0, -0.02, 0.0))),
    ("fx_foot_l", "foot.L", lambda: Vector(mirrored(JOINTS_LEFT["ball"], 1)) + Vector((0.0, 0.0, -0.025))),
    ("fx_foot_r", "foot.R", lambda: Vector(mirrored(JOINTS_LEFT["ball"], -1)) + Vector((0.0, 0.0, -0.025))),
    ("fx_eye_l", "head", lambda: EYE["centre"] + Vector((0.016, 0.0, 0.0)) + EYE["normal"] * 0.012),
    ("fx_eye_r", "head", lambda: EYE["centre"] + Vector((-0.016, 0.0, 0.0)) + EYE["normal"] * 0.012),
    ("fx_eye", "head", lambda: EYE["centre"] + EYE["normal"] * 0.014),
    ("fx_wing_tip_lower", "fin_lower_3.L", lambda: bone_point("fin_lower_3.L", 1.0)),
    ("fx_wing_tip_lower_r", "fin_lower_3.R", lambda: bone_point("fin_lower_3.R", 1.0)),
    ("fx_tail_barb", "tail_8", lambda: bone_point("tail_8", 1.0)),
    ("fx_claw_l", "claw_2.L", lambda: bone_point("claw_2.L", 1.0)),
    ("fx_wrist_l", "hand.L", lambda: bone_point("hand.L", 0.0)),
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
        build_vanes(side, sign)
    build_tail()
    build_fx_anchors()


S.prefix = "VS"
S.asset_id = ASSET_ID
S.collection_name = "VoidSeer"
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
    """Build the Seer (materials, rig, parts, outlines, anchors) into a new collection of
    the current scene without clearing it or touching its world, lights or camera; returns
    the armature. For cinematic scripts: see "Posing from a pilot" below."""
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
    """A fresh review scene (clears everything) with the Seer in it; returns the camera."""
    S.style = style
    clear_scene()
    camera = setup_scene()
    build_materials()
    build_rig()
    S.rig.data.pose_position = "REST"
    build_character()
    if game_detail:
        from void_seer_detail import build_game_armour
        build_game_armour()
    if S.style == "toon":
        apply_outlines()
    S.rig.data.pose_position = "POSE"
    return camera


# --------------------------------------------------------------------------------------
# Poses
# --------------------------------------------------------------------------------------
# Bone axes follow Vanguard and the Hollow: rotation order YZX; +X swings a limb's tip
# forward (a knee folding back is -X on the shin; the head +X looks down); +Z abducts .L
# and adducts .R; .R mirrors .L as (x, -y, -z). Torso bones point up, so +X pitches the
# body forward. With the chest pitched P degrees, an arm whose upper arm and forearm swing
# a and b points (P - a - b) degrees from straight down, negative toward the front: -90 is
# level ahead. Vanes and the tail are posed by `vanes` and `tail` along directions and
# curves (see follow). "_loc" offsets the whole body in world metres.

VaneAim = Tuple[Vec3, Vec3, Vec3]


def chest_pitch(pose: Pose) -> float:
    return sum(pose.get(name, (0.0, 0.0, 0.0))[0] for name in ("hips", "spine", "chest"))


def vanes(pose: Pose, upper: VaneAim, lower: VaneAim, *, right: Optional[Tuple[VaneAim, VaneAim]] = None, feather: Optional[Dict[str, Vec3]] = None, compat: Optional[Pose] = None, ref: Optional[float] = None) -> Pose:
    """Point each vane's three bones along directions given for the left side (x out, y
    back, z up) as they look with the chest pitched `ref` degrees (by default the pose's
    own pitch); the directions turn with the chest's lean, twist and roll beyond that, so
    the vanes ride the body. The right side mirrors them unless given. `feather` twists
    each listed vane about its span so its trailing edge points as near a direction (same
    frame) as it can.
    """
    pose = dict(pose)
    pitch = chest_pitch(pose) if ref is None else ref
    turn = frame_rotation(pose, "chest") @ Matrix.Rotation(math.radians(-pitch), 3, "X")
    for side, sign in (("L", 1), ("R", -1)):
        for which, aims in (("upper", upper), ("lower", lower)):
            if right is not None and sign < 0:
                aims = right[0] if which == "upper" else right[1]
            bones = vane_bones(side, which)
            head = (fk(pose, f"wing_root.{side}") @ rest_offset(bones[0])).to_translation()
            path = [head]
            for bone, direction in zip(bones, aims):
                path.append(path[-1] + turn @ Vector(mirrored(direction, sign)).normalized() * S.rig.data.bones[bone].length)
            twist = None
            if feather and which in feather:
                goal = (turn @ Vector(mirrored(feather[which], sign))).normalized()
                chord = vane_chord(sign, which)
                locals_ = {bone: REST[bone].to_3x3().inverted() @ chord for bone in bones}

                def twist(bone: str, goal: Vector = goal, locals_: Dict[str, Vector] = locals_) -> Tuple[Vector, Vector]:
                    return locals_[bone], goal

            pose = follow(pose, bones, path, compat if compat is not None else IDLE or None, twist)
    return pose


def tail(pose: Pose, offsets: Sequence[Vec3], *, frame: str = "root", compat: Optional[Pose] = None) -> Pose:
    """Lay the tail along a smooth curve through offsets from its root: in the root's
    frame (world axes, so the curve holds however the hips pitch) or the hips' own."""
    names = tail_bones()
    head = (fk(pose, "hips") @ rest_offset(names[0])).to_translation()
    turn = frame_rotation(pose, "root" if frame == "root" else "hips")
    path = catmull([head] + [head + turn @ Vector(p) for p in offsets])
    return follow(pose, names, path, compat if compat is not None else IDLE or None)


def claws(side: str, curl: float, spread: float = 0.0) -> Pose:
    """Curl (+X) and fan (Z) a hand's three claws."""
    sign = 1 if side == "L" else -1
    return {f"claw_{i + 1}.{side}": (curl, 0.0, sign * spread * (i - 1)) for i in range(3)}


def shudder(pose: Pose, amount: float, seed: int) -> Pose:
    """A small tremor through the body for tense holds."""
    rng = [math.sin(seed * 12.9898 + i * 78.233) * 43758.5453 % 1.0 - 0.5 for i in range(24)]
    out = dict(pose)
    for i, name in enumerate(("spine", "chest", "neck", "head", "upper_arm.L", "forearm.L", "thigh.L", "thigh.R")):
        x, y, z = out.get(name, (0.0, 0.0, 0.0))
        out[name] = (x + amount * rng[i], y + amount * 0.5 * rng[i + 8], z + amount * 0.5 * rng[i + 16])
    return out


KEY_POSES: Dict[str, Pose] = {"rest": {}}
IDLE: Pose = {}

# Secondary motion: each listed channel chases its keyed target as a damped spring
# (frequency in Hz, damping ratio). The talon arm is stiff so the blade lands where it is
# keyed; the free arm, legs, vanes and tail are looser, loosest toward the tips, so they
# follow through. The hips, head pitch target, claws, talon and root motion are driven.
SPRINGS: Dict[str, Tuple[float, float]] = {
    "spine": (4.6, 0.75),
    "chest": (4.0, 0.68),
    "neck": (4.4, 0.72),
    "head": (4.0, 0.7),
    "shoulder.L": (4.2, 0.7),
    "shoulder.R": (4.6, 0.75),
    "upper_arm.L": (3.0, 0.55),
    "forearm.L": (2.8, 0.5),
    "hand.L": (2.8, 0.5),
    "upper_arm.R": (4.4, 0.72),
    "forearm.R": (4.4, 0.72),
    "hand.R": (3.6, 0.6),
    "thigh.L": (2.8, 0.55),
    "thigh.R": (2.6, 0.55),
    "shin.L": (2.3, 0.45),
    "shin.R": (2.2, 0.45),
    "foot.L": (2.0, 0.4),
    "foot.R": (1.9, 0.4),
    "toe.L": (2.0, 0.4),
    "toe.R": (1.9, 0.4),
    **{f"wing_root.{side}": (4.2, 0.68) for side in "LR"},
    # The lower vanes are damped harder: they close round the arms in the Fin Veil.
    **{f"fin_upper_1.{side}": (3.4, 0.6) for side in "LR"},
    **{f"fin_upper_2.{side}": (2.7, 0.46) for side in "LR"},
    **{f"fin_upper_3.{side}": (2.2, 0.36) for side in "LR"},
    **{f"fin_lower_1.{side}": (3.6, 0.78) for side in "LR"},
    **{f"fin_lower_2.{side}": (3.0, 0.7) for side in "LR"},
    **{f"fin_lower_3.{side}": (2.8, 0.7) for side in "LR"},
    **{name: (3.8 - 0.26 * i, 0.64 - 0.04 * i) for i, name in enumerate(tail_bones())},
}


def hover_motion(phase: float, amount: float) -> Pose:
    """Additive hover: a slow breath, a bob, the free claw flexing, the vanes sculling
    out of step and a wave running down the tail. Whole-number harmonics keep loops
    seamless."""

    def wave(harmonic: int, offset: float, amplitude: float) -> float:
        return amount * amplitude * math.sin(2.0 * math.pi * harmonic * phase - offset)

    pose: Pose = {
        "_loc": (wave(1, 1.1, 0.005), 0.0, wave(1, 0.0, 0.022) + wave(2, 0.6, 0.005)),
        "hips": (wave(1, 0.3, 1.2), wave(1, 2.0, 1.0), 0.0),
        "spine": (wave(1, 0.2, 1.2), 0.0, 0.0),
        "chest": (wave(1, 0.4, 2.2) + wave(3, 0.2, 0.4), wave(1, 2.4, -1.0), wave(2, 1.3, -0.5)),
        "neck": (wave(1, 0.8, -1.0), 0.0, 0.0),
        "head": (wave(1, 0.9, -1.4), wave(2, 3.0, 1.2), wave(2, 2.0, 0.8)),
        "upper_arm.L": (wave(1, 1.0, 3.0), 0.0, wave(2, 0.3, 1.5)),
        "forearm.L": (wave(1, 1.4, 4.0), 0.0, 0.0),
        "upper_arm.R": (wave(1, 1.3, 1.2), 0.0, 0.0),
        "thigh.L": (wave(1, 1.2, 4.0), 0.0, wave(2, 0.5, 1.0)),
        "thigh.R": (wave(1, 1.8, 3.5), 0.0, 0.0),
        "shin.L": (wave(1, 1.6, -5.0), 0.0, 0.0),
        "shin.R": (wave(1, 2.2, -4.0), 0.0, 0.0),
        "foot.L": (wave(1, 2.0, -4.0), 0.0, 0.0),
        "foot.R": (wave(1, 2.6, -4.0), 0.0, 0.0),
        "claw_1.L": (wave(2, 1.6, 6.0), 0.0, 0.0),
        "claw_3.L": (wave(2, 2.1, 6.0), 0.0, 0.0),
    }
    for side, shift in (("L", 0.0), ("R", 1.3)):
        for which, lag in (("upper", 0.0), ("lower", 0.7)):
            for index in range(3):
                pose[f"fin_{which}_{index + 1}.{side}"] = (wave(1, shift + lag + 0.5 * index, 1.6 + 1.2 * index), 0.0, wave(1, shift + lag + 0.5 * index + 1.4, 1.2 + 0.8 * index))
    for index, name in enumerate(tail_bones()):
        pose[name] = (wave(1, 0.6 * index, 1.5 + 0.5 * index), 0.0, wave(1, 0.6 * index + 1.6, 2.0 + 0.9 * index))
    return pose


# --- Vane states (left side; x out, y back, z up, as seen with the chest at the pose's
# own pitch, so a key reads the same however far the body leans) ------------------------

FIN_REST_IDLE: Tuple[VaneAim, VaneAim] = (
    ((0.36, 0.80, 0.48), (0.30, 0.78, 0.55), (0.25, 0.74, 0.62)),
    ((0.44, 0.88, -0.04), (0.38, 0.90, -0.12), (0.32, 0.90, -0.22)),
)
# Fin glide: trailing flat and sharp behind, the pairs stacked like a swept tail.
FIN_TRAIL: Tuple[VaneAim, VaneAim] = (
    ((0.24, 0.94, 0.24), (0.17, 0.97, 0.18), (0.12, 0.98, 0.15)),
    ((0.30, 0.95, -0.04), (0.23, 0.97, -0.07), (0.17, 0.98, -0.10)),
)
# Tight: folded back along the body for the dart and the smear.
FIN_TIGHT: Tuple[VaneAim, VaneAim] = (
    ((0.15, 0.96, 0.22), (0.08, 0.99, 0.12), (0.05, 0.99, 0.07)),
    ((0.19, 0.98, 0.0), (0.12, 0.99, -0.05), (0.08, 0.99, -0.09)),
)
# Flare: fanned wide and high, the biggest shape it makes.
FIN_FLARE: Tuple[VaneAim, VaneAim] = (
    ((0.62, 0.40, 0.68), (0.56, 0.32, 0.76), (0.48, 0.26, 0.84)),
    ((0.80, 0.50, -0.18), (0.78, 0.44, -0.30), (0.72, 0.38, -0.46)),
)
# Raised: swept up behind like a stooping hawk's, for the drive down.
FIN_RAISED: Tuple[VaneAim, VaneAim] = (
    ((0.26, 0.46, 0.85), (0.20, 0.40, 0.89), (0.16, 0.36, 0.92)),
    ((0.36, 0.72, 0.58), (0.30, 0.66, 0.68), (0.26, 0.60, 0.76)),
)
# Veil: the vanes snap shut round the body like a cloak: the upper pair drape over the
# shoulders and hang down the front, their spars the cloak's front edges and their
# membranes running back along the flanks; the lower pair wrap the waist and close in
# front of the belly. Feathered so the membranes lie along the body.
FIN_VEIL: Tuple[VaneAim, VaneAim] = (
    ((0.82, -0.24, 0.52), (-0.05, -0.80, -0.60), (0.02, -0.15, -0.99)),
    ((0.54, 0.08, -0.84), (0.30, -0.94, -0.18), (-0.44, -0.88, -0.10)),
)
FIN_VEIL_FEATHER: Dict[str, Vec3] = {"upper": (0.0, 1.0, 0.0), "lower": (0.0, 0.0, -1.0)}
# Limp: trailing loose behind, tips drooping, for the tumble.
FIN_LIMP: Tuple[VaneAim, VaneAim] = (
    ((0.42, 0.86, -0.20), (0.40, 0.80, -0.44), (0.30, 0.70, -0.65)),
    ((0.50, 0.80, -0.30), (0.44, 0.72, -0.54), (0.32, 0.60, -0.73)),
)
# Flung forward and up by a blow from in front.
FIN_FLUNG: Tuple[VaneAim, VaneAim] = (
    ((0.60, 0.20, 0.78), (0.62, -0.20, 0.76), (0.56, -0.45, 0.70)),
    ((0.80, 0.30, 0.50), (0.80, -0.05, 0.60), (0.70, -0.30, 0.65)),
)
# Strokes for the climb (beating down) and the drop (held high).
FIN_DOWNSTROKE: Tuple[VaneAim, VaneAim] = (
    ((0.72, 0.50, -0.30), (0.66, 0.46, -0.52), (0.56, 0.40, -0.70)),
    ((0.78, 0.50, -0.38), (0.70, 0.44, -0.56), (0.58, 0.38, -0.72)),
)
FIN_UPSTROKE: Tuple[VaneAim, VaneAim] = (
    ((0.48, 0.48, 0.74), (0.42, 0.42, 0.80), (0.36, 0.36, 0.86)),
    ((0.62, 0.64, 0.20), (0.58, 0.62, 0.30), (0.52, 0.58, 0.40)),
)


def mix_aims(a: Tuple[VaneAim, VaneAim], b: Tuple[VaneAim, VaneAim], w: float) -> Tuple[VaneAim, VaneAim]:
    return tuple(tuple(tuple(x + (y - x) * w for x, y in zip(u, v)) for u, v in zip(p, q)) for p, q in zip(a, b))  # type: ignore[return-value]


# Half: between the idle fan and the flare, for recoveries.
FIN_HALF: Tuple[VaneAim, VaneAim] = mix_aims(FIN_REST_IDLE, FIN_FLARE, 0.5)


# --- Tail curves (offsets from its root; root frame unless noted) -----------------------

# Idle: an S behind the body, dropping, then rising so the barb hangs cocked over it.
TAIL_IDLE: Tuple[Vec3, ...] = ((0.0, 0.16, -0.10), (0.03, 0.38, -0.22), (0.05, 0.62, -0.20), (0.04, 0.84, -0.06), (0.0, 0.96, 0.14), (-0.02, 1.0, 0.34))
TAIL_IDLE_B: Tuple[Vec3, ...] = ((0.0, 0.16, -0.10), (-0.03, 0.38, -0.21), (-0.06, 0.62, -0.18), (-0.05, 0.84, -0.03), (0.0, 0.95, 0.17), (0.03, 0.98, 0.37))
# Streaming straight back, a little wave in it.
TAIL_STREAM: Tuple[Vec3, ...] = ((0.0, 0.2, -0.04), (0.02, 0.45, -0.06), (0.0, 0.7, -0.05), (-0.02, 0.95, -0.03), (0.0, 1.2, -0.02))
TAIL_STREAM_B: Tuple[Vec3, ...] = ((0.0, 0.2, -0.04), (-0.02, 0.45, -0.03), (0.0, 0.7, -0.07), (0.02, 0.95, -0.06), (0.0, 1.2, -0.03))
# Coiled under the body, loaded.
TAIL_COIL: Tuple[Vec3, ...] = ((0.0, 0.14, -0.14), (0.02, 0.28, -0.34), (0.03, 0.46, -0.44), (0.02, 0.64, -0.38), (0.0, 0.74, -0.22), (-0.01, 0.76, -0.04))
# Hanging, for the climb.
TAIL_HANG: Tuple[Vec3, ...] = ((0.0, 0.12, -0.16), (0.0, 0.24, -0.42), (0.0, 0.32, -0.68), (0.0, 0.36, -0.94), (0.0, 0.38, -1.2))
# Raised high behind, for the drop and the dive.
TAIL_HIGH: Tuple[Vec3, ...] = ((0.0, 0.18, 0.02), (0.0, 0.40, 0.14), (0.0, 0.60, 0.32), (0.0, 0.74, 0.54), (0.0, 0.80, 0.78))


# --- Body poses -------------------------------------------------------------------------

# Idle: crouched low and coiled in the air, the body pitched well forward, the eye level
# on the opponent; the talon cocked forward and down as a bright diagonal, the free claw
# open out to the side; both knees drawn up under it, the far one higher, feet pointed;
# tail in an S with the barb cocked.
HUNCH_BODY: Pose = {
    "hips": (32.0, 0.0, 0.0), "spine": (8.0, 0.0, 0.0), "chest": (6.0, 0.0, 0.0),
    "neck": (20.0, 0.0, 0.0), "head": (-60.0, 0.0, 0.0),
    "shoulder.R": (0.0, 0.0, -4.0), "upper_arm.R": (40.0, 0.0, -12.0), "forearm.R": (62.0, 0.0, 0.0), "hand.R": (-8.0, 0.0, 0.0), **claws("R", 70.0),
    "shoulder.L": (0.0, 0.0, 4.0), "upper_arm.L": (55.0, 0.0, 26.0), "forearm.L": (55.0, 0.0, 0.0), "hand.L": (10.0, 0.0, 0.0), **claws("L", 12.0, 14.0),
    "thigh.L": (84.0, 0.0, 6.0), "shin.L": (-72.0, 0.0, 0.0), "foot.L": (-10.0, 0.0, 0.0), "toe.L": (-16.0, 0.0, 0.0),
    "thigh.R": (60.0, 0.0, -5.0), "shin.R": (-58.0, 0.0, 0.0), "foot.R": (-22.0, 0.0, 0.0), "toe.R": (-20.0, 0.0, 0.0),
}
# The breath's other half: the weight shifts, the talon re-cocks, the free claw drifts.
HUNCH_B_BODY: Pose = add_pose(HUNCH_BODY, {
    "hips": (2.0, 0.0, 1.5), "chest": (-1.5, 0.0, 0.0), "head": (-0.5, 0.0, 0.0),
    "upper_arm.R": (4.0, 0.0, 0.0), "forearm.R": (-3.0, 0.0, 0.0),
    "upper_arm.L": (-6.0, 0.0, 4.0), "forearm.L": (8.0, 0.0, 0.0), **claws("L", 10.0, -4.0),
    "thigh.L": (-5.0, 0.0, 0.0), "thigh.R": (6.0, 0.0, 0.0), "shin.R": (-6.0, 0.0, 0.0),
    "_loc": (0.0, 0.0, -0.012),
})

# Fin glide: the body almost level and low, the eye up on the heading, arms swept back
# along the flanks (the talon trailing like a rudder), legs stretched behind.
GLIDE_BODY: Pose = {
    "hips": (62.0, 0.0, 0.0), "spine": (6.0, 0.0, 0.0), "chest": (6.0, 0.0, 0.0),
    "neck": (14.0, 0.0, 0.0), "head": (-82.0, 0.0, 0.0),
    "upper_arm.R": (-14.0, 0.0, -10.0), "forearm.R": (20.0, 0.0, 0.0), "hand.R": (-10.0, 0.0, 0.0), **claws("R", 60.0),
    "upper_arm.L": (-10.0, 0.0, 14.0), "forearm.L": (24.0, 0.0, 0.0), "hand.L": (-6.0, 0.0, 0.0), **claws("L", 20.0, 6.0),
    "thigh.L": (-6.0, 0.0, 4.0), "shin.L": (-10.0, 0.0, 0.0), "foot.L": (-40.0, 0.0, 0.0), "toe.L": (-10.0, 0.0, 0.0),
    "thigh.R": (-12.0, 0.0, -4.0), "shin.R": (-8.0, 0.0, 0.0), "foot.R": (-42.0, 0.0, 0.0), "toe.R": (-10.0, 0.0, 0.0),
}
# Boost: a harder, flatter dart, everything tucked.
BOOST_BODY: Pose = merged(GLIDE_BODY, {
    "hips": (70.0, 0.0, 0.0), "spine": (4.0, 0.0, 0.0), "chest": (4.0, 0.0, 0.0), "neck": (10.0, 0.0, 0.0), "head": (-84.0, 0.0, 0.0),
    "upper_arm.R": (-28.0, 0.0, -6.0), "forearm.R": (14.0, 0.0, 0.0), "upper_arm.L": (-26.0, 0.0, 8.0), "forearm.L": (16.0, 0.0, 0.0),
    "thigh.L": (-10.0, 0.0, 2.0), "thigh.R": (-14.0, 0.0, -2.0), "shin.L": (-6.0, 0.0, 0.0), "shin.R": (-4.0, 0.0, 0.0),
})

# Talon Lunge. Coil: dropped low and wound up, the talon drawn back beside the hip with
# the blade already level at the opponent, the free claw forward for balance, knees tucked.
COIL_BODY: Pose = {
    "hips": (44.0, 0.0, -4.0), "spine": (12.0, 0.0, 0.0), "chest": (8.0, -10.0, 0.0),
    "neck": (22.0, 0.0, 0.0), "head": (-80.0, 6.0, 0.0),
    "shoulder.R": (0.0, 0.0, 6.0), "upper_arm.R": (-14.0, 0.0, -18.0), "forearm.R": (128.0, 0.0, 0.0), "hand.R": (-14.0, 0.0, 0.0), **claws("R", 80.0),
    "upper_arm.L": (78.0, 0.0, 14.0), "forearm.L": (36.0, 0.0, 0.0), "hand.L": (12.0, 0.0, 0.0), **claws("L", 4.0, 18.0),
    "thigh.L": (92.0, 0.0, 8.0), "shin.L": (-92.0, 0.0, 0.0), "foot.L": (18.0, 0.0, 0.0), "toe.L": (20.0, 0.0, 0.0),
    "thigh.R": (78.0, 0.0, -6.0), "shin.R": (-84.0, 0.0, 0.0), "foot.R": (14.0, 0.0, 0.0), "toe.R": (20.0, 0.0, 0.0),
    "_loc": (0.0, 0.07, -0.06),
}
# Thrust: uncoiled into one straight line, body, arm and blade, legs whipped out behind.
THRUST_BODY: Pose = {
    "hips": (58.0, 0.0, 2.0), "spine": (6.0, 0.0, 0.0), "chest": (4.0, 8.0, 0.0),
    "neck": (12.0, 0.0, 0.0), "head": (-76.0, -4.0, 0.0),
    "shoulder.R": (0.0, 0.0, -10.0), "upper_arm.R": (148.0, 0.0, -8.0), "forearm.R": (8.0, 0.0, 0.0), "hand.R": (0.0, 0.0, 0.0), **claws("R", 80.0),
    "upper_arm.L": (-24.0, 0.0, 20.0), "forearm.L": (20.0, 0.0, 0.0), "hand.L": (-6.0, 0.0, 0.0), **claws("L", 20.0, 6.0),
    "thigh.L": (-4.0, 0.0, 4.0), "shin.L": (-14.0, 0.0, 0.0), "foot.L": (-30.0, 0.0, 0.0), "toe.L": (-10.0, 0.0, 0.0),
    "thigh.R": (-16.0, 0.0, -4.0), "shin.R": (-8.0, 0.0, 0.0), "foot.R": (-34.0, 0.0, 0.0), "toe.R": (-10.0, 0.0, 0.0),
    "_loc": (0.0, -0.12, 0.0),
}

# Execution (the dunk): rise over the target with the vanes flared and the talon raised
# overhead, point down; then drop on it, pin it with the talon and drive it down.
EXEC_RISE_BODY: Pose = {
    "hips": (6.0, 0.0, 0.0), "spine": (-4.0, 0.0, 0.0), "chest": (-6.0, 0.0, 0.0),
    "neck": (14.0, 0.0, 0.0), "head": (2.0, 0.0, 0.0),
    "shoulder.R": (0.0, 0.0, -20.0), "upper_arm.R": (150.0, 0.0, -32.0), "forearm.R": (30.0, 0.0, 0.0), "hand.R": (0.0, 0.0, 0.0), **claws("R", 80.0),
    "upper_arm.L": (30.0, 0.0, 40.0), "forearm.L": (40.0, 0.0, 0.0), **claws("L", 0.0, 18.0),
    "thigh.L": (60.0, 0.0, 8.0), "shin.L": (-70.0, 0.0, 0.0), "foot.L": (20.0, 0.0, 0.0),
    "thigh.R": (30.0, 0.0, -6.0), "shin.R": (-50.0, 0.0, 0.0), "foot.R": (10.0, 0.0, 0.0),
    "_loc": (0.0, 0.02, 0.14),
}
EXEC_APEX_BODY: Pose = merged(EXEC_RISE_BODY, {
    "spine": (-8.0, 0.0, 0.0), "chest": (-10.0, 0.0, 0.0), "head": (10.0, 0.0, 0.0),
    "upper_arm.R": (166.0, 0.0, -34.0), "forearm.R": (22.0, 0.0, 0.0), "head": (10.0, 0.0, 8.0),
    "_loc": (0.0, 0.03, 0.2),
})
# The strike: pitched over the target, the talon driven straight down in front of it,
# legs drawn up to land on it.
EXEC_STRIKE_BODY: Pose = {
    "hips": (40.0, 0.0, 0.0), "spine": (14.0, 0.0, 0.0), "chest": (8.0, 0.0, 0.0),
    "neck": (6.0, 0.0, 0.0), "head": (-26.0, 0.0, 0.0),
    "shoulder.R": (0.0, 0.0, -6.0), "upper_arm.R": (91.0, 0.0, -6.0), "forearm.R": (8.0, 0.0, 0.0), **claws("R", 80.0),
    "upper_arm.L": (70.0, 0.0, 20.0), "forearm.L": (30.0, 0.0, 0.0), **claws("L", 30.0, 10.0),
    "thigh.L": (70.0, 0.0, 10.0), "shin.L": (-90.0, 0.0, 0.0), "foot.L": (40.0, 0.0, 0.0),
    "thigh.R": (26.0, 0.0, -8.0), "shin.R": (-54.0, 0.0, 0.0), "foot.R": (36.0, 0.0, 0.0),
    "_loc": (0.0, -0.08, -0.06),
}
EXEC_DRIVE_BODY: Pose = merged(EXEC_STRIKE_BODY, {
    "hips": (45.0, 0.0, 0.0), "spine": (16.0, 0.0, 0.0), "head": (-31.0, 0.0, 0.0),
    "upper_arm.R": (94.0, 0.0, -4.0), "forearm.R": (8.0, 0.0, 0.0),
    "thigh.L": (78.0, 0.0, 10.0), "thigh.R": (32.0, 0.0, -8.0),
    "_loc": (0.0, -0.08, -0.14),
})

# Void Step. Crouch: sunk low and curled, everything drawn in, the eye flaring.
CROUCH_BODY: Pose = {
    "hips": (54.0, 0.0, 0.0), "spine": (18.0, 0.0, 0.0), "chest": (14.0, 0.0, 0.0),
    "neck": (20.0, 0.0, 0.0), "head": (-96.0, 0.0, 0.0),
    "upper_arm.R": (30.0, 0.0, -6.0), "forearm.R": (104.0, 0.0, 0.0), "hand.R": (-20.0, 0.0, 0.0), **claws("R", 80.0),
    "upper_arm.L": (40.0, 0.0, 10.0), "forearm.L": (110.0, 0.0, 0.0), "hand.L": (20.0, 0.0, 0.0), **claws("L", 40.0, 4.0),
    "thigh.L": (104.0, 0.0, 6.0), "shin.L": (-112.0, 0.0, 0.0), "foot.L": (30.0, 0.0, 0.0), "toe.L": (30.0, 0.0, 0.0),
    "thigh.R": (98.0, 0.0, -6.0), "shin.R": (-108.0, 0.0, 0.0), "foot.R": (28.0, 0.0, 0.0), "toe.R": (30.0, 0.0, 0.0),
    "_loc": (0.0, 0.04, -0.10),
}
# Smear: stretched into one long line at the vanishing point.
SMEAR_BODY: Pose = {
    "hips": (78.0, 0.0, 0.0), "spine": (4.0, 0.0, 0.0), "chest": (2.0, 0.0, 0.0),
    "neck": (6.0, 0.0, 0.0), "head": (-84.0, 0.0, 0.0),
    "upper_arm.R": (-40.0, 0.0, -4.0), "forearm.R": (6.0, 0.0, 0.0), "hand.R": (0.0, 0.0, 0.0), **claws("R", 80.0),
    "upper_arm.L": (-40.0, 0.0, 4.0), "forearm.L": (6.0, 0.0, 0.0), **claws("L", 20.0),
    "thigh.L": (-8.0, 0.0, 2.0), "shin.L": (-4.0, 0.0, 0.0), "foot.L": (-50.0, 0.0, 0.0), "toe.L": (-20.0, 0.0, 0.0),
    "thigh.R": (-10.0, 0.0, -2.0), "shin.R": (-4.0, 0.0, 0.0), "foot.R": (-50.0, 0.0, 0.0), "toe.R": (-20.0, 0.0, 0.0),
    "_loc": (0.0, -0.18, 0.02),
}
# Reappear: landed low behind the opponent, talon drawn back to strike, vanes snapping
# open, the momentum carrying it on.
ARRIVE_BODY: Pose = merged(COIL_BODY, {
    "hips": (40.0, 0.0, 6.0), "chest": (8.0, 12.0, 0.0), "head": (-76.0, -8.0, 0.0),
    "shoulder.R": (0.0, 0.0, 0.0), "upper_arm.R": (-6.0, 0.0, -4.0),
    "upper_arm.L": (60.0, 0.0, 34.0), "forearm.L": (30.0, 0.0, 0.0), **claws("L", 0.0, 20.0),
    "thigh.L": (84.0, 0.0, 12.0), "shin.L": (-80.0, 0.0, 0.0), "thigh.R": (50.0, 0.0, -10.0), "shin.R": (-50.0, 0.0, 0.0),
    "_loc": (0.0, 0.10, -0.04),
})

# Fin Veil (parry): the body curls in behind the closing vanes, both arms up in a tight
# guard before the chest, the talon raised upright in front of the eye.
VEIL_BODY: Pose = {
    "hips": (16.0, 0.0, 0.0), "spine": (10.0, 0.0, 0.0), "chest": (6.0, 0.0, 0.0),
    "neck": (16.0, 0.0, 0.0), "head": (-40.0, 0.0, 0.0),
    "shoulder.R": (14.0, 0.0, 0.0), "upper_arm.R": (78.0, 0.0, -5.0), "forearm.R": (86.0, 0.0, 0.0), "hand.R": (-10.0, 0.0, 0.0), **claws("R", 80.0),
    "shoulder.L": (14.0, 0.0, 0.0), "upper_arm.L": (72.0, 0.0, 5.0), "forearm.L": (92.0, 0.0, 0.0), "hand.L": (10.0, 0.0, 0.0), **claws("L", 50.0),
    "thigh.L": (84.0, 0.0, 4.0), "shin.L": (-96.0, 0.0, 0.0), "foot.L": (24.0, 0.0, 0.0),
    "thigh.R": (74.0, 0.0, -4.0), "shin.R": (-90.0, 0.0, 0.0), "foot.R": (22.0, 0.0, 0.0),
    "_loc": (0.0, 0.03, 0.0),
}

# Tail Lash (break): upright, arms flung wide, a flat spin with the tail straight out.
LASH_BODY: Pose = {
    "hips": (14.0, 0.0, 0.0), "spine": (2.0, 0.0, 0.0), "chest": (-4.0, 0.0, 0.0),
    "neck": (10.0, 0.0, 0.0), "head": (-18.0, 0.0, 0.0),
    "upper_arm.R": (40.0, 0.0, -64.0), "forearm.R": (20.0, 0.0, 0.0), **claws("R", 80.0),
    "upper_arm.L": (40.0, 0.0, 64.0), "forearm.L": (20.0, 0.0, 0.0), **claws("L", 0.0, 20.0),
    "thigh.L": (40.0, 0.0, 16.0), "shin.L": (-50.0, 0.0, 0.0), "thigh.R": (30.0, 0.0, -16.0), "shin.R": (-40.0, 0.0, 0.0),
}
LASH_WIND_BODY: Pose = merged(LASH_BODY, {"hips": (24.0, -40.0, 0.0), "chest": (6.0, -14.0, 0.0), "head": (-30.0, 20.0, 0.0), "upper_arm.R": (60.0, 0.0, -30.0), "forearm.R": (60.0, 0.0, 0.0), "upper_arm.L": (70.0, 0.0, 10.0), "forearm.L": (70.0, 0.0, 0.0)})
STAGGER_BODY: Pose = merged(HUNCH_BODY, {"hips": (40.0, 0.0, 4.0), "spine": (14.0, 0.0, 0.0), "chest": (12.0, 0.0, 0.0), "neck": (24.0, 0.0, 0.0), "head": (-60.0, 0.0, -8.0), "upper_arm.R": (20.0, 0.0, -10.0), "forearm.R": (40.0, 0.0, 0.0), "upper_arm.L": (14.0, 0.0, 10.0), "forearm.L": (20.0, 0.0, 0.0)})
# Tail out straight from the hips, for the spin (hips frame: back, and a little out).
TAIL_LASH: Tuple[Vec3, ...] = ((0.0, 0.25, -0.02), (0.06, 0.55, 0.0), (0.12, 0.85, 0.02), (0.18, 1.15, 0.04))
TAIL_LASH_WIND: Tuple[Vec3, ...] = ((0.06, 0.18, -0.08), (0.22, 0.30, -0.16), (0.40, 0.34, -0.22), (0.56, 0.26, -0.24), (0.70, 0.10, -0.22))

# Launched: limp and tumbling end over end.
TUMBLE_SPLAY: Pose = {
    "hips": (0.0, 0.0, 0.0), "spine": (-8.0, 0.0, 0.0), "chest": (-10.0, 0.0, 0.0), "neck": (-10.0, 0.0, 0.0), "head": (-10.0, 0.0, 0.0),
    "upper_arm.L": (120.0, 0.0, 40.0), "forearm.L": (20.0, 0.0, 0.0), "upper_arm.R": (-30.0, 0.0, -50.0), "forearm.R": (40.0, 0.0, 0.0), **claws("R", 70.0), **claws("L", 0.0, 16.0),
    "thigh.L": (30.0, 0.0, 20.0), "shin.L": (-40.0, 0.0, 0.0), "thigh.R": (-30.0, 0.0, -16.0), "shin.R": (-20.0, 0.0, 0.0), "foot.L": (-20.0, 0.0, 0.0), "foot.R": (-30.0, 0.0, 0.0),
}
TUMBLE_FLAIL: Pose = {
    "hips": (0.0, 0.0, 0.0), "spine": (16.0, 0.0, 0.0), "chest": (14.0, 0.0, 0.0), "neck": (20.0, 0.0, 0.0), "head": (-20.0, 0.0, 0.0),
    "upper_arm.L": (-40.0, 0.0, 60.0), "forearm.L": (50.0, 0.0, 0.0), "upper_arm.R": (110.0, 0.0, -30.0), "forearm.R": (10.0, 0.0, 0.0), **claws("R", 70.0), **claws("L", 30.0),
    "thigh.L": (-40.0, 0.0, 10.0), "shin.L": (-70.0, 0.0, 0.0), "thigh.R": (50.0, 0.0, -24.0), "shin.R": (-60.0, 0.0, 0.0), "foot.L": (10.0, 0.0, 0.0), "foot.R": (20.0, 0.0, 0.0),
}
TAIL_FLAIL_A: Tuple[Vec3, ...] = ((0.04, 0.2, -0.1), (0.14, 0.4, -0.22), (0.20, 0.64, -0.24), (0.14, 0.88, -0.14), (0.02, 1.02, 0.0))
TAIL_FLAIL_B: Tuple[Vec3, ...] = ((-0.06, 0.2, -0.06), (-0.2, 0.42, -0.12), (-0.26, 0.68, -0.2), (-0.18, 0.92, -0.18), (-0.04, 1.08, -0.1))

# Dunked: gut-punched down the Well, folded round the blow with everything thrown at the
# dunker, flailing, then tucked; recover cracks the vanes open and it climbs out.
GUT_HIT: Pose = {
    "hips": (6.0, 0.0, 0.0), "spine": (26.0, 0.0, 0.0), "chest": (18.0, 0.0, 0.0), "neck": (16.0, 0.0, 0.0), "head": (-10.0, 0.0, 0.0),
    "upper_arm.L": (100.0, 0.0, 24.0), "forearm.L": (10.0, 0.0, 0.0), "hand.L": (-10.0, 0.0, 0.0), **claws("L", -10.0, 18.0),
    "upper_arm.R": (122.0, 0.0, -26.0), "forearm.R": (14.0, 0.0, 0.0), **claws("R", 60.0),
    "thigh.L": (98.0, 0.0, 12.0), "shin.L": (-10.0, 0.0, 0.0), "foot.L": (-20.0, 0.0, 0.0),
    "thigh.R": (90.0, 0.0, -10.0), "shin.R": (-22.0, 0.0, 0.0), "foot.R": (-24.0, 0.0, 0.0),
    "_loc": (0.0, 0.0, -0.08),
}
GUT_HIT_PEAK: Pose = add_pose(GUT_HIT, {"spine": (6.0, 0.0, 0.0), "head": (8.0, 0.0, 0.0), "upper_arm.L": (12.0, 0.0, 6.0), "upper_arm.R": (12.0, 0.0, 2.0), "thigh.L": (10.0, 0.0, 4.0), "thigh.R": (12.0, 0.0, -4.0)})
GUT_FLAIL_A: Pose = add_pose(GUT_HIT, {"upper_arm.L": (22.0, 0.0, 10.0), "forearm.L": (-8.0, 0.0, 0.0), "upper_arm.R": (-4.0, 0.0, 8.0), "thigh.L": (-16.0, 0.0, 0.0), "shin.L": (-18.0, 0.0, 0.0), "thigh.R": (14.0, 0.0, 0.0), "head": (-8.0, 6.0, 4.0)})
GUT_FLAIL_B: Pose = add_pose(GUT_HIT, {"upper_arm.L": (-12.0, 0.0, -8.0), "upper_arm.R": (18.0, 0.0, 2.0), "forearm.R": (-8.0, 0.0, 0.0), "thigh.L": (12.0, 0.0, 0.0), "thigh.R": (-16.0, 0.0, 0.0), "shin.R": (-16.0, 0.0, 0.0), "head": (6.0, -6.0, -4.0)})
CRUMPLED: Pose = {
    "hips": (44.0, 0.0, 0.0), "spine": (26.0, 0.0, 0.0), "chest": (20.0, 0.0, 0.0), "neck": (26.0, 0.0, 0.0), "head": (-10.0, 0.0, 0.0),
    "upper_arm.L": (60.0, 0.0, 10.0), "forearm.L": (104.0, 0.0, 0.0), "hand.L": (20.0, 0.0, 0.0), **claws("L", 40.0),
    "upper_arm.R": (50.0, 0.0, -10.0), "forearm.R": (96.0, 0.0, 0.0), **claws("R", 80.0),
    "thigh.L": (100.0, 0.0, 6.0), "shin.L": (-120.0, 0.0, 0.0), "foot.L": (30.0, 0.0, 0.0),
    "thigh.R": (94.0, 0.0, -6.0), "shin.R": (-112.0, 0.0, 0.0), "foot.R": (30.0, 0.0, 0.0),
}
UNFURL: Pose = {
    "hips": (-6.0, 0.0, 0.0), "spine": (-6.0, 0.0, 0.0), "chest": (-10.0, 0.0, 0.0), "neck": (6.0, 0.0, 0.0), "head": (-20.0, 0.0, 0.0),
    "upper_arm.L": (40.0, 0.0, 60.0), "forearm.L": (20.0, 0.0, 0.0), **claws("L", -6.0, 16.0),
    "upper_arm.R": (40.0, 0.0, -60.0), "forearm.R": (24.0, 0.0, 0.0), **claws("R", 70.0),
    "thigh.L": (20.0, 0.0, 10.0), "shin.L": (-30.0, 0.0, 0.0), "thigh.R": (6.0, 0.0, -10.0), "shin.R": (-20.0, 0.0, 0.0),
    "_loc": (0.0, 0.0, 0.04),
}
CLIMB: Pose = {
    "hips": (-2.0, 0.0, 0.0), "spine": (-4.0, 0.0, 0.0), "chest": (-6.0, 0.0, 0.0), "neck": (12.0, 0.0, 0.0), "head": (-30.0, 0.0, 0.0),
    "upper_arm.L": (-20.0, 0.0, 22.0), "forearm.L": (30.0, 0.0, 0.0), "upper_arm.R": (-16.0, 0.0, -22.0), "forearm.R": (30.0, 0.0, 0.0), **claws("L", 20.0), **claws("R", 70.0),
    "thigh.L": (-6.0, 0.0, 4.0), "shin.L": (-14.0, 0.0, 0.0), "foot.L": (-40.0, 0.0, 0.0), "toe.L": (-10.0, 0.0, 0.0),
    "thigh.R": (-10.0, 0.0, -4.0), "shin.R": (-10.0, 0.0, 0.0), "foot.R": (-42.0, 0.0, 0.0), "toe.R": (-10.0, 0.0, 0.0),
    "_loc": (0.0, 0.0, 0.05),
}

# Directional movement, blended in game by the heading relative to the facing:
#   forward: low and level into the heading, vanes trailing, tail streaming;
#   back:    leaning away, the eye still level on the enemy, the talon up in guard, legs
#            swung forward, vanes beating forward to shove it back;
#   up:      stretched, legs and tail hanging, vanes beating down;
#   down:    knees tucked, vanes held high, tail raised.
MOVE_FORWARD_BODY: Pose = merged(GLIDE_BODY, {
    "hips": (56.0, 0.0, 0.0), "neck": (16.0, 0.0, 0.0), "head": (-78.0, 0.0, 0.0),
    "upper_arm.R": (34.0, 0.0, -10.0), "forearm.R": (40.0, 0.0, 0.0),
    "thigh.L": (10.0, 0.0, 4.0), "shin.L": (-24.0, 0.0, 0.0),
})
MOVE_BACK_BODY: Pose = {
    "hips": (-8.0, 0.0, 0.0), "spine": (-4.0, 0.0, 0.0), "chest": (0.0, 0.0, 0.0), "neck": (30.0, 0.0, 0.0), "head": (-24.0, 0.0, 0.0),
    "upper_arm.R": (70.0, 0.0, -14.0), "forearm.R": (70.0, 0.0, 0.0), "hand.R": (-10.0, 0.0, 0.0), **claws("R", 80.0),
    "upper_arm.L": (60.0, 0.0, 30.0), "forearm.L": (50.0, 0.0, 0.0), **claws("L", 10.0, 16.0),
    "thigh.L": (70.0, 0.0, 6.0), "shin.L": (-40.0, 0.0, 0.0), "foot.L": (10.0, 0.0, 0.0),
    "thigh.R": (56.0, 0.0, -6.0), "shin.R": (-50.0, 0.0, 0.0), "foot.R": (6.0, 0.0, 0.0),
}
MOVE_UP_BODY: Pose = {
    "hips": (8.0, 0.0, 0.0), "spine": (0.0, 0.0, 0.0), "chest": (-2.0, 0.0, 0.0), "neck": (16.0, 0.0, 0.0), "head": (-28.0, 0.0, 0.0),
    "upper_arm.R": (20.0, 0.0, -18.0), "forearm.R": (40.0, 0.0, 0.0), **claws("R", 80.0),
    "upper_arm.L": (16.0, 0.0, 24.0), "forearm.L": (30.0, 0.0, 0.0), **claws("L", 16.0, 8.0),
    "thigh.L": (-4.0, 0.0, 3.0), "shin.L": (-16.0, 0.0, 0.0), "foot.L": (-44.0, 0.0, 0.0), "toe.L": (-10.0, 0.0, 0.0),
    "thigh.R": (-10.0, 0.0, -3.0), "shin.R": (-12.0, 0.0, 0.0), "foot.R": (-46.0, 0.0, 0.0), "toe.R": (-10.0, 0.0, 0.0),
    "_loc": (0.0, 0.0, 0.03),
}
MOVE_DOWN_BODY: Pose = merged(HUNCH_BODY, {
    "hips": (34.0, 0.0, 0.0), "spine": (16.0, 0.0, 0.0), "neck": (22.0, 0.0, 0.0), "head": (-72.0, 0.0, 0.0),
    "thigh.L": (96.0, 0.0, 6.0), "shin.L": (-96.0, 0.0, 0.0), "foot.L": (20.0, 0.0, 0.0),
    "thigh.R": (86.0, 0.0, -6.0), "shin.R": (-90.0, 0.0, 0.0), "foot.R": (16.0, 0.0, 0.0),
    "_loc": (0.0, 0.0, -0.03),
})


def compose(body: Pose, fins: Tuple[VaneAim, VaneAim], tail_points: Sequence[Vec3], *, tail_frame: str = "root", feather: Optional[Dict[str, Vec3]] = None, right: Optional[Tuple[VaneAim, VaneAim]] = None, ref: Optional[float] = None) -> Pose:
    """A full pose: the body's channels, then the vanes and the tail laid on top of it."""
    pose = vanes(dict(body), fins[0], fins[1], right=right, feather=feather, ref=ref)
    return tail(pose, tail_points, frame=tail_frame)


def build_key_poses() -> Dict[str, Pose]:
    global IDLE
    IDLE = {}
    IDLE = compose(HUNCH_BODY, FIN_REST_IDLE, TAIL_IDLE)
    poses = {
        "idle": IDLE,
        "idle_b": compose(HUNCH_B_BODY, mix_aims(FIN_REST_IDLE, FIN_HALF, 0.25), TAIL_IDLE_B),
        "glide": compose(GLIDE_BODY, FIN_TRAIL, TAIL_STREAM),
        "boost": compose(BOOST_BODY, FIN_TIGHT, TAIL_STREAM),
        "lunge_coil": compose(COIL_BODY, mix_aims(FIN_TIGHT, FIN_REST_IDLE, 0.4), TAIL_COIL),
        "lunge_thrust": compose(THRUST_BODY, FIN_TRAIL, TAIL_STREAM),
        "exec_rise": compose(EXEC_RISE_BODY, FIN_FLARE, TAIL_HANG),
        "exec_apex": compose(EXEC_APEX_BODY, FIN_FLARE, TAIL_HANG),
        "exec_strike": compose(EXEC_STRIKE_BODY, FIN_RAISED, TAIL_HIGH),
        "exec_drive": compose(EXEC_DRIVE_BODY, FIN_RAISED, TAIL_HIGH),
        "void_crouch": compose(CROUCH_BODY, FIN_TIGHT, TAIL_COIL),
        "void_smear": compose(SMEAR_BODY, FIN_TIGHT, TAIL_STREAM),
        "void_arrive": compose(ARRIVE_BODY, mix_aims(FIN_TIGHT, FIN_HALF, 0.6), TAIL_IDLE),
        "veil": compose(VEIL_BODY, FIN_VEIL, TAIL_COIL, feather=FIN_VEIL_FEATHER),
        "lash_wind": compose(LASH_WIND_BODY, FIN_HALF, TAIL_LASH_WIND, tail_frame="hips"),
        "lash": compose(LASH_BODY, FIN_FLARE, TAIL_LASH, tail_frame="hips"),
        "tumble": compose(TUMBLE_SPLAY, FIN_LIMP, TAIL_FLAIL_A),
        "gut_hit": compose(GUT_HIT, FIN_FLUNG, TAIL_FLAIL_B),
        "crumpled": compose(CRUMPLED, FIN_TIGHT, TAIL_COIL),
        "climb": compose(CLIMB, FIN_DOWNSTROKE, TAIL_HANG),
        "move_forward": compose(MOVE_FORWARD_BODY, FIN_TRAIL, TAIL_STREAM),
        "move_back": compose(MOVE_BACK_BODY, FIN_FLUNG, TAIL_COIL),
        "move_up": compose(MOVE_UP_BODY, FIN_DOWNSTROKE, TAIL_HANG),
        "move_down": compose(MOVE_DOWN_BODY, FIN_UPSTROKE, TAIL_HIGH),
    }
    KEY_POSES.update(poses)
    return poses


# Tail lagging behind the Tail Lash's spin, then cracking through past it (hips frame).
TAIL_LASH_LAG: Tuple[Vec3, ...] = ((0.05, 0.25, -0.02), (0.18, 0.5, 0.0), (0.38, 0.72, 0.02), (0.62, 0.86, 0.04))
TAIL_LASH_CRACK: Tuple[Vec3, ...] = ((-0.04, 0.25, -0.02), (-0.14, 0.52, 0.0), (-0.32, 0.76, 0.02), (-0.56, 0.92, 0.04))


def spun(pose: Pose, axis: int, degrees: float, extra: Optional[Pose] = None) -> Pose:
    """The pose turned about the hips (axis 0 tumbles end over end, 1 spins flat); the
    vanes and tail keep their places on the body because they are posed first."""
    offset = [0.0, 0.0, 0.0]
    offset[axis] = degrees
    return add_pose(add_pose(pose, {"hips": tuple(offset)}), extra or {})


# --------------------------------------------------------------------------------------
# T'ai chi: slow forms for the opening, where the Seer mirrors its pilot
# --------------------------------------------------------------------------------------
# The arms and legs are placed through points (`limb`), easier than Euler angles for
# flowing forms; the vanes settle into a calm half-closed fan and the tail hangs in a long
# S that sways against each weight shift.


def limb(pose: Pose, bones: Sequence[str], points: Sequence[Vec3], *, frame: str = "root", compat: Optional[Pose] = None) -> Pose:
    """Lay a limb's bones through points (rest-pose metres in `frame`, from its root
    joint outward): each bone aims at the next point along the polyline."""
    head = (fk(pose, S.rig.data.bones[bones[0]].parent.name) @ rest_offset(bones[0])).to_translation()
    carry = frame_space(pose, frame)
    root = fk(pose, "root").to_translation()
    path = [head] + [carry(p) if frame != "root" else root + Vector(p) for p in points]
    return follow(pose, bones, path, compat if compat is not None else IDLE or None)


def arm_to(pose: Pose, side: str, elbow: Vec3, wrist: Vec3, knuckle: Vec3) -> Pose:
    sign = 1 if side == "L" else -1
    pts = [mirrored(p, sign) for p in (elbow, wrist, knuckle)]
    return limb(pose, [f"upper_arm.{side}", f"forearm.{side}", f"hand.{side}"], pts)


def mirror_body(pose: Pose) -> Pose:
    """The body's FK channels mirrored left for right (vanes and tail are laid afterward)."""
    out: Pose = {}
    for name, (x, y, z) in pose.items():
        if name == "_loc":
            out[name] = (-x, y, z)
        elif name.endswith(".L"):
            out[name[:-2] + ".R"] = (x, -y, -z)
        elif name.endswith(".R"):
            out[name[:-2] + ".L"] = (x, -y, -z)
        else:
            out[name] = (x, -y, -z)
    return out


FIN_CALM: Tuple[VaneAim, VaneAim] = (
    ((0.32, 0.82, 0.48), (0.26, 0.86, 0.44), (0.21, 0.88, 0.42)),
    ((0.40, 0.88, -0.24), (0.33, 0.88, -0.34), (0.27, 0.86, -0.43)),
)
TAIL_CALM: Tuple[Vec3, ...] = ((0.0, 0.14, -0.14), (0.02, 0.30, -0.36), (0.04, 0.46, -0.58), (0.03, 0.62, -0.76), (-0.01, 0.80, -0.86), (-0.04, 0.98, -0.9))


def tail_sway(points: Sequence[Vec3], amount: float) -> List[Vec3]:
    """The calm tail swung sideways, more toward the tip (positive to the left)."""
    return [(x + amount * (i + 1) / len(points), y, z) for i, (x, y, z) in enumerate(points)]


# The stance: upright, knees soft, eye level. Wrists and claws relaxed.
TC_STAND: Pose = {
    "hips": (4.0, 0.0, 0.0), "spine": (2.0, 0.0, 0.0), "chest": (-2.0, 0.0, 0.0), "neck": (8.0, 0.0, 0.0), "head": (-12.0, 0.0, 0.0),
    "thigh.L": (14.0, 0.0, 3.0), "shin.L": (-16.0, 0.0, 0.0), "foot.L": (6.0, 0.0, 0.0),
    "thigh.R": (14.0, 0.0, -3.0), "shin.R": (-16.0, 0.0, 0.0), "foot.R": (6.0, 0.0, 0.0),
    "upper_arm.L": (6.0, 0.0, 8.0), "forearm.L": (12.0, 0.0, 0.0), "upper_arm.R": (6.0, 0.0, -8.0), "forearm.R": (12.0, 0.0, 0.0),
    **claws("L", 14.0, 6.0), **claws("R", 70.0), "_loc": (0.0, 0.0, -0.03),
}


def taichi_poses() -> Dict[str, Pose]:
    """The forms, body only: ready, commence, cloud hands both ways, white crane spreads its
    wings, and the golden rooster stands on one leg (both legs)."""
    ready = dict(TC_STAND)
    commence = arm_to(arm_to(add_pose(TC_STAND, {"thigh.L": (10.0, 0.0, 0.0), "shin.L": (-12.0, 0.0, 0.0), "thigh.R": (10.0, 0.0, 0.0), "shin.R": (-12.0, 0.0, 0.0), "_loc": (0.0, 0.0, -0.03)}),
                            "L", (0.2, -0.27, 1.30), (0.2, -0.56, 1.37), (0.2, -0.64, 1.31)),
                     "R", (0.2, -0.27, 1.30), (0.2, -0.56, 1.37), (0.2, -0.64, 1.31))
    cloud_body = merged(TC_STAND, {
        "hips": (4.0, 10.0, -3.0), "spine": (2.0, 8.0, 0.0), "chest": (-2.0, 8.0, 0.0), "neck": (8.0, 6.0, 0.0), "head": (-12.0, 4.0, 0.0),
        "thigh.L": (26.0, 0.0, 6.0), "shin.L": (-30.0, 0.0, 0.0), "foot.L": (8.0, 0.0, 0.0),
        "thigh.R": (6.0, 0.0, -10.0), "shin.R": (-6.0, 0.0, 0.0), "foot.R": (2.0, 0.0, 0.0),
        "_loc": (0.06, 0.0, -0.05),
    })
    high, low = ((0.36, -0.18, 1.36), (0.24, -0.42, 1.55), (0.17, -0.47, 1.63)), ((0.30, -0.12, 1.15), (0.10, -0.33, 1.11), (0.01, -0.38, 1.09))
    cloud_l = arm_to(arm_to(cloud_body, "L", *high), "R", *low)
    cloud_r = arm_to(arm_to(mirror_body(cloud_body), "R", *high), "L", *low)
    # Mid-crossing: the rising hand passes out in front, the falling one wide and low.
    rising, falling = ((0.36, -0.22, 1.22), (0.30, -0.47, 1.30), (0.26, -0.55, 1.30)), ((0.40, -0.06, 1.24), (0.42, -0.24, 1.08), (0.40, -0.31, 1.03))
    cross_lr = arm_to(arm_to(mix_pose(cloud_body, mirror_body(cloud_body), 0.5), "R", *rising), "L", *falling)
    cross_rl = arm_to(arm_to(mix_pose(cloud_body, mirror_body(cloud_body), 0.5), "L", *rising), "R", *falling)
    spread_body = merged(TC_STAND, {
        "hips": (2.0, -6.0, 2.0), "spine": (0.0, -4.0, 0.0), "chest": (-4.0, -4.0, 0.0), "head": (-8.0, 6.0, 0.0),
        "thigh.R": (18.0, 0.0, -4.0), "shin.R": (-22.0, 0.0, 0.0),
        "thigh.L": (34.0, 0.0, 6.0), "shin.L": (-24.0, 0.0, 0.0), "foot.L": (-16.0, 0.0, 0.0), "toe.L": (-10.0, 0.0, 0.0),
        "_loc": (-0.04, 0.0, -0.04),
    })
    spread = arm_to(arm_to(spread_body, "R", (0.40, -0.06, 1.62), (0.56, -0.14, 1.86), (0.60, -0.18, 1.95)), "L", (0.36, -0.10, 1.20), (0.50, -0.20, 1.04), (0.54, -0.24, 0.97))
    crane_body = merged(TC_STAND, {
        "hips": (2.0, 0.0, -3.0), "spine": (0.0, 0.0, 2.0), "chest": (-4.0, 0.0, 0.0), "head": (-8.0, 0.0, 0.0),
        "thigh.L": (96.0, 0.0, 6.0), "shin.L": (-104.0, 0.0, 0.0), "foot.L": (34.0, 0.0, 0.0), "toe.L": (24.0, 0.0, 0.0),
        "thigh.R": (8.0, 0.0, -4.0), "shin.R": (-10.0, 0.0, 0.0), "foot.R": (4.0, 0.0, 0.0),
        "_loc": (-0.03, 0.0, 0.02),
    })
    crane_l = arm_to(arm_to(crane_body, "L", (0.21, -0.30, 1.26), (0.20, -0.38, 1.53), (0.19, -0.40, 1.62)), "R", (0.25, 0.03, 1.16), (0.29, -0.08, 0.93), (0.29, -0.16, 0.90))
    crane_r = arm_to(arm_to(mirror_body(crane_body), "R", (0.21, -0.30, 1.26), (0.20, -0.38, 1.53), (0.19, -0.40, 1.62)), "L", (0.25, 0.03, 1.16), (0.29, -0.08, 0.93), (0.29, -0.16, 0.90))
    return {"ready": ready, "commence": commence, "cloud_l": cloud_l, "cross_lr": cross_lr, "cloud_r": cloud_r, "cross_rl": cross_rl, "spread": spread, "crane_l": crane_l, "crane_r": crane_r}


def calm(body: Pose, sway: float = 0.0, fins: Optional[Tuple[VaneAim, VaneAim]] = None) -> Pose:
    """A t'ai chi body pose with the calm vanes and the tail swung `sway` metres."""
    return compose(body, fins or FIN_CALM, tail_sway(TAIL_CALM, sway))


# --------------------------------------------------------------------------------------
# The eye, on demand
# --------------------------------------------------------------------------------------


def set_eye_glow(level: float, frame: Optional[int] = None) -> None:
    """Scale the great eye's glow (1 is its normal level, 3 a hard flare, 0 dark) and key
    it at `frame` if given. Above 1 a soft violet halo swells round the lens too."""
    material = S.materials["eye"]
    tree = material.node_tree
    node = next((n for n in tree.nodes if n.type == "EMISSION"), None)
    socket = node.inputs["Strength"] if node is not None else tree.nodes["Principled BSDF"].inputs["Emission Strength"]
    if "gw_base_strength" not in material:
        material["gw_base_strength"] = float(socket.default_value)
    socket.default_value = material["gw_base_strength"] * level
    if frame is not None:
        socket.keyframe_insert("default_value", frame=frame)
    flare = bpy.data.objects.get("eye_flare")
    if flare is None and level > 1.0:
        flare = add_eye_flare()
    if flare is not None:
        amount = max(0.0, min(1.0, (level - 1.0) / 2.0))
        alpha = flare.data.materials[0].node_tree.nodes["gw_flare_alpha"].inputs[0]
        alpha.default_value = 0.55 * amount
        if frame is not None:
            alpha.keyframe_insert("default_value", frame=frame)


def add_eye_flare() -> bpy.types.Object:
    """A soft halo round the eye on its own material (VS_eye_flare), for cinematics only;
    the game's model never has it."""
    material = bpy.data.materials.new(f"{S.prefix}_eye_flare")
    material.use_nodes = True
    tree = material.node_tree
    tree.nodes.clear()
    out = tree.nodes.new("ShaderNodeOutputMaterial")
    emission = tree.nodes.new("ShaderNodeEmission")
    emission.inputs["Color"].default_value = common.rgba(PALETTE["eye"]["emission"])
    emission.inputs["Strength"].default_value = 3.0
    mix = tree.nodes.new("ShaderNodeMixShader")
    mix.name = "gw_flare_alpha"
    mix.inputs[0].default_value = 0.0
    tree.links.new(tree.nodes.new("ShaderNodeBsdfTransparent").outputs[0], mix.inputs[1])
    tree.links.new(emission.outputs[0], mix.inputs[2])
    tree.links.new(mix.outputs[0], out.inputs["Surface"])
    material.surface_render_method = "BLENDED"
    S.materials["eye_flare"] = material
    centre = EYE["centre"] + EYE["normal"] * 0.012
    rest = S.rig.data.pose_position
    S.rig.data.pose_position = "REST"
    bpy.context.view_layer.update()
    obj = sculpt_sphere("eye_flare", centre, (0.075, 0.04, 0.055), "eye_flare", "head", cuts=3, subsurf=0)
    S.rig.data.pose_position = rest
    S.parts.remove(obj)
    obj["gw_group"] = "head"
    return obj


# --------------------------------------------------------------------------------------
# Posing from a pilot (the opening's mirrored t'ai chi)
# --------------------------------------------------------------------------------------
# The pilot rigs (cinematic/pilots/gw_pilots.py) share the body bone names. Each mapped
# bone takes the pilot bone's orientation: its length axis, and the axis that pointed the
# same way as the Seer's at rest for its roll, so the two rest poses (the pilots' A-pose,
# the Seer's arms down) need not match. The digitigrade lower leg follows the pilot's
# knee-to-ball line (the hock folds back); the toe follows the pilot's toe. Claws, talon,
# vanes and tail are the Seer's own: calm vanes and the long tail, which follow through
# when the motion runs through the springs (`bake_pilot_action`).
PILOT_BONE_MAP: Dict[str, str] = {
    name: name
    for name in ("hips", "spine", "chest", "neck", "head", *[f"{b}.{s}" for s in "LR" for b in ("shoulder", "upper_arm", "forearm", "hand", "thigh")])
}
PILOT_LEG_MAP: Dict[str, Tuple[str, str, str]] = {side: (f"shin.{side}", f"foot.{side}", f"toe.{side}") for side in "LR"}
_PILOT_ORDER = ("hips", "spine", "chest", "neck", "head", "shoulder.L", "upper_arm.L", "forearm.L", "hand.L", "shoulder.R", "upper_arm.R", "forearm.R", "hand.R", "thigh.L", "thigh.R")
_FLIP = Matrix(((-1.0, 0.0, 0.0), (0.0, 1.0, 0.0), (0.0, 0.0, 1.0)))


def _pilot_reader(pilot_rig: bpy.types.Object, mirror: bool) -> Tuple[Callable[[str, bool], Matrix], Callable[[str, bool, bool], Vector]]:
    """Frames and points of the pilot's bones in its own armature space, mirrored left for
    right (and reflected across its middle) when `mirror`."""

    def source(name: str) -> str:
        if mirror and name.endswith((".L", ".R")):
            return name[:-1] + ("R" if name.endswith("L") else "L")
        return name

    def frame(name: str, posed: bool) -> Matrix:
        bone = source(name)
        m = (pilot_rig.pose.bones[bone].matrix if posed else pilot_rig.data.bones[bone].matrix_local).to_3x3().normalized()
        return _FLIP @ m @ _FLIP if mirror else m

    def point(name: str, posed: bool, tail: bool) -> Vector:
        bone = source(name)
        if posed:
            pb = pilot_rig.pose.bones[bone]
            p = (pb.tail if tail else pb.head).copy()
        else:
            b = pilot_rig.data.bones[bone]
            p = (b.tail_local if tail else b.head_local).copy()
        return _FLIP @ p if mirror else p

    return frame, point


def pose_from_pilot(pilot_rig: bpy.types.Object, *, mirror: bool = False, fins: Optional[Tuple[VaneAim, VaneAim]] = None, tail_points: Optional[Sequence[Vec3]] = None, claw_curl: float = 14.0, compat: Optional[Pose] = None) -> Pose:
    """The Seer's pose for the pilot's current pose (evaluate the pilot's frame first).

    mirror: swap left for right and reflect, as a reflection facing the pilot would move.
    fins / tail_points: the vane state and tail curve laid on top (default the calm fan and
    the long hanging tail). Returns a pose dict for apply_pose / bake_pilot_action.
    """
    bpy.context.view_layer.update()
    frame, point = _pilot_reader(pilot_rig, mirror)
    pose: Pose = {}
    previous = compat or {}
    hips_rest = point("hips", False, False)
    scale = Vector(BONES["hips"].head).z / max(1e-6, hips_rest.z)
    loc = (point("hips", True, False) - hips_rest) * scale
    pose["_loc"] = (loc.x, loc.y, loc.z)
    for mine in _PILOT_ORDER:
        theirs = PILOT_BONE_MAP[mine]
        rest_mine = REST[mine].to_3x3().normalized()
        pairing = frame(theirs, False).inverted() @ rest_mine.col[2]
        posed = frame(theirs, True)
        y = posed.col[1].normalized()
        z = posed @ pairing
        z = (z - y * z.dot(y)).normalized()
        x = y.cross(z).normalized()
        target = Matrix((x, y, z)).transposed()
        start = (fk(pose, S.rig.data.bones[mine].parent.name) @ rest_offset(mine)).to_3x3().normalized()
        basis = start.inverted() @ target
        hint = previous.get(mine)
        euler = basis.to_euler("YZX", Euler(tuple(math.radians(v) for v in hint), "YZX")) if hint else basis.to_euler("YZX")
        pose[mine] = tuple(math.degrees(v) for v in euler)
    for side in "LR":
        shin, foot, toe = PILOT_LEG_MAP[side]
        thigh = fk(pose, f"thigh.{side}")
        knee = thigh @ Vector((0.0, S.rig.data.bones[f"thigh.{side}"].length, 0.0))
        direction = (point(f"foot.{side}", True, True) - point(f"shin.{side}", True, False)).normalized()
        l1, l2 = S.rig.data.bones[shin].length, S.rig.data.bones[foot].length
        reach = (Vector(BONES[foot].tail) - Vector(BONES[shin].head)).length
        ball = knee + direction * reach
        span = max(abs(l1 - l2) + 1e-3, min(l1 + l2 - 1e-3, (ball - knee).length))
        u = (ball - knee).normalized()
        back = -thigh.to_3x3().col[2]
        pole = (back - u * back.dot(u)).normalized()
        cos_a = max(-1.0, min(1.0, (l1 * l1 + span * span - l2 * l2) / (2.0 * l1 * span)))
        hock = knee + (u * cos_a + pole * math.sqrt(max(0.0, 1.0 - cos_a * cos_a))) * l1
        pose = follow(pose, [shin, foot], [knee, hock, knee + u * span], compat)
        toe_dir = (point(toe, True, True) - point(toe, True, False)).normalized()
        ball_now = fk(pose, foot) @ Vector((0.0, l2, 0.0))
        pose = follow(pose, [toe], [ball_now, ball_now + toe_dir * S.rig.data.bones[toe].length], compat)
    pose.update(claws("L", claw_curl, 6.0))
    pose.update(claws("R", 70.0))
    pose = vanes(pose, *(fins or FIN_CALM), compat=compat)
    return tail(pose, tail_points or TAIL_CALM, compat=compat)


def bake_pilot_action(pilot_rig: bpy.types.Object, frame_start: int, frame_end: int, *, name: str = "VS_pilot_mirror", mirror: bool = True, breath: float = 0.35, fins: Optional[Tuple[VaneAim, VaneAim]] = None, tail_points: Optional[Sequence[Vec3]] = None, snap: float = 0.8) -> bpy.types.Action:
    """Follow the pilot over a frame range and bake the Seer's action on the same frames.

    Each frame's pose comes from pose_from_pilot, a slow breath is laid on top, and the
    whole run goes through the rig's damped springs (softer at snap < 1), so the vanes, tail
    and free hand follow through and settle behind the pilot's movement.
    """
    scene = bpy.context.scene
    targets: List[Pose] = []
    previous: Optional[Pose] = None
    for f in range(frame_start, frame_end + 1):
        scene.frame_set(f)
        pose = pose_from_pilot(pilot_rig, mirror=mirror, fins=fins, tail_points=tail_points, compat=previous or IDLE or None)
        previous = pose
        targets.append(add_pose(pose, hover_motion((f - frame_start) / 96.0, breath)))
    poses = common.simulate_springs(targets, False, snap)
    S.rig.animation_data_create()
    action = bpy.data.actions.new(name)
    action.use_fake_user = True
    S.rig.animation_data.action = action
    for f, pose in zip(range(frame_start, frame_end + 1), poses):
        common.apply_pose(pose)
        for pose_bone in S.rig.pose.bones:
            pose_bone.keyframe_insert("rotation_euler", frame=f)
        S.rig.pose.bones["root"].keyframe_insert("location", frame=f)
    return action


def build_clips() -> None:
    poses = build_key_poses()
    idle = poses["idle"]
    half = FIN_HALF

    def loop(frames: int, keys: Sequence[Pose], ease: str = "spline") -> Tuple[Key, ...]:
        step = frames / len(keys)
        return tuple(Key(1 + round(step * i), pose, ease) for i, pose in enumerate(keys)) + (Key(frames + 1, keys[0], ease),)

    # Movement.
    glide = poses["glide"]
    glide_b = compose(add_pose(GLIDE_BODY, {"hips": (-3.0, 0.0, 2.0), "chest": (2.0, 0.0, 0.0), "_loc": (0.0, 0.0, 0.025)}), mix_aims(FIN_TRAIL, FIN_REST_IDLE, 0.22), TAIL_STREAM_B)
    boost = poses["boost"]
    boost_a = add_pose(boost, {"hips": (2.0, 0.0, 1.5), "shin.L": (5.0, 0.0, 0.0), "_loc": (0.0, 0.0, 0.018), "fin_upper_3.L": (3.0, 0.0, 0.0), "fin_upper_3.R": (-2.0, 0.0, 0.0), "tail_6": (0.0, 0.0, 4.0)})
    boost_b = add_pose(boost, {"hips": (-1.5, 0.0, -1.0), "shin.R": (4.0, 0.0, 0.0), "_loc": (0.0, 0.0, -0.014), "fin_upper_3.L": (-2.0, 0.0, 0.0), "fin_upper_3.R": (3.0, 0.0, 0.0), "tail_6": (0.0, 0.0, -4.0)})
    fwd_a = poses["move_forward"]
    fwd_b = compose(add_pose(MOVE_FORWARD_BODY, {"hips": (4.0, 0.0, 0.0), "_loc": (0.0, -0.03, 0.0)}), FIN_TIGHT, TAIL_STREAM_B)
    back_a = poses["move_back"]
    back_b = compose(add_pose(MOVE_BACK_BODY, {"_loc": (0.0, 0.03, 0.02), "chest": (-3.0, 0.0, 0.0)}), FIN_FLARE, TAIL_COIL)
    up_a = compose(MOVE_UP_BODY, FIN_UPSTROKE, TAIL_HANG)
    up_b = poses["move_up"]
    down_a = poses["move_down"]
    down_b = compose(add_pose(MOVE_DOWN_BODY, {"_loc": (0.0, 0.0, -0.015)}), FIN_RAISED, TAIL_HIGH)

    # Turn into the flight path with a leading knee. Leave the long tail
    # behind the hip, with the talon pointed out of the leg silhouette.
    fwd_a = add_pose(fwd_a, {
        "hips": (-11, 5, 0), "head": (9, -5, 0),
        "upper_arm.R": (24, 0, -5), "forearm.R": (17, 0, 0),
        "thigh.L": (22, 0, 7), "shin.L": (-27, 0, 0),
    })
    fwd_b = add_pose(fwd_b, {
        "hips": (-5, 4, 0), "upper_arm.R": (28, 0, 0), "forearm.R": (11, 0, 0),
        "thigh.L": (10, 0, 5), "shin.L": (-16, 0, 0),
    })
    up_a = add_pose(up_a, {"thigh.L": (27, 0, 6), "shin.L": (-33, 0, 0), "upper_arm.L": (18, 0, 3)})
    up_b = add_pose(up_b, {"hips": (-6, 0, 0), "_loc": (0, 0, .05), "thigh.L": (12, 0, 7)})
    down_a = add_pose(down_a, {"thigh.R": (-33, 0, -6), "shin.R": (23, 0, 0), "upper_arm.L": (21, 0, 0)})
    down_b = add_pose(down_b, {"thigh.R": (-15, 0, -4), "spine": (5, 0, 0), "head": (-6, 0, 0)})

    # Talon Lunge.
    coil = poses["lunge_coil"]
    coil_tense = shudder(compose(add_pose(COIL_BODY, {"hips": (3.0, 0.0, 0.0), "upper_arm.R": (-4.0, 0.0, 0.0), "_loc": (0.0, 0.02, -0.01)}), mix_aims(FIN_TIGHT, FIN_REST_IDLE, 0.3), TAIL_COIL), 1.5, 3)
    thrust = poses["lunge_thrust"]
    thrust_far = compose(add_pose(THRUST_BODY, {"hips": (2.0, 0.0, 0.0), "upper_arm.R": (2.0, 0.0, 0.0), "_loc": (0.0, -0.04, 0.0)}), FIN_TIGHT, TAIL_STREAM_B)
    recoil = compose(add_pose(THRUST_BODY, {"hips": (-8.0, 0.0, 0.0), "upper_arm.R": (-14.0, 0.0, 0.0), "forearm.R": (12.0, 0.0, 0.0), "thigh.L": (30.0, 0.0, 0.0), "shin.L": (-30.0, 0.0, 0.0), "_loc": (0.0, 0.06, 0.0)}), FIN_TRAIL, TAIL_STREAM)
    lunge_settle = compose(add_pose(HUNCH_BODY, {"hips": (8.0, 0.0, 0.0), "upper_arm.R": (14.0, 0.0, 0.0), "forearm.R": (-10.0, 0.0, 0.0), "_loc": (0.0, -0.05, 0.0)}), half, TAIL_IDLE_B)

    # Execution.
    dip = compose(add_pose(HUNCH_BODY, {"hips": (8.0, 0.0, 0.0), "thigh.L": (14.0, 0.0, 0.0), "shin.L": (-16.0, 0.0, 0.0), "thigh.R": (20.0, 0.0, 0.0), "shin.R": (-24.0, 0.0, 0.0), "upper_arm.R": (-14.0, 0.0, 0.0), "_loc": (0.0, 0.0, -0.06)}), FIN_TIGHT, TAIL_COIL)
    rise = compose(EXEC_RISE_BODY, FIN_FLARE, TAIL_HANG)
    apex = poses["exec_apex"]
    apex_tense = shudder(compose(add_pose(EXEC_APEX_BODY, {"chest": (-3.0, 0.0, 0.0), "upper_arm.R": (3.0, 0.0, 0.0), "_loc": (0.0, 0.0, 0.015)}), FIN_FLARE, TAIL_HANG), 1.2, 5)
    strike = poses["exec_strike"]
    press = compose(add_pose(EXEC_STRIKE_BODY, {"hips": (4.0, 0.0, 0.0), "_loc": (0.0, 0.0, -0.04)}), FIN_RAISED, TAIL_HIGH)
    drive = poses["exec_drive"]
    drive_b = compose(add_pose(EXEC_DRIVE_BODY, {"hips": (-2.0, 0.0, 0.0), "_loc": (0.0, 0.0, -0.05)}), mix_aims(FIN_RAISED, FIN_FLARE, 0.4), TAIL_HIGH)
    release = compose(add_pose(HUNCH_BODY, {"hips": (-10.0, 0.0, 0.0), "upper_arm.R": (40.0, 0.0, 0.0), "forearm.R": (-30.0, 0.0, 0.0), "_loc": (0.0, 0.04, 0.06)}), FIN_FLARE, TAIL_IDLE)
    exec_settle = compose(add_pose(HUNCH_BODY, {"hips": (-4.0, 0.0, 0.0), "_loc": (0.0, 0.02, 0.02)}), half, TAIL_IDLE_B)

    # Void Step.
    crouch = poses["void_crouch"]
    crouch_tense = shudder(compose(add_pose(CROUCH_BODY, {"hips": (3.0, 0.0, 0.0), "_loc": (0.0, 0.0, -0.015)}), FIN_TIGHT, TAIL_COIL), 1.6, 9)
    smear = poses["void_smear"]
    smear_far = compose(add_pose(SMEAR_BODY, {"hips": (4.0, 0.0, 0.0), "_loc": (0.0, -0.08, 0.0)}), FIN_TIGHT, TAIL_STREAM_B)
    arrive = compose(ARRIVE_BODY, mix_aims(FIN_TIGHT, FIN_HALF, 0.6), TAIL_IDLE)
    arrive_slide = compose(add_pose(ARRIVE_BODY, {"hips": (-4.0, 0.0, -3.0), "_loc": (0.0, 0.05, 0.0)}), FIN_FLARE, TAIL_IDLE_B)
    arrive_hold = compose(add_pose(COIL_BODY, {"hips": (-6.0, 0.0, 0.0), "_loc": (0.0, -0.03, 0.04)}), mix_aims(FIN_REST_IDLE, FIN_HALF, 0.5), TAIL_IDLE)

    # Fin Veil.
    veil = poses["veil"]
    # The upper pair closes first; the lower pair follows two frames behind.
    # The lower vanes swing down first, then forward round the hips, under the elbows.
    lower_down: VaneAim = ((0.56, 0.30, -0.77), (0.50, 0.18, -0.85), (0.44, 0.02, -0.90))
    lower_low: VaneAim = ((0.54, 0.10, -0.84), (0.36, -0.80, -0.48), (0.10, -0.84, -0.53))
    veil_upper = compose(VEIL_BODY, (FIN_VEIL[0], lower_down), TAIL_COIL, feather={"upper": FIN_VEIL_FEATHER["upper"]})
    veil_low = compose(VEIL_BODY, (FIN_VEIL[0], lower_low), TAIL_COIL, feather=FIN_VEIL_FEATHER)
    # The arms snap into the guard a beat ahead of the vanes, so the vanes close round them.
    veil_mid = compose(VEIL_BODY, mix_aims(FIN_REST_IDLE, FIN_FLARE, 0.7), TAIL_IDLE)
    veil_hold = shudder(veil, 1.2, 7)
    veil_open = compose(add_pose(VEIL_BODY, {"hips": (6.0, 0.0, 0.0), "upper_arm.L": (14.0, 0.0, 20.0), "forearm.L": (-30.0, 0.0, 0.0), "_loc": (0.0, 0.0, 0.01)}), mix_aims(FIN_HALF, FIN_REST_IDLE, 0.3), TAIL_IDLE_B)

    # Tail Lash: composed unspun, then turned about the hips.
    wind = poses["lash_wind"]
    lash = compose(LASH_BODY, FIN_FLARE, TAIL_LASH_LAG, tail_frame="hips")
    lash_crack = compose(LASH_BODY, FIN_FLARE, TAIL_LASH_CRACK, tail_frame="hips")
    stagger = compose(STAGGER_BODY, half, TAIL_IDLE)

    # Helpless: tumbling end over end, everything flung loose.
    tumble_a = compose(TUMBLE_SPLAY, FIN_LIMP, TAIL_FLAIL_A)
    tumble_b = compose(TUMBLE_FLAIL, mix_aims(FIN_LIMP, FIN_FLUNG, 0.5), TAIL_FLAIL_B)
    tumble = [spun(tumble_a if i % 2 == 0 else tumble_b, 0, 90.0 * i, {"hips": (0.0, 0.0, 10.0 * math.sin(i * 1.7))}) for i in range(5)]

    # Dunked and recover.
    gut_hit = poses["gut_hit"]
    gut_peak = compose(GUT_HIT_PEAK, FIN_FLUNG, TAIL_FLAIL_B)
    flail_a = compose(GUT_FLAIL_A, mix_aims(FIN_FLUNG, FIN_FLARE, 0.5), TAIL_FLAIL_A)
    flail_b = compose(GUT_FLAIL_B, FIN_FLUNG, TAIL_FLAIL_B)
    crumpled = poses["crumpled"]
    unfurl = compose(UNFURL, FIN_FLARE, TAIL_HANG)
    climb = poses["climb"]
    climb_settle = compose(add_pose(CLIMB, {"spine": (4.0, 0.0, 0.0), "hips": (10.0, 0.0, 0.0), "_loc": (0.0, 0.0, -0.02)}), half, TAIL_IDLE)

    tc = taichi_poses()
    tc_ready = calm(tc["ready"])
    taichi_keys = (
        Key(1, tc_ready),
        Key(22, calm(tc["commence"], 0.0, mix_aims(FIN_CALM, FIN_REST_IDLE, 0.3))),
        Key(36, calm(add_pose(tc["commence"], {"_loc": (0.0, 0.0, -0.03), "upper_arm.L": (-10.0, 0.0, 0.0), "upper_arm.R": (-10.0, 0.0, 0.0)}))),
        Key(58, calm(tc["cloud_l"], -0.16)),
        Key(69, calm(tc["cross_lr"], 0.0)),
        Key(80, calm(tc["cloud_r"], 0.16)),
        Key(91, calm(tc["cross_rl"], 0.04, mix_aims(FIN_CALM, FIN_FLARE, 0.2))),
        Key(102, calm(tc["spread"], 0.06, mix_aims(FIN_CALM, FIN_FLARE, 0.45))),
        Key(126, calm(tc["crane_l"], -0.1)),
        Key(142, calm(add_pose(tc["crane_l"], {"_loc": (0.0, 0.0, 0.02), "thigh.L": (4.0, 0.0, 0.0)}), -0.06)),
        Key(164, calm(tc["crane_r"], 0.1)),
        Key(180, calm(add_pose(tc["crane_r"], {"_loc": (0.0, 0.0, 0.02), "thigh.R": (4.0, 0.0, 0.0)}), 0.06)),
        Key(200, tc_ready),
    )
    KEY_POSES.update({f"taichi_{name}": calm(pose) for name, pose in tc.items()})
    KEY_POSES.update({
        "coil_tense": coil_tense, "thrust_far": thrust_far, "exec_press": press, "void_arrive_slide": arrive_slide,
        "veil_hold": veil_hold, "lash_spin": spun(lash, 1, 180.0), "lash_crack": spun(lash_crack, 1, 360.0), "tumble_b": tumble[1],
    })

    S.clips = (
        Clip("idle", 48, (Key(1, idle), Key(25, poses["idle_b"]), Key(49, idle)), loop=True, notes="crouched low and coiled, the talon cocked forward and down, vanes fanned behind, tail in an S with the barb cocked"),
        Clip("glide", 48, (Key(1, glide), Key(25, glide_b), Key(49, glide)), loop=True, hover=0.4, camera_elevation=16.0, notes="fin glide: low and level, vanes trailing flat and sharp, the tail streaming in a slow wave"),
        Clip("boost", 24, loop(24, (boost, boost_a, boost, boost_b)), loop=True, hover=0.0, notes="a flat dart, vanes folded tight, the talon trailing like a rudder, buffeting at speed"),
        Clip("move_forward", 24, (Key(1, fwd_a), Key(10, fwd_b, "out"), Key(16, fwd_b), Key(25, fwd_a)), loop=True, hover=0.0, snap=1.3, notes="toward the opponent: low and level, the vanes stroking back"),
        Clip("move_back", 24, (Key(1, back_a), Key(10, back_b, "out"), Key(16, back_b), Key(25, back_a)), loop=True, hover=0.0, snap=1.3, notes="pulling away: leaning back, the eye level on the enemy, talon up, vanes beating forward"),
        Clip("move_up", 24, (Key(1, up_a), Key(10, up_b, "out"), Key(16, up_b), Key(25, up_a)), loop=True, hover=0.0, snap=1.3, notes="climbing: stretched, legs and tail hanging, the vanes beating down"),
        Clip("move_down", 24, (Key(1, down_a), Key(10, down_b, "out"), Key(16, down_b), Key(25, down_a)), loop=True, hover=0.0, snap=1.3, notes="dropping: knees tucked, vanes held high, the tail raised"),
        Clip(
            "launch",
            32,
            (
                Key(1, idle), Key(3, idle), Key(6, coil, "out"), Key(8, coil_tense),
                # Keyed a little early so that, with the springs' lag, the arm lies straight
                # at the impact cue (frame 10).
                Key(9.6, thrust, "in"), Key(11, thrust_far, "out"), Key(13, thrust),
                Key(17, recoil), Key(24, lunge_settle), Key(32, idle),
            ),
            hover=0.3,
            snap=2.0,
            notes="Talon Lunge: coils low with the talon drawn back level, then uncoils into one straight line, body following the blade",
        ),
        Clip(
            "dunk",
            48,
            (
                Key(1, idle), Key(4, dip, "out"), Key(9, rise), Key(14, apex, "out"), Key(15.5, apex_tense),
                Key(19.5, strike, "in"), Key(22, press, "out"), Key(28, drive), Key(32, drive_b),
                Key(37, release, "out"), Key(42, exec_settle), Key(48, idle),
            ),
            hover=0.2,
            snap=1.6,
            notes="Execution: dips, rises over the target with vanes flared and the talon raised point up, then arcs forward, pins the target and drives it down",
        ),
        Clip(
            "void_step",
            40,
            (
                Key(1, idle), Key(5, crouch, "out"), Key(8, crouch_tense), Key(10, crouch),
                Key(11.5, smear, "out"), Key(15, smear_far), Key(16, arrive, "out"),
                Key(20, arrive_slide), Key(27, arrive_hold), Key(34, lunge_settle), Key(40, idle),
            ),
            hover=0.2,
            snap=2.2,
            notes="Void Step: startup 1-10 sinks into a crouch as the eye flares; active 10-16 stretches into the smear (the vanish); recovery 16-40 is the reappearance, landed low behind with the talon drawn and the vanes snapping open",
        ),
        Clip(
            "parry",
            26,
            (Key(1, idle), Key(2, veil_mid, "linear"), Key(4, veil_upper, "out"), Key(6, veil_low), Key(8, veil, "out"), Key(10, veil_hold), Key(13, veil), Key(19, veil_open), Key(26, veil_open)),
            hover=0.3,
            snap=1.8,
            notes="Fin Veil: the vanes snap shut round the body like a cloak, the upper pair first, the lower pair a beat behind, under a raised guard with the talon upright before the eye",
        ),
        Clip(
            "break",
            22,
            (
                Key(1, idle), Key(3, spun(wind, 1, 0.0), "out"),
                Key(6, spun(lash, 1, 90.0), "in"), Key(9, spun(lash, 1, 220.0), "linear"), Key(12, spun(lash, 1, 330.0), "linear"),
                Key(14, spun(lash_crack, 1, 360.0), "out"), Key(18, spun(stagger, 1, 360.0)), Key(22, spun(stagger, 1, 360.0)),
            ),
            hover=0.2,
            snap=1.5,
            notes="Tail Lash: winds, then the barbed tail whips a full circle as it spins with the vanes flared, cracking through at the end",
        ),
        Clip("helpless", 48, tuple(Key(1 + 12 * i, pose, "linear") for i, pose in enumerate(tumble)), loop=True, hover=0.0, notes="launched: tumbling end over end, vanes and tail flung loose"),
        Clip(
            "dunked",
            17,
            (Key(1, idle), Key(2, gut_hit, "out"), Key(4, gut_peak), Key(7, flail_a), Key(10, flail_b), Key(13, flail_a), Key(17, crumpled)),
            hover=0.0,
            snap=1.4,
            camera_azimuth=-30.0,
            camera_elevation=22.0,
            notes="gut-punched down the Well: folded round the blow, head, claws, legs and vanes thrown at the dunker, flailing, then tucked",
        ),
        Clip(
            "recover",
            18,
            (Key(1, crumpled), Key(4, unfurl, "out"), Key(8, climb), Key(13, climb_settle), Key(18, idle)),
            hover=0.4,
            camera_azimuth=-30.0,
            camera_elevation=22.0,
            notes="the vanes crack open, the eye relights, it climbs back out and sinks into the crouch",
        ),
        Clip(
            "fin_cycle",
            72,
            (
                Key(1, idle),
                Key(12, compose(HUNCH_BODY, FIN_TIGHT, TAIL_STREAM)),
                Key(22, compose(HUNCH_BODY, FIN_TIGHT, TAIL_STREAM)),
                Key(34, compose(HUNCH_BODY, FIN_FLARE, TAIL_HIGH)),
                Key(44, compose(HUNCH_BODY, FIN_FLARE, TAIL_HIGH)),
                Key(56, compose(HUNCH_BODY, FIN_TRAIL, TAIL_COIL)),
                Key(64, compose(HUNCH_BODY, FIN_TRAIL, TAIL_COIL)),
                Key(72, idle),
            ),
            camera_azimuth=150.0,
            hover=0.6,
            notes="review only: vanes fanned -> tight -> flared -> trailing -> fanned and the tail through its curves, seen from behind",
        ),
        Clip("taichi", 200, taichi_keys, hover=0.5, snap=0.7, camera_azimuth=-35.0, camera_elevation=6.0, notes="review (the opening's mirrored t'ai chi): commence, cloud hands left and right, white crane spreads its wings, golden rooster on each leg; calm vanes and a swaying tail following through"),
    )


def bake_all_clips() -> Dict[str, bpy.types.Action]:
    """Build the clips (if not yet) and bake each as the action VS_<name>; returns them."""
    if not S.clips:
        build_clips()
    actions = {}
    for clip in S.clips:
        actions[clip.name] = bpy.data.actions.get(f"{S.prefix}_{clip.name}") or common.bake_clip(clip)
    S.rig.animation_data.action = None
    common.apply_pose({})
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
    """Pose the rig at a clip's frame (no action needed)."""
    common.apply_pose(clip_pose(name, frame))


# Real-time effect cues per clip, in clip frames (24 fps, first frame 1), using the cue
# types the game already draws (see vanguard_model_v2.py). The game maps each gameplay
# phase onto these clips' frame ranges (src/view/fighter3d/clipMapping.ts, at integration).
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
        {"type": "charge", "start": 4, "end": 18},
        {"type": "lift", "start": 8, "end": 17},
        {"type": "thrust", "start": 18, "end": 23},
        {"type": "impact", "frame": 20},
        {"type": "exposed", "start": 26, "end": 46},
    ],
    "void_step": [
        {"type": "charge", "start": 1, "end": 10},
        {"type": "boost", "start": 10, "end": 15},
        {"type": "trail", "start": 10, "end": 16},
        {"type": "unfurl", "frame": 16},
        {"type": "exposed", "start": 22, "end": 38},
    ],
    "parry": [{"type": "shield", "start": 2, "end": 24}, {"type": "flare", "frame": 4}],
    "break": [{"type": "shatter", "frame": 3}, {"type": "trail", "start": 4, "end": 14}, {"type": "exposed", "start": 6, "end": 20}],
    "helpless": [{"type": "tumble", "start": 1, "end": 48}, {"type": "exposed", "start": 1, "end": 48}],
    "dunked": [{"type": "slam", "frame": 2}, {"type": "exposed", "start": 1, "end": 17}],
    "recover": [{"type": "exposed", "start": 1, "end": 3}, {"type": "unfurl", "frame": 4}, {"type": "trail", "start": 5, "end": 14}],
    "fin_cycle": [],
    "taichi": [],
}
# Gameplay segments for clipMapping.ts at integration (24 fps clip frames).
SEGMENTS: Dict[str, Dict[str, object]] = {
    "idle": {"clip": "VS_idle", "frames": 48},
    "boost": {"clip": "VS_boost", "frames": 24},
    "helpless": {"clip": "VS_helpless", "frames": 48},
    "launch": {"clip": "VS_launch", "startup": [3, 8], "active": [8, 12], "recovery": [12, 32]},
    "dunk": {"clip": "VS_dunk", "startup": [2, 18], "active": [18, 22], "recovery": [22, 48]},
    "special": {"clip": "VS_void_step", "startup": [1, 10], "active": [10, 16], "recovery": [16, 40]},
    "parry": {"clip": "VS_parry", "active": [1, 12], "hold": [12, 26]},
    "break": {"clip": "VS_break", "active": [1, 14]},
    "dunked": {"clip": "VS_dunked", "range": [1, 17]},
    "recover": {"clip": "VS_recover", "range": [1, 18]},
    "move": {"forward": "VS_move_forward", "back": "VS_move_back", "up": "VS_move_up", "down": "VS_move_down", "frames": 24},
}
CHECK_PAIRS: Tuple[Tuple[str, str], ...] = (
    ("fin.L", "fin.R"),
    ("fin.L", "head"),
    ("fin.R", "head"),
    ("fin.L", "arm.L"),
    ("fin.R", "arm.R"),
    ("fin.L", "leg.L"),
    ("fin.R", "leg.R"),
    ("fin.L", "tail"),
    ("fin.R", "tail"),
    ("fin.L", "torso"),
    ("fin.R", "torso"),
    ("fin.R", "talon"),
    ("fin.L", "talon"),
    ("tail", "leg.L"),
    ("tail", "leg.R"),
    ("tail", "torso"),
    ("tail", "arm.L"),
    ("tail", "arm.R"),
    ("tail", "talon"),
    ("talon", "torso"),
    ("talon", "head"),
    ("talon", "leg.L"),
    ("talon", "leg.R"),
    ("talon", "arm.L"),
    ("claw.L", "torso"),
    ("claw.R", "torso"),
    ("claw.L", "head"),
    ("claw.L", "leg.L"),
    ("arm.L", "head"),
    ("arm.R", "head"),
    ("arm.L", "torso"),
    ("arm.R", "torso"),
    ("leg.L", "leg.R"),
)


# --------------------------------------------------------------------------------------
# Clipping check
# --------------------------------------------------------------------------------------

# The vanes, tail and arms are seated in the body, so their first few centimetres always
# sit inside it and turn in their sockets: overlaps there are ignored.
ROOT_ZONE = 0.12
# Frames that must be clean: the reads each clip exists for.
HERO_FRAMES: Dict[str, Tuple[int, ...]] = {
    "idle": (1, 13, 25, 37),
    "glide": (1, 25),
    "boost": (1, 13),
    "launch": (6, 8, 10, 12),
    "dunk": (14, 18, 20, 22, 28),
    "void_step": (5, 10, 13, 16, 20),
    "parry": (4, 8, 12),
    "break": (3, 7, 11),
    "recover": (8, 18),
    "taichi": (22, 58, 80, 102, 126, 164),
}


def chain_roots() -> Dict[str, List[Vector]]:
    world = S.rig.matrix_world
    bones = S.rig.pose.bones
    return {
        "fin.L": [world @ bones["wing_root.L"].head],
        "fin.R": [world @ bones["wing_root.R"].head],
        "tail": [world @ bones["tail_1"].head],
        "arm.L": [world @ bones["shoulder.L"].head, world @ bones["shoulder.L"].tail],
        "arm.R": [world @ bones["shoulder.R"].head, world @ bones["shoulder.R"].tail],
        "leg.L": [world @ bones["thigh.L"].head],
        "leg.R": [world @ bones["thigh.R"].head],
    }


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
    """Report frames where parts interpenetrate above the rest pose. Every frame is
    sampled; hero frames are listed and must be clean."""
    common.apply_pose({})
    baseline = overlaps()
    report: Dict[str, object] = {}
    hero_hits: Dict[str, Dict[str, int]] = {}
    for clip in S.clips:
        if names and clip.name not in names:
            continue
        per_pair: Dict[str, List[Tuple[int, int]]] = {}
        for frame, pose in enumerate(clip_poses(clip), start=1):
            common.apply_pose(pose)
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
        common.apply_pose(pose)
        report[f"pose:{name}"] = {pair: count - baseline[pair] for pair, count in overlaps().items() if count > baseline[pair]}
    common.apply_pose({})
    report["heroFrames"] = {clip: list(frames) for clip, frames in HERO_FRAMES.items()}
    report["heroFrameHits"] = hero_hits
    report["rootZoneMetres"] = ROOT_ZONE
    report["baseline"] = baseline
    S.clipping_path.parent.mkdir(parents=True, exist_ok=True)
    S.clipping_path.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    for name, value in report.items():
        if name not in ("baseline", "heroFrames"):
            brief = {pair: (v["frames"], v["maxTriangles"]) if isinstance(v, dict) and "frames" in v else v for pair, v in value.items()} if isinstance(value, dict) else value
            print(f"CLIPPING {name}: {json.dumps(brief)}")
    return report


# --------------------------------------------------------------------------------------
# Thrust angles, measured as the runtime measures them
# --------------------------------------------------------------------------------------
# fighterRig.ts poses each attack clip with an impact and a thrust cue at its impact
# frame, unrolled, in the model turned 62 degrees about up (glTF y-up, facing +z), and
# takes atan2 of the lance (fx_lance_butt -> fx_lance_tip) in that view plane: 0 is
# straight ahead along the facing, positive raises the tip.

GAME_TURN = math.radians(62.0)


def runtime_angle(tip: Vector, butt: Vector) -> float:
    d = tip - butt
    # Blender (x, y, z) -> glTF (x, z, -y); then rotate about y by the 62 degree facing.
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
        common.apply_pose(clip_poses(clip)[impact - 1])
        bpy.context.view_layer.update()
        out[clip.name] = round(runtime_angle(tip.matrix_world.translation, butt.matrix_world.translation), 1)
    common.apply_pose({})
    return out


# --------------------------------------------------------------------------------------
# Review renders
# --------------------------------------------------------------------------------------

GAME_VIEW = -62.0
HERO_TARGET: Vec3 = (0.0, -0.02, 1.0)
VIEWS: Tuple[Tuple[str, float, float], ...] = (("game", GAME_VIEW, 8.0), ("front", 0.0, 6.0), ("three_quarter", -38.0, 14.0), ("side", -90.0, 4.0), ("back", 150.0, 10.0), ("top", -70.0, 58.0))
# Where each clip's camera looks and how much it frames (orthographic metres).
CLIP_FRAMING: Dict[str, Tuple[Vec3, float]] = {
    "glide": ((0.0, 0.3, 1.0), 3.6),
    "boost": ((0.0, 0.3, 1.0), 3.6),
    "move_forward": ((0.0, 0.25, 1.0), 3.6),
    "launch": ((0.0, -0.35, 1.0), 4.0),
    "dunk": ((0.0, -0.1, 1.05), 3.8),
    "void_step": ((0.0, -0.25, 0.95), 3.8),
    "break": ((0.0, 0.0, 1.0), 3.9),
    "helpless": ((0.0, 0.0, 1.0), 3.9),
    "fin_cycle": ((0.0, 0.1, 1.1), 3.6),
    "taichi": ((0.0, 0.1, 1.15), 3.4),
}
DEFAULT_FRAMING: Tuple[Vec3, float] = ((0.0, -0.05, 1.0), 3.4)
CLIP_MAIN_SIZE = 1080
CLIP_ALT_SIZE = 540


def render_stills(camera: bpy.types.Object) -> None:
    common.apply_pose({})
    for name, azimuth, elevation in (("front", 0.0, 6.0), ("three_quarter", -40.0, 10.0), ("side", -90.0, 4.0), ("back", 180.0, 6.0)):
        place_camera(camera, Shot(name, azimuth, elevation, (0.0, 0.1, 1.05), 2.9, size=(700, 900)))
        render_to(STILLS_DIR / f"rest_{name}.png")
    common.apply_pose(IDLE)
    for name, azimuth, elevation in VIEWS:
        place_camera(camera, Shot(name, azimuth, elevation, HERO_TARGET, 3.0, size=(900, 900)))
        render_to(STILLS_DIR / f"idle_{name}.png")
    common.apply_pose({})
    bpy.context.view_layer.update()
    for name, shot in (
        ("face", Shot("face", -32.0, 4.0, (0.0, -0.04, 1.72), None, 85.0, (800, 800), 1.2)),
        ("face_front", Shot("face_front", 0.0, 2.0, (0.0, -0.04, 1.72), None, 85.0, (800, 800), 1.2)),
        ("face_side", Shot("face_side", -90.0, 2.0, (0.0, 0.03, 1.76), None, 85.0, (800, 800), 1.4)),
        ("talon", Shot("talon", -70.0, 4.0, tuple(talon_points()[0].lerp(talon_points()[1], 0.35)), 1.1, size=(700, 700))),
        ("vanes", Shot("vanes", 140.0, 14.0, (0.0, 0.45, 1.6), 1.6, size=(800, 800))),
        ("barb", Shot("barb", -80.0, 6.0, tuple(Vector(BONES["tail_8"].tail)), 0.6, size=(600, 600))),
    ):
        place_camera(camera, shot)
        render_to(STILLS_DIR / f"detail_{name}.png")
    common.apply_pose(IDLE)
    # The far game camera: about the size it shows in a match.
    place_camera(camera, Shot("far", GAME_VIEW, 8.0, (0.0, 0.0, 1.0), 3.6, size=(180, 180)))
    render_to(STILLS_DIR / "far_game.png")
    common.apply_pose({})


def render_poses(camera: bpy.types.Object, names: Sequence[str] = ()) -> None:
    for name, pose in KEY_POSES.items():
        if names and name not in names:
            continue
        common.apply_pose(pose)
        for label, azimuth, elevation in (("game", GAME_VIEW, 8.0), ("front", -20.0, 8.0)):
            place_camera(camera, Shot(label, azimuth, elevation, (0.0, -0.05, 1.0), 3.6, size=(480, 480)))
            render_to(POSES_DIR / f"{name}_{label}.png")
    common.apply_pose({})


def render_clips(camera: bpy.types.Object, names: Sequence[str]) -> None:
    """Every frame of each clip at showcase quality: the clip's own camera at 1080 square,
    and a second view, swung round toward the front, at 540."""
    scene = bpy.context.scene
    for clip in S.clips:
        if names and clip.name not in names:
            continue
        S.rig.animation_data.action = bpy.data.actions[f"{S.prefix}_{clip.name}"]
        scene.frame_start, scene.frame_end = 1, clip.frames
        target, scale = CLIP_FRAMING.get(clip.name, DEFAULT_FRAMING)
        alt_azimuth = -10.0 if clip.camera_azimuth < 90.0 else GAME_VIEW
        for label, azimuth, elevation, size in (("main", clip.camera_azimuth, clip.camera_elevation, CLIP_MAIN_SIZE), ("alt", alt_azimuth, 10.0, CLIP_ALT_SIZE)):
            place_camera(camera, Shot(clip.name, azimuth, elevation, target, scale, size=(size, size)))
            out_dir = CLIPS_DIR / clip.name / label
            out_dir.mkdir(parents=True, exist_ok=True)
            for old in out_dir.glob("*.png"):
                old.unlink()
            scene.render.filepath = str(out_dir / "####")
            bpy.ops.render.render(animation=True)
    S.rig.animation_data.action = None
    common.apply_pose({})


# --------------------------------------------------------------------------------------
# Lineup with the other fighters: size, silhouette and thrust angles
# --------------------------------------------------------------------------------------

# In a match the camera usually sits about 70 units out with a 52 degree field of view
# (render.ts, riggedFighter.ts), which puts about 60 px on a metre of model at 1080p.
GAME_PX_PER_METRE = 60
LINEUP_SPACING = 2.5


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
    if node.inputs["Alpha"].default_value < 0.99:
        spec["alpha"] = node.inputs["Alpha"].default_value
    return common.build_toon_material(f"lineup_{material.name}", spec)


def set_action(armature: bpy.types.Object, action: Optional[bpy.types.Action], frame: int) -> None:
    armature.animation_data_create()
    armature.animation_data.action = action
    if hasattr(armature.animation_data, "action_slot") and action is not None and len(action.slots):
        armature.animation_data.action_slot = action.slots[0]
    bpy.context.scene.frame_set(frame)


def render_lineup(camera: bpy.types.Object) -> Dict[str, object]:
    """Import the other fighters' GLBs (read-only), pose each at the first frame of its
    idle beside the Seer's, and render them in a row from the game camera at match size
    and enlarged; record extents and every fighter's thrust angles."""
    report: Dict[str, object] = {"sizes": {}, "thrustAnglesDegrees": {}}
    az = math.radians(GAME_VIEW)
    right = Vector((math.cos(az), math.sin(az), 0.0))
    order = [name for name, _, _ in OTHER_FIGHTERS] + ["Void Seer"]
    offsets = {name: right * (LINEUP_SPACING * (i - (len(order) - 1) / 2)) for i, name in enumerate(order)}
    report["thrustAnglesDegrees"]["Void Seer"] = thrust_angles()
    common.apply_pose(IDLE)
    S.rig.location = offsets["Void Seer"]
    report["sizes"]["Void Seer"] = extent(evaluated_points(S.parts), offsets["Void Seer"])
    imported_all: List[bpy.types.Object] = []
    placed: Dict[str, bpy.types.Object] = {"Void Seer": S.rig}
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
        armature.location = offsets[name]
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
        report["sizes"][name] = extent(evaluated_points(meshes), offsets[name])
    span = LINEUP_SPACING * len(order)
    height = 3.0
    armatures = {name: obj for name, obj in placed.items()}
    for label, azimuth, elevation, scale in (("game", GAME_VIEW, 8.0, 1), ("game_x4", GAME_VIEW, 8.0, 4), ("front", 0.0, 6.0, 4)):
        # The row runs across the camera's view, whichever way it looks.
        view_right = Vector((math.cos(math.radians(azimuth)), math.sin(math.radians(azimuth)), 0.0))
        for i, name in enumerate(order):
            armatures[name].location = view_right * (LINEUP_SPACING * (i - (len(order) - 1) / 2))
        px = GAME_PX_PER_METRE * scale
        place_camera(camera, Shot(label, azimuth, elevation, (0.0, 0.0, 1.0), span, size=(round(span * px), round(height * px))))
        render_to(STILLS_DIR / f"lineup_{label}.png")
    report["order"] = order
    report["pxPerMetreAtGameSize"] = GAME_PX_PER_METRE
    for obj in imported_all:
        bpy.data.objects.remove(obj, do_unlink=True)
    for action in [a for a in bpy.data.actions if not a.name.startswith(f"{S.prefix}_")]:
        bpy.data.actions.remove(action)
    S.rig.location = (0.0, 0.0, 0.0)
    bpy.context.scene.frame_set(1)
    common.apply_pose({})
    SIZES_PATH.parent.mkdir(parents=True, exist_ok=True)
    SIZES_PATH.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    (STILLS_DIR / "lineup.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print("LINEUP", json.dumps(report))
    return report


# --------------------------------------------------------------------------------------
# Showcase encoding (frames composed by void_seer_model_v1_review.py)
# --------------------------------------------------------------------------------------


def encode(frames_dir: Path, video_dir: Path) -> None:
    """Encode the composed 1920x1080 showcase frames into a review MP4 (1080p) and a share
    copy (720p) with Blender's sequencer; there is no audio."""
    files = sorted(frames_dir.glob("*.png"))
    if not files:
        raise SystemExit(f"no frames in {frames_dir}")
    video_dir.mkdir(parents=True, exist_ok=True)
    for share in (False, True):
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
        target = video_dir / ("void_seer_v1_showcase_share_720p.mp4" if share else "void_seer_v1_showcase_review_1080p.mp4")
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


def write_runtime_notes() -> None:
    """Add what integration needs to the metrics: segments, thrust angles, anchors."""
    metrics = json.loads(METRICS_PATH.read_text(encoding="utf-8"))
    metrics["clipPrefix"] = S.prefix
    metrics["segments"] = SEGMENTS
    metrics["thrustAnglesDegrees"] = thrust_angles()
    metrics["fxAnchors"] = {name: bone for name, bone, _ in FX_ANCHORS}
    METRICS_PATH.write_text(json.dumps(metrics, indent=2) + "\n", encoding="utf-8")
    print("RUNTIME", json.dumps({"thrustAnglesDegrees": metrics["thrustAnglesDegrees"]}))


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
        common.bake_clip(clip)
    if S.rig.animation_data:
        S.rig.animation_data.action = None
    common.apply_pose({})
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


if __name__ == "__main__":
    main()
