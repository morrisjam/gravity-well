"""Opening cinematic, beat 5 v2: "The Hollow returns", recut as six shots (full CG).

James chose the full CG look from the single-shot look test (opening_hollow_lookdev.py)
and asked for different shots, not one long take, with a "classic boss bad guy
foreboding" tone. This script imports the look test as a library (the Well, the CG
materials, the dark matter, the mist, the compositor) and changes only what the recut
needs:

  * One continuous performance, cut between six cameras (timeline markers bind them):
    1 wide on the settling Well, 2 an insert of the ripples dying, 3 the claw breaking
    the light and wrapping the lip, 4 the skull rising, 5 the wings rising like a cape,
    6 an extreme close-up push-in as the jaw opens and the eyes flare. Then black.
  * Hero detail, cinematic-only (the game's model files are untouched):
      - every claw is split into three jointed segments with new talon geometry; the
        right hand's segments are solved to wrap the lip's crest;
      - the chest core becomes a cracked ember heart with a white-hot iris, caged by
        bone struts, instead of the flat disc;
      - more render-time subdivision on the skull, jaw, teeth and claws.
  * A rebalanced grade: a neutral top key and a warm front key so the bone, rust sinew
    and ember eyes read against the violet Well; exposure up.
  * The sound bed from the game's SFX, re-timed to the cut.

Run with Blender 5.2 from the repository root. Output defaults to /tmp/gwrev/opening/hollow.

  BL=~/opt/blender-5.2.0-linux-x64/blender
  S=art/source/blender/cinematic/opening_hollow_v2.py
  $BL -b --factory-startup --python $S -- --stills --res 50          # one still per shot
  $BL -b --factory-startup --python $S -- --frames 1-270             # the animatic (EEVEE 720p)
  $BL -b --factory-startup --python $S -- --cycles-stills            # look frames (Cycles)
  $BL -b --factory-startup --python $S -- --check                    # interpenetration report
  $BL -b --factory-startup --python $S -- --encode                   # sound bed + MP4s
  python3 $S --sheets                                                # contact sheet

  # Look frames on the desktop GPU:
  art/source/blender/cinematic/desk_render.sh hollow_v2_look /tmp/gwrev/opening/hollow/look \\
      art/source/blender/cinematic/opening_hollow_v2.py --cycles-stills

Frames and stills go to ~/gwrev-render/hollow (--render-dir); /tmp keeps only the deliverables.
Other options: --out DIR, --res PCT, --samples N, --stills-frames 1,90,120, --threads N,
--save-blend.
"""

from __future__ import annotations

import math
import random
import sys
import time
from pathlib import Path
from typing import Dict, List, Optional, Sequence, Tuple

SCRIPT = Path(__file__).resolve()
sys.path.insert(0, str(SCRIPT.parent))
import opening_hollow_lookdev as L  # noqa: E402  the approved look test, used as a library

try:
    import bpy
    from mathutils import Euler, Matrix, Vector
except ImportError:  # plain Python: only --sheets runs
    bpy = None

DEFAULT_OUT = Path("/tmp/gwrev/opening/hollow")           # deliverables only
RENDER_DIR = Path.home() / "gwrev-render" / "hollow"       # frame sequences, stills (real disk)
BLEND_PATH = SCRIPT.with_suffix(".blend")
FPS = 24

# --------------------------------------------------------------------------------------
# The cut (24 fps). One continuous performance; the cameras cut over it.
# --------------------------------------------------------------------------------------

PICTURE_END = 270
BLACK_FRAMES = 24
F_SETTLED = 40      # the swirl has all but stopped
F_DIMPLE = 77       # a dimple on the still surface, where the claw will come
F_BREACH = 90       # the claw breaks the light
F_REACH = 103       # it arcs out toward the lip
F_GRIP = 116        # it slams onto the lip and wraps it (bone creak)
F_PULL = 125        # it pulls; the body gathers
F_CROWN = 142       # the skull breaks the surface
F_TOP = 182         # the rise ends
F_WINGS = 186       # the wings start to ride up
F_CLOAK = 216       # the wings stand in the cloak fold, framing the skull
F_LIFT = 224        # the skull lifts toward the lens
F_JAW = 230         # the jaw starts to open
F_EYES = 248        # the eyes flare: the low hit

SHOTS = (
    # id, first, last, framing, camera move, action, sound
    ("1", 1, 52, "Wide, high three-quarter", "Locked off", "The Well's surface settles: the swirl slows, the last rings fade. Held a beat too long.", "Well ambience, sinking"),
    ("2", 53, 82, "Insert, grazing the pool", "Creeps in 4 cm", "The last ripples flatten to stillness. Silence. A dimple forms where the claw will come.", "Near silence"),
    ("3", 83, 136, "Close, low, side-on along the lip", "Slow push in", "A bone claw breaks the light, arcs out, slams onto the lip and wraps it, segment by segment.", "Wet break; bone creak on the grip"),
    ("4", 137, 184, "Medium, low angle over the near lip", "Tilts up with the rise", "The skull breaks the surface and rises, dark matter streaming off the crown and jaw; the ember core glows in the ribs.", "Deep surface swell"),
    ("5", 185, 224, "Low, behind its left shoulder", "Cranes up a little", "The wings ride up behind the shoulders like a cape and close round the skull.", "Slow membrane sweep; bone lock"),
    ("6", 225, 270, "Extreme close-up, the skull, slightly below eye level", "Push in", "The skull lifts to stare down the lens, the jaw opens, the eyes flare on the low hit.", "Jaw creak; low hit + ember"),
)
KEY_STILLS = (30, 76, 100, 126, 160, 178, 206, 220, 240, 256)
CYCLES_STILLS = ((128, "claw_wraps_lip"), (172, "skull_rises"), (256, "eyes_flare"))


def shot_for(frame: int):
    for shot in SHOTS:
        if shot[1] <= frame <= shot[2]:
            return shot
    return SHOTS[-1]


def patch_lookdev_timing() -> None:
    """The look test's helpers read its timing globals; point them at this cut."""
    L.PICTURE_END, L.BLACK_FRAMES = PICTURE_END, BLACK_FRAMES
    L.F_SETTLED, L.F_BREACH, L.F_REACH, L.F_GRIP, L.F_PULL = F_SETTLED, F_BREACH, F_REACH, F_GRIP, F_PULL
    L.F_CROWN, L.F_TOP, L.F_LIFT, L.F_EYES = F_CROWN, F_TOP, F_LIFT, F_EYES


smooth, lerp, srgb, NB, new_material = L.smooth, L.lerp, L.srgb, L.NB, L.new_material
WELL_Y, POOL_Z, LIP_C, LIP_A, LIP_ZC = L.WELL_Y, L.POOL_Z, L.LIP_C, L.LIP_A, L.LIP_ZC

D = G = S = None


def parse_args(argv: Sequence[str]) -> Dict[str, object]:
    args = list(argv[argv.index("--") + 1:]) if "--" in argv else list(argv[1:])
    opts: Dict[str, object] = {
        "stills": False, "frames": None, "out": DEFAULT_OUT, "cycles_stills": False, "check": False,
        "save_blend": False, "encode": False, "sheets": False, "res": 100, "samples": None,
        "stills_frames": None, "threads": 0, "render_dir": RENDER_DIR, "cycles_frames": None, "tag": "animatic",
        "check_frames": None, "music": None, "music_start": 96.0,
    }
    flags = {"--stills": "stills", "--cycles-stills": "cycles_stills", "--check": "check", "--save-blend": "save_blend", "--encode": "encode", "--sheets": "sheets"}
    i = 0
    while i < len(args):
        a = args[i]
        if a in flags:
            opts[flags[a]] = True
        elif a in ("--frames", "--cycles-frames", "--check-frames"):
            i += 1
            lo, _, hi = args[i].partition("-")
            opts[a[2:].replace("-", "_")] = (int(lo), int(hi or lo))
        elif a == "--tag":
            i += 1
            opts["tag"] = args[i]
        elif a == "--music":
            i += 1
            opts["music"] = Path(args[i]).expanduser()
        elif a == "--music-start":
            i += 1
            opts["music_start"] = float(args[i])
        elif a == "--out":
            i += 1
            opts["out"] = Path(args[i]).expanduser()
        elif a == "--render-dir":
            i += 1
            opts["render_dir"] = Path(args[i]).expanduser()
        elif a in ("--res", "--samples", "--threads"):
            i += 1
            opts[a[2:]] = int(args[i])
        elif a == "--stills-frames":
            i += 1
            opts["stills_frames"] = tuple(int(x) for x in args[i].split(",") if x)
        else:
            raise SystemExit(f"Unknown argument {a!r}")
        i += 1
    return opts


# --------------------------------------------------------------------------------------
# Hero claws: three jointed segments per claw, new talon geometry
# --------------------------------------------------------------------------------------

SEG_SPLIT = (0.40, 0.72)
CLAW_R0 = 0.0122        # half-thickness at the knuckle (a touch heavier than the game's, to read on screen)


def claw_bones(i: int, side: str) -> Tuple[str, str, str]:
    return (f"claw_{i}.{side}", f"claw_{i}_b.{side}", f"claw_{i}_c.{side}")


def add_claw_segments() -> None:
    """Shorten each claw bone to its first segment and add a middle and a tip bone."""
    rig = S.rig
    bpy.context.view_layer.objects.active = rig
    rig.select_set(True)
    bpy.ops.object.mode_set(mode="EDIT")
    eb = rig.data.edit_bones
    for side in "LR":
        for i in range(1, 5):
            base = eb[f"claw_{i}.{side}"]
            head, tail, roll = base.head.copy(), base.tail.copy(), base.roll
            p1, p2 = head.lerp(tail, SEG_SPLIT[0]), head.lerp(tail, SEG_SPLIT[1])
            base.tail = p1
            base.roll = roll
            parent = base
            for name, a, b in ((f"claw_{i}_b.{side}", p1, p2), (f"claw_{i}_c.{side}", p2, tail)):
                bone = eb.new(name)
                bone.head, bone.tail, bone.roll = a, b, roll
                bone.parent = parent
                bone.use_connect = False
                bone.use_deform = True
                parent = bone
    bpy.ops.object.mode_set(mode="OBJECT")
    for pb in rig.pose.bones:
        pb.rotation_mode = "YZX"


