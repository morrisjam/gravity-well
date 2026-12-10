"""Shared builders for the RITE agent's beats of the opening (layout phase).

Used by opening_coldopen.py (beat 0), opening_rite.py (beat 4) and opening_logo.py (beat 6);
opening_rite_edit.py cuts the three into one animatic with a temp sound bed.

  * The Well is the approved Hollow look test's own builder (opening_hollow_lookdev.py,
    imported as a module, nothing in it changed), scaled up from its 2 m pool to the
    fighters' arena: a bright throat about 30 m across inside a funnel of swirl bands.
  * Vanguard is vanguard_model_v2.py executed without its main() call: the game's rig,
    parts and pose library, with cinematic CG materials swapped in here.
  * Pilots come from pilots/gw_pilots.py (the real pilot_<id>.blend when it exists, else
    its proxy mannequin).
  * Shots are a list of (edit frames -> action time + camera). Everything animated is
    baked per edit frame, plus one half-frame sample at the end of every shot, so motion
    blur never smears across a cut even when the action rewinds or jumps.
"""

from __future__ import annotations

import importlib.util
import math
import random
import sys
import time
import types
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable, Dict, List, Optional, Sequence, Tuple

SCRIPT = Path(__file__).resolve()
CINE_DIR = SCRIPT.parent
BLENDER_DIR = CINE_DIR.parent
REPO = SCRIPT.parents[4]
ASSETS = REPO.parent / "gw-cine-assets"
SFX_DIR = REPO / "apps" / "game-web" / "public" / "assets" / "audio" / "sfx"
BRAND_DIR = REPO / "apps" / "game-web" / "public" / "assets" / "brand"
FONT_DIR = REPO / "apps" / "game-web" / "public" / "assets" / "fonts"
PILOT_DIR = CINE_DIR / "pilots"
OUT_ROOT = Path.home() / "gwrev-render" / "rite"   # bulky frames; deliverables go to /tmp/gwrev/opening/rite
DELIVER = Path("/tmp/gwrev/opening/rite")
FPS = 24

import bpy  # noqa: E402
from mathutils import Euler, Matrix, Quaternion, Vector  # noqa: E402

H = None   # opening_hollow_lookdev as a module
V = None   # vanguard_model_v2 as a module
G = None   # gw_rig_common
P = None   # gw_pilots


# --------------------------------------------------------------------------------------
# Arguments
# --------------------------------------------------------------------------------------


def parse_args(defaults: Dict[str, object]) -> Dict[str, object]:
    argv = sys.argv
    args = list(argv[argv.index("--") + 1:]) if "--" in argv else []
    opts: Dict[str, object] = {"out": None, "frames": None, "stills": None, "cycles_stills": False, "res": 100,
                               "samples": None, "save_blend": False, "threads": 0, "every": 1, "check": False}
    opts.update(defaults)
    i = 0
    while i < len(args):
        a = args[i]
        if a == "--out":
            i += 1
            opts["out"] = Path(args[i]).expanduser()
        elif a == "--frames":
            i += 1
            lo, _, hi = args[i].partition("-")
            opts["frames"] = (int(lo), int(hi or lo))
        elif a == "--stills":
            i += 1
            opts["stills"] = tuple(int(x) for x in args[i].split(",") if x)
        elif a == "--cycles-stills":
            opts["cycles_stills"] = True
        elif a == "--res":
            i += 1
            opts["res"] = int(args[i])
        elif a == "--samples":
            i += 1
            opts["samples"] = int(args[i])
        elif a == "--every":
            i += 1
            opts["every"] = int(args[i])
        elif a == "--threads":
            i += 1
            opts["threads"] = int(args[i])
        elif a == "--save-blend":
            opts["save_blend"] = True
        elif a == "--check":
            opts["check"] = True
        else:
            raise SystemExit(f"Unknown argument {a!r}")
        i += 1
    return opts


# --------------------------------------------------------------------------------------
# Small helpers
# --------------------------------------------------------------------------------------


def smooth(x: float) -> float:
    x = max(0.0, min(1.0, x))
    return x * x * (3.0 - 2.0 * x)


def smoother(x: float) -> float:
    x = max(0.0, min(1.0, x))
    return x * x * x * (x * (x * 6.0 - 15.0) + 10.0)


def ease_out(x: float, p: float = 3.0) -> float:
    x = max(0.0, min(1.0, x))
    return 1.0 - (1.0 - x) ** p


def ease_in(x: float, p: float = 3.0) -> float:
    x = max(0.0, min(1.0, x))
    return x ** p


def lerp(a, b, t):
    return a + (b - a) * t


def vlerp(a, b, t) -> Vector:
    return Vector(a).lerp(Vector(b), t)


def srgb(hex_color: str, scale: float = 1.0) -> Tuple[float, float, float, float]:
    value = hex_color.lstrip("#")
    out = []
    for i in (0, 2, 4):
        c = int(value[i:i + 2], 16) / 255.0
        out.append((c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4) * scale)
    return (out[0], out[1], out[2], 1.0)


