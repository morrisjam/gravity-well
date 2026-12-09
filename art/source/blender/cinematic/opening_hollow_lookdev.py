"""Opening cinematic look-dev, beat 5: "The Hollow returns".

One shot, about 10 s plus 1 s of black, rendered two ways so the look can be chosen:

  --look cel  the game's cel shading and ink outlines, lit for cinema, with bloom
  --look cg   pre-rendered CG: aged bone, wet sinew, back-lit membrane, pitted iron,
              volumetric mist, depth of field, motion blur, AgX, grain and vignette

The scene is rebuilt from scratch on every run and is deterministic:

  * The Hollow comes from duelist_model_v1.py. Its source is executed without its
    trailing main() call, so nothing there is modified, rebuilt to disk or re-saved.
    The rig (41 bones), parts, cel materials and ink outlines are the game's; this shot
    adds IK to the right arm, so the gripping claw stays planted on the lip.
  * The Well is new: the camera is far closer than the game's, so it gets a funnel of
    swirling bands, a glowing pool with ripples and a meniscus that follows the body,
    and a lip the claw can grip.
  * Poses are keyed, eased with monotone splines, lagged per channel for overlap and
    run through the rig's damped springs (gw_rig_common), then baked per frame.
  * Dark matter: keyed drips and snapping strands, plus a shader mask that slides down
    the body as it rises.
  * --encode mixes the sound bed from the game's own SFX (nothing is generated) and
    muxes it with the frames and 1 s of black through Blender's sequencer (H.264/AAC).

Run with Blender 5.2. Paths resolve from this file; output defaults to
/tmp/gwrev/opening/hollow_lookdev.

  BL=~/opt/blender-5.2.0-linux-x64/blender
  S=art/source/blender/cinematic/opening_hollow_lookdev.py
  $BL -b --factory-startup --python $S -- --look cel --stills          # key-frame stills
  $BL -b --factory-startup --python $S -- --look cg --frames 1-240      # animation frames
  $BL -b --factory-startup --python $S -- --look cg --cycles-stills     # Cycles key stills
  $BL -b --factory-startup --python $S -- --look cel --check            # interpenetration report
  $BL -b --factory-startup --python $S -- --look cg --save-blend        # .blend beside this script
  $BL -b --factory-startup --python $S -- --encode                      # sound bed + MP4s, both looks
  python3 $S --sheets                                                   # contact sheets + comparison

Other options: --out DIR, --res PCT (preview scale), --samples N (EEVEE or Cycles),
--stills-frames 1,84,124 (override the key-frame list), --threads N (CPU threads),
--pose-views (posing views, pool hidden), --diag (head/wing/claw heights per still).
"""

from __future__ import annotations

import math
import random
import sys
import time
import types
from pathlib import Path
from typing import Dict, List, Optional, Sequence, Tuple

SCRIPT = Path(__file__).resolve()
BLENDER_DIR = SCRIPT.parents[1]
REPO = SCRIPT.parents[4]
DUELIST_SRC = BLENDER_DIR / "duelist_model_v1.py"
SFX_DIR = REPO / "apps" / "game-web" / "public" / "assets" / "audio" / "sfx"
DEFAULT_OUT = Path("/tmp/gwrev/opening/hollow_lookdev")
BLEND_PATH = SCRIPT.with_suffix(".blend")

try:
    import bpy
    from mathutils import Euler, Matrix, Quaternion, Vector
    from mathutils.bvhtree import BVHTree
except ImportError:  # plain Python: only --sheets runs
    bpy = None


# --------------------------------------------------------------------------------------
# Timeline (24 fps). Picture runs 1..PICTURE_END, then BLACK_FRAMES of black.
# --------------------------------------------------------------------------------------

FPS = 24
PICTURE_END = 240
BLACK_FRAMES = 24
F_SETTLED = 60      # the Well has settled; then a beat too long
F_BREACH = 86       # the claw breaks the light
F_REACH = 108       # claws splay, the arm arcs toward the lip
F_GRIP = 126        # claws close on the lip (bone creak)
F_PULL = 134        # it pulls; the pool bulges
F_CROWN = 146       # the crown breaks the surface
F_TOP = 198         # rise ends; settle and breath
F_LIFT = 202        # the skull starts to tilt up toward the lens
F_EYES = 222        # the pinpoints flare (low hit + ember)
KEY_STILLS = (1, 60, 92, 112, 128, 150, 172, 198, 214, 224, 238)

# --------------------------------------------------------------------------------------
# The Well (metres; z up, the camera looks along +Y)
# --------------------------------------------------------------------------------------

WELL_Y = 0.25          # the Well's axis sits behind the Hollow, so the core lights its back
POOL_R = 1.08          # the lit pool inside the lip
POOL_Z = -0.03         # the pool's resting surface
LIP_C = POOL_R + 0.06  # centre radius of the lip's rounded crest
LIP_A = 0.075          # crest radius
LIP_ZC = 0.0           # crest centre height
TROUGH_R = LIP_C + 0.15
FUNNEL_K = 0.085       # the funnel rises as K * (r - TROUGH_R)^2
FUNNEL_R = 28.0


def lip_bump(theta: float) -> float:
    """Height variation round the lip, so the crest isn't a perfect lathe."""
    return 0.010 * math.sin(5.0 * theta + 0.7) + 0.006 * math.sin(11.0 * theta + 2.1) + 0.004 * math.sin(17.0 * theta + 0.3)


def funnel_z(r: float) -> float:
    return -0.05 + FUNNEL_K * max(0.0, r - TROUGH_R) ** 2


# --------------------------------------------------------------------------------------
# Small helpers
# --------------------------------------------------------------------------------------


def smooth(x: float) -> float:
    x = max(0.0, min(1.0, x))
    return x * x * (3.0 - 2.0 * x)


def lerp(a, b, t):
    return a + (b - a) * t


def srgb(hex_color: str, scale: float = 1.0) -> Tuple[float, float, float, float]:
    value = hex_color.lstrip("#")
    out = []
    for i in (0, 2, 4):
        c = int(value[i:i + 2], 16) / 255.0
        out.append((c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4) * scale)
    return (out[0], out[1], out[2], 1.0)


def parse_args(argv: Sequence[str]) -> Dict[str, object]:
    args = list(argv[argv.index("--") + 1:]) if "--" in argv else list(argv[1:])
    opts: Dict[str, object] = {
        "look": "cel", "stills": False, "frames": None, "out": DEFAULT_OUT, "cycles_stills": False,
        "check": False, "save_blend": False, "encode": False, "sheets": False, "res": 100,
        "samples": None, "stills_frames": None, "diag": False, "pose_views": False, "threads": 0,
    }
    i = 0
    while i < len(args):
        a = args[i]
        if a == "--look":
            i += 1
            opts["look"] = args[i]
            if opts["look"] not in ("cel", "cg"):
                raise SystemExit("--look must be cel or cg")
        elif a == "--stills":
            opts["stills"] = True
        elif a == "--frames":
            i += 1
            lo, _, hi = args[i].partition("-")
            opts["frames"] = (int(lo), int(hi or lo))
        elif a == "--out":
            i += 1
            opts["out"] = Path(args[i]).expanduser()
        elif a == "--cycles-stills":
            opts["cycles_stills"] = True
        elif a == "--check":
            opts["check"] = True
        elif a == "--save-blend":
            opts["save_blend"] = True
        elif a == "--encode":
            opts["encode"] = True
        elif a == "--sheets":
            opts["sheets"] = True
        elif a == "--diag":
            opts["diag"] = True
        elif a == "--pose-views":
            opts["pose_views"] = True
        elif a == "--threads":
            i += 1
            opts["threads"] = int(args[i])
        elif a == "--res":
            i += 1
            opts["res"] = int(args[i])
        elif a == "--samples":
            i += 1
            opts["samples"] = int(args[i])
        elif a == "--stills-frames":
            i += 1
            opts["stills_frames"] = tuple(int(x) for x in args[i].split(",") if x)
        else:
            raise SystemExit(f"Unknown argument {a!r}")
        i += 1
    return opts


# --------------------------------------------------------------------------------------
# The Hollow: executed from duelist_model_v1.py without its main() call
# --------------------------------------------------------------------------------------

D = None   # the duelist module
G = None   # gw_rig_common
S = None   # its shared character state


def load_duelist() -> None:
    global D, G, S
    text = DUELIST_SRC.read_text(encoding="utf-8")
    body, tail = text.rstrip().rsplit("\n", 1)
    if tail.strip() != "main()":
        raise SystemExit(f"{DUELIST_SRC.name} no longer ends with main(); update load_duelist()")
    module = types.ModuleType("duelist_model_v1")
    module.__file__ = str(DUELIST_SRC)
    sys.modules[module.__name__] = module
    exec(compile(body + "\n", str(DUELIST_SRC), "exec"), module.__dict__)
    import gw_rig_common  # the duelist source put its folder on sys.path

    D, G, S = module, gw_rig_common, gw_rig_common.S


# --------------------------------------------------------------------------------------
# Node helpers (shader and geometry trees)
# --------------------------------------------------------------------------------------


class NB:
    """Terse node-tree builder: every call returns output sockets, inputs take sockets or values."""

    def __init__(self, tree):
        self.tree = tree
        self.nodes = tree.nodes
        self.links = tree.links

    def node(self, kind: str, **props):
        n = self.nodes.new(kind)
        for key, value in props.items():
            setattr(n, key, value)
        return n

    def put(self, socket, value) -> None:
        if value is None:
            return
        if isinstance(value, bpy.types.NodeSocket):
            self.links.new(value, socket)
        else:
            socket.default_value = value

    def link(self, a, b) -> None:
        self.links.new(a, b)

    def math(self, op: str, a, b=None, c=None, clamp: bool = False):
        n = self.node("ShaderNodeMath", operation=op, use_clamp=clamp)
        self.put(n.inputs[0], a)
        self.put(n.inputs[1], b)
        self.put(n.inputs[2], c)
        return n.outputs[0]

    def vmath(self, op: str, a, b=None, scale=None):
        n = self.node("ShaderNodeVectorMath", operation=op)
        self.put(n.inputs[0], a)
        self.put(n.inputs[1], b)
        if scale is not None:
            self.put(n.inputs[3], scale)
        return n.outputs[1] if op in ("DOT_PRODUCT", "LENGTH", "DISTANCE") else n.outputs[0]

    def sep(self, v):
        n = self.node("ShaderNodeSeparateXYZ")
        self.put(n.inputs[0], v)
        return n.outputs[0], n.outputs[1], n.outputs[2]

    def comb(self, x, y, z):
        n = self.node("ShaderNodeCombineXYZ")
        for i, value in enumerate((x, y, z)):
            self.put(n.inputs[i], value)
        return n.outputs[0]

    def mix(self, fac, a, b, blend: str = "MIX", kind: str = "RGBA", clamp: bool = False):
        n = self.node("ShaderNodeMix", data_type=kind, blend_type=blend, clamp_result=clamp)
        suffix = {"RGBA": "Color", "VECTOR": "Vector", "FLOAT": "Float"}[kind]
        sockets = {s.identifier: s for s in n.inputs}
        self.put(sockets["Factor_Float"], fac)
        self.put(sockets[f"A_{suffix}"], a)
        self.put(sockets[f"B_{suffix}"], b)
        return {s.identifier: s for s in n.outputs}[f"Result_{suffix}"]

    def ramp(self, fac, stops, interp: str = "CONSTANT"):
        n = self.node("ShaderNodeValToRGB")
        cr = n.color_ramp
        cr.interpolation = interp
        cr.elements[0].position, cr.elements[0].color = stops[0][0], tuple(stops[0][1])[:3] + (1.0,)
        cr.elements[1].position, cr.elements[1].color = stops[-1][0], tuple(stops[-1][1])[:3] + (1.0,)
        for position, colour in stops[1:-1]:
            cr.elements.new(position).color = tuple(colour)[:3] + (1.0,)
        self.put(n.inputs[0], fac)
        return n.outputs[0]

    def noise(self, vec, scale: float, detail: float = 2.0, rough: float = 0.5, dims: str = "3D", w=None, distortion: float = 0.0, lac: float = 2.0):
        n = self.node("ShaderNodeTexNoise", noise_dimensions=dims)
        self.put(n.inputs["Vector"], vec)
        if w is not None:
            self.put(n.inputs["W"], w)
        n.inputs["Scale"].default_value = scale
        n.inputs["Detail"].default_value = detail
        n.inputs["Roughness"].default_value = rough
        n.inputs["Lacunarity"].default_value = lac
        n.inputs["Distortion"].default_value = distortion
        return n.outputs["Fac"]

    def voronoi(self, vec, scale: float, feature: str = "F1", output: str = "Distance"):
        n = self.node("ShaderNodeTexVoronoi", feature=feature)
        self.put(n.inputs["Vector"], vec)
        n.inputs["Scale"].default_value = scale
        return n.outputs[output]

    def attr(self, name: str, kind: str = "GEOMETRY", out: str = "Vector"):
        n = self.node("ShaderNodeAttribute", attribute_type=kind, attribute_name=name)
        return n.outputs[out]

    def value(self, v: float, label: str = ""):
        n = self.node("ShaderNodeValue", label=label, name=label or "Value")
        n.outputs[0].default_value = v
        return n.outputs[0]

    def smoothstep(self, edge0, edge1, x):
        n = self.node("ShaderNodeMapRange", interpolation_type="SMOOTHSTEP")
        self.put(n.inputs["From Min"], edge0)
        self.put(n.inputs["From Max"], edge1)
        self.put(n.inputs["Value"], x)
        return n.outputs["Result"]

    def maprange(self, x, a0, a1, b0, b1, clamp: bool = True):
        n = self.node("ShaderNodeMapRange", clamp=clamp)
        self.put(n.inputs["Value"], x)
        self.put(n.inputs["From Min"], a0)
        self.put(n.inputs["From Max"], a1)
        self.put(n.inputs["To Min"], b0)
        self.put(n.inputs["To Max"], b1)
        return n.outputs["Result"]


def new_material(name: str):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    mat.node_tree.nodes.clear()
    nb = NB(mat.node_tree)
    out = nb.node("ShaderNodeOutputMaterial")
    return mat, nb, out


# --------------------------------------------------------------------------------------
# Shared look values
# --------------------------------------------------------------------------------------

LILAC = (0.62, 0.46, 1.0)
EMBER = srgb("#ff4a1c")[:3]
EYE_EMBER = srgb("#ff6b2e")[:3]
DARK_MATTER = (0.006, 0.003, 0.014)
# Cel bands: shadow, mid and lit multipliers of the base colour, switched at these light levels.
CEL_BANDS = ((0.0, 0.13), (0.03, 0.42), (0.20, 1.0))
CEL_AMBIENT = (0.020, 0.012, 0.045)
CEL_RIM = (0.50, 0.36, 0.95)
CEL_OUTLINE_PX = 4.0   # ink line width in pixels at 1080p, held constant through the push-in


def dark_matter_mask(nb: NB, edge: float = 0.03):
    """Where the Well's dark matter still clings: a sheath near the pool and long drips
    above it. The drips are vertical streaks in world space that ride up with the body
    more slowly than it rises (the scene's 'goo_z'), so they slide down it as it climbs;
    'goo_reach' (keyed) is how high they still cling."""
    geo = nb.node("ShaderNodeNewGeometry")
    wx, wy, wz = nb.sep(geo.outputs["Position"])
    height = nb.math("SUBTRACT", wz, POOL_Z)
    goo_z = nb.attr("goo_z", "VIEW_LAYER", "Fac")
    reach = nb.attr("goo_reach", "VIEW_LAYER", "Fac")
    coord = nb.comb(nb.math("MULTIPLY", wx, 34.0), nb.math("MULTIPLY", wy, 34.0), nb.math("MULTIPLY", nb.math("SUBTRACT", wz, goo_z), 3.0))
    streak = nb.noise(coord, 1.0, detail=2.0, rough=0.5)
    level = nb.maprange(height, 0.0, reach, 0.40, 0.72)
    drips = nb.smoothstep(nb.math("SUBTRACT", level, edge), nb.math("ADD", level, edge), streak)
    near = nb.maprange(height, 0.04, 0.13, 1.0, 0.0)
    return nb.math("MAXIMUM", drips, near)


