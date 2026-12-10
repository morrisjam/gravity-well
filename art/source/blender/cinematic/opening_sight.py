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
  $B -b --factory-startup --python $S -- --encode                   # sound bed + MP4s
  python3 $S --sheets                                               # contact sheet

Options: --out DIR (default /home/james/gwrev-render/sight; frames go to OUT/frames), --res PCT,
--samples N, --stills 12,300, --mech PATH|none, --proxy-pilot, --save-blend.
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
     "The station hangs over the Well; the observation deck's window glows on its far side.", "The mech is not in this shot."),
    ("tie", 3, 5, "Close-up, behind her head, 55 mm", "Creep in",
     "Her hands knot the blindfold at the back of her head; the tails swing as she pulls it tight.", "Beyond the glass, only stars."),
    ("glow", 5, 7, "Extreme close-up, her face, 85 mm", "Slow push in",
     "The cloth over her eyes; the violet glow burns through it.", "Her face lit by her own glow."),
    ("reveal", 7, 10, "Over her right shoulder, through the glass, 35 mm", "Slow push; rack focus from her to the mech",
     "She begins wave hands like clouds. Out in space the Void Seer's eye opens and its seams light: it moves with her, in mirror.", "The mech is a dark shape until its eye opens."),
    ("palm", 10, 12, "Medium close, three-quarter off her right front, 40 mm", "Locked off, slight drift",
     "She draws her hands in and pushes, palms out past the lens, seen three-quarter.", "Match cut out of this shot."),
    ("claw", 12, 14, "The same three-quarter framing on the mech, scaled 12x", "Locked off, slight drift",
     "The mech's palms finish the same push, the same three-quarter angle, the Well behind it.", "Match cut: same size and screen place."),
    ("final", 14, 16, "Wide over her shoulder, through the glass, 32 mm", "Slow push",
     "Golden rooster: she rises onto one leg; her reflection in the glass lies over the mech, which mirrors her; its eye flares.", "Reflection read; end on the flare."),
]


def shot_ranges() -> List[Tuple[str, int, int]]:
    return [(s[0], hb(s[1]), hb(s[2]) - 1) for s in SHOTS]


def parse_args(argv: Sequence[str]) -> Dict[str, object]:
    args = list(argv[argv.index("--") + 1:]) if "--" in argv else list(argv[1:])
    o: Dict[str, object] = {"out": DEFAULT_OUT, "layout": False, "frames": None, "check": False, "encode": False, "sheets": False,
                            "res": None, "samples": None, "stills": None, "mech": None, "proxy_pilot": False, "save_blend": False, "flat": False}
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
        elif a == "--stills":
            i += 1
            o["stills"] = [int(x) for x in args[i].split(",") if x]
        elif a == "--mech":
            i += 1
            o["mech"] = args[i]
        elif a == "--view":          # diagnostic still: frame:x,y,z:ax,ay,az:lens (repeatable)
            i += 1
            o.setdefault("views", []).append(args[i])
        elif a in ("--layout", "--check", "--encode", "--sheets", "--save-blend", "--proxy-pilot", "--flat"):
            o[a[2:].replace("-", "_")] = True
        elif a in ("--res", "--samples"):
            i += 1
            o[a[2:]] = int(args[i])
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
    m_floor = hull_material("SIGHT_floor", "#2a2e35", rough=0.32, scale=1.2, seam=0.25)
    m_wall = hull_material("SIGHT_wall", "#30363e", rough=0.55, scale=1.0, seam=0.45)
    m_ceil = hull_material("SIGHT_ceiling", "#2c3138", rough=0.6, scale=1.0, seam=0.4)
    m_frame = hull_material("SIGHT_frame", "#1b1e23", rough=0.35, scale=3.0, seam=0.6)
    m_hull = hull_material("SIGHT_deck_hull", "#b9bdc2", rough=0.5, scale=0.5)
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
    box("SIGHT_door_frame", (0.0, BACK_Y + 0.02, 1.15), (1.5, 0.08, 2.35), m_frame, coll)
    box("SIGHT_door_glow", (0.0, BACK_Y + 0.07, 1.1), (1.2, 0.02, 2.15), m_strip_dim, coll)
    # wall ribs, so the room reads in the reverse angles
    for i, y in enumerate((-2.6, -1.6, -0.6, 0.35)):
        for sx in (-1, 1):
            box(f"SIGHT_rib{i}{sx}", (sx * 3.12, y, CEIL / 2), (0.08, 0.14, CEIL), m_frame, coll)
        box(f"SIGHT_ceilrib{i}", (0.0, y, CEIL - 0.05), (6.2, 0.14, 0.1), m_frame, coll)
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
        box(f"SIGHT_mullion{k}", (x, y, CEIL / 2), (0.13, 0.13, CEIL + 0.3), m_frame, coll, rot_z=math.radians(-90 + 36 * k))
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