def claw_radius(t: float) -> float:
    r = 0.0011 + (CLAW_R0 - 0.0011) * max(0.0, 1.0 - t) ** 0.8
    for tj, k in ((0.0, 0.20), (SEG_SPLIT[0], 0.22), (SEG_SPLIT[1], 0.18)):
        r *= 1.0 + k * math.exp(-((t - tj) / 0.035) ** 2)
    return r


def claw_frame(i: int, side: str):
    """Rest frame of a claw: knuckle, direction, length, palm-ward bend direction, row axis."""
    bones = [S.rig.data.bones[n] for n in claw_bones(i, side)]
    head, tail = bones[0].head_local.copy(), bones[2].tail_local.copy()
    axis = tail - head
    m = bones[0].matrix_local.to_3x3()
    bx, bz = m.col[0].normalized(), m.col[2].normalized()
    sign = 1 if side == "L" else -1
    # A Z rotation of -sign * hook bends the claw toward sign * bone X: the palm side
    # (measured: this is the side that lands on the lip in the grip).
    palm = bx * sign
    return head, axis.normalized(), axis.length, palm, bz


def claw_centre(i: int, side: str, t: float) -> Vector:
    head, d, length, palm, _ = claw_frame(i, side)
    talon = max(0.0, (t - 0.5) / 0.5) ** 2 * 0.014
    return head + d * (t * length) + palm * talon


def claw_weights(i: int, side: str, t: float) -> Dict[str, float]:
    b0, b1, b2 = claw_bones(i, side)
    s1 = smooth((t - (SEG_SPLIT[0] - 0.035)) / 0.07)
    s2 = smooth((t - (SEG_SPLIT[1] - 0.03)) / 0.06)
    return {b0: 1.0 - s1, b1: s1 * (1.0 - s2), b2: s2}


def build_hero_claws() -> None:
    """Replace the rigid claw blades with jointed, tapered talons (both hands)."""
    for obj in [o for o in S.parts if o.name.startswith("claw_") and "_blade." in o.name]:
        S.parts.remove(obj)
        bpy.data.objects.remove(obj, do_unlink=True)
    rings, around = 30, 12
    for side in "LR":
        for i in range(1, 5):
            head, d, length, palm, row = claw_frame(i, side)
            verts, faces, weights = [], [], []
            ts = [-0.07 + (1.0 - 0.012 + 0.07) * (k / (rings - 1)) for k in range(rings)]
            for t in ts:
                c = claw_centre(i, side, max(t, 0.0)) + d * min(t, 0.0) * length
                tangent = (claw_centre(i, side, min(1.0, max(t, 0.0) + 0.01)) - claw_centre(i, side, max(0.0, max(t, 0.0) - 0.01))).normalized()
                bend = (palm - tangent * palm.dot(tangent)).normalized()
                side_ax = tangent.cross(bend).normalized()
                r = claw_radius(max(t, 0.0))
                for k in range(around):
                    a = 2.0 * math.pi * k / around
                    # Laterally compressed talon, keeled on the outside of the curve.
                    ca, sa = math.cos(a), math.sin(a)
                    keel = 1.0 + 0.25 * max(0.0, -ca) ** 3
                    verts.append(c + bend * (ca * r * 1.12 * keel) + side_ax * (sa * r * 0.78))
                    weights.append(claw_weights(i, side, max(t, 0.0)))
            for ri in range(rings - 1):
                for k in range(around):
                    k2 = (k + 1) % around
                    faces.append((ri * around + k, ri * around + k2, (ri + 1) * around + k2, (ri + 1) * around + k))
            tip = claw_centre(i, side, 1.0) + d * 0.004
            verts.append(tip)
            weights.append(claw_weights(i, side, 1.0))
            base_cap = claw_centre(i, side, 0.0) - d * 0.085 * length
            verts.append(base_cap)
            weights.append(claw_weights(i, side, 0.0))
            ti, bi, last = len(verts) - 2, len(verts) - 1, (rings - 1) * around
            for k in range(around):
                k2 = (k + 1) % around
                faces.append((ti, last + k, last + k2))
                faces.append((bi, k2, k))
            obj = G.part_from_data(f"claw_{i}_hero.{side}", verts, faces, "steel", None, weights=weights, group=f"claw.{side}", subsurf=1)
            obj.data.polygons.foreach_set("use_smooth", [True] * len(obj.data.polygons))


# --------------------------------------------------------------------------------------
# Hero chest core: a cracked ember heart with a white-hot iris, caged by bone
# --------------------------------------------------------------------------------------

CORE = {"centre": None}


def core_material():
    """Charred crust plates, molten seams that pulse, a recessed white-hot iris at the
    front. Emission is scaled by the keyed 'heat' value (EEVEE and Cycles alike)."""
    mat, nb, out = new_material("hollow_core_hero")
    centre = CORE["centre"]
    rel = nb.vmath("SUBTRACT", nb.attr("rest"), tuple(centre))
    rx, ry, rz = nb.sep(rel)
    warp = nb.noise(nb.vmath("SCALE", rel, scale=60.0), 1.0, detail=2.0)
    coord = nb.vmath("ADD", nb.vmath("SCALE", rel, scale=1.0), nb.vmath("SCALE", (1.0, 1.0, 1.0), scale=nb.math("MULTIPLY", warp, 0.004)))
    big = nb.voronoi(coord, 70.0, "DISTANCE_TO_EDGE")
    fine = nb.voronoi(coord, 170.0, "DISTANCE_TO_EDGE")
    seam = nb.math("MAXIMUM", nb.maprange(big, 0.0, 0.07, 1.0, 0.0), nb.math("MULTIPLY", nb.maprange(fine, 0.0, 0.05, 1.0, 0.0), 0.45))
    radial = nb.math("SQRT", nb.math("ADD", nb.math("MULTIPLY", rx, rx), nb.math("MULTIPLY", rz, rz)))
    front = nb.maprange(ry, -0.006, -0.022, 0.0, 1.0)
    iris = nb.math("MULTIPLY", nb.maprange(radial, 0.0085, 0.0135, 1.0, 0.0), front)
    rim = nb.math("MULTIPLY", nb.math("MULTIPLY", nb.maprange(radial, 0.0125, 0.0155, 0.0, 1.0), nb.maprange(radial, 0.0165, 0.021, 1.0, 0.0)), front)
    heat = nb.value(1.0, "heat")
    plate_glow = nb.math("MULTIPLY", nb.noise(nb.vmath("SCALE", rel, scale=90.0), 1.0, detail=3.0), 0.35)
    emit = nb.vmath("ADD", nb.vmath("SCALE", (1.0, 0.36, 0.07), scale=nb.math("MULTIPLY", seam, 14.0)),
                    nb.vmath("SCALE", (0.55, 0.06, 0.01), scale=plate_glow))
    emit = nb.vmath("ADD", nb.vmath("SCALE", emit, scale=nb.math("SUBTRACT", 1.0, rim)), nb.vmath("SCALE", (1.0, 0.78, 0.48), scale=nb.math("MULTIPLY", iris, 46.0)))
    emit = nb.vmath("SCALE", emit, scale=heat)
    crust = nb.mix(rim, (0.030, 0.010, 0.006, 1.0), (0.006, 0.003, 0.003, 1.0))
    bsdf = L.principled(nb, Base_Color=crust, Roughness=0.5, Specular_IOR_Level=0.4, Coat_Weight=0.3, Coat_Roughness=0.08)
    nb.link(emit, bsdf.inputs["Emission Color"])
    bsdf.inputs["Emission Strength"].default_value = 1.0
    nb.link(L.bump(nb, nb.math("SUBTRACT", 1.0, seam), 0.5, 0.0015), bsdf.inputs["Normal"])
    nb.link(bsdf.outputs[0], out.inputs["Surface"])
    return mat


def add_rest(obj) -> None:
    mesh = obj.data
    coords = [0.0] * (len(mesh.vertices) * 3)
    mesh.vertices.foreach_get("co", coords)
    attr = mesh.attributes.get("rest") or mesh.attributes.new("rest", "FLOAT_VECTOR", "POINT")
    attr.data.foreach_set("vector", coords)


def build_hero_core() -> None:
    import bmesh

    old = [o for o in S.parts if o.name in ("core", "core_halo")]
    pts = [v.co for v in bpy.data.objects["core"].data.vertices]
    centre = sum(pts, Vector()) / len(pts)
    CORE["centre"] = centre
    for obj in old:
        S.parts.remove(obj)
        bpy.data.objects.remove(obj, do_unlink=True)
    S.materials["core_hero"] = core_material()
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=40, v_segments=28, radius=1.0)
    verts = [Vector((v.co.x * 0.041, v.co.y * 0.031, v.co.z * 0.048)) + centre for v in bm.verts]
    # The iris: a shallow cup pressed into the front of the crust.
    for v in verts:
        rel = v - centre
        radial = math.hypot(rel.x, rel.z)
        if rel.y < 0.0:
            v.y += 0.0045 * math.exp(-(radial / 0.012) ** 2)
    faces = [tuple(v.index for v in f.verts) for f in bm.faces]
    bm.free()
    heart = G.part_from_data("core_hero", verts, faces, "core_hero", "chest", subsurf=1)
    heart.data.polygons.foreach_set("use_smooth", [True] * len(heart.data.polygons))
    add_rest(heart)
    # Bone cage: two talons cupping the heart from the ribs, crossing below the sternum.
    for k, sx in enumerate((1.0, -1.0)):
        path = [centre + Vector(p) for p in ((sx * 0.060, -0.004, 0.050), (sx * 0.052, -0.030, 0.024), (sx * 0.030, -0.040, -0.008), (sx * 0.004, -0.036, -0.044), (-sx * 0.012, -0.026, -0.062))]
        sizes = [(0.0062, 0.0055), (0.0058, 0.0050), (0.0050, 0.0044), (0.0040, 0.0035), (0.0022, 0.0020)]
        strut = G.sweep(f"core_cage_{k}", path, sizes, "armor", "chest", segments=10, subsurf=2)
        add_rest(strut)
    light = bpy.data.lights.get("L_core")
    print("CORE hero at", tuple(round(c, 3) for c in centre), "light" if light else "")