def cel_material(name: str, spec: Dict[str, object]):
    """The game's cel material (palette, banded diffuse, one hard gloss band, rim, ink
    outline slot) lit for cinema: bands keep the colour of the light that makes them,
    shadows fall to a deep violet, the rim comes from the vortex below, and the Well's
    dark matter clings near the pool."""
    mat, nb, out = new_material(f"{S.prefix}_{name}")
    mat.diffuse_color = srgb(spec["base"])
    if "emission" in spec:
        em = nb.node("ShaderNodeEmission", name="Emission")
        em.inputs["Color"].default_value = srgb(spec["emission"])
        em.inputs["Strength"].default_value = float(spec["strength"])
        surface = em.outputs[0]
        if "alpha" in spec:
            tr = nb.node("ShaderNodeBsdfTransparent")
            mx = nb.node("ShaderNodeMixShader")
            mx.inputs[0].default_value = spec["alpha"]
            nb.link(tr.outputs[0], mx.inputs[1])
            nb.link(em.outputs[0], mx.inputs[2])
            surface = mx.outputs[0]
            mat.surface_render_method = "BLENDED"
        nb.link(surface, out.inputs["Surface"])
        return mat
    base = tuple(min(1.0, c * G.TOON_BRIGHTEN) for c in srgb(spec["base"])[:3])
    diffuse = nb.node("ShaderNodeBsdfDiffuse")
    diffuse.inputs["Color"].default_value = (1.0, 1.0, 1.0, 1.0)
    to_rgb = nb.node("ShaderNodeShaderToRGB")
    nb.link(diffuse.outputs[0], to_rgb.inputs[0])
    light = to_rgb.outputs["Color"]
    lum = nb.node("ShaderNodeRGBToBW")
    nb.link(light, lum.inputs[0])
    level = lum.outputs[0]
    band = nb.ramp(level, [(t, (v, v, v)) for t, v in CEL_BANDS])
    hue = nb.vmath("SCALE", light, scale=nb.math("DIVIDE", 1.0, nb.math("MAXIMUM", level, 0.02)))
    hue = nb.mix(0.85, (1.0, 1.0, 1.0, 1.0), hue)
    lit = nb.vmath("MULTIPLY", nb.vmath("MULTIPLY", band, hue), base)
    colour = nb.vmath("ADD", lit, tuple(b * a for b, a in zip(base, CEL_AMBIENT)))
    metallic = float(spec.get("metallic", 0.0))
    if metallic > 0.1:
        strength = 0.55 if metallic > 0.5 else 0.2
        gloss = nb.node("ShaderNodeBsdfAnisotropic")
        gloss.inputs["Roughness"].default_value = 0.28
        g_rgb = nb.node("ShaderNodeShaderToRGB")
        nb.link(gloss.outputs[0], g_rgb.inputs[0])
        g_lum = nb.node("ShaderNodeRGBToBW")
        nb.link(g_rgb.outputs["Color"], g_lum.inputs[0])
        g_band = nb.ramp(g_lum.outputs[0], [(0.0, (0, 0, 0)), (0.6, (strength, strength, strength))])
        colour = nb.vmath("ADD", colour, nb.vmath("MULTIPLY", g_band, hue))
    geo = nb.node("ShaderNodeNewGeometry")
    _, _, nz = nb.sep(geo.outputs["Normal"])
    facing = nb.node("ShaderNodeLayerWeight")
    facing.inputs["Blend"].default_value = 0.35
    rim = nb.ramp(facing.outputs["Facing"], [(0.0, (0, 0, 0)), (0.74, CEL_RIM)])
    below = nb.math("MULTIPLY", nb.math("SUBTRACT", 0.35, nz), 1.6, clamp=True)
    colour = nb.vmath("ADD", colour, nb.vmath("SCALE", rim, scale=below))
    # Dark matter: near-black violet with one hard wet highlight band.
    mask = dark_matter_mask(nb)
    wet = nb.node("ShaderNodeBsdfAnisotropic")
    wet.inputs["Roughness"].default_value = 0.12
    w_rgb = nb.node("ShaderNodeShaderToRGB")
    nb.link(wet.outputs[0], w_rgb.inputs[0])
    w_lum = nb.node("ShaderNodeRGBToBW")
    nb.link(w_rgb.outputs["Color"], w_lum.inputs[0])
    w_band = nb.ramp(w_lum.outputs[0], [(0.0, (0, 0, 0)), (0.6, (0.34, 0.26, 0.62))])
    coat = nb.vmath("ADD", nb.vmath("MULTIPLY", nb.vmath("MULTIPLY", band, hue), DARK_MATTER), nb.vmath("MULTIPLY", w_band, hue))
    coat = nb.vmath("ADD", coat, nb.vmath("SCALE", rim, scale=nb.math("MULTIPLY", below, 0.6)))
    colour = nb.mix(mask, colour, coat)
    em = nb.node("ShaderNodeEmission")
    nb.link(colour, em.inputs["Color"])
    em.inputs["Strength"].default_value = 1.0
    nb.link(em.outputs[0], out.inputs["Surface"])
    return mat


# --------------------------------------------------------------------------------------
# Build the Hollow
# --------------------------------------------------------------------------------------

IK_POLE_REST = (-0.78, 0.45, 1.05)   # behind and outside the right elbow, riding the chest


def store_rest_positions() -> None:
    """A 'rest' point attribute on every part: texture coordinates that stick to the
    skinned surface (the CG materials and the dark-matter streaks read it)."""
    for obj in S.parts:
        mesh = obj.data
        coords = [0.0] * (len(mesh.vertices) * 3)
        mesh.vertices.foreach_get("co", coords)
        attr = mesh.attributes.new("rest", "FLOAT_VECTOR", "POINT")
        attr.data.foreach_set("vector", coords)


def add_right_arm_ik() -> None:
    """IK on the right arm with a pole riding the chest, so the gripping claw can stay
    planted on the lip while the body rises. Built on this shot's copy of the rig only."""
    rig = S.rig
    bpy.context.view_layer.objects.active = rig
    rig.select_set(True)
    bpy.ops.object.mode_set(mode="EDIT")
    eb = rig.data.edit_bones
    hand = eb["hand.R"]
    target = eb.new("ik_target.R")
    target.head, target.tail, target.roll = hand.head.copy(), hand.tail.copy(), hand.roll
    target.use_deform = False
    pole = eb.new("ik_pole.R")
    pole.head = Vector(IK_POLE_REST)
    pole.tail = Vector(IK_POLE_REST) + Vector((0.0, 0.0, 0.1))
    pole.parent = eb["chest"]
    pole.use_deform = False
    bpy.ops.object.mode_set(mode="OBJECT")
    for name in ("ik_target.R", "ik_pole.R"):
        rig.pose.bones[name].rotation_mode = "YZX"
    ik = rig.pose.bones["forearm.R"].constraints.new("IK")
    ik.name = "IK"
    ik.target, ik.subtarget = rig, "ik_target.R"
    ik.pole_target, ik.pole_subtarget = rig, "ik_pole.R"
    ik.chain_count = 2
    ik.influence = 0.0
    copy = rig.pose.bones["hand.R"].constraints.new("COPY_ROTATION")
    copy.name = "Copy Rotation"
    copy.target, copy.subtarget = rig, "ik_target.R"
    copy.influence = 0.0
    S.ik_chains = (G.IkChain("ik_target.R", "forearm.R", "hand.R", "_ik", "_ikloc"),)
    ik.pole_angle = solve_pole_angle()


def solve_pole_angle() -> float:
    """The pole angle that puts the elbow in the plane of shoulder, wrist and pole."""
    rig = S.rig
    ik = rig.pose.bones["forearm.R"].constraints["IK"]
    test = {"_ik": (1.0, 0.0, 0.0), "_ikloc": target_local(Vector((-0.42, -0.45, 1.05)))}
    best, best_score = 0.0, -1e9
    for step in range(-36, 36):
        ik.pole_angle = math.radians(step * 5.0)
        G.evaluate(test)
        shoulder = G.pose_bone_world("upper_arm.R").translation
        elbow = G.pose_bone_world("forearm.R").translation
        wrist = (G.pose_bone_world("forearm.R") @ Vector((0.0, rig.pose.bones["forearm.R"].length, 0.0)))
        pole = G.pose_bone_world("ik_pole.R").translation
        mid = (shoulder + wrist) * 0.5
        axis = (wrist - shoulder).normalized()
        to_pole = pole - mid
        to_pole -= axis * to_pole.dot(axis)
        to_elbow = elbow - mid
        to_elbow -= axis * to_elbow.dot(axis)
        score = to_pole.normalized().dot(to_elbow.normalized())
        if score > best_score:
            best, best_score = ik.pole_angle, score
    G.apply_pose({})
    return best


def target_local(world: Vector) -> Tuple[float, float, float]:
    """World position (the rig sits at the origin) to the IK target's pose location."""
    bone = S.rig.data.bones["ik_target.R"]
    local = bone.matrix_local.to_3x3().inverted() @ (Vector(world) - bone.head_local)
    return tuple(local)


def hand_rotation(fingers: Vector, front: Vector) -> Tuple[float, float, float]:
    """Euler (degrees, YZX) for the IK target so the hand points its claws along
    `fingers` with its front (the side the claws row runs toward) along `front`."""
    bone = S.rig.data.bones["ik_target.R"]
    y = Vector(fingers).normalized()
    z = Vector(front)
    z = (z - y * z.dot(y)).normalized()
    x = y.cross(z).normalized()
    world = Matrix((x, y, z)).transposed()
    local = bone.matrix_local.to_3x3().inverted() @ world
    return tuple(math.degrees(a) for a in local.to_euler("YZX"))


# --------------------------------------------------------------------------------------
# CG materials: same palette, physically shaded
# --------------------------------------------------------------------------------------


def rest_coords(nb: NB, scale: float):
    return nb.vmath("SCALE", nb.attr("rest"), scale=scale)


def goo_over(nb: NB, shader_socket):
    """Mix the Well's wet dark matter over a surface where it still clings."""
    goo = nb.node("ShaderNodeBsdfPrincipled")
    goo.inputs["Base Color"].default_value = (0.004, 0.002, 0.009, 1.0)
    goo.inputs["Roughness"].default_value = 0.12
    goo.inputs["Specular IOR Level"].default_value = 0.35
    goo.inputs["Coat Weight"].default_value = 0.5
    goo.inputs["Coat Roughness"].default_value = 0.05
    mix = nb.node("ShaderNodeMixShader")
    nb.link(dark_matter_mask(nb, edge=0.045), mix.inputs[0])
    nb.link(shader_socket, mix.inputs[1])
    nb.link(goo.outputs[0], mix.inputs[2])
    return mix.outputs[0]


def principled(nb: NB, **inputs):
    bsdf = nb.node("ShaderNodeBsdfPrincipled")
    for key, value in inputs.items():
        nb.put(bsdf.inputs[key.replace("_", " ")], value)
    return bsdf


def bump(nb: NB, height, strength: float, distance: float = 0.004, normal=None):
    b = nb.node("ShaderNodeBump")
    b.inputs["Strength"].default_value = strength
    b.inputs["Distance"].default_value = distance
    nb.link(height, b.inputs["Height"])
    if normal is not None:
        nb.link(normal, b.inputs["Normal"])
    return b.outputs[0]


def cg_material(role: str, membrane: bool = False):
    """Aged bone with subsurface and cavity grime; wet rust-red sinew; translucent
    membrane; pitted, rusting relic iron; ember emissives."""
    name = "membrane" if membrane else role
    mat, nb, out = new_material(f"{S.prefix}_cg_{name}")
    spec = D.PALETTE[role]
    base = srgb(spec["base"])
    if "emission" in spec:
        em = nb.node("ShaderNodeEmission", name="Emission")
        em.inputs["Color"].default_value = srgb(spec["emission"])
        em.inputs["Strength"].default_value = float(spec["strength"])
        surface = em.outputs[0]
        if "alpha" in spec:
            tr = nb.node("ShaderNodeBsdfTransparent")
            mx = nb.node("ShaderNodeMixShader")
            mx.inputs[0].default_value = spec["alpha"]
            nb.link(tr.outputs[0], mx.inputs[1])
            nb.link(em.outputs[0], mx.inputs[2])
            surface = mx.outputs[0]
            mat.surface_render_method = "BLENDED"
        nb.link(surface, out.inputs["Surface"])
        return mat
    ao = nb.node("ShaderNodeAmbientOcclusion")
    ao.inputs["Distance"].default_value = 0.03
    cavity = nb.math("SUBTRACT", 1.0, ao.outputs["AO"])
    if membrane:
        veins = nb.voronoi(rest_coords(nb, 1.0), 9.0, "DISTANCE_TO_EDGE")
        vein = nb.maprange(veins, 0.0, 0.03, 1.0, 0.0)
        mottle = nb.noise(rest_coords(nb, 6.0), 1.0, detail=4.0)
        col = nb.mix(nb.math("ADD", nb.math("MULTIPLY", vein, 0.6), nb.math("MULTIPLY", mottle, 0.3)), srgb("#3a1209"), srgb("#120403"))
        surf = principled(nb, Base_Color=col, Roughness=0.8, Specular_IOR_Level=0.08)
        trans = nb.node("ShaderNodeBsdfTranslucent")
        glow_col = nb.mix(vein, (0.10, 0.012, 0.005, 1.0), (0.22, 0.04, 0.012, 1.0))
        nb.link(glow_col, trans.inputs["Color"])
        mix = nb.node("ShaderNodeMixShader")
        mix.inputs[0].default_value = 0.14
        nb.link(surf.outputs[0], mix.inputs[1])
        nb.link(trans.outputs[0], mix.inputs[2])
        nb.link(goo_over(nb, mix.outputs[0]), out.inputs["Surface"])
        return mat
    if role == "armor":   # aged bone
        stain = nb.noise(rest_coords(nb, 9.0), 1.0, detail=5.0, rough=0.6)
        cracks = nb.voronoi(rest_coords(nb, 1.0), 38.0, "DISTANCE_TO_EDGE")
        crack = nb.maprange(cracks, 0.0, 0.025, 1.0, 0.0)
        col = nb.mix(nb.maprange(stain, 0.35, 0.75, 0.0, 1.0), srgb("#d8c9a4"), srgb("#9c8a66"))
        col = nb.mix(nb.math("MINIMUM", nb.math("ADD", nb.math("MULTIPLY", cavity, 1.4), nb.math("MULTIPLY", crack, 0.7)), 1.0), col, srgb("#3a2c1e"))
        rough = nb.maprange(stain, 0.2, 0.8, 0.42, 0.72)
        bsdf = principled(nb, Base_Color=col, Roughness=rough, Subsurface_Weight=0.18, Specular_IOR_Level=0.32)
        bsdf.inputs["Subsurface Radius"].default_value = (0.012, 0.006, 0.003)
        pits = nb.noise(rest_coords(nb, 60.0), 1.0, detail=3.0)
        nb.link(bump(nb, nb.math("SUBTRACT", pits, nb.math("MULTIPLY", crack, 0.8)), 0.25, 0.002), bsdf.inputs["Normal"])
    elif role in ("armor_dark", "undersuit"):   # wet sinew
        fibre_coord = nb.vmath("MULTIPLY", nb.attr("rest"), (70.0, 70.0, 9.0))
        fibre = nb.noise(fibre_coord, 1.0, detail=3.0, rough=0.55, distortion=0.4)
        mottle = nb.noise(rest_coords(nb, 7.0), 1.0, detail=4.0)
        if role == "armor_dark":
            col = nb.mix(nb.maprange(nb.math("ADD", fibre, mottle), 0.6, 1.4, 0.0, 1.0), srgb("#4a1308"), srgb("#8a3416"))
            ss = 0.3
        else:
            col = nb.mix(nb.maprange(mottle, 0.3, 0.7, 0.0, 1.0), srgb("#170604"), srgb("#3a120c"))
            ss = 0.2
        col = nb.mix(nb.math("MULTIPLY", cavity, 1.2), col, srgb("#0a0202"))
        bsdf = principled(nb, Base_Color=col, Roughness=nb.maprange(mottle, 0.3, 0.7, 0.34, 0.55), Subsurface_Weight=ss, Coat_Weight=0.18, Coat_Roughness=0.10, Specular_IOR_Level=0.28)
        bsdf.inputs["Subsurface Radius"].default_value = (0.02, 0.005, 0.003)
        nb.link(bump(nb, fibre, 0.35, 0.003), bsdf.inputs["Normal"])
    elif role == "steel":   # bone-tipped iron claws
        streak = nb.noise(nb.vmath("MULTIPLY", nb.attr("rest"), (300.0, 300.0, 20.0)), 1.0, detail=2.0)
        col = nb.mix(nb.math("MULTIPLY", cavity, 1.5), srgb("#d3c6a6"), srgb("#4a3e2c"))
        bsdf = principled(nb, Base_Color=col, Roughness=nb.maprange(streak, 0.3, 0.7, 0.22, 0.4), Metallic=0.25, Specular_IOR_Level=0.6)
        nb.link(bump(nb, streak, 0.15, 0.001), bsdf.inputs["Normal"])
    else:   # steel_dark / trim: pitted relic iron, rusting
        rust_mask = nb.noise(rest_coords(nb, 8.0), 1.0, detail=6.0, rough=0.65)
        rust = nb.smoothstep(0.50, 0.62, nb.math("ADD", rust_mask, nb.math("MULTIPLY", cavity, 0.5)))
        pits = nb.voronoi(rest_coords(nb, 1.0), 140.0, "F1")
        pit = nb.maprange(pits, 0.0, 0.18, 1.0, 0.0)
        iron = srgb("#2c2826") if role == "steel_dark" else srgb("#6e6250")
        col = nb.mix(rust, iron, srgb("#5a2410"))
        metal = nb.maprange(rust, 0.0, 1.0, 1.0, 0.0)
        rough = nb.mix(rust, (0.38, 0.38, 0.38, 1.0), (0.85, 0.85, 0.85, 1.0))
        bsdf = principled(nb, Base_Color=col, Metallic=metal, Roughness=rough)
        nb.link(bump(nb, nb.math("SUBTRACT", nb.math("MULTIPLY", rust_mask, 0.4), nb.math("MULTIPLY", pit, 0.6)), 0.4, 0.002), bsdf.inputs["Normal"])
    nb.link(goo_over(nb, bsdf.outputs[0]), out.inputs["Surface"])
    return mat