def track(keys: Sequence[Tuple[float, Sequence[float]]], t: float) -> Tuple[float, ...]:
    """Monotone cubic (no overshoot) through (time, vector) keys; holds past the ends."""
    if t <= keys[0][0]:
        return tuple(keys[0][1])
    if t >= keys[-1][0]:
        return tuple(keys[-1][1])
    i = max(k for k in range(len(keys) - 1) if keys[k][0] <= t)
    (t1, p1), (t2, p2) = keys[i], keys[i + 1]
    t0, p0 = keys[i - 1] if i > 0 else (None, None)
    t3, p3 = keys[i + 2] if i + 2 < len(keys) else (None, None)
    x = (t - t1) / (t2 - t1)
    d = t2 - t1
    h00, h10, h01, h11 = 2 * x**3 - 3 * x**2 + 1, x**3 - 2 * x**2 + x, -2 * x**3 + 3 * x**2, x**3 - x**2

    def slope(va, vb, vc, ta, tb, tc):
        if va is None or vc is None:
            return 0.0
        s0, s1 = (vb - va) / (tb - ta), (vc - vb) / (tc - tb)
        if s0 * s1 <= 0.0:
            return 0.0
        s = 0.5 * (s0 + s1)
        return math.copysign(min(abs(s), 3.0 * min(abs(s0), abs(s1))), s)

    out = []
    for c in range(len(p1)):
        m1 = slope(p0[c] if p0 else None, p1[c], p2[c], t0, t1, t2)
        m2 = slope(p1[c], p2[c], p3[c] if p3 else None, t1, t2, t3)
        out.append(h00 * p1[c] + h10 * m1 * d + h01 * p2[c] + h11 * m2 * d)
    return tuple(out)


def link(obj, coll) -> None:
    for c in list(obj.users_collection):
        c.objects.unlink(obj)
    coll.objects.link(obj)


def new_collection(name: str, parent=None):
    coll = bpy.data.collections.new(name)
    (parent or bpy.context.scene.collection).children.link(coll)
    return coll


def look_quat(loc: Vector, target: Vector, roll_deg: float = 0.0) -> Quaternion:
    d = (Vector(target) - Vector(loc)).normalized()
    q = d.to_track_quat("-Z", "Y")
    if roll_deg:
        q = q @ Quaternion((0.0, 0.0, 1.0), math.radians(roll_deg))
    return q


def yaw_to(src: Vector, dst: Vector) -> float:
    """Yaw (degrees) that turns a -Y-facing character at src to face dst."""
    d = Vector(dst) - Vector(src)
    return math.degrees(math.atan2(d.x, -d.y))


# --------------------------------------------------------------------------------------
# Modules: the Hollow look test (for the Well), Vanguard, pilots
# --------------------------------------------------------------------------------------


def load_hollow():
    global H
    if H is None:
        spec = importlib.util.spec_from_file_location("opening_hollow_lookdev", CINE_DIR / "opening_hollow_lookdev.py")
        mod = importlib.util.module_from_spec(spec)
        sys.modules[spec.name] = mod
        spec.loader.exec_module(mod)
        # build_well() reads the Hollow's parts for the pool's meniscus; these scenes have none.
        mod.S = types.SimpleNamespace(parts=[], materials={}, prefix="RITE")
        H = mod
    return H


def load_vanguard():
    """Execute vanguard_model_v2.py without its trailing main() call."""
    global V, G
    if V is None:
        src = BLENDER_DIR / "vanguard_model_v2.py"
        text = src.read_text(encoding="utf-8")
        body, tail = text.rstrip().rsplit("\n", 1)
        if tail.strip() != "main()":
            raise SystemExit(f"{src.name} no longer ends with main(); update load_vanguard()")
        mod = types.ModuleType("vanguard_model_v2")
        mod.__file__ = str(src)
        sys.modules[mod.__name__] = mod
        exec(compile(body + "\n", str(src), "exec"), mod.__dict__)
        import gw_rig_common
        V, G = mod, gw_rig_common
    return V


VS = None  # void_seer_model_v1 as a module
STATES: Dict[str, Dict[str, object]] = {}


def save_state(name: str) -> None:
    """gw_rig_common keeps ONE character state (S) that every rig function reads. With two
    rigged characters in a scene, each one's state is saved after it is built and
    swapped back in (use_state) before anything poses, simulates or bakes it."""
    STATES[name] = dict(G.S.__dict__)


def use_state(name: str) -> None:
    G.S.__dict__.update(STATES[name])


def load_void_seer():
    """Execute void_seer_model_v1.py as a module (its main() is behind __name__, so
    importing builds nothing). Its module-level setup overwrites the shared state, so save
    any other character's state before calling this."""
    global VS
    if VS is None:
        src = BLENDER_DIR / "void_seer_model_v1.py"
        mod = types.ModuleType("void_seer_model_v1")
        mod.__file__ = str(src)
        sys.modules[mod.__name__] = mod
        exec(compile(src.read_text(encoding="utf-8"), str(src), "exec"), mod.__dict__)
        VS = mod
    return VS


def load_pilots():
    global P
    if P is None:
        sys.path.insert(0, str(PILOT_DIR))
        import gw_pilots
        P = gw_pilots
    return P


def clear_scene() -> None:
    for obj in list(bpy.data.objects):
        bpy.data.objects.remove(obj, do_unlink=True)
    for coll in list(bpy.data.collections):
        bpy.data.collections.remove(coll)
    for block in (bpy.data.meshes, bpy.data.materials, bpy.data.armatures, bpy.data.cameras, bpy.data.lights,
                  bpy.data.actions, bpy.data.curves, bpy.data.node_groups):
        for item in list(block):
            block.remove(item)