def add_smoothing() -> None:
    """Close-range smoothing: two render levels on the skull, jaw, teeth and claws, one on
    the other hero parts. Render-only, after the armature."""
    close = ("skull", "face_mask", "jaw", "tooth", "mouth", "claw_", "socket", "nasal")
    hero = ("pauldron", "torso", "arm.", "knuckles", "palm", "vambrace", "rib_", "sternum", "clavicle", "wing_hook", "elbow_knob")
    for obj in S.parts:
        sub = obj.modifiers.get("Subdivision")
        if obj.name.startswith(close):
            if sub is None:
                sub = obj.modifiers.new("Subdivision", "SUBSURF")
                sub.levels = 0
            sub.render_levels = max(sub.render_levels, 2)
        elif obj.name.startswith(hero):
            if sub is None:
                sub = obj.modifiers.new("Subdivision", "SUBSURF")
                sub.levels = 0
            sub.render_levels = max(sub.render_levels, 2 if sub.levels else 1)
        elif sub is not None:
            sub.render_levels = max(sub.render_levels, 1)
        if obj.name.startswith(close + hero):
            obj.data.polygons.foreach_set("use_smooth", [True] * len(obj.data.polygons))


def build_hollow() -> None:
    S.style = "plain"
    S.collection = bpy.data.collections.new("Hollow")
    bpy.context.scene.collection.children.link(S.collection)
    G.build_materials()
    D.build_rig()
    add_claw_segments()
    S.rig.data.pose_position = "REST"
    D.build_character()
    build_hero_claws()
    L.store_rest_positions()
    S.rig.data.pose_position = "POSE"
    L.add_right_arm_ik()
    L.apply_cg_materials()
    build_hero_core()
    add_smoothing()


# --------------------------------------------------------------------------------------
# Lights and grade: the Well stays violet; the Hollow gets a neutral top key and a warm
# front key so bone, rust sinew and ember read in their own colours.
# --------------------------------------------------------------------------------------



def build_lights() -> Dict[str, object]:
    lights = L.build_lights("cg")
    lights["pool"].data.color = (0.80, 0.74, 1.0)
    lights["pool"].data.energy = 105.0
    lights["under"].data.color = (0.90, 0.86, 1.0)
    lights["under"].data.energy = 30.0
    for i in range(3):
        lights[f"wall{i}"].data.color = (0.50, 0.38, 1.0)
        lights[f"wall{i}"].data.energy = 10.0
    lights["bounce"].data.color = (0.80, 0.76, 0.95)
    lights["bounce"].data.energy = 16.0
    coll = lights["key"].users_collection[0]
    key = lights["key"]
    key.location = (-1.25, 1.15, 2.7)
    L.aim_object(key, Vector((0.0, -0.35, 0.55)))
    key.data.color = (0.90, 0.92, 1.0)
    key.data.energy = 55.0
    key.data.size = 0.7
    lights["top"] = L.add_light("L_top_key", "AREA", (1.05, -2.05, 2.35), 26.0, (1.0, 0.92, 0.82), size=1.3, target=(0.0, -0.55, 0.45), collection=coll, volume=0.0)
    lights["top"].data.spread = math.radians(110.0)
    lights["core"].data.energy = 0.6
    lights["core"].data.shadow_soft_size = 0.02
    return lights


def key_heat(lights) -> None:
    """The look test's heat cues (eyes dark until the flare), plus the hero core's
    heartbeat: a slow throb that quickens and flares with the eyes."""
    L.key_heat("cg", lights)
    mat = bpy.data.materials["hollow_core_hero"]
    heat = next(n for n in mat.node_tree.nodes if n.bl_idname == "ShaderNodeValue" and n.name == "heat")
    sock = heat.outputs[0]
    keys = []
    for f in range(1, PICTURE_END + 1):
        rate = 46.0 if f < F_CROWN else (34.0 if f < F_EYES else 26.0)
        beat = math.exp(-((((f % rate) / rate) - 0.12) / 0.07) ** 2) + 0.5 * math.exp(-((((f % rate) / rate) - 0.32) / 0.08) ** 2)
        base = 0.55 + 0.35 * smooth((f - F_CROWN) / 40.0)
        flare = 1.1 * smooth((f - F_EYES + 1) / 3.0) * (1.0 - 0.35 * smooth((f - F_EYES - 4) / 16.0))
        keys.append((f, base + 0.35 * beat + flare))
    for f, v in keys[::2]:
        sock.default_value = v
        sock.keyframe_insert("default_value", frame=f)
    core = lights["core"].data
    core.animation_data_clear()
    for f, v in keys[::2]:
        core.energy = 0.55 * v
        core.keyframe_insert("energy", frame=f)


# --------------------------------------------------------------------------------------
# The performance (re-timed from the look test; the right claw now wraps the lip)
# --------------------------------------------------------------------------------------

Pose = Dict[str, Tuple[float, float, float]]


LIP_PROFILE = None


def lip_clearance(p: Vector) -> float:
    """Signed distance from a point to the lip's surface, measured against the same
    lathed profile (with its height variation) the lip mesh is built from: negative
    inside the lip."""
    global LIP_PROFILE
    if LIP_PROFILE is None:
        LIP_PROFILE = L.lip_profile()
    x, y = p.x, p.y - WELL_Y
    r = math.hypot(x, y)
    theta = math.atan2(y, x)
    b = L.lip_bump(theta)
    pts = [(r0, z0 + w0 * b) for r0, z0, w0 in LIP_PROFILE]
    best = 1e9
    for (r0, z0), (r1, z1) in zip(pts, pts[1:]):
        dr, dz = r1 - r0, z1 - z0
        t = max(0.0, min(1.0, ((r - r0) * dr + (p.z - z0) * dz) / max(1e-12, dr * dr + dz * dz)))
        best = min(best, math.hypot(r - (r0 + t * dr), p.z - (z0 + t * dz)))
    inside = p.z < L.lip_surface_z(theta, r)
    return -best if inside else best


TALON_PALM = 1.12   # the talon section is this much wider than claw_radius on its palm side


def seg_points(i: int, side: str, seg: int) -> List[Tuple[Vector, float, str]]:
    lo = (0.0, SEG_SPLIT[0], SEG_SPLIT[1])[seg]
    hi = (SEG_SPLIT[0], SEG_SPLIT[1], 1.0)[seg]
    bone = claw_bones(i, side)[seg]
    return [(claw_centre(i, side, lo + (hi - lo) * k / 4), claw_radius(lo + (hi - lo) * k / 4), bone) for k in range(1, 5)]


def world_of(bone: str, rest: Vector) -> Vector:
    pb = S.rig.pose.bones[bone]
    return S.rig.matrix_world @ pb.matrix @ pb.bone.matrix_local.inverted() @ rest


def segment_pose(i: int, side: str, hooks: Sequence[float], spread: float = 0.0) -> Pose:
    sign = -1 if side == "L" else 1
    b0, b1, b2 = claw_bones(i, side)
    return {b0: (spread, 0.0, sign * hooks[0]), b1: (0.0, 0.0, sign * hooks[1]), b2: (0.0, 0.0, sign * hooks[2])}


def claws_curl(side: str, hooks: Sequence[float], spread: float = 3.0, stagger: float = 0.0) -> Pose:
    pose: Pose = {}
    for i in range(1, 5):
        h = [v + stagger * (i - 2.5) for v in hooks]
        pose.update(segment_pose(i, side, h, spread * (i - 2.5)))
    return pose


def solve_wrap(base: Pose, side: str = "R", margin: float = 0.006) -> Tuple[Pose, Dict[int, List[float]]]:
    """Hook each segment, knuckle to tip, down until it first touches the lip's crest:
    the claws wrap the rounded lip instead of hooking over it as a row."""
    pose = dict(base)
    solved: Dict[int, List[float]] = {}
    for i in range(1, 5):
        hooks = [0.0, 0.0, 0.0]
        spread = 3.0 * (i - 2.5)
        for seg in range(3):
            pts = seg_points(i, side, seg)
            later = [p for s in range(seg + 1, 3) for p in seg_points(i, side, s)]

            def clear(angle: float) -> bool:
                hooks[seg] = angle
                G.evaluate({**pose, **segment_pose(i, side, hooks, spread)})
                return all(lip_clearance(world_of(b, rest)) >= TALON_PALM * r + margin for rest, r, b in pts + later[:1])

            lo = -30.0
            if not clear(lo):
                hooks[seg] = lo
                continue
            angle = lo
            for step in (8.0, 2.0, 0.5):
                while angle + step <= 115.0 and clear(angle + step):
                    angle += step
            hooks[seg] = angle
        solved[i] = list(hooks)
        pose.update(segment_pose(i, side, hooks, spread))
    G.apply_pose({})
    return pose, solved


def knuckle_mid() -> Vector:
    return (G.pose_bone_world("claw_2.R").translation + G.pose_bone_world("claw_3.R").translation) * 0.5


WING_ROOT_R_CLEAR = -56.0