def apply_cg_materials() -> None:
    cache: Dict[str, object] = {}
    for role in D.PALETTE:
        cache[role] = cg_material(role)
    cache["membrane"] = cg_material("undersuit", membrane=True)
    counts: Dict[str, int] = {}
    for obj in S.parts:
        role = obj.data.materials[0].name.removeprefix(f"{S.prefix}_")
        key = "membrane" if obj.name.startswith("membrane") else role
        obj.data.materials[0] = cache[key]
        counts[key] = counts.get(key, 0) + 1
    print("CG MATERIALS", counts)
    for role in D.PALETTE:
        S.materials[role] = cache[role]


def add_smoothing() -> None:
    """Close-range smoothing for the CG look: one more subdivision level at render time
    on the parts that facet in close-up (skull, jaw, claws, pauldron, body lofts).
    Render-only, after the armature, so the rig and the checks are unaffected."""
    hero = ("skull", "face_mask", "jaw", "pauldron", "torso", "arm.", "claw_", "knuckles", "palm", "vambrace", "rib_", "sternum", "clavicle", "tooth", "wing_hook")
    for obj in S.parts:
        sub = obj.modifiers.get("Subdivision")
        if obj.name.startswith(hero):
            if sub is None:
                sub = obj.modifiers.new("Subdivision", "SUBSURF")
                sub.levels = 0
                sub.render_levels = 1
            else:
                sub.render_levels = max(sub.render_levels, 2)
        elif sub is not None:
            sub.render_levels = max(sub.render_levels, 1)


def build_hollow(look: str) -> None:
    S.style = "toon" if look == "cel" else "plain"
    S.collection = bpy.data.collections.new("Hollow")
    bpy.context.scene.collection.children.link(S.collection)
    G.build_materials()
    if look == "cel":
        for name, spec in D.PALETTE.items():
            old = S.materials[name]
            S.materials[name] = cel_material(name, spec)
            bpy.data.materials.remove(old)
            S.materials[name].name = f"{S.prefix}_{name}"
    D.build_rig()
    S.rig.data.pose_position = "REST"
    D.build_character()
    store_rest_positions()
    if look == "cel":
        G.apply_outlines()
    S.rig.data.pose_position = "POSE"
    add_right_arm_ik()
    if look == "cg":
        apply_cg_materials()
        add_smoothing()


# --------------------------------------------------------------------------------------
# The Well: funnel, lip and pool
# --------------------------------------------------------------------------------------

SEGMENTS = 288


def lip_profile() -> List[Tuple[float, float, float]]:
    """(r, z, bump weight) from under the pool, over the rounded crest, out to the trough."""
    pts = [(POOL_R - 0.05, -0.40, 0.0), (POOL_R - 0.035, -0.12, 0.0), (POOL_R - 0.02, -0.05, 0.2)]
    for k in range(17):
        a = math.radians(196.0 - k * (236.0 / 16))  # inner side, over the top, down the outside
        pts.append((LIP_C + LIP_A * math.cos(a), LIP_ZC + LIP_A * math.sin(a), max(0.0, math.sin(a)) ** 0.7))
    pts += [(LIP_C + LIP_A + 0.035, -0.06, 0.1), (TROUGH_R, -0.05, 0.0)]
    return pts


def lip_point(r: float, z: float, w: float, theta: float) -> Vector:
    return Vector((r * math.cos(theta), r * math.sin(theta), z + w * lip_bump(theta)))


def lathe(name: str, profile: List[Tuple[float, float, float]], segments: int = SEGMENTS, collection=None):
    verts = []
    for i in range(segments):
        theta = 2.0 * math.pi * i / segments
        for r, z, w in profile:
            verts.append(tuple(lip_point(r, z, w, theta)))
    n = len(profile)
    faces = []
    for i in range(segments):
        j = (i + 1) % segments
        for k in range(n - 1):
            faces.append((i * n + k, j * n + k, j * n + k + 1, i * n + k + 1))
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata(verts, [], faces)
    for p in mesh.polygons:
        p.use_smooth = True
    mesh.update()
    obj = bpy.data.objects.new(name, mesh)
    (collection or bpy.context.scene.collection).objects.link(obj)
    return obj


def lip_surface_z(theta: float, r: float) -> float:
    """Height of the lip's crest surface at polar (theta, r), for placing the grip."""
    best = -1.0
    prof = lip_profile()
    for (r0, z0, w0), (r1, z1, w1) in zip(prof, prof[1:]):
        if min(r0, r1) <= r <= max(r0, r1) and abs(r1 - r0) > 1e-6:
            t = (r - r0) / (r1 - r0)
            z = lerp(z0, z1, t) + lerp(w0, w1, t) * lip_bump(theta)
            best = max(best, z)
    return best


def swirl_coords(nb: NB, spiral: float, radial: float, angular: float, spin_scale: float = 1.0):
    """Log-polar swirl: bands spiral inward and the inner rings turn faster. The spin
    comes from the Well object's animated 'swirl' property (it slows as the Well settles)."""
    tc = nb.node("ShaderNodeTexCoord")
    x, y, _ = nb.sep(tc.outputs["Object"])
    r = nb.math("MAXIMUM", nb.math("SQRT", nb.math("ADD", nb.math("MULTIPLY", x, x), nb.math("MULTIPLY", y, y))), 0.05)
    theta = nb.math("ARCTAN2", y, x)
    lr = nb.math("LOGARITHM", r, math.e)
    swirl = nb.attr("swirl", "OBJECT", "Fac")
    spin = nb.math("MULTIPLY", nb.math("MULTIPLY", swirl, spin_scale), nb.math("POWER", nb.math("DIVIDE", 1.6, r), 0.85))
    u = nb.math("ADD", nb.math("ADD", theta, nb.math("MULTIPLY", lr, spiral)), spin)
    coord = nb.comb(nb.math("MULTIPLY", nb.math("COSINE", u), angular), nb.math("MULTIPLY", nb.math("SINE", u), angular), nb.math("MULTIPLY", lr, radial))
    return coord, r, lr


VORTEX_STOPS = (
    (0.00, (0.002, 0.001, 0.006)),
    (0.30, (0.010, 0.006, 0.032)),
    (0.42, (0.040, 0.020, 0.120)),
    (0.53, (0.120, 0.060, 0.340)),
    (0.64, (0.330, 0.220, 0.760)),
    (0.76, (0.560, 0.450, 0.980)),
)


def vortex_material(look: str):
    """Swirling purple-and-black bands with emission, brightest by the lip, fading to
    black up the funnel walls. Cel quantises the bands; CG keeps the gradients and adds
    fine filaments."""
    mat, nb, out = new_material(f"well_vortex_{look}")
    coord, r, lr = swirl_coords(nb, spiral=2.4, radial=5.5, angular=1.25)
    broad = nb.noise(coord, 1.1, detail=4.0 if look == "cg" else 2.0, rough=0.55, distortion=0.25)
    coord2, _, _ = swirl_coords(nb, spiral=2.6, radial=16.0, angular=2.2, spin_scale=1.15)
    streak = nb.noise(coord2, 1.3, detail=2.0 if look == "cel" else 5.0, rough=0.6, distortion=0.3)
    glow = nb.math("EXPONENT", nb.math("DIVIDE", nb.math("SUBTRACT", TROUGH_R, r), 3.6))
    glow = nb.math("MINIMUM", glow, 1.0)
    band = nb.math("ADD", broad, nb.math("MULTIPLY", nb.math("SUBTRACT", streak, 0.5), 0.7))
    fac = nb.math("MULTIPLY", band, nb.math("ADD", 0.50, nb.math("MULTIPLY", glow, 0.55)))
    colour = nb.ramp(fac, VORTEX_STOPS, "CONSTANT" if look == "cel" else "EASE")
    far = nb.maprange(r, 7.0, 20.0, 1.0, 0.0)
    settle = nb.attr("settle", "OBJECT", "Fac")
    strength = nb.math("MULTIPLY", nb.math("MULTIPLY", nb.math("ADD", 0.30, nb.math("MULTIPLY", glow, 1.05)), far), settle)
    if look == "cg":
        strength = nb.math("MULTIPLY", strength, 0.45)
    em = nb.node("ShaderNodeEmission")
    nb.link(colour, em.inputs["Color"])
    nb.link(strength, em.inputs["Strength"])
    nb.link(em.outputs[0], out.inputs["Surface"])
    return mat


def lip_material(look: str):
    """The lip: dark matter, near black, edged with the pool's light on its inner face."""
    mat, nb, out = new_material(f"well_lip_{look}")
    geo = nb.node("ShaderNodeNewGeometry")
    tc = nb.node("ShaderNodeTexCoord")
    x, y, z = nb.sep(tc.outputs["Object"])
    r = nb.math("SQRT", nb.math("ADD", nb.math("MULTIPLY", x, x), nb.math("MULTIPLY", y, y)))
    nx, ny, nz = nb.sep(geo.outputs["Normal"])
    # Inward-facing (toward the pool) and close to it: lit by the pool.
    inward = nb.math("DIVIDE", nb.math("ADD", nb.math("MULTIPLY", nx, x), nb.math("MULTIPLY", ny, y)), nb.math("MAXIMUM", r, 0.01))
    inward = nb.math("MULTIPLY", inward, -1.0)
    edge = nb.math("MULTIPLY", nb.maprange(inward, -0.1, 0.9, 0.0, 1.0), nb.maprange(r, LIP_C - 0.02, LIP_C + 0.06, 1.0, 0.25))
    coord, _, _ = swirl_coords(nb, spiral=1.7, radial=9.0, angular=2.0)
    grain = nb.noise(coord, 2.0, detail=3.0, rough=0.6)
    if look == "cel":
        crest = nb.math("MULTIPLY", nb.maprange(nz, 0.55, 0.95, 0.0, 0.55), nb.maprange(r, LIP_C - 0.05, LIP_C + 0.04, 1.0, 0.0))
        edge_q = nb.ramp(nb.math("ADD", nb.math("MAXIMUM", edge, crest), nb.math("MULTIPLY", nb.math("SUBTRACT", grain, 0.5), 0.5)),
                         [(0.0, (0.006, 0.003, 0.016)), (0.30, (0.035, 0.018, 0.10)), (0.48, (0.13, 0.07, 0.32)), (0.74, (0.45, 0.32, 0.90))])
        em = nb.node("ShaderNodeEmission")
        nb.link(edge_q, em.inputs["Color"])
        settle = nb.attr("settle", "OBJECT", "Fac")
        nb.link(settle, em.inputs["Strength"])
        nb.link(em.outputs[0], out.inputs["Surface"])
        return mat
    bsdf = nb.node("ShaderNodeBsdfPrincipled")
    bsdf.inputs["Base Color"].default_value = (0.006, 0.004, 0.012, 1.0)
    bsdf.inputs["Roughness"].default_value = 0.16
    bsdf.inputs["Coat Weight"].default_value = 0.6
    bsdf.inputs["Coat Roughness"].default_value = 0.05
    glow = nb.vmath("SCALE", (0.40, 0.28, 0.95), scale=nb.math("MULTIPLY", nb.math("POWER", edge, 2.2), nb.math("MULTIPLY", grain, 1.6)))
    nb.link(glow, bsdf.inputs["Emission Color"])
    bsdf.inputs["Emission Strength"].default_value = 1.6
    bump = nb.node("ShaderNodeBump")
    bump.inputs["Strength"].default_value = 0.25
    nb.link(grain, bump.inputs["Height"])
    nb.link(bump.outputs[0], bsdf.inputs["Normal"])
    nb.link(bsdf.outputs[0], out.inputs["Surface"])
    return mat


def pool_material(look: str):
    """The lit pool the Hollow rises out of: a bright core under fast swirls, ripple
    crests catching light, and darkness gathering round the body (the 'near' attribute)."""
    mat, nb, out = new_material(f"well_pool_{look}")
    coord, r, lr = swirl_coords(nb, spiral=2.4, radial=5.0, angular=1.3, spin_scale=1.8)
    swirl = nb.noise(coord, 1.6, detail=3.0 if look == "cg" else 2.0, rough=0.55, distortion=0.4)
    core = nb.maprange(r, 0.0, POOL_R, 1.0, 0.0)
    core = nb.math("POWER", core, 0.8)
    rip = nb.attr("rip", "GEOMETRY", "Fac")
    near = nb.attr("near", "GEOMETRY", "Fac")
    fac = nb.math("ADD", nb.math("MULTIPLY", swirl, 0.55), nb.math("MULTIPLY", core, 0.45))
    fac = nb.math("ADD", fac, nb.math("MULTIPLY", rip, 6.0))
    fac = nb.math("SUBTRACT", fac, nb.math("MULTIPLY", near, 0.55))
    stops = (
        (0.00, (0.004, 0.002, 0.010)),
        (0.26, (0.05, 0.025, 0.15)),
        (0.40, (0.20, 0.11, 0.52)),
        (0.52, (0.46, 0.33, 0.95)),
        (0.66, (0.70, 0.58, 1.00)),
        (0.82, (0.92, 0.86, 1.00)),
    )
    colour = nb.ramp(fac, stops, "CONSTANT" if look == "cel" else "EASE")
    settle = nb.attr("settle", "OBJECT", "Fac")
    strength = nb.math("MULTIPLY", nb.math("ADD", 0.9, nb.math("MULTIPLY", core, 1.3)), settle)
    if look == "cg":
        strength = nb.math("MULTIPLY", strength, 0.5)
    em = nb.node("ShaderNodeEmission")
    nb.link(colour, em.inputs["Color"])
    nb.link(strength, em.inputs["Strength"])
    nb.link(em.outputs[0], out.inputs["Surface"])
    return mat


def pool_mesh(name: str, collection):
    rings, segs = 110, 224
    verts = [(0.0, 0.0, POOL_Z)]
    for k in range(1, rings + 1):
        r = (POOL_R + 0.03) * (k / rings) ** 0.9
        for i in range(segs):
            a = 2.0 * math.pi * i / segs
            verts.append((r * math.cos(a), r * math.sin(a), POOL_Z))
    faces = [(0, 1 + i, 1 + (i + 1) % segs) for i in range(segs)]
    for k in range(rings - 1):
        b0, b1 = 1 + k * segs, 1 + (k + 1) * segs
        for i in range(segs):
            j = (i + 1) % segs
            faces.append((b0 + i, b1 + i, b1 + j, b0 + j))
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata(verts, [], faces)
    for p in mesh.polygons:
        p.use_smooth = True
    mesh.update()
    obj = bpy.data.objects.new(name, mesh)
    collection.objects.link(obj)
    return obj


# Ripple events: (frame, x, y, amplitude) -- the claw's breach, the crown, the shoulders.
RIPPLES: List[Tuple[float, float, float, float]] = []


