"""Opening cinematic, beat 3: the Seer, "The Bell" (phase 1: layout animatic).

James's direction (2026-12-09): a woman floats on her back in a large circular pool under the
crossing of a vast gothic cathedral. The bell tolls, the water pulses, and the camera cranes up
to reveal the colossal floating bell above. The Well glows through the oculus over it.

Seven cuts, 329 frames (13.71 s, 8 bars at 140 BPM) at 24 fps, cut to the score's "Seer"
section (48.000-61.714 s of opening_score_smooth_edit.mp3). The toll lands on bar 4 (frame 124.4),
the bell's eye opens on bar 8 (frame 289) with a second toll.

Deterministic: every run rebuilds the scene from scratch (seeded randomness, no caches).

  * The bell is opening_bell_model.py (built by script, cinematic-only, from Oracle A).
  * The pilot is load_pilot("bell") from pilots/gw_pilots.py: pilots/pilot_bell.blend when it
    exists, else the proxy mannequin. float_supine() lays her on the water; the "float" hair
    groom fans out on it.
  * The water is a polar grid displaced each frame by a handler (numpy): the toll launches a
    ring front from the centre, a standing ring pattern fills in behind it and the front
    reflects off the rim. Her body rides the centre's swell.
  * The cathedral is procedural blockout: clustered piers, pointed crossing arches, an
    octagonal lantern with lancet windows, a ribbed vault with an oculus, arcaded arms.

Run with Blender 5.2 from the repository root:

  BL=~/opt/blender-5.2.0-linux-x64/blender
  S=art/source/blender/cinematic/opening_bell.py
  $BL -b --factory-startup --python $S -- --stills [--res 50]       # EEVEE stills, every shot
  $BL -b --factory-startup --python $S -- --frames 1-329            # the animatic frames
  $BL -b --factory-startup --python $S -- --cycles-stills           # Cycles look frames
  $BL -b --factory-startup --python $S -- --check                   # clipping report
  $BL -b --factory-startup --python $S -- --encode                  # score + bell, MP4s
  python3 $S --sheets                                               # contact sheet

Options: --out DIR (deliverables), --frames-dir DIR (bulky frames), --res PCT, --samples N,
--stills-frames 40,200, --save-blend.
"""

from __future__ import annotations

import math
import random
import sys
import time
from pathlib import Path
from typing import Dict, List, Optional, Sequence, Tuple

try:
    import bpy
    from bpy.app.handlers import persistent
    from mathutils import Matrix, Vector
except ImportError:  # --sheets runs under plain Python
    bpy = None

    def persistent(fn):
        return fn

SCRIPT = Path(__file__).resolve()
CINE_DIR = SCRIPT.parent
PILOTS_DIR = CINE_DIR / "pilots"
REPO = SCRIPT.parents[4]
SFX_DIR = REPO / "apps" / "game-web" / "public" / "assets" / "audio" / "sfx"
SCORE = Path("/home/james/gwrev-render/music_opening/opening_score_smooth_edit.mp3")   # 48.000-61.714 s; identical to take 2/3 from ~52 s, bars 1-2 carry a smoother fade of the previous section
SCORE_IN, SCORE_OUT = 48.000, 61.714
DEFAULT_OUT = Path("/tmp/gwrev/opening/bell")
DEFAULT_FRAMES = Path("/home/james/gwrev-render/bell")

FPS = 24
BAR = 60.0 / 140.0 * 4.0 * FPS          # 41.14 frames


def bar_frame(n: int) -> float:
    return 1.0 + (n - 1) * BAR


SHOTS: Tuple[Tuple[str, int, int], ...] = (
    ("1A_mirror", 1, 46),
    ("1B_profile", 47, 83),
    ("1C_hand", 84, 123),
    ("2A_toll", 124, 170),
    ("2B_eyes", 171, 206),
    ("3A_ascent", 207, 288),
    ("3B_eye", 289, 329),
)
END = SHOTS[-1][2]

TOLL1 = bar_frame(4)        # 124.43
TOLL2 = bar_frame(8)        # 289.0
HER_EYES = 177              # her eyes open (f177-182)
BELL_EYE = 293              # the bell's lids start to part
BELL_EYE_OPEN = 304

STILLS = (20, 66, 104, 128, 150, 186, 215, 245, 275, 292, 318)
CYCLES_STILLS = ((40, "floating"), (146, "pulse"), (316, "bell_reveal"))

# Set dimensions (metres)
WATER_Z = -0.06
POOL_R = 4.62
BELL_SCALE = 1.45
BELL_MOUTH_Z = 16.0
BELL_Z = BELL_MOUTH_Z + 3.5 * BELL_SCALE
BELL_TILT = 13.0             # degrees: the eye looks down toward the pool
PIER = 12.0                 # crossing piers at (+-PIER, +-PIER)
SPRING_Z = 20.3
LANTERN_R = 12.5
LANTERN_Z0, LANTERN_Z1 = 36.0, 56.0
OCULUS_Z, OCULUS_R = 63.0, 3.4
FLOAT_LIFT = 0.075          # lifts her so the face, chest and toes break the surface
ROSE_Z, ROSE_R = 46.5, 5.2      # the broken rose window in the lantern's north face


def smooth(x: float) -> float:
    x = min(1.0, max(0.0, x))
    return x * x * (3.0 - 2.0 * x)


def smoother(x: float) -> float:
    x = min(1.0, max(0.0, x))
    return x * x * x * (x * (x * 6.0 - 15.0) + 10.0)


def lerp(a, b, t):
    return a + (b - a) * t


def srgb(hex_color: str, scale: float = 1.0) -> Tuple[float, float, float, float]:
    value = hex_color.lstrip("#")
    out = []
    for i in (0, 2, 4):
        c = int(value[i:i + 2], 16) / 255.0
        out.append((c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4) * scale)
    return (out[0], out[1], out[2], 1.0)


def shot_of(frame: int) -> str:
    for name, lo, hi in SHOTS:
        if lo <= frame <= hi:
            return name
    return SHOTS[-1][0]


def parse_args(argv: Sequence[str]) -> Dict[str, object]:
    args = list(argv[argv.index("--") + 1:]) if "--" in argv else list(argv[1:])
    opts: Dict[str, object] = {
        "stills": False, "frames": None, "out": DEFAULT_OUT, "frames_dir": None, "cycles_stills": False,
        "check": False, "save_blend": False, "encode": False, "sheets": False, "res": 100,
        "samples": None, "stills_frames": None, "turnaround": False,
    }
    i = 0
    while i < len(args):
        a = args[i]
        if a == "--stills":
            opts["stills"] = True
        elif a == "--frames":
            i += 1
            lo, _, hi = args[i].partition("-")
            opts["frames"] = (int(lo), int(hi or lo))
        elif a == "--out":
            i += 1
            opts["out"] = Path(args[i]).expanduser()
        elif a == "--frames-dir":
            i += 1
            opts["frames_dir"] = Path(args[i]).expanduser()
        elif a in ("--cycles-stills", "--check", "--save-blend", "--encode", "--sheets", "--turnaround"):
            opts[a[2:].replace("-", "_")] = True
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
    if opts["frames_dir"] is None:
        opts["frames_dir"] = DEFAULT_FRAMES if Path("/home/james").exists() else Path(opts["out"])
    return opts


# --------------------------------------------------------------------------------------
# Node helper
# --------------------------------------------------------------------------------------


class NB:
    def __init__(self, tree):
        self.tree, self.nodes, self.links = tree, tree.nodes, tree.links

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

    def comb(self, x, y, z):
        n = self.node("ShaderNodeCombineXYZ")
        for i, value in enumerate((x, y, z)):
            self.put(n.inputs[i], value)
        return n.outputs[0]

    def mix(self, fac, a, b, blend: str = "MIX"):
        n = self.node("ShaderNodeMix", data_type="RGBA", blend_type=blend)
        sockets = {s.identifier: s for s in n.inputs}
        self.put(sockets["Factor_Float"], fac)
        self.put(sockets["A_Color"], a)
        self.put(sockets["B_Color"], b)
        return {s.identifier: s for s in n.outputs}["Result_Color"]

    def noise(self, vec, scale: float, detail: float = 2.0, rough: float = 0.5, dims: str = "3D", w=None):
        n = self.node("ShaderNodeTexNoise", noise_dimensions=dims)
        self.put(n.inputs["Vector"], vec)
        if w is not None:
            self.put(n.inputs["W"], w)
        n.inputs["Scale"].default_value = scale
        n.inputs["Detail"].default_value = detail
        n.inputs["Roughness"].default_value = rough
        return n.outputs["Fac"]

    def maprange(self, x, a0, a1, b0, b1, clamp: bool = True):
        n = self.node("ShaderNodeMapRange", clamp=clamp)
        self.put(n.inputs["Value"], x)
        self.put(n.inputs["From Min"], a0)
        self.put(n.inputs["From Max"], a1)
        self.put(n.inputs["To Min"], b0)
        self.put(n.inputs["To Max"], b1)
        return n.outputs["Result"]

    def value(self, v: float, name: str):
        n = self.node("ShaderNodeValue", name=name, label=name)
        n.outputs[0].default_value = v
        return n.outputs[0]


def new_material(name: str):
    mat = bpy.data.materials.new(name)
    try:
        mat.use_nodes = True
    except Exception:
        pass
    mat.node_tree.nodes.clear()
    nb = NB(mat.node_tree)
    out = nb.node("ShaderNodeOutputMaterial")
    return mat, nb, out


def key_socket(socket, keys: Sequence[Tuple[float, float]]) -> None:
    for frame, value in keys:
        socket.default_value = value
        socket.keyframe_insert("default_value", frame=frame)


# --------------------------------------------------------------------------------------
# Mesh builder
# --------------------------------------------------------------------------------------


class MB:
    def __init__(self):
        self.verts: List[Tuple[float, float, float]] = []
        self.faces: List[Tuple[int, ...]] = []

    def add(self, verts, faces):
        b = len(self.verts)
        self.verts.extend(tuple(v) for v in verts)
        self.faces.extend(tuple(b + i for i in f) for f in faces)

    def box(self, c, s, rz: float = 0.0):
        hx, hy, hz = s[0] / 2, s[1] / 2, s[2] / 2
        cz, sz = math.cos(rz), math.sin(rz)
        vs = []
        for x, y, z in ((-hx, -hy, -hz), (hx, -hy, -hz), (hx, hy, -hz), (-hx, hy, -hz), (-hx, -hy, hz), (hx, -hy, hz), (hx, hy, hz), (-hx, hy, hz)):
            vs.append((c[0] + x * cz - y * sz, c[1] + x * sz + y * cz, c[2] + z))
        self.add(vs, ((0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)))

    def cyl(self, c, r0, r1, z0, z1, n: int = 12, rot: float = 0.0):
        vs = []
        for z, r in ((z0, r0), (z1, r1)):
            for i in range(n):
                a = rot + 2 * math.pi * i / n
                vs.append((c[0] + r * math.cos(a), c[1] + r * math.sin(a), z))
        f = [(i, (i + 1) % n, n + (i + 1) % n, n + i) for i in range(n)]
        f.append(tuple(reversed(range(n))))
        f.append(tuple(range(n, 2 * n)))
        self.add(vs, f)

    def slab(self, outline, z0, z1, frame: Optional[Matrix] = None):
        """Extrude a 2D outline (u, v) along w from z0 to z1; frame maps (u, v, w) to world."""
        n = len(outline)
        m = frame or Matrix.Identity(4)
        vs = [tuple(m @ Vector((u, v, z0))) for u, v in outline] + [tuple(m @ Vector((u, v, z1))) for u, v in outline]
        f = [(i, (i + 1) % n, n + (i + 1) % n, n + i) for i in range(n)]
        f.append(tuple(reversed(range(n))))
        f.append(tuple(range(n, 2 * n)))
        self.add(vs, f)

    def obj(self, name: str, coll, mat=None, smooth: bool = False):
        me = bpy.data.meshes.new(name)
        me.from_pydata(self.verts, [], self.faces)
        me.validate()
        import bmesh
        bm = bmesh.new()
        bm.from_mesh(me)
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
        bm.to_mesh(me)
        bm.free()
        if smooth:
            me.polygons.foreach_set("use_smooth", [True] * len(me.polygons))
        ob = bpy.data.objects.new(name, me)
        coll.objects.link(ob)
        if mat is not None:
            me.materials.append(mat)
        return ob


def pointed_arch(half: float, spring: float, rise_k: float = 0.75, n: int = 24) -> List[Tuple[float, float]]:
    """Points of a pointed arch (u, z) from the left springing to the right, centres on the
    springing line. rise_k: arc radius as a fraction of the span (0.5 = round, 1 = equilateral)."""
    span = 2 * half
    R = rise_k * span
    cx_l = -half + R           # the left arc's centre lies right of the left springing
    apex = math.sqrt(max(R * R - (cx_l) ** 2, 0.0))
    pts = []
    for i in range(n + 1):
        t = i / n
        u = -half + half * t
        pts.append((u, spring + math.sqrt(max(R * R - (u - cx_l) ** 2, 0.0))))
    for i in range(1, n + 1):
        t = i / n
        u = half * t
        pts.append((u, spring + math.sqrt(max(R * R - (u + cx_l) ** 2, 0.0))))
    del apex
    return pts


# --------------------------------------------------------------------------------------
# Materials
# --------------------------------------------------------------------------------------