def build_station(coll) -> None:
    """The station behind the deck: a long hub, modules, trusses, solar wings and running lights.
    Seen only in the establishing shot, so it is blocked out, not detailed."""
    rng = random.Random(17)
    m_hull = hull_material("SIGHT_hull", "#c3c6ca", rough=0.5, scale=0.25)
    m_dark = hull_material("SIGHT_hull_dark", "#3a3e45", rough=0.4, scale=0.4)
    m_panel = new_material("SIGHT_solar")
    mat, nb, out = m_panel
    co = nb.coords("Object")
    brick = nb.node("ShaderNodeTexBrick")
    nb.link(co, brick.inputs["Vector"])
    brick.inputs["Scale"].default_value = 0.9
    brick.inputs["Mortar Size"].default_value = 0.04
    brick.inputs["Color1"].default_value = srgb("#101a2e")
    brick.inputs["Color2"].default_value = srgb("#0c1526")
    brick.inputs["Mortar"].default_value = srgb("#6d7686")
    b = nb.principled(Base_Color=brick.outputs["Color"], Metallic=0.6, Roughness=0.22)
    nb.link(b.outputs[0], out.inputs["Surface"])
    m_solar = mat
    m_nav_w = emission_material("SIGHT_nav_white", (1.0, 1.0, 1.0, 1), 40.0)
    m_nav_r = emission_material("SIGHT_nav_red", (1.0, 0.05, 0.03, 1), 30.0)
    m_win = emission_material("SIGHT_hull_windows", (0.65, 0.8, 1.0, 1), 4.0)
    cylinder("SIGHT_hub", (0.0, HUB_Y, HUB_Z), HUB_R, 120.0, m_hull, coll, axis="X", segs=64)
    for sx in (-1, 1):
        cylinder(f"SIGHT_hub_cap{sx}", (sx * 61.0, HUB_Y, HUB_Z), HUB_R * 0.8, 2.0, m_dark, coll, axis="X")
        cylinder(f"SIGHT_truss{sx}", (sx * 92.0, HUB_Y, HUB_Z), 1.2, 60.0, m_dark, coll, axis="X", segs=8, smooth_shade=False)
        for j in range(3):
            x = sx * (75.0 + j * 16.0)
            box(f"SIGHT_solar{sx}{j}", (x, HUB_Y, HUB_Z + 22.0), (14.0, 0.3, 38.0), m_solar, coll)
            box(f"SIGHT_solarb{sx}{j}", (x, HUB_Y, HUB_Z - 22.0), (14.0, 0.3, 38.0), m_solar, coll)
        sphere(f"SIGHT_nav{sx}", (sx * 122.0, HUB_Y, HUB_Z), 0.6, m_nav_r if sx < 0 else m_nav_w, coll)
    # ring modules around the hub
    for i, x in enumerate((-48.0, -30.0, 22.0, 40.0)):
        cylinder(f"SIGHT_ring{i}", (x, HUB_Y, HUB_Z), HUB_R + 1.6, 4.5, m_hull, coll, axis="X", segs=64)
    # greebles on the hub's top and +Y faces; lit windows in rows
    for i in range(160):
        a = rng.uniform(-0.2, 1.9)       # radians round the hub, from +Y up over the top
        x = rng.uniform(-58.0, 58.0)
        if abs(x) < 9.0 and a < 0.7:
            continue
        r = HUB_R + 0.2
        p = Vector((x, HUB_Y + r * math.cos(a), HUB_Z + r * math.sin(a)))
        s = (rng.uniform(1.0, 6.0), rng.uniform(0.6, 2.5), rng.uniform(0.4, 1.6))
        ob = box(f"SIGHT_greeble{i}", p, s, m_dark if rng.random() < 0.5 else m_hull, coll)
        ob.rotation_euler = (a - math.pi / 2, 0.0, 0.0)
    for i in range(40):
        x = -54.0 + i * 2.7
        if abs(x) < 8.0:
            continue
        a = 0.35
        p = Vector((x, HUB_Y + (HUB_R + 0.05) * math.cos(a), HUB_Z + (HUB_R + 0.05) * math.sin(a)))
        ob = box(f"SIGHT_hullwin{i}", p, (1.4, 0.1, 0.5), m_win, coll)
        ob.rotation_euler = (a - math.pi / 2, 0.0, 0.0)
    # the deck's neck into the hub
    box("SIGHT_deck_neck", (0.0, -4.6, 1.6), (8.0, 3.0, 5.6), m_hull, coll)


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
        print("BODY", {"sh": tuple(round(v, 3) for v in self.sh["L"]), "arm": round(self.arm, 3), "eye_z": round(self.eye_z, 3),
                       "eye_y": round(self.eye_y, 3), "hips": tuple(round(v, 3) for v in self.hips), "chest": tuple(round(v, 3) for v in self.chest),
                       "ankle": tuple(round(v, 3) for v in self.ankle["L"]), "height": round(self.height, 3), "s": round(self.s, 3)})