# --------------------------------------------------------------------------------------
# Materials
# --------------------------------------------------------------------------------------


def nb_material(name: str):
    h = load_hollow()
    return h.new_material(name)


def emissive(name: str, colour, strength: float, alpha: Optional[float] = None, keyable: bool = True):
    """Emission material; its strength (and alpha) live on Value nodes named 'strength'
    and 'alpha' so they can be keyed per frame."""
    mat, nb, out = nb_material(name)
    em = nb.node("ShaderNodeEmission")
    em.inputs["Color"].default_value = tuple(colour[:3]) + (1.0,)
    sv = nb.value(strength, "strength")
    nb.link(sv, em.inputs["Strength"])
    surface = em.outputs[0]
    if alpha is not None:
        av = nb.value(alpha, "alpha")
        tr = nb.node("ShaderNodeBsdfTransparent")
        mx = nb.node("ShaderNodeMixShader")
        nb.link(av, mx.inputs[0])
        nb.link(tr.outputs[0], mx.inputs[1])
        nb.link(surface, mx.inputs[2])
        surface = mx.outputs[0]
        mat.surface_render_method = "BLENDED"
    nb.link(surface, out.inputs["Surface"])
    return mat


def fresnel_glow(name: str, colour, strength: float, power: float = 2.0):
    """Soft glow shell: bright face-on, fading to nothing at the silhouette (no hard edge)."""
    mat, nb, out = nb_material(name)
    lw = nb.node("ShaderNodeLayerWeight")
    lw.inputs["Blend"].default_value = 0.5
    facing = nb.math("POWER", nb.math("SUBTRACT", 1.0, lw.outputs["Facing"]), power)
    sv = nb.value(strength, "strength")
    av = nb.value(1.0, "alpha")
    em = nb.node("ShaderNodeEmission")
    em.inputs["Color"].default_value = tuple(colour[:3]) + (1.0,)
    nb.link(sv, em.inputs["Strength"])
    tr = nb.node("ShaderNodeBsdfTransparent")
    mx = nb.node("ShaderNodeMixShader")
    nb.link(nb.math("MULTIPLY", facing, av), mx.inputs[0])
    nb.link(tr.outputs[0], mx.inputs[1])
    nb.link(em.outputs[0], mx.inputs[2])
    nb.link(mx.outputs[0], out.inputs["Surface"])
    mat.surface_render_method = "BLENDED"
    return mat


def key_value(mat, label: str, frame: float, value: float) -> None:
    node = mat.node_tree.nodes.get(label)
    node.outputs[0].default_value = value
    node.outputs[0].keyframe_insert("default_value", frame=frame)


def vanguard_cg_material(role: str, spec: Dict[str, object]):
    """Cinematic Vanguard: worn, painted cobalt armour with chipped edges, dark gunmetal,
    polished steel, and amber energy that glows hotter than the game's."""
    h = load_hollow()
    mat, nb, out = nb_material(f"VG_cg_{role}")
    if "emission" in spec:
        boost = {"glow": 2.2, "eye": 3.2, "trim": 1.0, "energy": 2.6, "energy_halo": 1.4}.get(role, 1.0)
        if role == "trim":
            bsdf = h.principled(nb, Base_Color=srgb("#c8901e"), Metallic=1.0, Roughness=0.32,
                                Emission_Color=srgb(spec["emission"]), Emission_Strength=0.35)
            nb.link(bsdf.outputs[0], out.inputs["Surface"])
            return mat
        em = nb.node("ShaderNodeEmission")
        em.inputs["Color"].default_value = srgb(spec["emission"])
        sv = nb.value(float(spec["strength"]) * boost, "strength")
        nb.link(sv, em.inputs["Strength"])
        surface = em.outputs[0]
        if "alpha" in spec:
            tr = nb.node("ShaderNodeBsdfTransparent")
            mx = nb.node("ShaderNodeMixShader")
            mx.inputs[0].default_value = float(spec["alpha"])
            nb.link(tr.outputs[0], mx.inputs[1])
            nb.link(surface, mx.inputs[2])
            surface = mx.outputs[0]
            mat.surface_render_method = "BLENDED"
        nb.link(surface, out.inputs["Surface"])
        return mat
    tc = nb.node("ShaderNodeTexCoord")
    obj_co = tc.outputs["Object"]
    ao = nb.node("ShaderNodeAmbientOcclusion")
    ao.inputs["Distance"].default_value = 0.04
    cavity = nb.math("SUBTRACT", 1.0, ao.outputs["AO"])
    grime = nb.noise(obj_co, 9.0, detail=5.0, rough=0.6)
    scratches = nb.noise(nb.vmath("MULTIPLY", obj_co, (120.0, 120.0, 8.0)), 1.0, detail=2.0)
    if role in ("armor", "armor_dark"):
        base = srgb("#28406f") if role == "armor" else srgb("#18233f")
        worn = srgb("#8d95a3")
        chips = nb.smoothstep(0.66, 0.70, nb.math("ADD", nb.noise(obj_co, 30.0, detail=3.0), nb.math("MULTIPLY", cavity, -0.6)))
        col = nb.mix(nb.maprange(grime, 0.35, 0.7, 0.0, 0.35), base, nb.mix(0.5, base, (0.02, 0.025, 0.04, 1.0)))
        col = nb.mix(nb.math("MULTIPLY", chips, 0.7), col, worn)
        col = nb.mix(nb.math("MINIMUM", nb.math("MULTIPLY", cavity, 1.6), 1.0), col, (0.01, 0.012, 0.02, 1.0))
        rough = nb.maprange(grime, 0.3, 0.75, 0.26, 0.5)
        bsdf = h.principled(nb, Base_Color=col, Metallic=nb.maprange(chips, 0.0, 1.0, 0.35, 0.95), Roughness=rough,
                            Coat_Weight=0.35, Coat_Roughness=0.18)
        nb.link(h.bump(nb, nb.math("ADD", scratches, nb.math("MULTIPLY", chips, -0.5)), 0.12, 0.002), bsdf.inputs["Normal"])
    elif role == "undersuit":
        col = nb.mix(nb.maprange(grime, 0.3, 0.7, 0.0, 1.0), srgb("#0c1120"), srgb("#161d30"))
        bsdf = h.principled(nb, Base_Color=col, Metallic=0.2, Roughness=0.55)
        fibre = nb.noise(nb.vmath("MULTIPLY", obj_co, (8.0, 8.0, 90.0)), 1.0, detail=2.0)
        nb.link(h.bump(nb, fibre, 0.3, 0.002), bsdf.inputs["Normal"])
    else:   # steel, steel_dark
        base = srgb("#b4bcc9") if role == "steel" else srgb("#363d4b")
        col = nb.mix(nb.math("MINIMUM", nb.math("MULTIPLY", cavity, 1.4), 1.0), base, (0.02, 0.02, 0.025, 1.0))
        bsdf = h.principled(nb, Base_Color=col, Metallic=1.0, Roughness=nb.maprange(scratches, 0.3, 0.7, 0.18, 0.34))
        nb.link(h.bump(nb, scratches, 0.08, 0.001), bsdf.inputs["Normal"])
    nb.link(bsdf.outputs[0], out.inputs["Surface"])
    return mat