def stone_material(name: str, base=(0.10, 0.10, 0.115), blocks: Optional[Tuple[float, float]] = None, rough=0.82, dark=0.5,
                   mortar: float = 0.010, ao: float = 1.2, grime_z: Optional[float] = None):
    """Limestone: per-block colour variation, dark joints, soot and wear, and ambient occlusion
    darkening the carved recesses (so the architecture keeps its depth under soft light)."""
    mat, nb, out = new_material(name)
    tc = nb.node("ShaderNodeTexCoord")
    o = tc.outputs["Object"]
    var = nb.noise(o, 0.35, detail=5.0, rough=0.6)
    fine = nb.noise(o, 6.0, detail=4.0)
    lo = (base[0] * dark, base[1] * dark, base[2] * dark, 1.0)
    col = nb.mix(nb.maprange(var, 0.3, 0.7, 0.0, 1.0), lo, base + (1.0,))
    height = nb.math("MULTIPLY", fine, 0.3)
    if blocks:
        br = nb.node("ShaderNodeTexBrick")
        nb.put(br.inputs["Vector"], o)
        br.inputs["Scale"].default_value = 1.0
        br.inputs["Mortar Size"].default_value = mortar
        br.inputs["Mortar Smooth"].default_value = 0.35
        br.inputs["Bias"].default_value = 0.0
        br.inputs["Brick Width"].default_value = blocks[0]
        br.inputs["Row Height"].default_value = blocks[1]
        br.inputs["Color1"].default_value = (base[0] * 1.08, base[1] * 1.06, base[2] * 1.02, 1.0)
        br.inputs["Color2"].default_value = (base[0] * 0.62, base[1] * 0.60, base[2] * 0.58, 1.0)
        br.inputs["Mortar"].default_value = (base[0] * 0.16, base[1] * 0.14, base[2] * 0.12, 1.0)
        col = nb.mix(0.55, col, br.outputs["Color"], blend="MULTIPLY")
        col = nb.mix(0.55, col, br.outputs["Color"])
        height = nb.math("ADD", height, nb.math("MULTIPLY", br.outputs["Fac"], -0.8))
    # soot and wear
    soot = nb.maprange(nb.noise(o, 1.1, detail=4.0, rough=0.65), 0.55, 0.75, 0.0, 0.45)
    col = nb.mix(soot, col, (base[0] * 0.35, base[1] * 0.3, base[2] * 0.26, 1.0))
    if grime_z is not None:
        _, _, oz = nb.sep(o)
        wet = nb.maprange(oz, grime_z + 0.08, grime_z, 0.0, 0.7)
        col = nb.mix(wet, col, (base[0] * 0.25, base[1] * 0.23, base[2] * 0.2, 1.0))
    if ao > 0.0:
        aon = nb.node("ShaderNodeAmbientOcclusion")
        aon.inputs["Distance"].default_value = ao
        occ = nb.maprange(aon.outputs["AO"], 0.0, 1.0, 0.18, 1.0)
        grey = nb.node("ShaderNodeCombineColor")
        for i in range(3):
            nb.put(grey.inputs[i], occ)
        col = nb.mix(1.0, col, grey.outputs[0], blend="MULTIPLY")
    bsdf = nb.node("ShaderNodeBsdfPrincipled")
    nb.put(bsdf.inputs["Base Color"], col)
    nb.put(bsdf.inputs["Roughness"], nb.maprange(fine, 0.3, 0.7, rough - 0.12, rough))
    bump = nb.node("ShaderNodeBump")
    bump.inputs["Strength"].default_value = 0.35
    bump.inputs["Distance"].default_value = 0.02
    nb.put(bump.inputs["Height"], height)
    nb.link(bump.outputs[0], bsdf.inputs["Normal"])
    nb.link(bsdf.outputs[0], out.inputs["Surface"])
    return mat


def emissive(name: str, colour, strength: float, label: str = "glow"):
    mat, nb, out = new_material(name)
    em = nb.node("ShaderNodeEmission")
    em.inputs["Color"].default_value = tuple(colour[:3]) + (1.0,)
    nb.put(em.inputs["Strength"], nb.value(strength, label))
    nb.link(em.outputs[0], out.inputs["Surface"])
    return mat


def water_material():
    """Black, glassy water: a near-perfect mirror at grazing angles, dark refraction below."""
    mat, nb, out = new_material("pool_water")
    bsdf = nb.node("ShaderNodeBsdfPrincipled")
    bsdf.inputs["Base Color"].default_value = (0.02, 0.02, 0.03, 1.0)
    bsdf.inputs["Roughness"].default_value = 0.025
    bsdf.inputs["IOR"].default_value = 1.33
    bsdf.inputs["Transmission Weight"].default_value = 1.0
    bsdf.inputs["Specular IOR Level"].default_value = 0.65
    tc = nb.node("ShaderNodeTexCoord")
    micro = nb.noise(tc.outputs["Object"], 9.0, detail=2.0)
    bump = nb.node("ShaderNodeBump")
    bump.inputs["Strength"].default_value = 0.015
    bump.inputs["Distance"].default_value = 0.01
    nb.put(bump.inputs["Height"], micro)
    nb.link(bump.outputs[0], bsdf.inputs["Normal"])
    # a faint film of dust and incense ash on the surface: lets the shafts light the ripples
    film = nb.node("ShaderNodeBsdfDiffuse")
    film.inputs["Color"].default_value = (0.5, 0.5, 0.55, 1.0)
    nb.link(bump.outputs[0], film.inputs["Normal"])
    mix = nb.node("ShaderNodeMixShader")
    mix.inputs[0].default_value = 0.012
    nb.link(bsdf.outputs[0], mix.inputs[1])
    nb.link(film.outputs[0], mix.inputs[2])
    nb.link(mix.outputs[0], out.inputs["Surface"])
    for attr, val in (("surface_render_method", "DITHERED"), ("use_raytrace_refraction", True), ("use_screen_refraction", True)):
        try:
            setattr(mat, attr, val)
        except (AttributeError, TypeError):
            pass
    try:
        mat.refraction_depth = 0.3
    except AttributeError:
        pass
    return mat


def murk_material():
    """Dark violet-black water body below the surface: absorbs her submerged half with depth."""
    mat, nb, out = new_material("pool_murk")
    vol = nb.node("ShaderNodeVolumeAbsorption")
    vol.inputs["Color"].default_value = (0.16, 0.19, 0.20, 1.0)
    vol.inputs["Density"].default_value = 9.0
    nb.link(vol.outputs[0], out.inputs["Volume"])
    return mat


# --------------------------------------------------------------------------------------
# World, the Well, haze
# --------------------------------------------------------------------------------------


def build_world() -> None:
    sc = bpy.context.scene
    world = bpy.data.worlds.new("CathedralDay")
    try:
        world.use_nodes = True
    except Exception:
        pass
    tree = world.node_tree
    tree.nodes.clear()
    nb = NB(tree)
    out = nb.node("ShaderNodeOutputWorld")
    tc = nb.node("ShaderNodeTexCoord")
    d = nb.vmath("NORMALIZE", tc.outputs["Generated"])
    _, _, z = nb.sep(d)
    el = nb.math("MAXIMUM", z, 0.0)
    # a pale late-afternoon sky: warm near the horizon, clear blue overhead
    sky = nb.mix(nb.maprange(el, 0.0, 0.7, 0.0, 1.0), srgb("#e8d2b4", 1.0), srgb("#8fa8c8", 1.0))
    # the Well's violet bloom high in the sky (the swirl itself is a disc above the oculus)
    glow = nb.math("POWER", el, 8.0)
    sky = nb.mix(nb.math("MULTIPLY", glow, 0.35), sky, srgb("#7a4cc0"), blend="ADD")
    bg = nb.node("ShaderNodeBackground")
    nb.link(sky, bg.inputs["Color"])
    bg.inputs["Strength"].default_value = 0.3
    nb.link(bg.outputs[0], out.inputs["Surface"])
    sc.world = world


def swirl_material():
    """The Well seen straight up through the oculus: log-polar bands turning into a lilac core."""
    mat, nb, out = new_material("well_sky")
    tc = nb.node("ShaderNodeTexCoord")
    x, y, _ = nb.sep(tc.outputs["Object"])
    r = nb.vmath("LENGTH", nb.comb(x, y, 0.0))
    ang = nb.math("ARCTAN2", y, x)
    spin = nb.value(0.0, "spin")
    band = nb.math("SINE", nb.math("ADD", nb.math("ADD", nb.math("MULTIPLY", ang, 3.0), nb.math("MULTIPLY", nb.math("LOGARITHM", nb.math("ADD", r, 0.02), 2.718), 5.5)), spin))
    turb = nb.noise(nb.comb(nb.math("MULTIPLY", ang, 2.0), nb.math("MULTIPLY", r, 4.0), spin), 2.0, detail=4.0)
    bands = nb.maprange(nb.math("ADD", band, nb.math("MULTIPLY", turb, 0.8)), -0.2, 0.9, 0.0, 1.0)
    core = nb.math("POWER", nb.math("SUBTRACT", 1.0, nb.math("MINIMUM", r, 1.0)), 3.0)
    col = nb.mix(bands, srgb("#1c0b33"), srgb("#8a52ff"))
    col = nb.mix(core, col, srgb("#e6d0ff"))
    em = nb.node("ShaderNodeEmission")
    nb.link(col, em.inputs["Color"])
    fade = nb.maprange(r, 1.0, 0.6, 0.0, 1.0)
    nb.link(nb.math("MULTIPLY", nb.math("ADD", nb.math("MULTIPLY", bands, 1.4), nb.math("MULTIPLY", core, 5.0)), fade), em.inputs["Strength"])
    nb.link(em.outputs[0], out.inputs["Surface"])
    s = nb.nodes["spin"].outputs[0]
    s.default_value = 0.0
    s.keyframe_insert("default_value", frame=1)
    s.default_value = -1.6
    s.keyframe_insert("default_value", frame=END)
    for fc in _fcurves(mat.node_tree):
        for kp in fc.keyframe_points:
            kp.interpolation = "LINEAR"
    return mat


def _fcurves(idblock):
    ad = idblock.animation_data
    if not ad or not ad.action:
        return []
    act = ad.action
    try:
        return list(act.fcurves)
    except AttributeError:
        out = []
        for layer in act.layers:
            for strip in layer.strips:
                for bag in strip.channelbags:
                    out.extend(bag.fcurves)
        return out


def build_well(coll) -> None:
    me = bpy.data.meshes.new("well_disc")
    seg, rings = 96, 24
    verts = [(0.0, 0.0, 0.0)]
    for j in range(1, rings + 1):
        r = j / rings
        for i in range(seg):
            a = 2 * math.pi * i / seg
            verts.append((r * math.cos(a), r * math.sin(a), 0.0))
    faces = [(0, 1 + i, 1 + (i + 1) % seg) for i in range(seg)]
    for j in range(rings - 1):
        b0, b1 = 1 + j * seg, 1 + (j + 1) * seg
        for i in range(seg):
            faces.append((b0 + i, b1 + i, b1 + (i + 1) % seg, b0 + (i + 1) % seg))
    me.from_pydata(verts, [], faces)
    ob = bpy.data.objects.new("TheWell", me)
    coll.objects.link(ob)
    ob.location = (6.0, 10.0, 170.0)
    ob.scale = (70.0, 70.0, 1.0)
    ob.rotation_euler = (math.radians(180.0), 0.0, 0.0)
    me.materials.append(swirl_material())
    ob.visible_shadow = False
    # the same Well, seen low in the north through the broken rose window behind the bell
    cam = Vector((0.8, -21.5, 1.6))
    d = (Vector((0.0, LANTERN_R, ROSE_Z)) - cam).normalized()
    ob2 = bpy.data.objects.new("TheWell_north", me)
    coll.objects.link(ob2)
    ob2.location = cam + d * 230.0 + Vector((0.0, 0.0, 6.0))
    ob2.scale = (55.0, 55.0, 1.0)
    ob2.rotation_euler = (-d).to_track_quat("Z", "Y").to_euler()
    ob2.visible_shadow = False


def build_haze(coll) -> Dict[str, object]:
    """Cold haze filling the cathedral, and a denser incense layer low over the floor."""
    out = {}
    mb = MB()
    mb.box((0.0, 0.0, 33.0), (90.0, 90.0, 68.0))
    haze = mb.obj("Haze", coll)
    mat, nb, o = new_material("haze")
    vol = nb.node("ShaderNodeVolumePrincipled")
    vol.inputs["Color"].default_value = (0.92, 0.86, 0.76, 1.0)
    nb.put(vol.inputs["Density"], nb.value(0.0055, "density"))
    vol.inputs["Anisotropy"].default_value = 0.55
    nb.link(vol.outputs[0], o.inputs["Volume"])
    haze.data.materials.append(mat)
    haze.visible_shadow = False
    out["haze"] = haze
    mb = MB()
    mb.box((0.0, 0.0, 1.6), (60.0, 60.0, 3.4))
    inc = mb.obj("Incense", coll)
    mat, nb, o = new_material("incense")
    tc = nb.node("ShaderNodeTexCoord")
    t = nb.value(0.0, "time")
    mp = nb.node("ShaderNodeMapping")
    nb.put(mp.inputs["Vector"], tc.outputs["Object"])
    mp.inputs["Scale"].default_value = (0.35, 0.35, 0.9)
    n1 = nb.noise(mp.outputs[0], 1.0, detail=4.0, rough=0.6, dims="4D", w=t)
    _, _, gz = nb.sep(tc.outputs["Generated"])
    falloff = nb.math("MULTIPLY", nb.maprange(gz, 0.0, 0.1, 0.0, 1.0), nb.maprange(gz, 1.0, 0.2, 0.0, 1.0))
    dens = nb.math("MULTIPLY", nb.math("MULTIPLY", nb.maprange(n1, 0.42, 0.72, 0.0, 1.0), falloff), 0.10)
    vol = nb.node("ShaderNodeVolumePrincipled")
    vol.inputs["Color"].default_value = (0.90, 0.86, 0.80, 1.0)
    nb.link(dens, vol.inputs["Density"])
    vol.inputs["Anisotropy"].default_value = 0.45
    nb.link(vol.outputs[0], o.inputs["Volume"])
    inc.data.materials.append(mat)
    inc.visible_shadow = False
    s = nb.nodes["time"].outputs[0]
    key_socket(s, [(1, 0.0), (END, 1.1)])
    out["incense"] = inc
    return out


# --------------------------------------------------------------------------------------
# The cathedral
# --------------------------------------------------------------------------------------


def pier_mesh(height: float = SPRING_Z) -> MB:
    """A clustered gothic pier: an octagonal core with eight shafts, a plinth and a capital."""
    mb = MB()
    mb.cyl((0, 0), 1.25, 1.25, 0.0, height, n=8, rot=math.pi / 8)
    for i in range(8):
        a = 2 * math.pi * i / 8
        r = 1.28 if i % 2 == 0 else 1.18
        mb.cyl((r * math.cos(a), r * math.sin(a)), 0.30 if i % 2 == 0 else 0.2, 0.30 if i % 2 == 0 else 0.2, 0.0, height, n=10)
    mb.cyl((0, 0), 2.0, 1.85, 0.0, 0.9, n=8, rot=math.pi / 8)
    mb.cyl((0, 0), 1.85, 1.75, 0.9, 1.25, n=8, rot=math.pi / 8)
    mb.cyl((0, 0), 1.62, 1.95, height - 0.9, height - 0.25, n=16)
    mb.cyl((0, 0), 2.05, 2.05, height - 0.25, height, n=8, rot=math.pi / 8)
    return mb