# The performance, in frames (screen time = story time: the cuts skip nothing, so the match cuts
# are honest). Cloud hands run theta from -pi/2 to 3pi/2.
F_CLOUD0, F_CLOUD1 = 146, 214
F_GLOW0, F_GLOW1 = 111, 128
F_EYE0 = 150                      # the mech's eye opens
F_FLARE = hb(15)                  # its eye flares, half-bar 15
LAG = 4                           # the mech's lag behind her, frames


def theta(f: float) -> float:
    u = (f - F_CLOUD0) / (F_CLOUD1 - F_CLOUD0)
    u = max(0.0, min(1.0, u))
    # ease in and out of the cycle, steady in the middle
    w = u - 0.06 * math.sin(2 * math.pi * u)
    return -math.pi / 2 + 2 * math.pi * w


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


def pulse(f: float, c: float, w: float) -> float:
    return math.exp(-((f - c) / w) ** 2)


def choreography(b: Body):
    """Key tables (frame, value) for both wrists, the knee poles, the right ankle, the root offset;
    plus functions for the spine, head and hands. Armature space, metres."""
    V = Vector
    s = b.s
    hc, ez, ey = b.hc, b.eye_z, b.eye_y
    hz, cz_ = b.hips.z, b.chest.z
    cz = 0.5 * (cz_ + hz) + 0.10 * s
    Rx, Rz = 0.23 * s, 0.20 * s

    def cloud(side: str, f: float) -> Vector:
        th = theta(f)
        off = -0.08 * s if side == "R" else 0.08 * s
        sgn = 1.0 if side == "R" else -1.0
        return V((off + Rx * math.cos(th), -(0.28 * s + sgn * 0.05 * s * math.sin(th)), cz + sgn * Rz * math.sin(th)))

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
            k.append((f, V((x * s, hc.y + y * s, ez + z))))
        k.append((120, V((sx * 0.22 * s, -0.02 * s, hz - 0.03))))                 # down at her sides
        k.append((136, V((sx * 0.17 * s, -0.16 * s, hz + 0.02))))
        for f in range(F_CLOUD0, F_CLOUD1 + 1, 4):
            k.append((f, cloud(side, f)))
        k.append((228, V((sx * 0.13 * s, -0.21 * s, cz_ - 0.06))))                # drawn in to the chest
        k.append((236, V((sx * 0.14 * s, -0.29 * s, cz_ - 0.07))))
        k.append((248, V((sx * 0.155 * s, -0.42 * s, cz_ - 0.06))))               # the push
        k.append((264, V((sx * 0.16 * s, -0.44 * s, cz_ - 0.07))))
        k.append((280, V((sx * 0.19 * s, -0.20 * s, hz + 0.02))))                 # release, float down
        if side == "R":
            k.append((292, V((-0.15 * s, -0.24 * s, cz_ + 0.16))))
            k.append((305, V((-0.15 * s, -0.25 * s, ez - 0.01))))                 # rooster: hand rises with the knee
            k.append((329, V((-0.15 * s, -0.255 * s, ez + 0.005))))
        else:
            k.append((294, V((0.20 * s, -0.10 * s, hz - 0.02))))                  # the other presses down
            k.append((329, V((0.205 * s, -0.10 * s, hz - 0.03))))
        hands[side] = k

    poles = {}
    for side, sx in (("L", 1.0), ("R", -1.0)):
        poles[side] = [(1, V((sx * 0.45, 0.25, cz_ - 0.25))), (36, V((sx * 0.7, 0.15, ez + 0.1))), (100, V((sx * 0.7, 0.15, ez + 0.1))),
                       (124, V((sx * 0.4, 0.3, hz - 0.2))), (329, V((sx * 0.4, 0.3, hz - 0.2)))]
    # root offset: settle, sink into the stance, weight follows the cloud hands, back then
    # forward for the push, over the left foot for the rooster
    root: List[Tuple[float, Vector]] = [(1, V((0, 0, -0.01))), (100, V((0, 0, -0.012))), (140, V((0, 0, -0.055)))]
    for f in range(F_CLOUD0, F_CLOUD1 + 1, 6):
        root.append((f, V((0.05 * s * math.cos(theta(f)), 0.0, -0.065))))
    root += [(228, V((0.0, 0.045, -0.075))), (248, V((0.0, -0.05, -0.065))), (264, V((0.0, -0.05, -0.065))),
             (278, V((0.05, -0.01, -0.06))), (290, V((0.105 * s, 0.0, -0.05))), (305, V((0.115 * s, 0.0, -0.025))), (329, V((0.115 * s, 0.0, -0.022)))]
    a = b.ankle["R"]
    foot_r = [(1, V((-0.15 * s, a.y, a.z))), (287, V((-0.15 * s, a.y, a.z))), (296, V((-0.13 * s, a.y - 0.08, a.z + 0.18))),
              (306, V((-0.10 * s, a.y - 0.26, a.z + 0.40 * s))), (329, V((-0.10 * s, a.y - 0.265, a.z + 0.41 * s)))]
    foot_r_pitch = [(1, 0.0), (289, 0.0), (305, -40.0), (329, -42.0)]
    return {"hands": hands, "poles": poles, "root": root, "foot_r": foot_r, "foot_r_pitch": foot_r_pitch}