# --------------------------------------------------------------------------------------
# Vanguard
# --------------------------------------------------------------------------------------


def build_vanguard() -> Dict[str, object]:
    """The game's Vanguard (rig, parts, poses) with cinematic materials. Returns handles."""
    v = load_vanguard()
    S = G.S
    S.style = "plain"
    S.parts.clear()
    S.fx_objects.clear()
    S.materials.clear()
    S.collection = new_collection("Vanguard")
    G.build_materials()
    v.build_rig()
    S.rig.data.pose_position = "REST"
    v.build_character()
    S.rig.data.pose_position = "POSE"
    v.calibrate_pole()
    v.build_clips()
    cache = {role: vanguard_cg_material(role, spec) for role, spec in v.PALETTE.items()}
    for obj in S.parts:
        role = obj.data.materials[0].name.removeprefix(f"{S.prefix}_")
        if role in cache:
            obj.data.materials[0] = cache[role]
        sub = obj.modifiers.get("Subdivision")
        if sub is not None:
            sub.render_levels = max(sub.render_levels, 1)
    G.apply_pose({})
    return {"rig": S.rig, "materials": cache, "anchors": {o.name: o for o in S.fx_objects}}


def vanguard_poses() -> Dict[str, Dict[str, Tuple[float, float, float]]]:
    """The Rite's pose library, all with the lance hand on IK from start to end (blending
    the solver in and out mid-move drags the shaft through the forearm)."""
    v = V
    e = None
    lib: Dict[str, Dict] = {}

    def fk(name, body):
        nonlocal e
        lib[name], e = v.fk_hand_key(body, e)

    fk("float", v.FLOAT_BASE)
    fk("rest", v.REST_FLOAT)
    fk("guard", v.GUARD)
    fk("wall", v.WALL)
    fk("bastion", v.BASTION)
    fk("bastion_plant", v.BASTION_PLANT)
    fk("break", v.BREAK_HIT)
    fk("stagger", v.STAGGER)
    fk("dunk_dip", v.DUNK_ANTICIPATION)
    for name in ("boost", "launch_chamber", "launch_extend", "dunk_chamber", "dunk_thrust", "glide"):
        lib[name] = v.KEY_POSES[name]
    # Boost with the shake keys, from the game's clip.
    w = v.shoulder_world(v.BOOST_SHAKE_A) + Vector(v.GLIDE_WRIST)
    lib["boost_a"], _ = v.ik_key(v.BOOST_SHAKE_A, w, v.GLIDE_LANCE, G.UP, None)
    w = v.shoulder_world(v.BOOST_SHAKE_B) + Vector(v.GLIDE_WRIST)
    lib["boost_b"], _ = v.ik_key(v.BOOST_SHAKE_B, w, v.GLIDE_LANCE, G.UP, None)
    # Launch strike: the clip's lunge.
    wrist, reach = v.thrust_line(v.LAUNCH_CHAMBER_BODY, v.LAUNCH_EXTEND_BODY, v.LAUNCH_WRIST, v.LAUNCH_DIRECTION)
    lunge = G.add_pose(v.LAUNCH_EXTEND_BODY, {"hips": (4.0, 0.0, 0.0)})
    lib["launch_strike"], _ = v.ik_key(lunge, wrist + v.LAUNCH_DIRECTION * reach, v.LAUNCH_DIRECTION, G.UP, None)
    coil = G.add_pose(v.LAUNCH_CHAMBER_BODY, {"chest": (0.0, -4.0, 0.0)})
    lib["launch_coil"], _ = v.ik_key(coil, wrist - v.LAUNCH_DIRECTION * 0.04, v.LAUNCH_DIRECTION, G.UP, None)
    wrist, reach = v.thrust_line(v.DUNK_CHAMBER_BODY, v.DUNK_THRUST_BODY, v.DUNK_WRIST, v.DUNK_DIRECTION)
    peak = G.add_pose(v.DUNK_CHAMBER_BODY, {"spine": (-4.0, 0.0, 0.0)})
    lib["dunk_peak"], _ = v.ik_key(peak, wrist - v.DUNK_DIRECTION * 0.06, v.DUNK_DIRECTION, G.FRONT, None)
    drive = G.add_pose(v.DUNK_THRUST_BODY, {"hips": (6.0, 0.0, 0.0)})
    lib["dunk_drive"], _ = v.ik_key(drive, wrist + v.DUNK_DIRECTION * reach, v.DUNK_DIRECTION, G.FRONT, None)
    G.apply_pose({})
    return lib