def pool_nodes(proximity_collection) -> "bpy.types.NodeTree":
    """Geometry nodes on the pool: expanding ripple rings from the breach events and a
    meniscus that rides up round whatever of the Hollow pierces the surface. Writes the
    'rip' (crest) and 'near' (closeness to the body) attributes for the shader."""
    tree = bpy.data.node_groups.new("PoolSurface", "GeometryNodeTree")
    tree.interface.new_socket("Geometry", in_out="INPUT", socket_type="NodeSocketGeometry")
    tree.interface.new_socket("Geometry", in_out="OUTPUT", socket_type="NodeSocketGeometry")
    nb = NB(tree)
    gin = nb.node("NodeGroupInput")
    gout = nb.node("NodeGroupOutput")
    pos = nb.node("GeometryNodeInputPosition").outputs[0]
    px, py, _ = nb.sep(pos)
    t = nb.node("GeometryNodeInputSceneTime").outputs["Frame"]
    height = None
    for frame, x0, y0, amp in [(f, x, y - WELL_Y, a) for f, x, y, a in RIPPLES]:
        d = nb.math("SQRT", nb.math("ADD", nb.math("POWER", nb.math("SUBTRACT", px, x0), 2.0), nb.math("POWER", nb.math("SUBTRACT", py, y0), 2.0)))
        age = nb.math("MAXIMUM", nb.math("DIVIDE", nb.math("SUBTRACT", t, frame), FPS), 0.0)
        front = nb.math("MULTIPLY", age, 0.55)
        phase = nb.math("MULTIPLY", nb.math("SUBTRACT", d, front), 2.0 * math.pi / 0.16)
        env = nb.math("MULTIPLY", nb.math("EXPONENT", nb.math("MULTIPLY", nb.math("ABSOLUTE", nb.math("SUBTRACT", d, front)), -9.0)),
                      nb.math("EXPONENT", nb.math("MULTIPLY", age, -1.1)))
        started = nb.math("GREATER_THAN", t, frame)
        wave = nb.math("MULTIPLY", nb.math("MULTIPLY", nb.math("COSINE", phase), env), nb.math("MULTIPLY", started, amp))
        height = wave if height is None else nb.math("ADD", height, wave)
    if height is None:
        height = nb.value(0.0)
    info = nb.node("GeometryNodeCollectionInfo", transform_space="RELATIVE")
    info.inputs["Collection"].default_value = proximity_collection
    realize = nb.node("GeometryNodeRealizeInstances")
    nb.link(info.outputs[0], realize.inputs[0])
    prox = nb.node("GeometryNodeProximity", target_element="FACES")
    nb.link(realize.outputs[0], prox.inputs[0])
    nb.link(pos, prox.inputs["Source Position"])
    dist = prox.outputs["Distance"]
    near = nb.math("EXPONENT", nb.math("MULTIPLY", dist, -1.0 / 0.07))
    meniscus = nb.math("MULTIPLY", nb.math("EXPONENT", nb.math("MULTIPLY", dist, -1.0 / 0.05)), 0.035)
    lift = nb.math("ADD", height, meniscus)
    setp = nb.node("GeometryNodeSetPosition")
    nb.link(gin.outputs[0], setp.inputs["Geometry"])
    nb.link(nb.comb(0.0, 0.0, lift), setp.inputs["Offset"])
    store_rip = nb.node("GeometryNodeStoreNamedAttribute", data_type="FLOAT", domain="POINT")
    store_rip.inputs["Name"].default_value = "rip"
    nb.link(setp.outputs[0], store_rip.inputs["Geometry"])
    nb.link(height, store_rip.inputs["Value"])
    store_near = nb.node("GeometryNodeStoreNamedAttribute", data_type="FLOAT", domain="POINT")
    store_near.inputs["Name"].default_value = "near"
    nb.link(store_rip.outputs[0], store_near.inputs["Geometry"])
    nb.link(near, store_near.inputs["Value"])
    nb.link(store_near.outputs[0], gout.inputs[0])
    return tree


def funnel_mesh(name: str, collection):
    radii = []
    r = TROUGH_R
    while r < FUNNEL_R:
        radii.append(r)
        r += max(0.04, 0.05 * r)
    radii.append(FUNNEL_R)
    segs = SEGMENTS
    verts = []
    for i in range(segs):
        a = 2.0 * math.pi * i / segs
        for r in radii:
            verts.append((r * math.cos(a), r * math.sin(a), funnel_z(r)))
    n = len(radii)
    faces = []
    for i in range(segs):
        j = (i + 1) % segs
        for k in range(n - 1):
            faces.append((i * n + k, j * n + k, j * n + k + 1, i * n + k + 1))
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata(verts, [], faces)
    for p in mesh.polygons:
        p.use_smooth = True
    mesh.update()
    obj = bpy.data.objects.new(name, mesh)
    collection.objects.link(obj)
    return obj


def key_prop(obj, prop: str, keys: Sequence[Tuple[float, float]]) -> None:
    for frame, value in keys:
        obj[prop] = value
        obj.keyframe_insert(f'["{prop}"]', frame=frame)


def build_well(look: str, ripples) -> Dict[str, object]:
    coll = bpy.data.collections.new("Well")
    bpy.context.scene.collection.children.link(coll)
    RIPPLES[:] = ripples
    funnel = funnel_mesh("well_funnel", coll)
    funnel.data.materials.append(vortex_material(look))
    lip = lathe("well_lip", lip_profile(), collection=coll)
    lip.data.materials.append(lip_material(look))
    pool = pool_mesh("well_pool", coll)
    pool.data.materials.append(pool_material(look))
    prox = bpy.data.collections.new("HollowProximity")
    for obj in S.parts:
        if obj.name.split(".")[0] in ("torso", "arm", "leg", "skull", "face_mask", "jaw", "pauldron", "vambrace", "palm", "knuckles") or obj.name.startswith(("membrane", "claw_", "wing_")):
            prox.objects.link(obj)
    for obj in (funnel, lip, pool):
        obj.location.y = WELL_Y
    gn = pool.modifiers.new("Surface", "NODES")
    gn.node_group = pool_nodes(prox)
    if look == "cel":
        # The lip carries the ink line too.
        outline = lip.modifiers.new("Outline", "SOLIDIFY")
        outline.thickness = 0.006
        outline.offset = 1.0
        outline.use_flip_normals = True
        outline.use_rim = False
        outline.material_offset = 1
        lip.data.materials.append(S.materials["outline"])
    # Spin (radians of swirl at 1.6 m) slows as the Well settles; 'settle' dims the
    # after-glow of the fall back to the Well's resting light.
    spin_keys = []
    angle, speed = 0.0, 0.050
    for frame in range(1, PICTURE_END + 2):
        spin_keys.append((frame, angle))
        settle_speed = 0.0105 + (0.050 - 0.0105) * math.exp(-(frame - 1) / 26.0)
        angle += settle_speed
    for obj in (funnel, lip, pool):
        key_prop(obj, "swirl", spin_keys[::2])
        key_prop(obj, "settle", [(1, 1.55), (18, 1.25), (F_SETTLED, 1.0), (F_BREACH, 1.0), (F_BREACH + 4, 1.06), (F_BREACH + 30, 1.0), (F_EYES - 1, 1.0), (F_EYES + 2, 0.86), (PICTURE_END, 0.84)])
        if obj.animation_data and obj.animation_data.action:
            for fc in G_fcurves(obj):
                for kp in fc.keyframe_points:
                    kp.interpolation = "BEZIER" if fc.data_path.endswith('settle"]') else "LINEAR"
    return {"funnel": funnel, "lip": lip, "pool": pool, "collection": coll}


def G_fcurves(obj):
    """F-curves of an object's action (Blender 5 layered actions or the legacy list)."""
    action = obj.animation_data.action
    if hasattr(action, "fcurves") and len(getattr(action, "fcurves", [])):
        return list(action.fcurves)
    curves = []
    for layer in getattr(action, "layers", []):
        for strip in layer.strips:
            for bag in strip.channelbags:
                curves.extend(bag.fcurves)
    return curves


# --------------------------------------------------------------------------------------
# Lights: mostly the vortex from below, then the ember eyes
# --------------------------------------------------------------------------------------


def aim_object(obj, target: Vector) -> None:
    direction = Vector(target) - obj.location
    obj.rotation_euler = direction.to_track_quat("-Z", "Y").to_euler()


def add_light(name: str, kind: str, location, energy: float, colour, *, size: float = 0.1, target=None, shadow: bool = True, collection=None, volume: float = 1.0):
    data = bpy.data.lights.new(name, kind)
    data.energy = energy
    data.color = colour[:3]
    data.use_shadow = shadow
    data.volume_factor = volume
    if kind == "AREA":
        data.shape = "DISK"
        data.size = size
    else:
        data.shadow_soft_size = size
    obj = bpy.data.objects.new(name, data)
    (collection or bpy.context.scene.collection).objects.link(obj)
    obj.location = location
    if target is not None:
        aim_object(obj, Vector(target))
    return obj


def bone_anchor(name: str, bone: str, world: Vector, collection):
    """An empty riding a bone, placed at a world point of the rest pose."""
    G.apply_pose({})
    bpy.context.view_layer.update()
    obj = bpy.data.objects.new(name, None)
    collection.objects.link(obj)
    obj.parent = S.rig
    obj.parent_type = "BONE"
    obj.parent_bone = bone
    bpy.context.view_layer.update()
    obj.matrix_world = Matrix.Translation(world)
    return obj


# Energies per look (W). Cel bands read the light level, so cel runs a little hotter.
LIGHTS = {
    "cel": {"pool": 210.0, "under": 60.0, "wall": 18.0, "bounce": 30.0, "key": 16.0, "eye": 1.6, "core": 0.3},
    "cg": {"pool": 130.0, "under": 40.0, "wall": 14.0, "bounce": 24.0, "key": 11.0, "eye": 0.45, "core": 0.3},
}


def build_lights(look: str) -> Dict[str, object]:
    coll = bpy.data.collections.new("Lights")
    bpy.context.scene.collection.children.link(coll)
    e = LIGHTS[look]
    lights: Dict[str, object] = {}
    lilac = LILAC if look == "cel" else (0.74, 0.64, 1.0)
    pool = add_light("L_pool", "AREA", (0.0, WELL_Y, POOL_Z + 0.01), e["pool"], lilac, size=POOL_R * 1.9, collection=coll)
    pool.rotation_euler = (math.pi, 0.0, 0.0)  # face up
    lights["pool"] = pool
    under = add_light("L_pool_core", "AREA", (0.0, WELL_Y + 0.05, POOL_Z + 0.02), e["under"], (0.85, 0.75, 1.0), size=0.7, collection=coll, shadow=True)
    under.rotation_euler = (math.pi, 0.0, 0.0)
    if look == "cg":
        # A 2 m light right under the body puts a broad grey sheen on every rough
        # surface; keep its diffuse and let the smaller lights draw the wet highlights.
        pool.data.specular_factor = 0.3
        under.data.specular_factor = 0.3
    lights["under"] = under
    for i, deg in enumerate((35.0, 150.0, 265.0)):
        a = math.radians(deg)
        lights[f"wall{i}"] = add_light(f"L_wall_{i}", "AREA", (3.4 * math.cos(a), WELL_Y + 3.4 * math.sin(a), 0.55), e["wall"], (0.45, 0.30, 1.0), size=2.5, target=(0.0, 0.0, 0.55), shadow=False, collection=coll, volume=0.0)
    lights["bounce"] = add_light("L_bounce", "AREA", (0.35, -2.7, 0.22), e["bounce"], (0.52, 0.40, 1.0), size=2.2, target=(0.0, -0.6, 0.55), collection=coll, volume=0.0)
    lights["key"] = add_light("L_moon", "AREA", (-1.6, -2.2, 3.2), e["key"], (0.62, 0.66, 1.0), size=1.2, target=(0.0, -0.4, 0.8), collection=coll, volume=0.0)
    head = S.rig.data.bones["head"]
    for sign, side in ((1, "L"), (-1, "R")):
        at = D.EYE_POINTS[sign] + Vector((0.0, -0.012, 0.0))
        anchor = bone_anchor(f"eye_anchor.{side}", "head", at, coll)
        light = add_light(f"L_eye.{side}", "POINT", (0.0, 0.0, 0.0), 0.0, EYE_EMBER, size=0.004, collection=coll, volume=0.6)
        light.parent = anchor
        lights[f"eye{side}"] = light
    core_world = Vector((0.0, -0.20, 1.34))
    anchor = bone_anchor("core_anchor", "chest", core_world, coll)
    core = add_light("L_core", "POINT", (0.0, 0.0, 0.0), e["core"], EMBER, size=0.03, collection=coll, volume=0.3)
    core.parent = anchor
    lights["core"] = core
    return lights


# --------------------------------------------------------------------------------------
# Render settings and compositing
# --------------------------------------------------------------------------------------


def setup_render(look: str, res: int, samples: Optional[int]) -> None:
    sc = bpy.context.scene
    sc.render.engine = "BLENDER_EEVEE"
    sc.render.resolution_x, sc.render.resolution_y = 1920, 1080
    sc.render.resolution_percentage = res
    sc.render.fps = FPS
    sc.frame_start, sc.frame_end = 1, PICTURE_END
    sc.render.film_transparent = False
    sc.render.image_settings.file_format = "PNG"
    sc.render.image_settings.color_mode = "RGB"
    sc.render.image_settings.color_depth = "8"
    world = bpy.data.worlds.new("Void")
    world.use_nodes = True
    bg = world.node_tree.nodes["Background"]
    bg.inputs["Color"].default_value = (0.004, 0.002, 0.010, 1.0)
    bg.inputs["Strength"].default_value = 1.0
    sc.world = world
    ee = sc.eevee
    ee.taa_render_samples = samples or (48 if look == "cel" else 96)
    ee.use_shadows = True
    ee.shadow_ray_count = 2
    ee.shadow_step_count = 8
    ee.use_raytracing = look == "cg"
    ee.use_volumetric_shadows = True
    ee.volumetric_tile_size = "4"
    ee.volumetric_samples = 64
    ee.volumetric_end = 40.0
    if look == "cel":
        sc.view_settings.view_transform = "Standard"
        sc.render.use_motion_blur = False
    else:
        sc.view_settings.view_transform = "AgX"
        for look_name in ("AgX - Medium High Contrast", "Medium High Contrast"):
            try:
                sc.view_settings.look = look_name
                break
            except TypeError:
                continue
        print("VIEW", sc.view_settings.view_transform, sc.view_settings.look)
        sc.render.use_motion_blur = True
        sc.render.motion_blur_shutter = 0.5
        ee.motion_blur_steps = 4
    sc.view_settings.exposure = 0.0 if look == "cel" else -0.4
    build_compositor(look)


def grain_image(size: int = 1024, seed: int = 7):
    """A tileable, seeded film-grain plate (mean zero around 0.5)."""
    import numpy as np

    rng = np.random.default_rng(seed)
    noise = rng.normal(0.0, 1.0, (size, size)).astype(np.float32)
    # Soften a touch so the grain clumps like film rather than single-pixel sparkle.
    noise = (noise + np.roll(noise, 1, 0) * 0.5 + np.roll(noise, 1, 1) * 0.5) / 2.0
    img = bpy.data.images.new("grain", size, size, float_buffer=True)
    px = np.empty((size, size, 4), dtype=np.float32)
    px[..., 0] = px[..., 1] = px[..., 2] = 0.5 + 0.18 * noise
    px[..., 3] = 1.0
    img.pixels.foreach_set(px.ravel())
    img.pack()
    return img