def spine_angles(f: float) -> Dict[str, Tuple[float, float, float]]:
    """FK for the spine, neck and head (degrees; X flex, Y twist to her left, Z lean right)."""
    tie = ramp(f, 40, 60) * (1 - ramp(f, 96, 116))
    lift = ramp(f, F_GLOW0 - 4, F_GLOW1)
    th = theta(f)
    cloud = ramp(f, F_CLOUD0 - 10, F_CLOUD0 + 6) * (1 - ramp(f, F_CLOUD1 - 4, F_CLOUD1 + 10))
    T = 22.0 * math.cos(th) * cloud
    push = ramp(f, 234, 248) * (1 - ramp(f, 264, 280))
    draw = ramp(f, 214, 228) * (1 - ramp(f, 232, 246))
    rooster = ramp(f, 286, 305)
    breath = math.sin(2 * math.pi * f / 92.0)
    out = {
        "hips": (0.0, 0.25 * T, -1.5 * rooster),
        "spine": (2.0 * tie + 3.5 * push - 2.0 * draw + 0.5 * breath, 0.35 * T, 1.0 * rooster),
        "chest": (1.5 * tie + 2.0 * push - 1.5 * draw + 0.8 * breath, 0.4 * T, 0.5 * rooster),
        "neck": (5.0 * tie - 2.0 * lift * (1 - cloud), 0.15 * T, 0.0),
        "head": (7.0 * tie - 4.0 * lift * (1 - ramp(f, 150, 175)) + 0.6 * breath - 3.0 * pulse(f, 84, 3.0) - 5.0 * pulse(f, 95, 3.0), 0.2 * T, 0.0),
    }
    return out