def build_cathedral(coll, mats) -> Dict[str, object]:
    out = {}
    stone, dark_stone, floor_m = mats["stone"], mats["stone_dark"], mats["floor"]
    # Floor: an annulus round the pool out to the far walls
    seg = 192
    radii = [5.04, 5.3, 5.8, 6.6, 7.8, 9.5, 12.0, 16.0, 22.0, 32.0, 48.0, 70.0]
    verts, faces = [], []
    for r in radii:
        for i in range(seg):
            a = 2 * math.pi * i / seg
            verts.append((r * math.cos(a), r * math.sin(a), 0.0))
    for j in range(len(radii) - 1):
        for i in range(seg):
            faces.append((j * seg + i, j * seg + (i + 1) % seg, (j + 1) * seg + (i + 1) % seg, (j + 1) * seg + i))
    me = bpy.data.meshes.new("floor")
    me.from_pydata(verts, [], faces)
    fl = bpy.data.objects.new("Floor", me)
    coll.objects.link(fl)
    me.materials.append(floor_m)
    out["floor"] = fl
    # The pool: a raised curb, the basin wall and a floor with the well rings inlaid
    import opening_bell_model as BM
    curb = BM.lathe("PoolCurb", [(POOL_R, -0.45), (POOL_R, 0.04), (POOL_R + 0.035, 0.075), (POOL_R + 0.05, 0.11), (POOL_R + 0.035, 0.14), (POOL_R + 0.07, 0.17), (4.96, 0.18), (5.0, 0.165), (5.03, 0.13), (5.02, 0.10), (5.05, 0.07), (5.08, 0.03), (5.08, 0.0), (5.0, -0.45)],
                    coll, segs=256, closed=True, mat=mats["curb"])
    out["curb"] = curb
    basin = BM.lathe("PoolBasin", [(POOL_R + 0.002, -1.6), (POOL_R + 0.002, -0.40), (POOL_R + 0.3, -0.40), (POOL_R + 0.3, -1.7), (0.0, -1.7), (0.0, -1.6)],
                     coll, segs=192, closed=True, mat=dark_stone)
    out["basin"] = basin
    # Crossing piers and the arcaded arms (linked duplicates of one mesh)
    pmesh = pier_mesh().obj("Pier", coll, stone)
    pmesh.location = (PIER, PIER, 0.0)
    piers = [pmesh]
    spots = [(-PIER, PIER), (PIER, -PIER), (-PIER, -PIER)]
    for k in range(1, 5):
        d = PIER + 7.5 * k
        for s in (-1, 1):
            spots += [(s * PIER, d), (s * PIER, -d), (d, s * PIER), (-d, s * PIER)]
    for x, y in spots:
        p = bpy.data.objects.new("Pier", pmesh.data)
        coll.objects.link(p)
        p.location = (x, y, 0.0)
        piers.append(p)
    out["piers"] = piers
    # Crossing arches, spandrel walls up to the lantern, arcade arches down the arms
    mb = MB()
    half = PIER - 1.9
    for k in range(4):
        rz = k * math.pi / 2
        frame = Matrix.Rotation(rz, 4, "Z") @ Matrix.Translation((0.0, -PIER, 0.0)) @ Matrix.Rotation(math.pi / 2, 4, "X")
        inner = pointed_arch(half, SPRING_Z, 0.72)
        outer = pointed_arch(half + 1.3, SPRING_Z, 0.72)
        outer = [(u, z) for u, z in outer]
        band = outer + list(reversed(inner))
        mb.slab(band, -1.2, 1.2, frame)
        # spandrel wall: from the arch's back up to the lantern floor, split into two halves
        top = LANTERN_Z0 + 0.5
        oc = outer
        mid = len(oc) // 2
        left = [(-PIER - 2.0, SPRING_Z), (-PIER - 2.0, top), (0.0, top)] + list(reversed(oc[:mid + 1]))
        right = [(0.0, top), (PIER + 2.0, top), (PIER + 2.0, SPRING_Z)] + list(reversed(oc[mid:]))
        mb.slab(left, -0.9, 0.9, frame)
        mb.slab(right, -0.9, 0.9, frame)
        # arm arcades: arches between successive piers along both sides of this arm
        for side in (-1, 1):
            for j in range(4):
                y0 = PIER + 7.5 * j
                c = y0 + 3.75
                fr = Matrix.Rotation(rz, 4, "Z") @ Matrix.Translation((side * PIER, -c, 0.0)) @ Matrix.Rotation(math.pi / 2, 4, "Z") @ Matrix.Rotation(math.pi / 2, 4, "X")
                inn = pointed_arch(3.75 - 1.9, SPRING_Z * 0.62, 0.7, 12)
                outr = pointed_arch(3.75 - 0.9, SPRING_Z * 0.62, 0.7, 12)
                mb.slab(outr + list(reversed(inn)), -0.8, 0.8, fr)
                # clerestory wall above
                mb.box(tuple(Matrix.Rotation(rz, 4, "Z") @ Vector((side * PIER, -c, SPRING_Z * 0.62 + 11.0))), (1.2, 7.5, 9.0), rz)
        # arm vault (a dark lid) and the far wall
        lid_c = Matrix.Rotation(rz, 4, "Z") @ Vector((0.0, -(PIER + 16.0), 30.0))
        mb.box(tuple(lid_c), (2 * PIER + 3, 32.0, 1.0), rz)
        wall_c = Matrix.Rotation(rz, 4, "Z") @ Vector((0.0, -(PIER + 32.0), 15.0))
        mb.box(tuple(wall_c), (2 * PIER + 4, 1.5, 30.0), rz)
        # aisle outer walls beyond the arcades
        for side in (-1, 1):
            aw = Matrix.Rotation(rz, 4, "Z") @ Vector((side * (PIER + 9.0), -(PIER + 16.0), 10.0))
            mb.box(tuple(aw), (1.0, 32.0, 20.0), rz)
    arches = mb.obj("Arches", coll, stone)
    out["arches"] = arches
    # The lantern: eight walls, each with a tall lancet window, built as two notched halves
    mb = MB()
    side_w = 2 * LANTERN_R * math.tan(math.pi / 8)
    win = pointed_arch(1.7, LANTERN_Z1 - 6.0, 0.78, 14)
    rose_frame = None
    for k in range(8):
        a = 2 * math.pi * k / 8
        fr = Matrix.Rotation(a, 4, "Z") @ Matrix.Translation((0.0, -LANTERN_R, 0.0)) @ Matrix.Rotation(math.pi / 2, 4, "X")
        w2 = side_w / 2 + 0.6
        z0, z1 = LANTERN_Z0, LANTERN_Z1
        if k == 4:
            # the north face: a great rose window, broken, behind the bell
            rose_frame = fr
            arc_l = [(ROSE_R * math.cos(math.radians(th)), ROSE_Z + ROSE_R * math.sin(math.radians(th))) for th in range(-90, -271, -6)]
            arc_r = [(-u, z) for u, z in reversed(arc_l)]
            mb.slab([(-w2, z0), (0.0, z0), (0.0, ROSE_Z - ROSE_R)] + arc_l[1:-1] + [(0.0, ROSE_Z + ROSE_R), (0.0, z1), (-w2, z1)], -1.4, 0.0, fr)
            mb.slab([(0.0, z0), (w2, z0), (w2, z1), (0.0, z1), (0.0, ROSE_Z + ROSE_R)] + arc_r[1:-1] + [(0.0, ROSE_Z - ROSE_R)], -1.4, 0.0, fr)
            continue
        mid = len(win) // 2
        left = [(-w2, z0), (-1.7, z0), (-1.7, LANTERN_Z0 + 3.5)] + [(u, z) for u, z in win[: mid + 1]][::1]
        left = [(-w2, z0), (-1.7, z0)] + [(-1.7, LANTERN_Z0 + 4.0)] + win[: mid + 1] + [(0.0, z1), (-w2, z1)]
        right = [(0.0, z1)] + win[mid:] + [(1.7, LANTERN_Z0 + 4.0), (1.7, z0), (w2, z0), (w2, z1)]
        mb.slab(left, -1.4, 0.0, fr)
        mb.slab(right, -1.4, 0.0, fr)
        # sill under the window
        mb.slab([(-1.7, z0), (1.7, z0), (1.7, LANTERN_Z0 + 4.0), (-1.7, LANTERN_Z0 + 4.0)], -1.4, 0.0, fr)
    lantern = mb.obj("Lantern", coll, stone)
    out["lantern"] = lantern
    # the rose's tracery: an inner ring, the outer ring and twelve spokes, some broken away
    def rose_pt(u, z, w=-0.7):
        return rose_frame @ Vector((u, z, w))
    BM.tube_curve("RoseInner", [rose_pt(1.7 * math.cos(2 * math.pi * i / 48), ROSE_Z + 1.7 * math.sin(2 * math.pi * i / 48)) for i in range(49)], 0.2, coll, mat=stone)
    outer_pts = [rose_pt((ROSE_R - 0.25) * math.cos(2 * math.pi * i / 96), ROSE_Z + (ROSE_R - 0.25) * math.sin(2 * math.pi * i / 96)) for i in range(0, 70)]
    BM.tube_curve("RoseOuter", outer_pts, 0.22, coll, mat=stone)
    for i in range(12):
        if i in (2, 3, 8):
            continue
        th = 2 * math.pi * i / 12
        reach = ROSE_R - 0.2 if i not in (4, 9) else ROSE_R * 0.62
        BM.tube_curve(f"RoseSpoke{i}", [rose_pt(r * math.cos(th), ROSE_Z + r * math.sin(th)) for r in (1.7, (1.7 + reach) / 2, reach)], 0.14, coll, mat=stone)
        # a pointed foil between spokes
        th2 = th + math.pi / 12
        BM.tube_curve(f"RoseFoil{i}", [rose_pt(r * math.cos(th2 + d), ROSE_Z + r * math.sin(th2 + d)) for r, d in ((2.2, -0.18), (3.5, 0.0), (2.2, 0.18))], 0.09, coll, mat=stone)
    out["rose_centre"] = rose_pt(0.0, ROSE_Z, 0.0)
    # Lantern floor ring (a ledge between the square crossing and the octagon)
    mb = MB()
    outer_sq = [(-PIER - 3, -PIER - 3), (PIER + 3, -PIER - 3), (PIER + 3, PIER + 3), (-PIER - 3, PIER + 3)]
    for k in range(4):
        rz = k * math.pi / 2
        fr = Matrix.Rotation(rz, 4, "Z")
        c = Vector((0.0, -(LANTERN_R + PIER + 3) / 2 - 0.4, LANTERN_Z0))
        mb.box(tuple(fr @ c), (2 * PIER + 6, PIER + 3 - LANTERN_R + 1.6, 1.0), rz)
    del outer_sq
    ledge = mb.obj("LanternLedge", coll, stone)
    out["ledge"] = ledge
    # The vault over the lantern: a ribbed dome with the oculus at its crown
    vault_prof = []
    for i in range(17):
        t = i / 16
        a = t * math.pi / 2
        r = OCULUS_R + (LANTERN_R + 0.3 - OCULUS_R) * math.cos(a)
        z = LANTERN_Z1 + (OCULUS_Z - LANTERN_Z1) * math.sin(a)
        vault_prof.append((r, z))
    vault_prof = list(reversed(vault_prof))   # from the oculus out to the wall head
    outer_prof = [(r + 1.0, z + 1.0) for r, z in reversed(vault_prof)]
    prof = vault_prof + outer_prof
    vault = BM.lathe("Vault", prof, coll, segs=96, closed=True, mat=stone)
    out["vault"] = vault
    # ribs: eight curved ribs up the vault, and the oculus ring
    for k in range(8):
        a = 2 * math.pi * k / 8 + math.pi / 8
        pts = [Vector(((r - 0.25) * math.cos(a), (r - 0.25) * math.sin(a), z - 0.2)) for r, z in reversed(vault_prof)]
        BM.tube_curve(f"VaultRib{k}", pts, 0.38, coll, mat=stone)
    ring = [Vector(((OCULUS_R - 0.1) * math.cos(2 * math.pi * i / 64), (OCULUS_R - 0.1) * math.sin(2 * math.pi * i / 64), OCULUS_Z - 0.3)) for i in range(65)]
    BM.tube_curve("OculusRing", ring, 0.45, coll, mat=stone)
    # window glass: faint cold panes in the lantern lancets (some broken: left open)
    mb = MB()
    for k in range(8):
        if k in (2, 4, 5):
            continue
        a = 2 * math.pi * k / 8
        fr = Matrix.Rotation(a, 4, "Z") @ Matrix.Translation((0.0, -LANTERN_R + 0.7, 0.0)) @ Matrix.Rotation(math.pi / 2, 4, "X")
        pane = [(-1.7, LANTERN_Z0 + 4.0)] + win + [(1.7, LANTERN_Z0 + 4.0)]
        mb.slab(pane, -0.02, 0.02, fr)
    glass = mb.obj("LanternGlass", coll, mats["glass"])
    glass.visible_shadow = False
    out["glass"] = glass
    return out