def build_compositor(look: str) -> None:
    sc = bpy.context.scene
    tree = bpy.data.node_groups.new("Comp", "CompositorNodeTree")
    sc.compositing_node_group = tree
    tree.interface.new_socket("Image", in_out="OUTPUT", socket_type="NodeSocketColor")
    nb = NB(tree)
    rl = nb.node("CompositorNodeRLayers")
    out = nb.node("NodeGroupOutput")
    glare = nb.node("CompositorNodeGlare")
    glare.inputs["Type"].default_value = "Bloom"
    glare.inputs["Quality"].default_value = "High"
    glare.inputs["Threshold"].default_value = 0.85 if look == "cel" else 1.0
    glare.inputs["Strength"].default_value = 0.55 if look == "cel" else 0.45
    glare.inputs["Size"].default_value = 0.62
    nb.link(rl.outputs["Image"], glare.inputs["Image"])
    image = glare.outputs[0]
    if look == "cg":
        lens = nb.node("CompositorNodeLensdist")
        lens.inputs["Dispersion"].default_value = 0.012
        lens.inputs["Distortion"].default_value = -0.004
        nb.link(image, lens.inputs["Image"])
        image = lens.outputs[0]
    # Vignette: a wide soft ellipse, multiplied in.
    mask = nb.node("CompositorNodeEllipseMask")
    mask.inputs["Size"].default_value = (0.92, 0.80)
    blur = nb.node("CompositorNodeBlur")
    blur.inputs["Size"].default_value = (260, 260)
    nb.link(mask.outputs[0], blur.inputs["Image"])
    strength = 0.42 if look == "cel" else 0.55
    vig = nb.maprange(blur.outputs[0], 0.0, 1.0, 1.0 - strength, 1.0)
    image = _multiply(nb, image, vig)
    if look == "cg":
        plate = nb.node("CompositorNodeImage")
        plate.image = grain_image()
        move = nb.node("CompositorNodeTranslate", name="GrainOffset")
        move.inputs["Extension X"].default_value = "Repeat"
        move.inputs["Extension Y"].default_value = "Repeat"
        nb.link(plate.outputs[0], move.inputs["Image"])
        rng = random.Random(11)
        for frame in range(1, PICTURE_END + 1):
            move.inputs["X"].default_value = rng.uniform(0, 1024)
            move.inputs["Y"].default_value = rng.uniform(0, 1024)
            move.inputs["X"].keyframe_insert("default_value", frame=frame)
            move.inputs["Y"].keyframe_insert("default_value", frame=frame)
        # Grain sits mostly in the mids, like film: overlay-ish, scaled by luminance.
        grain = nb.mix(0.10, (0.5, 0.5, 0.5, 1.0), move.outputs[0])
        image = nb.mix(1.0, image, grain, blend="OVERLAY")
    nb.link(image, out.inputs[0])


def _multiply(nb: NB, image, factor):
    n = nb.node("ShaderNodeMix", data_type="RGBA", blend_type="MULTIPLY")
    sockets = {s.identifier: s for s in n.inputs}
    sockets["Factor_Float"].default_value = 1.0
    nb.put(sockets["A_Color"], image)
    nb.put(sockets["B_Color"], _grey(nb, factor))
    return {s.identifier: s for s in n.outputs}["Result_Color"]


def _grey(nb: NB, value):
    n = nb.node("CompositorNodeCombineColor")
    for i in range(3):
        nb.put(n.inputs[i], value)
    n.inputs[3].default_value = 1.0
    return n.outputs[0]


# --------------------------------------------------------------------------------------
# Animation: keyed poses -> monotone splines -> per-channel lag -> damped springs
# --------------------------------------------------------------------------------------

Pose = Dict[str, Tuple[float, float, float]]

# Overlap: channels sample the keyed track this many frames late, so the shoulders lead,
# the neck and skull follow, and the wings and the free arm trail behind.
LAGS: Dict[str, float] = {
    "spine": 1.0, "chest": 2.0, "neck": 4.0, "head": 6.0, "jaw": 7.0,
    "shoulder.L": 3.0, "shoulder.R": 2.0, "upper_arm.L": 5.0, "forearm.L": 7.0, "hand.L": 9.0,
    **{f"claw_{i}.L": 10.0 for i in range(1, 5)},
}
for _side in "LR":
    for _i, _base in enumerate(("wing_root", "wing_arm", "wing_fore", "wing_finger_1", "wing_finger_2", "wing_finger_3")):
        LAGS[f"{_base}.{_side}"] = 3.0 + 1.5 * _i


def sample_lagged(keys, frame: float) -> Pose:
    base = G.sample_keys(keys, frame)
    cache: Dict[float, Pose] = {}
    for name, lag in LAGS.items():
        if name in base and lag:
            f = frame - lag
            if f not in cache:
                cache[f] = G.sample_keys(keys, f)
            base[name] = cache[f].get(name, base[name])
    return base


def breath(frame: float) -> Pose:
    """A slow heavy breath once it has risen: the ribs heave, the shoulders lift."""
    amount = smooth((frame - F_TOP + 6) / 14.0)
    if amount <= 0.0:
        return {}
    phase = 2.0 * math.pi * (frame - F_TOP) / 52.0
    s = math.sin(phase)
    s2 = math.sin(phase - 0.6)
    return {
        "chest": (-1.6 * s * amount, 0.0, 0.0),
        "spine": (-0.6 * s * amount, 0.0, 0.0),
        "shoulder.L": (0.0, 0.0, 1.2 * s2 * amount),
        "shoulder.R": (0.0, 0.0, -1.2 * s2 * amount),
        "_loc": (0.0, 0.0, 0.006 * s * amount),
    }


def claws_pose(side: str, curl: float, spread: float = 0.0, hook: float = 0.0, stagger: float = 0.0) -> Pose:
    """Curl (+X, along the claw row), fan (Z) and hook (an even Z swing) of four claws;
    stagger offsets each claw's curl a little so they never read as one plate."""
    sign = 1 if side == "L" else -1
    return {f"claw_{i + 1}.{side}": (curl + stagger * (i - 1.5), 0.0, sign * (spread * (i - 1.5) + hook)) for i in range(4)}


def face_direction() -> Vector:
    head = G.pose_bone_world("head").to_3x3()
    bone = S.rig.data.bones["head"]
    rest_dir = bone.matrix_local.to_3x3().inverted() @ Vector((0.0, -1.0, 0.0))
    return (head @ rest_dir).normalized()


def eye_midpoint() -> Vector:
    pb = S.rig.pose.bones["head"]
    m = S.rig.matrix_world @ pb.matrix @ pb.bone.matrix_local.inverted()
    return (m @ D.EYE_POINTS[1] + m @ D.EYE_POINTS[-1]) * 0.5


def solve_stare(pose: Pose, camera: Vector, tilt_down: float) -> Pose:
    """Head pitch and yaw so the sockets look down the lens, with the face aimed
    `tilt_down` degrees below it (chin down, the brow over the sockets)."""
    best = dict(pose)
    span = 30.0
    for _ in range(4):
        for axis in (0, 1):
            scores = []
            for k in range(-24, 25):
                delta = span * k / 24.0
                h = list(best["head"])
                h[axis] += delta
                G.evaluate({**best, "head": tuple(h)})
                d = (camera - eye_midpoint()).normalized()
                right = d.cross(Vector((0.0, 0.0, 1.0))).normalized()
                want = Quaternion(right, math.radians(-tilt_down)) @ d
                scores.append((face_direction().dot(want), delta))
            step = max(scores)[1]
            best["head"] = tuple(v + (step if i == axis else 0.0) for i, v in enumerate(best["head"]))
        span *= 0.25
    G.apply_pose({})
    return best


# --- Where things are -------------------------------------------------------------------

GRIP_THETA = math.radians(253.0)   # where the claw takes the lip: near side, screen left
GRIP_R = LIP_C + 0.005


def grip_crest() -> Vector:
    return Vector((GRIP_R * math.cos(GRIP_THETA), WELL_Y + GRIP_R * math.sin(GRIP_THETA), lip_surface_z(GRIP_THETA, GRIP_R)))


def radial(theta: float) -> Vector:
    return Vector((math.cos(theta), math.sin(theta), 0.0))


# Camera path: (frame, camera, aim point, focal length). Low across the Well, then a slow
# push that cranes up to the skull's height for the stare.
CAMERA_KEYS: Tuple[Tuple[int, Tuple[float, float, float], Tuple[float, float, float], float], ...] = (
    (1, (0.85, -2.75, 0.52), (0.05, 0.15, 0.02), 24.0),
    (F_BREACH, (0.72, -2.52, 0.54), (-0.12, -0.30, 0.10), 24.5),
    (F_GRIP, (0.52, -2.32, 0.62), (-0.24, -0.66, 0.16), 26.0),
    (F_CROWN + 10, (0.30, -2.14, 0.78), (-0.14, -0.70, 0.30), 28.0),
    (F_TOP, (0.12, -1.96, 0.96), (-0.08, -0.70, 0.47), 30.5),
    (F_EYES, (0.08, -1.98, 1.02), (-0.07, -0.69, 0.50), 30.0),
    (PICTURE_END, (0.06, -1.86, 1.00), (-0.06, -0.68, 0.54), 32.5),
)


def camera_at(frame: float) -> Tuple[Vector, Vector, float]:
    keys = tuple(G.Key(f, {"cam": c, "aim": a, "lens": (l, 0.0, 0.0)}) for f, c, a, l in CAMERA_KEYS)
    pose = G.sample_keys(keys, frame)
    # A barely-there drift so the dolly never feels mechanical.
    drift = Vector((0.004 * math.sin(frame * 0.071 + 0.4), 0.0, 0.003 * math.sin(frame * 0.053 + 1.3)))
    return Vector(pose["cam"]) + drift, Vector(pose["aim"]), pose["lens"][0]


def build_camera() -> object:
    coll = bpy.context.scene.collection
    data = bpy.data.cameras.new("ShotCam")
    data.sensor_width = 36.0
    data.sensor_fit = "HORIZONTAL"
    data.clip_start = 0.02
    data.clip_end = 80.0
    cam = bpy.data.objects.new("ShotCam", data)
    coll.objects.link(cam)
    aim = bpy.data.objects.new("ShotCam_aim", None)
    coll.objects.link(aim)
    track = cam.constraints.new("TRACK_TO")
    track.target = aim
    track.track_axis = "TRACK_NEGATIVE_Z"
    track.up_axis = "UP_Y"
    for frame in range(1, PICTURE_END + 1):
        loc, at, lens = camera_at(frame)
        cam.location = loc
        aim.location = at
        data.lens = lens
        cam.keyframe_insert("location", frame=frame)
        aim.keyframe_insert("location", frame=frame)
        data.keyframe_insert("lens", frame=frame)
    bpy.context.scene.camera = cam
    return cam


# --- The performance --------------------------------------------------------------------

# A less hunched body than the game's idle: it climbs, leaning toward the lens. The wing
# roots sweep back a little so the right one clears the pauldron while that arm is raised.
CLIMB_BODY: Pose = {
    "wing_root.R": (-34.0, 0.0, 0.0), "wing_root.L": (-12.0, 0.0, 0.0),
    "hips": (20.0, 0.0, 0.0), "spine": (9.0, 0.0, 0.0), "chest": (6.0, 0.0, 0.0),
    "neck": (26.0, 0.0, 0.0), "head": (-30.0, 0.0, 0.0), "jaw": (0.0, 0.0, 0.0),
    "upper_arm.L": (30.0, 0.0, 16.0), "forearm.L": (34.0, 0.0, 0.0), "hand.L": (8.0, 0.0, 0.0),
    "thigh.L": (-34.0, 0.0, 4.0), "shin.L": (-46.0, 0.0, 0.0), "foot.L": (-30.0, 0.0, 0.0),
    "thigh.R": (-44.0, 0.0, -3.0), "shin.R": (-36.0, 0.0, 0.0), "foot.R": (-36.0, 0.0, 0.0),
}


# Wings folded tight for the climb: shut, but with the wing arms laid back along the
# shoulder blades so the hooks ride below the crown and the skull breaks the light first.
WING_TIGHT_AIMS: Dict[str, Tuple[float, float, float]] = {
    "wing_arm": (0.26, 0.90, -0.34),
    "wing_fore": (0.10, 0.40, -0.91),
    "wing_finger_1": (0.19, 0.42, -0.89),
    "wing_finger_2": (0.15, 0.38, -0.91),
    "wing_finger_3": (0.11, 0.34, -0.93),
}


# Waypoints from folded tight to the cloak fold: the wing forearms swing up behind the
# shoulders (back, then up, then forward beside the skull) instead of out to the sides.
WING_RISE_1: Dict[str, Tuple[float, float, float]] = {
    "wing_arm": (0.24, 0.80, 0.55),
    "wing_fore": (0.08, 0.95, 0.15),
    "wing_finger_1": (0.22, 0.55, -0.80),
    "wing_finger_2": (0.18, 0.52, -0.83),
    "wing_finger_3": (0.12, 0.50, -0.86),
}
WING_RISE_2: Dict[str, Tuple[float, float, float]] = {
    "wing_arm": (0.22, 0.65, 0.73),
    "wing_fore": (0.14, 0.25, 0.96),
    "wing_finger_1": (0.27, 0.40, -0.87),
    "wing_finger_2": (0.20, 0.45, -0.87),
    "wing_finger_3": (0.11, 0.52, -0.85),
}