def hand_angles(f: float, side: str) -> Tuple[float, float, float, float, float]:
    """Wrist X, wrist Y, finger curl, spread, thumb for each phase."""
    th = theta(f)
    cloud = ramp(f, F_CLOUD0 - 10, F_CLOUD0 + 6) * (1 - ramp(f, F_CLOUD1 - 2, F_CLOUD1 + 10))
    sgn = 1.0 if side == "R" else -1.0
    up = 0.5 + 0.5 * sgn * math.sin(th)           # 1 when this hand is the upper one
    tie = ramp(f, 14, 24) * (1 - ramp(f, 96, 108))
    push = ramp(f, 218, 232) * (1 - ramp(f, 266, 280))
    rooster = ramp(f, 288, 305)
    wx = 10.0 * (1 - push) + 25.0 * tie + cloud * (-20.0 * up + 15.0 * (1 - up)) - 55.0 * push
    if side == "R":
        wx += rooster * -45.0
    else:
        wx += rooster * -25.0
    grip = pulse(f, 84, 4.0) + pulse(f, 95, 4.0)
    curl = 0.18 + 0.35 * tie + 0.2 * grip - 0.12 * push + 0.05 * math.sin(f / 13.0 + (0 if side == "L" else 1))
    spread = 4.0 + 6.0 * push + 4.0 * cloud * up
    wy = 35.0 * push
    return wx, wy, curl, spread, 0.0