def build_candles(coll, mats) -> List[object]:
    """Votive candles round the curb, burning a pale violet-white."""
    rng = random.Random(5)
    mb, fm = MB(), MB()
    n = 40
    for i in range(n):
        a = 2 * math.pi * (i + rng.uniform(-0.2, 0.2)) / n
        r = 4.82 + rng.uniform(-0.05, 0.05)
        h = rng.uniform(0.09, 0.26)
        x, y = r * math.cos(a), r * math.sin(a)
        mb.cyl((x, y), 0.032, 0.03, 0.172, 0.172 + h, n=10)
        fz = 0.172 + h + 0.012
        fm.cyl((x, y), 0.008, 0.0, fz, fz + 0.045, n=6)
    # tall clusters at the four piers
    for px, py in ((PIER, PIER), (-PIER, PIER), (PIER, -PIER), (-PIER, -PIER)):
        d = Vector((-px, -py, 0)).normalized()
        for j in range(9):
            o = Vector((px, py, 0)) + d * (2.5 + 0.25 * (j % 3)) + Vector((-d.y, d.x, 0)) * (0.3 * (j // 3) - 0.3)
            h = rng.uniform(0.4, 1.1)
            mb.cyl((o.x, o.y), 0.05, 0.05, 0.0, h, n=10)
            fm.cyl((o.x, o.y), 0.012, 0.0, h + 0.015, h + 0.075, n=6)
    candles = mb.obj("Candles", coll, mats["wax"])
    flames = fm.obj("CandleFlames", coll, mats["flame"])
    flames.visible_shadow = False
    return [candles, flames]


# --------------------------------------------------------------------------------------
# Water
# --------------------------------------------------------------------------------------

POOL: Dict[str, object] = {}


def build_pool(coll, mats):
    import numpy as np

    seg = 720
    radii = [0.0] + [0.012 * k for k in range(1, 40)] + list(np.arange(0.48, POOL_R + 1e-6, 0.026)) + [POOL_R + 0.01]
    verts = [(0.0, 0.0, 0.0)]
    for r in radii[1:]:
        for i in range(seg):
            a = 2 * math.pi * i / seg
            verts.append((r * math.cos(a), r * math.sin(a), 0.0))
    faces = [(0, 1 + i, 1 + (i + 1) % seg) for i in range(seg)]
    for j in range(len(radii) - 2):
        b0, b1 = 1 + j * seg, 1 + (j + 1) * seg
        for i in range(seg):
            faces.append((b0 + i, b0 + (i + 1) % seg, b1 + (i + 1) % seg, b1 + i))
    me = bpy.data.meshes.new("pool_water")
    me.from_pydata(verts, [], faces)
    me.polygons.foreach_set("use_smooth", [True] * len(faces))
    me.update()
    ob = bpy.data.objects.new("PoolWater", me)
    coll.objects.link(ob)
    ob.location = (0.0, 0.0, WATER_Z)
    me.materials.append(mats["water"])
    co = np.array(verts, dtype=np.float64)
    POOL.update(obj=ob, mesh=me, xy=co[:, :2].copy(), r=np.hypot(co[:, 0], co[:, 1]))
    # the murk: a closed volume under the surface
    import opening_bell_model as BM
    murk = BM.lathe("PoolMurk", [(0.0, -1.55), (POOL_R - 0.01, -1.55), (POOL_R - 0.01, WATER_Z - 0.035), (0.0, WATER_Z - 0.035)], coll, segs=96, mat=mats["murk"])
    murk.visible_shadow = False
    POOL["murk"] = murk
    # a planar reflection probe for EEVEE
    try:
        pd = bpy.data.lightprobes.new("pool_plane", "PLANE")
        pp = bpy.data.objects.new("PoolPlaneProbe", pd)
        coll.objects.link(pp)
        pp.location = (0.0, 0.0, WATER_Z)
        pp.scale = (POOL_R, POOL_R, 1.0)
        POOL["probe"] = pp
    except Exception as exc:  # noqa: BLE001
        print("PROBE skipped:", exc)
    return ob


def toll_wave(r, age: float, amp: float):
    """Surface height from one toll, `age` seconds after the strike. r: numpy radii."""
    import numpy as np

    if age <= 0.0:
        return np.zeros_like(r)
    c = 1.7                     # ring front speed, m/s
    lam = 0.46                  # wavelength of the travelling rings
    front = c * age
    z = np.zeros_like(r)
    # the travelling packet: three or four bright rings riding outward
    pk = np.exp(-((r - front) / 0.55) ** 2) * np.cos(2 * math.pi * (r - front) / lam)
    z += 0.042 * amp * math.exp(-age / 2.6) * pk / np.sqrt(1.0 + r / 0.9)
    # its reflection off the rim, travelling back in
    if front > POOL_R - 0.6:
        rr = 2 * POOL_R - front
        pk2 = np.exp(-((r - rr) / 0.6) ** 2) * np.cos(2 * math.pi * (r - rr) / lam)
        z += 0.016 * amp * math.exp(-age / 2.2) * pk2 / math.sqrt(1.0 + POOL_R / 0.9)
    # the standing wave the sound keeps driving: rings that breathe in place behind the front
    lam_s = 0.52
    env = (1.0 - math.exp(-age / 0.25)) * math.exp(-age / 3.4)
    behind = np.clip((front - r) / 0.6, 0.0, 1.0)
    z += 0.016 * amp * env * behind * np.cos(2 * math.pi * r / lam_s) * math.cos(2 * math.pi * 1.6 * age) / np.sqrt(1.0 + r / 1.5)
    # the first heave at the centre
    z += 0.035 * amp * np.exp(-(r / 0.9) ** 2) * math.sin(2 * math.pi * 1.25 * age) * math.exp(-age / 0.7)
    return z


def water_height(frame: float, r):
    import numpy as np

    z = np.zeros_like(r)
    for f0, amp in ((TOLL1, 1.0), (TOLL2, 0.8)):
        z += toll_wave(r, (frame - f0) / FPS, amp)
    # a breath of life before the toll: the faintest swell from her breathing
    z += 0.0008 * np.exp(-(r / 1.2) ** 2) * math.sin(2 * math.pi * frame / (4.4 * FPS))
    return z


def centre_heave(frame: float) -> float:
    import numpy as np

    rs = np.array([0.0, 0.25, 0.5, 0.75])
    return float(water_height(frame, rs).mean())


@persistent
def pool_handler(scene, *_):
    if not POOL:
        return
    import numpy as np

    frame = scene.frame_current + scene.frame_subframe
    z = water_height(frame, POOL["r"])
    co = np.zeros((len(z), 3), dtype=np.float32)
    co[:, :2] = POOL["xy"]
    co[:, 2] = z
    POOL["mesh"].vertices.foreach_set("co", co.ravel())
    POOL["mesh"].update()
    drape_update(frame)


# --------------------------------------------------------------------------------------
# The pilot
# --------------------------------------------------------------------------------------

PM: Dict[str, object] = {}


def load_pilot(coll):
    sys.path.insert(0, str(PILOTS_DIR))
    import gw_pilots as GP  # type: ignore
    PM["GP"] = GP
    rig = GP.load_pilot("bell")
    PM["proxy"] = bool(rig.get("gw_pilot_proxy", False))
    print("PILOT", "proxy" if PM["proxy"] else "pilot_bell.blend")
    return rig


def pose_pilot(rig, coll) -> object:
    """Float her on her back at the pool's centre; return the float empty that carries her."""
    GP = PM["GP"]
    if hasattr(GP, "float_supine"):
        GP.float_supine(rig, water_z=WATER_Z, depth=0.035, arm_spread=32.0)
    else:  # an older gw_pilots: lay the root down by hand
        GP.reset_pose(rig)
        GP.set_bone_rot(rig, "root", -90.0, 0, 0)
    # the arms float a little higher than the helper's default, so the hands lie at the surface
    for sd, sg in (("L", 1.0), ("R", -1.0)):
        GP.set_bone_rot(rig, f"upper_arm.{sd}", -8.0, 0.0, 32.0 * sg)
    if hasattr(GP, "set_hair_mode"):
        GP.set_hair_mode(rig, "float")
    bpy.context.view_layer.update()
    spine = GP.bone_world(rig, "spine")
    chest = GP.bone_world(rig, "chest")
    centre = (spine + chest) * 0.5
    carrier = bpy.data.objects.new("PILOT_bell_float", None)
    coll.objects.link(carrier)
    carrier.location = (0.0, 0.0, 0.0)
    rig.parent = carrier
    rig.location = (rig.location.x - centre.x, rig.location.y - centre.y, rig.location.z)
    bpy.context.view_layer.update()
    PM["base_rot"] = {b.name: tuple(b.rotation_euler) for b in rig.pose.bones}
    PM["base_loc"] = {b.name: tuple(b.location) for b in rig.pose.bones}
    return carrier


def pilot_points(rig) -> None:
    GP = PM["GP"]
    bpy.context.view_layer.update()
    PM["head"] = GP.bone_world(rig, "head")
    PM["head_tip"] = GP.bone_world(rig, "head", tail=True)
    PM["eyes"] = (GP.bone_world(rig, "eye.L") + GP.bone_world(rig, "eye.R")) * 0.5
    PM["hand_R"] = GP.bone_world(rig, "hand.R")
    PM["hand_R_tip"] = GP.bone_world(rig, "middle.03.R", tail=True)
    PM["hand_L"] = GP.bone_world(rig, "hand.L")
    PM["hips"] = GP.bone_world(rig, "hips")
    PM["chest"] = GP.bone_world(rig, "chest")
    PM["feet"] = GP.bone_world(rig, "foot.L")
    lift = Vector((0.0, 0.0, FLOAT_LIFT))
    for k in ("head", "head_tip", "eyes", "hand_R", "hand_R_tip", "hand_L", "hips", "chest", "feet"):
        PM[k] = PM[k] + lift
    # the face's normal and the head's up, from the head bone's pose (the rest face looks down -Y)
    pb = rig.pose.bones["head"]
    rot = (rig.matrix_world.to_3x3() @ pb.matrix.to_3x3() @ pb.bone.matrix_local.to_3x3().inverted())
    PM["face_dir"] = (rot @ Vector((0.0, -1.0, 0.0))).normalized()
    PM["head_up"] = (rot @ Vector((0.0, 0.0, 1.0))).normalized()
    print("PILOT points", {k: tuple(round(c, 3) for c in v) for k, v in PM.items() if isinstance(v, Vector)})


def expr(rig, names: Sequence[str], value: float, frame: float) -> None:
    GP = PM["GP"]
    for name in names:
        try:
            if GP.set_expr(rig, name, value, frame=frame):
                return
        except Exception:  # noqa: BLE001
            continue


def animate_pilot(rig, carrier) -> None:
    """Weightless floating: a slow drift and turn, breathing, the water's heave; at the toll
    a sharp intake, then her eyes open and hold."""
    GP = PM["GP"]
    base = PM["base_rot"]
    exprs = set(GP.list_exprs(rig)) if hasattr(GP, "list_exprs") else set()
    closed = [n for n in ("eyes_closed", "blink") if f"expr_{n}" in exprs] or ["blink"]
    has_serene = "expr_serene" in exprs
    rng = random.Random(3)
    ph = [rng.uniform(0, 6.28) for _ in range(8)]
    heave_s = 0.0
    for f in range(1, END + 2):
        t = (f - 1) / FPS
        # carrier: drift, slow turn, heave with the water (lagged and softened by her mass)
        target = 0.75 * centre_heave(f)
        heave_s += (target - heave_s) * 0.35
        carrier.location = (0.012 * math.sin(t * 0.21 + ph[0]), 0.018 * math.sin(t * 0.17 + ph[1]), FLOAT_LIFT + heave_s)
        PM.setdefault("carrier_z", {})[f] = FLOAT_LIFT + heave_s
        kick = 0.0
        for f0, amp in ((TOLL1, 1.0), (TOLL2, 0.6)):
            age = (f - f0) / FPS
            if age > 0:
                kick += amp * math.radians(1.1) * math.sin(2 * math.pi * 0.8 * age) * math.exp(-age / 1.4)
        carrier.rotation_euler = (kick * 0.6, kick, math.radians(-3.0 + 2.2 * t / (END / FPS)))
        carrier.keyframe_insert("location", frame=f)
        carrier.keyframe_insert("rotation_euler", frame=f)
        if f % 2 == 0 and f != END + 1:
            continue
        # breathing; the intake at the toll
        br = math.sin(2 * math.pi * t / 4.6 + ph[2])
        gasp = 0.0
        a1 = (f - TOLL1) / FPS
        if a1 > 0:
            gasp = 2.6 * math.sin(math.pi * min(a1 / 1.6, 1.0)) * math.exp(-a1 / 2.0)
        a2 = (f - HER_EYES) / FPS
        if a2 > 0:
            gasp += 1.4 * math.sin(math.pi * min(a2 / 1.2, 1.0))
        for bone, k in (("chest", 1.0), ("spine", 0.5)):
            bx, by, bz = base[bone]
            pb = rig.pose.bones[bone]
            pb.rotation_euler = (bx + math.radians(-1.0 * br * k - gasp * k), by, bz)
            pb.keyframe_insert("rotation_euler", frame=f)
        # head: a faint roll in the water; after the eyes open, held still
        hx, hy, hz = base["head"]
        still = smooth((f - HER_EYES) / 18.0)
        roll = (1 - still) * math.radians(1.2) * math.sin(t * 0.5 + ph[3])
        pb = rig.pose.bones["head"]
        pb.rotation_euler = (hx + math.radians(0.6) * math.sin(t * 0.37 + ph[4]) * (1 - still), hy + roll, hz)
        pb.keyframe_insert("rotation_euler", frame=f)
        # fingers drift a little (a slow open/close)
        for sd in ("L", "R"):
            for fn in ("index", "middle", "ring", "pinky"):
                for j in ("01", "02", "03"):
                    name = f"{fn}.{j}.{sd}"
                    if name not in base:
                        continue
                    bx, by, bz = base[name]
                    pb = rig.pose.bones[name]
                    d = math.radians(3.0) * math.sin(t * 0.6 + ph[5] + (0.4 if sd == "L" else 0.0))
                    if a1 > 0:
                        d += math.radians(6.0) * math.sin(math.pi * min(a1 / 1.0, 1.0)) * math.exp(-a1 / 1.5)
                    pb.rotation_euler = (bx + d, by, bz)
                    pb.keyframe_insert("rotation_euler", frame=f)
    # eyes: closed and serene, then open on the toll's swell and stay open, unblinking
    expr(rig, closed, 1.0, 1)
    expr(rig, closed, 1.0, HER_EYES)
    expr(rig, closed, 0.55, HER_EYES + 2)
    expr(rig, closed, 0.12, HER_EYES + 4)
    expr(rig, closed, 0.0, HER_EYES + 6)
    if "expr_brow_up" in exprs:
        GP.set_expr(rig, "brow_up", 0.22, frame=HER_EYES)
        GP.set_expr(rig, "brow_up", 0.42, frame=HER_EYES + 5)
        GP.set_expr(rig, "brow_up", 0.26, frame=HER_EYES + 24)
    if "iris_glow" in DRAPE:
        key_socket(DRAPE["iris_glow"], [(1, 0.0), (HER_EYES + 2, 0.0), (HER_EYES + 8, 0.9), (HER_EYES + 30, 0.6), (END, 0.65)])
    if "expr_brow_up" in exprs:
        GP.set_expr(rig, "brow_up", 0.22, frame=1)
    if has_serene:
        GP.set_expr(rig, "serene", 0.8, frame=1)
        GP.set_expr(rig, "serene", 0.8, frame=HER_EYES)
        GP.set_expr(rig, "serene", 0.35, frame=HER_EYES + 8)
    # gaze: straight up into the bell
    try:
        GP.look_eyes(rig, 0.0, 0.0, frame=HER_EYES)
        GP.look_eyes(rig, -1.5, 2.0, frame=HER_EYES + 10)
    except Exception:  # noqa: BLE001
        pass


# --------------------------------------------------------------------------------------
# James's notes (2026-12-09 evening): long blonde hair fanned on the water, a white shift.
# Scene-side overrides until pilot_bell.blend carries them; each skips itself once it does.
# --------------------------------------------------------------------------------------

DRAPE: Dict[str, object] = {}


def _hair_nodes(mat):
    return [n for n in mat.node_tree.nodes if n.type == "BSDF_HAIR_PRINCIPLED"] if mat and mat.node_tree else []


def blonde_hair_material(name: str = "BELL_pilot_hair_blonde"):
    """Wet honey-blonde: darker than dry blonde, glossy."""
    mat, nb, out = new_material(name)
    h = nb.node("ShaderNodeBsdfHairPrincipled")
    try:
        h.parametrization = "COLOR"
    except TypeError:
        pass
    h.inputs["Color"].default_value = (0.36, 0.22, 0.085, 1.0)
    h.inputs["Roughness"].default_value = 0.2
    for k, v in (("Radial Roughness", 0.25), ("Coat", 0.15)):
        if k in h.inputs:
            h.inputs[k].default_value = v
    nb.link(h.outputs[0], out.inputs["Surface"])
    return mat


def white_shift_material(name: str = "BELL_pilot_shift"):
    mat, nb, out = new_material(name)
    tc = nb.node("ShaderNodeTexCoord")
    weave = nb.noise(tc.outputs["Object"], 220.0, detail=1.0)
    bsdf = nb.node("ShaderNodeBsdfPrincipled")
    bsdf.inputs["Base Color"].default_value = (0.86, 0.85, 0.81, 1.0)
    bsdf.inputs["Roughness"].default_value = 0.8
    for k, v in (("Sheen Weight", 0.6), ("Subsurface Weight", 0.12)):
        if k in bsdf.inputs:
            bsdf.inputs[k].default_value = v
    if "Subsurface Radius" in bsdf.inputs:
        bsdf.inputs["Subsurface Radius"].default_value = (0.02, 0.02, 0.02)
    bump = nb.node("ShaderNodeBump")
    bump.inputs["Strength"].default_value = 0.08
    bump.inputs["Distance"].default_value = 0.002
    nb.put(bump.inputs["Height"], weave)
    nb.link(bump.outputs[0], bsdf.inputs["Normal"])
    nb.link(bsdf.outputs[0], out.inputs["Surface"])
    return mat


def dress_pilot(rig, coll) -> None:
    objs = list(rig.children_recursive)
    names = " ".join(o.name.lower() for o in objs)
    has_gown = any(w in names for w in ("gown", "dress", "shift", "robe"))
    # hair colour: recolour the pilot's own grooms if they are still dark
    hair_mats = {m for o in objs if o.type == "CURVES" for m in o.data.materials if m}
    dark = any(n.inputs["Melanin"].default_value > 0.6 for m in hair_mats for n in _hair_nodes(m) if "Melanin" in n.inputs)
    if True:   # James's note: a darker, wet honey-blonde, whatever the pilot file carries
        blonde = blonde_hair_material()
        for o in objs:
            if o.type == "CURVES":
                for i in range(len(o.data.materials)):
                    o.data.materials[i] = blonde
        print("DRESS hair recoloured blonde")
    # the suit becomes a simple white shift
    if not has_gown:
        shift = white_shift_material()
        for o in objs:
            if o.type != "MESH":
                continue
            for i, m in enumerate(o.data.materials):
                if m and any(k in m.name for k in ("_suit", "_collar", "_boot")):
                    o.data.materials[i] = shift
        DRAPE["shift_mat"] = shift
        print("DRESS suit -> white shift")
    float_hair = next((o for o in objs if o.type == "CURVES" and o.name.startswith("PILOT_bell_hair_float")), None)
    if float_hair is not None:
        shorten_groom(float_hair, 0.55)
    # brows: lighter and finer-reading (the shape is the pilot's)
    for o in objs:
        if o.type == "MESH":
            for m in o.data.materials:
                if m and m.name.startswith("PILOT_bell_brows"):
                    for n in m.node_tree.nodes:
                        if n.type == "BSDF_PRINCIPLED":
                            n.inputs["Base Color"].default_value = (0.36, 0.25, 0.13, 1.0)
    eye_glow_setup()
    DRAPE["want_skirt"] = not has_gown
    DRAPE["want_fan"] = True


def shorten_groom(ob, k: float) -> None:
    """Pull every strand of a hair-curves object toward its root (k = kept fraction)."""
    import numpy as np

    hc = ob.data
    n = len(hc.curves)
    try:
        off = np.zeros(n + 1, dtype=np.int32)
        hc.curve_offset_data.foreach_get("value", off)
    except Exception:  # noqa: BLE001
        off = np.array([c.first_point_index for c in hc.curves] + [len(hc.points)], dtype=np.int32)
    P = np.zeros(len(hc.points) * 3, dtype=np.float32)
    hc.position_data.foreach_get("vector", P)
    P = P.reshape(-1, 3)
    root = np.repeat(off[:-1], np.diff(off))
    P = P[root] + (P - P[root]) * k
    hc.position_data.foreach_set("vector", P.ravel())
    print(f"DRESS {ob.name}: strands shortened to {k:.0%}")


def eye_glow_setup() -> None:
    """A faint molten-gold glow in her irises, from the pilot's own iris mask (Math.002 is the
    iris disc, Math.003 the pupil). Keyed by the value node 'bell_iris_glow'."""
    m = bpy.data.materials.get("PILOT_bell_eye")
    if not m:
        return
    nt = m.node_tree
    iris, pupil = nt.nodes.get("Math.002"), nt.nodes.get("Math.003")
    bsdf = next((n for n in nt.nodes if n.type == "BSDF_PRINCIPLED"), None)
    if not (iris and pupil and bsdf):
        print("DRESS eye glow skipped: iris mask not found")
        return
    nb = NB(nt)
    glow = nb.value(0.0, "bell_iris_glow")
    ring = nb.math("MULTIPLY", iris.outputs[0], nb.math("SUBTRACT", 1.0, pupil.outputs[0]))
    nb.link(nb.math("MULTIPLY", ring, glow), bsdf.inputs["Emission Strength"])
    bsdf.inputs["Emission Color"].default_value = (1.0, 0.30, 0.02, 1.0)
    # the iris itself deepens to amber, so the glow reads gold rather than washing out pale
    src = bsdf.inputs["Base Color"].links[0].from_socket if bsdf.inputs["Base Color"].is_linked else None
    if src is not None:
        nb.link(nb.mix(nb.math("MULTIPLY", ring, 0.85), src, (0.20, 0.085, 0.015, 1.0)), bsdf.inputs["Base Color"])
    DRAPE["iris_glow"] = glow
    print("DRESS eye glow wired")


def build_skirt(carrier, coll) -> None:
    """The shift's skirt, floating: a sheet from her waist past her feet, spread on the water,
    draped over her hips and legs, with soft folds. Its height follows the water each frame."""
    import numpy as np

    if not DRAPE.get("want_skirt"):
        return
    lift = Vector((0.0, 0.0, FLOAT_LIFT))
    hips = PM["hips"] - lift
    feet = PM["feet"] - lift
    y_w, y_h = hips.y + 0.09, feet.y - 0.36
    nu, nv = 56, 64
    us = np.linspace(-1.0, 1.0, nu)
    vs = np.linspace(0.0, 1.0, nv)
    U, V = np.meshgrid(us, vs)
    hw = 0.21 + 0.52 * V ** 0.9
    vend = 1.0 - 0.12 * U ** 2
    X = U * hw
    Y = y_w - V * vend * (y_w - y_h)
    # drape over the body: height above the water by distance down the body, narrowing
    hv = np.interp(V, [0.0, 0.1, 0.3, 0.55, 0.75, 0.88, 1.0], [0.135, 0.125, 0.09, 0.06, 0.04, 0.012, 0.0])
    wb = 0.22 - 0.07 * V
    bulge = hv * np.exp(-np.abs(X / wb) ** 3)
    folds = 0.010 * V * np.sin(U * math.pi * 6.0 + 1.3 * np.sin(V * 5.0)) + 0.004 * np.sin(U * 17.0 + V * 9.0)
    verts = np.stack([X.ravel(), Y.ravel(), np.zeros(X.size)], axis=1)
    faces = []
    for j in range(nv - 1):
        for i in range(nu - 1):
            a = j * nu + i
            faces.append((a, a + 1, a + nu + 1, a + nu))
    me = bpy.data.meshes.new("BELL_pilot_skirt")
    me.from_pydata([tuple(v) for v in verts], [], faces)
    me.polygons.foreach_set("use_smooth", [True] * len(faces))
    ob = bpy.data.objects.new("BELL_pilot_skirt", me)
    coll.objects.link(ob)
    ob.parent = carrier
    me.materials.append(DRAPE.get("shift_mat") or white_shift_material())
    sol = ob.modifiers.new("thick", "SOLIDIFY")
    sol.thickness = 0.004
    DRAPE.update(skirt=ob, skirt_xy=verts[:, :2].copy(), skirt_off=(bulge + folds).ravel() + 0.004)


def build_hair_fan(carrier, coll) -> None:
    """Long wet hair spread on the water round her head, Ophelia-like: a few dozen smooth,
    clumped ribbons radiating from the head, longer than her shoulders are wide, lying on the
    surface and dipping under it in places; they ride the ripples."""
    import numpy as np

    if not DRAPE.get("want_fan"):
        return
    rng = np.random.default_rng(12)
    lift = Vector((0.0, 0.0, FLOAT_LIFT))
    hc = (PM["head"] + PM["head_tip"]) * 0.5 - lift
    n_clumps, per, npt = 30, 70, 26
    pts, radii, offs = [], [], []
    base_angles = np.linspace(-98.0, 98.0, n_clumps) + rng.uniform(-4.0, 4.0, n_clumps)
    for c in range(n_clumps):
        th = math.radians(base_angles[c])                    # 0 = past the crown (+Y)
        L = rng.uniform(0.55, 0.95) * (1.0 - 0.25 * abs(th) / math.radians(98.0))
        wav_a = rng.uniform(0.04, 0.10)
        wav_f = rng.uniform(0.5, 1.1)
        ph = rng.uniform(0, 6.28)
        bend = rng.uniform(-0.3, 0.3)
        width = rng.uniform(0.018, 0.04)
        dip_f = rng.uniform(1.0, 2.5)
        dip_ph = rng.uniform(0, 6.28)
        t = np.linspace(0.0, 1.0, npt)
        ang = th + bend * t ** 1.4
        rr = 0.074 + L * t
        side_c = wav_a * np.sin(t * wav_f * 2 * math.pi + ph) * t
        for k in range(per):
            lat = rng.normal(0.0, 0.45) * (0.006 + width * t ** 0.8)       # the ribbon widens
            jitter = rng.normal(0, 0.0015, npt) * t
            side = side_c + lat + jitter
            Lk = rng.uniform(0.9, 1.04)
            rk = 0.074 + (rr - 0.074) * Lk
            x = hc.x + rk * np.sin(ang) + side * np.cos(ang)
            y = hc.y + rk * np.cos(ang) - side * np.sin(ang)
            pts.append(np.stack([x, y, np.zeros(npt)], axis=1))
            radii.append(0.0004 * (1.0 - 0.55 * t))
            # on the surface, dipping a few millimetres under it along the ribbon
            dip = 0.0026 + 0.0016 * np.sin(t * dip_f * 2 * math.pi + dip_ph)
            offs.append(dip + 0.03 * np.exp(-t / 0.05) + rng.normal(0, 0.0004))
    P = np.concatenate(pts)
    R = np.concatenate(radii)
    hcv = bpy.data.hair_curves.new("BELL_pilot_hair_fan")
    hcv.add_curves([npt] * (n_clumps * per))
    hcv.position_data.foreach_set("vector", P.astype(np.float32).ravel())
    try:
        rad = hcv.attributes.get("radius") or hcv.attributes.new("radius", "FLOAT", "POINT")
        rad.data.foreach_set("value", R.astype(np.float32))
    except Exception as exc:  # noqa: BLE001
        print("FAN radius skipped:", exc)
    ob = bpy.data.objects.new("BELL_pilot_hair_fan", hcv)
    coll.objects.link(ob)
    ob.parent = carrier
    hcv.materials.append(blonde_hair_material("BELL_pilot_hair_fan"))
    DRAPE.update(fan=ob, fan_xy=P[:, :2].copy(), fan_off=np.concatenate(offs))


def drape_update(frame: float) -> None:
    import numpy as np

    cz = PM.get("carrier_z", {})
    fi = max(1, min(END + 1, int(round(frame))))
    carrier_z = cz.get(fi, FLOAT_LIFT)
    if "skirt" in DRAPE:
        xy = DRAPE["skirt_xy"]
        z = WATER_Z - carrier_z + water_height(frame, np.hypot(xy[:, 0], xy[:, 1])) + DRAPE["skirt_off"]
        co = np.zeros((len(z), 3), dtype=np.float32)
        co[:, :2] = xy
        co[:, 2] = z
        me = DRAPE["skirt"].data
        me.vertices.foreach_set("co", co.ravel())
        me.update()
    if "fan" in DRAPE:
        xy = DRAPE["fan_xy"]
        z = WATER_Z - carrier_z + water_height(frame, np.hypot(xy[:, 0], xy[:, 1])) + DRAPE["fan_off"]
        co = np.zeros((len(z), 3), dtype=np.float32)
        co[:, :2] = xy
        co[:, 2] = z
        hcv = DRAPE["fan"].data
        hcv.position_data.foreach_set("vector", co.ravel())
        try:
            hcv.update_tag()
        except AttributeError:
            pass


# --------------------------------------------------------------------------------------
# The bell
# --------------------------------------------------------------------------------------

BELL: Dict[str, object] = {}


def build_bell(coll):
    import opening_bell_model as BM
    bell = BM.build_bell(coll, scale=BELL_SCALE)
    BELL.update(bell)
    BELL["BM"] = BM
    root = bell["root"]
    root.location = (0.0, 0.0, BELL_Z)
    return bell


def animate_bell() -> None:
    BM = BELL["BM"]
    root = BELL["root"]
    rng = random.Random(8)
    for f in range(1, END + 2):
        t = (f - 1) / FPS
        # a slow regal drift; after the toll it rocks as it rings, damped
        rock_x, rock_y = 0.0, 0.0
        for f0, amp in ((TOLL1, 1.0), (TOLL2, 0.7)):
            age = (f - f0) / FPS
            if age > 0:
                env = math.exp(-age / 2.2) * (1 - math.exp(-age / 0.08))
                rock_x += amp * math.radians(1.6) * env * math.sin(2 * math.pi * age / 2.4)
                rock_y += amp * math.radians(0.7) * env * math.sin(2 * math.pi * age / 3.1 + 0.6)
        yaw = math.radians(lerp(-14.0, 0.0, smoother((f - 1) / (BELL_EYE - 1.0))))
        root.rotation_euler = (math.radians(BELL_TILT) + rock_x + math.radians(0.4) * math.sin(t * 0.4), rock_y + math.radians(0.5) * math.sin(t * 0.31), yaw)
        root.location = (0.0, 0.0, BELL_Z + 0.12 * math.sin(t * 0.45))
        root.keyframe_insert("rotation_euler", frame=f)
        root.keyframe_insert("location", frame=f)
        # the spine and censers swing a little behind the body
        sp = BELL["under"]["spine"]
        lag = 0.0
        for f0, amp in ((TOLL1, 1.0), (TOLL2, 0.7)):
            age = (f - f0) / FPS - 0.25
            if age > 0:
                lag += amp * math.radians(3.0) * math.exp(-age / 2.6) * math.sin(2 * math.pi * age / 2.9)
        sp.rotation_euler = (lag + math.radians(1.2) * math.sin(t * 0.5), math.radians(1.0) * math.sin(t * 0.37), 0.0)
        sp.keyframe_insert("rotation_euler", frame=f)
        for k, c in enumerate(BELL["under"]["censers"]):
            sw = math.radians(2.0) * math.sin(t * (0.55 + 0.07 * k) + k)
            for f0, amp in ((TOLL1, 1.0), (TOLL2, 0.7)):
                age = (f - f0) / FPS - 0.1 * k
                if age > 0:
                    sw += amp * math.radians(5.0) * math.exp(-age / 3.0) * math.sin(2 * math.pi * age / (2.2 + 0.3 * k))
            c["pivot"].rotation_euler = (sw, sw * 0.5 * (1 if k % 2 else -1), 0.0)
            c["pivot"].keyframe_insert("rotation_euler", frame=f)
        # shards orbit slowly
        for k, s in enumerate(BELL["shards"]):
            rate = math.radians(2.2 + 0.6 * k) * (1 if k % 2 == 0 else -1)
            o = s["orbit"]
            o.rotation_euler.z = s["phase"] + rate * t
            o.keyframe_insert("rotation_euler", index=2, frame=f)
    # censer smoke drifts
    sm = BELL["mats"]["smoke"].node_tree.nodes.get("time")
    if sm:
        key_socket(sm.outputs[0], [(1, 0.0), (END, 2.2)])
    # the eye: shut until the last shot, then the lids part (a hitch, then wide), the iris flares
    BM.set_eye_open(BELL, 0.0, frame=1)
    BM.set_eye_open(BELL, 0.0, frame=BELL_EYE)
    BM.set_eye_open(BELL, 0.18, frame=BELL_EYE + 3)
    BM.set_eye_open(BELL, 0.22, frame=BELL_EYE + 6)
    BM.set_eye_open(BELL, 1.06, frame=BELL_EYE_OPEN)
    BM.set_eye_open(BELL, 1.0, frame=BELL_EYE_OPEN + 5)
    eye_glow = BM.mat_value(BELL["mats"]["eye"], "glow")
    pupil = BM.mat_value(BELL["mats"]["eye"], "pupil")
    key_socket(eye_glow, [(1, 1.0), (BELL_EYE, 1.0), (BELL_EYE_OPEN, 3.2), (BELL_EYE_OPEN + 6, 2.4), (END, 2.6)])
    key_socket(pupil, [(1, 0.40), (BELL_EYE_OPEN - 2, 0.40), (BELL_EYE_OPEN + 4, 0.28), (END, 0.30)])
    # the shards and censers flare with each toll
    cg = BM.mat_value(BELL["mats"]["crystal"], "glow")
    keys = [(1, 1.2), (TOLL1, 1.2), (TOLL1 + 3, 3.2), (TOLL1 + 40, 1.5), (TOLL2, 1.5), (TOLL2 + 3, 3.6), (END, 2.6)]
    key_socket(cg, keys)
    ce = BM.mat_value(BELL["mats"]["censer_glow"], "glow")
    key_socket(ce, [(1, 4.0), (TOLL1, 4.0), (TOLL1 + 3, 7.0), (TOLL1 + 40, 4.5), (TOLL2, 4.5), (TOLL2 + 3, 7.5), (END, 5.0)])


def bell_point(local: Tuple[float, float, float], frame: int) -> Vector:
    """World position of a point given in the bell model's mouth-at-zero space."""
    bpy.context.scene.frame_set(frame)
    sp = BELL["space"]
    return sp.matrix_world @ Vector(local)


# --------------------------------------------------------------------------------------
# Cameras
# --------------------------------------------------------------------------------------


def eye_local() -> Tuple[float, float, float]:
    import opening_bell_model as BM
    return (0.0, -BM.outer_r(BM.EYE_Z), BM.EYE_Z)


def camera_plans() -> Dict[str, List[Tuple]]:
    """id: list of (frame, location, look-at, lens, focus distance or None, f-stop, roll deg)."""
    V = Vector
    head, eyes, hand = PM["eyes"], PM["eyes"], PM["hand_R"]
    hand_c = (PM["hand_R"] + PM["hand_R_tip"]) * 0.5
    chest = PM["chest"]
    bell_eye = bell_point(eye_local(), 300)
    bell_mid = bell_point((0.0, 0.0, 4.2), 270)
    face_up = V((eyes.x, eyes.y + 0.02, eyes.z))
    fd, hu = PM["face_dir"], PM["head_up"]
    return {
        # straight down from high under the bell: the perfect circle, a slow turn and settle
        "1A_mirror": [(1, V((0.15, 0.05, 11.2)), V((0.15, 0.05, 0.0)), 21.0, None, 8.0, 8.0),
                      (46, V((0.12, 0.04, 10.4)), V((0.12, 0.04, 0.0)), 21.0, None, 8.0, 2.0)],
        # low, nearly at the water, along her profile from beside her head
        "1B_profile": [(47, V((eyes.x + 1.0, eyes.y + 0.10, WATER_Z + 0.46)), V((eyes.x, eyes.y - 0.04, eyes.z - 0.02)), 85.0, None, 2.4, 0.0),
                       (83, V((eyes.x + 0.92, eyes.y + 0.09, WATER_Z + 0.44)), V((eyes.x, eyes.y - 0.04, eyes.z - 0.02)), 85.0, None, 2.4, 0.0)],
        # straight down on her open right hand; the black mirror round it holds the bell's mouth
        "1C_hand": [(84, V((hand_c.x + 0.05, hand_c.y - 0.05, hand_c.z + 0.95)), V((hand_c.x + 0.02, hand_c.y, hand_c.z)), 40.0, None, 2.8, -30.0),
                    (123, V((hand_c.x + 0.04, hand_c.y - 0.04, hand_c.z + 0.82)), V((hand_c.x + 0.02, hand_c.y, hand_c.z)), 40.0, None, 2.8, -26.0)],
        # the toll, from above: the rings go out across the whole pool
        "2A_toll": [(124, V((0.2, -0.3, 6.6)), V((0.2, -0.05, 0.0)), 24.0, None, 6.0, 4.0),
                    (170, V((0.2, -0.3, 6.1)), V((0.2, -0.05, 0.0)), 24.0, None, 6.0, 3.0)],
        # her face from straight above: the eyes open into the lens (the bell's point of view)
        "2B_eyes": [(171, eyes + fd * 0.60 + hu * 0.01, eyes - hu * 0.018, 80.0, None, 2.8, 0.0),
                    (206, eyes + fd * 0.50 + hu * 0.008, eyes - hu * 0.016, 80.0, None, 2.8, 0.0)],
        # the crane: from over her, rising and pulling back past a pier, tilting up to the bell
        "3A_ascent": [(207, V((chest.x + 0.35, chest.y - 0.55, 1.45)), V((chest.x, chest.y + 0.25, 0.0)), 24.0, None, 4.0, 0.0),
                      (235, V((-1.5, -6.0, 3.6)), V((0.0, 0.0, 3.0)), 22.0, None, 4.0, 0.0),
                      (262, V((-5.5, -11.5, 6.0)), V((0.0, 0.0, 15.0)), 20.0, None, 4.0, 0.0),
                      (288, V((-7.6, -14.0, 7.2)), bell_mid + V((0, 0, 1.5)), 20.0, None, 4.0, 0.0)],
        # far down the south arm, low: the eye opens; the Well burns through the rose behind
        "3B_eye": [(289, V((0.8, -21.5, 1.6)), bell_eye + V((0.0, 1.0, 6.2)), 30.0, (bell_eye - V((0.8, -21.5, 1.6))).length, 5.6, 0.0),
                   (329, V((0.7, -20.6, 1.7)), bell_eye + V((0.0, 1.0, 3.6)), 42.0, (bell_eye - V((0.7, -20.6, 1.7))).length, 5.6, 0.0)],
    }


def catmull(pts, t: float):
    """Catmull-Rom through a list of Vectors/floats at parameter t in [0, len-1]."""
    n = len(pts)
    i = min(int(t), n - 2)
    u = t - i
    p0 = pts[max(i - 1, 0)]
    p1, p2 = pts[i], pts[i + 1]
    p3 = pts[min(i + 2, n - 1)]
    return 0.5 * ((2 * p1) + (-p0 + p2) * u + (2 * p0 - 5 * p1 + 4 * p2 - p3) * u * u + (-p0 + 3 * p1 - 3 * p2 + p3) * u * u * u)


def sample_plan(plan, frame: float):
    if frame <= plan[0][0]:
        return plan[0][1:]
    if frame >= plan[-1][0]:
        return plan[-1][1:]
    frames = [p[0] for p in plan]
    lo, hi = frames[0], frames[-1]
    # ease the whole move (cranes and drifts start and land softly)
    if len(plan) > 2:
        g = smooth((frame - lo) / (hi - lo)) * 0.7 + 0.3 * (frame - lo) / (hi - lo)
        tf = lo + g * (hi - lo)
        k = 0
        while k < len(frames) - 2 and tf > frames[k + 1]:
            k += 1
        u = k + (tf - frames[k]) / (frames[k + 1] - frames[k])
        loc = catmull([p[1] for p in plan], u)
        look = catmull([p[2] for p in plan], u)
        a, b = plan[k], plan[k + 1]
        w = u - k
    else:
        a, b = plan[0], plan[1]
        w = smooth((frame - lo) / (hi - lo)) * 0.6 + 0.4 * (frame - lo) / (hi - lo)
        loc = a[1].lerp(b[1], w)
        look = a[2].lerp(b[2], w)
    lens = lerp(a[3], b[3], w)
    fd = None if a[4] is None else lerp(a[4], b[4], w)
    return loc, look, lens, fd, lerp(a[5], b[5], w), lerp(a[6], b[6], w)


def build_cameras(coll) -> Dict[str, object]:
    sc = bpy.context.scene
    cams = {}
    plans = camera_plans()
    rng = random.Random(9)
    for name, lo, hi in SHOTS:
        data = bpy.data.cameras.new(f"cam_{name}")
        data.sensor_width = 36.0
        data.clip_start = 0.02
        data.clip_end = 600.0
        data.dof.use_dof = True
        cam = bpy.data.objects.new(f"CAM_{name}", data)
        coll.objects.link(cam)
        cams[name] = cam
        plan = plans[name]
        ph = [rng.uniform(0, 6.28) for _ in range(6)]
        for f in range(lo - 1, hi + 2):
            loc, look, lens, fdist, fstop, roll = sample_plan(plan, f)
            tt = f / FPS
            dist = (loc - look).length
            drift = Vector((math.sin(tt * 0.7 + ph[0]), math.sin(tt * 0.53 + ph[1]), math.sin(tt * 0.61 + ph[2]))) * 0.003 * dist ** 0.5
            # the toll shakes the air: a short, decaying tremor on the cameras that see it
            for f0, amp in ((TOLL1, 1.0), (TOLL2, 0.7)):
                age = (f - f0) / FPS
                if 0 < age < 1.5 and name in ("2A_toll", "3B_eye"):
                    k = amp * math.exp(-age / 0.35) * 0.012 * dist ** 0.5
                    drift += Vector((math.sin(age * 71.0 + ph[3]), math.sin(age * 63.0 + ph[4]), math.sin(age * 57.0 + ph[5]))) * k
            cam.location = loc + drift
            fwd = (look - loc).normalized()
            qz = fwd.to_track_quat("-Z", "Y") if abs(fwd.z) < 0.995 else _track_up(fwd, Vector((0, 1, 0)))
            qy = _track_up(fwd, Vector((0, 1, 0)))
            q = qz.slerp(qy, smooth((-fwd.z - 0.6) / 0.3))
            rot = q.to_matrix().to_4x4() @ Matrix.Rotation(math.radians(roll), 4, "Z")
            cam.rotation_euler = rot.to_euler()
            cam.keyframe_insert("location", frame=f)
            cam.keyframe_insert("rotation_euler", frame=f)
            data.lens = lens
            data.keyframe_insert("lens", frame=f)
            data.dof.aperture_fstop = fstop
            data.dof.keyframe_insert("aperture_fstop", frame=f)
            data.dof.focus_distance = fdist if fdist is not None else dist
            data.dof.keyframe_insert("focus_distance", frame=f)
        m = sc.timeline_markers.new(name, frame=lo)
        m.camera = cam
    sc.camera = cams[SHOTS[0][0]]
    return cams


def _track_up(fwd: Vector, up: Vector):
    """A camera orientation looking along fwd with the image's up toward `up`."""
    z = -fwd.normalized()
    x = up.cross(z).normalized()
    y = z.cross(x)
    m = Matrix((x, y, z)).transposed()
    return m.to_quaternion()


# --------------------------------------------------------------------------------------
# Lights
# --------------------------------------------------------------------------------------


def add_light(coll, name, kind, loc, energy, colour, size=1.0, target=None, shadow=True, spot=None, volume=0.0, blend=0.3):
    data = bpy.data.lights.new(name, kind)
    data.energy = energy
    data.color = colour
    data.use_shadow = shadow
    if kind == "AREA":
        data.size = size
    else:
        data.shadow_soft_size = size
    if kind == "SPOT" and spot is not None:
        data.spot_size = math.radians(spot)
        data.spot_blend = blend
    data.volume_factor = volume
    obj = bpy.data.objects.new(name, data)
    coll.objects.link(obj)
    obj.location = loc
    if target is not None:
        obj.rotation_euler = (Vector(target) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()
    return obj


def build_lights(coll) -> Dict[str, object]:
    L = {}
    cold = (1.0, 0.86, 0.66)          # warm daylight (the name is historical)
    # Shafts of cold light through the clerestory, falling across the pool (and her)
    L["shaft1"] = add_light(coll, "shaft_main", "SPOT", (-24.0, 6.0, 27.0), 330000.0, cold, size=0.4, target=(0.2, 0.25, 0.0), spot=11.0, volume=7.0, blend=0.35)
    L["shaft2"] = add_light(coll, "shaft_b", "SPOT", (8.0, -26.0, 27.0), 200000.0, cold, size=0.4, target=(-1.4, 2.6, 0.0), spot=5.0, volume=7.0, blend=0.3)
    L["shaft3"] = add_light(coll, "shaft_c", "SPOT", (26.0, 7.0, 27.0), 150000.0, cold, size=0.4, target=(8.5, 4.0, 0.0), spot=6.0, volume=7.0, blend=0.3)
    # The Well's violet light pouring down the lantern from the oculus: the bell's crown and back
    L["oculus"] = add_light(coll, "oculus_well", "SPOT", (0.0, 1.0, OCULUS_Z + 4.0), 120000.0, (1.0, 0.9, 0.75), size=2.5, target=(0.0, 0.0, 20.0), spot=22.0, volume=0.35, blend=0.6)
    # Moonlight through the lantern lancets: cold rims on the bell
    L["lancet1"] = add_light(coll, "lancet_rim_l", "AREA", (-9.5, 4.5, 46.0), 40000.0, cold, size=6.0, target=(0.0, 0.0, 24.0))
    L["lancet2"] = add_light(coll, "lancet_rim_r", "AREA", (9.0, 6.0, 44.0), 30000.0, cold, size=6.0, target=(0.0, 0.0, 24.0))
    # the Well through the broken rose window behind the bell: violet on the crown and spires
    L["rose"] = add_light(coll, "rose_well", "SPOT", (0.0, 14.5, ROSE_Z), 200000.0, (1.0, 0.84, 0.62), size=3.0, target=(0.0, 0.0, 24.0), spot=40.0, volume=0.5, blend=0.5)
    # Candles: a few low violet-white points round the curb
    for k in range(6):
        a = 2 * math.pi * (k + 0.5) / 6
        L[f"candle{k}"] = add_light(coll, f"candle{k}", "POINT", (4.82 * math.cos(a), 4.82 * math.sin(a), 0.55), 14.0, (1.0, 0.66, 0.34), size=0.3, shadow=False)
    # Soft cold top fill over her, for the close-ups only (light-linked)
    L["face"] = add_light(coll, "face_fill", "AREA", (0.6, -0.4, 4.0), 90.0, cold, size=2.5, target=(0.0, 0.3, 0.0), shadow=False)
    # The bell: a cold key from the camera side, a violet under-glow from the censers
    L["bell_key"] = add_light(coll, "bell_key", "AREA", (-10.0, -26.0, 12.0), 9000.0, cold, size=10.0, target=(0.0, 0.0, BELL_Z), shadow=False)
    L["bell_under"] = add_light(coll, "bell_under", "POINT", (0.0, 0.0, BELL_MOUTH_Z + 2.5), 7000.0, (1.0, 0.80, 0.50), size=2.0, shadow=False)
    # Daylight: a low sun from the north-west, through the rose window, the lantern's broken
    # lancets and every gap in the arms; it draws shafts in the haze
    sun = bpy.data.lights.new("sun", "SUN")
    sun.energy = 8.0
    sun.color = (1.0, 0.88, 0.70)
    sun.angle = math.radians(0.8)
    sun.volume_factor = 1.0
    so = bpy.data.objects.new("sun", sun)
    coll.objects.link(so)
    so.rotation_euler = Vector((0.30, -0.55, -0.78)).to_track_quat("-Z", "Y").to_euler()
    L["sun"] = so
    # Bounce and fill: soft, shadowless, diffuse only (no specular, so the mirror pool and the
    # iron bell never show them). Light off the floor into the vaults, and sky light from above.
    def fill(name, loc, target, energy, size, col=(1.0, 0.92, 0.82)):
        ob = add_light(coll, name, "AREA", loc, energy, col, size=size, target=target, shadow=False)
        ob.data.specular_factor = 0.0
        L[name] = ob
        return ob
    fill("fill_floor_bounce", (0.0, 0.0, 0.6), (0.0, 0.0, 40.0), 2400.0, 34.0)
    fill("fill_vault", (0.0, 0.0, 54.0), (0.0, 0.0, 0.0), 1800.0, 22.0, (0.72, 0.80, 1.0))
    for k in range(4):
        a = k * math.pi / 2
        c = Vector((math.sin(a), -math.cos(a), 0.0))
        fill(f"fill_arm{k}", tuple(c * 30.0 + Vector((0, 0, 14.0))), tuple(c * 6.0 + Vector((0, 0, 10.0))), 1000.0, 18.0, (0.75, 0.83, 1.0))
    return L


def censer_lights(coll) -> List[object]:
    out = []
    for k, c in enumerate(BELL["under"]["censers"]):
        ob = add_light(coll, f"censer_light{k}", "POINT", (0, 0, 0), 700.0, (1.0, 0.78, 0.45), size=0.5, shadow=False)
        ob.parent = c["core"]
        ob.location = (0, 0, 0)
        out.append(ob)
    return out


def eye_light(coll):
    ob = add_light(coll, "bell_eye_light", "POINT", (0, 0, 0), 0.0, (1.0, 0.82, 0.50), size=0.8, shadow=False)
    ob.parent = BELL["eye"]["pivot"]
    ob.location = (0.0, -1.6, 0.0)
    for f, e in ((1, 0.0), (BELL_EYE, 0.0), (BELL_EYE_OPEN, 30000.0), (BELL_EYE_OPEN + 6, 22000.0), (END, 24000.0)):
        ob.data.energy = e
        ob.data.keyframe_insert("energy", frame=f)
    return ob


def link_lights(L, receivers_pilot, receivers_bell) -> None:
    """Cheat lights touch only their subjects (the water would mirror their shapes)."""
    cp = bpy.data.collections.new("LitPilot")
    for o in receivers_pilot:
        cp.objects.link(o)
    cb = bpy.data.collections.new("LitBell")
    for o in receivers_bell:
        cb.objects.link(o)
    for key, coll in (("face", cp), ("bell_key", cb), ("bell_under", cb), ("lancet1", cb), ("lancet2", cb), ("rose", cb), ("oculus", cb)):
        try:
            L[key].light_linking.receiver_collection = coll
        except AttributeError:
            L[key].data.specular_factor = 0.0


def key_lights(L) -> None:
    # the toll brightens the shafts a touch (the haze stirs); the face fill grows for the eyes
    for key, keys in (("face", ((1, 70.0), (HER_EYES - 6, 70.0), (HER_EYES + 6, 110.0))),):
        for f, e in keys:
            L[key].data.energy = e
            L[key].data.keyframe_insert("energy", frame=f)


# --------------------------------------------------------------------------------------
# Render setup and compositor
# --------------------------------------------------------------------------------------


def set_corneas(visible: bool) -> None:
    """EEVEE renders the pilot's blended glass corneas black; the animatic hides them, Cycles keeps them."""
    for o in bpy.data.objects:
        if o.name.startswith("PILOT_bell_eye") and "cornea" in o.name:
            o.hide_render = not visible


def setup_render(res: int, samples: Optional[int]) -> None:
    sc = bpy.context.scene
    set_corneas(False)
    sc.render.engine = "BLENDER_EEVEE"
    sc.render.resolution_x, sc.render.resolution_y = 1280, 720
    sc.render.resolution_percentage = res
    sc.render.fps = FPS
    sc.frame_start, sc.frame_end = 1, END
    sc.render.film_transparent = False
    sc.render.image_settings.file_format = "PNG"
    sc.render.image_settings.color_mode = "RGB"
    ee = sc.eevee
    ee.taa_render_samples = samples or 16
    ee.use_shadows = True
    ee.shadow_ray_count = 1
    ee.shadow_step_count = 6
    ee.use_raytracing = True
    try:
        ee.ray_tracing_options.resolution_scale = "2"
    except Exception:  # noqa: BLE001
        pass
    ee.use_volumetric_shadows = True
    ee.volumetric_shadow_samples = 4
    ee.volumetric_tile_size = "8"
    ee.volumetric_samples = 40
    ee.volumetric_start = 0.1
    ee.volumetric_end = 160.0
    ee.volumetric_sample_distribution = 0.85
    sc.view_settings.view_transform = "AgX"
    for look_name in ("AgX - Medium High Contrast", "Medium High Contrast"):
        try:
            sc.view_settings.look = look_name
            break
        except TypeError:
            continue
    sc.view_settings.exposure = -0.3
    sc.render.use_motion_blur = False
    build_compositor()


def grain_image(size: int = 1024, seed: int = 7):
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
    glare.inputs["Threshold"].default_value = 0.8
    glare.inputs["Strength"].default_value = 0.55
    glare.inputs["Size"].default_value = 0.65
    nb.link(rl.outputs["Image"], glare.inputs["Image"])
    lens = nb.node("CompositorNodeLensdist")
    lens.inputs["Dispersion"].default_value = 0.008
    lens.inputs["Distortion"].default_value = -0.004
    nb.link(glare.outputs[0], lens.inputs["Image"])
    image = lens.outputs[0]
    mask = nb.node("CompositorNodeEllipseMask")
    mask.inputs["Size"].default_value = (0.95, 0.82)
    blur = nb.node("CompositorNodeBlur")
    blur.inputs["Size"].default_value = (200, 200)
    nb.link(mask.outputs[0], blur.inputs["Image"])
    vig = nb.maprange(blur.outputs[0], 0.0, 1.0, 0.45, 1.0)
    grey = nb.node("CompositorNodeCombineColor")
    for i in range(3):
        nb.put(grey.inputs[i], vig)
    grey.inputs[3].default_value = 1.0
    image = nb.mix(1.0, image, grey.outputs[0], blend="MULTIPLY")
    plate = nb.node("CompositorNodeImage")
    plate.image = grain_image()
    move = nb.node("CompositorNodeTranslate", name="GrainOffset")
    move.inputs["Extension X"].default_value = "Repeat"
    move.inputs["Extension Y"].default_value = "Repeat"
    nb.link(plate.outputs[0], move.inputs["Image"])
    rng = random.Random(11)
    for frame in range(1, END + 1):
        move.inputs["X"].default_value = rng.uniform(0, 1024)
        move.inputs["Y"].default_value = rng.uniform(0, 1024)
        move.inputs["X"].keyframe_insert("default_value", frame=frame)
        move.inputs["Y"].keyframe_insert("default_value", frame=frame)
    grain = nb.mix(0.08, (0.5, 0.5, 0.5, 1.0), move.outputs[0])
    image = nb.mix(1.0, image, grain, blend="OVERLAY")
    nb.link(image, out.inputs[0])


# --------------------------------------------------------------------------------------
# Build
# --------------------------------------------------------------------------------------


def clear_scene() -> None:
    for ob in list(bpy.data.objects):
        bpy.data.objects.remove(ob)
    for coll in list(bpy.data.collections):
        bpy.data.collections.remove(coll)
    bpy.app.handlers.frame_change_pre.clear()


def build_scene(res: int = 100, samples: Optional[int] = None) -> Dict[str, object]:
    t0 = time.time()
    sys.path.insert(0, str(CINE_DIR))
    clear_scene()
    sc = bpy.context.scene
    colls = {}
    for name in ("Set", "Pool", "Bell", "Pilot", "Lights", "Cameras", "FX"):
        c = bpy.data.collections.new(name)
        sc.collection.children.link(c)
        colls[name] = c
    mats = {
        "stone": stone_material("stone", (0.50, 0.38, 0.22), blocks=(0.9, 0.45), dark=0.72, mortar=0.008, ao=2.0),
        "stone_dark": stone_material("stone_dark", (0.05, 0.05, 0.05)),
        "floor": stone_material("floor", (0.44, 0.33, 0.19), blocks=(1.3, 0.85), rough=0.5, dark=0.62, mortar=0.022, ao=0.8),
        "curb": stone_material("curb", (0.46, 0.35, 0.21), blocks=(0.95, 0.6), rough=0.45, dark=0.6, mortar=0.006, ao=0.25, grime_z=0.02),
        "water": water_material(),
        "murk": murk_material(),
        "wax": stone_material("wax", (0.82, 0.78, 0.68), rough=0.6, dark=0.95),
        "flame": emissive("flame", (1.0, 0.62, 0.26), 30.0),
        "glass": emissive("lancet_glass", (1.0, 0.93, 0.80), 4.0),
    }
    build_world()
    build_well(colls["FX"])
    build_haze(colls["FX"])
    build_cathedral(colls["Set"], mats)
    build_candles(colls["Set"], mats)
    print(f"BUILD set {time.time() - t0:.1f}s")
    build_pool(colls["Pool"], mats)
    bell = build_bell(colls["Bell"])
    animate_bell()
    print(f"BUILD bell {time.time() - t0:.1f}s")
    rig = load_pilot(colls["Pilot"])
    carrier = pose_pilot(rig, colls["Pilot"])
    sc.frame_set(1)
    pilot_points(rig)
    dress_pilot(rig, colls["Pilot"])
    animate_pilot(rig, carrier)
    build_skirt(carrier, colls["Pilot"])
    build_hair_fan(carrier, colls["Pilot"])
    try:
        pd = bpy.data.lightprobes.new("crossing_probe", "SPHERE")
        pd.influence_distance = 45.0
        po = bpy.data.objects.new("CrossingProbe", pd)
        colls["FX"].objects.link(po)
        po.location = (0.0, 0.0, 14.0)
    except Exception as exc:  # noqa: BLE001
        print("SPHERE PROBE skipped:", exc)
    print(f"BUILD pilot {time.time() - t0:.1f}s")
    L = build_lights(colls["Lights"])
    censer_lights(colls["Lights"])
    eye_light(colls["Lights"])
    key_lights(L)
    pilot_meshes = [o for o in rig.children_recursive if o.type in ("MESH", "CURVES")] + [DRAPE[k] for k in ("skirt", "fan") if k in DRAPE]
    bell_objs = [o for o in colls["Bell"].all_objects if o.type in ("MESH", "CURVE")]
    link_lights(L, pilot_meshes, bell_objs)
    cams = build_cameras(colls["Cameras"])
    bpy.app.handlers.frame_change_pre.append(pool_handler)
    setup_render(res, samples)
    sc.frame_set(1)
    print(f"BUILD done {time.time() - t0:.1f}s")
    return {"cams": cams, "pilot": rig, "bell": bell}


def render_frame(path: Path, frame: int, cams=None) -> float:
    sc = bpy.context.scene
    sc.frame_set(frame)
    if cams:
        sc.camera = cams[shot_of(frame)]
    path.parent.mkdir(parents=True, exist_ok=True)
    sc.render.filepath = str(path)
    t = time.time()
    bpy.ops.render.render(write_still=True)
    return time.time() - t


# --------------------------------------------------------------------------------------
# Clipping check: her body against itself (arms and hands vs torso) and the bell vs set
# --------------------------------------------------------------------------------------


def check_clipping(out: Path, rig) -> None:
    import json
    from mathutils.bvhtree import BVHTree

    sc = bpy.context.scene
    report = {}
    meshes = [o for o in rig.children_recursive if o.type == "MESH" and not o.hide_render]
    body = max(meshes, key=lambda o: len(o.data.vertices)) if meshes else None
    bell_objs = [o for o in BELL["root"].children_recursive if o.type == "MESH" and "smoke" not in o.name]
    set_objs = [bpy.data.objects[n] for n in ("Arches", "Lantern", "Vault", "LanternLedge") if n in bpy.data.objects]
    piers = [o for o in bpy.data.objects if o.name.startswith("Pier")]

    def tree(objs):
        dg = bpy.context.evaluated_depsgraph_get()
        vs, fs = [], []
        for o in objs:
            ev = o.evaluated_get(dg)
            me = ev.to_mesh()
            mw = o.matrix_world
            b = len(vs)
            vs.extend(mw @ v.co for v in me.vertices)
            fs.extend([b + i for i in p.vertices] for p in me.polygons)
            ev.to_mesh_clear()
        return BVHTree.FromPolygons(vs, fs) if fs else None

    for f in (1, 60, 130, 150, 180, 240, 300, 329):
        sc.frame_set(f)
        entry = {}
        if body is not None:
            # body vs the curb and basin: she must stay clear of the pool's edges
            bt = tree([body])
            ct = tree([bpy.data.objects["PoolCurb"], bpy.data.objects["PoolBasin"]])
            entry["pilot_vs_pool_edge"] = len(bt.overlap(ct)) if bt and ct else 0
        bt = tree(bell_objs)
        st = tree(set_objs + piers)
        entry["bell_vs_cathedral"] = len(bt.overlap(st)) if bt and st else 0
        # the bell's lowest point above the water
        zmin = min((o.matrix_world @ Vector(c)).z for o in bell_objs for c in o.bound_box)
        entry["bell_lowest_z"] = round(zmin, 2)
        report[f] = entry
        print("CHECK", f, entry)
    out.mkdir(parents=True, exist_ok=True)
    (out / "check.json").write_text(json.dumps(report, indent=1))


# --------------------------------------------------------------------------------------
# Sound: the score's Seer section and a synthesised bell
# --------------------------------------------------------------------------------------

AUDIO_RATE = 48000


def synth_bell(rate: int, dur: float, seed: int, prime: float = 146.83) -> "np.ndarray":
    """A great bell, struck: inharmonic partials (hum, prime, tierce, quint, nominal and the
    upper clang), each a slightly beating doublet with its own long decay, a strike transient,
    and stereo spread. Tuned to D (the section's drone): hum D2, prime D3, minor-third tierce."""
    import numpy as np

    rng = np.random.default_rng(seed)
    n = int(dur * rate)
    t = np.arange(n) / rate
    # (ratio to the prime, amplitude, decay seconds, beat Hz)
    partials = [
        (0.25, 0.20, 11.0, 0.10),    # a sub hum for the size (D1)
        (0.5, 0.62, 10.0, 0.32),     # hum
        (1.0, 0.50, 7.0, 0.55),      # prime (strike note)
        (1.189, 0.46, 5.4, 0.8),     # tierce: the minor third that makes a bell a bell
        (1.5, 0.20, 3.6, 0.9),       # quint
        (2.0, 0.55, 4.4, 1.1),       # nominal
        (2.51, 0.26, 2.8, 1.4),      # superquint
        (2.66, 0.18, 2.4, 1.2),
        (3.01, 0.16, 1.9, 1.7),
        (3.36, 0.12, 1.5, 2.0),
        (4.02, 0.14, 1.2, 2.2),
        (4.48, 0.08, 0.9, 2.6),
        (5.33, 0.07, 0.7, 3.0),
        (6.12, 0.05, 0.5, 3.4),
        (7.4, 0.035, 0.35, 4.0),
    ]
    out = np.zeros((n, 2), dtype=np.float64)
    attack = 1.0 - np.exp(-t / 0.0015)
    for ratio, amp, decay, beat in partials:
        f = prime * ratio
        env = attack * np.exp(-t / decay)
        for ch in range(2):
            p1, p2 = rng.uniform(0, 2 * np.pi, 2)
            d = beat * (0.5 + 0.1 * ch)
            sig = 0.5 * (np.sin(2 * np.pi * (f - d / 2) * t + p1) + np.sin(2 * np.pi * (f + d / 2) * t + p2))
            pan = 0.5 + 0.18 * (ratio % 1.0 - 0.5) * (1 if ch else -1)
            out[:, ch] += amp * env * sig * (0.75 + 0.5 * pan)
    # strike: a short metallic knock (band-limited noise) and a low thump
    k = int(0.06 * rate)
    noise = rng.normal(0, 1, (k, 2))
    spec = np.fft.rfft(noise, axis=0)
    fr = np.fft.rfftfreq(k, 1 / rate)
    band = np.exp(-((np.log(np.maximum(fr, 1.0)) - np.log(1800.0)) / 0.6) ** 2)
    knock = np.fft.irfft(spec * band[:, None], n=k, axis=0)
    knock /= np.abs(knock).max() + 1e-9
    knock *= np.exp(-np.arange(k) / (0.012 * rate))[:, None]
    out[:k] += 0.30 * knock
    th = int(0.35 * rate)
    tt = np.arange(th) / rate
    out[:th] += (0.35 * np.sin(2 * np.pi * (55.0 - 15.0 * tt / 0.35) * tt) * np.exp(-tt / 0.09))[:, None]
    return out


def cathedral_reverb(x, rate: int, rt60: float = 6.5, seed: int = 4, wet: float = 0.55):
    """Convolve with a synthetic stone-hall impulse: decorrelated noise per channel, with the
    highs dying faster than the lows."""
    import numpy as np

    rng = np.random.default_rng(seed)
    n = int(rt60 * 1.1 * rate)
    t = np.arange(n) / rate
    ir = np.zeros((n, 2))
    for ch in range(2):
        lo = rng.normal(0, 1, n)
        hi = rng.normal(0, 1, n)
        # split bands with a crude FFT low pass
        L = np.fft.rfft(lo)
        f = np.fft.rfftfreq(n, 1 / rate)
        L *= 1.0 / (1.0 + (f / 700.0) ** 2)
        lo = np.fft.irfft(L, n=n)
        H = np.fft.rfft(hi)
        H *= (f / 700.0) ** 2 / (1.0 + (f / 700.0) ** 2) / (1.0 + (f / 6000.0) ** 2)
        hi = np.fft.irfft(H, n=n)
        ir[:, ch] = lo / (np.abs(lo).max() + 1e-9) * np.exp(-6.9 * t / rt60) + 0.6 * hi / (np.abs(hi).max() + 1e-9) * np.exp(-6.9 * t / (rt60 * 0.4))
        ir[: int(0.025 * rate), ch] *= np.linspace(0, 1, int(0.025 * rate))
    ir /= np.sqrt((ir ** 2).sum(0, keepdims=True)) + 1e-9
    m = len(x) + n
    size = 1 << (m - 1).bit_length()
    y = np.zeros((len(x), 2))
    for ch in range(2):
        Y = np.fft.rfft(x[:, ch], size) * np.fft.rfft(ir[:, ch], size)
        y[:, ch] = np.fft.irfft(Y, size)[: len(x)]
    return (1 - wet) * x + wet * y * 3.0


def sound_bed(path: Path) -> Path:
    import aud
    import numpy as np

    total = END / FPS
    n = int(round(total * AUDIO_RATE))
    score = aud.Sound(str(SCORE)).resample(AUDIO_RATE, True).rechannel(aud.CHANNELS_STEREO).data().astype(np.float64)
    a = int(round(SCORE_IN * AUDIO_RATE))
    music = score[a:a + n]
    if len(music) < n:
        music = np.pad(music, ((0, n - len(music)), (0, 0)))
    bell = np.zeros((n, 2))
    for f0, amp, seed in ((TOLL1, 1.0, 1), (TOLL2, 0.78, 2)):
        start = int(round((f0 - 1) / FPS * AUDIO_RATE))
        s = synth_bell(AUDIO_RATE, total - start / AUDIO_RATE + 0.01, seed)
        m = min(len(s), n - start)
        bell[start:start + m] += amp * s[:m]
    bell = cathedral_reverb(bell, AUDIO_RATE)
    bell *= 0.36 / (np.abs(bell).max() + 1e-9)
    # duck the music a touch under each strike so the toll speaks
    duck = np.ones(n)
    tt = np.arange(n) / AUDIO_RATE
    for f0 in (TOLL1, TOLL2):
        t0 = (f0 - 1) / FPS
        age = tt - t0
        duck *= 1.0 - 0.35 * np.where(age > 0, np.exp(-age / 1.8), 0.0) * np.where(age > -0.05, 1.0, 0.0)
    mix = music * 0.82 * duck[:, None] + bell
    # gentle 6 ms fade at both ends to avoid clicks; the cut itself stays hard
    fade = int(0.006 * AUDIO_RATE)
    mix[:fade] *= np.linspace(0, 1, fade)[:, None]
    mix[-fade:] *= np.linspace(1, 0, fade)[:, None]
    peak = float(np.abs(mix).max()) or 1.0
    mix *= 10 ** (-1.0 / 20.0) / peak
    path.parent.mkdir(parents=True, exist_ok=True)
    final = aud.Sound.buffer(mix.astype(np.float32), AUDIO_RATE)
    final.write(str(path), rate=AUDIO_RATE, channels=aud.CHANNELS_STEREO, format=aud.FORMAT_S16, container=aud.CONTAINER_WAV, codec=aud.CODEC_PCM)
    # the bell alone, for the mixer
    alone = aud.Sound.buffer((bell * 10 ** (-1.0 / 20.0) / (np.abs(bell).max() + 1e-9)).astype(np.float32), AUDIO_RATE)
    alone.write(str(path.with_name("bell_tolls_only.wav")), rate=AUDIO_RATE, channels=aud.CHANNELS_STEREO, format=aud.FORMAT_S16, container=aud.CONTAINER_WAV, codec=aud.CODEC_PCM)
    print(f"AUDIO {path}")
    return path


def encode(frames_dir: Path, audio: Path, target: Path, share: bool) -> None:
    sc = bpy.data.scenes.new(f"encode_{target.stem}")
    sc.render.fps = FPS
    sc.frame_start, sc.frame_end = 1, END
    sc.render.resolution_x, sc.render.resolution_y = (1280, 720) if share else (1920, 1080)
    sc.render.resolution_percentage = 100
    sc.view_settings.view_transform = "Standard"
    se = sc.sequence_editor_create()
    files = sorted(frames_dir.glob("*.png"))
    if len(files) < END:
        raise SystemExit(f"{frames_dir} has {len(files)} frames, expected {END}")
    strips = se.strips
    img = strips.new_image("picture", str(files[0]), 1, 1)
    for f in files[1:END]:
        img.elements.append(f.name)
    img.transform.filter = "BILINEAR"
    target_w = 1280 if share else 1920
    img.transform.scale_x = img.transform.scale_y = target_w / 1280
    strips.new_sound("bed", str(audio), 2, 1)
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
    ff.audio_bitrate = 128 if share else 320
    ff.audio_channels = "STEREO"
    ff.audio_mixrate = AUDIO_RATE
    r.use_sequencer = True
    r.use_compositing = False
    target.parent.mkdir(parents=True, exist_ok=True)
    r.filepath = str(target)
    t = time.time()
    bpy.ops.render.render(animation=True, scene=sc.name)
    for candidate in sorted(target.parent.glob(target.stem + "*")):
        if candidate != target and candidate.suffix == ".mp4":
            candidate.rename(target)
    print(f"ENCODED {target} {time.time() - t:.0f}s")


def encode_all(out: Path, frames_dir: Path) -> None:
    audio = sound_bed(out / "audio" / "bell_seer_bed.wav")
    frames = frames_dir / "frames"
    encode(frames, audio, out / "bell_seer_layout_review_1080p.mp4", share=False)
    encode(frames, audio, out / "bell_seer_layout_share_720p.mp4", share=True)


def make_sheets(out: Path, frames_dir: Path) -> None:
    from PIL import Image, ImageDraw

    frames = frames_dir / "frames"
    picks = []
    for name, lo, hi in SHOTS:
        for f in (lo + (hi - lo) // 6, (lo + hi) // 2, hi - (hi - lo) // 8):
            picks.append((name, f))
    cols, tw, th = 6, 320, 180
    rows = math.ceil(len(picks) / cols)
    sheet = Image.new("RGB", (cols * tw, rows * (th + 18)), (10, 8, 14))
    d = ImageDraw.Draw(sheet)
    for i, (name, f) in enumerate(picks):
        p = frames / f"{f:04d}.png"
        if not p.exists():
            continue
        im = Image.open(p).convert("RGB").resize((tw, th))
        x, y = (i % cols) * tw, (i // cols) * (th + 18)
        sheet.paste(im, (x, y + 18))
        d.text((x + 4, y + 3), f"{name}  f{f}", fill=(200, 190, 220))
    out.mkdir(parents=True, exist_ok=True)
    sheet.save(out / "bell_layout_contact.jpg", quality=90)
    print("SHEET", out / "bell_layout_contact.jpg")


# --------------------------------------------------------------------------------------
# Modes
# --------------------------------------------------------------------------------------


def render_cycles_stills(out: Path, samples: Optional[int], cams, frames=None) -> None:
    sc = bpy.context.scene
    sc.render.engine = "CYCLES"
    set_corneas(True)
    # Cycles has no per-light volume factor: keep the bell's own lights (eye, censers, under-glow)
    # and the cheat fills out of the haze, so they light surfaces without a fog bloom
    for ob in bpy.data.objects:
        if ob.type == "LIGHT" and (ob.name.startswith(("bell_eye_light", "censer_light", "bell_under", "candle", "fill_", "face_fill", "bell_key"))):
            try:
                ob.visible_volume_scatter = False
            except AttributeError:
                pass
    cy = sc.cycles
    cy.samples = samples or 128
    cy.use_adaptive_sampling = True
    cy.adaptive_threshold = 0.02
    cy.use_denoising = True
    try:
        cy.denoiser = "OPENIMAGEDENOISE"
    except TypeError:
        pass
    cy.max_bounces = 8
    cy.diffuse_bounces = 3
    cy.glossy_bounces = 4
    cy.transmission_bounces = 6
    cy.volume_bounces = 1
    cy.transparent_max_bounces = 16
    cy.caustics_reflective = cy.caustics_refractive = False
    try:
        cy.volume_step_rate = 4.0
        cy.volume_preview_step_rate = 4.0
    except AttributeError:
        pass
    sc.render.resolution_x, sc.render.resolution_y = 1920, 1080
    sc.render.resolution_percentage = 100
    times = {}
    for frame, name in ([(f, shot_of(f)) for f in frames] if frames else CYCLES_STILLS):
        t = render_frame(out / "cycles" / f"bell_look_{name}_f{frame:04d}.png", frame, cams)
        times[name] = t
        print(f"CYCLES {name} f{frame} {t:.1f}s")
    (out / "cycles").mkdir(parents=True, exist_ok=True)
    (out / "cycles" / ("times.txt" if not frames else "times_extra.txt")).write_text("".join(f"{k} {v:.1f}s\n" for k, v in times.items()))


def main() -> None:
    opts = parse_args(sys.argv)
    out = Path(opts["out"])
    frames_dir = Path(opts["frames_dir"])
    if opts["sheets"]:
        make_sheets(out, frames_dir)
        return
    if opts["encode"]:
        encode_all(out, frames_dir)
        return
    if opts["turnaround"]:
        sys.path.insert(0, str(CINE_DIR))
        import opening_bell_model as BM
        BM.turnaround(out, False, int(opts["res"]), opts["samples"] or 128)
        return
    built = build_scene(int(opts["res"]), opts["samples"])
    cams = built["cams"]
    if opts["check"]:
        check_clipping(out, built["pilot"])
    if opts["stills"]:
        times = []
        for frame in opts["stills_frames"] or STILLS:
            times.append(render_frame(frames_dir / "stills" / f"f{frame:04d}_{shot_of(frame)}.png", frame, cams))
        print(f"STILLS mean {sum(times) / len(times):.2f}s/frame")
    if opts["frames"]:
        lo, hi = opts["frames"]
        times = []
        for frame in range(lo, hi + 1):
            times.append(render_frame(frames_dir / "frames" / f"{frame:04d}.png", frame, cams))
            if frame % 24 == 0:
                print(f"FRAME {frame} {times[-1]:.2f}s", flush=True)
        print(f"FRAMES {lo}-{hi} mean {sum(times) / len(times):.2f}s/frame total {sum(times):.0f}s")
    if opts["cycles_stills"]:
        render_cycles_stills(out, opts["samples"], cams, opts["stills_frames"])
    if opts["save_blend"]:
        p = frames_dir / "opening_bell.blend"
        p.parent.mkdir(parents=True, exist_ok=True)
        bpy.ops.wm.save_as_mainfile(filepath=str(p), compress=True)


if __name__ == "__main__":
    if bpy is None:
        o = parse_args(sys.argv)
        make_sheets(Path(o["out"]), Path(o["frames_dir"]))
    else:
        main()