def simulate_vanguard(keys: Sequence[Tuple[float, Dict]], frames: int, hover: float = 0.6, snap: float = 1.3) -> List[Dict]:
    """Per action frame (1..frames): spline through keyed poses, add the game's hover,
    then the rig's damped springs."""
    Key = G.Key
    gk = tuple(Key(f, p) for f, p in keys)
    targets = []
    for frame in range(1, frames + 1):
        phase = (frame - 1) / 48.0
        targets.append(G.add_pose(G.sample_keys(gk, frame), G.S.hover_motion(phase, hover)))
    return G.simulate_springs(targets, False, snap)


def pose_at(poses: List[Dict], t: float) -> Dict:
    """Pose at fractional action time t (1-based frames), linear between frames."""
    i = max(1, min(len(poses), int(math.floor(t))))
    j = min(len(poses), i + 1)
    x = max(0.0, min(1.0, t - i))
    return G.mix_pose(poses[i - 1], poses[j - 1], x) if x > 1e-6 else poses[i - 1]


def bake_rig_pose(rig, frame: float) -> None:
    S = G.S
    for pb in rig.pose.bones:
        pb.keyframe_insert("rotation_euler", frame=frame)
    rig.pose.bones["root"].keyframe_insert("location", frame=frame)
    for chain in S.ik_chains:
        rig.pose.bones[chain.target].keyframe_insert("location", frame=frame)
        rig.pose.bones[chain.solver].constraints["IK"].keyframe_insert("influence", frame=frame)
        rig.pose.bones[chain.follower].constraints["Copy Rotation"].keyframe_insert("influence", frame=frame)


def key_transform(obj, frame: float, loc, rot_quat: Quaternion, scale=None) -> None:
    obj.rotation_mode = "QUATERNION"
    obj.location = loc
    obj.rotation_quaternion = rot_quat
    obj.keyframe_insert("location", frame=frame)
    obj.keyframe_insert("rotation_quaternion", frame=frame)
    if scale is not None:
        obj.scale = scale
        obj.keyframe_insert("scale", frame=frame)


def key_visible(obj, frame: float, visible: bool) -> None:
    obj.hide_render = not visible
    obj.hide_viewport = not visible
    obj.keyframe_insert("hide_render", frame=frame)
    obj.keyframe_insert("hide_viewport", frame=frame)


def fcurves(id_data):
    ad = id_data.animation_data
    if not ad or not ad.action:
        return []
    return load_hollow().G_fcurves(id_data)


def set_interp(id_data, kind: str = "LINEAR") -> None:
    for fc in fcurves(id_data):
        for kp in fc.keyframe_points:
            kp.interpolation = kind


# --------------------------------------------------------------------------------------
# The Well at the fighters' scale
# --------------------------------------------------------------------------------------

WELL_XY = 14.0   # the look test's 2 m pool becomes a throat about 30 m across
WELL_Z = 8.0     # flattened a little, so the funnel reads as a wide vortex from above
POOL_TOP = -0.03 * WELL_Z


def build_well(spin_per_frame: float, frames: int, settle_keys=None, start_angle: float = 0.0) -> Dict[str, object]:
    """The Hollow look test's Well (funnel of swirl bands, dark lip, glowing pool), scaled
    up. Spin is the look test's own 'swirl' property, run at a steady rate."""
    h = load_hollow()
    well = h.build_well("cg", [])
    root = bpy.data.objects.new("WellRoot", None)
    well["collection"].objects.link(root)
    root.scale = (WELL_XY, WELL_XY, WELL_Z)
    for key in ("funnel", "lip", "pool"):
        obj = well[key]
        obj.location = (0.0, 0.0, 0.0)
        obj.parent = root
        for mod in list(obj.modifiers):
            obj.modifiers.remove(mod)   # the pool's body meniscus: no body touches it here
        obj.animation_data_clear()
        angle = start_angle
        for frame in range(0, frames + 3):
            obj["swirl"] = angle
            obj.keyframe_insert('["swirl"]', frame=frame)
            angle += spin_per_frame
        for frame, value in (settle_keys or [(1, 1.0)]):
            obj["settle"] = value
            obj.keyframe_insert('["settle"]', frame=frame)
        for fc in fcurves(obj):
            for kp in fc.keyframe_points:
                kp.interpolation = "LINEAR" if "swirl" in fc.data_path else "BEZIER"
    well["pool"].visible_shadow = False
    well["funnel"].visible_shadow = False
    well["root"] = root
    return well