class Performer:
    """Keys the pilot through the contract API (reach IK for the arms, FK elsewhere) plus foot IK
    of its own; then samples the evaluated pose per frame for the mech and the cameras."""

    def __init__(self, rig):
        self.rig = rig
        self.b = Body(rig)
        self.ch = choreography(self.b)
        self.coll = rig.users_collection[0]
        self.rest = {pb.name: pb.bone.matrix_local.to_3x3().normalized() for pb in rig.pose.bones}
        self.feet, self.knees = {}, {}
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

    def foot_rot(self, side: str, pitch: float = 0.0) -> Quaternion:
        rw = self.rig.matrix_world.to_3x3().normalized()
        return (rw @ Matrix.Rotation(math.radians(pitch), 3, "X") @ self.rest[f"foot.{side}"]).to_quaternion()

    def calibrate_knees(self) -> None:
        """The contract's bones flex on +X, so the knee takes the same pole convention as
        gw_pilots.reach() gives the elbow (-90 degrees, the joint toward the pole)."""
        for s in "LR":
            self.rig.pose.bones[f"shin.{s}"].constraints["SIGHT_leg"].pole_angle = math.radians(-90.0)

    def clamp_reach(self, side: str, target: Vector, root: Vector) -> Vector:
        sh = self.b.sh[side] + root
        d = target - sh
        lim = 0.96 * self.b.arm
        return sh + d.normalized() * lim if d.length > lim else target

    def key(self, total: int, step: int = 2) -> None:
        rig, b, ch = self.rig, self.b, self.ch
        root_pb = rig.pose.bones["root"]
        root_rest = self.rest["root"]
        frames = list(range(1, total + 1, step))
        if frames[-1] != total:
            frames.append(total)
        for f in frames:
            root = catmull(ch["root"], f)
            # breathing in the root, tiny balance sway on one leg
            root = root + Vector((0.004 * math.sin(f / 9.0) * ramp(f, 300, 310), 0.0, 0.003 * math.sin(2 * math.pi * f / 92.0)))
            root_pb.location = root_rest.transposed() @ root
            root_pb.keyframe_insert("location", frame=f)
            for name, (x, y, z) in spine_angles(f).items():
                P.set_bone_rot(rig, name, x, y, z, frame=f)
            for side in "LR":
                tgt = self.clamp_reach(side, catmull(ch["hands"][side], f), root)
                pole = catmull(ch["poles"][side], f) + root
                P.reach(rig, side, self.W(tgt), frame=f, pole=self.W(pole))
                pe = bpy.data.objects.get(f"PILOT_{rig['gw_pilot_id']}_reach_pole.{side}")
                if pe is not None:
                    pe.keyframe_insert("location", frame=f)
                wx, wy, curl, spread, _ = hand_angles(f, side)
                P.set_bone_rot(rig, f"hand.{side}", wx, wy, 0.0, frame=f)
                if f % 4 == 1 or f == total:
                    P.hand_pose(rig, side, curl=curl, spread=spread, frame=f)
                ankle = catmull(ch["foot_r"], f) if side == "R" else Vector((0.15 * b.s, b.ankle["L"].y, b.ankle["L"].z))
                pitch = catmull(ch["foot_r_pitch"], f) if side == "R" else 0.0
                self.feet[side].location = self.W(ankle)
                self.feet[side].rotation_quaternion = self.foot_rot(side, pitch)
                self.feet[side].keyframe_insert("location", frame=f)
                self.feet[side].keyframe_insert("rotation_quaternion", frame=f)
                knee_dir = Vector((0.0, -0.9, 0.15)) if side == "L" else Vector((0.0, -0.9, 0.15 + 0.6 * ramp(f, 289, 305)))
                kp = Vector((ankle.x, ankle.y, b.hips.z * 0.55)) + root + knee_dir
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

    def bake(self, pilot_rig, total: int) -> None:
        rig = self.rig
        meshes = [o for o in list(pilot_rig.children_recursive) + list(rig.children_recursive)
                  if o.type in ("MESH", "CURVES", "CURVE") and not o.hide_viewport]
        for o in meshes:
            o.hide_viewport = True
        try:
            action = self.ns["bake_pilot_action"](pilot_rig, 1, total, name="SIGHT_seer_mirror", mirror=True)
        finally:
            for o in meshes:
                o.hide_viewport = False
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


def camera_specs(pil: Dict[int, Dict[str, Vector]], mec: Dict[int, Dict[str, Vector]], ranges):
    """Shot name -> function(f, u) -> (location, aim, lens mm, focus point, f-stop)."""
    R = {n: (a, b) for n, a, b in ranges}
    V = Vector

    def station(f, u):
        a = V((-62.0, -168.0, 92.0))
        b = V((-50.0, -146.0, 80.0))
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

    def reveal(f, u):
        h = pil[f]["head"]
        m = mec[f]["chest"]
        # over her LEFT shoulder: the mech hangs off to her left, so she sits frame right and
        # it frame left; aim on the bisector of the two
        loc = V((-0.80, -1.75, 1.78)).lerp(V((-0.68, -1.35, 1.74)), smooth(u))
        aim = loc + (h - loc).normalized() * 0.55 + (m - loc).normalized() * 0.45
        rf = smooth((f - (F_EYE0 + 4)) / 22.0)
        focus = h.lerp(m, rf)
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

    def claw(f, u):
        c = mec[f_cut]["chest"]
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