def build_performance(camera_obj) -> Dict[str, object]:
    """Key the Hollow's rise, run it through lag and springs, and bake it."""
    hunch = D.aim_pose(D.HUNCH_BODY, D.WING_CLOAK_AIMS)
    crest = grip_crest()
    out = radial(GRIP_THETA)
    up = Vector((0.0, 0.0, 1.0))

    def body(over: Pose, wings=None) -> Pose:
        return D.aim_pose(D.body(CLIMB_BODY, over), wings or WING_TIGHT_AIMS, hunch)

    compat: List[Optional[Euler]] = [None]

    def hand(at: Vector, fingers: Vector, front: Vector) -> Pose:
        rot = Vector(hand_rotation(fingers, front))
        e = Euler(tuple(math.radians(v) for v in rot), "YZX")
        if compat[0] is not None:
            bone = S.rig.data.bones["ik_target.R"]
            y = Vector(fingers).normalized()
            z = (Vector(front) - y * Vector(front).dot(y)).normalized()
            world = Matrix((y.cross(z).normalized(), y, z)).transposed()
            e = (bone.matrix_local.to_3x3().inverted() @ world).to_euler("YZX", compat[0])
        compat[0] = e
        return {"_ik": (1.0, 0.0, 0.0), "_ikloc": target_local(at), "ik_target.R": tuple(math.degrees(a) for a in e)}

    grip_wrist = crest - out * 0.085 + up * 0.115
    grip_fingers = (out - up * 0.60).normalized()
    grip_front = up.cross(grip_fingers)
    # Hand path: under the light, through it claws first, splaying as it arcs out, then
    # down onto the lip and closing.
    h_deep = hand(Vector((-0.22, -0.52, -0.40)), Vector((0.05, -0.15, 1.0)), Vector((1.0, 0.0, 0.0)))
    h_breach = hand(Vector((-0.24, -0.55, 0.10)), Vector((0.02, -0.25, 1.0)), Vector((1.0, 0.0, 0.0)))
    h_high = hand(Vector((-0.27, -0.60, 0.30)), Vector((-0.12, -0.50, 1.0)), Vector((1.0, 0.0, 0.0)))
    h_arc = hand(Vector((-0.33, -0.74, 0.30)), (out * 1.0 + up * 0.25).normalized(), up.cross(out))
    h_over = hand(grip_wrist + up * 0.09 + out * 0.02, (out - up * 0.45).normalized(), up.cross(out))
    h_grip = hand(grip_wrist, grip_fingers, grip_front)
    h_set = hand(grip_wrist - up * 0.012, grip_fingers, grip_front)

    bunched = claws_pose("R", 0.0, spread=-2.0, stagger=6.0)
    splay = claws_pose("R", 0.0, spread=7.0, hook=-14.0, stagger=-5.0)
    reach = claws_pose("R", 0.0, spread=4.0, hook=-6.0, stagger=-2.0)
    grip = claws_pose("R", 0.0, spread=2.0, hook=48.0, stagger=1.5)
    dig = claws_pose("R", 0.0, spread=1.5, hook=56.0, stagger=2.0)
    claws_l = claws_pose("L", 10.0, spread=3.0, hook=10.0)

    hang_l = {"upper_arm.L": (58.0, 0.0, 26.0), "forearm.L": (18.0, 0.0, 0.0), "hand.L": (6.0, 0.0, 0.0), **claws_l}
    deep = body({"_loc": (0.0, -0.16, -2.25), "hips": (10.0, 0.0, 0.0), "chest": (4.0, 8.0, 12.0), "neck": (34.0, 0.0, 6.0), "head": (6.0, 0.0, 0.0), **hang_l})
    reaching = body({"_loc": (0.0, -0.18, -1.80), "hips": (10.0, 0.0, 0.0), "chest": (4.0, 8.0, 14.0), "neck": (34.0, 0.0, 8.0), "head": (8.0, 0.0, 0.0), **hang_l})
    bracing = body({"_loc": (0.0, -0.20, -1.73), "hips": (12.0, 0.0, 0.0), "chest": (6.0, 4.0, 8.0), "neck": (34.0, 0.0, 4.0), "head": (8.0, 0.0, 0.0), **hang_l})
    gather = D.add_pose(bracing, {"_loc": (0.0, 0.0, -0.035), "chest": (3.0, 0.0, 0.0), "neck": (2.0, 0.0, 0.0)})
    pull = body({"_loc": (0.0, -0.20, -1.64), "hips": (12.0, 0.0, 0.0), "chest": (7.0, 0.0, 4.0), "neck": (34.0, 0.0, 0.0), "head": (8.0, 0.0, 0.0), **hang_l})
    crown = body({"_loc": (0.0, -0.20, -1.46), "hips": (15.0, 0.0, 0.0), "chest": (6.0, -2.0, 2.0), "neck": (30.0, 0.0, 0.0), "head": (4.0, 0.0, 0.0), **hang_l})
    rising = D.aim_pose(D.body(CLIMB_BODY, {"_loc": (0.0, -0.19, -1.18), "hips": (19.0, 0.0, 0.0), "chest": (4.0, -2.0, 0.0), "neck": (22.0, 0.0, 0.0), "head": (-6.0, 0.0, 0.0),
                   **hang_l, "upper_arm.L": (50.0, 0.0, 28.0), "forearm.L": (22.0, 0.0, 0.0)}), D.WING_SHUT_AIMS, hunch)
    top = body({"_loc": (0.0, -0.18, -1.02), "hips": (22.0, 0.0, 0.0), "spine": (5.0, 0.0, 0.0), "chest": (2.0, -3.0, -2.0), "neck": (14.0, 0.0, 0.0), "head": (-12.0, 0.0, 0.0),
                **hang_l, "upper_arm.L": (46.0, 0.0, 34.0), "forearm.L": (24.0, 0.0, 0.0)}, D.WING_SHUT_AIMS)
    top_cloak = D.aim_pose(D.body(CLIMB_BODY, {k: v for k, v in top.items() if not k.startswith("wing")}), D.WING_CLOAK_AIMS, hunch)
    settle = D.add_pose(top, {"_loc": (0.0, 0.0, -0.018), "chest": (1.5, 0.0, 0.0), "neck": (1.0, 0.0, 0.0)})
    cam_eyes, _, _ = camera_at(F_EYES + 4)
    stare = solve_stare({**top_cloak, **h_set, **dig}, cam_eyes, tilt_down=9.0)
    stare = D.add_pose(stare, {"neck": (-4.0, 0.0, 0.0), "chest": (-1.5, 0.0, 0.0)})
    stare = solve_stare(stare, cam_eyes, tilt_down=9.0)
    stare_jaw = D.add_pose(stare, {"jaw": (-5.0, 0.0, 0.0)})

    path = (D.WING_SHUT_AIMS, WING_RISE_1, WING_RISE_2, D.WING_CLOAK_AIMS)

    def lerp_aims(t: float) -> Dict[str, Tuple[float, float, float]]:
        x = max(0.0, min(1.0, t)) * (len(path) - 1)
        i = min(len(path) - 2, int(x))
        f = x - i
        a, b = path[i], path[i + 1]
        return {k: tuple(p + (q - p) * f for p, q in zip(a[k], b[k])) for k in a}

    previous: List[Pose] = [top]

    def cloak(pose: Pose, t: float) -> Pose:
        """The wings ride up from folded tight into the cloak fold along a direct path:
        the aims are blended, not the Euler angles, so they never swing wide."""
        bare = {k: v for k, v in pose.items() if not k.startswith("wing") or k.startswith("wing_root")}
        out = D.aim_pose(bare, lerp_aims(t), previous[0])
        previous[0] = out
        return out

    settle = cloak(settle, 0.10)
    lift = cloak(top, 0.38)
    lift_b = cloak(D.mix_pose(top, stare, 0.45), 0.70)
    stare_mid = cloak(stare, 0.92)
    stare_jaw = cloak(stare_jaw, 1.0)

    K = G.Key
    keys = (
        K(1, {**deep, **h_deep, **bunched}),
        K(F_BREACH - 14, {**deep, **h_deep, **bunched}),
        K(F_BREACH + 4, {**D.mix_pose(deep, reaching, 0.5), **h_breach, **bunched}),
        K(F_REACH - 4, {**reaching, **h_high, **splay}),
        K(F_REACH + 8, {**reaching, **h_arc, **reach}),
        K(F_GRIP - 4, {**bracing, **h_over, **reach}),
        K(F_GRIP, {**bracing, **h_grip, **grip}),
        K(F_GRIP + 5, {**bracing, **h_set, **dig}),
        K(F_PULL, {**gather, **h_set, **dig}),
        K(F_CROWN, {**pull, **h_set, **dig}),
        K(F_CROWN + 16, {**crown, **h_set, **dig}),
        K(F_TOP - 22, {**rising, **h_set, **dig}),
        K(F_TOP, {**top, **h_set, **dig}),
        K(F_TOP + 6, {**settle, **h_set, **dig}),
        K(F_LIFT, {**lift, **h_set, **dig}),
        K(F_LIFT + 9, {**lift_b, **h_set, **dig}),
        K(F_EYES - 3, {**stare_mid, **h_set, **dig}),
        K(F_EYES + 3, {**stare_jaw, **h_set, **dig}),
        K(PICTURE_END + 1, {**stare_jaw, **h_set, **dig}),
    )
    S.springs = dict(D.SPRINGS)
    targets = [G.add_pose(sample_lagged(keys, f), breath(f)) for f in range(1, PICTURE_END + 1)]
    poses = G.simulate_springs(targets, False, 1.0)
    bake(poses)
    key_goo(poses)
    return {"poses": poses, "keys": keys}


def key_goo(poses: Sequence[Pose]) -> None:
    """Drips ride up with the body at 70% of its speed, and cling higher while it is
    fresh out of the pool, then drain."""
    vl = bpy.context.scene
    for frame, pose in enumerate(poses, start=1):
        vl["goo_z"] = 0.7 * pose.get("_loc", (0.0, 0.0, 0.0))[2]
        vl.keyframe_insert('["goo_z"]', frame=frame)
    for frame, value in ((1, 0.25), (F_BREACH, 0.30), (F_CROWN, 0.45), (F_TOP, 0.95), (F_EYES, 0.80), (PICTURE_END, 0.72)):
        vl["goo_reach"] = value
        vl.keyframe_insert('["goo_reach"]', frame=frame)


def bake(poses: Sequence[Pose]) -> None:
    rig = S.rig
    rig.animation_data_create()
    action = bpy.data.actions.new("DU_hollow_returns")
    rig.animation_data.action = action
    for frame, pose in enumerate(poses, start=1):
        G.apply_pose(pose)
        for pb in rig.pose.bones:
            pb.keyframe_insert("rotation_euler", frame=frame)
        rig.pose.bones["root"].keyframe_insert("location", frame=frame)
        for chain in S.ik_chains:
            rig.pose.bones[chain.target].keyframe_insert("location", frame=frame)
            rig.pose.bones[chain.solver].constraints["IK"].keyframe_insert("influence", frame=frame)
            rig.pose.bones[chain.follower].constraints["Copy Rotation"].keyframe_insert("influence", frame=frame)
    for fc in G_fcurves(rig):
        for kp in fc.keyframe_points:
            kp.interpolation = "LINEAR"


# --- Heat and light cues ------------------------------------------------------------------


def key_socket(socket, keys: Sequence[Tuple[float, float]]) -> None:
    for frame, value in keys:
        socket.default_value = value
        socket.keyframe_insert("default_value", frame=frame)


def emission_socket(mat):
    for node in mat.node_tree.nodes:
        if node.bl_idname == "ShaderNodeEmission" and node.name == "Emission":
            return node.inputs["Strength"]
        if node.bl_idname == "ShaderNodeBsdfPrincipled" and node.name == "Principled BSDF":
            return node.inputs["Emission Strength"]
    raise KeyError(mat.name)


def key_heat(look: str, lights) -> None:
    """The sockets stay empty until the flare; the core and cracks smoulder until then."""
    flare = F_EYES
    eye_peak, eye_hold = (26.0, 11.0) if look == "cel" else (30.0, 12.0)
    key_socket(emission_socket(S.materials["eye"]), [(1, 0.0), (flare - 1, 0.0), (flare, eye_peak * 0.7), (flare + 2, eye_peak), (flare + 8, eye_hold), (PICTURE_END, eye_hold * 0.95)])
    core_lo, core_hi = (0.40, 0.95) if look == "cel" else (0.5, 1.1)
    key_socket(emission_socket(S.materials["energy_halo"]), [(1, 0.05), (flare - 1, 0.05), (flare + 3, 0.18), (flare + 14, 0.10)])
    key_socket(emission_socket(S.materials["energy"]), [(1, core_lo), (flare - 1, core_lo), (flare + 3, core_hi), (flare + 12, core_hi * 0.8)])
    key_socket(emission_socket(S.materials["glow"]), [(1, core_lo * 0.8), (flare - 1, core_lo * 0.8), (flare + 4, core_hi * 0.9), (flare + 14, core_hi * 0.7)])
    e = LIGHTS[look]
    for side in "LR":
        light = lights[f"eye{side}"].data
        for frame, value in [(1, 0.0), (flare - 1, 0.0), (flare + 2, e["eye"] * 2.2), (flare + 8, e["eye"]), (PICTURE_END, e["eye"] * 0.95)]:
            light.energy = value
            light.keyframe_insert("energy", frame=frame)
    core = lights["core"].data
    for frame, value in [(1, e["core"]), (flare - 1, e["core"]), (flare + 3, e["core"] * 2.4), (flare + 12, e["core"] * 1.8)]:
        core.energy = value
        core.keyframe_insert("energy", frame=frame)


# --------------------------------------------------------------------------------------
# Ink width held constant on screen (cel)
# --------------------------------------------------------------------------------------


def key_focus(look: str) -> None:
    """CG depth of field: hold the breach, rack to the claw on the lip, then onto the
    skull as it rises; focus distance is keyed per frame from the baked performance."""
    if look != "cg":
        return
    sc = bpy.context.scene
    cam = sc.camera
    cam.data.dof.use_dof = True
    cam.data.dof.aperture_fstop = 2.2
    cam.data.dof.aperture_blades = 7
    claw = S.rig.pose.bones["claw_2.R"]
    points = []
    for frame in range(1, PICTURE_END + 1):
        sc.frame_set(frame)
        claw_tip = S.rig.matrix_world @ claw.tail
        eyes = eye_midpoint()
        if frame < F_BREACH:
            target = Vector((-0.24, -0.56, 0.05))
        elif frame < F_CROWN:
            target = claw_tip
        else:
            target = claw_tip.lerp(eyes, smooth((frame - F_CROWN) / 22.0))
        points.append(target)
    for frame, target in enumerate(points, start=1):
        loc, _, _ = camera_at(frame)
        cam.data.dof.focus_distance = (target - loc).length
        cam.data.dof.keyframe_insert("focus_distance", frame=frame)


def key_ink(look: str) -> None:
    """The game draws outlines a fixed screen width; the inverted hulls here are scaled
    per frame by the camera's distance to its subject so the line stays ~CEL_OUTLINE_PX."""
    if look != "cel":
        return
    sc = bpy.context.scene
    for frame in range(1, PICTURE_END + 1):
        cam, aim, lens = camera_at(frame)
        metres_per_px = (cam - aim).length * (36.0 / lens) / 1920.0
        sc["ink"] = CEL_OUTLINE_PX * metres_per_px
        sc.keyframe_insert('["ink"]', frame=frame)
    for obj in S.parts + [bpy.data.objects["well_lip"]]:
        mod = obj.modifiers.get("Outline")
        if mod is None:
            continue
        fc = mod.driver_add("thickness")
        drv = fc.driver
        drv.type = "SCRIPTED"
        var = drv.variables.new()
        var.name = "ink"
        var.type = "SINGLE_PROP"
        var.targets[0].id_type = "SCENE"
        var.targets[0].id = sc
        var.targets[0].data_path = '["ink"]'
        drv.expression = "ink * 1.6" if obj.name == "well_lip" else "ink"


# --------------------------------------------------------------------------------------
# Dark matter: drips and strands shed as it rises
# --------------------------------------------------------------------------------------

# (bone, point in the rest pose, drip radius): claw tips, wrists, elbows, jaw, brow,
# pauldron rim, wing hooks.
def drip_emitters() -> List[Tuple[str, Vector, float]]:
    em: List[Tuple[str, Vector, float]] = []
    for i in (1, 2, 3, 4):
        em.append((f"claw_{i}.R", Vector(D.BONES[f"claw_{i}.R"].tail), 0.0055))
    for i in (1, 3):
        em.append((f"claw_{i}.L", Vector(D.BONES[f"claw_{i}.L"].tail), 0.005))
    for side, sign in (("L", 1), ("R", -1)):
        em.append((f"forearm.{side}", Vector(D.mirrored(D.JOINTS_LEFT["elbow"], sign)) + Vector((0.0, 0.04, -0.02)), 0.008))
        em.append((f"hand.{side}", Vector(D.mirrored(D.JOINTS_LEFT["wrist"], sign)) + Vector((0.0, 0.0, -0.03)), 0.007))
        em.append((f"wing_fore.{side}", Vector(D.BONES[f"wing_fore.{side}"].tail) + Vector((0.0, -0.045, 0.075)), 0.006))
        em.append((f"wing_finger_3.{side}", Vector(D.BONES[f"wing_finger_3.{side}"].tail), 0.007))
    em.append(("jaw", Vector(D.JAW[1]) + Vector((0.0, -0.01, -0.03)), 0.009))
    em.append(("head", Vector(D.SKULL_CENTER) + Vector((0.0, -0.13, -0.035)), 0.007))
    em.append(("head", Vector(D.SKULL_CENTER) + Vector((0.05, -0.1, 0.02)), 0.006))
    em.append(("upper_arm.R", Vector(D.mirrored(D.JOINTS_LEFT["shoulder"], -1)) + Vector((-0.06, -0.06, -0.06)), 0.008))
    em.append(("chest", Vector((0.0, -0.16, 1.25)), 0.008))
    return em


def emitter_tracks(emitters) -> List[List[Vector]]:
    """World position of every emitter on every frame of the baked performance."""
    tracks: List[List[Vector]] = [[] for _ in emitters]
    sc = bpy.context.scene
    for frame in range(1, PICTURE_END + 1):
        sc.frame_set(frame)
        for i, (bone, rest, _) in enumerate(emitters):
            pb = S.rig.pose.bones[bone]
            tracks[i].append(S.rig.matrix_world @ pb.matrix @ pb.bone.matrix_local.inverted() @ rest)
    return tracks


def goo_material(look: str):
    if look == "cg":
        mat, nb, out = new_material("dark_matter_cg")
        bsdf = nb.node("ShaderNodeBsdfPrincipled")
        bsdf.inputs["Base Color"].default_value = (0.002, 0.001, 0.004, 1.0)
        bsdf.inputs["Roughness"].default_value = 0.32
        bsdf.inputs["Specular IOR Level"].default_value = 0.2
        bsdf.inputs["Coat Weight"].default_value = 0.25
        bsdf.inputs["Coat Roughness"].default_value = 0.06
        nb.link(bsdf.outputs[0], out.inputs["Surface"])
        return mat
    mat, nb, out = new_material("dark_matter_cel")
    diffuse = nb.node("ShaderNodeBsdfDiffuse")
    to_rgb = nb.node("ShaderNodeShaderToRGB")
    nb.link(diffuse.outputs[0], to_rgb.inputs[0])
    lum = nb.node("ShaderNodeRGBToBW")
    nb.link(to_rgb.outputs[0], lum.inputs[0])
    facing = nb.node("ShaderNodeLayerWeight")
    facing.inputs["Blend"].default_value = 0.4
    rim = nb.ramp(facing.outputs["Facing"], [(0.0, (0.004, 0.002, 0.010)), (0.62, (0.16, 0.09, 0.36))])
    lit = nb.ramp(lum.outputs[0], [(0.0, (0, 0, 0)), (0.5, (0.18, 0.12, 0.40))])
    em = nb.node("ShaderNodeEmission")
    nb.link(nb.vmath("ADD", rim, lit), em.inputs["Color"])
    nb.link(em.outputs[0], out.inputs["Surface"])
    return mat