def build_well_lights(pool_power: float = 1.0) -> Dict[str, object]:
    """EEVEE doesn't light from emission: the throat's glow is an upward area light, the
    swirl bands get dim violet fills, and a cold top light stands in for starlight."""
    coll = new_collection("WellLights")
    r = 1.08 * WELL_XY
    lights = {}
    pool = add_light("L_throat", "AREA", (0, 0, POOL_TOP + 0.3), 60000.0 * pool_power, (0.72, 0.6, 1.0), size=r * 1.8, coll=coll)
    pool.rotation_euler = (math.pi, 0.0, 0.0)
    pool.data.specular_factor = 0.5
    lights["throat"] = pool
    for i, deg in enumerate((20.0, 140.0, 260.0)):
        a = math.radians(deg)
        lights[f"band{i}"] = add_light(f"L_band_{i}", "AREA", (60 * math.cos(a), 60 * math.sin(a), 8.0), 9000.0 * pool_power,
                                       (0.42, 0.28, 1.0), size=40.0, target=(0, 0, 14.0), coll=coll, shadow=False)
    lights["star"] = add_light("L_star", "SUN", (0, 0, 80), 0.25, (0.62, 0.68, 1.0), coll=coll)
    lights["star"].rotation_euler = Euler((math.radians(35), math.radians(-20), math.radians(30)))
    lights["star"].data.angle = math.radians(2.0)
    return lights


def add_light(name: str, kind: str, location, energy: float, colour, *, size: float = 0.1, target=None, shadow: bool = True,
              coll=None, volume: float = 1.0, spot_deg: float = 45.0):
    data = bpy.data.lights.new(name, kind)
    data.energy = energy
    data.color = colour[:3]
    data.use_shadow = shadow
    data.volume_factor = volume
    if kind == "AREA":
        data.shape = "DISK"
        data.size = size
    elif kind == "SPOT":
        data.spot_size = math.radians(spot_deg)
        data.shadow_soft_size = size
    elif kind != "SUN":
        data.shadow_soft_size = size
    obj = bpy.data.objects.new(name, data)
    (coll or bpy.context.scene.collection).objects.link(obj)
    obj.location = location
    if target is not None:
        obj.rotation_euler = (Vector(target) - Vector(location)).to_track_quat("-Z", "Y").to_euler()
    return obj


def build_mist(radius: float = 140.0, top: float = 40.0, density: float = 0.006, swirl_rate: float = 0.01, frames: int = 600,
               centre=(0.0, 0.0)) -> object:
    """A haze over the Well: densest just above the throat, thinning with height, stirred
    by slow 4D noise. The throat light and the effects lights cut shafts through it."""
    coll = new_collection("Mist")
    h = load_hollow()
    mesh = bpy.data.meshes.new("mist_box")
    s = 0.5
    verts = [(x, y, z) for x in (-s, s) for y in (-s, s) for z in (0.0, 1.0)]
    faces = [(0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3)]
    mesh.from_pydata(verts, [], faces)
    box = bpy.data.objects.new("mist_volume", mesh)
    coll.objects.link(box)
    box.location = (centre[0], centre[1], POOL_TOP - 2.0)
    box.scale = (2 * radius, 2 * radius, top)
    mat, nb, out = h.new_material("mist_rite")
    tc = nb.node("ShaderNodeTexCoord")
    geo = nb.node("ShaderNodeNewGeometry")
    wx, wy, wz = nb.sep(geo.outputs["Position"])
    w = nb.attr("drift", "OBJECT", "Fac")
    coord = nb.vmath("MULTIPLY", geo.outputs["Position"], (0.045, 0.045, 0.09))
    wisps = nb.noise(coord, 1.0, detail=4.0, rough=0.6, dims="4D", w=w, distortion=0.7)
    fall = nb.math("POWER", nb.maprange(wz, POOL_TOP, top * 0.8, 1.0, 0.0), 1.8)
    rr = nb.math("SQRT", nb.math("ADD", nb.math("MULTIPLY", wx, wx), nb.math("MULTIPLY", wy, wy)))
    edge = nb.maprange(rr, radius * 0.55, radius * 0.95, 1.0, 0.0)
    dens = nb.math("MULTIPLY", nb.math("ADD", nb.math("MULTIPLY", nb.maprange(wisps, 0.40, 0.75, 0.0, 1.0), fall), 0.05), edge)
    dens = nb.math("MULTIPLY", dens, nb.value(density, "density"))
    vol = nb.node("ShaderNodeVolumePrincipled")
    vol.inputs["Color"].default_value = (0.62, 0.52, 1.0, 1.0)
    vol.inputs["Anisotropy"].default_value = 0.35
    nb.link(dens, vol.inputs["Density"])
    nb.link(vol.outputs[0], out.inputs["Volume"])
    mesh.materials.append(mat)
    box["drift"] = 0.0
    box.keyframe_insert('["drift"]', frame=0)
    box["drift"] = swirl_rate * frames
    box.keyframe_insert('["drift"]', frame=frames)
    set_interp(box, "LINEAR")
    box.visible_shadow = False
    return box