def build_performance(stare_camera: Vector) -> Dict[str, object]:
    hunch = D.aim_pose(D.HUNCH_BODY, D.WING_CLOAK_AIMS)
    out = L.radial(L.GRIP_THETA)
    up = Vector((0.0, 0.0, 1.0))
    crest_c = Vector((LIP_C * out.x, WELL_Y + LIP_C * out.y, LIP_ZC + L.lip_bump(L.GRIP_THETA)))

    def body(over: Pose, wings=None) -> Pose:
        return D.aim_pose(D.body(L.CLIMB_BODY, over), wings or L.WING_TIGHT_AIMS, hunch)

    compat: List[Optional[Euler]] = [None]

    def hand(at: Vector, fingers: Vector, front: Vector) -> Pose:
        bone = S.rig.data.bones["ik_target.R"]
        y = Vector(fingers).normalized()
        z = (Vector(front) - y * Vector(front).dot(y)).normalized()
        world = Matrix((y.cross(z).normalized(), y, z)).transposed()
        local = bone.matrix_local.to_3x3().inverted() @ world
        e = local.to_euler("YZX", compat[0]) if compat[0] is not None else local.to_euler("YZX")
        compat[0] = e
        return {"_ik": (1.0, 0.0, 0.0), "_ikloc": L.target_local(at), "ik_target.R": tuple(math.degrees(a) for a in e)}

    claws_l = claws_curl("L", (10.0, 16.0, 20.0), spread=2.0)
    hang_l = {"upper_arm.L": (58.0, 0.0, 26.0), "forearm.L": (18.0, 0.0, 0.0), "hand.L": (6.0, 0.0, 0.0), **claws_l}
    deep = body({"_loc": (0.0, -0.16, -2.25), "hips": (10.0, 0.0, 0.0), "chest": (4.0, 8.0, 12.0), "neck": (34.0, 0.0, 6.0), "head": (6.0, 0.0, 0.0), **hang_l})
    reaching = body({"_loc": (0.0, -0.18, -1.80), "hips": (10.0, 0.0, 0.0), "chest": (4.0, 8.0, 14.0), "neck": (34.0, 0.0, 8.0), "head": (8.0, 0.0, 0.0), **hang_l})
    bracing = body({"_loc": (0.0, -0.20, -1.73), "hips": (12.0, 0.0, 0.0), "chest": (6.0, 4.0, 8.0), "neck": (34.0, 0.0, 4.0), "head": (8.0, 0.0, 0.0), **hang_l})
    gather = {**D.add_pose(bracing, {"_loc": (0.0, 0.0, -0.04), "chest": (3.0, 0.0, 0.0), "neck": (2.0, 0.0, 0.0)}), "wing_root.R": (WING_ROOT_R_CLEAR, 0.0, 0.0)}
    # The right wing root sweeps further back while that shoulder clears the surface, so
    # the scapula and flank membrane pass behind the pauldron spikes.
    clear_r = {"wing_root.R": (WING_ROOT_R_CLEAR, 0.0, 0.0)}
    pull = body({"_loc": (0.0, -0.20, -1.64), "hips": (12.0, 0.0, 0.0), "chest": (7.0, 0.0, 4.0), "neck": (34.0, 0.0, 0.0), "head": (8.0, 0.0, 0.0), **hang_l, **clear_r})
    crown = body({"_loc": (0.0, -0.20, -1.44), "hips": (15.0, 0.0, 0.0), "chest": (6.0, -2.0, 2.0), "neck": (30.0, 0.0, 0.0), "head": (2.0, 0.0, 0.0), **hang_l, **clear_r})
    rising = D.aim_pose(D.body(L.CLIMB_BODY, {"_loc": (0.0, -0.19, -1.17), "hips": (19.0, 0.0, 0.0), "chest": (4.0, -2.0, 0.0), "neck": (22.0, 0.0, 0.0), "head": (-8.0, 0.0, 0.0),
                        **hang_l, "upper_arm.L": (50.0, 0.0, 28.0), "forearm.L": (22.0, 0.0, 0.0)}), D.WING_SHUT_AIMS, hunch)
    top = body({"_loc": (0.0, -0.18, -1.02), "hips": (22.0, 0.0, 0.0), "spine": (5.0, 0.0, 0.0), "chest": (2.0, -3.0, -2.0), "neck": (14.0, 0.0, 0.0), "head": (-12.0, 0.0, 0.0),
                **hang_l, "upper_arm.L": (46.0, 0.0, 34.0), "forearm.L": (24.0, 0.0, 0.0)}, D.WING_SHUT_AIMS)
    top_cloak = D.aim_pose(D.body(L.CLIMB_BODY, {k: v for k, v in top.items() if not k.startswith("wing")}), D.WING_CLOAK_AIMS, hunch)
    settle = D.add_pose(top, {"_loc": (0.0, 0.0, -0.018), "chest": (1.5, 0.0, 0.0), "neck": (1.0, 0.0, 0.0)})

    # The right hand: up through the light claws first, splaying as it arcs out, then
    # slammed down with the knuckles over the inner crest and the claws wrapping the lip.
    h_deep = hand(Vector((-0.22, -0.52, -0.40)), Vector((0.05, -0.15, 1.0)), Vector((1.0, 0.0, 0.0)))
    h_breach = hand(Vector((-0.24, -0.55, 0.10)), Vector((0.02, -0.25, 1.0)), Vector((1.0, 0.0, 0.0)))
    h_high = hand(Vector((-0.27, -0.60, 0.30)), Vector((-0.12, -0.50, 1.0)), Vector((1.0, 0.0, 0.0)))
    h_arc = hand(Vector((-0.33, -0.74, 0.28)), (out * 1.0 + up * 0.25).normalized(), up.cross(out))
    grip_fingers = (out * 0.92 - up * 0.40).normalized()
    grip_front = up.cross(grip_fingers).normalized()
    knuckle_at = crest_c - out * 0.045 + up * (LIP_A + 0.034)

    def place(target: Vector, fingers: Vector, front: Vector, claws: Pose) -> Pose:
        at = target - fingers * 0.09
        hp = hand(at, fingers, front)
        for _ in range(5):
            G.evaluate({**bracing, **hp, **claws})
            at = at + (target - knuckle_mid())
            hp = hand(at, fingers, front)
        return hp

    open_r = claws_curl("R", (-8.0, 4.0, 8.0), spread=4.0, stagger=-2.0)

    def clearance(hp: Pose) -> float:
        G.evaluate({**bracing, **hp, **claws_curl("R", (-12.0, -12.0, -12.0), spread=3.0)})
        return min(lip_clearance(world_of(b, rest)) - TALON_PALM * r for i in range(1, 5) for seg in range(3) for rest, r, b in seg_points(i, "R", seg))

    # Seat the knuckles just above the inner crest: raise them until the open claws clear it.
    h_set = place(knuckle_at, grip_fingers, grip_front, open_r)
    lift = 0.0
    while clearance(h_set) < 0.004 and lift < 0.15:
        lift += 0.006
        h_set = place(knuckle_at + up * lift - out * 0.3 * lift, grip_fingers, grip_front, open_r)
    G.evaluate({**bracing, **h_set, **open_r})
    print(f"KNUCKLES lift {lift:.3f} clearance {clearance(h_set):.4f} error {(knuckle_mid() - (knuckle_at + up * lift - out * 0.3 * lift)).length:.4f}")
    seat = knuckle_at + up * lift - out * 0.3 * lift
    h_over = place(seat + up * 0.075 - out * 0.03, (out - up * 0.12).normalized(), grip_front, open_r)
    h_grip = place(seat + up * 0.010, grip_fingers, grip_front, open_r)
    h_set = place(seat, grip_fingers, grip_front, open_r)
    wrapped, solved = solve_wrap({**bracing, **h_set})
    print("WRAP", {i: [round(a, 1) for a in v] for i, v in solved.items()})
    wrap = {k: v for k, v in wrapped.items() if k.startswith("claw_") and k.endswith(".R")}
    first = {k: (v[0], v[1], v[2]) for k, v in wrap.items()}
    # Closing: the knuckle segments land first, the tips last.
    closing = {}
    for i in range(1, 5):
        b0, b1, b2 = claw_bones(i, "R")
        closing[b0] = first[b0]
        closing[b1] = tuple(c * 0.55 for c in first[b1])
        closing[b2] = tuple(c * 0.25 for c in first[b2])
    dig = dict(first)   # no extra squeeze: the solved wrap already sits on the lip
    bunched = claws_curl("R", (2.0, 10.0, 14.0), spread=-1.0, stagger=3.0)
    splay = claws_curl("R", (-14.0, -4.0, 2.0), spread=6.0, stagger=-3.0)
    reach = claws_curl("R", (-6.0, 2.0, 6.0), spread=4.0, stagger=-2.0)

    stare_seed = {**top_cloak, **h_set, **dig}
    stare = L.solve_stare(stare_seed, stare_camera, tilt_down=8.0)
    stare = D.add_pose(stare, {"neck": (-4.0, 0.0, 0.0), "chest": (-1.5, 0.0, 0.0)})
    stare = L.solve_stare(stare, stare_camera, tilt_down=8.0)
    jaw_half = D.add_pose(stare, {"jaw": (-10.0, 0.0, 0.0)})
    jaw_open = D.add_pose(stare, {"jaw": (-23.0, 0.0, 0.0)})
    jaw_snap = D.add_pose(stare, {"jaw": (-28.0, 0.0, 0.0), "head": (-1.5, 0.0, 0.0)})
    jaw_closed = D.add_pose(stare, {"jaw": (6.0, 0.0, 0.0)})
    head_down = D.add_pose(top_cloak, {"head": (6.0, 0.0, 0.0), "jaw": (6.0, 0.0, 0.0)})

    path = (D.WING_SHUT_AIMS, L.WING_RISE_1, L.WING_RISE_2, D.WING_CLOAK_AIMS)

    def lerp_aims(t: float):
        x = max(0.0, min(1.0, t)) * (len(path) - 1)
        i = min(len(path) - 2, int(x))
        f = x - i
        a, b = path[i], path[i + 1]
        return {k: tuple(p + (q - p) * f for p, q in zip(a[k], b[k])) for k in a}

    previous: List[Pose] = [top]

    def cloak(pose: Pose, t: float) -> Pose:
        bare = {k: v for k, v in pose.items() if not k.startswith("wing") or k.startswith("wing_root")}
        res = D.aim_pose(bare, lerp_aims(t), previous[0])
        previous[0] = res
        return res

    settle_c = cloak(settle, 0.06)
    lift_a = cloak(D.mix_pose(settle, head_down, 0.4), 0.38)
    lift_b = cloak(D.mix_pose(settle, head_down, 0.8), 0.74)
    cloaked = cloak(head_down, 1.0)
    stare_c = cloak(jaw_closed, 1.0)
    half_c = cloak(jaw_half, 1.0)
    open_c = cloak(jaw_open, 1.0)
    snap_c = cloak(jaw_snap, 1.0)

    K = G.Key
    R = {**h_set, **dig}
    keys = (
        K(1, {**deep, **h_deep, **bunched}),
        K(F_BREACH - 14, {**deep, **h_deep, **bunched}),
        K(F_BREACH + 3, {**D.mix_pose(deep, reaching, 0.5), **h_breach, **bunched}),
        K(F_REACH - 4, {**reaching, **h_high, **splay}),
        K(F_REACH + 5, {**reaching, **h_arc, **reach}),
        K(F_GRIP - 4, {**bracing, **h_over, **open_r}),
        K(F_GRIP, {**bracing, **h_grip, **closing}, "in"),
        K(F_GRIP + 3, {**bracing, **h_set, **wrap}),
        K(F_PULL, {**gather, **R}),
        K(F_CROWN, {**pull, **R}),
        K(F_CROWN + 13, {**crown, **R}),
        K(F_TOP - 17, {**rising, **R}),
        K(F_TOP, {**top, **R}),
        K(F_WINGS, {**settle_c, **R}),
        K(F_WINGS + 10, {**lift_a, **R}),
        K(F_WINGS + 20, {**lift_b, **R}),
        K(F_CLOAK, {**cloaked, **R}),
        K(F_LIFT + 6, {**D.mix_pose(cloaked, stare_c, 0.7), **R}),
        K(F_JAW + 2, {**stare_c, **R}),
        K(F_JAW + 9, {**half_c, **R}),
        K(F_EYES - 2, {**open_c, **R}),
        K(F_EYES + 2, {**snap_c, **R}, "out"),
        K(PICTURE_END + 2, {**D.add_pose(snap_c, {"jaw": (1.5, 0.0, 0.0)}), **R}),
    )
    S.springs = dict(D.SPRINGS)
    for side in "L":
        for i in range(1, 5):
            L.LAGS[f"claw_{i}_b.{side}"] = 11.0
            L.LAGS[f"claw_{i}_c.{side}"] = 12.0
    targets = [G.add_pose(L.sample_lagged(keys, f), L.breath(f)) for f in range(1, PICTURE_END + 3)]
    poses = G.simulate_springs(targets, False, 1.0)
    L.bake(poses[:PICTURE_END + 2])
    L.key_goo(poses[:PICTURE_END])
    return {"poses": poses, "keys": keys}