def drop_mesh():
    mesh = bpy.data.meshes.get("drop")
    if mesh is None:
        import bmesh

        bm = bmesh.new()
        bmesh.ops.create_uvsphere(bm, u_segments=12, v_segments=8, radius=1.0)
        # A teardrop: pull the top vertices up into a tail.
        for v in bm.verts:
            if v.co.z > 0.0:
                v.co.z *= 1.0 + 1.6 * v.co.z
                v.co.x *= 1.0 - 0.45 * v.co.z
                v.co.y *= 1.0 - 0.45 * v.co.z
        mesh = bpy.data.meshes.new("drop")
        bm.to_mesh(mesh)
        bm.free()
        for poly in mesh.polygons:
            poly.use_smooth = True
    return mesh


def build_goo(look: str) -> None:
    """Drips that gather on claws, elbows, jaw and wing hooks as they leave the pool,
    hang, stretch and fall back into it; and a few viscous strands that stretch from the
    first things out (the forearm, the jaw, the left claw) until they snap."""
    coll = bpy.data.collections.new("DarkMatter")
    bpy.context.scene.collection.children.link(coll)
    mat = goo_material(look)
    mesh = drop_mesh()
    if not mesh.materials:
        mesh.materials.append(mat)
    emitters = drip_emitters()
    tracks = emitter_tracks(emitters)
    rng = random.Random(1979)
    g = -9.0
    drops = 0
    for (bone, _, radius), track in zip(emitters, tracks):
        # Wet from when it leaves the pool; drips thin out over ~3 s.
        emerged = next((f for f in range(1, PICTURE_END + 1) if track[f - 1].z > POOL_Z + 0.03 and f > 2), None)
        if emerged is None:
            continue
        t = emerged + rng.randint(2, 8)
        while t < PICTURE_END - 4:
            age = (t - emerged) / FPS
            hang = rng.randint(5, 14)
            size = radius * rng.uniform(0.7, 1.25) * max(0.45, 1.0 - 0.18 * age)
            obj = bpy.data.objects.new(f"drip_{drops:03d}", mesh)
            coll.objects.link(obj)
            drops += 1
            jitter = Vector((rng.uniform(-1, 1), rng.uniform(-1, 1), 0.0)) * radius * 0.6
            released = None
            velocity = Vector((0.0, 0.0, 0.0))
            for f in range(max(1, t - 1), PICTURE_END + 1):
                if f < t:
                    obj.scale = (0.0, 0.0, 0.0)
                elif f < t + hang:
                    k = (f - t) / hang
                    obj.location = track[f - 1] + jitter + Vector((0.0, 0.0, -size * (0.6 + 2.2 * k)))
                    obj.scale = (size * (0.5 + 0.5 * k), size * (0.5 + 0.5 * k), size * (0.6 + 1.6 * k))
                    obj.rotation_euler = (0.0, 0.0, 0.0)
                else:
                    if released is None:
                        released = obj.location.copy()
                        prev = track[max(0, f - 3)]
                        velocity = (track[f - 2] - prev) * (FPS / 1.0) * 0.5
                        velocity.z = min(velocity.z, 0.0)
                        tf = 0.0
                    tf = (f - (t + hang)) / FPS
                    pos = released + velocity * tf + Vector((0.0, 0.0, 0.5 * g * tf * tf))
                    vz = velocity.z + g * tf
                    stretch = 1.0 + min(2.2, abs(vz) * 0.5)
                    obj.location = pos
                    obj.scale = (size / math.sqrt(stretch), size / math.sqrt(stretch), size * 1.4 * stretch)
                    if pos.z < POOL_Z - 0.01:
                        obj.scale = (0.0, 0.0, 0.0)
                obj.keyframe_insert("location", frame=f)
                obj.keyframe_insert("scale", frame=f)
                if obj.scale[0] == 0.0 and f > t + hang:
                    break
            # Thin out as it drains; claws and jaw stay wettest.
            t += int(rng.uniform(7, 16) * (1.0 + 0.9 * age))
    strands = (("forearm.R", F_BREACH + 2, 0.012, 0.34), ("jaw", F_CROWN + 8, 0.010, 0.42), ("claw_1.L", F_TOP - 24, 0.006, 0.30), ("hand.L", F_TOP - 20, 0.008, 0.28))
    for name, start, radius, snap in strands:
        build_strand(coll, mat, emitters, tracks, name, start, radius, snap)
    print(f"GOO {drops} drips, {len(strands)} strands")


def build_strand(coll, mat, emitters, tracks, bone: str, start: int, radius: float, snap_len: float) -> None:
    index = next(i for i, e in enumerate(emitters) if e[0] == bone)
    track = tracks[index]
    curve = bpy.data.curves.new(f"strand_{bone}", "CURVE")
    curve.dimensions = "3D"
    curve.bevel_depth = 1.0
    curve.bevel_resolution = 3
    curve.resolution_u = 8
    curve.materials.append(mat)
    spline = curve.splines.new("POLY")
    spline.points.add(4)
    obj = bpy.data.objects.new(f"strand_{bone}", curve)
    coll.objects.link(obj)
    base = Vector((track[start - 1].x, track[start - 1].y, POOL_Z))
    broke = None
    for f in range(start - 1, min(PICTURE_END, start + 60) + 1):
        top = track[f - 1]
        length = max(0.0, top.z - POOL_Z)
        if broke is None and f > start and length > snap_len:
            broke = f
        k = 0.0 if broke is None else min(1.0, (f - broke) / 4.0)
        thin = max(0.0, 1.0 - length / (snap_len * 1.15))
        for j, point in enumerate(spline.points):
            u = j / 4.0
            pos = top.lerp(base, u)
            if broke is not None:
                # After the snap the halves recoil: the top into a hanging drip, the
                # bottom back into the pool.
                pos = top.lerp(base, u * (1.0 - k)) if u < 0.5 else base.lerp(top, (1.0 - u) * (1.0 - k))
            point.co = (pos.x, pos.y, pos.z, 1.0)
            neck = 0.25 + 0.75 * abs(2.0 * u - 1.0) ** 1.5
            point.radius = 0.0 if (f < start or k >= 1.0) else radius * neck * (0.35 + 0.65 * thin) * (1.0 - k)
            point.keyframe_insert("co", frame=f)
            point.keyframe_insert("radius", frame=f)
        base = base.lerp(Vector((top.x, top.y, POOL_Z)), 0.25)


# --------------------------------------------------------------------------------------
# Mist over the Well
# --------------------------------------------------------------------------------------


def build_mist(look: str) -> None:
    coll = bpy.data.collections.new("Mist")
    bpy.context.scene.collection.children.link(coll)
    if look == "cg":
        # One volume over the Well: densest just above the light, thinning with height,
        # stirred by the swirl. The pool light and the eyes cut shafts through it.
        bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0.0, WELL_Y, 1.1))
        box = bpy.context.active_object
        box.name = "mist_volume"
        box.scale = (12.0, 12.0, 2.6)
        for c in box.users_collection:
            c.objects.unlink(box)
        coll.objects.link(box)
        mat, nb, out = new_material("mist_volume")
        tc = nb.node("ShaderNodeTexCoord")
        geo = nb.node("ShaderNodeNewGeometry")
        _, _, wz = nb.sep(geo.outputs["Position"])
        swirl = nb.attr("swirl", "OBJECT", "Fac")
        wisps = nb.noise(tc.outputs["Object"], 1.6, detail=3.0, rough=0.6, dims="4D", w=nb.math("MULTIPLY", swirl, 0.5), distortion=0.6)
        fall = nb.maprange(wz, 0.0, 1.3, 1.0, 0.0)
        fall = nb.math("POWER", fall, 2.2)
        ox, oy, oz = nb.sep(tc.outputs["Object"])
        side = nb.math("MAXIMUM", nb.math("ABSOLUTE", ox), nb.math("ABSOLUTE", oy))
        bounds = nb.math("MULTIPLY", nb.maprange(side, 0.30, 0.48, 1.0, 0.0), nb.maprange(oz, 0.30, 0.48, 1.0, 0.0))
        density = nb.math("ADD", nb.math("MULTIPLY", nb.math("MULTIPLY", nb.maprange(wisps, 0.42, 0.78, 0.0, 1.0), fall), 0.10), 0.004)
        density = nb.math("MULTIPLY", density, bounds)
        vol = nb.node("ShaderNodeVolumePrincipled")
        vol.inputs["Color"].default_value = (0.62, 0.52, 1.0, 1.0)
        vol.inputs["Anisotropy"].default_value = 0.45
        nb.link(density, vol.inputs["Density"])
        nb.link(vol.outputs[0], out.inputs["Volume"])
        box.data.materials.append(mat)
        key_prop(box, "swirl", [(1, 0.0), (PICTURE_END, 1.6)])
        return
    # Cel: painted smoke as flat cards: low bands drifting round the funnel outside the
    # lip, alpha cut into two flat levels. (Tall background wisps were tried and read as
    # cut-off columns from the low camera, so they are left out.)
    mat, nb, out = new_material("mist_cel")
    mat.surface_render_method = "BLENDED"
    tc = nb.node("ShaderNodeTexCoord")
    ux, uy, _ = nb.sep(tc.outputs["UV"])
    drift = nb.attr("drift", "OBJECT", "Fac")
    seed = nb.attr("seed", "OBJECT", "Fac")
    coord = nb.comb(nb.math("MULTIPLY", ux, 3.2), nb.math("SUBTRACT", nb.math("MULTIPLY", uy, 0.9), drift), seed)
    n = nb.noise(coord, 1.6, detail=3.0, rough=0.55, distortion=1.2)
    across = nb.math("SINE", nb.math("MULTIPLY", ux, math.pi))
    rise = nb.math("MULTIPLY", nb.maprange(uy, 0.0, 0.12, 0.0, 1.0), nb.maprange(uy, 0.35, 1.0, 1.0, 0.0))
    shape = nb.math("MULTIPLY", n, nb.math("MULTIPLY", nb.math("POWER", across, 0.8), rise))
    alpha = nb.ramp(shape, [(0.0, (0, 0, 0)), (0.30, (0.05, 0.05, 0.05)), (0.42, (0.11, 0.11, 0.11))])
    em = nb.node("ShaderNodeEmission")
    em.inputs["Color"].default_value = (0.36, 0.26, 0.80, 1.0)
    em.inputs["Strength"].default_value = 1.0
    tr = nb.node("ShaderNodeBsdfTransparent")
    mix = nb.node("ShaderNodeMixShader")
    nb.link(alpha, mix.inputs[0])
    nb.link(tr.outputs[0], mix.inputs[1])
    nb.link(em.outputs[0], mix.inputs[2])
    nb.link(mix.outputs[0], out.inputs["Surface"])
    rng = random.Random(5)
    cards = []
    for i in range(7):
        a = math.radians(i * 51.0 + rng.uniform(-10, 10))
        r = rng.uniform(1.9, 3.2)
        x, y = r * math.cos(a), WELL_Y + r * math.sin(a)
        cards.append(((x, y, funnel_z(r) + 0.18), (rng.uniform(2.0, 3.0), rng.uniform(0.35, 0.55)), "band"))
    for i, (loc, (w, h), kind) in enumerate(cards):
        bpy.ops.mesh.primitive_plane_add(size=1.0, location=loc)
        card = bpy.context.active_object
        card.name = f"mist_{kind}_{i}"
        for c in card.users_collection:
            c.objects.unlink(card)
        coll.objects.link(card)
        card.scale = (w, h, 1.0)
        card.rotation_euler = (math.radians(90.0), 0.0, 0.0)
        card.data.materials.append(mat)
        card["seed"] = rng.uniform(0, 50)
        track = card.constraints.new("LOCKED_TRACK")
        track.target = bpy.context.scene.camera
        track.track_axis = "TRACK_Z"
        track.lock_axis = "LOCK_Z"
        speed = 0.55 if kind == "wisp" else 0.25
        key_prop(card, "drift", [(1, 0.0), (PICTURE_END, speed * PICTURE_END / FPS)])
        card.visible_shadow = False


# --------------------------------------------------------------------------------------
# Build the whole shot
# --------------------------------------------------------------------------------------


def build_scene(look: str, res: int = 100, samples: Optional[int] = None) -> Dict[str, object]:
    t0 = time.time()
    load_duelist()
    G.clear_scene()
    for coll in list(bpy.data.collections):
        bpy.data.collections.remove(coll)
    build_hollow(look)
    crest = grip_crest()
    ripples = [
        (F_BREACH - 2, -0.24, -0.56, 0.012),
        (F_GRIP + 2, crest.x + 0.03, crest.y + 0.10, 0.006),
        (F_CROWN - 2, -0.02, -0.66, 0.016),
        (F_CROWN + 20, 0.0, -0.45, 0.010),
    ]
    well = build_well(look, ripples)
    lights = build_lights(look)
    cam = build_camera()
    perf = build_performance(cam)
    key_heat(look, lights)
    key_ink(look)
    key_focus(look)
    build_goo(look)
    build_mist(look)
    setup_render(look, res, samples)
    for obj in (well["pool"],):
        obj.visible_shadow = False
    print(f"BUILD {look} {time.time() - t0:.1f}s")
    return {"well": well, "lights": lights, "camera": cam, **perf}


# --------------------------------------------------------------------------------------
# Modes
# --------------------------------------------------------------------------------------


def render_frame(path: Path, frame: int) -> float:
    sc = bpy.context.scene
    sc.frame_set(frame)
    path.parent.mkdir(parents=True, exist_ok=True)
    sc.render.filepath = str(path)
    t = time.time()
    bpy.ops.render.render(write_still=True)
    return time.time() - t


def main() -> None:
    opts = parse_args(sys.argv)
    if opts["sheets"]:
        make_sheets(Path(opts["out"]))
        return
    if opts["encode"]:
        encode_all(Path(opts["out"]))
        return
    look = str(opts["look"])
    out = Path(opts["out"]) / look
    build_scene(look, int(opts["res"]), opts["samples"])
    if opts["threads"]:
        bpy.context.scene.render.threads_mode = "FIXED"
        bpy.context.scene.render.threads = int(opts["threads"])
    if opts["check"]:
        check_interpenetration(Path(opts["out"]))
    if opts["stills"]:
        frames = opts["stills_frames"] or KEY_STILLS
        times = []
        for frame in frames:
            times.append(render_frame(out / "stills" / f"f{frame:04d}.png", frame))
            if opts["diag"]:
                print("DIAG", diagnose(frame))
        print(f"STILLS {look} mean {sum(times) / len(times):.2f}s/frame")
    if opts["pose_views"]:
        render_pose_views(out / "poses", opts["stills_frames"] or KEY_STILLS)
    if opts["frames"]:
        lo, hi = opts["frames"]
        times = []
        for frame in range(lo, hi + 1):
            times.append(render_frame(out / "frames" / f"{frame:04d}.png", frame))
            if frame % 24 == 0:
                print(f"FRAME {frame} {times[-1]:.2f}s")
        print(f"FRAMES {look} {lo}-{hi} mean {sum(times) / len(times):.2f}s/frame total {sum(times):.0f}s")
    if opts["cycles_stills"]:
        render_cycles_stills(Path(opts["out"]), opts["samples"])
    if opts["save_blend"]:
        bpy.context.scene.frame_set(F_EYES + 4)
        bpy.ops.wm.save_as_mainfile(filepath=str(BLEND_PATH), compress=True)


def part_region(name: str) -> str:
    if name.startswith(("wing", "membrane")):
        return "wing"
    if name in ("skull", "face_mask", "jaw", "mouth", "nasal") or name.startswith(("tooth", "skull", "socket", "pinpoint")):
        return "head"
    if name.startswith("claw") and name.endswith(".R"):
        return "clawR"
    return "body"


def diagnose(frame: int) -> str:
    """Highest point of the head, wings, right claws and body relative to the pool."""
    bpy.context.scene.frame_set(frame)
    dg = bpy.context.evaluated_depsgraph_get()
    top: Dict[str, Vector] = {}
    for obj in S.parts:
        region = part_region(obj.name)
        ev = obj.evaluated_get(dg)
        mesh = ev.to_mesh()
        best = max((obj.matrix_world @ v.co for v in mesh.vertices), key=lambda v: v.z)
        ev.to_mesh_clear()
        if region not in top or best.z > top[region].z:
            top[region] = best
    eyes = eye_midpoint()
    parts = " ".join(f"{k}={v.z - POOL_Z:+.3f}" for k, v in sorted(top.items()))
    return f"f{frame}: {parts} eyes=({eyes.x:+.2f},{eyes.y:+.2f},{eyes.z - POOL_Z:+.2f})"