def build_world(stars: float = 1.0, base=(0.003, 0.0016, 0.008)) -> None:
    """Near-black void with a sparse starfield and a faint violet haze."""
    h = load_hollow()
    world = bpy.data.worlds.new("RiteVoid")
    world.use_nodes = True
    nt = world.node_tree
    nt.nodes.clear()
    nb = h.NB(nt)
    out = nb.node("ShaderNodeOutputWorld")
    tc = nb.node("ShaderNodeTexCoord")
    d = tc.outputs["Generated"]
    vor = nb.node("ShaderNodeTexVoronoi", feature="F1")
    nb.link(d, vor.inputs["Vector"])
    vor.inputs["Scale"].default_value = 260.0
    vor.inputs["Randomness"].default_value = 1.0
    dist = vor.outputs["Distance"]
    rnd = nb.sep(vor.outputs["Color"])[0]
    star = nb.math("MULTIPLY", nb.maprange(dist, 0.0, 0.07, 1.0, 0.0), nb.smoothstep(0.86, 0.97, rnd))
    star = nb.math("MULTIPLY", nb.math("POWER", star, 2.5), 6.0 * stars)
    neb = nb.noise(d, 2.2, detail=5.0, rough=0.6, distortion=0.4)
    neb = nb.math("MULTIPLY", nb.math("POWER", nb.maprange(neb, 0.45, 0.8, 0.0, 1.0), 2.0), 0.02)
    _, _, dz = nb.sep(d)
    col = nb.mix(neb, base + (1.0,), (0.10, 0.05, 0.22, 1.0))
    col = nb.mix(nb.math("MINIMUM", star, 1.0), col, (0.9, 0.9, 1.0, 1.0))
    bg = nb.node("ShaderNodeBackground")
    nb.link(col, bg.inputs["Color"])
    nb.link(nb.math("ADD", 1.0, star), bg.inputs["Strength"])
    nb.link(bg.outputs[0], out.inputs["Surface"])
    bpy.context.scene.world = world


# --------------------------------------------------------------------------------------
# Cameras and the edit
# --------------------------------------------------------------------------------------


@dataclass
class Shot:
    name: str
    frames: int                    # edit length
    t0: float                      # action time at the first frame
    speed: float = 1.0             # action frames per edit frame (below 1 is slow motion)
    lens: float = 35.0
    fstop: float = 0.0             # 0: no depth of field
    note: str = ""
    framing: str = ""
    move: str = ""
    cam: Callable = None           # cam(u, t) -> (loc, target, roll, lens or None, focus distance or None)
    start: int = 0                 # first edit frame (filled in)
    camera: object = None

    @property
    def end(self) -> int:
        return self.start + self.frames - 1

    def action_time(self, frame: float) -> float:
        return self.t0 + (frame - self.start) * self.speed

    def u(self, frame: float) -> float:
        return (frame - self.start) / max(1, self.frames - 1)


def layout_shots(shots: Sequence[Shot], first: int = 1) -> int:
    f = first
    for s in shots:
        s.start = f
        f += s.frames
    return f - 1


def edit_samples(shots: Sequence[Shot]) -> List[Tuple[float, Shot]]:
    """(edit frame, shot) for every frame, plus a half-frame at each shot's end so the
    motion-blur shutter (opening on the frame) never reaches into the next shot."""
    samples = []
    for s in shots:
        for f in range(s.start, s.end + 1):
            samples.append((float(f), s))
        samples.append((s.end + 0.5, s))
    return samples


def build_cameras(shots: Sequence[Shot], coll=None) -> None:
    sc = bpy.context.scene
    coll = coll or new_collection("Cameras")
    for s in shots:
        data = bpy.data.cameras.new(f"CAM_{s.name}")
        data.lens = s.lens
        data.sensor_width = 36.0
        data.clip_start = 0.05
        data.clip_end = 3000.0
        cam = bpy.data.objects.new(f"CAM_{s.name}", data)
        coll.objects.link(cam)
        s.camera = cam
        if s.fstop > 0:
            data.dof.use_dof = True
            data.dof.aperture_fstop = s.fstop
        marker = sc.timeline_markers.new(s.name, frame=s.start)
        marker.camera = cam
    sc.camera = shots[0].camera


def key_camera(s: Shot, frame: float, t: float) -> None:
    loc, target, roll, lens, focus = s.cam(s.u(frame), t)
    key_transform(s.camera, frame, Vector(loc), look_quat(Vector(loc), Vector(target), roll))
    if lens:
        s.camera.data.lens = lens
        s.camera.data.keyframe_insert("lens", frame=frame)
    if s.fstop > 0:
        s.camera.data.dof.focus_distance = focus if focus else (Vector(target) - Vector(loc)).length
        s.camera.data.dof.keyframe_insert("focus_distance", frame=frame)