# --------------------------------------------------------------------------------------
# Dark matter: the look test's drips and strands, with emitters on the new claw tips and
# more on the skull, so it streams off the crown as it rises
# --------------------------------------------------------------------------------------


def drip_emitters():
    em = []
    for i in (1, 2, 3, 4):
        em.append((f"claw_{i}_c.R", claw_centre(i, "R", 0.97), 0.0055))
    for i in (1, 3):
        em.append((f"claw_{i}_c.L", claw_centre(i, "L", 0.97), 0.005))
    for side, sign in (("L", 1), ("R", -1)):
        em.append((f"forearm.{side}", Vector(D.mirrored(D.JOINTS_LEFT["elbow"], sign)) + Vector((0.0, 0.04, -0.02)), 0.008))
        em.append((f"hand.{side}", Vector(D.mirrored(D.JOINTS_LEFT["wrist"], sign)) + Vector((0.0, 0.0, -0.03)), 0.007))
        em.append((f"wing_fore.{side}", Vector(D.BONES[f"wing_fore.{side}"].tail) + Vector((0.0, -0.045, 0.075)), 0.006))
        em.append((f"wing_finger_3.{side}", Vector(D.BONES[f"wing_finger_3.{side}"].tail), 0.007))
        em.append(("head", Vector(D.SKULL_CENTER) + Vector((0.045 * sign, -0.11, 0.0)), 0.006))
    em.append(("jaw", Vector(D.JAW[1]) + Vector((0.0, -0.01, -0.03)), 0.009))
    em.append(("jaw", Vector(D.JAW[1]) + Vector((0.03, 0.02, -0.02)), 0.007))
    em.append(("head", Vector(D.SKULL_CENTER) + Vector((0.0, -0.13, -0.035)), 0.007))
    em.append(("head", Vector(D.SKULL_CENTER) + Vector((0.05, -0.1, 0.02)), 0.006))
    em.append(("head", Vector(D.SKULL_CENTER) + Vector((-0.02, -0.05, 0.10)), 0.007))
    em.append(("upper_arm.R", Vector(D.mirrored(D.JOINTS_LEFT["shoulder"], -1)) + Vector((-0.06, -0.06, -0.06)), 0.008))
    em.append(("chest", Vector((0.0, -0.16, 1.25)), 0.008))
    return em


def build_goo() -> None:
    """L.build_goo, with this cut's emitters and strands (forearm, jaw, the left claw)."""
    L.drip_emitters = drip_emitters
    src_strands = (("forearm.R", F_BREACH + 2, 0.012, 0.34), ("jaw", F_CROWN + 6, 0.010, 0.42), ("claw_1_c.L", F_TOP - 22, 0.006, 0.30), ("hand.L", F_TOP - 18, 0.008, 0.28))
    real_strand = L.build_strand
    calls = []

    def strand(coll, mat, emitters, tracks, bone, start, radius, snap_len):
        calls.append(bone)
        return None

    # Let L.build_goo make the drips (its strands are stubbed), then add this cut's strands.
    L.build_strand = strand
    try:
        L.build_goo("cg")
    finally:
        L.build_strand = real_strand
    coll = bpy.data.collections["DarkMatter"]
    mat = bpy.data.materials["dark_matter_cg"]
    emitters = drip_emitters()
    tracks = L.emitter_tracks(emitters)
    for name, start, radius, snap in src_strands:
        real_strand(coll, mat, emitters, tracks, name, start, radius, snap)


# --------------------------------------------------------------------------------------
# Cameras: one per shot, bound to timeline markers
# --------------------------------------------------------------------------------------

def grip_frame():
    out = L.radial(L.GRIP_THETA)
    tangent = Vector((-out.y, out.x, 0.0))
    crest = Vector((LIP_C * out.x, WELL_Y + LIP_C * out.y, 0.0))
    return crest, out, tangent


def camera_plan() -> Dict[str, Dict[str, object]]:
    """Per shot: camera keys (frame, location), aim mode, lens keys, f-stop."""
    crest, out, tangent = grip_frame()
    up = Vector((0.0, 0.0, 1.0))
    # Shot 3 sits outside the lip, three-quarter on to its outer face: it starts high
    # enough to see the breach over the crest and cranes down with the slam, so the
    # talons land curling down the face toward the lens.
    s3_cam = ((83, tuple(crest + out * 0.62 + tangent * 0.38 + up * 0.30)),
              (118, tuple(crest + out * 0.50 + tangent * 0.30 + up * 0.14)),
              (136, tuple(crest + out * 0.45 + tangent * 0.27 + up * 0.125)))
    s3_aim = ((83, tuple(crest - out * 0.22 + up * 0.18)), (110, tuple(crest - out * 0.06 + up * 0.11)),
              (120, tuple(crest + out * 0.02 + up * 0.03)), (136, tuple(crest + out * 0.02 + up * 0.025)))
    return {
        "1": {"cam": ((1, (0.95, -4.35, 1.55)), (52, (0.95, -4.35, 1.55))), "aim": ("fixed", (0.0, 0.15, -0.12)), "lens": ((1, 30.0),), "fstop": 8.0, "focus": ("point", (0.0, 0.0, 0.0))},
        # Shot 2 cuts in on the wide's axis, from just outside the near lip: the crest is a
        # dark band along the bottom, the pool and its dying rings fill the frame.
        "2": {"cam": ((53, (-0.19, -1.10, 0.34)), (82, (-0.195, -1.065, 0.325))), "aim": ("fixed", (-0.24, -0.50, -0.03)), "lens": ((53, 38.0), (82, 40.0)), "fstop": 4.0, "focus": ("point", (-0.24, -0.555, -0.03))},
        "3": {"cam": s3_cam, "aim": ("keys", s3_aim), "lens": ((83, 38.0), (136, 42.0)), "fstop": 3.2, "focus": ("claw", None)},
        "4": {"cam": ((137, (0.34, -1.36, 0.10)), (184, (0.30, -1.30, 0.13))), "aim": ("skull", (0.0, 0.0, -0.17), 0.5, 0.20), "lens": ((137, 30.0), (184, 31.0)), "fstop": 3.5, "focus": ("eyes", None)},
        # Shot 5: three-quarter rear on the same side as shots 4 and 6, so the cut into the
        # front close-up keeps screen direction.
        "5": {"cam": ((185, (1.30, 0.42, 0.10)), (224, (1.24, 0.36, 0.16))), "aim": ("skull", (-0.08, 0.22, 0.10), 0.4), "lens": ((185, 40.0), (224, 41.0)), "fstop": 4.0, "focus": ("eyes", None)},
        "6": {"cam": ((225, (0.035, -1.62, 0.40)), (270, (0.02, -1.22, 0.43))), "aim": ("eyes", (0.0, 0.0, -0.035), 0.2), "lens": ((225, 55.0), (270, 58.0)), "fstop": 2.4, "focus": ("eyes", None)},
    }


def track_cam(keys, frame: float) -> Vector:
    """Piecewise between keys, each leg mostly linear and eased at its ends."""
    if len(keys) == 1 or frame <= keys[0][0]:
        return Vector(keys[0][1])
    if frame >= keys[-1][0]:
        return Vector(keys[-1][1])
    i = max(k for k in range(len(keys) - 1) if keys[k][0] <= frame)
    (f0, a), (f1, b) = keys[i], keys[i + 1]
    x = max(0.0, min(1.0, (frame - f0) / max(1.0, f1 - f0)))
    e = x * x * (3.0 - 2.0 * x) * 0.6 + x * 0.4
    return Vector(a).lerp(Vector(b), e)


def track_lens(keys, frame: float) -> float:
    if len(keys) == 1:
        return keys[0][1]
    x = max(0.0, min(1.0, (frame - keys[0][0]) / max(1.0, keys[-1][0] - keys[0][0])))
    return lerp(keys[0][1], keys[-1][1], x)


