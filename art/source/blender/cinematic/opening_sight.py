"""Opening cinematic, segment: the Sight, the Void Seer's intro (phase 1 layout animatic).

A quiet observation deck on an orbital station, a five-pane panoramic window, the Well glowing
violet-black far beyond. The dark-haired pilot ties on a blindfold; a violet glow burns through
the cloth; she moves through slow t'ai chi forms (wave hands like clouds, the push, golden rooster
on one leg). Out in space beyond the glass the Void Seer wakes as her eyes glow and performs the
same forms in mirror with her, huge and slow.

Seven shots, 8 bars at 140 BPM (13.714 s, 329 frames at 24 fps); every cut is on a bar or a
half-bar. The scene is rebuilt from scratch on every run and is deterministic (seeded noise, no
simulation caches). Swappable parts are isolated:

  * the pilot: gw_pilots.load_pilot("seer") (pilot_seer.blend when it exists, else the proxy
    mannequin); a proxy blindfold with the same object names and "Glow" control is added only
    when the pilot has none (see ensure_blindfold);
  * the mech: load_seer_mech() takes the newest void_seer_model_v*.blend (or --mech PATH), else a
    proxy silhouette with the same bone names;
  * the mirroring: retarget_mirror() maps the pilot's evaluated pose onto any rig with the
    contract's limb names, flipped left/right (she faces the glass, it faces her).

Run with Blender 5.2 through the homebox wrapper; paths resolve from this file.

  B=/home/james/gwrev-render/bin/hb_blender
  S=art/source/blender/cinematic/opening_sight.py
  $B -b --factory-startup --python $S -- --layout --res 50          # one still per shot
  $B -b --factory-startup --python $S -- --check                    # reach/clip/reveal report
  desk_render.sh sight_a /home/james/gwrev-render/sight $S --frames 1-66   # frames (desktop)
  desk_render.sh sight_c1 /home/james/gwrev-render/sight/final $S --cycles-final --frames 1-66   # Cycles final
  $B -b --factory-startup --python $S -- --encode                   # sound bed + MP4s
  python3 $S --sheets                                               # contact and cut sheets

Options: --out DIR (default /home/james/gwrev-render/sight; frames go to OUT/frames), --res PCT,
--samples N, --stills 12,300, --mech PATH|none, --proxy-pilot, --save-blend, --cycles-final
(render --frames/--stills in Cycles at 1920x1080), --rim GAIN, --lift GAIN, --reveal SIDE:YAW.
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
sys.path.insert(0, str(SCRIPT.parent / "pilots"))
BLENDER_DIR = SCRIPT.parents[1]
REPO = SCRIPT.parents[4]
SFX_DIR = REPO / "apps" / "game-web" / "public" / "assets" / "audio" / "sfx"
DEFAULT_OUT = Path("/home/james/gwrev-render/sight")
# The Sight's own section of the opening score (take 3 edit): B-flat minor, a soft breathing
# pulse, wordless humming, glassy pads; the last two bars (frame 248 on) tighten toward the
# fight and carry the match cut, the final wide and the eye flare (frame 309).
SCORE = Path("/home/james/gwrev-render/music_opening/opening_score_smooth_edit.mp3")
SCORE_IN, SCORE_OUT = 61.714, 75.429
FPS = 24
BAR = FPS * 4 * 60.0 / 140.0          # 41.143 frames
TOTAL = 329

try:
    import bpy
    import bmesh
    from mathutils import Euler, Matrix, Quaternion, Vector
    from mathutils.bvhtree import BVHTree
except ImportError:   # plain Python: only --sheets
    bpy = None


def hb(k: float) -> int:
    """First frame of half-bar k."""
    return 1 + int(round(k * BAR / 2.0))


# --------------------------------------------------------------------------------------
# The edit: (name, first half-bar, last half-bar, framing, camera move, action, notes)
# --------------------------------------------------------------------------------------

SHOTS = [
    ("station", 0, 3, "Extreme wide exterior, high and behind", "Slow push toward the deck",
     "The alien station, a dark faceted spindle with crest blades, folded mantis limbs and a long spire, hangs before the Well.", "The mech is not in this shot."),
    ("tie", 3, 5, "Close-up, behind her head, 55 mm", "Creep in",
     "Her hands knot the blindfold at the back of her head; the tails swing as she pulls it tight.", "Beyond the glass, only stars."),
    ("glow", 5, 7, "Extreme close-up, her face, 85 mm", "Slow push in",
     "The cloth over her eyes; the violet glow burns through it.", "Her face lit by her own glow."),
    ("reveal", 7, 10, "Over her right shoulder, through the glass, 35 mm", "Slow push; rack focus from her to the mech",
     "She sinks into a deep snake coil; her left hand's snake strike whips out on the beat (166) as she lunges, she freezes, snaps back into the mantis guard (186), drops and rakes down (197). Out in space the Seer's eye opens and it moves with her, in mirror.", "The mech is a dark shape until its eye opens."),
    ("palm", 10, 12, "Medium close, three-quarter off her right front, 40 mm", "Locked off, slight drift",
     "A wind-up and a whip spin, slamming down low (227); a freeze; then a long lunge and the claw strike lands on the bar (247).", "Match cut out of this shot."),
    ("claw", 12, 14, "The same three-quarter framing on the mech, scaled 12x", "Locked off, slight drift",
     "Strike-to-claw cut: the mech's claw strike lands four frames after hers, the same three-quarter angle; it snaps back into the snake coil (272).", "Match cut: same size and screen place."),
    ("final", 14, 16, "Wide over her shoulder, through the glass, 32 mm", "Slow push",
     "She rises onto one leg, mantis hooks high; on the flare (310) she drops into a lunge as both hooks strike. Her reflection in the glass lies over the mech, which mirrors her.", "Reflection read; end on the flare."),
]


def shot_ranges() -> List[Tuple[str, int, int]]:
    return [(s[0], hb(s[1]), hb(s[2]) - 1) for s in SHOTS]


def parse_args(argv: Sequence[str]) -> Dict[str, object]:
    args = list(argv[argv.index("--") + 1:]) if "--" in argv else list(argv[1:])
    o: Dict[str, object] = {"out": DEFAULT_OUT, "layout": False, "frames": None, "check": False, "encode": False, "sheets": False,
                            "res": None, "samples": None, "stills": None, "mech": None, "proxy_pilot": False, "save_blend": False, "flat": False, "cycles_final": False,
                            "rim": 1.0, "lift": 1.0}
    i = 0
    while i < len(args):
        a = args[i]
        if a in ("--out", "--work"):
            i += 1
            o["out"] = Path(args[i]).expanduser()
        elif a == "--frames":
            i += 1
            lo, _, hi = args[i].partition("-")
            o["frames"] = (int(lo), int(hi or lo))
        elif a == "--preview":       # A-B or f,f,f: witness cameras on her and the mech, plus the cut, quick quality
            i += 1
            if "," in args[i]:
                o["preview"] = [int(x) for x in args[i].split(",") if x]
            else:
                lo, _, hi = args[i].partition("-")
                o["preview"] = list(range(int(lo), int(hi or lo) + 1))
        elif a == "--stills":
            i += 1
            o["stills"] = [int(x) for x in args[i].split(",") if x]
        elif a == "--mech":
            i += 1
            o["mech"] = args[i]
        elif a == "--view":          # diagnostic still: frame:x,y,z:ax,ay,az:lens (repeatable)
            i += 1
            o.setdefault("views", []).append(args[i])
        elif a in ("--layout", "--check", "--encode", "--sheets", "--save-blend", "--proxy-pilot", "--flat", "--cycles-final"):
            o[a[2:].replace("-", "_")] = True
        elif a in ("--res", "--samples"):
            i += 1
            o[a[2:]] = int(args[i])
        elif a == "--rim":           # scale her rim kickers (1.0 = as set in RIM_SHOTS / RIM_W)
            i += 1
            o["rim"] = float(args[i])
        elif a == "--lift":          # scale pass 5's extra light on her (LIFT_RIM, TOP_SHOTS, BOUNCE_SHOTS, SEAM_SHOTS); 0 = pass 4
            i += 1
            o["lift"] = float(args[i])
        elif a == "--reveal":        # try another reveal camera: SIDE:YAW[:D0:D1] (e.g. -1:19 is passes 1-3)
            i += 1
            v = [float(x) for x in args[i].split(":")]
            globals()["REVEAL_SIDE"], globals()["REVEAL_YAW"] = v[0], v[1]
            if len(v) > 3:
                globals()["REVEAL_DIST"] = (v[2], v[3])
        else:
            raise SystemExit(f"Unknown argument {a!r}")
        i += 1
    return o


# --------------------------------------------------------------------------------------
# Small helpers
# --------------------------------------------------------------------------------------


def smooth(u: float) -> float:
    u = max(0.0, min(1.0, u))
    return u * u * (3.0 - 2.0 * u)


def ramp(f: float, a: float, b: float) -> float:
    return smooth((f - a) / max(1e-6, b - a))


def srgb(h: str, a: float = 1.0):
    h = h.lstrip("#")
    c = [int(h[i:i + 2], 16) / 255.0 for i in (0, 2, 4)]
    lin = [x / 12.92 if x <= 0.04045 else ((x + 0.055) / 1.055) ** 2.4 for x in c]
    return (*lin, a)


def catmull(keys: Sequence[Tuple[float, object]], f: float):
    """Uniform Catmull-Rom through (frame, value) keys; values are Vectors or floats. Holds the
    ends. Velocity carries through the keys, so moves flow rather than stop at every pose."""
    if f <= keys[0][0]:
        return keys[0][1]
    if f >= keys[-1][0]:
        return keys[-1][1]
    i = 0
    while keys[i + 1][0] < f:
        i += 1
    f0, p1 = keys[i]
    f1, p2 = keys[i + 1]
    p0 = keys[i - 1][1] if i > 0 else p1
    p3 = keys[i + 2][1] if i + 2 < len(keys) else p2
    t = (f - f0) / (f1 - f0)
    t2, t3 = t * t, t * t * t
    return 0.5 * ((2 * p1) + (-p0 + p2) * t + (2 * p0 - 5 * p1 + 4 * p2 - p3) * t2 + (-p0 + 3 * p1 - 3 * p2 + p3) * t3)


class NB:
    """Terse node-tree builder (shader and compositor trees)."""

    def __init__(self, tree):
        self.tree, self.nodes, self.links = tree, tree.nodes, tree.links

    def node(self, kind: str, **props):
        n = self.nodes.new(kind)
        for k, v in props.items():
            setattr(n, k, v)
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

    def math(self, op: str, a, b=None, clamp: bool = False):
        n = self.node("ShaderNodeMath", operation=op, use_clamp=clamp)
        self.put(n.inputs[0], a)
        self.put(n.inputs[1], b)
        return n.outputs[0]

    def vmath(self, op: str, a, b=None):
        n = self.node("ShaderNodeVectorMath", operation=op)
        self.put(n.inputs[0], a)
        self.put(n.inputs[1], b)
        return n.outputs[1] if op in ("DOT_PRODUCT", "LENGTH", "DISTANCE") else n.outputs[0]

    def sep(self, v):
        n = self.node("ShaderNodeSeparateXYZ")
        self.put(n.inputs[0], v)
        return n.outputs[0], n.outputs[1], n.outputs[2]

    def mix(self, fac, a, b, blend: str = "MIX", kind: str = "RGBA"):
        n = self.node("ShaderNodeMix", data_type=kind, blend_type=blend)
        suffix = {"RGBA": "Color", "FLOAT": "Float", "VECTOR": "Vector"}[kind]
        ins = {s.identifier: s for s in n.inputs}
        self.put(ins["Factor_Float"], fac)
        self.put(ins[f"A_{suffix}"], a)
        self.put(ins[f"B_{suffix}"], b)
        return {s.identifier: s for s in n.outputs}[f"Result_{suffix}"]

    def maprange(self, x, a0, a1, b0, b1, clamp: bool = True):
        n = self.node("ShaderNodeMapRange", clamp=clamp)
        self.put(n.inputs["Value"], x)
        for name, v in (("From Min", a0), ("From Max", a1), ("To Min", b0), ("To Max", b1)):
            self.put(n.inputs[name], v)
        return n.outputs["Result"]

    def noise(self, vec, scale: float, detail: float = 2.0, rough: float = 0.5):
        n = self.node("ShaderNodeTexNoise")
        self.put(n.inputs["Vector"], vec)
        n.inputs["Scale"].default_value = scale
        n.inputs["Detail"].default_value = detail
        n.inputs["Roughness"].default_value = rough
        return n.outputs["Fac"]

    def coords(self, kind: str = "Object"):
        return self.node("ShaderNodeTexCoord").outputs[kind]

    def principled(self, **inputs):
        b = self.node("ShaderNodeBsdfPrincipled")
        for k, v in inputs.items():
            self.put(b.inputs[k.replace("_", " ")], v)
        return b

    def bump(self, height, strength: float, distance: float = 0.01):
        b = self.node("ShaderNodeBump")
        b.inputs["Strength"].default_value = strength
        b.inputs["Distance"].default_value = distance
        self.link(height, b.inputs["Height"])
        return b.outputs[0]

    def value(self, name: str, v: float):
        n = self.node("ShaderNodeValue")
        n.name = n.label = name
        n.outputs[0].default_value = v
        return n.outputs[0]


def new_material(name: str):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    nt = mat.node_tree
    for n in list(nt.nodes):
        nt.nodes.remove(n)
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    return mat, NB(nt), out


def emission_material(name: str, colour, strength: float, level: Optional[float] = None):
    mat, nb, out = new_material(name)
    em = nb.node("ShaderNodeEmission")
    em.inputs["Color"].default_value = colour
    s = strength if level is None else nb.math("MULTIPLY", nb.value("Level", level), strength)
    nb.put(em.inputs["Strength"], s)
    nb.link(em.outputs[0], out.inputs["Surface"])
    return mat


def mesh_object(name: str, verts, faces, mat, coll, smooth_shade: bool = False):
    me = bpy.data.meshes.new(name)
    me.from_pydata([tuple(v) for v in verts], [], [tuple(f) for f in faces])
    me.validate()
    if smooth_shade:
        for p in me.polygons:
            p.use_smooth = True
    if mat is not None:
        me.materials.append(mat)
    ob = bpy.data.objects.new(name, me)
    coll.objects.link(ob)
    return ob


def box(name: str, centre, size, mat, coll, rot_z: float = 0.0):
    hx, hy, hz = (s / 2.0 for s in size)
    vs = [Vector((x, y, z)) for x in (-hx, hx) for y in (-hy, hy) for z in (-hz, hz)]
    faces = [(0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3)]
    ob = mesh_object(name, vs, faces, mat, coll)
    ob.location = centre
    ob.rotation_euler = (0.0, 0.0, rot_z)
    return ob


def prism(name: str, pts2d, z0: float, z1: float, mat, coll):
    n = len(pts2d)
    vs = [Vector((x, y, z0)) for x, y in pts2d] + [Vector((x, y, z1)) for x, y in pts2d]
    faces = [tuple(reversed(range(n))), tuple(range(n, 2 * n))]
    for i in range(n):
        j = (i + 1) % n
        faces.append((i, j, n + j, n + i))
    return mesh_object(name, vs, faces, mat, coll)


def bm_object(name: str, bm, mat, coll, smooth_shade: bool = True):
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    for p in me.polygons:
        p.use_smooth = smooth_shade
    if mat is not None:
        me.materials.append(mat)
    ob = bpy.data.objects.new(name, me)
    coll.objects.link(ob)
    return ob


def cylinder(name, centre, radius, depth, mat, coll, axis="Z", segs=48, smooth_shade=True):
    bm = bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=True, segments=segs, radius1=radius, radius2=radius, depth=depth)
    ob = bm_object(name, bm, mat, coll, smooth_shade)
    ob.location = centre
    if axis == "X":
        ob.rotation_euler = (0.0, math.pi / 2, 0.0)
    elif axis == "Y":
        ob.rotation_euler = (math.pi / 2, 0.0, 0.0)
    return ob


def sphere(name, centre, radius, mat, coll, segs=(24, 12)):
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=segs[0], v_segments=segs[1], radius=radius)
    ob = bm_object(name, bm, mat, coll)
    ob.location = centre
    return ob


def area_light(name, coll, loc, aim, energy, size, colour, size_y=None, cutoff=None, shadow=True, spec=1.0):
    lt = bpy.data.lights.new(name, "AREA")
    lt.specular_factor = spec
    lt.energy = energy
    lt.color = colour
    if size_y is None:
        lt.shape = "SQUARE"
        lt.size = size
    else:
        lt.shape = "RECTANGLE"
        lt.size, lt.size_y = size, size_y
    lt.use_shadow = shadow
    if cutoff is not None:
        lt.use_custom_distance = True
        lt.cutoff_distance = cutoff
    ob = bpy.data.objects.new(name, lt)
    coll.objects.link(ob)
    ob.location = loc
    ob.rotation_euler = (Vector(aim) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()
    return ob


def point_light(name, coll, loc, energy, colour, radius=0.05, cutoff=None):
    lt = bpy.data.lights.new(name, "POINT")
    lt.energy = energy
    lt.color = colour
    lt.shadow_soft_size = radius
    if cutoff is not None:
        lt.use_custom_distance = True
        lt.cutoff_distance = cutoff
    ob = bpy.data.objects.new(name, lt)
    coll.objects.link(ob)
    ob.location = loc
    return ob


def key_value(socket_owner, path: str, keys: Sequence[Tuple[int, float]], attr: str = "default_value") -> None:
    for f, v in keys:
        setattr(socket_owner, attr, v)
        socket_owner.keyframe_insert(attr, frame=f)


def fcurves_of(action):
    """Every F-curve of an action (layered actions in Blender 5, plain ones before)."""
    out = []
    if action is None:
        return out
    if hasattr(action, "layers") and len(action.layers):
        for layer in action.layers:
            for strip in layer.strips:
                for bag in strip.channelbags:
                    out.extend(bag.fcurves)
    elif hasattr(action, "fcurves"):
        out.extend(action.fcurves)
    return out


# --------------------------------------------------------------------------------------
# Geometry of the set (world metres, Z up). She stands at PILOT_AT facing +Y, the window.
# --------------------------------------------------------------------------------------

PILOT_AT = Vector((0.0, 0.6, 0.0)) if bpy else None
APOTHEM = 3.0                      # her spot to each glass pane
PANE_ANGLES = (-72.0, -36.0, 0.0, 36.0, 72.0)   # pane normals, degrees from +Y toward -X
GLASS_Y = 0.6 + APOTHEM            # the centre pane's plane
CEIL = 3.3
BACK_Y = -3.5
WELL_DIR = Vector((0.30, 1.0, -0.26)).normalized() if bpy else None
WELL_DIST = 2600.0
WELL_RADIUS = 560.0
MECH_SCALE = 12.0
MECH_ANCHOR = Vector((-8.0, 44.0, -0.5)) if bpy else None   # world position of the mech's hips (rest)
HUB_Y, HUB_Z, HUB_R = -15.5, 1.6, 12.0


def bay_corners() -> List[Tuple[float, float]]:
    """Plan corners of the bay window, from her right end (+X) round to her left (-X)."""
    r = APOTHEM / math.cos(math.radians(18.0))
    pts = []
    for k in range(6):
        a = math.radians(-90.0 + 36.0 * k)     # measured from +Y; negative toward +X
        pts.append((PILOT_AT.x - r * math.sin(a), PILOT_AT.y + r * math.cos(a)))
    return pts


def hull_material(name: str, base: str, rough: float = 0.45, scale: float = 0.6, seam: float = 0.5):
    """Painted panels with dark seams and grime, by object coordinates."""
    mat, nb, out = new_material(name)
    co = nb.coords("Object")
    brick = nb.node("ShaderNodeTexBrick")
    brick.offset = 0.0
    nb.link(co, brick.inputs["Vector"])
    brick.inputs["Scale"].default_value = scale
    brick.inputs["Mortar Size"].default_value = 0.012
    brick.inputs["Brick Width"].default_value = 1.6
    brick.inputs["Row Height"].default_value = 0.8
    brick.inputs["Color1"].default_value = (1, 1, 1, 1)
    brick.inputs["Color2"].default_value = (0.86, 0.86, 0.86, 1)
    brick.inputs["Mortar"].default_value = (seam, seam, seam, 1)
    grime = nb.noise(co, 1.5, 5.0, 0.6)
    col = nb.mix(1.0, srgb(base), brick.outputs["Color"], blend="MULTIPLY")
    col = nb.mix(nb.maprange(grime, 0.35, 0.75, 0.0, 0.35), col, srgb("#1a1c20"))
    bsdf = nb.principled(Base_Color=col, Roughness=nb.maprange(grime, 0.3, 0.7, rough - 0.12, rough + 0.12), Metallic=0.25)
    nb.link(nb.bump(brick.outputs["Fac"], 0.25, 0.01), bsdf.inputs["Normal"])
    nb.link(bsdf.outputs[0], out.inputs["Surface"])
    return mat


def glass_material(name: str = "SIGHT_glass", base: float = 0.11):
    """Thin pane: mostly clear, a faint cool reflection (strong enough to carry her reflection
    against black space), and a few smudges in the roughness. The centre pane is a coated
    observation glass (higher base reflectance), so her reflection reads over the mech."""
    mat, nb, out = new_material(name)
    co = nb.coords("Object")
    smudge = nb.noise(co, 2.5, 4.0, 0.65)
    gl = nb.node("ShaderNodeBsdfGlossy")
    gl.inputs["Color"].default_value = (0.82, 0.88, 1.0, 1)
    nb.put(gl.inputs["Roughness"], nb.maprange(smudge, 0.55, 0.8, 0.0, 0.08))
    tr = nb.node("ShaderNodeBsdfTransparent")
    lw = nb.node("ShaderNodeLayerWeight")
    lw.inputs["Blend"].default_value = 0.35
    fac = nb.maprange(lw.outputs["Fresnel"], 0.0, 1.0, base, 0.6)
    mx = nb.node("ShaderNodeMixShader")
    nb.put(mx.inputs[0], fac)
    nb.link(tr.outputs[0], mx.inputs[1])
    nb.link(gl.outputs[0], mx.inputs[2])
    nb.link(mx.outputs[0], out.inputs["Surface"])
    mat.surface_render_method = GLASS_METHOD
    return mat


GLASS_METHOD = "BLENDED"


def build_deck(coll) -> Dict[str, object]:
    """The observation deck: a five-pane bay of floor-to-ceiling glass ahead of her, a calm grey
    room behind, cool strip light along the glass foot and in the ceiling cove."""
    # an alien observation chamber: lacquered dark carapace, faint violet seams in the plates
    m_floor = alien_hull_material("SIGHT_floor", base="#15181c", seam_scale=0.5, seam_width=0.004, seam_strength=0.35, lit_share=0.08)
    m_wall = alien_hull_material("SIGHT_wall", base="#1d2126", seam_scale=0.45, seam_width=0.004, seam_strength=0.25, lit_share=0.06)
    m_ceil = alien_hull_material("SIGHT_ceiling", base="#191c21", seam_scale=0.45, seam_width=0.004, seam_strength=0.2, lit_share=0.06)
    m_frame = alien_hull_material("SIGHT_frame", base="#0d0f12", seam_scale=2.0, seam_width=0.004, seam_strength=0.0, lit_share=0.0)
    m_hull = alien_hull_material("SIGHT_deck_hull")
    m_strip = emission_material("SIGHT_strip", (0.62, 0.8, 1.0, 1), 7.0)
    m_strip_dim = emission_material("SIGHT_strip_dim", (0.55, 0.72, 1.0, 1), 1.2)
    glass = glass_material()
    coated = glass_material("SIGHT_glass_coated", 0.38)
    corners = bay_corners()
    plan = corners + [(-3.154, BACK_Y), (3.154, BACK_Y)]
    # plan order runs +X -> -X across the bay, then back; prism() needs counter-clockwise
    plan_ccw = list(reversed(plan)) if sum((plan[i][0] * plan[(i + 1) % len(plan)][1] - plan[(i + 1) % len(plan)][0] * plan[i][1]) for i in range(len(plan))) < 0 else plan
    prism("SIGHT_floor", plan_ccw, -0.45, 0.0, m_floor, coll)
    prism("SIGHT_ceiling", plan_ccw, CEIL, CEIL + 0.4, m_ceil, coll)
    # back and side walls
    box("SIGHT_wall_back", (0.0, BACK_Y - 0.15, CEIL / 2), (6.9, 0.3, CEIL + 0.9), m_wall, coll)
    for sx in (-1, 1):
        box(f"SIGHT_wall_side{'L' if sx < 0 else 'R'}", (sx * 3.30, (BACK_Y + 0.6) / 2, CEIL / 2), (0.3, 0.6 - BACK_Y, CEIL + 0.9), m_wall, coll)
    # a recessed doorway in the back wall, lit from inside
    # the way out: a tall pointed lens in the back wall, dim (the coated pane reflects it)
    m_door = emission_material("SIGHT_door_glow", (0.62, 0.55, 1.0, 1), 0.025)
    for name, (sxy, sz), mat, dy in (("SIGHT_door_glow", (0.6, 1.3), m_door, 0.02),):
        bm = bmesh.new()
        bmesh.ops.create_uvsphere(bm, u_segments=4, v_segments=12, radius=1.0)
        bmesh.ops.scale(bm, vec=(sxy, 0.04, sz), verts=bm.verts)
        door = bm_object(name, bm, mat, coll, smooth_shade=False)
        door.location = (0.0, BACK_Y + dy, 1.3)
    # carapace ribs: they rise from the floor at the walls, sweep over the ceiling and converge
    # above the glass like the veins of a wing, so the room reads in the reverse angles
    m_rib = alien_hull_material("SIGHT_rib", base="#0f1215", seam_scale=3.0, seam_width=0.01, seam_strength=1.2, lit_share=0.5)
    focus = Vector((0.0, GLASS_Y - 0.55, CEIL - 0.06))
    for i, y0 in enumerate((-3.25, -2.35, -1.45, -0.55)):
        for sx in (-1, 1):
            pts = [Vector((sx * 3.13, y0, -0.02)), Vector((sx * 3.13, y0 + 0.25, 1.4)), Vector((sx * 3.0, y0 + 0.6, 2.5)),
                   Vector((sx * 2.35, y0 + 1.05, CEIL - 0.07))]
            pts += [pts[-1].lerp(focus, t) + Vector((0, 0, -0.02 * math.sin(math.pi * t))) for t in (0.35, 0.7, 0.97)]
            cu = bpy.data.curves.new(f"SIGHT_rib{i}{sx}", "CURVE")
            cu.dimensions = "3D"
            cu.bevel_depth = 0.055 - 0.008 * i
            cu.bevel_resolution = 0
            sp = cu.splines.new("POLY")
            sp.points.add(len(pts) - 1)
            for k, p in enumerate(pts):
                sp.points[k].co = (p.x, p.y, p.z, 1.0)
                sp.points[k].radius = 1.4 - 0.9 * k / (len(pts) - 1)
            ob = bpy.data.objects.new(f"SIGHT_rib{i}{sx}", cu)
            ob.data.materials.append(m_rib)
            coll.objects.link(ob)
    # a keel down the middle of the ceiling to the glass
    keel = box("SIGHT_keel", ((0.0, (BACK_Y + GLASS_Y - 0.6) / 2, CEIL - 0.02)), (0.16, GLASS_Y - 0.6 - BACK_Y, 0.16), m_rib, coll)
    keel.rotation_euler = (0.0, math.radians(45.0), 0.0)
    # panes, mullions, the soffit and the strip light at the glass foot
    panes = []
    for k, ang in enumerate(PANE_ANGLES):
        a = math.radians(ang)
        n = Vector((-math.sin(a), math.cos(a), 0.0))        # outward normal
        c = PILOT_AT + n * APOTHEM
        w = 2.0 * APOTHEM * math.tan(math.radians(18.0))
        rot = -a
        pane = box(f"SIGHT_pane{k}", (c.x, c.y, 1.55), (w, 0.02, 3.1), coated if ang == 0.0 else glass, coll, rot_z=a)
        pane.visible_shadow = False
        panes.append(pane)
        box(f"SIGHT_sill{k}", (c.x - n.x * 0.12, c.y - n.y * 0.12, 0.03), (w, 0.3, 0.06), m_frame, coll, rot_z=a)
        box(f"SIGHT_footstrip{k}", (c.x - n.x * 0.26, c.y - n.y * 0.26, 0.065), (w * 0.96, 0.03, 0.012), m_strip, coll, rot_z=a)
        box(f"SIGHT_soffit{k}", (c.x - n.x * 0.15, c.y - n.y * 0.15, 3.18), (w + 0.1, 0.34, 0.24), m_frame, coll, rot_z=a)
        box(f"SIGHT_cove{k}", (c.x - n.x * 0.34, c.y - n.y * 0.34, 3.05), (w * 0.94, 0.03, 0.02), m_strip_dim, coll, rot_z=a)
        # the exterior frame and slab edge, seen from outside
        box(f"SIGHT_lintel{k}", (c.x + n.x * 0.12, c.y + n.y * 0.12, CEIL + 0.2), (w + 0.25, 0.3, 0.55), m_hull, coll, rot_z=a)
        box(f"SIGHT_slab{k}", (c.x + n.x * 0.12, c.y + n.y * 0.12, -0.25), (w + 0.25, 0.3, 0.45), m_hull, coll, rot_z=a)
    for k, (x, y) in enumerate(corners):
        bm = bmesh.new()
        bmesh.ops.create_cone(bm, cap_ends=True, segments=3, radius1=0.16, radius2=0.06, depth=CEIL + 0.3)
        inward = math.atan2(PILOT_AT.y - y, PILOT_AT.x - x)
        bmesh.ops.rotate(bm, verts=bm.verts, cent=(0, 0, 0), matrix=Matrix.Rotation(inward, 3, "Z"))
        ob = bm_object(f"SIGHT_mullion{k}", bm, m_frame, coll, smooth_shade=False)
        ob.location = (x, y, CEIL / 2)
    # the outer deck hull (exterior only), a roof dome and an underside
    prism("SIGHT_roof", [(x * 1.04, (y - 0.6) * 1.04 + 0.6) for x, y in plan_ccw], CEIL + 0.4, CEIL + 0.75, m_hull, coll)
    # the planar reflection probe on the centre pane (EEVEE): her reflection in the glass
    probe = None
    try:
        pd = bpy.data.lightprobes.new("SIGHT_glass_probe", "PLANE")
        probe = bpy.data.objects.new("SIGHT_glass_probe", pd)
        coll.objects.link(probe)
        probe.location = (PILOT_AT.x, GLASS_Y - 0.012, 1.55)
        probe.rotation_euler = (math.pi / 2, 0.0, 0.0)
        probe.scale = (1.05, 1.6, 1.0)
        for attr, v in (("clip_start", 0.05), ("influence_distance", 0.12)):
            if hasattr(pd, attr):
                setattr(pd, attr, v)
    except Exception as exc:   # noqa: BLE001
        print("PROBE unavailable:", exc)
    return {"panes": panes, "probe": probe}


class Kit:
    """Many small parts merged into one mesh per material (the station has thousands)."""

    def __init__(self):
        self.bms: Dict[str, object] = {}
        self.mats: Dict[str, object] = {}

    def bm(self, key: str):
        if key not in self.bms:
            self.bms[key] = bmesh.new()
        return self.bms[key]

    def box(self, key: str, centre, size, basis: Optional[Matrix] = None) -> None:
        m = Matrix.Translation(Vector(centre)) @ (basis.to_4x4() if basis is not None else Matrix.Identity(4)) @ Matrix.Diagonal((*size, 1.0))
        bmesh.ops.create_cube(self.bm(key), size=1.0, matrix=m)

    def cyl(self, key: str, centre, radius: float, depth: float, axis, segs: int = 32, r2: Optional[float] = None) -> None:
        z = Vector(axis).normalized()
        rot = z.to_track_quat("Z", "X" if abs(z.y) > 0.9 else "Y").to_matrix().to_4x4()
        m = Matrix.Translation(Vector(centre)) @ rot
        bmesh.ops.create_cone(self.bm(key), cap_ends=True, segments=segs, radius1=radius, radius2=radius if r2 is None else r2, depth=depth, matrix=m)

    def finish(self, coll, prefix: str) -> List[object]:
        out = []
        for key, bm in self.bms.items():
            me = bpy.data.meshes.new(f"{prefix}_{key}")
            bm.to_mesh(me)
            bm.free()
            for p in me.polygons:
                p.use_smooth = False
            me.materials.append(self.mats[key])
            ob = bpy.data.objects.new(f"{prefix}_{key}", me)
            coll.objects.link(ob)
            out.append(ob)
        return out


def surface_basis(u: Vector, n: Vector) -> Matrix:
    """Box axes: local X along u (the hull's axis), local Y along n (out of the hull)."""
    u, n = u.normalized(), n.normalized()
    t = u.cross(n).normalized()
    return Matrix((u, n, t)).transposed()


def alien_hull_material(name: str, base: str = "#1c2126", seam_scale: float = 0.035, seam_width: float = 0.006,
                        seam_strength: float = 4.0, lit_share: float = 0.14, sheen: str = "#34443d"):
    """Dark lacquered carapace: near-black, a faint green-violet sheen at grazing angles, hard
    clear coat; violet seam lines along irregular plate edges (a Voronoi), only some of them lit."""
    mat, nb, out = new_material(name)
    co = nb.coords("Object")
    vor = nb.node("ShaderNodeTexVoronoi", feature="DISTANCE_TO_EDGE")
    nb.link(nb.vmath("MULTIPLY", co, (1.0, 1.0, 1.6)), vor.inputs["Vector"])
    vor.inputs["Scale"].default_value = seam_scale
    edge = nb.maprange(vor.outputs["Distance"], 0.0, seam_width, 1.0, 0.0)
    gate = nb.maprange(nb.noise(co, seam_scale * 1.7, 1.0), 0.5 - lit_share * 0.25, 0.5 - lit_share * 0.25 + 0.04, 0.0, 1.0)
    lw = nb.node("ShaderNodeLayerWeight")
    lw.inputs["Blend"].default_value = 0.4
    col = nb.mix(lw.outputs["Facing"], srgb(base), srgb(sheen))
    b = nb.principled(Base_Color=col, Metallic=0.6, Roughness=0.32, Coat_Weight=1.0, Coat_Roughness=0.05)
    nb.link(nb.bump(edge, 0.6, 0.05), b.inputs["Normal"])
    em = nb.node("ShaderNodeEmission")
    em.inputs["Color"].default_value = (0.56, 0.26, 1.0, 1)
    nb.put(em.inputs["Strength"], nb.math("MULTIPLY", nb.math("MULTIPLY", edge, gate), seam_strength))
    add = nb.node("ShaderNodeAddShader")
    nb.link(b.outputs[0], add.inputs[0])
    nb.link(em.outputs[0], add.inputs[1])
    nb.link(add.outputs[0], out.inputs["Surface"])
    return mat


def build_station(coll) -> List[object]:
    """The station behind the deck, seen only in the establishing shot (from behind and above,
    the Well beyond). Not a human station: a long faceted spindle of dark carapace, built by
    whoever lives beside the Well. Swept crest blades on its back, two pairs of jointed
    mantis limbs folded beneath it, one long spire reaching out past it, violet seam light
    along its plates and four great glowing apertures instead of windows. It belongs with the
    Seer: insectile, elegant, dangerous. Returns its objects, so they can drop out of the
    render after the shot."""
    kit = Kit()
    V = Vector
    X, Y, Z = V((1, 0, 0)), V((0, 1, 0)), V((0, 0, 1))
    kit.mats["hull"] = alien_hull_material("SIGHT_carapace")
    kit.mats["blade"] = alien_hull_material("SIGHT_carapace_blade", base="#121519", seam_scale=0.06, seam_width=0.005, seam_strength=5.0, lit_share=0.22)
    kit.mats["aperture"] = emission_material("SIGHT_aperture", (0.86, 0.74, 1.0, 1), 9.0)
    kit.mats["tip"] = emission_material("SIGHT_spire_tip", (0.7, 0.45, 1.0, 1), 30.0)
    c = V((0.0, HUB_Y, HUB_Z))

    def shard(key, base: Vector, d: Vector, length: float, r0: float, r1: float, segs: int = 6, flat: float = 1.0, roll: float = 0.0):
        """A faceted tapering spike from `base` along `d`; `flat` squashes it across."""
        d = d.normalized()
        rot = d.to_track_quat("Z", "X" if abs(d.y) > 0.9 else "Y").to_matrix().to_4x4() @ Matrix.Rotation(roll, 4, "Z")
        m = Matrix.Translation(base + d * (length / 2)) @ rot @ Matrix.Diagonal((1.0, flat, 1.0, 1.0))
        bmesh.ops.create_cone(kit.bm(key), cap_ends=True, segments=segs, radius1=r0, radius2=r1, depth=length, matrix=m)

    def blade(key, origin: Vector, U: Vector, Vv: Vector, pts, t: float) -> None:
        """A thin flat blade: outline `pts` (u, v) in the plane origin + u*U + v*Vv, thickness t."""
        bm = kit.bm(key)
        N = U.cross(Vv).normalized()
        front = [bm.verts.new(origin + U * u + Vv * v + N * (t / 2)) for u, v in pts]
        back = [bm.verts.new(origin + U * u + Vv * v - N * (t / 2)) for u, v in pts]
        bm.faces.new(front)
        bm.faces.new(list(reversed(back)))
        n = len(pts)
        for i in range(n):
            j = (i + 1) % n
            bm.faces.new((front[j], front[i], back[i], back[j]))

    # 1. The spindle: two long hexagonal tapers meeting at the middle, flattened, with a keel
    for sx in (-1, 1):
        shard("hull", c, X * sx, 82.0, 14.0, 1.2, segs=6, flat=0.72, roll=math.radians(30))
        shard("blade", c + V((sx * 6.0, 0.0, 8.2)), X * sx, 70.0, 2.2, 0.1, segs=4, flat=0.5)          # dorsal keel
        shard("blade", c + V((sx * 6.0, 0.0, -8.2)), X * sx, 60.0, 1.8, 0.1, segs=4, flat=0.5)         # ventral keel
    # an armoured collar round the waist
    shard("blade", c - X * 5.0, X, 10.0, 15.2, 15.2, segs=6, flat=0.74, roll=math.radians(30))
    # 2. Swept crest blades on its back, raked hard toward -X (like the Seer's crest)
    for k, (x, h, lean) in enumerate(((-22.0, 34.0, 26.0), (-4.0, 46.0, 30.0), (16.0, 30.0, 24.0))):
        base = c + V((x, 0.0, 8.5))
        pts = [(0.0, 0.0), (18.0, 0.0), (6.0, h * 0.35), (-lean, h), (-lean - 2.0, h * 0.92), (-4.0, h * 0.3)]
        blade("blade", base, X, Z, pts, 0.7)
    # 3. Two pairs of jointed mantis limbs folded under it: out and down, then a long hooked blade
    for x in (-30.0, 24.0):
        for sy in (-1, 1):
            hip = c + V((x, sy * 9.0, -3.0))
            knee = hip + V((x * 0.12, sy * 22.0, 14.0))
            claw = knee + V((x * 0.3, sy * 8.0, -52.0))
            shard("hull", hip, knee - hip, (knee - hip).length, 3.0, 1.8, segs=5, flat=0.7)
            shard("blade", knee, claw - knee, (claw - knee).length, 2.2, 0.05, segs=4, flat=0.35)
            shard("blade", knee, V((0.0, sy * 0.2, 1.0)), 9.0, 1.6, 0.05, segs=4, flat=0.4)                   # a spur at the joint
    # 4. The spire: one long needle out past the station, toward the upper left; its tip burns
    sp_base = c + V((-12.0, 2.0, 9.0))
    sp_dir = V((-0.42, 0.18, 1.0)).normalized()
    sp_len = 240.0
    shard("hull", sp_base, sp_dir, sp_len, 4.6, 0.25, segs=6, flat=1.0)
    for k, t in enumerate((0.18, 0.36, 0.55)):
        shard("blade", sp_base + sp_dir * (sp_len * t), sp_dir, 3.0, 4.6 * (1 - t) + 1.6, 4.6 * (1 - t) + 0.6, segs=6)
        # thin vanes flaring off the spire, two per collar
        for sgn in (-1, 1):
            side = sp_dir.cross(Y).normalized() * sgn
            blade("blade", sp_base + sp_dir * (sp_len * t), sp_dir, side, [(0, 0), (14 - 3 * k, 0), (-6, 12 - 3 * k)], 0.5)
    shard("tip", sp_base + sp_dir * (sp_len - 3.0), sp_dir, 5.0, 0.9, 0.02, segs=6)
    shard("hull", c + V((14.0, -1.0, -9.0)), V((0.25, -0.1, -1.0)), 70.0, 3.0, 0.2, segs=6)               # a shorter ventral spike
    # 5. Four great apertures along the flank it shows the camera: long violet-white lenses
    for x, sc_ in ((-46.0, 0.75), (-20.0, 1.0), (8.0, 1.0), (34.0, 0.8)):
        r_here = 14.0 * (1 - abs(x) / 82.0) + 1.2 * abs(x) / 82.0
        p = c + V((x, -r_here * 0.62, r_here * 0.35))
        bm = kit.bm("aperture")
        m = Matrix.Translation(p) @ Matrix.Rotation(math.radians(-30), 4, "X") @ Matrix.Diagonal((10.0 * sc_, 0.8, 1.7 * sc_, 1.0))
        bmesh.ops.create_uvsphere(bm, u_segments=24, v_segments=10, radius=1.0, matrix=m)
    objs = kit.finish(coll, "SIGHT_station")
    for o in objs:
        if o.name.endswith(("_hull", "_blade")):
            for poly in o.data.polygons:
                poly.use_smooth = False
    # the deck's neck into the hull, in carapace
    objs.append(box("SIGHT_deck_neck", (0.0, -4.6, 1.6), (8.0, 3.0, 5.6), kit.mats["hull"], coll))
    return objs


def build_space(coll, total: int):
    """World: black with fine stars and a faint cold dust band. The Well: a violet-black vortex
    disc far beyond the mech, slowly turning, its core occluding the stars."""
    sc = bpy.context.scene
    world = bpy.data.worlds.new("SIGHT_space")
    sc.world = world
    world.use_nodes = True
    nt = world.node_tree
    for n in list(nt.nodes):
        nt.nodes.remove(n)
    nb = NB(nt)
    out = nb.node("ShaderNodeOutputWorld")
    co = nb.coords("Generated")
    v = nb.node("ShaderNodeTexVoronoi")
    nb.link(co, v.inputs["Vector"])
    v.inputs["Scale"].default_value = 260.0
    star = nb.maprange(v.outputs["Distance"], 0.0, 0.05, 1.0, 0.0)
    star = nb.math("POWER", star, 3.0)
    bright = nb.maprange(nb.noise(co, 40.0, 1.0), 0.45, 0.75, 0.0, 1.0)
    v2 = nb.node("ShaderNodeTexVoronoi")
    nb.link(co, v2.inputs["Vector"])
    v2.inputs["Scale"].default_value = 90.0
    star2 = nb.math("POWER", nb.maprange(v2.outputs["Distance"], 0.0, 0.035, 1.0, 0.0), 3.0)
    stars = nb.math("ADD", nb.math("MULTIPLY", star, nb.math("ADD", 0.25, bright)), nb.math("MULTIPLY", star2, 2.5))
    tint = nb.mix(nb.noise(co, 30.0, 1.0), (0.75, 0.85, 1.0, 1), (1.0, 0.92, 0.82, 1))
    band = nb.maprange(nb.noise(co, 3.0, 6.0, 0.6), 0.5, 0.8, 0.0, 1.0)
    dust = nb.mix(band, (0.0, 0.0, 0.0, 1), (0.010, 0.016, 0.026, 1))
    col = nb.mix(1.0, dust, nb.mix(stars, (0, 0, 0, 1), tint), blend="ADD")
    bg = nb.node("ShaderNodeBackground")
    nb.link(col, bg.inputs["Color"])
    bg.inputs["Strength"].default_value = 3.0
    lp = nb.node("ShaderNodeLightPath")
    # stars light nothing: camera rays see them, everything else sees near-black
    amb = nb.node("ShaderNodeBackground")
    amb.inputs["Color"].default_value = (0.003, 0.0035, 0.005, 1)
    mx = nb.node("ShaderNodeMixShader")
    nb.link(lp.outputs["Is Camera Ray"], mx.inputs[0])
    nb.link(amb.outputs[0], mx.inputs[1])
    nb.link(bg.outputs[0], mx.inputs[2])
    nb.link(mx.outputs[0], out.inputs["Surface"])

    # The Well
    mat, nb, out = new_material("SIGHT_well")
    co = nb.coords("Object")
    x, y, _ = nb.sep(co)
    r = nb.vmath("LENGTH", co)
    ang = nb.node("ShaderNodeMath", operation="ARCTAN2")
    nb.link(y, ang.inputs[0])
    nb.link(x, ang.inputs[1])
    lnr = nb.math("LOGARITHM", nb.math("MAXIMUM", r, 0.001), math.e)
    spin = nb.value("spin", 0.0)
    arms = nb.math("SINE", nb.math("ADD", nb.math("MULTIPLY", ang.outputs[0], 5.0), nb.math("ADD", nb.math("MULTIPLY", lnr, 7.5), spin)))
    arms = nb.maprange(arms, -0.2, 1.0, 0.0, 1.0)
    turb = nb.noise(nb.vmath("ADD", co, nb.node("ShaderNodeCombineXYZ").outputs[0]), 6.0, 6.0, 0.62)
    arms = nb.math("MULTIPLY", arms, nb.maprange(turb, 0.3, 0.75, 0.35, 1.0))
    outer = nb.maprange(r, 0.25, 1.0, 1.0, 0.0)
    outer = nb.math("POWER", outer, 1.6)
    rim = nb.math("POWER", nb.maprange(nb.math("ABSOLUTE", nb.math("SUBTRACT", r, 0.2)), 0.0, 0.05, 1.0, 0.0), 2.0)
    core = nb.maprange(r, 0.17, 0.2, 1.0, 0.0)
    level = nb.value("level", 1.0)
    glow = nb.math("MULTIPLY", nb.math("ADD", nb.math("MULTIPLY", arms, outer), nb.math("MULTIPLY", rim, 2.2)), nb.math("SUBTRACT", 1.0, core))
    hue = nb.mix(nb.maprange(r, 0.2, 0.7, 0.0, 1.0), (0.85, 0.55, 1.0, 1), (0.32, 0.05, 0.55, 1))
    em = nb.node("ShaderNodeEmission")
    nb.link(hue, em.inputs["Color"])
    nb.put(em.inputs["Strength"], nb.math("MULTIPLY", nb.math("MULTIPLY", glow, level), 6.0))
    tr = nb.node("ShaderNodeBsdfTransparent")
    blk = nb.node("ShaderNodeEmission")
    blk.inputs["Color"].default_value = (0, 0, 0, 1)
    alpha = nb.math("MAXIMUM", core, nb.math("MINIMUM", nb.math("MULTIPLY", glow, 1.5), 1.0))
    mx = nb.node("ShaderNodeMixShader")
    nb.link(alpha, mx.inputs[0])
    nb.link(tr.outputs[0], mx.inputs[1])
    add = nb.node("ShaderNodeAddShader")
    nb.link(blk.outputs[0], add.inputs[0])
    nb.link(em.outputs[0], add.inputs[1])
    nb.link(add.outputs[0], mx.inputs[2])
    nb.link(mx.outputs[0], out.inputs["Surface"])
    mat.surface_render_method = "BLENDED"
    bm = bmesh.new()
    bmesh.ops.create_circle(bm, cap_ends=True, segments=96, radius=1.0)
    bmesh.ops.subdivide_edges(bm, edges=bm.edges[:], cuts=1, use_grid_fill=True)
    well = bm_object("SIGHT_well", bm, mat, coll)
    well.scale = (WELL_RADIUS,) * 3
    well.location = PILOT_AT + WELL_DIR * WELL_DIST
    well.rotation_euler = (-WELL_DIR).to_track_quat("Z", "Y").to_euler()
    well.visible_shadow = False
    for f, v in ((1, 0.0), (total, -2.2)):
        sp = mat.node_tree.nodes["spin"].outputs[0]
        sp.default_value = v
        sp.keyframe_insert("default_value", frame=f)
    return well


# --------------------------------------------------------------------------------------
# The pilot: the contract rig (real or proxy), the blindfold, the performance
# --------------------------------------------------------------------------------------

P = None   # gw_pilots


def load_pilot_seer(force_proxy: bool = False):
    global P
    import gw_pilots
    P = gw_pilots
    if force_proxy:
        rig = P.build_proxy_pilot("seer")
    else:
        rig = P.load_pilot("seer")
    src = "proxy" if rig.get("gw_pilot_proxy") else "pilot_seer.blend"
    rig["gw_pilot_id"] = rig.get("gw_pilot_id", "seer")
    # The real rig's helper constraints that read the arm (e.g. an auto-shoulder copying the
    # upper arm's rotation) form a dependency cycle with the arm IK used here. Mute them in this
    # scene only (the pilot file is untouched; muting would leave the depsgraph relation).
    for pb in rig.pose.bones:
        for c in list(pb.constraints):
            sub = getattr(c, "subtarget", "") or ""
            if getattr(c, "target", None) == rig and c.type != "IK" and sub:
                if sub.split(".")[0] in ("upper_arm", "forearm", "hand") or pb.name.split(".")[0] in ("shoulder", "upper_arm"):
                    print(f"PILOT removed {pb.name}:{c.name} ({c.type} <- {sub})")
                    pb.constraints.remove(c)
    return rig, src


def blindfold_material():
    """Dark cloth; two eye-shaped glows burn through at the front, with a soft bleed between.
    The Value node "Glow" (0..1) is the control, as on the real pilot's blindfold."""
    mat, nb, out = new_material("PILOT_seer_blindfold_proxy_mat")
    b = nb.principled(Base_Color=(0.018, 0.017, 0.022, 1), Roughness=0.85, Sheen_Weight=0.5)
    uv = nb.node("ShaderNodeUVMap")
    u, v, _ = nb.sep(uv.outputs[0])
    glow = nb.value("Glow", 0.0)
    total = None
    for du in (-0.065, 0.065):
        dx = nb.math("DIVIDE", nb.math("SUBTRACT", u, 0.5 + du), 0.03)
        dy = nb.math("DIVIDE", nb.math("SUBTRACT", v, 0.5), 0.33)
        d = nb.math("SQRT", nb.math("ADD", nb.math("MULTIPLY", dx, dx), nb.math("MULTIPLY", dy, dy)))
        spot = nb.math("POWER", nb.maprange(d, 0.0, 1.0, 1.0, 0.0), 1.5)
        total = spot if total is None else nb.math("ADD", total, spot)
    bleed = nb.math("MULTIPLY", nb.maprange(nb.math("ABSOLUTE", nb.math("SUBTRACT", u, 0.5)), 0.0, 0.16, 1.0, 0.0), 0.25)
    shape = nb.math("ADD", total, bleed)
    em = nb.node("ShaderNodeEmission")
    em.inputs["Color"].default_value = (0.55, 0.14, 1.0, 1)
    nb.put(em.inputs["Strength"], nb.math("MULTIPLY", nb.math("MULTIPLY", shape, glow), 16.0))
    add = nb.node("ShaderNodeAddShader")
    nb.link(b.outputs[0], add.inputs[0])
    nb.link(em.outputs[0], add.inputs[1])
    nb.link(add.outputs[0], out.inputs["Surface"])
    return mat


def ensure_blindfold(rig) -> str:
    """Use the pilot's own blindfold if it has one; otherwise fit a proxy band to the head (by
    ray casts at rest), with a knot and two tails, under the same names, on the head bone."""
    if any("blindfold" in o.name for o in rig.children_recursive):
        return "pilot"
    coll = rig.users_collection[0]
    body = max((o for o in rig.children_recursive if o.type == "MESH"), key=lambda o: len(o.data.vertices))
    dg = bpy.context.evaluated_depsgraph_get()
    ev = body.evaluated_get(dg)
    me = ev.to_mesh()
    mw = body.matrix_world
    to_arm = rig.matrix_world.inverted()
    verts = [to_arm @ (mw @ v.co) for v in me.vertices]
    bvh = BVHTree.FromPolygons(verts, [tuple(p.vertices) for p in me.polygons])
    ev.to_mesh_clear()
    bl = rig.data.bones
    eye_z = bl["eye.L"].head_local.z
    s = (bl["head"].tail_local.z - bl["hips"].head_local.z) / 0.8
    hcen = Vector((0.0, bl["eye.L"].head_local.y + 0.085 * s, eye_z))
    na, nv, half_h = 72, 6, 0.022 * s
    vs, uvs, faces = [], [], []
    for j in range(nv):
        vz = -half_h + 2 * half_h * j / (nv - 1)
        for i in range(na + 1):
            a = 2 * math.pi * i / na + math.pi / 2          # i = na/2 is the front (-Y)
            d = Vector((math.cos(a), math.sin(a), 0.0))
            o = hcen + Vector((0, 0, vz))
            hit = bvh.ray_cast(o + d * 0.3, -d)
            r = (hit[0] - o).length if hit[0] is not None else 0.09 * s
            vs.append(o + d * (r + 0.004 * s + 0.002 * s * (1 - (vz / half_h) ** 2)))
            uvs.append((i / na, j / (nv - 1)))
    for j in range(nv - 1):
        for i in range(na):
            a_ = j * (na + 1) + i
            faces.append((a_, a_ + 1, a_ + na + 2, a_ + na + 1))
    mat = blindfold_material()
    band = mesh_object("PILOT_seer_blindfold", vs, faces, mat, coll, smooth_shade=True)
    uvl = band.data.uv_layers.new(name="UVMap")
    for poly in band.data.polygons:
        for li, vi in zip(poly.loop_indices, poly.vertices):
            uvl.data[li].uv = uvs[vi]
    band.modifiers.new("Thick", "SOLIDIFY").thickness = 0.0015
    hit = bvh.ray_cast(hcen + Vector((0, 0.3, 0)), Vector((0, -1, 0)))
    kp = (hit[0] if hit[0] is not None else hcen + Vector((0, 0.09 * s, 0))) + Vector((0, 0.012 * s, 0))
    bmk = bmesh.new()
    bmesh.ops.create_uvsphere(bmk, u_segments=12, v_segments=8, radius=0.012 * s)
    bmesh.ops.scale(bmk, vec=(1.4, 0.8, 1.0), verts=bmk.verts)
    bmesh.ops.translate(bmk, vec=kp, verts=bmk.verts)
    knot = bm_object("PILOT_seer_blindfold_knot", bmk, mat, coll)
    parts = [band, knot]
    for sg, sd in ((1, "L"), (-1, "R")):
        pts = [kp, kp + Vector((0.012 * sg, 0.02, -0.05)) * 1.0 + Vector((0, 0, 0)), kp + Vector((0.02 * sg, 0.035, -0.12)), kp + Vector((0.025 * sg, 0.045, -0.19))]
        tv, tf = [], []
        for j, p in enumerate(pts):
            w = 0.016 * s * (1 - 0.25 * j / (len(pts) - 1))
            tv += [p + Vector((w, 0, 0)), p - Vector((w, 0, 0))]
        for j in range(len(pts) - 1):
            tf.append((2 * j, 2 * j + 1, 2 * j + 3, 2 * j + 2))
        tail = mesh_object(f"PILOT_seer_blindfold_tail.{sd}", tv, tf, mat, coll, smooth_shade=True)
        tail.modifiers.new("Thick", "SOLIDIFY").thickness = 0.0015
        sub = tail.modifiers.new("Sub", "SUBSURF")
        sub.levels = sub.render_levels = 2
        parts.append(tail)
    head = bl["head"]
    inv = (head.matrix_local @ Matrix.Translation((0.0, head.length, 0.0))).inverted()
    for o in parts:
        o.parent = rig
        o.parent_type = "BONE"
        o.parent_bone = "head"
        o.matrix_parent_inverse = inv
    return "proxy"


def set_blindfold(rig, on: Optional[bool] = None, glow: Optional[float] = None, frame: Optional[int] = None) -> None:
    """Same control as gw_pilots.set_blindfold, but matched by name so it also drives the proxy."""
    for o in rig.children_recursive:
        if "blindfold" not in o.name:
            continue
        if on is not None:
            o.hide_render = not on
            o.hide_viewport = not on
            if frame is not None:
                o.keyframe_insert("hide_render", frame=frame)
        if glow is not None and o.active_material and o.active_material.node_tree:
            node = o.active_material.node_tree.nodes.get("Glow")
            if node is not None:
                node.outputs[0].default_value = glow
                if frame is not None:
                    node.outputs[0].keyframe_insert("default_value", frame=frame)


class Body:
    """Rest landmarks of the pilot in armature space (facing -Y, her left +X)."""

    def __init__(self, rig):
        bl = rig.data.bones
        self.sh = {s: bl[f"upper_arm.{s}"].head_local.copy() for s in "LR"}
        self.arm = bl["upper_arm.L"].length + bl["forearm.L"].length
        self.eye_z = bl["eye.L"].head_local.z
        self.eye_y = bl["eye.L"].head_local.y
        self.hips = bl["hips"].head_local.copy()
        self.chest = bl["chest"].head_local.copy()
        self.ankle = {s: bl[f"foot.{s}"].head_local.copy() for s in "LR"}
        self.height = bl["head"].tail_local.z
        self.s = (bl["head"].tail_local.z - bl["hips"].head_local.z) / 0.8
        self.hc = Vector((0.0, self.eye_y + 0.085 * self.s, self.eye_z))
        # the tie's hands follow the knot (TIE_KEYS were keyed round TIE_KEYS_KNOT)
        self.knot_shift = tie_knot_rest(rig, self) - (self.hc + Vector(TIE_KEYS_KNOT) * self.s)
        print("BODY", {"sh": tuple(round(v, 3) for v in self.sh["L"]), "arm": round(self.arm, 3), "eye_z": round(self.eye_z, 3),
                       "eye_y": round(self.eye_y, 3), "hips": tuple(round(v, 3) for v in self.hips), "chest": tuple(round(v, 3) for v in self.chest),
                       "ankle": tuple(round(v, 3) for v in self.ankle["L"]), "height": round(self.height, 3), "s": round(self.s, 3)})


# The performance, in frames (screen time = story time: the cuts skip nothing, so the match cut
# is honest). Up to frame 140 she ties the blindfold and stands; from 145 she fights the air in
# mantis and snake: slow coils, whip-fast strikes that land on the beat, freezes, a spin.
F_GLOW0, F_GLOW1 = 111, 128
F_EYE0 = 150                      # the mech's eye opens
F_FLARE = hb(15)                  # its eye flares, half-bar 15
LAG = 4                           # the mech's lag behind her, frames
F_KF = 140                        # the kung fu tables take over from here

# The beats the snaps land on (hb(k) = half-bar k; beats fall every ~10.3 frames)
F_SNAKE = hb(8)                   # 166: the snake strike
F_MANTIS = hb(9)                  # 186: snap into the mantis guard
F_RAKE = 197                      # the hooks rake down (a beat)
F_WIND = 206                      # pass 3: the spin's wind-up starts (torso winds to her left)
F_SPIN0, F_SPIN1 = 217, hb(11)    # the spin turns 217-226 (whip) and slams down low on 227
F_SPIN_END = F_SPIN1 - 1          # the turn is complete a frame before the landing
F_STRIKE = hb(12) - 1             # 247: the claw strike lands; the match cut is on 248
F_COIL = hb(13)                   # 268: snap back into the snake coil
F_RISE = 303                      # up onto one leg, mantis hooks high
# F_FLARE (309): both hooks strike (she drops off the one leg into a lunge) as the mech's eye flares


# The knot, per hand: frame -> (x * s, y * s behind her head centre, z metres from her eye line),
# armature space (her left is +X). Shot "tie" runs 63-103.
TIE_KEYS = {
    "L": [(52, (0.11, 0.12, 0.02)), (58, (0.045, 0.15, 0.015)), (64, (-0.03, 0.175, 0.05)), (70, (-0.015, 0.145, -0.02)),
          (76, (0.06, 0.16, 0.0)), (83, (0.15, 0.10, -0.005)), (88, (0.12, 0.13, 0.005)), (94, (0.175, 0.085, -0.01)),
          (100, (0.165, 0.07, -0.04)), (108, (0.17, 0.03, -0.11))],
    "R": [(52, (-0.11, 0.12, 0.02)), (58, (-0.045, 0.15, 0.015)), (64, (0.03, 0.15, -0.015)), (70, (0.02, 0.17, 0.03)),
          (76, (-0.06, 0.16, 0.0)), (83, (-0.15, 0.10, -0.005)), (88, (-0.12, 0.13, 0.005)), (94, (-0.175, 0.085, -0.01)),
          (100, (-0.165, 0.07, -0.04)), (108, (-0.17, 0.03, -0.11))],
}
F_KNOT0, F_KNOT1, F_RELEASE = 64, 94, 100        # the knot forms, is tight, her hands let go

# The tie, and the hand-over from the scene's tie to the pilot's own knot and tails (pass 4).
# The scene's two cloth ends and knot (build_tie) play the tie itself; from TIE_HANDOVER the
# pilot's PILOT_seer_blindfold_knot and _tail.L/.R show instead and swing (build_tail_swing).
# Fitted to the reworked pilot (2026-12-10, 08:10: short hair, band ~36 mm at the front and
# ~42 mm at the back, the knot ~1.8 cm higher, at her back-left). None = measure it from the
# pilot's own band / knot / tails at build time (robust to further pilot edits); a number
# overrides. The build prints "TIE fit" with what each resolved to. Lengths are in units of s
# (her head-to-hips scale, ~1.0); armature space (her left +X, back +Y, up +Z).
TIE_HANDOVER = 108                 # glow shot (104-144, a frontal close-up): the swap is off-screen
TIE_KNOT = None                    # the scene's knot from her head centre; None: on the pilot's own knot
                                   # (passes 1-3: (0, 0.11, 0), centred; the pilot's sits ~6 cm to her left)
TIE_KEYS_KNOT = (0.0, 0.11, 0.0)   # the knot TIE_KEYS were keyed round: the hands follow the knot's offset from it
TIE_ANCHOR = None                  # where the ends leave the band, (|x|, y, z) from her head centre;
                                   # None: on the band's outer surface, TIE_ANCHOR_DEG either side of straight back
TIE_ANCHOR_DEG = 43.0
TIE_WIDTH = 0.026                  # the scene's tie ribbons: 0.034 on the 54 mm band, scaled to the 42 mm one
TIE_HEAD_R = None                  # the ribbons stay outside this sphere round her head centre; None: the
                                   # band's outer surface at the back (the old 0.10 floated off the short hair)
# the pilot's tails swing on a scene-side chain (the pilot file is untouched): a damped,
# inextensible chain per tail, rooted at the knot, pulled toward a target shape that keeps the
# head's yaw but only part of its pitch and roll (cloth hangs), so inertia does the rest:
# they trail in the spin, fly out in the whip, and flick on the snaps.
TAIL_BONES = 4                     # chain links per tail
TAIL_FREQ = (2.6, 1.6)             # natural frequency, Hz, at the root and at the tip
TAIL_DAMP = 0.3                    # damping ratio (lower swings longer)
TAIL_RIGID = (0.7, 0.2)            # share of the head's pitch/roll each link keeps, root -> tip
TAIL_INERTIA = 0.55                # share of the head's travel the cloth lags behind (air drag takes the rest)
TAIL_MAX_SWING = 70.0              # degrees: no link swings further than this from its target (no flips over her head)
TAIL_SUBSTEPS = 8
TAIL_COLLIDE = (("head", 0.112), ("neck", 0.075), ("chest", 0.15))   # bone (mid-point), radius in s


def pulse(f: float, c: float, w: float) -> float:
    return math.exp(-((f - c) / w) ** 2)


def ease(u: float, kind: str) -> float:
    u = max(0.0, min(1.0, u))
    if kind == "in":              # accelerate into the key: a whip that stops dead
        return u ** 3
    if kind == "in2":             # the body's drive: leads the hand's whip, stops dead on the same key
        return u ** 2
    if kind == "out":
        return 1 - (1 - u) ** 3
    if kind == "lin":
        return u
    return smooth(u)


def track(keys: Sequence[tuple], f: float):
    """Piecewise keys (frame, value[, ease]) where the ease belongs to the segment arriving at
    that key: "s" smoothstep (default), "in" a snap that stops dead on the key, "out", "lin".
    Equal neighbours hold exactly (freezes)."""
    if f <= keys[0][0]:
        return keys[0][1]
    for k in range(1, len(keys)):
        f1 = keys[k][0]
        if f <= f1:
            f0, v0 = keys[k - 1][0], keys[k - 1][1]
            kind = keys[k][2] if len(keys[k]) > 2 else "s"
            u = ease((f - f0) / max(1e-6, f1 - f0), kind)
            v1 = keys[k][1]
            if isinstance(v0, (int, float)):
                return v0 + (v1 - v0) * u
            return v0.lerp(v1, u)
    return keys[-1][1]


def yaw(f: float) -> float:
    """Her spin about her own vertical, radians (to her right, seen from above). Pass 3: a
    whip, not a turn: the wind-up is in the torso (TORSO, 206-217), then the full turn takes 9
    frames with a trapezoid speed profile (fast release over the first 30%, a flat-out
    middle at ~50 degrees a frame, a short brake over the last 12%), done on 226, and she slams
    down on 227. Pass 6: the whole body turns about the ball of her left foot (Performer.key),
    her right leg tucked in off the floor, and the right foot stamps out into the slam."""
    if f <= F_SPIN0:
        return 0.0
    if f >= F_SPIN_END:
        return -2 * math.pi
    u = (f - F_SPIN0) / (F_SPIN_END - F_SPIN0)
    a, b = 0.30, 0.12                       # accelerate, brake (fractions of the time)
    vmax = 1.0 / (1.0 - 0.5 * a - 0.5 * b)  # unit distance
    if u < a:
        p = 0.5 * vmax * u * u / a
    elif u < 1.0 - b:
        p = 0.5 * vmax * a + vmax * (u - a)
    else:
        r = 1.0 - u
        p = 1.0 - 0.5 * vmax * r * r / b
    return -2 * math.pi * p


def choreography(b: Body):
    """Key tables for both wrists, the elbow and knee poles, both ankles, the root offset; tie
    (to F_KF, Catmull-Rom) and kung fu (from F_KF, `track`, with snaps). Armature space: she faces
    -Y, her left is +X, metres."""
    V = Vector
    s = b.s
    hc, ez, ey = b.hc, b.eye_z, b.eye_y
    hz, cz_ = b.hips.z, b.chest.z

    hands: Dict[str, List[Tuple[float, Vector]]] = {}
    for side, sx in (("L", 1.0), ("R", -1.0)):
        k: List[Tuple[float, Vector]] = []
        k.append((1, V((sx * 0.10 * s, -0.24 * s, cz_ + 0.02))))
        k.append((20, V((sx * 0.075 * s, ey - 0.15 * s, ez - 0.01))))            # the cloth to her eyes
        k.append((32, V((sx * 0.12 * s, ey - 0.03 * s, ez + 0.01))))             # round her temples
        k.append((46, V((sx * 0.13 * s, hc.y + 0.08 * s, ez + 0.02))))
        # The knot (TIE_KEYS): the ends meet behind her head, cross (her left hand over the top),
        # tuck through, come back out to their own sides, then two pulls cinch it, the second hard.
        for f, (x, y, z) in TIE_KEYS[side]:
            # at the knot the hands follow it; they leave and come down at their own sides
            w = ramp(f, 50, 58) * (1.0 - ramp(f, 96, 104))
            k.append((f, V((x * s, hc.y + y * s, ez + z)) + b.knot_shift * w))
        k.append((120, V((sx * 0.22 * s, -0.02 * s, hz - 0.03))))                 # down at her sides
        k.append((136, V((sx * 0.20 * s, -0.06 * s, hz - 0.02))))
        k.append((150, V((sx * 0.20 * s, -0.06 * s, hz - 0.02))))
        hands[side] = k

    # Kung fu (pass 3: bigger, longer, lower). Hands are BODY-RELATIVE: (x, y) in units of s from
    # her root, z in metres on her standing body (shoulder 1.37, chest 1.14, eyes 1.59, hips
    # 0.92); the root offset is added when keyed, so the hands travel with the body and a lunge
    # carries the strike. Targets past arm's length are clamped to a straight arm (0.985 reach)
    # from wherever the twisted, leaning shoulder is, so the strikes are keyed long on purpose.
    # R is her right (-X); forward is -Y.
    def H(x, y, z):
        return V((x * s, y * s, z))

    kf = {
        "R": [(136, H(-0.20, -0.06, 0.94)), (148, H(-0.20, -0.06, 0.94)),
              (156, H(-0.14, -0.20, 1.14)),
              (162, H(-0.06, -0.36, 1.34)),                            # coiled: the guard hand forward at her chin
              (F_SNAKE, H(-0.25, 0.10, 1.02), "in"),                   # pulls back to the hip as the left strikes
              (176, H(-0.25, 0.09, 1.02)),
              (182, H(-0.16, -0.30, 1.08)),                            # gathers low (anticipation)
              (F_MANTIS, H(-0.10, -0.42, 1.76), "in"),                 # MANTIS: hook high over her head line
              (193, H(-0.09, -0.38, 1.82)),                            # cocks a touch higher
              (F_RAKE, H(-0.10, -0.86, 0.84), "in"),                   # RAKE: down and forward to hip height
              (F_WIND, H(-0.10, -0.83, 0.86)),
              (212, H(-0.16, -0.22, 1.18)),
              (F_SPIN0, H(-0.12, -0.26, 1.24)),                        # wound in close to her chest
              (F_SPIN0 + 4, H(-0.72, -0.02, 1.30)),                    # flung out wide mid-spin (the whip)
              (F_SPIN_END - 1, H(-0.55, 0.06, 1.18)),
              (F_SPIN1, H(-0.24, 0.12, 0.98), "in"),                   # LANDS: claw chambered at the hip
              (240, H(-0.24, 0.13, 0.97)),
              (243, H(-0.24, 0.20, 0.95)),                             # cocks further back (anticipation)
              (F_STRIKE, H(-0.02, -1.36, 1.28), "in"),                 # CLAW: full extension, the body behind it
              (258, H(-0.02, -1.34, 1.27)),
              (263, H(-0.03, -1.40, 1.32)),
              (F_COIL, H(-0.10, -0.56, 0.92), "in"),                   # COIL: snake's head low and forward
              (289, H(-0.10, -0.53, 0.94)),
              (F_RISE, H(-0.16, -0.30, 1.80)),                         # RISE: hooks high, over her brow
              (F_RISE + 2, H(-0.16, -0.26, 1.85)),                     # cocks (anticipation)
              (F_FLARE, H(-0.06, -1.22, 1.24), "in"),                  # STRIKE: both hooks drive forward and down
              (TOTAL, H(-0.06, -1.20, 1.23))],
        "L": [(136, H(0.20, -0.06, 0.94)), (148, H(0.20, -0.06, 0.94)),
              (156, H(0.20, 0.02, 0.98)),
              (162, H(0.22, 0.14, 1.00)),                              # coiled: the snake's head cocked back by her ribs
              (F_SNAKE, H(0.02, -1.30, 1.38), "in"),                   # SNAKE: the rear hand's spear whips out at throat height
              (176, H(0.02, -1.28, 1.37)),                             # freeze
              (182, H(0.20, -0.20, 1.10)),
              (F_MANTIS, H(0.10, -0.32, 1.44), "in"),                  # second hook, at her chest
              (193, H(0.10, -0.30, 1.48)),
              (F_RAKE, H(0.12, -0.76, 0.76), "in"),
              (F_WIND, H(0.12, -0.73, 0.78)),
              (212, H(0.16, -0.18, 1.18)),
              (F_SPIN0, H(0.12, -0.24, 1.22)),
              (F_SPIN0 + 4, H(0.72, -0.02, 1.30)),
              (F_SPIN_END - 1, H(0.50, -0.20, 1.36)),
              (F_SPIN1, H(0.08, -0.44, 1.48), "in"),                   # LANDS: hook guard forward, high
              (240, H(0.08, -0.43, 1.48)),
              (243, H(0.08, -0.46, 1.50)),
              (F_STRIKE, H(0.27, 0.08, 1.04), "in"),                   # snaps back to the hip as the right strikes
              (258, H(0.27, 0.08, 1.04)),
              (263, H(0.28, 0.02, 1.10)),
              (F_COIL, H(0.10, -0.20, 1.74), "in"),                    # COIL: hook raised over her head
              (289, H(0.10, -0.19, 1.72)),
              (F_RISE, H(0.14, -0.22, 1.74)),
              (F_RISE + 2, H(0.14, -0.20, 1.78)),
              (F_FLARE, H(0.10, -1.12, 1.10), "in"),
              (TOTAL, H(0.10, -1.10, 1.09))],
    }
    # elbow poles for the tie: down and out by her sides
    poles = {}
    for side, sx in (("L", 1.0), ("R", -1.0)):
        poles[side] = [(1, V((sx * 0.45, 0.25, cz_ - 0.25))), (36, V((sx * 0.7, 0.15, ez + 0.1))), (100, V((sx * 0.7, 0.15, ez + 0.1))),
                       (124, V((sx * 0.4, 0.3, hz - 0.2))), (F_KF, V((sx * 0.4, 0.3, hz - 0.2)))]
    # kung fu elbow poles, body-relative: down, out and behind; out to the sides under high
    # hooks; behind her in the spin
    kf_poles = {}
    for side, sx in (("L", 1.0), ("R", -1.0)):
        low = V((sx * 0.45, 0.25, hz - 0.16))
        kf_poles[side] = [(F_KF, V((sx * 0.4, 0.3, hz - 0.2))), (182, low), (F_MANTIS, V((sx * 0.6, 0.05, cz_ - 0.1)), "in"),
                          (193, V((sx * 0.6, 0.05, cz_ - 0.1))), (F_RAKE, low, "in"), (F_SPIN0, low), (F_SPIN0 + 4, V((sx * 0.2, 0.6, cz_))),
                          (F_SPIN1, low, "in"), (263, low), (F_COIL, V((sx * 0.55, 0.1, cz_ - 0.2)), "in"), (289, V((sx * 0.55, 0.1, cz_ - 0.2))),
                          (F_RISE, V((sx * 0.6, 0.0, cz_ + 0.05))), (F_FLARE, low, "in"), (TOTAL, low)]
    root = [(1, V((0, 0, -0.01))), (100, V((0, 0, -0.012))), (F_KF, V((0, 0, -0.02)))]
    # stance (root offset; y + is back, toward her heels). Her hips are 0.92 m up standing; the
    # coils take them down to ~0.55, the lunges travel ~0.45 m forward.
    kf_root = [(F_KF, V((0, 0, -0.02))), (148, V((0, 0, -0.02))),
               (156, V((0.01, 0.08, -0.24))),
               (162, V((0.02, 0.15, -0.35))),                     # COILED: low, compressed, weight back over the rear foot
               (F_SNAKE, V((0.0, -0.30, -0.22)), "in2"),          # the strike drives her forward into a bow stance
               (176, V((0.0, -0.29, -0.22))),
               (182, V((0.02, -0.12, -0.25))),                    # recovers, sinking (anticipation)
               (F_MANTIS, V((0.03, 0.10, -0.15)), "in"),          # snaps back and up, weight on the rear leg
               (193, V((0.03, 0.12, -0.12))),                     # rises a touch (anticipation)
               (F_RAKE, V((0.0, -0.14, -0.33)), "in"),            # drops low and forward with the rake
               (F_WIND, V((0.0, -0.12, -0.32))),
               (212, V((0.0, -0.04, -0.27))),
               (F_SPIN0, V((0.05, 0.03, -0.23))),                 # wound, the weight going onto her left foot
               (F_SPIN0 + 4, V((0.13, 0.07, -0.06))),             # up over the ball of her left foot through the spin
               (F_SPIN_END - 1, V((0.12, 0.09, -0.09))),
               (F_SPIN1, V((0.03, 0.15, -0.40)), "in"),           # SLAMS down, low and wide
               (231, V((0.03, 0.15, -0.36))),                     # rebound out of the landing
               (240, V((0.03, 0.15, -0.35))),
               (243, V((0.03, 0.18, -0.37))),                     # draws back and down (anticipation)
               (F_STRIKE, V((-0.02, -0.36, -0.22)), "in2"),       # LUNGE: ~0.55 m forward behind the claw
               (258, V((-0.02, -0.35, -0.22))),
               (263, V((-0.01, -0.29, -0.20))),                   # rises a hair before the snap back
               (F_COIL, V((0.02, 0.10, -0.34)), "in"),            # snaps back into the low coil
               (289, V((0.03, 0.09, -0.33))),
               (297, V((0.08, 0.09, -0.15))),
               (F_RISE, V((0.11, 0.08, -0.02))),                  # tall over her left foot
               (F_RISE + 2, V((0.11, 0.08, 0.0))),                # up a touch more (anticipation)
               (F_FLARE, V((0.02, -0.30, -0.26)), "in2"),         # drops off the one leg into a lunge
               (TOTAL, V((0.02, -0.29, -0.25)))]
    aL, aR = b.ankle["L"], b.ankle["R"]

    # feet: ankle (x, y) in armature space and z above planted; "in" snaps; steps lift the
    # foot on an arc ((f0, f1, height)); heel lifts (degrees, the ball stays planted)
    def FT(x, y, z=0.0):
        return V((x * s, y, z))

    foot_r = [(F_KF, FT(-0.15, aR.y)), (150, FT(-0.15, aR.y)),
              (158, FT(-0.08, -0.24)), (162, FT(-0.08, -0.24)),       # cat stance: front foot light, on its ball
              (F_SNAKE, FT(-0.13, -0.66), "in"), (176, FT(-0.13, -0.66)),   # steps out with the strike
              (180, FT(-0.13, -0.66)), (F_MANTIS, FT(-0.10, -0.30), "in"),  # draws back
              (193, FT(-0.10, -0.30)), (F_RAKE, FT(-0.12, -0.36), "in"),
              (F_SPIN0, FT(-0.12, -0.36)), (F_SPIN0 + 3, FT(0.02, -0.08, 0.10)),     # tucks in off the floor for the spin
              (F_SPIN_END - 2, FT(0.03, -0.06, 0.12)), (F_SPIN1, FT(-0.15, -0.42), "in"),   # and stamps out into the slam
              (243, FT(-0.15, -0.42)), (F_STRIKE, FT(-0.16, -0.84), "in"),  # the lunge step
              (263, FT(-0.16, -0.84)), (F_COIL, FT(-0.09, -0.28), "in"),    # draws back to the cat stance
              (289, FT(-0.09, -0.28)), (297, FT(-0.10, -0.26, 0.16)),
              (F_RISE, FT(-0.09, -0.26, 0.42)), (F_RISE + 2, FT(-0.09, -0.24, 0.46)),  # knee high
              (F_FLARE, FT(-0.15, -0.62), "in"), (TOTAL, FT(-0.15, -0.62))]   # stamps down forward
    foot_l = [(F_KF, FT(0.15, aL.y)), (150, FT(0.15, aL.y)),
              (158, FT(0.18, 0.20)), (F_SPIN0, FT(0.18, 0.20)),        # steps back: the rear foot
              (F_SPIN1, FT(0.22, 0.24), "in"),                         # lands wide
              (243, FT(0.22, 0.24)), (F_STRIKE, FT(0.21, 0.14), "in"), # drags in behind the lunge
              (TOTAL, FT(0.21, 0.14))]
    steps = {"R": [(150, 158, 0.07), (162, F_SNAKE, 0.06), (180, F_MANTIS, 0.05), (243, F_STRIKE, 0.06), (263, F_COIL, 0.05)],
             "L": [(150, 158, 0.06)]}
    heel = {"R": [(F_KF, 0.0), (150, 0.0), (158, 32.0), (162, 32.0), (F_SNAKE, 0.0, "in"), (180, 0.0), (F_MANTIS, 28.0, "in"),
                  (193, 28.0), (F_RAKE, 0.0, "in"), (F_SPIN0, 0.0), (F_SPIN0 + 3, 20.0),
                  (F_SPIN_END - 2, 20.0), (F_SPIN1, 0.0, "in"), (263, 0.0), (F_COIL, 32.0, "in"), (289, 32.0), (F_RISE, 40.0), (F_RISE + 2, 42.0),
                  (F_FLARE, 0.0, "in"), (TOTAL, 0.0)],
            "L": [(F_KF, 0.0), (162, 0.0), (F_SNAKE, 22.0, "in2"), (176, 22.0), (F_MANTIS, 0.0, "in"), (F_SPIN0, 0.0), (F_SPIN0 + 3, 28.0),
                  (F_SPIN_END - 1, 28.0), (F_SPIN1, 0.0, "in"), (243, 0.0),
                  (F_STRIKE, 26.0, "in2"), (258, 26.0), (F_COIL, 0.0, "in"), (F_RISE + 2, 0.0), (F_FLARE, 22.0, "in2"), (TOTAL, 22.0)]}
    # pass 6: the rear (left) foot turns out in the bow stance and the two lunges, so its toes
    # point where its knee does (degrees, + to her left)
    turn = {"R": [(F_KF, 0.0)],
            "L": [(F_KF, 0.0), (162, 0.0), (F_SNAKE, 20.0, "in2"), (182, 20.0), (F_MANTIS, 0.0, "in"), (243, 0.0),
                  (F_STRIKE, 20.0, "in2"), (263, 20.0), (F_COIL, 0.0, "in"), (F_RISE + 2, 0.0), (F_FLARE, 18.0, "in2"), (TOTAL, 18.0)]}
    return {"hands": hands, "kf_hands": kf, "poles": poles, "kf_poles": kf_poles, "root": root, "kf_root": kf_root,
            "foot_l": foot_l, "foot_r": foot_r, "steps": steps, "heel": heel, "turn": turn}


# torso: (frame, lean forward deg, twist to her left deg, side lean deg[, ease]). Pass 3: the
# twist winds the strike side back before each strike and drives it through (up to ~50 degrees
# each way), and the lean folds her over the long strikes and the rake.
TORSO = [(F_KF, 0.0, 0.0, 0.0), (148, 0.0, 0.0, 0.0), (162, 20.0, 38.0, 0.0), (F_SNAKE, 26.0, -48.0, 0.0, "in"), (176, 24.0, -46.0, 0.0),
         (182, 8.0, -10.0, 0.0), (F_MANTIS, -6.0, 18.0, 0.0, "in"), (193, -8.0, 20.0, 0.0), (F_RAKE, 34.0, 4.0, 0.0, "in"), (F_WIND, 30.0, 4.0, 0.0),
         (212, 14.0, 26.0, 0.0), (F_SPIN0, 8.0, 46.0, 0.0), (F_SPIN0 + 4, 6.0, -10.0, 0.0), (F_SPIN1, 16.0, -44.0, 0.0, "in"), (240, 15.0, -44.0, 0.0),
         (243, 14.0, -52.0, 0.0), (F_STRIKE, 28.0, 50.0, 0.0, "in"), (258, 27.0, 48.0, 0.0), (263, 24.0, 44.0, 0.0), (F_COIL, 20.0, -16.0, 0.0, "in"),
         (289, 18.0, -14.0, 0.0), (F_RISE, -8.0, -10.0, -6.0), (F_RISE + 2, -10.0, -12.0, -6.0), (F_FLARE, 30.0, 10.0, 0.0, "in"), (TOTAL, 29.0, 10.0, 0.0)]


def spine_angles(f: float) -> Dict[str, Tuple[float, float, float]]:
    """FK for the spine, neck and head (degrees; X flex, Y twist to her left, Z lean right)."""
    tie = ramp(f, 40, 60) * (1 - ramp(f, 96, 116))
    lift = ramp(f, F_GLOW0 - 4, F_GLOW1) * (1 - ramp(f, 146, 160))
    breath = math.sin(2 * math.pi * f / 92.0)
    keys = [(k[0], Vector(k[1:4])) + tuple(k[4:]) for k in TORSO]
    lean, tw, sd = track(keys, f) if f >= F_KF else (0.0, 0.0, 0.0)
    return {
        "hips": (0.15 * lean, 0.3 * tw, 0.4 * sd),
        "spine": (2.0 * tie + 0.4 * lean + 0.5 * breath, 0.35 * tw, 0.3 * sd),
        "chest": (1.5 * tie + 0.35 * lean + 0.8 * breath, 0.35 * tw, 0.3 * sd),
        "neck": (5.0 * tie - 2.0 * lift - 0.3 * lean, -0.3 * tw, 0.0),
        "head": (7.0 * tie - 4.0 * lift + 0.6 * breath - 3.0 * pulse(f, 84, 3.0) - 5.0 * pulse(f, 95, 3.0) - 0.5 * lean, -0.35 * tw, -0.5 * sd),
    }


# hands: (frame, wrist flex deg (+ hooks the hand down), wrist twist, finger curl, spread[, ease])
HAND = {
    "R": [(F_KF, 10.0, 0, 0.2, 4.0), (148, 10.0, 0, 0.2, 4.0), (162, 60.0, 0, 0.6, 0.0), (F_SNAKE, 10.0, 0, 0.85, 0.0, "in"), (176, 10.0, 0, 0.85, 0.0),
          (182, 30.0, 0, 0.4, 0.0), (F_MANTIS, 80.0, 0, 0.75, 0.0, "in"), (F_RAKE, 85.0, 0, 0.8, 0.0, "in"), (F_WIND, 75.0, 0, 0.7, 0.0),
          (F_SPIN0, 10.0, 0, 0.3, 4.0), (F_SPIN0 + 4, -10.0, 0, 0.05, 16.0), (F_SPIN1, -30.0, 0, 0.5, 18.0, "in"), (243, -35.0, 0, 0.55, 18.0),
          (F_STRIKE, -40.0, 30, 0.45, 20.0, "in"), (258, -40.0, 30, 0.45, 20.0), (F_COIL, 20.0, 0, 0.05, 0.0, "in"), (289, 20.0, 0, 0.05, 0.0),
          (F_RISE, 80.0, 0, 0.75, 0.0), (F_FLARE, 70.0, 0, 0.8, 0.0, "in"), (TOTAL, 70.0, 0, 0.8, 0.0)],
    "L": [(F_KF, 10.0, 0, 0.2, 4.0), (148, 10.0, 0, 0.2, 4.0), (162, 20.0, 0, 0.05, 0.0), (F_SNAKE, 0.0, 0, 0.0, 0.0, "in"), (176, 0.0, 0, 0.02, 0.0),
          (182, 30.0, 0, 0.5, 0.0), (F_MANTIS, 78.0, 0, 0.75, 0.0, "in"), (F_RAKE, 82.0, 0, 0.8, 0.0, "in"), (F_WIND, 72.0, 0, 0.7, 0.0),
          (F_SPIN0, 10.0, 0, 0.3, 4.0), (F_SPIN0 + 4, -10.0, 0, 0.05, 16.0), (F_SPIN1, 72.0, 0, 0.72, 0.0, "in"), (243, 72.0, 0, 0.72, 0.0),
          (F_STRIKE, 10.0, 0, 0.85, 0.0, "in"), (258, 10.0, 0, 0.85, 0.0), (F_COIL, 80.0, 0, 0.75, 0.0, "in"), (289, 80.0, 0, 0.75, 0.0),
          (F_RISE, 80.0, 0, 0.75, 0.0), (F_FLARE, 72.0, 0, 0.8, 0.0, "in"), (TOTAL, 72.0, 0, 0.8, 0.0)],
}


def hand_angles(f: float, side: str) -> Tuple[float, float, float, float, float]:
    """Wrist X, wrist Y, finger curl, spread, thumb."""
    if f >= F_KF:
        keys = [(k[0], Vector(k[1:5])) + tuple(k[5:]) for k in HAND[side]]
        wx, wy, curl, spread = track(keys, f)
        return wx, wy, curl, spread, 0.0
    tie = ramp(f, 14, 24) * (1 - ramp(f, 96, 108))
    grip = pulse(f, 84, 4.0) + pulse(f, 95, 4.0)
    wx = 10.0 + 25.0 * tie
    curl = 0.18 + 0.35 * tie + 0.2 * grip + 0.05 * math.sin(f / 13.0 + (0 if side == "L" else 1))
    return wx, 0.0, curl, 4.0, 0.0


class Performer:
    """Keys the pilot through the contract API (reach IK for the arms, FK elsewhere) plus foot IK
    of its own, and a yaw on the root for the spin; then samples the evaluated pose per frame for
    the mech and the cameras."""

    def __init__(self, rig):
        self.rig = rig
        self.b = Body(rig)
        self.ch = choreography(self.b)
        self.coll = rig.users_collection[0]
        self.rest = {pb.name: pb.bone.matrix_local.to_3x3().normalized() for pb in rig.pose.bones}
        self.root_head = rig.data.bones["root"].head_local.copy()
        self.feet, self.knees = {}, {}
        # ankle relative to the ball of the foot (the heel lifts turn about the ball)
        self.ball_off = {s: rig.data.bones[f"foot.{s}"].head_local - rig.data.bones[f"foot.{s}"].tail_local for s in "LR"}
        for s in "LR":
            t = bpy.data.objects.new(f"SIGHT_foot_ik.{s}", None)
            p = bpy.data.objects.new(f"SIGHT_knee_pole.{s}", None)
            self.coll.objects.link(t)
            self.coll.objects.link(p)
            t.rotation_mode = "QUATERNION"
            ik = rig.pose.bones[f"shin.{s}"].constraints.new("IK")
            ik.name = "SIGHT_leg"
            ik.target, ik.pole_target = t, p
            ik.chain_count = 2
            ik.use_tail = True
            ik.use_stretch = False
            cr = rig.pose.bones[f"foot.{s}"].constraints.new("COPY_ROTATION")
            cr.name = "SIGHT_foot"
            cr.target = t
            self.feet[s], self.knees[s] = t, p
        self.calibrate_knees()

    def W(self, v: Vector) -> Vector:
        return self.rig.matrix_world @ Vector(v)

    def foot_rot(self, side: str, pitch: float = 0.0, psi: float = 0.0) -> Quaternion:
        rw = self.rig.matrix_world.to_3x3().normalized()
        return (rw @ Matrix.Rotation(psi, 3, "Z") @ Matrix.Rotation(math.radians(pitch), 3, "X") @ self.rest[f"foot.{side}"]).to_quaternion()

    def calibrate_knees(self) -> None:
        """The pole angle that bends each knee toward its pole, found by trying both. Pass 6:
        this was -90 degrees, the elbow's convention from gw_pilots.reach(), but the pilot's
        thighs are rolled 180 degrees from its shins (each bone flexes on +X), so at -90 the IK
        turned each thigh about 160 degrees and bent the knee backward in every frame. Trying
        both keeps it right whatever the rolls."""
        rig = self.rig
        bones = rig.data.bones
        cons = {s: rig.pose.bones[f"shin.{s}"].constraints["SIGHT_leg"] for s in "LR"}
        for s in "LR":
            ankle = bones[f"shin.{s}"].tail_local
            self.feet[s].location = self.W(ankle + Vector((0.0, 0.0, 0.25)))        # a bent knee
            self.knees[s].location = self.W(Vector((ankle.x, ankle.y - 0.9, self.b.hips.z * 0.55)))   # in front
        fwd: Dict[str, Dict[float, float]] = {s: {} for s in "LR"}
        for ang in (-90.0, 90.0):
            for s in "LR":
                cons[s].pole_angle = math.radians(ang)
            bpy.context.view_layer.update()
            for s in "LR":
                hip, knee = rig.pose.bones[f"thigh.{s}"].head, rig.pose.bones[f"shin.{s}"].head
                ankle = rig.pose.bones[f"shin.{s}"].tail
                ha = ankle - hip
                off = knee - (hip + ha * ((knee - hip).dot(ha) / max(1e-8, ha.length_squared)))
                fwd[s][ang] = -off.y                     # her front is -Y: + is a knee bent forward
        for s in "LR":
            best = max(fwd[s], key=fwd[s].get)
            cons[s].pole_angle = math.radians(best)
            print(f"KNEE {s} pole angle {best:+.0f} (knee forward {fwd[s][best]:+.3f} m; the other {min(fwd[s].values()):+.3f} m)")

    def clamp_reach(self, side: str, target: Vector, root: Vector, f: float = 0.0) -> Vector:
        sh = self.b.sh[side] + root
        if f >= F_KF:
            # the torso's twist and lean carry the shoulder forward: reach from where it is
            keys = [(k[0], Vector(k[1:4])) + tuple(k[4:]) for k in TORSO]
            lean, tw, _ = track(keys, f)
            piv = Vector((root.x, root.y, 0.0))
            sh = piv + Matrix.Rotation(math.radians(tw), 3, "Z") @ (sh - piv) + Vector((0.0, -math.sin(math.radians(0.9 * lean)) * 0.45, 0.0))
        d = target - sh
        lim = (0.985 if f >= F_KF else 0.96) * self.b.arm      # the strikes go to a straight arm
        return sh + d.normalized() * lim if d.length > lim else target

    def key(self, total: int, step: int = 2) -> None:
        rig, b, ch = self.rig, self.b, self.ch
        root_pb = rig.pose.bones["root"]
        root_pb.rotation_mode = "QUATERNION"
        root_rest = self.rest["root"]
        frames = sorted(set(list(range(1, F_KF, step)) + list(range(F_KF, total + 1))))   # every frame for the fight
        prev_q: Dict[str, Optional[Quaternion]] = {}
        for f in frames:
            kfm = f >= F_KF
            root = track(ch["kf_root"], f) if kfm else catmull(ch["root"], f)
            balance = ramp(f, F_RISE - 4, F_RISE) * (1.0 - ramp(f, F_RISE + 2, F_FLARE))   # on one leg
            root = root + Vector((0.004 * math.sin(f / 9.0) * balance, 0.0, 0.003 * math.sin(2 * math.pi * f / 92.0)))
            psi = yaw(f)
            Rz = Matrix.Rotation(psi, 3, "Z")
            if kfm and F_SPIN0 < f < F_SPIN1:
                # pass 6: she turns on the ball of her left foot, her right leg tucked in; the
                # whole body (root, hands, feet, knee poles) turns about it
                fl = track(ch["foot_l"], f)
                pivot = Vector((fl.x, fl.y, 0.0)) - self.ball_off["L"]
            else:
                pivot = self.root_head + root
            pivot.z = 0.0

            def spun(p: Vector) -> Vector:
                return pivot + Rz @ (p - pivot) if psi else p

            root_pb.location = root_rest.transposed() @ (spun(self.root_head + root) - self.root_head)
            q = (root_rest.transposed() @ Rz @ root_rest).to_quaternion()
            if prev_q.get("root") is not None:
                q.make_compatible(prev_q["root"])    # no sign flips: the motion blur between keys turns the short way
            prev_q["root"] = root_pb.rotation_quaternion = q
            root_pb.keyframe_insert("location", frame=f)
            root_pb.keyframe_insert("rotation_quaternion", frame=f)
            for name, (x, y, z) in spine_angles(f).items():
                P.set_bone_rot(rig, name, x, y, z, frame=f)
            for side in "LR":
                # kung fu hands are keyed body-relative (they ride the lunges); the tie's are absolute
                raw = track(ch["kf_hands"][side], f) + root if kfm else catmull(ch["hands"][side], f)
                tgt = spun(self.clamp_reach(side, raw, root, f))
                pole = spun((track(ch["kf_poles"][side], f) if kfm else catmull(ch["poles"][side], f)) + root)
                P.reach(rig, side, self.W(tgt), frame=f, pole=self.W(pole))
                pe = bpy.data.objects.get(f"PILOT_{rig['gw_pilot_id']}_reach_pole.{side}")
                if pe is not None:
                    pe.keyframe_insert("location", frame=f)
                wx, wy, curl, spread, _ = hand_angles(f, side)
                P.set_bone_rot(rig, f"hand.{side}", wx, wy, 0.0, frame=f)
                if f % 2 == 1 or f == total or kfm:
                    P.hand_pose(rig, side, curl=curl, spread=spread, frame=f)
                pitch = turn = 0.0
                if kfm:
                    ft = track(ch["foot_r"] if side == "R" else ch["foot_l"], f)
                    ankle = Vector((ft.x, ft.y, b.ankle[side].z + ft.z))
                    for f0, f1, h in ch["steps"][side]:          # a step lifts the foot on an arc
                        if f0 < f < f1:
                            ankle.z += h * math.sin(math.pi * (f - f0) / (f1 - f0))
                    # heel lift (degrees): the foot turns about its planted ball, so the ankle rises
                    pitch = track(ch["heel"][side], f)
                    if pitch:
                        v = self.ball_off[side]
                        ankle += Matrix.Rotation(math.radians(pitch), 3, "X") @ v - v
                    # turn-out (degrees, + to her left): the rear foot of a bow stance or lunge
                    # turns out about its ball, toward where its knee points
                    turn = math.radians(track(ch["turn"][side], f))
                    if turn:
                        ball = Vector((ft.x, ft.y, b.ankle[side].z + ft.z)) - self.ball_off[side]
                        ankle = ball + Matrix.Rotation(turn, 3, "Z") @ (ankle - ball)
                else:
                    ankle = Vector((0.15 * b.s, b.ankle["L"].y, b.ankle["L"].z)) if side == "L" else Vector((-0.15 * b.s, b.ankle["R"].y, b.ankle["R"].z))
                # the feet turn with her in the spin: the left on its ball, the right tucked in
                ankle = spun(ankle)
                self.feet[side].location = self.W(ankle)
                q = self.foot_rot(side, pitch, psi + turn)
                if prev_q.get(side) is not None:
                    q.make_compatible(prev_q[side])
                prev_q[side] = self.feet[side].rotation_quaternion = q
                self.feet[side].keyframe_insert("location", frame=f)
                self.feet[side].keyframe_insert("rotation_quaternion", frame=f)
                sx = 1.0 if side == "L" else -1.0
                knee_up = ramp(f, 289, F_RISE) * (1.0 - ramp(f, F_RISE + 2, F_FLARE)) if side == "R" else 0.0
                knee_dir = Vector((sx * 0.25, -0.9, 0.15 + 0.6 * knee_up))
                kp = Vector((ankle.x, ankle.y, b.hips.z * 0.55)) + Vector((0, 0, root.z)) + Rz @ knee_dir
                self.knees[side].location = self.W(kp)
                self.knees[side].keyframe_insert("location", frame=f)


    def sample(self, total: int, names: Sequence[str]) -> Dict[int, Dict[str, Matrix]]:
        """Evaluated armature-space pose matrices per frame (meshes hidden meanwhile)."""
        sc = bpy.context.scene
        hidden = [o for o in self.rig.children_recursive if o.type in ("MESH", "CURVES", "CURVE") and not o.hide_viewport]
        for o in hidden:
            o.hide_viewport = True
        out = {}
        for f in range(1, total + 1):
            sc.frame_set(f)
            out[f] = {n: self.rig.pose.bones[n].matrix.copy() for n in names}
        for o in hidden:
            o.hide_viewport = False
        return out


# --------------------------------------------------------------------------------------
# The mech: newest Seer .blend (or a proxy), CG materials, the mirrored retarget
# --------------------------------------------------------------------------------------

MECH_CANDIDATES = ("void_seer_model_v3.blend", "void_seer_model_v2.blend", "void_seer_model_v1.blend")


def mech_material(role: str):
    """CG versions of the model's roles: lacquered bottle-green plate worn at the edges,
    near-black suit, steel; the violet roles are emission scaled by a keyed "Level"."""
    spec = {
        "armor": "#2d4a3a", "armor_dark": "#18291f", "undersuit": "#0d1411", "steel": "#aeb8b2",
        "steel_dark": "#262d29", "trim": "#97a89d",
    }
    glow = {"glow": ((0.62, 0.30, 1.0, 1), 5.0), "eye": ((0.72, 0.42, 1.0, 1), 14.0),
            "energy": ((0.66, 0.36, 1.0, 1), 3.5), "energy_halo": ((0.48, 0.2, 1.0, 1), 1.1)}
    if role in glow:
        colour, strength = glow[role]
        mat, nb, out = new_material(f"SIGHT_mech_{role}")
        em = nb.node("ShaderNodeEmission")
        em.inputs["Color"].default_value = colour
        nb.put(em.inputs["Strength"], nb.math("MULTIPLY", nb.value("Level", 0.0), strength))
        dark = nb.principled(Base_Color=(0.02, 0.02, 0.03, 1), Roughness=0.3, Metallic=0.4)
        add = nb.node("ShaderNodeAddShader")
        nb.link(dark.outputs[0], add.inputs[0])
        nb.link(em.outputs[0], add.inputs[1])
        surface = add.outputs[0]
        if role == "energy_halo":
            tr = nb.node("ShaderNodeBsdfTransparent")
            mx = nb.node("ShaderNodeMixShader")
            nb.put(mx.inputs[0], nb.math("ADD", 0.08, nb.math("MULTIPLY", nb.value("LevelA", 0.0), 0.2)))
            nb.link(tr.outputs[0], mx.inputs[1])
            nb.link(em.outputs[0], mx.inputs[2])
            surface = mx.outputs[0]
            mat.surface_render_method = "BLENDED"
        nb.link(surface, out.inputs["Surface"])
        return mat
    base = srgb(spec.get(role, "#2d4a3a"))
    mat, nb, out = new_material(f"SIGHT_mech_{role}")
    co = nb.coords("Object")
    wear = nb.noise(co, 26.0, 5.0, 0.65)
    grime = nb.noise(co, 7.0, 4.0)
    if role in ("armor", "armor_dark", "trim"):
        col = nb.mix(nb.maprange(grime, 0.3, 0.7, 0.0, 0.3), base, srgb("#08100c"))
        edge = nb.math("MULTIPLY", nb.maprange(wear, 0.64, 0.74, 0.0, 1.0), 0.5)
        col = nb.mix(edge, col, srgb("#6f7d74"))
        bsdf = nb.principled(Base_Color=col, Metallic=0.55, Roughness=nb.maprange(grime, 0.3, 0.7, 0.24, 0.4), Coat_Weight=0.7, Coat_Roughness=0.06)
        nb.link(nb.bump(nb.noise(co, 160.0, 2.0), 0.06, 0.0004), bsdf.inputs["Normal"])
    elif role == "undersuit":
        bsdf = nb.principled(Base_Color=base, Roughness=0.6, Sheen_Weight=0.3)
        nb.link(nb.bump(nb.noise(nb.vmath("MULTIPLY", co, (90.0, 90.0, 400.0)), 1.0), 0.25, 0.001), bsdf.inputs["Normal"])
    else:
        bsdf = nb.principled(Base_Color=base, Metallic=0.85, Roughness=0.3 if role == "steel" else 0.42)
    nb.link(bsdf.outputs[0], out.inputs["Surface"])
    return mat


def load_seer_mech(coll, choice: Optional[str] = None):
    """Append the Seer's collection from its newest .blend (or `choice`), strip the game's ink
    hulls, swap in CG materials. Returns (rig, source). Falls back to a proxy silhouette."""
    paths = []
    if choice and choice != "none":
        paths.append(Path(choice))
    elif choice is None:
        paths += [BLENDER_DIR / n for n in MECH_CANDIDATES]
    for path in paths:
        if not path.exists():
            continue
        try:
            with bpy.data.libraries.load(str(path), link=False) as (src, dst):
                if "VoidSeer" not in src.collections:
                    raise RuntimeError("no VoidSeer collection")
                dst.collections = ["VoidSeer"]
            mc = dst.collections[0]
            coll.children.link(mc)
            rig = next(o for o in mc.all_objects if o.type == "ARMATURE")
            cache: Dict[str, object] = {}
            for o in mc.all_objects:
                if o.type != "MESH":
                    continue
                for m in list(o.modifiers):
                    if m.type == "SOLIDIFY" and (m.use_flip_normals or m.material_offset != 0):
                        o.modifiers.remove(m)
                for slot in o.material_slots:
                    if slot.material is None:
                        continue
                    role = slot.material.name.split(".")[0].removeprefix("VS_")
                    if role == "outline":
                        continue
                    if role not in cache:
                        cache[role] = mech_material(role)
                    slot.material = cache[role]
                    slot.link = "DATA"
            rig.animation_data_clear()
            for pb in rig.pose.bones:
                pb.rotation_mode = "QUATERNION"
                pb.rotation_quaternion = (1, 0, 0, 0)
                pb.location = (0, 0, 0)
                pb.scale = (1, 1, 1)
                for c in list(pb.constraints):
                    pb.constraints.remove(c)
            return rig, path.name
        except Exception as exc:   # noqa: BLE001
            print(f"MECH {path.name} failed ({exc}); trying the next")
    return build_proxy_mech(coll), "proxy"


PROXY_MECH_BONES = [
    # name, head, tail, parent, radius (rest, metres, facing -Y like the model)
    ("root", (0, 0, 0), (0, 0, 0.3), None, 0.0),
    ("hips", (0, 0, 0.97), (0, 0.01, 1.13), "root", 0.12),
    ("spine", (0, 0.01, 1.13), (0, 0, 1.30), "hips", 0.10),
    ("chest", (0, 0, 1.30), (0, 0.025, 1.52), "spine", 0.15),
    ("neck", (0, 0.025, 1.52), (0, 0, 1.615), "chest", 0.05),
    ("head", (0, 0, 1.615), (0, -0.02, 1.80), "neck", 0.09),
]
for _s, _x in (("L", 1), ("R", -1)):
    PROXY_MECH_BONES += [
        (f"shoulder.{_s}", (0.03 * _x, 0.02, 1.465), (0.165 * _x, 0.03, 1.47), "chest", 0.05),
        (f"upper_arm.{_s}", (0.165 * _x, 0.03, 1.47), (0.26 * _x, 0.065, 1.14), f"shoulder.{_s}", 0.05),
        (f"forearm.{_s}", (0.26 * _x, 0.065, 1.14), (0.33 * _x, 0.03, 0.835), f"upper_arm.{_s}", 0.045),
        (f"hand.{_s}", (0.33 * _x, 0.03, 0.835), (0.35 * _x, 0.0, 0.70), f"forearm.{_s}", 0.035),
        (f"thigh.{_s}", (0.085 * _x, 0.0, 0.95), (0.10 * _x, -0.12, 0.63), "hips", 0.07),
        (f"shin.{_s}", (0.10 * _x, -0.12, 0.63), (0.105 * _x, 0.07, 0.25), f"thigh.{_s}", 0.05),
        (f"foot.{_s}", (0.105 * _x, 0.07, 0.25), (0.105 * _x, -0.035, 0.05), f"shin.{_s}", 0.035),
        (f"toe.{_s}", (0.105 * _x, -0.035, 0.05), (0.105 * _x, -0.135, 0.025), f"foot.{_s}", 0.025),
        (f"wing_root.{_s}", (0.035 * _x, 0.095, 1.405), (0.075 * _x, 0.145, 1.425), "chest", 0.0),
        (f"fin_upper_1.{_s}", (0.075 * _x, 0.145, 1.425), (0.18 * _x, 0.30, 1.66), f"wing_root.{_s}", 0.02),
        (f"fin_upper_2.{_s}", (0.18 * _x, 0.30, 1.66), (0.30 * _x, 0.47, 1.93), f"fin_upper_1.{_s}", 0.015),
    ]
_prev = "hips"
for _i in range(8):
    _a = math.radians(-62.0 + 58.0 * (_i + 0.5) / 8)
    _h = (0.0, 0.085 + 0.16 * _i * 0.9, 0.965 - 0.09 * _i)
    _t = (0.0, _h[1] + 0.16 * math.cos(_a), _h[2] + 0.16 * math.sin(_a))
    PROXY_MECH_BONES.append((f"tail_{_i + 1}", _h, _t, _prev, 0.04 - 0.004 * _i))
    _prev = f"tail_{_i + 1}"


def build_proxy_mech(coll):
    """A clean silhouette with the Seer's bone names: tapered capsules on each bone, an eye."""
    arm = bpy.data.armatures.new("VoidSeerProxyRig")
    rig = bpy.data.objects.new("VoidSeerProxyRig", arm)
    coll.objects.link(rig)
    bpy.context.view_layer.objects.active = rig
    bpy.ops.object.mode_set(mode="EDIT")
    for name, h, t, parent, _ in PROXY_MECH_BONES:
        eb = arm.edit_bones.new(name)
        eb.head, eb.tail = h, t
        eb.align_roll(Vector((0, -1, 0)) if abs(Vector(t)[2] - Vector(h)[2]) > 0.05 else Vector((0, 0, 1)))
        if parent:
            eb.parent = arm.edit_bones[parent]
    bpy.ops.object.mode_set(mode="OBJECT")
    armour = mech_material("armor")
    glow = mech_material("glow")
    eye = mech_material("eye")
    for name, h, t, parent, r in PROXY_MECH_BONES:
        if r <= 0:
            continue
        L = (Vector(t) - Vector(h)).length
        bm = bmesh.new()
        bmesh.ops.create_cone(bm, cap_ends=True, segments=12, radius1=r, radius2=r * 0.7, depth=L)
        ob = bm_object(f"VSP_{name}", bm, glow if name.startswith("fin") else armour, coll)
        bone = arm.bones[name]
        ob.parent = rig
        ob.parent_type = "BONE"
        ob.parent_bone = name
        ob.matrix_parent_inverse = Matrix.Identity(4)
        ob.location = (0.0, -L / 2, 0.0)
        ob.rotation_euler = (math.pi / 2, 0.0, 0.0)
    e = sphere("VSP_eye", (0, 0, 0), 0.045, eye, coll)
    e.parent = rig
    e.parent_type = "BONE"
    e.parent_bone = "head"
    e.location = (0.0, -0.08, -0.08)
    for pb in rig.pose.bones:
        pb.rotation_mode = "QUATERNION"
    return rig


MX = Matrix.Diagonal((-1.0, 1.0, 1.0)) if bpy else None


def flip_name(n: str) -> str:
    if n.endswith(".L"):
        return n[:-2] + ".R"
    if n.endswith(".R"):
        return n[:-2] + ".L"
    return n


def rest_rots(rig) -> Dict[str, Matrix]:
    return {b.name: b.matrix_local.to_3x3().normalized() for b in rig.data.bones}


def hierarchy(rig) -> List[str]:
    out: List[str] = []

    def walk(bone):
        out.append(bone.name)
        for c in bone.children:
            walk(c)

    for b in rig.data.bones:
        if b.parent is None:
            walk(b)
    return out


def local_basis(rest, parents, name: str, pose: Dict[str, Matrix]) -> Matrix:
    p = parents[name]
    if p is None:
        return rest[name].transposed() @ pose[name]
    return (rest[p].transposed() @ rest[name]).transposed() @ pose[p].transposed() @ pose[name]


# Which pilot bone drives each mech bone, and how: "dir" matches the bone's direction exactly
# (arms: the silhouette of the form), "delta" copies the change from rest (the spine, head,
# hands and the digitigrade legs keep their own shape).
RETARGET = {
    "hips": "delta", "spine": "delta", "chest": "delta", "neck": "delta", "head": "delta",
    "shoulder": "delta", "upper_arm": "dir", "forearm": "dir", "hand": "delta",
    "thigh": "delta", "shin": "delta", "foot": "delta",
}


def retarget_mirror(src_rest: Dict[str, Matrix], src_pose: Dict[str, Matrix], dst_rest: Dict[str, Matrix],
                    dst_parents: Dict[str, Optional[str]], dst_order: Sequence[str],
                    own_basis: Optional[Dict[str, Matrix]] = None, mirror: bool = True) -> Dict[str, Matrix]:
    """Pilot pose -> mech local rotations. Rotations are armature-space 3x3; with mirror=True the
    source is reflected left/right (x -> -x, .L <-> .R), which is exactly what a figure facing
    her through the glass does. Bones not in RETARGET keep `own_basis` (fins, tail, claws)."""
    own_basis = own_basis or {}
    M = MX if mirror else Matrix.Identity(3)
    pose: Dict[str, Matrix] = {}
    basis: Dict[str, Matrix] = {}
    ident = Matrix.Identity(3)
    for name in dst_order:
        p = dst_parents[name]
        kind = RETARGET.get(name.split(".")[0])
        src = flip_name(name) if mirror else name
        if kind and src in src_pose and src in src_rest:
            S = M @ src_pose[src] @ M
            Sr = M @ src_rest[src] @ M
            cand = (S @ Sr.transposed()) @ dst_rest[name]
            if kind == "dir":
                q = cand.col[1].rotation_difference(S.col[1])
                cand = q.to_matrix() @ cand
            pose[name] = cand
        else:
            b = own_basis.get(name, ident)
            pose[name] = (dst_rest[name] @ b) if p is None else (pose[p] @ (dst_rest[p].transposed() @ dst_rest[name]) @ b)
        basis[name] = local_basis(dst_rest, dst_parents, name, pose)
    return basis


def mech_own(f: int, bones: Sequence[str]) -> Dict[str, Matrix]:
    """Its own life: a slow sinuous tail, fin-vanes that breathe (glide, not flap), claws soft."""
    out = {}
    t = f / FPS
    for n in bones:
        if n.startswith("tail_"):
            k = int(n.split("_")[1])
            out[n] = Euler((math.radians(5.0 * math.sin(1.1 * t - 0.55 * k) + 2.0), 0.0, math.radians(7.0 * math.sin(0.7 * t - 0.5 * k + 0.6))), "XYZ").to_matrix()
        elif n.startswith("wing_root"):
            sg = 1.0 if n.endswith(".L") else -1.0
            out[n] = Euler((math.radians(3.0 * math.sin(0.8 * t)), 0.0, sg * math.radians(4.0 + 3.0 * math.sin(0.55 * t + 0.4))), "XYZ").to_matrix()
        elif n.startswith("fin_"):
            out[n] = Euler((math.radians(2.0 * math.sin(0.9 * t + len(n))), 0.0, 0.0), "XYZ").to_matrix()
        elif n.startswith("claw_"):
            out[n] = Euler((math.radians(12.0), 0.0, 0.0), "XYZ").to_matrix()
    return out


class Mech:
    def __init__(self, rig):
        self.rig = rig
        self.rest = rest_rots(rig)
        self.parents = {b.name: (b.parent.name if b.parent else None) for b in rig.data.bones}
        self.order = hierarchy(rig)
        rig.scale = (MECH_SCALE,) * 3
        self.hips_rest = rig.data.bones["hips"].head_local.copy()
        self.base = MECH_ANCHOR - self.hips_rest * MECH_SCALE

    def bake(self, pilot_rest, samples: Dict[int, Dict[str, Matrix]], pilot_hips: Dict[int, Vector], total: int) -> None:
        rig = self.rig
        rig.animation_data_create()
        rig.animation_data.action = bpy.data.actions.new("SIGHT_seer")
        prev: Dict[str, Quaternion] = {}
        hip0 = pilot_hips[1]
        loc_s = None
        for f in range(1, total + 1):
            sf = max(1, f - LAG)
            src = {n: m.to_3x3().normalized() for n, m in samples[sf].items()}
            sf_h = max(1, f - LAG - 2)
            for n in ("neck", "head"):
                if n in samples[sf_h]:
                    src[n] = samples[sf_h][n].to_3x3().normalized()
            basis = retarget_mirror(pilot_rest, src, self.rest, self.parents, self.order, mech_own(f, self.order))
            for name in self.order:
                pb = rig.pose.bones[name]
                q = basis[name].to_quaternion()
                if name in prev:
                    q.make_compatible(prev[name])
                    q = prev[name].slerp(q, 0.5)        # weight: it follows a little late, smoothly
                prev[name] = q
                pb.rotation_quaternion = q
                pb.keyframe_insert("rotation_quaternion", frame=f)
            d = pilot_hips[sf] - hip0
            mirrored = Vector((d.x, -d.y, d.z)) * MECH_SCALE * 0.8
            bob = Vector((0.0, 0.0, 0.35 * math.sin(2 * math.pi * f / 130.0)))
            loc = self.base + mirrored + bob
            loc_s = loc if loc_s is None else loc_s.lerp(loc, 0.5)
            rig.location = loc_s
            rig.keyframe_insert("location", frame=f)

    def sample(self, frames: Sequence[int], names: Sequence[str]) -> Dict[int, Dict[str, Vector]]:
        sc = bpy.context.scene
        hidden = [o for o in self.rig.children_recursive if o.type == "MESH" and not o.hide_viewport]
        for o in hidden:
            o.hide_viewport = True
        out = {}
        for f in frames:
            sc.frame_set(f)
            mw = self.rig.matrix_world
            out[f] = {n: mw @ self.rig.pose.bones[n].head for n in names}
            out[f]["eye"] = mw @ (self.rig.pose.bones["head"].matrix @ Vector((0.0, 0.07, -0.1)))
        for o in hidden:
            o.hide_viewport = False
        return out


def mech_glow_keys(total: int) -> None:
    """Dark until her eyes glow: the eye opens on F_EYE0, the seams light in a wave after it, the
    fin-vanes last; the eye flares on F_FLARE."""
    def level(role: str):
        m = bpy.data.materials.get(f"SIGHT_mech_{role}")
        return m.node_tree.nodes.get("Level") if m else None

    plan = {
        "eye": [(1, 0.0), (F_EYE0, 0.0), (F_EYE0 + 4, 1.4), (F_EYE0 + 12, 0.85), (F_FLARE - 2, 1.0), (F_FLARE + 3, 3.2), (F_FLARE + 12, 2.0), (total, 1.8)],
        "glow": [(1, 0.0), (F_EYE0 + 4, 0.0), (F_EYE0 + 22, 1.0), (F_FLARE, 1.0), (F_FLARE + 4, 1.5), (total, 1.3)],
        "energy": [(1, 0.0), (F_EYE0 + 8, 0.0), (F_EYE0 + 26, 1.0), (total, 1.1)],
        "energy_halo": [(1, 0.0), (F_EYE0 + 12, 0.0), (F_EYE0 + 34, 1.0), (total, 1.0)],
    }
    for role, keys in plan.items():
        n = level(role)
        if n is None:
            continue
        for f, v in keys:
            n.outputs[0].default_value = v
            n.outputs[0].keyframe_insert("default_value", frame=f)
        if role == "energy_halo":
            m = bpy.data.materials[f"SIGHT_mech_{role}"].node_tree.nodes.get("LevelA")
            if m is not None:
                for f, v in keys:
                    m.outputs[0].default_value = v
                    m.outputs[0].keyframe_insert("default_value", frame=f)


# --------------------------------------------------------------------------------------
# The mech through the Void Seer v1 API (the default): build_model, bake_pilot_action,
# set_eye_glow. The .blend loader and the proxy above stay for --mech PATH / --mech none.
# --------------------------------------------------------------------------------------
SEER_SCRIPT = BLENDER_DIR / "void_seer_model_v1.py"
EYE_BASE = 12.0          # the eye's emission at glow level 1 (the game's model: 1.8, too dim at 12x in space)
EYE_PLAN = [(1, 0.0), (F_EYE0, 0.0), (F_EYE0 + 4, 1.4), (F_EYE0 + 12, 0.85), (F_FLARE - 2, 1.0), (F_FLARE + 3, 3.0), (F_FLARE + 12, 2.0), (TOTAL, 1.8)]


class SeerV1:
    """The Seer built by its own script into this scene, CG materials on its roles (the eye
    keeps its own material so set_eye_glow drives it), 12x, mirroring her via
    bake_pilot_action and then LAG frames late."""

    def __init__(self, coll):
        import runpy
        self.ns = runpy.run_path(str(SEER_SCRIPT), run_name="void_seer")
        self.S = self.ns["S"]
        rig = self.ns["build_model"]("pbr")
        self.rig = rig
        cache: Dict[str, object] = {}
        for o in [rig] + list(rig.children_recursive):
            if o.type != "MESH":
                continue
            for m in list(o.modifiers):
                if m.type == "SOLIDIFY" and (m.use_flip_normals or m.material_offset != 0):
                    o.modifiers.remove(m)
            for slot in o.material_slots:
                if slot.material is None:
                    continue
                role = slot.material.name.split(".")[0].removeprefix("VS_")
                if role in ("eye", "eye_flare", "outline"):
                    continue
                if role not in cache:
                    cache[role] = mech_material(role)
                slot.material = cache[role]
        eye = self.S.materials["eye"]
        bsdf = eye.node_tree.nodes.get("Principled BSDF")
        if bsdf is not None:
            bsdf.inputs["Emission Strength"].default_value = EYE_BASE
            bsdf.inputs["Emission Color"].default_value = (0.72, 0.42, 1.0, 1)
            bsdf.inputs["Base Color"].default_value = (0.05, 0.03, 0.08, 1)
        eye.pop("gw_base_strength", None)
        rig.scale = (MECH_SCALE,) * 3
        self.hips_rest = rig.data.bones["hips"].head_local.copy()
        self.base = MECH_ANCHOR - self.hips_rest * MECH_SCALE
        rig.location = self.base

    # Pass 3: each of her beats is its own silhouette on the mech. Its body still mirrors her
    # (pose_from_pilot), but the vanes, tail and free claw change state on the same snaps:
    # (her frame, vane state, tail curve, (claw curl, spread)[, ease]). Names are the model's
    # own FIN_* / TAIL_* constants.
    BEATS = [(1, "CALM", "CALM", (14.0, 6.0)), (156, "CALM", "CALM", (14.0, 6.0)),
             (162, "TIGHT", "COIL", (50.0, 4.0)),                    # coil: folded, loaded
             (F_SNAKE, "TRAIL", "STREAM", (66.0, 0.0), "in"),        # snake strike (its blade arm): swept back like a dart
             (176, "TRAIL", "STREAM", (66.0, 0.0)),
             (182, "HALF", "CALM", (30.0, 4.0)),
             (F_MANTIS, "FLARE", "HIGH", (62.0, 8.0), "in"),         # mantis guard: the threat display
             (193, "FLARE", "HIGH", (64.0, 8.0)),
             (F_RAKE, "DOWNSTROKE", "HIGH", (70.0, 10.0), "in"),     # rake: the vanes beat down with it
             (F_WIND, "DOWNSTROKE", "HIGH", (66.0, 10.0)),
             (F_SPIN0, "TIGHT", "COIL", (30.0, 4.0)),                # wound for the spin
             (F_SPIN0 + 5, "TRAIL", "STREAM", (10.0, 14.0)),         # flung round
             (F_SPIN1, "RAISED", "COIL", (40.0, 20.0), "in"),        # lands like a stooping hawk
             (243, "RAISED", "COIL", (44.0, 22.0)),
             (F_STRIKE, "TRAIL", "LASH", (-10.0, 26.0), "in"),       # claw strike: claws open wide
             (258, "TRAIL", "LASH", (-10.0, 26.0)),
             (263, "HALF", "CALM", (10.0, 10.0)),
             (F_COIL, "TIGHT", "COIL", (8.0, 0.0), "in"),            # back into the coil
             (289, "TIGHT", "COIL", (8.0, 0.0)),
             (F_RISE, "UPSTROKE", "HIGH", (62.0, 8.0)),              # risen: vanes high
             (F_RISE + 2, "UPSTROKE", "HIGH", (64.0, 8.0)),
             (F_FLARE, "FLARE", "LASH", (70.0, 12.0), "in"),         # the strike and the flare: its biggest shape
             (TOTAL, "FLARE", "LASH", (70.0, 12.0))]

    def _tail(self, name: str, n: int = 6) -> List[Vector]:
        """A model tail curve resampled to n points by arc length (so curves can be mixed)."""
        pts = [Vector((0.0, 0.0, 0.0))] + [Vector(p) for p in self.ns[f"TAIL_{name}"]]
        acc = [0.0]
        for a, b in zip(pts, pts[1:]):
            acc.append(acc[-1] + (b - a).length)
        out = []
        for i in range(1, n + 1):
            t = acc[-1] * i / n
            k = max(j for j in range(len(acc) - 1) if acc[j] <= t + 1e-9) if t < acc[-1] else len(acc) - 2
            u = (t - acc[k]) / max(1e-9, acc[k + 1] - acc[k])
            out.append(pts[k].lerp(pts[k + 1], min(1.0, u)))
        return out

    def beat_state(self, f: float):
        """Vane aims, tail points and claw (curl, spread) at her frame f, snapping like her."""
        ns = self.ns
        keys = self.BEATS
        k = 0
        while k + 1 < len(keys) and keys[k + 1][0] < f:
            k += 1
        a = keys[k]
        b_ = keys[min(k + 1, len(keys) - 1)]
        if b_[0] <= a[0] or f <= a[0]:
            u = 0.0 if f <= a[0] else 1.0
        else:
            u = ease((f - a[0]) / (b_[0] - a[0]), b_[4] if len(b_) > 4 else "s")
        fins = ns["mix_aims"](ns[f"FIN_{a[1]}"], ns[f"FIN_{b_[1]}"], u)
        ta, tb = self._tail(a[2]), self._tail(b_[2])
        tail = [tuple(p.lerp(q, u)) for p, q in zip(ta, tb)]
        claw = tuple(x + (y - x) * u for x, y in zip(a[3], b_[3]))
        return fins, tail, claw

    def bake(self, pilot_rig, total: int) -> None:
        """Mirror her through the model's API (pose_from_pilot), lay the beat's vanes, tail and
        claws on top, and run the springs on the vanes and tail only (stiffened so they settle
        inside a hold): the body takes her pose exactly, so its snaps stop dead, LAG frames late."""
        rig = self.rig
        ns = self.ns
        common = ns["common"]
        meshes = [o for o in list(pilot_rig.children_recursive) + list(rig.children_recursive)
                  if o.type in ("MESH", "CURVES", "CURVE") and not o.hide_viewport]
        for o in meshes:
            o.hide_viewport = True
        sc = bpy.context.scene
        springs = self.S.springs
        try:
            targets, previous = [], None
            for f in range(1, total + 1):
                sc.frame_set(f)
                fins, tail_pts, (curl, spread) = self.beat_state(f)
                pose = ns["pose_from_pilot"](pilot_rig, mirror=True, fins=fins, tail_points=tail_pts, compat=previous or ns["IDLE"] or None)
                pose.update(ns["claws"]("L", curl, spread))
                previous = pose
                targets.append(ns["add_pose"](pose, ns["hover_motion"]((f - 1) / 96.0, 0.3)))
            body = {n for n in springs if not n.startswith(("fin_", "wing_root", "tail"))}
            self.S.springs = {n: (fr * 1.5, max(dm, 0.55)) for n, (fr, dm) in springs.items() if n not in body}
            poses = common.simulate_springs(targets, False, 1.0)
        finally:
            self.S.springs = springs
            for o in meshes:
                o.hide_viewport = False
        rig.animation_data_create()
        action = bpy.data.actions.new("SIGHT_seer_mirror")
        rig.animation_data.action = action
        for f, pose in zip(range(1, total + 1), poses):
            common.apply_pose(pose)
            for pb in rig.pose.bones:
                pb.keyframe_insert("rotation_euler", frame=f)
            rig.pose.bones["root"].keyframe_insert("location", frame=f)
        # it follows her LAG frames late (the first pose holds)
        for fc in fcurves_of(action):
            for kp in fc.keyframe_points:
                kp.co.x += LAG
                kp.handle_left.x += LAG
                kp.handle_right.x += LAG
            fc.extrapolation = "CONSTANT"
        # a slow drift in space on the object (the root already carries her weight shifts)
        for f in range(1, total + 1, 4):
            rig.location = self.base + Vector((0.0, 0.0, 0.35 * math.sin(2 * math.pi * f / 130.0)))
            rig.keyframe_insert("location", frame=f)

    def glow_keys(self) -> None:
        for f, v in EYE_PLAN:
            self.ns["set_eye_glow"](v, frame=f)

    def sample(self, frames: Sequence[int], names: Sequence[str]) -> Dict[int, Dict[str, Vector]]:
        return Mech.sample(self, frames, names)


# --------------------------------------------------------------------------------------
# Cameras
# --------------------------------------------------------------------------------------


def reflect(p: Vector) -> Vector:
    return Vector((p.x, 2.0 * GLASS_Y - p.y, p.z))


# Pass 4 tried the reveal more side-on both ways (--reveal SIDE:YAW renders either):
#   1:36  over her right shoulder: the palm, claw and final shots' side of the line, so her
#         strike goes screen right like the rest; but the Well leaves the frame, she sits low in
#         the corner, and the spear still reads against dark glass (~1.7x v2's length on screen).
#   -1:32 over her left: the Well stays between her and the mech and the spear crosses it, the
#         clearest read; but it sits across the line from the palm, claw and final shots.
#   -1:19 passes 1-3: the spear mostly into depth.
# James picked -1:32 (2026-12-10), the default since the final.
REVEAL_SIDE = -1.0       # +1: over her right shoulder; -1: over her left
REVEAL_YAW = 32.0        # degrees round from straight behind her (passes 1-3: 19)
REVEAL_AIM = 0.55        # her head's share of the aim (the rest: the mech's chest)
REVEAL_LAZY = 5.0        # frames: how late and smooth the operator follows her and the mech
REVEAL_DIST = (2.48, 2.07)   # metres from her spot, start and end of the push


def camera_specs(pil: Dict[int, Dict[str, Vector]], mec: Dict[int, Dict[str, Vector]], ranges):
    """Shot name -> function(f, u) -> (location, aim, lens mm, focus point, f-stop)."""
    R = {n: (a, b) for n, a, b in ranges}
    V = Vector

    def station(f, u):
        a = V((-62.0, -168.0, 92.0)) * 1.5       # pulled back: the station reads as a silhouette against the Well
        b = V((-50.0, -146.0, 80.0)) * 1.5
        loc = a.lerp(b, smooth(u * 0.9 + 0.1) if u > 0 else 0.0)
        aim = loc + V((0.31, 0.89, -0.34)) * 100.0
        return loc, aim, 30.0, V((0.0, 0.0, 1.0)), 11.0

    def tie(f, u):
        h = pil[f]["head"]
        k = pil[f]["knot"]
        loc = h + V((0.16, -0.86, 0.16)) + V((-0.02, 0.08, -0.01)) * smooth(u)
        aim = k + V((0.0, 0.0, -0.02))
        return loc, aim, 50.0, k, 2.8

    def glow(f, u):
        e = pil[f]["band"]
        loc = e + V((0.07, 0.62 - 0.10 * smooth(u), -0.01))
        return loc, e + V((0.0, 0.0, -0.01)), 85.0, e, 4.0

    def lazy(track_: Dict[int, Dict[str, Vector]], key: str, f: int, sigma: float = REVEAL_LAZY) -> Vector:
        """A point the operator follows a little late and smooth (Gaussian over +-3 sigma)."""
        acc, ws = Vector((0.0, 0.0, 0.0)), 0.0
        for g in range(int(f - 3 * sigma), int(f + 3 * sigma) + 1):
            if g in track_:
                w = math.exp(-0.5 * ((g - f) / sigma) ** 2)
                acc += track_[g][key] * w
                ws += w
        return acc / ws

    def reveal(f, u):
        # Over her shoulder (REVEAL_SIDE), REVEAL_YAW round from straight behind her (see the
        # note at REVEAL_SIDE): 33 mm, 1.78 -> 1.74 m high, a push from 2.48 m to 2.07 m off her
        # spot (at -1:19 that is passes 1-3's (-0.80, -1.75) -> (-0.68, -1.35)). Aim on the
        # bisector of her head and the mech's chest; pass 4 follows both lazily (REVEAL_LAZY),
        # so the framing doesn't chase the strikes.
        h = lazy(pil, "head", f)
        m = lazy(mec, "chest", f)
        t = math.radians(REVEAL_YAW)
        d = REVEAL_DIST[0] + (REVEAL_DIST[1] - REVEAL_DIST[0]) * smooth(u)
        loc = V((PILOT_AT.x + REVEAL_SIDE * d * math.sin(t), PILOT_AT.y - d * math.cos(t), 1.78 - 0.04 * smooth(u)))
        aim = loc + (h - loc).normalized() * REVEAL_AIM + (m - loc).normalized() * (1.0 - REVEAL_AIM)
        rf = smooth((f - (F_EYE0 + 4)) / 22.0)
        focus = pil[f]["head"].lerp(mec[f]["chest"], rf)
        return loc, aim, 33.0, focus, 2.8 + 1.2 * rf

    f_cut = R["claw"][0]
    # Three-quarter on both sides of the match cut, so the push reads across the frame rather
    # than foreshortened into the lens: off her right front, a little high. The mech's camera
    # is hers turned half round its own vertical (not mirrored), scaled 12x, so it sees the
    # mech's own right front: the same screen direction, size and place.
    yaw = math.radians(38.0)
    off = V((1.95 * math.sin(yaw), 1.95 * math.cos(yaw), 0.22))   # camera from her chest, world metres
    look = V((0.10, 0.32, -0.04))

    def half_turn(v):
        return V((-v.x, -v.y, v.z))

    def palm(f, u):
        c = pil[f_cut]["chest"]
        loc = c + off + V((0.0, 0.02 * u, 0.0))
        hand = pil[f]["hand.R"]
        return loc, c + look, 40.0, hand, 2.8

    # Pass 3: the mech's camera anchors on its chest where its claw LANDS (F_STRIKE + LAG = 251),
    # as hers anchors on her chest after her lunge; anchored at the cut (248, its pose four
    # frames back, before its lunge), the longer lunge carried its claw out of frame right.
    # Now it lunges into the framing and the claw lands where hers did.
    f_land = F_STRIKE + LAG

    # Its arm is longer than hers for its body, so its claw tips landed past the right edge:
    # the camera trucks sideways (screen right only: same angle, lens and distance, so the
    # match cut's screen size holds) by a fifth of its chest-to-claw span.
    c_land = mec[f_land]["chest"]
    cam_dir = (half_turn(look - off)).normalized()
    right = cam_dir.cross(V((0.0, 0.0, 1.0))).normalized()
    truck = right * (0.22 * (mec[f_land]["hand.L"] - c_land).dot(right))

    def claw(f, u):
        c = c_land + truck
        loc = c + half_turn(off + V((0.0, 0.02 * u, 0.0))) * MECH_SCALE
        hand = mec[f]["hand.R"]
        return loc, c + half_turn(look) * MECH_SCALE, 40.0, hand, 2.8 * MECH_SCALE ** 0.5

    f_ref = R["final"][1] - 18
    rch = reflect(pil[f_ref]["chest"])
    mch = mec[f_ref]["chest"]
    d = (rch - mch).normalized()
    t = (rch.y - (-1.55)) / -d.y
    cam_end = rch + d * t + V((0.0, 0.0, 0.12))

    def final(f, u):
        loc = (cam_end + V((0.10, -0.55, 0.05))).lerp(cam_end, smooth(u))
        aim = mec[f]["chest"] + V((0.0, 0.0, 1.5))
        return loc, aim, 30.0, rch, 5.6

    return {"station": station, "tie": tie, "glow": glow, "reveal": reveal, "palm": palm, "claw": claw, "final": final}


def build_cameras(specs, ranges, coll):
    sc = bpy.context.scene
    cams = {}
    for name, f0, f1 in ranges:
        data = bpy.data.cameras.new(f"CAM_{name}")
        data.sensor_width = 36.0
        data.sensor_fit = "HORIZONTAL"
        data.clip_start = 0.03 if name in ("tie", "glow", "palm") else 0.1
        data.clip_end = 8000.0
        data.dof.use_dof = True
        cam = bpy.data.objects.new(f"CAM_{name}", data)
        coll.objects.link(cam)
        drift = random.Random(sum(map(ord, name)))
        ph = drift.uniform(0, 6.0)
        for f in range(f0, f1 + 1):
            u = (f - f0) / max(1, f1 - f0)
            loc, aim, lens, focus, fstop = specs[name](f, u)
            j = {"station": 0.08, "claw": 0.05}.get(name, 0.004)
            loc = Vector(loc) + Vector((j * math.sin(f * 0.11 + ph), j * 0.6 * math.sin(f * 0.083 + 2 * ph), j * math.sin(f * 0.067 + 3 * ph)))
            d = Vector(aim) - loc
            cam.location = loc
            cam.rotation_euler = d.to_track_quat("-Z", "Y").to_euler()
            data.lens = lens
            data.dof.focus_distance = max(0.1, (Vector(focus) - loc).dot(d.normalized()))
            data.dof.aperture_fstop = fstop
            cam.keyframe_insert("location", frame=f)
            cam.keyframe_insert("rotation_euler", frame=f)
            data.keyframe_insert("lens", frame=f)
            data.dof.keyframe_insert("focus_distance", frame=f)
            data.dof.keyframe_insert("aperture_fstop", frame=f)
        m = sc.timeline_markers.new(name, frame=f0)
        m.camera = cam
        cams[name] = cam
    sc.camera = cams[ranges[0][0]]
    return cams


# --------------------------------------------------------------------------------------
# Render settings and compositing
# --------------------------------------------------------------------------------------


def setup_render(res: Optional[int], samples: Optional[int]) -> None:
    sc = bpy.context.scene
    sc.render.engine = "BLENDER_EEVEE"
    sc.render.resolution_x, sc.render.resolution_y = 1280, 720
    sc.render.resolution_percentage = res or 100
    sc.render.fps = FPS
    sc.frame_start, sc.frame_end = 1, TOTAL
    sc.render.image_settings.file_format = "PNG"
    sc.render.image_settings.color_mode = "RGB"
    sc.render.image_settings.color_depth = "8"
    ee = sc.eevee
    ee.taa_render_samples = samples or 24
    ee.use_shadows = True
    try:
        ee.shadow_pool_size = "1024"      # 512 overflowed ("Shadow buffer full", ~2260/2048 pages)
    except (AttributeError, TypeError):
        pass
    for attr, v in (("shadow_ray_count", 1), ("shadow_step_count", 6), ("use_raytracing", True), ("ray_tracing_method", "SCREEN"),
                    ("motion_blur_steps", 1), ("use_bokeh_jittered", False)):
        try:
            setattr(ee, attr, v)
        except (AttributeError, TypeError):
            pass
    try:
        ee.ray_tracing_options.resolution_scale = "2"
    except (AttributeError, TypeError):
        pass
    sc.render.use_motion_blur = True
    sc.render.motion_blur_shutter = 0.5
    sc.view_settings.view_transform = "AgX"
    for look in ("AgX - Medium High Contrast", "Medium High Contrast"):
        try:
            sc.view_settings.look = look
            break
        except TypeError:
            continue
    sc.view_settings.exposure = 0.0
    build_compositor()


CYCLES_SAMPLES = 128      # adaptive (CYCLES_NOISE), then OIDN


CYCLES_NOISE = 0.015


def setup_cycles(samples: Optional[int], res: Optional[int]) -> None:
    """The final: Cycles at 1920x1080 on the desktop GPU (desk_gpu_boot.py picks the device).
    Everything else is the EEVEE scene as built: the light linking, the camera-ray-only stars
    and the compositor (bloom, vignette, grain) work the same in both engines. The planar probe
    is EEVEE's only; Cycles reflects every pane for real. Indirect light is clamped and glossy
    filtered against fireflies off the glossy black suit, the lacquered walls and the glass."""
    sc = bpy.context.scene
    sc.render.engine = "CYCLES"
    cy = sc.cycles
    cy.device = "GPU"
    cy.samples = samples or CYCLES_SAMPLES
    cy.use_adaptive_sampling = True
    cy.adaptive_threshold = CYCLES_NOISE
    cy.use_denoising = True
    for attr, v in (("denoiser", "OPENIMAGEDENOISE"), ("denoising_use_gpu", True), ("denoising_input_passes", "RGB_ALBEDO_NORMAL"),
                    ("denoising_prefilter", "ACCURATE")):
        try:
            setattr(cy, attr, v)
        except (AttributeError, TypeError):
            pass
    cy.max_bounces, cy.diffuse_bounces, cy.glossy_bounces = 8, 3, 4
    cy.transmission_bounces, cy.volume_bounces, cy.transparent_max_bounces = 8, 0, 16
    cy.caustics_reflective = cy.caustics_refractive = False
    cy.blur_glossy = 1.0
    cy.sample_clamp_direct = 0.0
    cy.sample_clamp_indirect = 6.0
    cy.use_animated_seed = True
    sc.render.resolution_x, sc.render.resolution_y = 1920, 1080
    sc.render.resolution_percentage = res or 100
    sc.render.use_motion_blur = True
    sc.render.motion_blur_shutter = 0.5
    cycles_lights()
    cycles_materials()
    tree = sc.compositing_node_group
    for nd in (tree.nodes if tree else []):
        if nd.bl_idname == "CompositorNodeBlur":       # the vignette's softness is in pixels (set for 1280)
            sz = nd.inputs["Size"].default_value
            nd.inputs["Size"].default_value = (sz[0] * 1.5, sz[1] * 1.5)
    print(f"CYCLES {cy.samples} samples, noise {CYCLES_NOISE}, {sc.render.resolution_x}x{sc.render.resolution_y} at {sc.render.resolution_percentage}%", flush=True)


CYCLES_HAIR = {"Reflection": 0.5, "Transmission": 0.2, "Secondary Reflection": 0.25}   # Huang lobes
CYCLES_GLASS = (0.02, 0.10)   # the plain panes' reflectance, square-on and grazing (EEVEE: 0.11, 0.6, seen only in screen space)


def cycles_materials() -> None:
    """Two look matches, on the scene's copies only (the pilot file is untouched):
    - Her hair. The pilot's Cycles output is a Chiang hair BSDF (melanin 1.0) whose lobes can't be
      weighted; behind her kickers it went mid-grey, where EEVEE (its own output, direct colour)
      keeps it black with a sheen. Huang with the lobes turned down matches EEVEE.
    - The plain panes. EEVEE reflects in them only what is on screen, so in the animatic only the
      coated centre pane shows her reflection; Cycles reflects for real, and her lit reflection
      showed in every pane, one beside the mech (the side panes are seen at a slant, where the
      Fresnel ramp went to 0.6). Plain glass at 0.02-0.10 keeps the one in the coated pane."""
    for m in bpy.data.materials:
        nt = m.node_tree if m.use_nodes else None
        if nt is None:
            continue
        if "hair" in m.name.lower():
            for nd in nt.nodes:
                if nd.bl_idname == "ShaderNodeBsdfHairPrincipled" and nd.parametrization == "MELANIN":
                    nd.model = "HUANG"
                    for k, v in CYCLES_HAIR.items():
                        if k in nd.inputs:
                            nd.inputs[k].default_value = v
                    print(f"CYCLES hair {m.name}: Huang {CYCLES_HAIR}", flush=True)
        if m.name == "SIGHT_glass":
            for nd in nt.nodes:
                if nd.bl_idname == "ShaderNodeMapRange" and abs(nd.inputs["To Min"].default_value - 0.11) < 1e-3:
                    nd.inputs["To Min"].default_value, nd.inputs["To Max"].default_value = CYCLES_GLASS
                    print(f"CYCLES glass {m.name}: reflectance {CYCLES_GLASS}", flush=True)


def cycles_lights() -> None:
    """The scene's lights are set up for EEVEE; give Cycles the same light.
    - No light is seen by the camera (Cycles shows area lights as bright cards).
    - Her kickers cast shadows (EEVEE's don't; see below).
    - EEVEE's per-light diffuse and specular factors (the room's lights have no specular, her
      kickers 0.4-0.5, her strips no diffuse) don't exist in Cycles: a light whose factors
      differ becomes a diffuse-only light and a glossy-only twin, each coloured by its factor.
      Without this the room's lights showed as cards in the glass and the glossy floor, and her
      black hair went silver.
    - EEVEE's cutoff distances (the mech's lights never reach the deck or the station) don't
      exist either: a still light with a cutoff is linked to the objects within its reach."""
    lights = [o for o in bpy.data.objects if o.type == "LIGHT"]
    for ob in lights:
        lt = ob.data
        ob.visible_camera = False
        if ob.name.startswith("SIGHT_her_"):
            # her kickers cast shadows in Cycles: unshadowed, their light went through one hand
            # into the other and came back out of the skin as a hot orange line (subsurface),
            # e.g. where her wrists cross in the tie (63-80) and on her hands in the reveal
            lt.use_shadow = True
        if lt.use_custom_distance and ob.parent is None and ob.animation_data is None and ob.light_linking.receiver_collection is None:
            reach = bpy.data.collections.new(f"CYC_reach.{ob.name}")
            for o in bpy.data.objects:
                if o.type not in ("MESH", "CURVE", "CURVES", "SURFACE", "META", "FONT") or not o.bound_box:
                    continue
                mw = o.matrix_world
                pts = [mw @ Vector(c) for c in o.bound_box]
                lo = Vector(tuple(min(q[i] for q in pts) for i in range(3)))
                hi = Vector(tuple(max(q[i] for q in pts) for i in range(3)))
                near = Vector(tuple(min(max(ob.location[i], lo[i]), hi[i]) for i in range(3)))
                if (near - ob.location).length <= lt.cutoff_distance + 0.5:
                    reach.objects.link(o)
            ob.light_linking.receiver_collection = reach
            print(f"CYCLES {ob.name}: cutoff {lt.cutoff_distance:.0f} m -> linked to {len(reach.objects)} objects", flush=True)
        dif, spec = lt.diffuse_factor, lt.specular_factor
        if abs(dif - 1.0) < 1e-3 and abs(spec - 1.0) < 1e-3:
            continue
        base = tuple(lt.color)
        if dif < 1e-3 or spec < 1e-3:                    # one part only
            keep = spec if dif < 1e-3 else dif
            lt.color = tuple(c * keep for c in base)
            ob.visible_diffuse = spec < 1e-3
            ob.visible_glossy = dif < 1e-3
            continue
        lt.color = tuple(c * dif for c in base)
        ob.visible_glossy = False
        g_data = lt.copy()                               # shares the energy keys
        g_data.color = tuple(c * spec for c in base)
        g = bpy.data.objects.new(ob.name + ".gloss", g_data)
        for coll in ob.users_collection:
            coll.objects.link(g)
        g.parent = ob
        g.matrix_parent_inverse = Matrix.Identity(4)
        g.visible_camera = g.visible_diffuse = g.visible_volume_scatter = False
        g.light_linking.receiver_collection = ob.light_linking.receiver_collection
    print(f"CYCLES lights: {len(lights)} from EEVEE's, now {sum(1 for o in bpy.data.objects if o.type == 'LIGHT')}", flush=True)


def grain_image(size: int = 512, seed: int = 7):
    import numpy as np

    rng = np.random.default_rng(seed)
    noise = rng.normal(0.0, 1.0, (size, size)).astype(np.float32)
    noise = (noise + np.roll(noise, 1, 0) * 0.5 + np.roll(noise, 1, 1) * 0.5) / 2.0
    img = bpy.data.images.new("grain", size, size, float_buffer=True)
    px = np.empty((size, size, 4), dtype=np.float32)
    px[..., 0] = px[..., 1] = px[..., 2] = 0.5 + 0.18 * noise
    px[..., 3] = 1.0
    img.pixels.foreach_set(px.ravel())
    img.pack()
    return img


def build_compositor() -> None:
    """Bloom (the violet glows want it), a gentle vignette, fine grain."""
    sc = bpy.context.scene
    tree = bpy.data.node_groups.new("SIGHT_comp", "CompositorNodeTree")
    sc.compositing_node_group = tree
    tree.interface.new_socket("Image", in_out="OUTPUT", socket_type="NodeSocketColor")
    nb = NB(tree)
    rl = nb.node("CompositorNodeRLayers")
    out = nb.node("NodeGroupOutput")
    glare = nb.node("CompositorNodeGlare")
    glare.inputs["Type"].default_value = "Bloom"
    glare.inputs["Quality"].default_value = "Medium"
    glare.inputs["Threshold"].default_value = 1.1
    glare.inputs["Strength"].default_value = 0.4
    glare.inputs["Size"].default_value = 0.6
    nb.link(rl.outputs["Image"], glare.inputs["Image"])
    image = glare.outputs[0]
    mask = nb.node("CompositorNodeEllipseMask")
    mask.inputs["Size"].default_value = (0.95, 0.85)
    blur = nb.node("CompositorNodeBlur")
    blur.inputs["Size"].default_value = (200, 200)
    nb.link(mask.outputs[0], blur.inputs["Image"])
    vig = nb.maprange(blur.outputs[0], 0.0, 1.0, 0.72, 1.0)
    comb = nb.node("CompositorNodeCombineColor")
    for i in range(3):
        nb.put(comb.inputs[i], vig)
    comb.inputs[3].default_value = 1.0
    image = nb.mix(1.0, image, comb.outputs[0], blend="MULTIPLY")
    plate = nb.node("CompositorNodeImage")
    plate.image = grain_image()
    move = nb.node("CompositorNodeTranslate", name="GrainOffset")
    move.inputs["Extension X"].default_value = "Repeat"
    move.inputs["Extension Y"].default_value = "Repeat"
    nb.link(plate.outputs[0], move.inputs["Image"])
    rng = random.Random(11)
    for frame in range(1, TOTAL + 1):
        move.inputs["X"].default_value = rng.uniform(0, 512)
        move.inputs["Y"].default_value = rng.uniform(0, 512)
        move.inputs["X"].keyframe_insert("default_value", frame=frame)
        move.inputs["Y"].keyframe_insert("default_value", frame=frame)
    grain = nb.mix(0.07, (0.5, 0.5, 0.5, 1.0), move.outputs[0])
    image = nb.mix(1.0, image, grain, blend="OVERLAY")
    nb.link(image, out.inputs[0])


# --------------------------------------------------------------------------------------
# The scene
# --------------------------------------------------------------------------------------


def clear() -> None:
    for obj in list(bpy.data.objects):
        bpy.data.objects.remove(obj, do_unlink=True)
    for coll in list(bpy.data.collections):
        bpy.data.collections.remove(coll)
    for block in (bpy.data.meshes, bpy.data.materials, bpy.data.armatures, bpy.data.cameras, bpy.data.lights, bpy.data.actions):
        for b in list(block):
            block.remove(b)


# --------------------------------------------------------------------------------------
# The knot: two cloth ends from the band's back to her hands, crossing and cinching, then
# hanging as tails; a knot that forms, loose, and pulls tight. Driven from her sampled pose,
# so it rides any pilot with the contract's head and hand bones. (Blocking: the new pilot's
# own cloth may replace these ends; the band itself stays the pilot's.)
# --------------------------------------------------------------------------------------


def tie_material():
    mat, nb, out = new_material("SIGHT_tie_cloth")
    co = nb.coords("Object")
    b = nb.principled(Base_Color=(0.018, 0.017, 0.022, 1), Roughness=0.85, Sheen_Weight=0.5)
    nb.link(nb.bump(nb.noise(nb.vmath("MULTIPLY", co, (300.0, 300.0, 40.0)), 2.0), 0.2, 0.0006), b.inputs["Normal"])
    nb.link(b.outputs[0], out.inputs["Surface"])
    return mat


def pilot_tie_parts(rig) -> Dict[str, object]:
    """The pilot's own knot and tails (separate objects on the head bone), by name."""
    parts = {}
    for o in rig.children_recursive:
        n = o.name.lower()
        if "blindfold" in n and "knot" in n:
            parts["knot"] = o
        elif "blindfold" in n and "tail" in n:
            parts["tail." + o.name[-1].upper()] = o
    return parts


def rest_points(rig, ob) -> List[Vector]:
    """A bone-parented mesh's vertices in the rig's armature space at rest."""
    if ob.parent_type == "BONE" and ob.parent_bone:
        bone = rig.data.bones[ob.parent_bone]
        m = bone.matrix_local @ Matrix.Translation((0.0, bone.length, 0.0)) @ ob.matrix_parent_inverse @ ob.matrix_basis
    else:
        m = rig.matrix_world.inverted() @ ob.matrix_world
    return [m @ v.co for v in ob.data.vertices]


def tie_knot_rest(rig, b: Body) -> Vector:
    """The scene's knot at rest (armature space): TIE_KNOT from her head centre, or on the
    pilot's own knot when TIE_KNOT is None."""
    if TIE_KNOT is None:
        knot = pilot_tie_parts(rig).get("knot")
        if knot is not None:
            pts = rest_points(rig, knot)
            return sum(pts, Vector()) / len(pts)
        return b.hc + Vector((0.0, 0.11 * b.s, 0.0))
    return b.hc + Vector(TIE_KNOT) * b.s


def pilot_band_points(rig) -> List[Vector]:
    for o in rig.children_recursive:
        if o.name.lower().endswith("blindfold") and o.type == "MESH":
            return rest_points(rig, o)
    return []


def tie_band_fit(rig, b: Body) -> Dict[str, object]:
    """The scene tie's anchors and head radius (armature space, rest): TIE_ANCHOR / TIE_HEAD_R,
    or measured on the pilot's band when None: its outer surface round her head centre."""
    s, hc = b.s, b.hc
    pts = pilot_band_points(rig)

    def around(adeg: float, half: float = 4.0) -> List[Vector]:
        d = Vector((math.sin(math.radians(adeg)), math.cos(math.radians(adeg)), 0.0))
        return [p for p in pts if Vector((p.x - hc.x, p.y - hc.y, 0.0)).normalized().dot(d) > math.cos(math.radians(half))]

    anchors = {}
    for sd, sx in (("L", 1.0), ("R", -1.0)):
        if TIE_ANCHOR is not None:
            ax, ay = TIE_ANCHOR[0], TIE_ANCHOR[1]
            az = TIE_ANCHOR[2] if len(TIE_ANCHOR) > 2 else 0.0
            anchors[sd] = hc + Vector((sx * ax * s, ay * s, az * s))
            continue
        sel = around(sx * TIE_ANCHOR_DEG)
        if sel:
            r = max(Vector((p.x - hc.x, p.y - hc.y, 0.0)).length for p in sel)
            z = 0.5 * (min(p.z for p in sel) + max(p.z for p in sel))
            a = math.radians(sx * TIE_ANCHOR_DEG)
            anchors[sd] = Vector((hc.x + r * math.sin(a), hc.y + r * math.cos(a), z))
        else:
            anchors[sd] = hc + Vector((sx * 0.07 * s, 0.075 * s, 0.0))
    # the sphere the ribbons are kept outside: centred at the band's mid-height at the back (it
    # rides ~3 cm above the eye line there), its radius the band's outer surface
    back = [q for a in range(-70, 71, 10) for q in around(a, 5.0)]
    dz = (0.5 * (min(q.z for q in back) + max(q.z for q in back)) - hc.z) if back else 0.0
    centre = hc + Vector((0.0, 0.0, dz))
    if TIE_HEAD_R is not None:
        r_head = TIE_HEAD_R * s
    else:
        ds = sorted(Vector((q.x - hc.x, q.y - hc.y, 0.0)).length for q in back)
        r_head = (ds[int(0.8 * (len(ds) - 1))] + 0.001 * s) if ds else 0.10 * s
    return {"anchors": anchors, "r_head": r_head, "centre": centre}


def tie_fit_report(rig, b: Body) -> None:
    """Measure the pilot's knot, band and tails against the TIE_* settings (printed as "TIE fit")."""
    parts = pilot_tie_parts(rig)
    s = b.s
    fit = tie_band_fit(rig, b)
    rep = {"scene_knot_from_head_centre_s": tuple(round(c, 3) for c in (tie_knot_rest(rig, b) - b.hc) / s),
           "tie_hands_shift_m": tuple(round(c, 3) for c in b.knot_shift),
           "scene_anchors_from_head_centre_s": {sd: tuple(round(c, 3) for c in (a - b.hc) / s) for sd, a in fit["anchors"].items()},
           "scene_head_r_s": round(fit["r_head"] / s, 3),
           "scene_head_sphere_centre_from_head_centre_s": tuple(round(c, 3) for c in (fit["centre"] - b.hc) / s),
           "scene_ribbon_width_s": TIE_WIDTH}
    if "knot" in parts:
        pts = rest_points(rig, parts["knot"])
        c = sum(pts, Vector()) / len(pts)
        rep["pilot_knot_from_head_centre_s"] = tuple(round(v, 3) for v in (c - b.hc) / s)
    for o in rig.children_recursive:
        if o.name.lower().endswith("blindfold") and o.type == "MESH":
            pts = rest_points(rig, o)
            back = [p for p in pts if p.y > b.hc.y + 0.04 * s]          # the band's back, where the ends leave it
            if back:
                rep["pilot_band_height_at_back_s"] = round((max(p.z for p in back) - min(p.z for p in back)) / s, 3)
    for k in ("tail.L", "tail.R"):
        if k in parts:
            pts = rest_points(rig, parts[k])
            rep[f"pilot_{k}_lowest_z_m"] = round(min(p.z for p in pts), 3)
    print("TIE fit", rep)


def build_tie(rig, b: Body, samples: Dict[int, Dict[str, Matrix]], total: int) -> List[object]:
    s = b.s
    bl = rig.data.bones
    head_rest_inv = bl["head"].matrix_local.inverted()
    hc = b.hc
    fit = tie_band_fit(rig, b)
    r_head = fit["r_head"]
    knot_rest = tie_knot_rest(rig, b)
    anchors = fit["anchors"]
    # after the release the free ends hang the way the pilot's own tails do (they take over at
    # TIE_HANDOVER): from the knot toward each tail's rest tip; centred and straight down if none
    parts = pilot_tie_parts(rig)
    tail_tip = {}
    for sd in "LR":
        ob = parts.get(f"tail.{sd}")
        if ob is not None:
            tp = rest_points(rig, ob)
            tail_tip[sd] = max(tp, key=lambda q: (q - knot_rest).length) - knot_rest
    mat = tie_material()
    coll = rig.users_collection[0]
    width = TIE_WIDTH * s

    def head_pt(m: Matrix, p: Vector) -> Vector:
        return m @ (head_rest_inv @ p)

    def outside(m: Matrix, p: Vector, centre_rest: Vector) -> Vector:
        c = head_pt(m, centre_rest)
        d = p - c
        return c + d.normalized() * r_head if d.length < r_head else p

    objs = []
    curves = {}
    for sd in "LR":
        cu = bpy.data.curves.new(f"SIGHT_tie_end.{sd}", "CURVE")
        cu.dimensions = "3D"
        cu.extrude = width / 2
        cu.resolution_u = 8
        cu.twist_mode = "Z_UP"
        sp = cu.splines.new("NURBS")
        sp.points.add(5)          # 6 points
        sp.order_u = 3
        sp.use_endpoint_u = True
        ob = bpy.data.objects.new(f"SIGHT_tie_end.{sd}", cu)
        ob.data.materials.append(mat)
        coll.objects.link(ob)
        ob.parent = rig
        ob.matrix_parent_inverse = Matrix.Identity(4)
        sol = ob.modifiers.new("Thick", "SOLIDIFY")
        sol.thickness = 0.002
        curves[sd] = sp
        objs.append(ob)
    # the knot
    bmk = bmesh.new()
    bmesh.ops.create_uvsphere(bmk, u_segments=14, v_segments=9, radius=0.014 * s)
    bmesh.ops.scale(bmk, vec=(1.5, 0.75, 1.0), verts=bmk.verts)
    knot = bm_object("SIGHT_tie_knot", bmk, mat, coll)
    knot.parent = rig
    knot.matrix_parent_inverse = Matrix.Identity(4)
    objs.append(knot)
    lag: Dict[str, Vector] = {}
    for f in range(1, total + 1):
        m = samples[f]["head"]
        kw = ramp(f, F_KNOT0, F_KNOT0 + 14)                     # the ends wrap into a knot
        rel = ramp(f, F_RELEASE, F_RELEASE + 10)                # her hands let go
        K = head_pt(m, knot_rest)
        for sd, sx in (("L", 1.0), ("R", -1.0)):
            A = head_pt(m, anchors[sd])
            hm = samples[f][f"hand.{sd}"]
            G = hm @ Vector((0.0, bl[f"hand.{sd}"].length * 0.5, 0.0))
            # free tails: from the knot, down and out, swinging a little as they settle
            swing = math.sin((f - F_RELEASE) / 3.2) * math.exp(-(f - F_RELEASE) / 14.0) if f > F_RELEASE else 0.0
            if sd in tail_tip:
                down = head_pt(m, knot_rest + tail_tip[sd] * 0.5)
            else:
                down = head_pt(m, knot_rest + Vector((sx * 0.025 * s, 0.035 * s, 0.0))) - Vector((0.0, 0.0, 0.09 * s))
            G_free = down + Vector((sx * 0.012 * s * swing, 0.02 * s * swing, 0.0))
            G = G.lerp(G_free, rel)
            mid = A.lerp(G, 0.5).lerp(K, kw)
            p1 = outside(m, A.lerp(mid, 0.5), fit["centre"])
            # the end beyond the grip, falling below her hand (or below the free tail)
            tdir = (G - mid).normalized() if (G - mid).length > 1e-4 else Vector((0.0, 0.0, -1.0))
            T = G + (tdir * 0.4 + Vector((0.0, 0.0, -1.0))).normalized() * 0.07 * s
            if sd in tail_tip:
                T_free = head_pt(m, knot_rest + tail_tip[sd]) + Vector((sx * 0.02 * s * swing, 0.03 * s * swing, 0.0))
            else:
                T_free = G_free - Vector((0.0, -0.01 * s, 0.10 * s))
            T = T.lerp(T_free, rel)
            T = lag[sd].lerp(T, 0.6) if sd in lag else T
            lag[sd] = T
            pts = [A, p1, outside(m, mid, fit["centre"]), mid.lerp(G, 0.5), G, T]
            for i, p in enumerate(pts):
                curves[sd].points[i].co = (p.x, p.y, p.z, 1.0)
                curves[sd].points[i].keyframe_insert("co", frame=f)
        knot.location = K
        knot.rotation_euler = (m.to_3x3() @ bl["head"].matrix_local.to_3x3().inverted()).to_euler()
        sc = 0.0 if f < F_KNOT0 + 2 else (1.45 * ramp(f, F_KNOT0 + 2, F_KNOT0 + 12) - 0.25 * ramp(f, 80, 86) - 0.2 * ramp(f, 91, 96))
        knot.scale = (max(sc, 0.001),) * 3
        for path in ("location", "rotation_euler", "scale"):
            knot.keyframe_insert(path, frame=f)
    # The hand-over: these play the tie; the pilot's own knot and tails take over at
    # TIE_HANDOVER. (Keyed both ways: set_blindfold keys every blindfold part visible on frame 1,
    # which an unkeyed hide would lose to on playback.)
    for ob, shown in [(o, True) for o in objs] + [(o, False) for o in pilot_tie_parts(rig).values()]:
        for f, vis in ((1, shown), (TIE_HANDOVER, not shown)):
            ob.hide_render = ob.hide_viewport = not vis
            ob.keyframe_insert("hide_render", frame=f)
            ob.keyframe_insert("hide_viewport", frame=f)
    print(f"TIE hands over to the pilot's {sorted(o.name for o in pilot_tie_parts(rig).values())} on {TIE_HANDOVER}")
    return objs


def build_tail_swing(rig, b: Body, samples: Dict[int, Dict[str, Matrix]], total: int) -> Optional[object]:
    """Secondary motion for the pilot's own blindfold tails (rigid meshes on the head bone): a
    small armature of its own on the head bone, a TAIL_BONES chain per tail fitted down the
    tail's middle, weights by distance along it, and an Armature modifier first in each tail's
    stack (scene-side only). The chains are simulated in world space from the sampled head and
    keyed from TIE_HANDOVER on (rest before)."""
    parts = pilot_tie_parts(rig)
    tails = {k[-1]: parts[k] for k in ("tail.L", "tail.R") if k in parts and parts[k].type == "MESH"}
    if not tails:
        print("TAILS none on this pilot: no swing")
        return None
    s = b.s
    bl = rig.data.bones
    head_rest = bl["head"].matrix_local.copy()
    head_len = bl["head"].length
    knot = parts.get("knot")
    knot_c = None
    if knot is not None:
        kp = rest_points(rig, knot)
        knot_c = sum(kp, Vector()) / len(kp)
    # 1. a chain down the middle of each tail (rest, armature space)
    chains: Dict[str, List[Vector]] = {}
    verts: Dict[str, List[Vector]] = {}
    for sd, ob in tails.items():
        pts = rest_points(rig, ob)
        verts[sd] = pts
        top = knot_c if knot_c is not None else max(pts, key=lambda p: p.z)
        near = sorted(pts, key=lambda p: (p - top).length)[:4]
        root = sum(near, Vector()) / len(near)
        order = sorted(pts, key=lambda p: (p - root).length)
        nb = 10
        cents = [root]
        for k in range(nb):
            chunk = order[k * len(order) // nb:(k + 1) * len(order) // nb]
            if chunk:
                cents.append(sum(chunk, Vector()) / len(chunk))
        cents.append(max(pts, key=lambda p: (p - root).length).lerp(cents[-1], 0.3))
        acc = [0.0]
        for a_, b_ in zip(cents, cents[1:]):
            acc.append(acc[-1] + (b_ - a_).length)
        joints = []
        for i in range(TAIL_BONES + 1):
            t = acc[-1] * i / TAIL_BONES
            k = max(j for j in range(len(acc) - 1) if acc[j] <= t + 1e-9) if t < acc[-1] else len(acc) - 2
            u = (t - acc[k]) / max(1e-9, acc[k + 1] - acc[k])
            joints.append(cents[k].lerp(cents[k + 1], min(1.0, u)))
        chains[sd] = joints
    # 2. the armature, on her head bone, its space = hers at rest
    coll = rig.users_collection[0]
    arm = bpy.data.armatures.new("SIGHT_tails_rig")
    ob_arm = bpy.data.objects.new("SIGHT_tails_rig", arm)
    coll.objects.link(ob_arm)
    ob_arm.parent = rig
    ob_arm.parent_type = "BONE"
    ob_arm.parent_bone = "head"
    ob_arm.matrix_parent_inverse = (head_rest @ Matrix.Translation((0.0, head_len, 0.0))).inverted()
    # edit mode on this armature ALONE: with her rig selected too, multi-object editing would
    # take hers through edit mode as well (rebuilding her bones under every reference held)
    vl = bpy.context.view_layer
    prev_active = vl.objects.active
    prev_sel = [o for o in vl.objects if o.select_get()]
    for o in prev_sel:
        o.select_set(False)
    ob_arm.select_set(True)
    vl.objects.active = ob_arm
    bpy.ops.object.mode_set(mode="EDIT")
    for sd, joints in chains.items():
        parent = None
        for i in range(TAIL_BONES):
            eb = arm.edit_bones.new(f"tail.{sd}.{i}")
            eb.head, eb.tail = joints[i], joints[i + 1]
            eb.roll = 0.0
            if parent is not None:
                eb.parent = parent
                eb.use_connect = True
            parent = eb
    bpy.ops.object.mode_set(mode="OBJECT")
    ob_arm.select_set(False)
    for o in prev_sel:
        o.select_set(True)
    vl.objects.active = prev_active
    ob_arm.hide_render = True
    # 3. weights by distance along the chain, and the modifier first in the stack
    for sd, ob in tails.items():
        joints = chains[sd]
        groups = [ob.vertex_groups.new(name=f"tail.{sd}.{i}") for i in range(TAIL_BONES)]
        for vi, p in enumerate(verts[sd]):
            best = (1e9, 0.0)
            for i in range(TAIL_BONES):
                a_, b_ = joints[i], joints[i + 1]
                seg = b_ - a_
                t = max(0.0, min(1.0, (p - a_).dot(seg) / max(1e-12, seg.length_squared)))
                d = (a_ + seg * t - p).length
                if d < best[0]:
                    best = (d, i + t)
            sp = best[1]
            ws = [max(0.0, 1.0 - abs(sp - (i + 0.5))) for i in range(TAIL_BONES)]
            tot = sum(ws) or 1.0
            for i, w in enumerate(ws):
                if w > 0.0:
                    groups[i].add([vi], w / tot, "REPLACE")
        mod = ob.modifiers.new("SIGHT_tail_swing", "ARMATURE")
        mod.object = ob_arm
        mod.use_vertex_groups = True
        try:
            with bpy.context.temp_override(object=ob, active_object=ob):
                bpy.ops.object.modifier_move_to_index(modifier=mod.name, index=0)
        except Exception as exc:   # noqa: BLE001  (last in the stack also works: SUBSURF carries the weights)
            print("TAILS modifier stays last:", exc)
    # 4. simulate. World transform of her rest armature space at frame f:
    mw = rig.matrix_world
    W = {f: mw @ samples[f]["head"] @ head_rest.inverted() for f in range(1, total + 1)}
    up = Vector((0.0, 0.0, 1.0))
    R0 = mw.to_3x3()

    def head_at(t: float) -> Matrix:
        f0 = max(1, min(total, int(math.floor(t))))
        f1 = min(total, f0 + 1)
        u = t - f0
        a_, b_ = W[f0], W[f1]
        loc = a_.to_translation().lerp(b_.to_translation(), u)
        rot = a_.to_quaternion().slerp(b_.to_quaternion(), u)
        return Matrix.Translation(loc) @ rot.to_matrix().to_4x4()

    def yaw_only(rot3: Matrix) -> Matrix:
        """The rotation's twist about world Z (swing-twist), as a matrix."""
        q = rot3.to_quaternion()
        tw = Quaternion((q.w, 0.0, 0.0, q.z))
        return tw.normalized().to_matrix() if tw.magnitude > 1e-6 else Matrix.Identity(3)

    colliders = []
    for name, r in TAIL_COLLIDE:
        bone = bl[name]
        c_rest = 0.5 * (bone.head_local.copy() + bone.tail_local.copy())
        # never push the rest shape: shrink a sphere to clear every free joint at rest
        clear = min((j - c_rest).length for joints in chains.values() for j in joints[1:])
        colliders.append((c_rest, min(r * s, clear - 0.005)))
    dt = 1.0 / (FPS * TAIL_SUBSTEPS)
    start = TIE_HANDOVER - 16
    keyed = {}
    for sd, joints in chains.items():
        n = len(joints)
        segs = [(joints[i] - joints[i - 1]) for i in range(1, n)]
        lens = [v.length for v in segs]
        omega = [2 * math.pi * (TAIL_FREQ[0] + (TAIL_FREQ[1] - TAIL_FREQ[0]) * i / (n - 1)) for i in range(n)]
        rigid = [TAIL_RIGID[0] + (TAIL_RIGID[1] - TAIL_RIGID[0]) * (i - 1) / max(1, n - 2) for i in range(n)]

        def targets(M: Matrix) -> List[Vector]:
            D = M.to_3x3() @ R0.inverted()
            Dz = yaw_only(D)
            out = [M @ joints[0]]
            for i in range(1, n):
                e = R0 @ segs[i - 1]
                d = (Dz @ e).lerp(D @ e, rigid[i]).normalized()
                out.append(out[-1] + d * lens[i - 1])
            return out

        M = head_at(start)
        p = targets(M)
        prev = [v.copy() for v in p]
        frames = {}
        for step in range((total - start) * TAIL_SUBSTEPS + 1):
            t = start + step * dt * FPS
            M = head_at(t)
            T = targets(M)
            carry = (T[0] - p[0]) * (1.0 - TAIL_INERTIA)      # drag: the cloth is partly carried along
            new = [T[0]]
            for i in range(1, n):
                v = (p[i] - prev[i]) / dt
                acc = (T[i] - p[i]) * omega[i] ** 2 - v * (2.0 * TAIL_DAMP * omega[i])
                new.append(p[i] + carry + v * dt + acc * dt * dt)
            # inextensible (follow the leader) and inside a cone round the target, then out of
            # her head, neck and back
            for i in range(1, n):
                d = new[i] - new[i - 1]
                d = d.normalized() if d.length > 1e-9 else (T[i] - T[i - 1]).normalized()
                tgt = (T[i] - T[i - 1]).normalized()
                ang = d.angle(tgt, 0.0)
                lim = math.radians(TAIL_MAX_SWING)
                if ang > lim:
                    axis = tgt.cross(d)
                    if axis.length > 1e-9:
                        d = Quaternion(axis.normalized(), lim) @ tgt
                new[i] = new[i - 1] + d * lens[i - 1]
                for c_rest, r in colliders:
                    c = M @ c_rest
                    off = new[i] - c
                    if off.length < r:
                        new[i] = c + (off.normalized() if off.length > 1e-9 else up) * r
                        d = new[i] - new[i - 1]
                        new[i] = new[i - 1] + d.normalized() * lens[i - 1]
            prev, p = p, new
            if step % TAIL_SUBSTEPS == 0:
                frames[int(round(t))] = (M, [v.copy() for v in p])
        keyed[sd] = frames
    # 5. key the bones (armature space = her rest space: back through the frame's head)
    pose = ob_arm.pose
    swing_peak = {}
    swing_log: Dict[str, Dict[int, float]] = {}
    for sd, frames in keyed.items():
        joints = chains[sd]
        rest_m = [arm.bones[f"tail.{sd}.{i}"].matrix_local.to_quaternion() for i in range(TAIL_BONES)]
        last = [None] * TAIL_BONES
        for pb in (pose.bones[f"tail.{sd}.{i}"] for i in range(TAIL_BONES)):
            pb.rotation_mode = "QUATERNION"
            pb.rotation_quaternion = (1.0, 0.0, 0.0, 0.0)
            pb.keyframe_insert("rotation_quaternion", frame=1)
            pb.keyframe_insert("rotation_quaternion", frame=start)
        for f in range(start + 1, total + 1):
            M, pts = frames[f]
            q = [M.inverted() @ v for v in pts]
            R_prev = Quaternion()
            for i in range(TAIL_BONES):
                r_dir = (joints[i + 1] - joints[i]).normalized()
                n_dir = (q[i + 1] - q[i]).normalized()
                R_i = (R_prev @ r_dir).rotation_difference(n_dir) @ R_prev
                local = R_prev.inverted() @ R_i
                basis = rest_m[i].inverted() @ local @ rest_m[i]
                if last[i] is not None and basis.dot(last[i]) < 0.0:
                    basis.negate()
                last[i] = basis
                pb = pose.bones[f"tail.{sd}.{i}"]
                pb.rotation_quaternion = basis
                pb.keyframe_insert("rotation_quaternion", frame=f)
                R_prev = R_i
            ang = math.degrees((q[-1] - q[0]).normalized().angle((joints[-1] - joints[0]).normalized()))
            if f >= F_KF and ang > swing_peak.get(sd, (0.0, 0))[0]:
                swing_peak[sd] = (round(ang, 1), f)
            swing_log.setdefault(sd, {})[f] = ang
    print(f"TAILS swing on {sorted(tails)} from {start}; chain {[round(sum((c[i + 1] - c[i]).length for i in range(TAIL_BONES)), 3) for c in chains.values()]} m;"
          f" colliders {[round(r, 3) for _, r in colliders]}; peak swing off rest, head space (deg, frame) {swing_peak}")
    for sd, log in swing_log.items():
        print(f"TAILS {sd} swing (deg off rest, head space) every 6 from 140: " + " ".join(f"{f}:{log[f]:.0f}" for f in range(140, total + 1, 6) if f in log))
    ob_arm["swing_log"] = {sd: {str(f): round(a, 1) for f, a in log.items()} for sd, log in swing_log.items()}
    return ob_arm


# --------------------------------------------------------------------------------------
# Her readability (pass 4): rim light, not fill. Two small kickers sit behind her as each
# shot's camera sees her, high and to either side, and follow her chest, so her silhouette
# edges (arms, hooks, shoulders, head) catch a thin violet / cool-white line against the dark
# room; cut off short (they never reach the walls, the glass or the mech). Plus a little more
# of her suit's own seam glow (scene copy of the material only).
# --------------------------------------------------------------------------------------

RIM_SHOTS = {"reveal": 0.75, "palm": 0.8, "final": 1.25}  # energy scale per shot; other shots: off (the
                                                           # reveal's lights her reflection in the glass too)
RIM_W = 160.0                     # each kicker, W, at scale 1
RIM_BACK, RIM_SIDE, RIM_UP = 1.3, 0.62, 0.5   # metres from her chest: away from the camera, to the side, up
RIM_SPEC = 0.4                    # specular share (full spec blew out the glossy shoulder plates)
RIM_COLOURS = {"L": (0.70, 0.55, 1.0), "R": (0.80, 0.86, 1.0)}   # screen left violet, screen right cool white
SEAM_LIFT = 1.7                   # her suit's seam emission, x

# Pass 5, before the final: the shots still murky in pass 4 (the tie close-up, the palm shot's
# close spin crops around 213 and 221, the final's rise 303-310) get more of the same kind of
# light. Still no flat fill, and no change to the room's light or the exposure; every light here
# is linked to her (and the tie's cloth) only. --lift 0 renders pass 4's light.
#   - The rim kickers get stronger in the palm and final shots, and work in the tie shot too,
#     framed on her head there (a close-up), not her chest.
#   - A top kicker above her, a little toward the camera, catches the tops of her shoulders,
#     arms and hooks, her hair, the knot and the blindfold's tails: the camera's side of her
#     silhouette, which the rims (behind her) only find at the far edges.
#   - Two tall strip lights, one each side of her and a little behind her as the camera sees
#     her, that only reflect (no diffuse: they light nothing flat): her suit is glossy black, so
#     it shows its shape only by what it reflects. They draw long highlights down her flanks,
#     legs and arms, which is what lets the spin crops (213-227) and the final's legs read.
#     (A diffuse bounce card was tried first: on the black suit it showed nothing.)
#   - Her suit's seams a little brighter in the palm and final shots (on top of SEAM_LIFT).
LIFT_RIM = {"tie": 0.5, "palm": 0.5, "final": 0.6}   # added to RIM_SHOTS (x --lift)
RIM_FRAMING = {"tie": ("head", 0.9, 0.42, 0.12, 0.0)}   # shot: (her point, back, side, up, aim lift);
                                                         # others: ("chest", RIM_BACK, RIM_SIDE, RIM_UP, 0.18)
TOP_SHOTS = {"tie": 10.0, "palm": 24.0, "final": 50.0}  # W (x --lift)
TOP_AT = {"tie": ("head", 0.75, 0.30, "knot"), "palm": ("head", 0.95, 0.35, "chest"), "final": ("head", 0.95, 0.35, "chest")}
                                                         # shot: (above, metres up, metres toward the camera, aimed at)
TOP_SPEC = 0.5
TOP_COLOUR = (0.78, 0.82, 1.0)
STRIP_SHOTS = {"palm": 90.0, "final": 60.0}             # W each (x --lift)
STRIP_ANGLE, STRIP_DIST = 105.0, 1.3                    # degrees round from the camera's side of her; metres
STRIP_SIZE = (0.3, 1.9)                                 # m: narrow and tall, from her shins to above her head
STRIP_COLOURS = {"L": (0.76, 0.64, 1.0), "R": (0.80, 0.86, 1.0)}
SEAM_SHOTS = {"palm": 1.3, "final": 1.4}                # x on top of SEAM_LIFT (x --lift)


def her_light_receivers(rig):
    """Her meshes (body, gear, blindfold, tails) and the scene's tie cloth: what her lights may light."""
    recv = bpy.data.collections.get("SIGHT_her_rim_receivers")
    if recv is None:
        recv = bpy.data.collections.new("SIGHT_her_rim_receivers")
        obs = [o for o in rig.children_recursive if o.type in ("MESH", "CURVES", "CURVE")]
        obs += [o for o in bpy.data.objects if o.name.startswith("SIGHT_tie_") and o not in obs]
        for o in obs:
            recv.objects.link(o)
    return recv


def build_her_rim(coll, specs, ranges, pil, rig, gain: float = 1.0, lift: float = 1.0) -> List[object]:
    sc_ranges = {n: (a, b) for n, a, b in ranges}
    up = Vector((0.0, 0.0, 1.0))
    # light linking: the kickers light her (body, gear, blindfold, tails) and nothing else, so
    # no pool on the floor and no highlight of them in the glass
    recv = her_light_receivers(rig)

    def cam_frame(name, f, f0, f1, at):
        loc_c = Vector(specs[name](f, (f - f0) / max(1, f1 - f0))[0])
        c = pil[f][at]
        fwd = c - loc_c
        fwd.z = 0.0
        fwd.normalize()
        return loc_c, c, fwd, fwd.cross(up).normalized()     # side: screen right

    def follow(ob, name, f0, f1, place):
        for f in range(f0, f1 + 1):
            loc, aim = place(f)
            ob.location = loc
            ob.rotation_euler = (aim - loc).to_track_quat("-Z", "Y").to_euler("XYZ", ob.rotation_euler)
            ob.keyframe_insert("location", frame=f)
            ob.keyframe_insert("rotation_euler", frame=f)

    def key_energy(ob, per_shot):
        energy = [(1, 0.0)]
        for name, (f0, f1) in sc_ranges.items():
            w = per_shot.get(name, 0.0)
            energy += [(f0, w), (f1, w)]
        key_value(ob.data, "energy", sorted(energy), attr="energy")
        for fc in fcurves_of(ob.data.animation_data.action):
            for kp in fc.keyframe_points:
                kp.interpolation = "CONSTANT"

    out = []
    rim_k = {n: (RIM_SHOTS.get(n, 0.0) + LIFT_RIM.get(n, 0.0) * lift) * gain for n in sc_ranges}
    for sd, sgn in (("L", -1.0), ("R", 1.0)):
        ob = area_light(f"SIGHT_her_rim.{sd}", coll, (0.0, 0.0, 0.0), (0.0, 0.0, -1.0), 0.0, 0.45, RIM_COLOURS[sd], cutoff=3.2, shadow=False, spec=RIM_SPEC)
        ob.light_linking.receiver_collection = recv
        try:
            ob.data.spread = math.radians(75.0)
        except AttributeError:
            pass
        for name, (f0, f1) in sc_ranges.items():
            if rim_k[name] <= 0.0:
                continue
            at, back, side_m, up_m, aim_up = RIM_FRAMING.get(name, ("chest", RIM_BACK, RIM_SIDE, RIM_UP, 0.18))

            def place(f, name=name, f0=f0, f1=f1, at=at, back=back, side_m=side_m, up_m=up_m, aim_up=aim_up):
                _, c, fwd, side = cam_frame(name, f, f0, f1, at)
                return c + fwd * back + side * (sgn * side_m) + up * up_m, c + up * aim_up
            follow(ob, name, f0, f1, place)
        key_energy(ob, {n: RIM_W * k for n, k in rim_k.items()})
        out.append(ob)
    if lift <= 0.0:
        return out

    top = area_light("SIGHT_her_top", coll, (0.0, 0.0, 0.0), (0.0, 0.0, -1.0), 0.0, 0.5, TOP_COLOUR, cutoff=3.2, shadow=False, spec=TOP_SPEC)
    top.light_linking.receiver_collection = recv
    for name, (f0, f1) in sc_ranges.items():
        if TOP_SHOTS.get(name, 0.0) <= 0.0:
            continue
        at, up_m, toward, aim_at = TOP_AT[name]

        def place(f, name=name, f0=f0, f1=f1, at=at, up_m=up_m, toward=toward, aim_at=aim_at):
            _, c, fwd, _ = cam_frame(name, f, f0, f1, at)
            return c - fwd * toward + up * up_m, pil[f][aim_at] + (up * 0.15 if aim_at == "chest" else Vector())
        follow(top, name, f0, f1, place)
    key_energy(top, {n: w * lift for n, w in TOP_SHOTS.items()})
    out.append(top)

    for sd, sgn in (("L", -1.0), ("R", 1.0)):
        strip = area_light(f"SIGHT_her_strip.{sd}", coll, (0.0, 0.0, 0.0), (0.0, 0.0, -1.0), 0.0, STRIP_SIZE[0], STRIP_COLOURS[sd],
                           size_y=STRIP_SIZE[1], cutoff=3.2, shadow=False, spec=1.0)
        strip.data.diffuse_factor = 0.0                  # reflection only
        strip.light_linking.receiver_collection = recv
        for name, (f0, f1) in sc_ranges.items():
            if STRIP_SHOTS.get(name, 0.0) <= 0.0:
                continue

            def place(f, name=name, f0=f0, f1=f1, sgn=sgn):
                _, c, fwd, _ = cam_frame(name, f, f0, f1, "chest")
                a = math.radians(STRIP_ANGLE) * sgn       # round from the camera's side (-fwd), screen left / right
                d = Matrix.Rotation(a, 3, "Z") @ (-fwd)
                at = Vector((c.x, c.y, c.z - 0.25))       # the strip's centre: a little below her chest
                return at + d * STRIP_DIST, at
            follow(strip, name, f0, f1, place)
        key_energy(strip, {n: w * lift for n, w in STRIP_SHOTS.items()})
        out.append(strip)
    return out


def key_seam_shots(ranges, lift: float) -> None:
    """Per shot, scale the seam lift (SEAM_SHOTS) on the multiply nodes lift_suit_seams made."""
    if lift <= 0.0:
        return
    for m in bpy.data.materials:
        nd = m.node_tree.nodes.get("SIGHT_seam_lift") if m.node_tree else None
        if nd is None:
            continue
        sock = nd.inputs[1]
        base = sock.default_value
        for name, f0, f1 in ranges:
            k = 1.0 + (SEAM_SHOTS.get(name, 1.0) - 1.0) * lift
            for f in (f0, f1):
                sock.default_value = base * k
                sock.keyframe_insert("default_value", frame=f)
        for fc in fcurves_of(m.node_tree.animation_data.action):
            for kp in fc.keyframe_points:
                kp.interpolation = "CONSTANT"
        sock.default_value = base


def lift_suit_seams(rig, gain: float) -> None:
    """Scale the emission of her suit's seams (scene copy of the material)."""
    done = set()
    for o in rig.children_recursive:
        for slot in getattr(o, "material_slots", []):
            m = slot.material
            if m is None or m.name in done or "suit" not in m.name.lower() or not m.node_tree:
                continue
            done.add(m.name)
            nt = m.node_tree
            for nd in list(nt.nodes):
                if nd.type != "EMISSION":
                    continue
                st = nd.inputs["Strength"]
                if st.is_linked:
                    src = st.links[0].from_socket
                    mul = nt.nodes.new("ShaderNodeMath")
                    mul.operation = "MULTIPLY"
                    mul.name = "SIGHT_seam_lift"
                    mul.inputs[1].default_value = gain
                    nt.links.new(src, mul.inputs[0])
                    nt.links.new(mul.outputs[0], st)
                else:
                    st.default_value *= gain
    print(f"SEAMS x{gain} on {sorted(done)}")


PILOT_SAMPLE = ("root", "hips", "spine", "chest", "neck", "head", "eye.L", "eye.R",
                "shoulder.L", "shoulder.R", "upper_arm.L", "upper_arm.R", "forearm.L", "forearm.R", "hand.L", "hand.R",
                "thigh.L", "thigh.R", "shin.L", "shin.R", "foot.L", "foot.R", "toe.L", "toe.R")


def build_scene(o: Dict[str, object]) -> Dict[str, object]:
    t0 = time.time()
    clear()
    sc = bpy.context.scene
    cast = bpy.data.collections.new("Cast")
    env = bpy.data.collections.new("Environment")
    lights = bpy.data.collections.new("Lights")
    cams_c = bpy.data.collections.new("Cameras")
    for c in (cast, env, lights, cams_c):
        sc.collection.children.link(c)

    # 1. The pilot, her blindfold and her performance
    rig, pilot_src = load_pilot_seer(bool(o["proxy_pilot"]))
    bf_src = ensure_blindfold(rig)
    rig.location = PILOT_AT
    rig.rotation_euler = (0.0, 0.0, math.pi)
    bpy.context.view_layer.update()
    perf = Performer(rig)
    perf.key(TOTAL)
    set_blindfold(rig, on=True, frame=1)
    for f, g in ((1, 0.0), (F_GLOW0, 0.0), (F_GLOW0 + 6, 0.35), (F_GLOW1, 1.0), (F_FLARE - 2, 1.0), (F_FLARE + 3, 1.35), (F_FLARE + 14, 1.1), (TOTAL, 1.1)):
        set_blindfold(rig, glow=g, frame=f)
    for name in ("expr_eyes_closed", "eyes_closed"):
        try:
            if "expr_eyes_closed" in P.list_exprs(rig):
                P.set_expr(rig, "eyes_closed", 0.0, frame=1)
                P.set_expr(rig, "eyes_closed", 1.0, frame=18)
            break
        except Exception:   # noqa: BLE001
            break
    lift_suit_seams(rig, SEAM_LIFT)
    samples = perf.sample(TOTAL, PILOT_SAMPLE)
    tie_objs = build_tie(rig, perf.b, samples, TOTAL)
    tie_fit_report(rig, perf.b)
    pil: Dict[int, Dict[str, Vector]] = {}
    mw = rig.matrix_world
    bl = rig.data.bones
    knot_local = tie_knot_rest(rig, perf.b) - Vector((0.0, 0.01 * perf.b.s, 0.0))      # the tie camera's aim
    band_rel = bl["head"].matrix_local.inverted() @ Vector((0.0, perf.b.eye_y - 0.012, perf.b.eye_z))
    for f, mats in samples.items():
        head_m = mats["head"]
        rel = bl["head"].matrix_local.inverted() @ knot_local
        pil[f] = {
            "head": mw @ (head_m @ Vector((0.0, bl["head"].length * 0.4, 0.0))),
            "eyes": mw @ (0.5 * (mats["eye.L"].to_translation() + mats["eye.R"].to_translation())),
            "chest": mw @ mats["chest"].to_translation(),
            "hips": mw @ mats["hips"].to_translation(),
            "hand.R": mw @ (mats["hand.R"] @ Vector((0.0, bl["hand.R"].length * 0.6, 0.0))),
            "hand.L": mw @ (mats["hand.L"] @ Vector((0.0, bl["hand.L"].length * 0.6, 0.0))),
            "knot": mw @ (head_m @ rel),
            "band": mw @ (head_m @ band_rel),
        }
    # glow light at her eyes (EEVEE does not light from emission)
    gl = point_light("SIGHT_eye_glow", lights, (0, 0, 0), 0.0, (0.6, 0.25, 1.0), radius=0.02, cutoff=3.0)
    gl.parent = rig
    gl.parent_type = "BONE"
    gl.parent_bone = "head"
    eyes_local = 0.5 * (bl["eye.L"].head_local + bl["eye.R"].head_local) + Vector((0.0, -0.06, 0.0))
    gl.matrix_parent_inverse = (bl["head"].matrix_local @ Matrix.Translation((0.0, bl["head"].length, 0.0))).inverted()
    gl.location = eyes_local
    key_value(gl.data, "energy", [(1, 0.0), (F_GLOW0 + 2, 0.0), (F_GLOW1, 0.35), (F_FLARE - 2, 0.35), (F_FLARE + 3, 0.6), (TOTAL, 0.45)], attr="energy")

    # 2. The mech: mirrored, late, weighty
    if o["mech"] is None:
        mech = SeerV1(cast)
        mech_rig, mech_src = mech.rig, "void_seer_model_v1.py (API)"
        mech.bake(rig, TOTAL)
        mech_glow_keys(TOTAL)
        mech.glow_keys()
    else:
        mech_rig, mech_src = load_seer_mech(cast, o["mech"])
        mech = Mech(mech_rig)
        pilot_rest = rest_rots(rig)
        mech.bake(pilot_rest, samples, {f: pil[f]["hips"] for f in pil}, TOTAL)
        mech_glow_keys(TOTAL)
    mec = mech.sample(range(1, TOTAL + 1), ("chest", "head", "hand.L", "hand.R", "hips"))
    print(f"MECH source {mech_src}")
    tails_rig = build_tail_swing(rig, perf.b, samples, TOTAL)

    # 3. Environment
    deck = build_deck(env)
    station = build_station(env)
    well = build_space(env, TOTAL)
    ranges = shot_ranges()
    R = {n: (a, b) for n, a, b in ranges}
    # the mech is not in the establishing shot
    mech_objs = [mech_rig] + list(mech_rig.children_recursive)
    for ob in mech_objs:
        for f, h in ((1, True), (R["tie"][0], False)):
            ob.hide_render = h
            ob.keyframe_insert("hide_render", frame=f)

    # the station is only in the establishing shot
    for ob in station:
        for f, h in ((1, False), (R["tie"][0], True)):
            ob.hide_render = h
            ob.keyframe_insert("hide_render", frame=f)

    # 4. Light. Interior: cool and dim. Exterior sun only in the establishing shot.
    area_light("SIGHT_ceiling_fill", lights, (0.0, -0.8, CEIL - 0.05), (0.0, -0.8, 0.0), 55.0, 4.0, (0.72, 0.82, 1.0), size_y=3.0, shadow=False, spec=0.0)
    key = area_light("SIGHT_window_key", lights, (0.6, GLASS_Y - 0.35, 0.35), PILOT_AT + Vector((0.0, 0.0, 1.35)), 34.0, 2.2, (0.66, 0.74, 1.0), size_y=0.4, spec=0.0)
    area_light("SIGHT_well_bounce", lights, (1.6, GLASS_Y - 0.4, 1.0), PILOT_AT + Vector((0.0, 0.0, 1.3)), 7.0, 1.2, (0.6, 0.4, 1.0), cutoff=8.0, shadow=False, spec=0.0)
    area_light("SIGHT_back_rim", lights, (-0.9, BACK_Y + 0.4, 2.6), PILOT_AT + Vector((0.0, 0.0, 1.5)), 22.0, 1.4, (0.7, 0.82, 1.0), shadow=False, spec=0.0)
    area_light("SIGHT_door_spill", lights, (0.0, BACK_Y + 0.3, 1.2), (0.0, 0.0, 0.6), 10.0, 1.2, (0.6, 0.75, 1.0), shadow=False, spec=0.0)
    key_value(key.data, "energy", [(1, 34.0), (R["final"][0] - 1, 34.0), (R["final"][0], 60.0), (TOTAL, 60.0)], attr="energy")
    # the palm shot sees her three-quarter, side-on to the window key: a soft key from the
    # camera's side for that shot only
    pk = area_light("SIGHT_palm_key", lights, PILOT_AT + Vector((1.9, 1.2, 1.9)), PILOT_AT + Vector((0.0, 0.0, 1.3)), 0.0, 1.6, (0.7, 0.78, 1.0), shadow=True, spec=0.0)
    key_value(pk.data, "energy", [(1, 0.0), (R["palm"][0] - 1, 0.0), (R["palm"][0], 30.0), (R["palm"][1], 30.0), (R["palm"][1] + 1, 0.0)], attr="energy")
    for fc in fcurves_of(pk.data.animation_data.action):
        for kp in fc.keyframe_points:
            kp.interpolation = "CONSTANT"
    sun_d = bpy.data.lights.new("SIGHT_sun", "SUN")
    sun_d.color = (0.86, 0.92, 1.0)
    sun_d.angle = math.radians(0.6)
    sun = bpy.data.objects.new("SIGHT_sun", sun_d)
    lights.objects.link(sun)
    sun.rotation_euler = Vector((0.35, 0.45, -0.8)).normalized().to_track_quat("-Z", "Y").to_euler()
    key_value(sun_d, "energy", [(1, 5.0), (R["station"][1], 5.0), (R["tie"][0], 0.0)], attr="energy")
    wsun_d = bpy.data.lights.new("SIGHT_well_light", "SUN")
    wsun_d.color = (0.62, 0.38, 1.0)
    wsun = bpy.data.objects.new("SIGHT_well_light", wsun_d)
    lights.objects.link(wsun)
    wsun.rotation_euler = (-WELL_DIR).to_track_quat("-Z", "Y").to_euler()
    key_value(wsun_d, "energy", [(1, 2.2), (R["station"][1], 2.2), (R["tie"][0], 0.0)], attr="energy")
    # the mech's own light, out of reach of the station (cutoffs), up as its eye opens
    mc = MECH_ANCHOR + Vector((0.0, 0.0, 4.5))
    rim = area_light("SIGHT_mech_rim", lights, mc + Vector((16.0, 24.0, 14.0)), mc, 0.0, 14.0, (0.78, 0.86, 1.0), cutoff=60.0, shadow=False)
    rim2 = area_light("SIGHT_mech_rim2", lights, mc + Vector((-22.0, 16.0, 8.0)), mc, 0.0, 12.0, (0.72, 0.8, 1.0), cutoff=55.0, shadow=False)
    fill = area_light("SIGHT_mech_fill", lights, mc + Vector((-6.0, -24.0, -8.0)), mc, 0.0, 16.0, (0.6, 0.7, 0.85), cutoff=34.0, shadow=False)
    core = point_light("SIGHT_mech_core", lights, mc + Vector((0.0, -3.0, 0.0)), 0.0, (0.62, 0.3, 1.0), radius=1.0, cutoff=20.0)
    for ob, full in ((rim, 26000.0), (rim2, 12000.0), (fill, 4500.0), (core, 1500.0)):
        key_value(ob.data, "energy", [(1, 0.0), (F_EYE0 + 2, 0.0), (F_EYE0 + 30, full), (F_FLARE, full), (F_FLARE + 4, full * 1.25), (TOTAL, full * 1.1)], attr="energy")

    # 5. Cameras and render
    specs = camera_specs(pil, mec, ranges)
    cams = build_cameras(specs, ranges, cams_c)
    build_her_rim(lights, specs, ranges, pil, rig, gain=float(o["rim"]), lift=float(o["lift"]))
    key_seam_shots(ranges, float(o["lift"]))
    setup_render(o["res"], o["samples"])
    for ob in bpy.data.objects:
        if ob.name.startswith("PILOT_") and ob.type == "MESH":
            for m in ob.modifiers:
                if m.type == "SUBSURF":
                    m.render_levels = min(m.render_levels, 1)
    print(f"BUILD {time.time() - t0:.1f}s pilot={pilot_src} blindfold={bf_src} mech={mech_src}")
    return {"pilot": rig, "perf": perf, "pil": pil, "mec": mec, "mech": mech, "ranges": ranges, "cams": cams,
            "pilot_src": pilot_src, "mech_src": mech_src, "bf_src": bf_src, "deck": deck, "tails_rig": tails_rig}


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


def sheet_frames(ranges) -> List[int]:
    picks = {"station": 0.7, "tie": 0.6, "glow": 0.85, "reveal": 0.7, "palm": 0.85, "claw": 0.5, "final": 0.8}
    return [f0 + int((f1 - f0) * picks.get(n, 0.6)) for n, f0, f1 in ranges]


# The twist check (pass 6, after James's "her legs are the wrong way around"): per frame, the
# horizontal heading of the chest against the pelvis, of each knee against its foot and the
# pelvis, and of each foot against the pelvis. Degrees; anything past these is a twist.
TWIST_LIMITS = {"chest_hips": 50.0, "knee_foot": 30.0, "knee_hips": 50.0, "foot_hips": 50.0}
TWIST_BONES = ("hips", "chest", "thigh.L", "thigh.R", "shin.L", "shin.R", "foot.L", "foot.R", "toe.L", "toe.R")


def twist_sample(rigs: Sequence[object], total: int) -> List[Dict[int, Dict[str, Matrix]]]:
    """Armature-space pose matrices of TWIST_BONES for every frame, geometry hidden meanwhile."""
    sc = bpy.context.scene
    hidden = [o for o in sc.objects if o.type in ("MESH", "CURVES", "CURVE") and not o.hide_viewport]
    for o in hidden:
        o.hide_viewport = True
    out: List[Dict[int, Dict[str, Matrix]]] = [{} for _ in rigs]
    for f in range(1, total + 1):
        sc.frame_set(f)
        for i, rig in enumerate(rigs):
            out[i][f] = {n: rig.pose.bones[n].matrix.copy() for n in TWIST_BONES if n in rig.pose.bones}
    for o in hidden:
        o.hide_viewport = False
    return out


def twist_frames(rig, samples: Dict[int, Dict[str, Matrix]], leg_end: str = "shin") -> Dict[int, Dict[str, float]]:
    """Per frame, signed heading differences (degrees, + to her left seen from above).

    A bone's facing is her rest front (-Y in the armature) carried by that bone's rotation
    from rest, so every bone faces the same way in the rest pose; the toes give the foot's.
    A knee faces the way it bends (the knee off the line from the hip to the end of the lower
    leg: the ankle, or the ball for the mech's digitigrade legs, leg_end="foot") once it bends
    20 degrees or more, measured from the way it bends at rest if that is 15 degrees or more,
    and the way the thigh's front faces when the leg is near straight."""
    bones = rig.data.bones
    rest = {n: bones[n].matrix_local.to_3x3().normalized() for n in TWIST_BONES if n in bones}
    mw3 = rig.matrix_world.to_3x3().normalized()
    front = Vector((0.0, -1.0, 0.0))

    def heading(v: Vector) -> Optional[float]:
        w = mw3 @ v
        return math.degrees(math.atan2(w.y, w.x)) if math.hypot(w.x, w.y) > 1e-3 else None

    def faced(m: Matrix, n: str) -> Vector:
        return m.to_3x3().normalized() @ rest[n].transposed() @ front

    def diff(a: Optional[float], b: Optional[float]) -> float:
        return 0.0 if a is None or b is None else (a - b + 180.0) % 360.0 - 180.0

    def knee_off(hip: Vector, knee: Vector, end: Vector) -> Tuple[float, Vector]:
        he = end - hip
        bend = math.degrees((knee - hip).angle(end - knee, 0.0))
        return bend, knee - (hip + he * ((knee - hip).dot(he) / max(1e-8, he.length_squared)))

    rest_knee = {}
    for s in "LR":
        bend, off = knee_off(bones[f"thigh.{s}"].head_local, bones[f"shin.{s}"].head_local, bones[f"{leg_end}.{s}"].tail_local)
        rest_knee[s] = diff(heading(off), heading(front)) if bend >= 15.0 else 0.0     # her rest legs are near straight: 0
    toe = "toe" if all(f"toe.{s}" in rest for s in "LR") else "foot"
    out: Dict[int, Dict[str, float]] = {}
    for f, m in samples.items():
        hips = heading(faced(m["hips"], "hips"))
        row = {"chest_hips": diff(heading(faced(m["chest"], "chest")), hips)}
        for s in "LR":
            th, sh = m[f"thigh.{s}"], m[f"shin.{s}"]
            end = m[f"{leg_end}.{s}"] @ Vector((0.0, bones[f"{leg_end}.{s}"].length, 0.0))
            bend, off = knee_off(th.to_translation(), sh.to_translation(), end)
            if bend >= 20.0:
                kh = heading(off)
                kh = None if kh is None else kh - rest_knee[s]
            else:
                kh = heading(faced(th, f"thigh.{s}"))
            fh = heading(faced(m[f"{toe}.{s}"], f"{toe}.{s}"))
            row[f"knee_foot.{s}"] = diff(kh, fh)
            row[f"knee_hips.{s}"] = diff(kh, hips)
            row[f"foot_hips.{s}"] = diff(fh, hips)
            row[f"bend.{s}"] = bend
        out[f] = row
    return out


def twist_report(name: str, frames: Dict[int, Dict[str, float]], out: Path) -> Dict[str, object]:
    """Worst value of each measure, and every frame past TWIST_LIMITS; a CSV of all frames."""
    keys = ["chest_hips"] + [f"{k}.{s}" for k in ("knee_foot", "knee_hips", "foot_hips") for s in "LR"]
    worst, over = {}, {}
    for k in keys:
        lim = TWIST_LIMITS[k.split(".")[0]]
        f_w = max(frames, key=lambda f: abs(frames[f][k]))
        worst[k] = {"deg": round(frames[f_w][k], 1), "frame": f_w}
        bad = [f for f in sorted(frames) if abs(frames[f][k]) > lim]
        if bad:
            over[k] = bad
    lines = ["frame," + ",".join(keys + ["bend.L", "bend.R"])]
    for f in sorted(frames):
        lines.append(f"{f}," + ",".join(f"{frames[f][k]:.1f}" for k in keys + ["bend.L", "bend.R"]))
    out.mkdir(parents=True, exist_ok=True)
    (out / f"twist_{name}.csv").write_text("\n".join(lines) + "\n")
    rep = {"limits_deg": TWIST_LIMITS, "worst": worst, "over": over, "ok": not over}
    print(f"TWIST {name} {'OK' if not over else 'OVER ' + str({k: (v[0], v[-1], len(v)) for k, v in over.items()})}")
    return rep


def check(info, out: Path) -> Dict[str, object]:
    """Reach, clipping and reveal checks: hands against the head and torso, the lifted foot
    against the standing leg, arm reach, and the mech dark before her glow."""
    import json

    pil, perf = info["pil"], info["perf"]
    rig = info["pilot"]
    b = perf.b
    rep: Dict[str, object] = {"pilot": info["pilot_src"], "mech": info["mech_src"], "blindfold": info["bf_src"]}
    head_r = 0.105 * b.s
    worst = {"hand_head": (9.0, 0), "hand_torso": (9.0, 0), "hand_hand": (9.0, 0)}
    for f, d in pil.items():
        hc = d["head"]
        for s in ("L", "R"):
            dh = (d[f"hand.{s}"] - hc).length - head_r
            if dh < worst["hand_head"][0]:
                worst["hand_head"] = (dh, f)
            c = d["chest"]
            dt = math.hypot(d[f"hand.{s}"].x - c.x, d[f"hand.{s}"].y - c.y) - 0.16 * b.s
            if d[f"hand.{s}"].z < c.z + 0.2 and dt < worst["hand_torso"][0]:
                worst["hand_torso"] = (dt, f)
        dd = (d["hand.L"] - d["hand.R"]).length
        if dd < worst["hand_hand"][0]:
            worst["hand_hand"] = (dd, f)
    rep["closest_m"] = {k: {"distance": round(v[0], 3), "frame": v[1]} for k, v in worst.items()}
    rep["eye_dark_before"] = F_EYE0
    rep["cuts"] = {n: [a, b_] for n, a, b_ in info["ranges"]}
    # the twist check, her and the mech (it mirrors her a few frames late), all frames
    mech_rig = info["mech"].rig
    rigs = [rig] + ([mech_rig] if all(n in mech_rig.pose.bones for n in TWIST_BONES) else [])
    sampled = twist_sample(rigs, TOTAL)
    rep["twist"] = {nm: twist_report(nm, twist_frames(r, s, end), out) for nm, r, s, end in zip(("pilot", "mech"), rigs, sampled, ("shin", "foot"))}
    out.mkdir(parents=True, exist_ok=True)
    (out / "check.json").write_text(json.dumps(rep, indent=2))
    print("CHECK", json.dumps(rep))
    return rep


AUDIO_RATE = 48000


def sound_bed(path: Path) -> Path:
    """The Sight section of the opening score (take 3 edit), the Well's hum under the
    exterior, a soft engage as the mech's eye opens, a low swell on the flare. Game SFX only."""
    import aud
    import numpy as np

    total = TOTAL / FPS
    n = int(round(total * AUDIO_RATE))
    bed = np.zeros((n, 2), dtype=np.float32)
    if SCORE.exists():
        music = aud.Sound(str(SCORE)).resample(AUDIO_RATE, True).rechannel(aud.CHANNELS_STEREO).limit(SCORE_IN, SCORE_OUT).data().astype(np.float32)
        m = min(n, len(music))
        bed[:m] += music[:m]

    def sfx(name: str):
        return aud.Sound(str(SFX_DIR / f"{name}.mp3")).resample(AUDIO_RATE, True).rechannel(aud.CHANNELS_STEREO)

    def place(sound, at: float, gain: float):
        data = sound.data().astype(np.float32) * gain
        s = max(0, int(round(at * AUDIO_RATE)))
        e = min(n, s + len(data))
        if e > s:
            bed[s:e] += data[: e - s]

    sec = lambda f: (f - 1) / FPS
    R = {nm: (a, b) for nm, a, b in shot_ranges()}
    place(sfx("vortex_ambience_1").lowpass(1800.0, 0.7).fadein(0.0, 0.8).fadeout(1.8, 0.9), 0.0, 0.28)
    place(sfx("engage_2").lowpass(3000.0, 0.7).pitch(0.6), sec(F_GLOW0), 0.06)
    place(sfx("engage_1").lowpass(3500.0, 0.7).pitch(0.5), sec(F_EYE0), 0.10)
    place(sfx("well_flash_1").lowpass(2500.0, 0.7).pitch(0.55), sec(F_FLARE), 0.10)
    fade = int(0.4 * AUDIO_RATE)
    bed[-fade:] *= np.linspace(1.0, 0.0, fade, dtype=np.float32)[:, None]
    peak = float(np.abs(bed).max()) or 1.0
    bed *= 10 ** (-2.0 / 20.0) / peak
    path.parent.mkdir(parents=True, exist_ok=True)
    aud.Sound.buffer(bed, AUDIO_RATE).write(str(path), rate=AUDIO_RATE, channels=aud.CHANNELS_STEREO, format=aud.FORMAT_S16,
                                            container=aud.CONTAINER_WAV, codec=aud.CODEC_PCM)
    print("AUDIO", path)
    return path


def encode(frames_dir: Path, audio: Path, target: Path, share: bool) -> None:
    sc = bpy.data.scenes.new(f"encode_{target.stem}")
    sc.render.fps = FPS
    sc.frame_start, sc.frame_end = 1, TOTAL
    w, h = (1280, 720) if share else (1920, 1080)
    sc.render.resolution_x, sc.render.resolution_y = w, h
    sc.render.resolution_percentage = 100
    sc.view_settings.view_transform = "Standard"
    se = sc.sequence_editor_create()
    files = sorted(frames_dir.glob("[0-9][0-9][0-9][0-9].png"))
    if len(files) < TOTAL:
        raise SystemExit(f"{frames_dir} has {len(files)} frames, expected {TOTAL}")
    img = se.strips.new_image("picture", str(files[0]), 1, 1, fit_method="ORIGINAL")
    for f in files[1:TOTAL]:
        img.elements.append(f.name)
    src_w = bpy.data.images.load(str(files[0]), check_existing=True).size[0] or 1280   # 1280 (EEVEE) or 1920 (Cycles final)
    img.transform.filter = "BILINEAR"
    img.transform.scale_x = img.transform.scale_y = w / src_w
    se.strips.new_sound("bed", str(audio), 2, 1)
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
    ff.custom_constant_rate_factor = 28 if share else 16
    ff.ffmpeg_preset = "GOOD" if share else "BEST"
    ff.gopsize = FPS
    ff.audio_codec = "AAC"
    ff.audio_bitrate = 128 if share else 256
    ff.audio_channels = "STEREO"
    ff.audio_mixrate = AUDIO_RATE
    r.use_sequencer = True
    r.use_compositing = False
    target.parent.mkdir(parents=True, exist_ok=True)
    r.filepath = str(target)
    t = time.time()
    bpy.ops.render.render(animation=True, scene=sc.name)
    for cand in sorted(target.parent.glob(target.stem + "*")):
        if cand != target and cand.suffix == ".mp4":
            cand.rename(target)
    print(f"ENCODED {target} {time.time() - t:.0f}s")


def make_sheet(out: Path) -> None:
    from PIL import Image, ImageDraw, ImageFont

    def font(size):
        p = "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"
        return ImageFont.truetype(p, size) if Path(p).exists() else ImageFont.load_default()

    frames = out / "frames"
    ranges = [(s[0], 1 + int(round(s[1] * BAR / 2.0)), int(round(s[2] * BAR / 2.0))) for s in SHOTS]
    w, h = 480, 270
    cols = 4
    rows = (len(ranges) + cols - 1) // cols
    sheet = Image.new("RGB", (cols * w + (cols + 1) * 8, rows * (h + 30) + 8 + 44), (12, 12, 16))
    draw = ImageDraw.Draw(sheet)
    first = frames / "0001.png"
    kind = "Cycles final" if first.exists() and Image.open(first).size[0] >= 1920 else "layout animatic"
    draw.text((10, 10), f"The Sight: the Void Seer's intro ({kind}, 7 shots, 13.7 s, 8 bars at 140 BPM)", fill=(220, 200, 255), font=font(22))
    picks = {"station": 0.7, "tie": 0.6, "glow": 0.85, "reveal": 0.7, "palm": 0.85, "claw": 0.5, "final": 0.8}
    for i, (name, f0, f1) in enumerate(ranges):
        f = f0 + int((f1 - f0) * picks.get(name, 0.6))
        src = frames / f"{f:04d}.png"
        x, y = 8 + (i % cols) * (w + 8), 44 + (i // cols) * (h + 30)
        if src.exists():
            sheet.paste(Image.open(src).convert("RGB").resize((w, h), Image.LANCZOS), (x, y))
        draw.text((x + 4, y + h + 4), f"{i + 1}. {name}  {(f1 - f0 + 1) / FPS:.2f}s  f{f0}-{f1}", fill=(200, 170, 255), font=font(16))
    sheet.save(out / "sight_contact.png")
    print("SHEET", out / "sight_contact.png")
    # Cut sheet: the frames either side of every cut, two cuts to a row.
    w, h = 480, 270
    cuts = list(zip(ranges, ranges[1:]))
    rows = (len(cuts) + 1) // 2
    cs = Image.new("RGB", (4 * w, rows * h), (0, 0, 0))
    draw = ImageDraw.Draw(cs)
    for i, ((na, _, a1), (nb_, b0, _)) in enumerate(cuts):
        for j, f in enumerate((a1, b0)):
            x, y = ((i % 2) * 2 + j) * w, (i // 2) * h
            src = frames / f"{f:04d}.png"
            if src.exists():
                cs.paste(Image.open(src).convert("RGB").resize((w, h), Image.LANCZOS), (x, y))
            draw.text((x + 6, y + 4), f"cut {i + 1}->{i + 2} ({na} -> {nb_}) f{f}", fill=(255, 255, 0), font=font(15))
    cs.save(out / "sight_cuts.jpg", quality=90)
    print("SHEET", out / "sight_cuts.jpg")


def preview(info, out: Path, frames: Sequence[int]) -> None:
    """Quick look at the performance: a fixed witness camera on her whole body (three-quarter, off
    her right front), one on the mech from its matching side, and the cut itself, at half size and
    few samples. Frames go to OUT/preview/{her,mech,cut}/NNNN.png."""
    sc = bpy.context.scene
    sc.render.resolution_percentage = 50
    sc.eevee.taa_render_samples = 6
    coll = bpy.data.collections["Cameras"]

    def witness(name, loc, aim, lens):
        cam = bpy.data.objects.new(name, bpy.data.cameras.new(name))
        coll.objects.link(cam)
        cam.data.lens = lens
        cam.location = loc
        cam.rotation_euler = (Vector(aim) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()
        return cam

    her = witness("WIT_her", PILOT_AT + Vector((1.85, 1.75, 0.95)), PILOT_AT + Vector((0.0, 0.0, 0.8)), 15.0)
    fill = area_light("WIT_fill", bpy.data.collections["Lights"], PILOT_AT + Vector((1.6, 1.2, 2.2)), PILOT_AT + Vector((0.0, 0.0, 1.0)), 60.0, 2.0, (0.85, 0.88, 1.0), shadow=False, spec=0.0)
    mc = MECH_ANCHOR + Vector((0.0, 0.0, 1.5))
    mech = witness("WIT_mech", mc + Vector((-1.75, -1.55, 0.15)) * MECH_SCALE, mc, 22.0)
    markers = [(m.name, m.frame, m.camera) for m in sc.timeline_markers]
    for m in list(sc.timeline_markers):
        sc.timeline_markers.remove(m)
    times = []
    for f in frames:
        for cam, sub in ((her, "her"), (mech, "mech")):
            sc.camera = cam
            times.append(render_frame(out / "preview" / sub / f"{f:04d}.png", f))
    for name, fr, cam in markers:
        sc.timeline_markers.new(name, frame=fr).camera = cam
    bpy.data.objects.remove(fill)
    for f in frames:
        times.append(render_frame(out / "preview" / "cut" / f"{f:04d}.png", f))
    print(f"PREVIEW {frames[0]}-{frames[-1]} ({len(frames)} frames) mean {sum(times) / len(times):.2f}s/render")


def main() -> None:
    o = parse_args(sys.argv)
    out = Path(o["out"])
    if o["sheets"]:
        make_sheet(out)
        return
    if o["encode"]:
        audio = sound_bed(out / "audio" / "sight_bed.wav")
        encode(out / "frames", audio, out / "sight_review_1080p.mp4", share=False)
        encode(out / "frames", audio, out / "sight_share_720p.mp4", share=True)
        return
    info = build_scene(o)
    if o["cycles_final"]:
        setup_cycles(o["samples"], o["res"])
    if o["check"]:
        check(info, out)
    if o["layout"]:
        times = []
        for (name, f0, f1), f in zip(info["ranges"], sheet_frames(info["ranges"])):
            i = [s[0] for s in SHOTS].index(name) + 1
            times.append(render_frame(out / "layout" / f"{i}_{name}_f{f:04d}.png", f))
        print(f"LAYOUT mean {sum(times) / len(times):.1f}s/frame")
    if o["stills"]:
        for f in o["stills"]:
            render_frame(out / "stills" / f"f{f:04d}.png", f)
    if o["frames"]:
        lo, hi = o["frames"]
        times = []
        for f in range(lo, hi + 1):
            times.append(render_frame(out / "frames" / f"{f:04d}.png", f))
            if f % 12 == 0 or o["cycles_final"]:
                print(f"FRAME {f} {times[-1]:.2f}s", flush=True)
        line = f"FRAMES {lo}-{hi} mean {sum(times) / len(times):.2f}s/frame total {sum(times):.0f}s"
        print(line, flush=True)
        if o["cycles_final"]:
            (out / f"times_{lo:04d}_{hi:04d}.txt").write_text(line + "\n" + "".join(f"{lo + i} {t:.1f}\n" for i, t in enumerate(times)))
    if o.get("preview"):
        preview(info, out, o["preview"])
    for k, spec in enumerate(o.get("views", [])):
        fr, loc, aim, lens = spec.split(":")
        data = bpy.data.cameras.new(f"VIEW{k}")
        data.lens = float(lens)
        cam = bpy.data.objects.new(f"VIEW{k}", data)
        bpy.context.scene.collection.objects.link(cam)
        L = Vector(tuple(float(x) for x in loc.split(",")))
        A = Vector(tuple(float(x) for x in aim.split(",")))
        cam.location = L
        cam.rotation_euler = (A - L).to_track_quat("-Z", "Y").to_euler()
        sc = bpy.context.scene
        markers = list(sc.timeline_markers)
        for m in markers:
            sc.timeline_markers.remove(m)
        sc.camera = cam
        render_frame(out / "views" / f"view{k}_f{int(fr):04d}.png", int(fr))
    if o["save_blend"]:
        bpy.ops.wm.save_as_mainfile(filepath=str(out / "opening_sight.blend"), compress=True)


if __name__ == "__main__":
    if bpy is None:
        make_sheet(Path(parse_args(sys.argv)["out"]))
    else:
        main()