def render_pose_views(folder: Path, frames: Sequence[int]) -> None:
    """Posing review: the pool hidden, seen from the side, from behind and from above."""
    sc = bpy.context.scene
    pool = bpy.data.objects["well_pool"]
    pool.hide_render = True
    cam = sc.camera
    views = {"front": ((0.25, -1.9, 0.0), 32.0), "side": ((1.7, -0.2, 0.0), 32.0), "back": ((0.2, 1.6, 0.2), 32.0), "top": ((0.4, -1.0, 2.4), 32.0)}
    data = bpy.data.cameras.new("PoseCam")
    pc = bpy.data.objects.new("PoseCam", data)
    sc.collection.objects.link(pc)
    sc.camera = pc
    for frame in frames:
        sc.frame_set(frame)
        hips = G.pose_bone_world("hips").translation
        focus = Vector((hips.x, hips.y - 0.2, max(hips.z + 0.4, 0.1)))
        for name, (offset, lens) in views.items():
            pc.location = Vector((focus.x + offset[0], focus.y + offset[1], max(0.35, focus.z + offset[2])))
            aim_object(pc, focus)
            data.lens = lens
            render_frame(folder / f"f{frame:04d}_{name}.png", frame)
    sc.camera = cam
    pool.hide_render = False


CHECK_EXTRA = (
    ("claw.R", "lip"), ("arm.R", "lip"), ("wing.L", "lip"), ("wing.R", "lip"), ("head", "lip"),
    ("torso", "lip"), ("pauldron", "lip"), ("pauldron", "head"), ("wing.R", "torso"), ("wing.L", "torso"),
    ("claw.R", "arm.R"), ("arm.L", "torso"), ("arm.R", "torso"),
)


def region_trees(include_lip: bool, above: Optional[float] = None, by_object: bool = False) -> Dict[str, "BVHTree"]:
    """BVH per body region (or per part). With `above`, only faces with a vertex above
    that height count: what is under the opaque pool can't be seen."""
    dg = bpy.context.evaluated_depsgraph_get()
    data: Dict[str, Tuple[list, list]] = {}
    objs = [(o, o.name if by_object else o["gw_group"]) for o in S.parts if o["gw_group"] != "mount"]
    if include_lip:
        objs.append((bpy.data.objects["well_lip"], "lip"))
    for obj, group in objs:
        ev = obj.evaluated_get(dg)
        mesh = ev.to_mesh()
        verts, polys = data.setdefault(group, ([], []))
        base = len(verts)
        world = [obj.matrix_world @ v.co for v in mesh.vertices]
        verts.extend(world)
        for p in mesh.polygons:
            if above is None or max(world[i].z for i in p.vertices) > above:
                polys.append(tuple(base + i for i in p.vertices))
        ev.to_mesh_clear()
    return {g: BVHTree.FromPolygons(v, f) for g, (v, f) in data.items() if f}


def check_interpenetration(out: Path) -> Dict[str, object]:
    """Triangle overlaps between body regions (and the lip) on every other frame from
    the breach, above the rest pose's own baseline. Writes check.json."""
    import json

    pairs = tuple(D.CHECK_PAIRS) + CHECK_EXTRA
    rig = S.rig
    action = rig.animation_data.action
    rig.animation_data.action = None
    G.apply_pose({})
    bpy.context.view_layer.update()
    trees = region_trees(False)
    baseline = {f"{a} x {b}": len(trees[a].overlap(trees[b])) for a, b in pairs if a in trees and b in trees}
    rig.animation_data.action = action
    report: Dict[str, List[Tuple[int, int]]] = {}
    worst: Dict[str, Tuple[int, int]] = {}
    for frame in range(F_BREACH - 4, PICTURE_END + 1, 2):
        bpy.context.scene.frame_set(frame)
        trees = region_trees(True, above=POOL_Z - 0.01)
        for a, b in pairs:
            key = f"{a} x {b}"
            if a not in trees or b not in trees:
                continue
            excess = len(trees[a].overlap(trees[b])) - baseline.get(key, 0)
            if excess > 0:
                report.setdefault(key, []).append((frame, excess))
                if excess > worst.get(key, (0, 0))[1]:
                    worst[key] = (frame, excess)
    # Which parts, on each pair's worst frame.
    culprits: Dict[str, List[str]] = {}
    for key, (frame, _) in worst.items():
        bpy.context.scene.frame_set(frame)
        trees = region_trees(True, above=POOL_Z - 0.01, by_object=True)
        a, b = key.split(" x ")
        names_a = [n for n in trees if (n == "lip" if a == "lip" else n != "lip" and bpy.data.objects[n]["gw_group"] == a)]
        names_b = [n for n in trees if (n == "lip" if b == "lip" else n != "lip" and bpy.data.objects[n]["gw_group"] == b)]
        hits = []
        for na in names_a:
            for nb_ in names_b:
                c = len(trees[na].overlap(trees[nb_]))
                if c:
                    hits.append(f"{na}/{nb_}:{c}")
        culprits[key] = hits
        print(f"CULPRIT {key} f{frame}: {' '.join(hits)}")
    summary = {k: {"frames": f"{v[0][0]}-{v[-1][0]}", "count": len(v), "max": max(c for _, c in v)} for k, v in report.items()}
    out.mkdir(parents=True, exist_ok=True)
    (out / "check.json").write_text(json.dumps({"baseline": baseline, "excess": summary, "detail": report}, indent=1) + "\n")
    for k, v in summary.items():
        print(f"CLIP {k}: {v}")
    if not summary:
        print("CLIP none")
    return summary


CYCLES_STILLS = ((F_GRIP + 8, "claw_grip"), (F_EYES + 6, "eyes_lit"), (F_CROWN + 34, "rising"))


def render_cycles_stills(out: Path, samples: Optional[int]) -> None:
    """The CG look's key frames in Cycles on the CPU (1920x1080, denoised): what desktop
    GPU finals would add (true GI from the glowing Well, path-traced volumes and SSS)."""
    sc = bpy.context.scene
    if not any(m.name.startswith(f"{S.prefix}_cg_") for m in bpy.data.materials):
        raise SystemExit("--cycles-stills needs --look cg (the cel shaders are EEVEE-only)")
    sc.render.engine = "CYCLES"
    cy = sc.cycles
    cy.device = "CPU"
    cy.samples = samples or 128
    cy.use_adaptive_sampling = True
    cy.adaptive_threshold = 0.03
    cy.use_denoising = True
    cy.denoiser = "OPENIMAGEDENOISE"
    cy.max_bounces = 6
    cy.diffuse_bounces = 3
    cy.glossy_bounces = 3
    cy.transmission_bounces = 4
    cy.volume_bounces = 1
    cy.transparent_max_bounces = 12
    cy.caustics_reflective = cy.caustics_refractive = False
    cy.volume_step_rate = 2.0
    sc.render.resolution_percentage = 100
    times = {}
    for frame, name in CYCLES_STILLS:
        t = render_frame(out / "cg" / "cycles" / f"f{frame:04d}_{name}.png", frame)
        times[name] = t
        print(f"CYCLES {name} f{frame} {t:.1f}s")
    (out / "cg" / "cycles" / "times.txt").write_text("".join(f"{k} {v:.1f}s\n" for k, v in times.items()))


# --------------------------------------------------------------------------------------
# Sound bed (existing game SFX only) and encoding
# --------------------------------------------------------------------------------------

AUDIO_RATE = 48000


def sound_bed(path: Path) -> Path:
    """Faint Well ambience sinking to near-silence; a bone creak (pitched down) as the
    claws close on the lip; one deep low hit and an ember flare on the frame the eyes
    light; a hard cut to silence on the black."""
    import aud

    def sfx(name: str):
        return aud.Sound(str(SFX_DIR / f"{name}.mp3")).resample(AUDIO_RATE, True).rechannel(aud.CHANNELS_STEREO)

    import numpy as np

    sec = lambda frame: (frame - 1) / FPS
    cut = PICTURE_END / FPS
    total = (PICTURE_END + BLACK_FRAMES) / FPS
    bed = np.zeros((int(round(total * AUDIO_RATE)), 2), dtype=np.float32)

    def place(sound, at: float, until: Optional[float] = None) -> None:
        data = sound.resample(AUDIO_RATE, True).rechannel(aud.CHANNELS_STEREO).data().astype(np.float32)
        start = int(round(at * AUDIO_RATE))
        if start < 0:
            data, start = data[-start:], 0
        end = min(len(bed), start + len(data), int(round((until or total) * AUDIO_RATE)))
        if end > start:
            bed[start:end] += data[: end - start]

    amb = sfx("vortex_ambience_1").lowpass(2200.0, 0.7)
    place(amb.volume(0.34).fadein(0.0, 0.3), 0.0, cut)
    place(amb.limit(0.0, 3.2).volume(0.30).fadeout(0.4, 2.8), 0.0, cut)
    # Filters run before the slow-down (aud's low pass goes unstable on a pitched
    # stream), so each cutoff is set at 1/pitch of the frequency it lands on.
    # Bone creak: two layers, slowed, the second as the claws dig in.
    place(sfx("hollow_bone_2").lowpass(8000.0, 0.7).pitch(0.62).volume(0.38), sec(F_GRIP) - 0.071 / 0.62, cut)
    place(sfx("hollow_bone_1").lowpass(8000.0, 0.7).pitch(0.50).volume(0.24), sec(F_GRIP + 5) - 0.031 / 0.50, cut)
    # The hit: a slowed slam under a low pass, the Well's own low swell rising into it,
    # and the ember flare, all on the frame the eyes light.
    place(sfx("dunk_slam_2").lowpass(1400.0, 0.8).pitch(0.5).volume(1.0), sec(F_EYES) - 0.004, cut)
    place(sfx("well_fall_2").lowpass(540.0, 0.7).pitch(0.7).volume(0.11), sec(F_EYES) - 0.73 / 0.7, cut)
    place(sfx("hollow_ember_3").pitch(0.85).volume(0.55), sec(F_EYES) - 0.008 / 0.85, cut)
    # Smash to black: everything stops on the cut (a 10 ms fade avoids a click).
    c = int(round(cut * AUDIO_RATE))
    fade = int(0.01 * AUDIO_RATE)
    bed[c - fade:c] *= np.linspace(1.0, 0.0, fade, dtype=np.float32)[:, None]
    bed[c:] = 0.0
    peak = float(np.abs(bed).max()) or 1.0
    gain = 10 ** (-1.5 / 20.0) / peak
    bed *= gain
    path.parent.mkdir(parents=True, exist_ok=True)
    final = aud.Sound.buffer(bed, AUDIO_RATE)
    final.write(str(path), rate=AUDIO_RATE, channels=aud.CHANNELS_STEREO, format=aud.FORMAT_S16, container=aud.CONTAINER_WAV, codec=aud.CODEC_PCM)
    print(f"AUDIO {path} peak-gain {20 * math.log10(gain):+.1f} dB")
    return path


def encode_look(frames_dir: Path, audio: Path, target: Path, share: bool) -> None:
    """Picture frames + 1 s of black + the bed, through the sequencer to H.264/AAC."""
    sc = bpy.data.scenes.new(f"encode_{target.stem}")
    bpy.context.window.scene = sc if bpy.context.window else sc
    sc.render.fps = FPS
    sc.frame_start, sc.frame_end = 1, PICTURE_END + BLACK_FRAMES
    sc.render.resolution_x, sc.render.resolution_y = 1920, 1080
    sc.render.resolution_percentage = round(100 * 1280 / 1920) if share else 100
    if share:
        sc.render.resolution_x, sc.render.resolution_y = 1280, 720
        sc.render.resolution_percentage = 100
    sc.view_settings.view_transform = "Standard"
    se = sc.sequence_editor_create()
    files = sorted(frames_dir.glob("*.png"))
    if len(files) < PICTURE_END:
        raise SystemExit(f"{frames_dir} has {len(files)} frames, expected {PICTURE_END}")
    strips = se.strips
    img = strips.new_image("picture", str(files[0]), 1, 1)
    for f in files[1:PICTURE_END]:
        img.elements.append(f.name)
    img.transform.filter = "BILINEAR"
    black = strips.new_effect("black", "COLOR", 2, PICTURE_END + 1, length=BLACK_FRAMES)
    black.color = (0.0, 0.0, 0.0)
    strips.new_sound("bed", str(audio), 3, 1)
    if share:
        img.transform.scale_x = img.transform.scale_y = 1280 / 1920
    r = sc.render
    try:
        r.image_settings.media_type = "VIDEO"
    except (AttributeError, TypeError):
        pass
    r.image_settings.file_format = "FFMPEG"
    ff = r.ffmpeg
    ff.format = "MPEG4"
    ff.codec = "H264"
    ff.constant_rate_factor = "CUSTOM"
    ff.custom_constant_rate_factor = 28 if share else 15
    ff.ffmpeg_preset = "GOOD" if share else "BEST"
    ff.gopsize = FPS
    ff.audio_codec = "AAC"
    ff.audio_bitrate = 128 if share else 320
    ff.audio_channels = "STEREO"
    ff.audio_mixrate = AUDIO_RATE
    r.use_sequencer = True
    r.use_compositing = False
    target.parent.mkdir(parents=True, exist_ok=True)
    r.filepath = str(target)
    t = time.time()
    bpy.ops.render.render(animation=True, scene=sc.name)
    produced = sorted(target.parent.glob(target.stem + "*"))
    for candidate in produced:
        if candidate != target and candidate.suffix == ".mp4":
            candidate.rename(target)
    print(f"ENCODED {target} {time.time() - t:.0f}s")


def encode_all(out: Path) -> None:
    audio = sound_bed(out / "audio" / "hollow_returns_bed.wav")
    for look, label in (("cel", "A_cel"), ("cg", "B_cg")):
        frames = out / look / "frames"
        if not frames.exists():
            print(f"skip {look}: no frames")
            continue
        encode_look(frames, audio, out / f"hollow_returns_{label}_review_1080p.mp4", share=False)
        encode_look(frames, audio, out / f"hollow_returns_{label}_share_720p.mp4", share=True)


# --------------------------------------------------------------------------------------
# Contact sheets and the A/B comparison (plain Python + Pillow)
# --------------------------------------------------------------------------------------

SHEET_FRAMES = (24, 92, 128, 164, 200, F_EYES + 6)
LABELS = {"cel": "A  cel shaded", "cg": "B  full CG"}


def make_sheets(out: Path) -> None:
    from PIL import Image, ImageDraw, ImageFont

    def font(size):
        for name in ("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", "/usr/share/fonts/TTF/DejaVuSans.ttf"):
            if Path(name).exists():
                return ImageFont.truetype(name, size)
        return ImageFont.load_default()

    for look in ("cel", "cg"):
        frames = out / look / "frames"
        if not frames.exists():
            continue
        w, h = 640, 360
        sheet = Image.new("RGB", (3 * w + 4 * 8, 2 * h + 3 * 8 + 40), (12, 10, 16))
        draw = ImageDraw.Draw(sheet)
        draw.text((10, 8), f"The Hollow returns: {LABELS[look]}  (24 fps, frame numbers)", fill=(220, 210, 240), font=font(22))
        for i, frame in enumerate(SHEET_FRAMES):
            im = Image.open(frames / f"{frame:04d}.png").convert("RGB").resize((w, h), Image.LANCZOS)
            x, y = 8 + (i % 3) * (w + 8), 40 + 8 + (i // 3) * (h + 8)
            sheet.paste(im, (x, y))
            draw.text((x + 8, y + 6), f"{frame}  {(frame - 1) / FPS:4.1f}s", fill=(255, 230, 120), font=font(18))
        sheet.save(out / f"contact_{look}.png")
        print("SHEET", out / f"contact_{look}.png")
    a, b = out / "cel" / "frames" / f"{F_EYES + 6:04d}.png", out / "cg" / "frames" / f"{F_EYES + 6:04d}.png"
    if a.exists() and b.exists():
        w, h = 960, 540
        comp = Image.new("RGB", (2 * w + 3 * 8, h + 8 + 48), (12, 10, 16))
        draw = ImageDraw.Draw(comp)
        for i, (src, look) in enumerate(((a, "cel"), (b, "cg"))):
            x = 8 + i * (w + 8)
            comp.paste(Image.open(src).convert("RGB").resize((w, h), Image.LANCZOS), (x, 48))
            draw.text((x + 4, 10), f"{LABELS[look]}   frame {F_EYES + 6}, eyes lit", fill=(220, 210, 240), font=font(24))
        comp.save(out / "compare_eyes_lit.png")
        print("COMPARE", out / "compare_eyes_lit.png")


if __name__ == "__main__":
    if bpy is None:
        options = parse_args(sys.argv)
        make_sheets(Path(options["out"]))
    else:
        main()