def stare_camera() -> Vector:
    plan = camera_plan()["6"]
    return track_cam(plan["cam"], F_EYES + 4)


def build_cameras() -> Dict[str, object]:
    """Cameras are keyed after the bake: aims that follow the skull read the baked
    performance, smoothed so the operator lags the action a little."""
    sc = bpy.context.scene
    plan = camera_plan()
    cams = {}
    eyes_track: Dict[int, Vector] = {}
    claw_track: Dict[int, Vector] = {}
    for f in range(1, PICTURE_END + 3):
        sc.frame_set(f)
        eyes_track[f] = L.eye_midpoint()
        claw_track[f] = world_of("claw_2_b.R", claw_centre(2, "R", 0.70))
    for shot in SHOTS:
        sid, first, last = shot[0], shot[1], shot[2]
        p = plan[sid]
        data = bpy.data.cameras.new(f"Cam_{sid}")
        data.sensor_width, data.sensor_fit = 36.0, "HORIZONTAL"
        data.clip_start, data.clip_end = 0.01, 80.0
        data.dof.use_dof = True
        data.dof.aperture_fstop = p["fstop"]
        data.dof.aperture_blades = 7
        cam = bpy.data.objects.new(f"Cam_{sid}", data)
        sc.collection.objects.link(cam)
        aim = bpy.data.objects.new(f"Cam_{sid}_aim", None)
        sc.collection.objects.link(aim)
        track = cam.constraints.new("TRACK_TO")
        track.target, track.track_axis, track.up_axis = aim, "TRACK_NEGATIVE_Z", "UP_Y"
        mode = p["aim"][0]
        follow = None
        lo, hi = max(1, first - 2), min(PICTURE_END + 2, last + 2)
        for f in range(lo, hi + 1):
            loc = track_cam(p["cam"], f)
            if mode == "fixed":
                at = Vector(p["aim"][1])
            elif mode == "keys":
                at = track_cam(p["aim"][1], f)
            else:
                src = eyes_track[min(max(f, 1), PICTURE_END + 2)] + Vector(p["aim"][1])
                if len(p["aim"]) > 3:
                    src.z = max(src.z, p["aim"][3])
                rate = p["aim"][2]
                follow = src.copy() if follow is None else follow.lerp(src, rate)
                at = follow
            if sid != "1":
                # Operator breath: tiny, slow, never on the locked-off wide.
                loc = loc + Vector((0.0025 * math.sin(f * 0.07 + 0.4), 0.0, 0.0018 * math.sin(f * 0.051 + 1.3)))
            cam.location, aim.location = loc, at
            data.lens = track_lens(p["lens"], f)
            cam.keyframe_insert("location", frame=f)
            aim.keyframe_insert("location", frame=f)
            data.keyframe_insert("lens", frame=f)
            focus_mode, point = p["focus"]
            target = Vector(point) if focus_mode == "point" else (claw_track[f] if focus_mode == "claw" else eyes_track[f])
            data.dof.focus_distance = max(0.05, (target - loc).length)
            data.dof.keyframe_insert("focus_distance", frame=f)
        marker = sc.timeline_markers.new(f"shot_{sid}", frame=first)
        marker.camera = cam
        cams[sid] = cam
    sc.camera = cams["1"]
    return cams


# --------------------------------------------------------------------------------------
# Render settings
# --------------------------------------------------------------------------------------


def setup_render(res: int, samples: Optional[int]) -> None:
    L.setup_render("cg", 100, samples)
    sc = bpy.context.scene
    sc.render.resolution_x, sc.render.resolution_y = 1280, 720
    sc.render.resolution_percentage = res
    sc.frame_start, sc.frame_end = 1, PICTURE_END
    ee = sc.eevee
    ee.taa_render_samples = samples or 24
    ee.motion_blur_steps = 2
    ee.volumetric_tile_size = "8"
    ee.volumetric_samples = 48
    sc.render.motion_blur_position = "START"   # never sample across a cut
    key_exposure(0.0)


# Per-shot exposure: the insert sits right over the glowing pool; the rear shot looks
# across it.
SHOT_EXPOSURE = {"1": 0.10, "2": -0.55, "3": 0.15, "4": 0.30, "5": -0.05, "6": 0.25}


def key_exposure(offset: float) -> None:
    sc = bpy.context.scene
    for shot in SHOTS:
        sc.view_settings.exposure = SHOT_EXPOSURE[shot[0]] + offset
        sc.keyframe_insert("view_settings.exposure", frame=shot[1])
    for fc in L.G_fcurves(sc):
        if fc.data_path == "view_settings.exposure":
            for kp in fc.keyframe_points:
                kp.interpolation = "CONSTANT"


# --------------------------------------------------------------------------------------
# Build
# --------------------------------------------------------------------------------------


RIPPLE_GAIN = 30.0


def liquid_pool(pool) -> None:
    """The look test's pool is pure emission, so at a grazing angle its rings vanish into
    the glow. Double the ripple crests' brightening and add a clear liquid gloss: the rings
    now also bend the Well's reflected light."""
    nt = pool.data.materials[0].node_tree
    for n in nt.nodes:
        if n.bl_idname == "ShaderNodeMath" and n.operation == "MULTIPLY" and n.inputs[0].is_linked and abs(n.inputs[1].default_value - 6.0) < 1e-6:
            n.inputs[1].default_value = RIPPLE_GAIN
    em = next(n for n in nt.nodes if n.bl_idname == "ShaderNodeEmission")
    out = next(n for n in nt.nodes if n.bl_idname == "ShaderNodeOutputMaterial")
    gloss = nt.nodes.new("ShaderNodeBsdfAnisotropic")
    gloss.inputs["Roughness"].default_value = 0.035
    gloss.inputs["Color"].default_value = (0.42, 0.40, 0.50, 1.0)
    add = nt.nodes.new("ShaderNodeAddShader")
    nt.links.new(em.outputs[0], add.inputs[0])
    nt.links.new(gloss.outputs[0], add.inputs[1])
    nt.links.new(add.outputs[0], out.inputs["Surface"])


KICKER_W = 0.0   # off: in Cycles its mirror reflection read as a flat blob, not as ripples


def insert_light(pool) -> None:
    """Shot 2: the pool's glow sinks as the Well stills (and swells back with the breach),
    and a soft kicker sits where its mirror image falls in the insert, so the dying rings
    break up a reflected highlight. The kicker is on for shot 2 only."""
    first, last = SHOTS[1][1], SHOTS[1][2]
    for fc in L.G_fcurves(pool):
        if fc.data_path == '["settle"]':
            fc.keyframe_points.clear()
    for frame, value in ((1, 1.55), (18, 1.25), (F_SETTLED, 1.0), (first, 0.62), (F_BREACH - 2, 0.62), (F_BREACH + 4, 1.06), (F_BREACH + 30, 1.0),
                         (F_EYES - 1, 1.0), (F_EYES + 2, 0.86), (PICTURE_END, 0.84)):
        pool["settle"] = value
        pool.keyframe_insert('["settle"]', frame=frame)
    if KICKER_W <= 0.0:
        return
    coll = bpy.data.collections["Lights"]
    kick = L.add_light("L_insert_kicker", "AREA", (-0.36, 0.80, 0.78), 0.0, (0.86, 0.84, 1.0), size=1.2, target=(-0.24, -0.50, -0.03), collection=coll, volume=0.0)
    for frame, value in ((first - 1, 0.0), (first, KICKER_W), (last, KICKER_W), (last + 1, 0.0)):
        kick.data.energy = value
        kick.data.keyframe_insert("energy", frame=frame)
    for fc in L.G_fcurves(kick.data):
        for kp in fc.keyframe_points:
            kp.interpolation = "CONSTANT"


def build_scene(res: int = 100, samples: Optional[int] = None) -> Dict[str, object]:
    global D, G, S
    t0 = time.time()
    patch_lookdev_timing()
    L.load_duelist()
    D, G, S = L.D, L.G, L.S
    G.clear_scene()
    for coll in list(bpy.data.collections):
        bpy.data.collections.remove(coll)
    build_hollow()
    crest = L.grip_crest()
    ripples = [
        # The Well still settling from the fall that ended the Rite: rings dying away.
        (-34, 0.30, -0.05, 0.020), (-16, -0.42, 0.35, 0.016), (2, 0.12, -0.40, 0.012),
        (18, -0.25, -0.10, 0.008), (36, -0.08, -0.48, 0.022), (50, -0.36, -0.44, 0.016), (61, -0.16, -0.64, 0.009),
        (F_DIMPLE, -0.24, -0.555, -0.0035),
        (F_BREACH - 2, -0.24, -0.56, 0.012),
        (F_GRIP + 2, crest.x + 0.03, crest.y + 0.10, 0.006),
        (F_CROWN - 2, -0.02, -0.66, 0.016),
        (F_CROWN + 20, 0.0, -0.45, 0.010),
    ]
    well = L.build_well("cg", ripples)
    liquid_pool(well["pool"])
    lights = build_lights()
    insert_light(well["pool"])
    perf = build_performance(stare_camera())
    cams = build_cameras()
    key_heat(lights)
    build_goo()
    L.build_mist("cg")
    # The insert grazes the pool from inside the densest mist: clear it for that shot.
    mist = bpy.data.objects["mist_volume"]
    for frame, hidden in ((1, False), (SHOTS[1][1], True), (SHOTS[2][1], False)):
        mist.hide_render = hidden
        mist.keyframe_insert("hide_render", frame=frame)
    setup_render(res, samples)
    well["pool"].visible_shadow = False
    print(f"BUILD {time.time() - t0:.1f}s")
    return {"well": well, "lights": lights, "cams": cams, **perf}


def render_frame(path: Path, frame: int) -> float:
    sc = bpy.context.scene
    sc.frame_set(frame)
    sc.camera = bpy.data.objects[f"Cam_{shot_for(frame)[0]}"]
    path.parent.mkdir(parents=True, exist_ok=True)
    sc.render.filepath = str(path)
    t = time.time()
    bpy.ops.render.render(write_still=True)
    return time.time() - t