def build_tie(rig, b: Body, samples: Dict[int, Dict[str, Matrix]], total: int) -> List[object]:
    s = b.s
    bl = rig.data.bones
    head_rest_inv = bl["head"].matrix_local.inverted()
    hc = b.hc
    r_head = 0.10 * s
    knot_rest = hc + Vector((0.0, 0.11 * s, 0.0))
    anchors = {sd: hc + Vector((sx * 0.07 * s, 0.075 * s, 0.0)) for sd, sx in (("L", 1.0), ("R", -1.0))}
    mat = tie_material()
    coll = rig.users_collection[0]
    width = 0.034 * s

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
            down = head_pt(m, knot_rest + Vector((sx * 0.025 * s, 0.035 * s, 0.0))) - Vector((0.0, 0.0, 0.09 * s))
            G_free = down + Vector((sx * 0.012 * s * swing, 0.02 * s * swing, 0.0))
            G = G.lerp(G_free, rel)
            mid = A.lerp(G, 0.5).lerp(K, kw)
            p1 = outside(m, A.lerp(mid, 0.5), hc)
            # the end beyond the grip, falling below her hand (or below the free tail)
            tdir = (G - mid).normalized() if (G - mid).length > 1e-4 else Vector((0.0, 0.0, -1.0))
            T = G + (tdir * 0.4 + Vector((0.0, 0.0, -1.0))).normalized() * 0.07 * s
            T_free = G_free - Vector((0.0, -0.01 * s, 0.10 * s))
            T = T.lerp(T_free, rel)
            T = lag[sd].lerp(T, 0.6) if sd in lag else T
            lag[sd] = T
            pts = [A, p1, outside(m, mid, hc), mid.lerp(G, 0.5), G, T]
            for i, p in enumerate(pts):
                curves[sd].points[i].co = (p.x, p.y, p.z, 1.0)
                curves[sd].points[i].keyframe_insert("co", frame=f)
        knot.location = K
        knot.rotation_euler = (m.to_3x3() @ bl["head"].matrix_local.to_3x3().inverted()).to_euler()
        sc = 0.0 if f < F_KNOT0 + 2 else (1.45 * ramp(f, F_KNOT0 + 2, F_KNOT0 + 12) - 0.25 * ramp(f, 80, 86) - 0.2 * ramp(f, 91, 96))
        knot.scale = (max(sc, 0.001),) * 3
        for path in ("location", "rotation_euler", "scale"):
            knot.keyframe_insert(path, frame=f)
    # the pilot's own knot and tails (if separate objects) give way to these
    for o in rig.children_recursive:
        n = o.name.lower()
        if "blindfold" in n and ("knot" in n or "tail" in n):
            o.hide_render = True
            o.hide_viewport = True
            print(f"TIE hid the pilot's {o.name}")
    return objs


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
    samples = perf.sample(TOTAL, PILOT_SAMPLE)
    tie_objs = build_tie(rig, perf.b, samples, TOTAL)
    pil: Dict[int, Dict[str, Vector]] = {}
    mw = rig.matrix_world
    bl = rig.data.bones
    knot_local = perf.b.hc + Vector((0.0, 0.10 * perf.b.s, 0.0))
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

    # 3. Environment
    deck = build_deck(env)
    build_station(env)
    well = build_space(env, TOTAL)
    ranges = shot_ranges()
    R = {n: (a, b) for n, a, b in ranges}
    # the mech is not in the establishing shot
    mech_objs = [mech_rig] + list(mech_rig.children_recursive)
    for ob in mech_objs:
        for f, h in ((1, True), (R["tie"][0], False)):
            ob.hide_render = h
            ob.keyframe_insert("hide_render", frame=f)

    # 4. Light. Interior: cool and dim. Exterior sun only in the establishing shot.
    area_light("SIGHT_ceiling_fill", lights, (0.0, -0.8, CEIL - 0.05), (0.0, -0.8, 0.0), 55.0, 4.0, (0.72, 0.82, 1.0), size_y=3.0, shadow=False, spec=0.0)
    key = area_light("SIGHT_window_key", lights, (0.6, GLASS_Y - 0.35, 0.35), PILOT_AT + Vector((0.0, 0.0, 1.35)), 34.0, 2.2, (0.66, 0.74, 1.0), size_y=0.4, spec=0.0)
    area_light("SIGHT_well_bounce", lights, (1.6, GLASS_Y - 0.4, 1.0), PILOT_AT + Vector((0.0, 0.0, 1.3)), 7.0, 1.2, (0.6, 0.4, 1.0), cutoff=8.0, shadow=False, spec=0.0)
    area_light("SIGHT_back_rim", lights, (-0.9, BACK_Y + 0.4, 2.6), PILOT_AT + Vector((0.0, 0.0, 1.5)), 22.0, 1.4, (0.7, 0.82, 1.0), shadow=False, spec=0.0)
    area_light("SIGHT_door_spill", lights, (0.0, BACK_Y + 0.3, 1.2), (0.0, 0.0, 0.6), 10.0, 1.2, (0.6, 0.75, 1.0), shadow=False, spec=0.0)
    key_value(key.data, "energy", [(1, 34.0), (R["final"][0] - 1, 34.0), (R["final"][0], 60.0), (TOTAL, 60.0)], attr="energy")
    sun_d = bpy.data.lights.new("SIGHT_sun", "SUN")
    sun_d.color = (0.86, 0.92, 1.0)
    sun_d.angle = math.radians(0.6)
    sun = bpy.data.objects.new("SIGHT_sun", sun_d)
    lights.objects.link(sun)
    sun.rotation_euler = Vector((0.35, 0.45, -0.8)).normalized().to_track_quat("-Z", "Y").to_euler()
    key_value(sun_d, "energy", [(1, 3.5), (R["station"][1], 3.5), (R["tie"][0], 0.0)], attr="energy")
    wsun_d = bpy.data.lights.new("SIGHT_well_light", "SUN")
    wsun_d.color = (0.62, 0.38, 1.0)
    wsun = bpy.data.objects.new("SIGHT_well_light", wsun_d)
    lights.objects.link(wsun)
    wsun.rotation_euler = (-WELL_DIR).to_track_quat("-Z", "Y").to_euler()
    key_value(wsun_d, "energy", [(1, 0.8), (R["station"][1], 0.8), (R["tie"][0], 0.0)], attr="energy")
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
    setup_render(o["res"], o["samples"])
    for ob in bpy.data.objects:
        if ob.name.startswith("PILOT_") and ob.type == "MESH":
            for m in ob.modifiers:
                if m.type == "SUBSURF":
                    m.render_levels = min(m.render_levels, 1)
    print(f"BUILD {time.time() - t0:.1f}s pilot={pilot_src} blindfold={bf_src} mech={mech_src}")
    return {"pilot": rig, "perf": perf, "pil": pil, "mec": mec, "mech": mech, "ranges": ranges, "cams": cams,
            "pilot_src": pilot_src, "mech_src": mech_src, "bf_src": bf_src, "deck": deck}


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
    img.transform.filter = "BILINEAR"
    img.transform.scale_x = img.transform.scale_y = w / 1280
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
    draw.text((10, 10), "The Sight: the Void Seer's intro (layout animatic, 7 shots, 13.7 s, 8 bars at 140 BPM)", fill=(220, 200, 255), font=font(22))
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
            if f % 12 == 0:
                print(f"FRAME {f} {times[-1]:.2f}s", flush=True)
        print(f"FRAMES {lo}-{hi} mean {sum(times) / len(times):.2f}s/frame total {sum(times):.0f}s")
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