def shake(frame: float, amp: float, freq: float = 1.0, seed: int = 0) -> Vector:
    """Smooth handheld/impact shake: summed sines at incommensurate rates."""
    f = frame * freq
    return Vector((
        amp * (math.sin(f * 0.91 + seed) * 0.6 + math.sin(f * 2.33 + 1.7 * seed) * 0.4),
        amp * (math.sin(f * 1.07 + 2.0 + seed) * 0.6 + math.sin(f * 2.71 + 0.4 * seed) * 0.4),
        amp * (math.sin(f * 0.83 + 4.0 + seed) * 0.6 + math.sin(f * 2.09 + 2.3 * seed) * 0.4),
    ))


# --------------------------------------------------------------------------------------
# Render settings
# --------------------------------------------------------------------------------------


def setup_render(frame_end: int, res: int = 100, samples: Optional[int] = None, mblur: bool = True, volumes: bool = True,
                 exposure: float = -0.3) -> None:
    h = load_hollow()
    sc = bpy.context.scene
    sc.render.engine = "BLENDER_EEVEE"
    sc.render.resolution_x, sc.render.resolution_y = 1280, 720
    sc.render.resolution_percentage = res
    sc.render.fps = FPS
    sc.frame_start, sc.frame_end = 1, frame_end
    sc.render.film_transparent = False
    sc.render.image_settings.file_format = "PNG"
    sc.render.image_settings.color_mode = "RGB"
    sc.render.image_settings.color_depth = "8"
    ee = sc.eevee
    ee.taa_render_samples = samples or 16
    ee.use_shadows = True
    ee.shadow_ray_count = 1
    ee.shadow_step_count = 4
    ee.use_raytracing = False
    ee.use_volumetric_shadows = False
    ee.volumetric_tile_size = "8"
    ee.volumetric_samples = 32
    ee.volumetric_start = 0.5
    ee.volumetric_end = 400.0
    sc.view_settings.view_transform = "AgX"
    for look in ("AgX - Medium High Contrast", "Medium High Contrast"):
        try:
            sc.view_settings.look = look
            break
        except TypeError:
            continue
    sc.view_settings.exposure = exposure
    sc.render.use_motion_blur = mblur
    sc.render.motion_blur_shutter = 0.5
    sc.render.motion_blur_position = "START"
    ee.motion_blur_steps = 1
    h.PICTURE_END = frame_end + 2
    h.build_compositor("cg")


def setup_cycles(samples: int = 64) -> None:
    sc = bpy.context.scene
    sc.render.engine = "CYCLES"
    cy = sc.cycles
    cy.samples = samples
    cy.use_adaptive_sampling = True
    cy.adaptive_threshold = 0.03
    cy.use_denoising = True
    cy.max_bounces = 6
    cy.diffuse_bounces = 3
    cy.glossy_bounces = 3
    cy.transmission_bounces = 4
    cy.volume_bounces = 1
    cy.transparent_max_bounces = 16
    cy.caustics_reflective = cy.caustics_refractive = False
    cy.volume_step_rate = 4.0
    sc.render.resolution_x, sc.render.resolution_y = 1920, 1080
    sc.render.resolution_percentage = 100
    sc.render.use_motion_blur = True


def render_frame(path: Path, frame: int) -> float:
    sc = bpy.context.scene
    sc.frame_set(frame)
    path.parent.mkdir(parents=True, exist_ok=True)
    sc.render.filepath = str(path)
    t = time.time()
    bpy.ops.render.render(write_still=True)
    return time.time() - t


def run_modes(opts: Dict[str, object], out: Path, frame_end: int, cycles_stills: Sequence[Tuple[int, str]], label: str) -> None:
    if opts["threads"]:
        bpy.context.scene.render.threads_mode = "FIXED"
        bpy.context.scene.render.threads = int(opts["threads"])
    if opts["save_blend"]:
        bpy.ops.wm.save_as_mainfile(filepath=str(out / f"{label}.blend"), compress=True)
    if opts["stills"]:
        for f in opts["stills"]:
            t = render_frame(out / "stills" / f"f{f:04d}.png", f)
            print(f"STILL {label} f{f} {t:.1f}s", flush=True)
    if opts["frames"]:
        lo, hi = opts["frames"]
        times = []
        for f in range(lo, hi + 1, int(opts["every"])):
            times.append(render_frame(out / "frames" / f"{f:04d}.png", f))
            if f % 24 == 0:
                print(f"FRAME {label} {f} {times[-1]:.2f}s", flush=True)
        print(f"FRAMES {label} {lo}-{hi} mean {sum(times) / len(times):.2f}s/frame total {sum(times):.0f}s", flush=True)
        (out / f"times_{lo}_{hi}.txt").write_text(f"{label} {lo}-{hi} mean {sum(times) / len(times):.2f}s/frame total {sum(times):.0f}s\n")
    if opts["cycles_stills"]:
        setup_cycles(opts["samples"] or 64)
        lines = []
        for f, name in cycles_stills:
            t = render_frame(out / "cycles" / f"{label}_{name}_f{f:04d}.png", f)
            lines.append(f"{label} {name} f{f} {t:.1f}s\n")
            print("CYCLES", lines[-1].strip(), flush=True)
        (out / "cycles" / f"times_{label}.txt").write_text("".join(lines))