def render_cycles_stills(out: Path, samples: Optional[int], frames=None) -> None:
    cycles_settings(samples)
    times = {}
    for frame, name in (frames or CYCLES_STILLS):
        t = render_frame(out / f"look_{frame:04d}_{name}.png", frame)
        times[name] = t
        print(f"CYCLES {name} f{frame} {t:.1f}s", flush=True)
    (out / "cycles_times.txt").write_text("".join(f"{k} {v:.1f}s\n" for k, v in times.items()))


CYCLES_RES = [100]   # --res overrides it for quick local Cycles tests


def cycles_settings(samples: Optional[int]) -> None:
    sc = bpy.context.scene
    sc.render.engine = "CYCLES"
    cy = sc.cycles
    cy.device = "GPU"
    cy.samples = samples or 64
    cy.use_adaptive_sampling = True
    cy.adaptive_threshold = 0.025
    cy.use_denoising = True
    cy.denoiser = "OPENIMAGEDENOISE"
    try:
        cy.denoising_use_gpu = True
    except AttributeError:
        pass
    cy.max_bounces, cy.diffuse_bounces, cy.glossy_bounces = 6, 3, 3
    cy.transmission_bounces, cy.volume_bounces, cy.transparent_max_bounces = 4, 0, 12
    cy.caustics_reflective = cy.caustics_refractive = False
    cy.volume_step_rate = 3.0
    cy.use_animated_seed = True
    sc.render.use_motion_blur = True
    sc.render.motion_blur_shutter = 0.5
    sc.render.motion_blur_position = "START"
    sc.render.resolution_x, sc.render.resolution_y = 1920, 1080
    sc.render.resolution_percentage = CYCLES_RES[0]
    for fc in L.G_fcurves(sc):
        if fc.data_path == "view_settings.exposure":
            for kp in fc.keyframe_points:
                kp.co.y -= 0.15   # Cycles also lights the Hollow from the Well's emission


def render_cycles_frames(out: Path, lo: int, hi: int, samples: Optional[int]) -> None:
    """Final frames in Cycles (the desktop GPU through desk_render.sh), into out/frames."""
    cycles_settings(samples)
    times = []
    for frame in range(lo, hi + 1):
        times.append(render_frame(out / "frames" / f"{frame:04d}.png", frame))
        print(f"CYCLES FRAME {frame} {times[-1]:.1f}s", flush=True)
    (out / f"cycles_frames_{lo:04d}_{hi:04d}.txt").write_text(f"{lo}-{hi} mean {sum(times) / len(times):.1f}s total {sum(times):.0f}s\n")
    print(f"CYCLES FRAMES {lo}-{hi} mean {sum(times) / len(times):.1f}s/frame total {sum(times):.0f}s", flush=True)


def check(out: Path) -> None:
    """L.check_interpenetration over this cut: every other frame from the breach, or
    over --check-frames (the caller narrows L's range)."""
    L.check_interpenetration(out)


# --------------------------------------------------------------------------------------
# Sound bed (the game's SFX only), re-timed to the cut, and encoding
# --------------------------------------------------------------------------------------

AUDIO_RATE = 48000


def sound_bed(path: Path) -> Path:
    import aud
    import numpy as np

    sfx_dir = L.SFX_DIR

    def sfx(name: str):
        return aud.Sound(str(sfx_dir / f"{name}.mp3")).resample(AUDIO_RATE, True).rechannel(aud.CHANNELS_STEREO)

    sec = lambda frame: (frame - 1) / FPS
    cut = PICTURE_END / FPS
    total = (PICTURE_END + BLACK_FRAMES) / FPS
    bed = np.zeros((int(round(total * AUDIO_RATE)), 2), dtype=np.float32)

    def render_layer(make):
        """aud's filters occasionally go unstable on a read (NaNs or huge values): rebuild
        the layer from scratch until it comes out clean."""
        for attempt in range(6):
            data = make().resample(AUDIO_RATE, True).rechannel(aud.CHANNELS_STEREO).data().astype(np.float32)
            bad = int((~np.isfinite(data)).sum() + (np.abs(np.nan_to_num(data)) > 1.2).sum())
            if not bad:
                return data, attempt
        print(f"LAYER still unstable after 6 reads ({bad} bad samples): zeroing them")
        data = np.nan_to_num(data, nan=0.0, posinf=0.0, neginf=0.0)
        data[np.abs(data) > 1.2] = 0.0
        return data, attempt

    def place(make, at: float, gain_env=None) -> None:
        data, attempt = render_layer(make)
        print(f"LAYER at {at:5.2f}s peak {float(np.abs(data).max()):.3f}" + (f" (clean on read {attempt + 1})" if attempt else ""))
        start = int(round(at * AUDIO_RATE))
        if start < 0:
            data, start = data[-start:], 0
        end = min(len(bed), start + len(data), int(round(cut * AUDIO_RATE)))
        if end > start:
            chunk = data[: end - start]
            if gain_env is not None:
                t = (np.arange(start, end) / AUDIO_RATE).astype(np.float32)
                chunk = chunk * gain_env(t)[:, None]
            bed[start:end] += chunk

    def ramp(points):
        xs = np.array([p[0] for p in points], dtype=np.float32)
        ys = np.array([p[1] for p in points], dtype=np.float32)
        return lambda t: np.interp(t, xs, ys).astype(np.float32)

    amb = lambda: sfx("vortex_ambience_1").lowpass(2200.0, 0.7)
    amb_len = sfx("vortex_ambience_1").length / AUDIO_RATE
    # The Well's ambience sinks through the wide and the insert to near silence...
    amb_env = ramp([(0.0, 0.0), (0.25, 0.62), (sec(40), 0.38), (sec(70), 0.06), (sec(82), 0.02), (sec(F_BREACH), 0.03), (sec(F_CROWN), 0.10), (sec(F_EYES - 6), 0.20), (cut, 0.16)])
    for k in range(4):  # loop the ambience under the whole cut
        place(amb, k * amb_len, amb_env)
    # ...and a deep, slowed layer swells back as it rises, under the hit.
    deep = lambda: sfx("vortex_ambience_1").lowpass(900.0, 0.7).pitch(0.55)
    place(deep, sec(F_CROWN - 10), ramp([(0.0, 0.0), (sec(F_CROWN - 10), 0.0), (sec(F_TOP), 0.20), (sec(F_EYES - 2), 0.34), (sec(F_EYES + 10), 0.22), (cut, 0.2)]))
    # Shot 3: the claw breaks the light (a slowed, dulled wet catch), slams and wraps.
    place(lambda: sfx("reel_catch_2").lowpass(6000.0, 0.7).pitch(0.55).volume(0.30), sec(F_BREACH) - 0.02)
    place(lambda: sfx("hollow_bone_2").lowpass(8000.0, 0.7).pitch(0.62).volume(0.42), sec(F_GRIP) - 0.071 / 0.62)
    place(lambda: sfx("hollow_bone_1").lowpass(8000.0, 0.7).pitch(0.50).volume(0.26), sec(F_GRIP + 4) - 0.031 / 0.50)
    # Shot 4: the skull breaks the surface: a low swell from the Well.
    place(lambda: sfx("well_fall_1").lowpass(700.0, 0.7).pitch(0.6).volume(0.20), sec(F_CROWN) - 0.25)
    # Shot 5: the wings sweep up and lock into the cloak.
    place(lambda: sfx("launch_swing_2").lowpass(2400.0, 0.7).pitch(0.42).volume(0.30), sec(F_WINGS + 6))
    place(lambda: sfx("hollow_bone_3").lowpass(8000.0, 0.7).pitch(0.48).volume(0.26), sec(F_CLOAK) - 0.03)
    # Shot 6: the jaw creaks open; the low hit, the swell and the ember on the flare.
    place(lambda: sfx("hollow_bone_1").lowpass(6000.0, 0.7).pitch(0.40).volume(0.22), sec(F_JAW + 2))
    place(lambda: sfx("dunk_slam_2").lowpass(1400.0, 0.8).pitch(0.5).volume(1.0), sec(F_EYES) - 0.004)
    place(lambda: sfx("well_fall_2").lowpass(540.0, 0.7).pitch(0.7).volume(0.12), sec(F_EYES) - 0.73 / 0.7)
    place(lambda: sfx("hollow_ember_3").pitch(0.85).volume(0.55), sec(F_EYES) - 0.008 / 0.85)
    # Smash to black: everything stops on the cut (a 10 ms fade avoids a click).
    c = int(round(cut * AUDIO_RATE))
    fade = int(0.01 * AUDIO_RATE)
    bed[c - fade:c] *= np.linspace(1.0, 0.0, fade, dtype=np.float32)[:, None]
    bed[c:] = 0.0
    peak = float(np.abs(bed).max()) or 1.0
    gain = 10 ** (-1.5 / 20.0) / peak
    bed *= gain
    path.parent.mkdir(parents=True, exist_ok=True)
    aud.Sound.buffer(bed, AUDIO_RATE).write(str(path), rate=AUDIO_RATE, channels=aud.CHANNELS_STEREO, format=aud.FORMAT_S16, container=aud.CONTAINER_WAV, codec=aud.CODEC_PCM)
    print(f"AUDIO {path} peak-gain {20 * math.log10(gain):+.1f} dB")
    if MUSIC["path"]:
        return mix_score(bed, path.with_name(path.stem.replace("_bed", "") + "_mix.wav"))
    return path


# The score (2026-12-09): the Hollow runs 96.0-108.0 s in it, a dark boss theme with a
# heartbeat pulse, a big hit at about 106.3 s (the eyes flare) and the logo hit at 108.0 s.
MUSIC = {"path": None, "start": 96.0, "end": 108.0}
MUSIC_GAIN = 0.40    # the score under the sound design
SFX_GAIN = 1.0


def score_onset(data, rate: int, lo: float, hi: float) -> float:
    """Time (s, in the file) of the strongest energy rise between lo and hi."""
    import numpy as np

    hop = int(0.005 * rate)
    seg = data[int(lo * rate): int(hi * rate)].mean(axis=1)
    frames = len(seg) // hop
    energy = np.array([float(np.sqrt(np.mean(seg[i * hop:(i + 1) * hop] ** 2))) for i in range(frames)])
    smooth_e = np.convolve(energy, np.ones(3) / 3.0, mode="same")
    rise = np.diff(smooth_e, prepend=smooth_e[0])
    return lo + int(np.argmax(rise)) * hop / rate


def mix_score(bed, path: Path) -> Path:
    """Lay the score's Hollow section under the sound bed. It runs from the first frame
    to the logo hit (108.0 s in the score), carrying on under the black after the
    picture cuts; the sound design is kept as it is."""
    import aud
    import numpy as np

    data = aud.Sound(str(MUSIC["path"])).resample(AUDIO_RATE, True).rechannel(aud.CHANNELS_STEREO).data().astype(np.float32)
    data = np.clip(np.nan_to_num(data, nan=0.0, posinf=0.0, neginf=0.0), -1.5, 1.5)
    start, end = MUSIC["start"], MUSIC["end"]
    hit = score_onset(data, AUDIO_RATE, start + 10.0, start + 10.8)
    eyes = start + (F_EYES - 1) / FPS
    print(f"SCORE hit at {hit:.3f}s; eyes flare (frame {F_EYES}) at {eyes:.3f}s; offset {1000 * (eyes - hit):+.0f} ms (positive: the flare is late)")
    section = data[int(start * AUDIO_RATE): int(end * AUDIO_RATE)].copy()
    fade = int(0.012 * AUDIO_RATE)
    section[-fade:] *= np.linspace(1.0, 0.0, fade, dtype=np.float32)[:, None]
    music = np.zeros_like(bed)
    n = min(len(music), len(section))
    music[:n] = section[:n]
    music *= 10 ** (-3.0 / 20.0) / (float(np.abs(music).max()) or 1.0)
    mix = MUSIC_GAIN * music + SFX_GAIN * bed
    peak = float(np.abs(mix).max()) or 1.0
    gain = min(1.0, 10 ** (-1.0 / 20.0) / peak)
    mix *= gain

    def rms_db(x):
        return 20 * math.log10(float(np.sqrt(np.mean(x ** 2))) + 1e-9)

    for label, a, b in (("wide+insert", 0, 82), ("claw", 83, 136), ("rise", 137, 184), ("wings", 185, 224), ("eyes", 225, 270)):
        lo, hi = int(max(0, a - 1) / FPS * AUDIO_RATE), int(b / FPS * AUDIO_RATE)
        print(f"MIX {label:12s} music {rms_db(MUSIC_GAIN * music[lo:hi] * gain):6.1f} dB  sfx {rms_db(SFX_GAIN * bed[lo:hi] * gain):6.1f} dB")
    aud.Sound.buffer(mix, AUDIO_RATE).write(str(path), rate=AUDIO_RATE, channels=aud.CHANNELS_STEREO, format=aud.FORMAT_S16, container=aud.CONTAINER_WAV, codec=aud.CODEC_PCM)
    print(f"AUDIO {path} (score {start:.1f}-{end:.1f}s under the sound design) mix gain {20 * math.log10(gain):+.1f} dB")
    return path


def encode(frames_dir: Path, audio: Path, target: Path, share: bool) -> None:
    sc = bpy.data.scenes.new(f"encode_{target.stem}")
    sc.render.fps = FPS
    sc.frame_start, sc.frame_end = 1, PICTURE_END + BLACK_FRAMES
    sc.render.resolution_x, sc.render.resolution_y = (1280, 720) if share else (1920, 1080)
    sc.render.resolution_percentage = 100
    sc.view_settings.view_transform = "Standard"
    se = sc.sequence_editor_create()
    files = sorted(frames_dir.glob("*.png"))[:PICTURE_END]
    if len(files) < PICTURE_END:
        raise SystemExit(f"{frames_dir} has {len(files)} frames, expected {PICTURE_END}")
    try:
        img = se.strips.new_image("picture", str(files[0]), 1, 1, fit_method="FIT")
    except TypeError:
        img = se.strips.new_image("picture", str(files[0]), 1, 1)
    for f in files[1:]:
        img.elements.append(f.name)
    for filt in ("BICUBIC", "BILINEAR"):
        try:
            img.transform.filter = filt
            break
        except TypeError:
            continue
    black = se.strips.new_effect("black", "COLOR", 2, PICTURE_END + 1, length=BLACK_FRAMES)
    black.color = (0.0, 0.0, 0.0)
    se.strips.new_sound("bed", str(audio), 3, 1)
    r = sc.render
    try:
        r.image_settings.media_type = "VIDEO"
    except (AttributeError, TypeError):
        pass
    r.image_settings.file_format = "FFMPEG"
    ff = r.ffmpeg
    ff.format, ff.codec = "MPEG4", "H264"
    ff.constant_rate_factor = "CUSTOM"
    ff.custom_constant_rate_factor = 28 if share else 15
    ff.ffmpeg_preset = "GOOD" if share else "BEST"
    ff.gopsize = FPS
    ff.audio_codec, ff.audio_bitrate, ff.audio_channels, ff.audio_mixrate = "AAC", (128 if share else 320), "STEREO", AUDIO_RATE
    r.use_sequencer, r.use_compositing = True, False
    target.parent.mkdir(parents=True, exist_ok=True)
    r.filepath = str(target)
    t = time.time()
    bpy.ops.render.render(animation=True, scene=sc.name)
    for candidate in sorted(target.parent.glob(target.stem + "*")):
        if candidate != target and candidate.suffix == ".mp4":
            candidate.rename(target)
    print(f"ENCODED {target} {time.time() - t:.0f}s")


def encode_all(out: Path, render: Path, tag: str) -> None:
    audio = sound_bed(out / "audio" / "hollow_v2_bed.wav")
    frames = render / "frames"
    encode(frames, audio, out / f"hollow_v2_{tag}_review_1080p.mp4", share=False)
    encode(frames, audio, out / f"hollow_v2_{tag}_share_720p.mp4", share=True)


# --------------------------------------------------------------------------------------
# Contact sheet (plain Python + Pillow)
# --------------------------------------------------------------------------------------

SHEET_FRAMES = (30, 76, 128, 172, 214, 256)


def make_sheets(out: Path, render: Path, tag: str = "animatic") -> None:
    from PIL import Image, ImageDraw, ImageFont

    def font(size):
        for name in ("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", "/usr/share/fonts/TTF/DejaVuSans.ttf"):
            if Path(name).exists():
                return ImageFont.truetype(name, size)
        return ImageFont.load_default()

    frames = render / "frames"
    w, h = 640, 360
    sheet = Image.new("RGB", (3 * w + 4 * 8, 2 * h + 3 * 8 + 40), (12, 10, 16))
    draw = ImageDraw.Draw(sheet)
    draw.text((10, 8), "The Hollow returns v2: one frame per shot  (24 fps, frame / shot)", fill=(220, 210, 240), font=font(22))
    for i, frame in enumerate(SHEET_FRAMES):
        src = frames / f"{frame:04d}.png"
        if not src.exists():
            continue
        im = Image.open(src).convert("RGB").resize((w, h), Image.LANCZOS)
        x, y = 8 + (i % 3) * (w + 8), 40 + 8 + (i // 3) * (h + 8)
        sheet.paste(im, (x, y))
        sid = next(s[0] for s in SHOTS if s[1] <= frame <= s[2])
        draw.text((x + 8, y + 6), f"{frame}  {(frame - 1) / FPS:4.1f}s  shot {sid}", fill=(255, 230, 120), font=font(18))
    sheet.save(out / f"contact_hollow_v2_{tag}.png")
    print("SHEET", out / f"contact_hollow_v2_{tag}.png")


# --------------------------------------------------------------------------------------


def main() -> None:
    opts = parse_args(sys.argv)
    out = Path(opts["out"])
    render = Path(opts["render_dir"])
    if opts["sheets"]:
        make_sheets(out, render, str(opts["tag"]))
        return
    if opts["encode"]:
        if opts["music"]:
            MUSIC["path"], MUSIC["start"] = opts["music"], float(opts["music_start"])
            MUSIC["end"] = MUSIC["start"] + 12.0
        encode_all(out, render, str(opts["tag"]))
        return
    CYCLES_RES[0] = int(opts["res"])
    build_scene(int(opts["res"]), opts["samples"])
    if opts["threads"]:
        bpy.context.scene.render.threads_mode = "FIXED"
        bpy.context.scene.render.threads = int(opts["threads"])
    if opts["check"] or opts["check_frames"]:
        if opts["check_frames"]:
            L.F_BREACH, L.PICTURE_END = opts["check_frames"][0] + 4, opts["check_frames"][1]
        check(out)
        L.PICTURE_END = PICTURE_END
    if opts["stills"]:
        times = [render_frame(render / "stills" / f"f{f:04d}.png", f) for f in (opts["stills_frames"] or KEY_STILLS)]
        print(f"STILLS mean {sum(times) / len(times):.2f}s/frame", flush=True)
    if opts["frames"]:
        lo, hi = opts["frames"]
        times = []
        for frame in range(lo, hi + 1):
            times.append(render_frame(render / "frames" / f"{frame:04d}.png", frame))
            if frame % 12 == 0:
                print(f"FRAME {frame} {times[-1]:.2f}s", flush=True)
        print(f"FRAMES {lo}-{hi} mean {sum(times) / len(times):.2f}s/frame total {sum(times):.0f}s", flush=True)
    if opts["cycles_frames"]:
        render_cycles_frames(out, opts["cycles_frames"][0], opts["cycles_frames"][1], opts["samples"])
    if opts["cycles_stills"]:
        frames = None
        if opts["stills_frames"]:
            frames = tuple((f, f"f{f}") for f in opts["stills_frames"])
        render_cycles_stills(out, opts["samples"], frames)
    if opts["save_blend"]:
        bpy.context.scene.frame_set(F_EYES + 6)
        bpy.ops.wm.save_as_mainfile(filepath=str(BLEND_PATH), compress=True)


if __name__ == "__main__":
    if bpy is None:
        o = parse_args(sys.argv)
        make_sheets(Path(o["out"]), Path(o["render_dir"]), str(o["tag"]))
    else:
        main()
