"""Opening cinematic, beat 2: the Abyssal, "The Oil Lake" (phase 1: layout animatic).

Seven shots, 493 frames (20.54 s) at 24 fps (v4). A still lake of crude under a bruised violet
sky, black spires, gothic drilling rigs with flares and sea-green light rows, the Well's
glow on the horizon. The pilot rises out of the oil head first; behind him the oil breaks,
the barbed arms first, then the mantle and its crown of sea-green eyes. He spreads his
fingers and the arms spread; he curls them and the arms curl.

Deterministic: every run rebuilds the scene from scratch (seeded randomness, no caches).

  * The machine is abyssal_model_v1.py, executed without its trailing main() call (the
    file is not modified or re-saved), scaled up to colossal size. Its poses use the
    model's own curve solver (compose) and damped springs (gw_rig_common), slowed for
    the scale.
  * The pilot follows the pilots contract (PILOT_abyssal / PILOT_abyssal_rig). The
    loader prefers pilots/pilot_abyssal.blend, then pilots/gw_pilots.py's proxy, then a
    proxy built here with exactly the contract's bone names.
  * Oil: a polar-grid lake centred on the pilot, displaced each frame by a handler (bulge,
    meniscus, ripple rings from every breach and falling drop); a glossy black shader with
    thin-film iridescence. Sheeting is a shader mask (height above the oil plus vertical
    streaks, draining over time); drips are an analytic point cloud (hang, stretch, fall)
    instanced by geometry nodes.
  * Spires, basalt columns and rigs are procedural meshes.

Run with Blender 5.2 from the repository root:

  BL=~/opt/blender-5.2.0-linux-x64/blender
  S=art/source/blender/cinematic/opening_abyssal.py
  $BL -b --factory-startup --python $S -- --stills                 # EEVEE stills, every shot
  $BL -b --factory-startup --python $S -- --frames 1-493           # the animatic frames
  $BL -b --factory-startup --python $S -- --cycles-stills          # Cycles look frames
  $BL -b --factory-startup --python $S -- --check                  # clipping report
  $BL -b --factory-startup --python $S -- --encode                 # sound bed, SFX stem + MP4s
  $BL -b --factory-startup --python $S -- --audio                  # sound bed + SFX-only stem
  python3 $S --sheets [--sheet-range 150-200]                      # contact sheet

Options: --out DIR (deliverables), --frames-dir DIR (bulky frame sequences), --res PCT,
--samples N, --stills-frames 40,200 (override), --save-blend, --pilot-blend PATH (a pinned
pilot_abyssal.blend instead of pilots/'s current one).
"""

from __future__ import annotations

import math
import random
import sys
import time
import types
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
BLENDER_DIR = SCRIPT.parents[1]
REPO = SCRIPT.parents[4]
ABYSSAL_SRC = BLENDER_DIR / "abyssal_model_v1.py"
PILOTS_DIR = SCRIPT.parent / "pilots"
# --pilot-blend: a pinned pilot_abyssal.blend. v4 re-renders two shots between shots it reuses from
# v3, so it loads the pilot v3 rendered with (pilots round 2b re-skinned him since).
PILOT_BLEND: Optional[Path] = None
SFX_DIR = REPO / "apps" / "game-web" / "public" / "assets" / "audio" / "sfx"
DEFAULT_OUT = Path("/home/james/gwrev-render/abyssal/delivered")
DEFAULT_FRAMES = Path("/home/james/gwrev-render/abyssal")
BLEND_PATH = DEFAULT_FRAMES / "opening_abyssal.blend"

FPS = 24
# The score: 140 BPM, 4/4. Every cut lands on a bar line (a bar is 41.14 frames). v4: the segment
# is 10 bars plus the 82-frame ring-out of the Oil Lake's last hit (James, 2026-12-11: let the music
# end naturally), 493 frames: 30.857-51.399 s of opening_score_E_ringout.mp3, whose Bell music
# starts at 51.4167 s.
BPM = 140.0
BAR = 4 * 60.0 / BPM * FPS
SCORE = Path("/home/james/gwrev-render/music_opening/rework/opening_score_E_ringout.mp3")
SCORE_IN, SCORE_OUT = 30.857, 51.4167
SCORE_HIT = 48.074    # the Oil Lake's last hit (take 3's bar-28 downbeat), which then rings out
V3_END = 411          # v3's last frame: keys up to here are v3's, so the shots reused from v3 still match
RINGOUT = 82          # frames the last hit rings out over before the Bell (2 bars, near enough)


def bar(k: float) -> int:
    """First frame of bar k (0-based) of the segment."""
    return 1 + int(round(k * BAR))


def score_frame(t: float) -> int:
    """The segment frame on screen at score time t."""
    return 1 + int(round((t - SCORE_IN) * FPS))


# (id, first frame, last frame): one camera per cut. v4: 2A and 2B are one continuous shot
# (James: their near-identical framings jumped at f166), and 3D carries on through the ring-out.
SHOTS: Tuple[Tuple[str, int, int], ...] = (
    ("1A_wide", bar(0), bar(2) - 1),        # 2 bars
    ("1B_rig", bar(2), bar(3) - 1),         # 1 bar
    ("2A_rise", bar(3), bar(6) - 1),        # 3 bars: the surface breaks and he rises, one shot
    ("3A_break", bar(6), bar(7) - 1),       # 1 bar
    ("3B_hand", bar(7), bar(8) - 1),        # 1 bar
    ("3C_tower", bar(8), bar(9) - 1),       # 1 bar
    ("3D_crown", bar(9), V3_END + RINGOUT), # 1 bar and the ring-out
)
END = SHOTS[-1][2]
TAIL_BLACK = 0
# v3's shot order, for the cameras' drift phases (one seeded stream, drawn per v3 shot), so every
# shot keeps v3's drift; the merged rise takes 2A's.
V3_SHOT_ORDER = ("1A_wide", "1B_rig", "2A_surface", "2B_rise", "3A_break", "3B_hand", "3C_tower", "3D_crown")
DRIFT_FROM = {"2A_rise": "2A_surface"}

# The pilot's beats
P_STIR = 126       # a ring on the still oil
P_BULGE = 132      # the surface domes
P_BREAK = 142      # the crown of his head breaks it
P_TOP = 232        # the rise ends, oil at his belly
P_LIFT = 256       # the right hand starts up out of the oil
P_RAISED = 280     # held out, palm down
P_SPREAD = 291     # fingers spread (the arms spread)
P_WORK = 299       # fingers work the strings one by one (each arm answers)
P_CURL = 316       # fingers curl (the arms curl)
# The machine's beats
M_WHIPS = 242      # the whip arms start up; tips break just after the cut to 3A
M_TENT = 258       # the short arms follow
M_REAR = 314       # the body pitches up and rises: mantle tip breaks about 326
M_CROWN = 348      # the eye crown breaks the surface
M_TOP = 380
M_EYES = 352       # eyes light one by one
M_FLARE = score_frame(SCORE_HIT)   # eyes flare, peaking on the score's last hit: f414 (v3: f392)
CARD_IN = 378      # the name card, if one is ever wanted (--card); off by default
NAME_CARD = False  # James (2026-12-09): no text names in the video

MACHINE_SCALE = 9.0
MACHINE_AT = (0.0, 13.0)
GRAVITY = 9.81

STILLS = (40, 104, 144, 160, 196, 230, 262, 284, 296, 306, 322, 342, 362, 384, 414, 450, 490)
# James's review asks for fresh look frames of shots 4, 6 and 8.
CYCLES_STILLS = ((222, "shot4_pilot_rising"), (306, "shot6_puppeteer"), (400, "shot8_crown_card"))


# --- The puppeteer's fingers: shared by the pilot's hand and the arms that answer it ---

FINGER_ORDER = ("index", "middle", "ring", "pinky")


def gesture(frame: float) -> Tuple[float, Dict[str, float]]:
    """(spread 0..1, curl per finger -0.15..1) at a frame. Relaxed and dangling, then
    fanned wide, then each finger dips in turn as if working a marionette's strings,
    then all of them hook into a claw that pulls the strings tight."""
    spread = smooth((frame - P_SPREAD) / 8.0) * (1.0 - 0.55 * smooth((frame - P_CURL) / 10.0))
    base = 0.22 - 0.34 * smooth((frame - P_SPREAD) / 8.0) + 0.95 * smoother((frame - P_CURL) / 10.0)
    curls = {}
    for i, f in enumerate(FINGER_ORDER):
        t0 = P_WORK + 3.6 * i
        dip = 0.55 * math.exp(-((frame - t0) / 2.6) ** 2) + 0.3 * math.exp(-((frame - t0 - 9.0) / 2.4) ** 2)
        curls[f] = base + dip * (1.0 - smooth((frame - P_CURL) / 6.0)) + 0.05 * i * smooth((frame - P_CURL) / 10.0)
    curls["thumb"] = 0.12 + 0.5 * smooth((frame - P_CURL) / 10.0) - 0.25 * smooth((frame - P_SPREAD) / 8.0) * (1.0 - smooth((frame - P_CURL) / 10.0))
    return spread, curls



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
        "samples": None, "stills_frames": None, "card_still": None, "base_video": None, "version": "v4",
        "audio": False, "sheet_range": None,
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
        elif a == "--base-video":
            i += 1
            opts["base_video"] = Path(args[i])
        elif a == "--version":
            i += 1
            opts["version"] = args[i]
        elif a == "--card":
            global NAME_CARD
            NAME_CARD = True
        elif a == "--card-still":
            opts["card_still"] = (Path(args[i + 1]), Path(args[i + 2]))
            i += 2
        elif a == "--pilot-blend":
            i += 1
            global PILOT_BLEND
            PILOT_BLEND = Path(args[i]).expanduser()
        elif a == "--sheet-range":
            i += 1
            lo, _, hi = args[i].partition("-")
            opts["sheet_range"] = (int(lo), int(hi or lo))
        elif a in ("--cycles-stills", "--check", "--save-blend", "--encode", "--sheets", "--audio"):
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
        # On homebox, bulky frames live on the real disk; elsewhere (the desktop) beside --out.
        opts["frames_dir"] = DEFAULT_FRAMES if Path("/home/james").exists() else Path(opts["out"])
    return opts


# --------------------------------------------------------------------------------------
# Node helper
# --------------------------------------------------------------------------------------


class NB:
    """Terse node-tree builder: calls return output sockets; inputs take sockets or values."""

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

    def mix(self, fac, a, b, blend: str = "MIX", kind: str = "RGBA"):
        n = self.node("ShaderNodeMix", data_type=kind, blend_type=blend)
        suffix = {"RGBA": "Color", "VECTOR": "Vector", "FLOAT": "Float"}[kind]
        sockets = {s.identifier: s for s in n.inputs}
        self.put(sockets["Factor_Float"], fac)
        self.put(sockets[f"A_{suffix}"], a)
        self.put(sockets[f"B_{suffix}"], b)
        return {s.identifier: s for s in n.outputs}[f"Result_{suffix}"]

    def noise(self, vec, scale: float, detail: float = 2.0, rough: float = 0.5, dims: str = "3D", w=None, distortion: float = 0.0):
        n = self.node("ShaderNodeTexNoise", noise_dimensions=dims)
        self.put(n.inputs["Vector"], vec)
        if w is not None:
            self.put(n.inputs["W"], w)
        n.inputs["Scale"].default_value = scale
        n.inputs["Detail"].default_value = detail
        n.inputs["Roughness"].default_value = rough
        n.inputs["Distortion"].default_value = distortion
        return n.outputs["Fac"]

    def voronoi(self, vec, scale: float, feature: str = "F1", output: str = "Distance"):
        n = self.node("ShaderNodeTexVoronoi", feature=feature)
        self.put(n.inputs["Vector"], vec)
        n.inputs["Scale"].default_value = scale
        return n.outputs[output]

    def value(self, v: float, name: str):
        n = self.node("ShaderNodeValue", name=name, label=name)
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

    def principled(self, **inputs):
        bsdf = self.node("ShaderNodeBsdfPrincipled")
        for key, value in inputs.items():
            self.put(bsdf.inputs[key.replace("_", " ")], value)
        return bsdf

    def bump(self, height, strength: float, distance: float = 0.01):
        b = self.node("ShaderNodeBump")
        b.inputs["Strength"].default_value = strength
        b.inputs["Distance"].default_value = distance
        self.link(height, b.inputs["Height"])
        return b.outputs[0]


def new_material(name: str):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    mat.node_tree.nodes.clear()
    nb = NB(mat.node_tree)
    out = nb.node("ShaderNodeOutputMaterial")
    return mat, nb, out


def key_value(socket, keys: Sequence[Tuple[float, float]]) -> None:
    for frame, value in keys:
        socket.default_value = value
        socket.keyframe_insert("default_value", frame=frame)


def carry_on(socket, owner, value: float) -> None:
    """v4's ring-out: a socket whose keys end on V3_END (v3's last frame, eased flat) carries on
    to `value` at END. The V3_END key keeps v3's left handle, so every frame up to V3_END is
    exactly v3's, and eases back into motion after it. `owner` is the ID the keys live on."""
    path = socket.path_from_id("default_value")
    fc = next(f for f in _fcurves(owner) if f.data_path == path)
    left = tuple(next(k for k in fc.keyframe_points if abs(k.co.x - V3_END) < 0.5).handle_left)
    socket.default_value = value
    socket.keyframe_insert("default_value", frame=END)
    kp = next(k for k in fc.keyframe_points if abs(k.co.x - V3_END) < 0.5)
    kp.handle_left_type = kp.handle_right_type = "FREE"
    kp.handle_left = left
    kp.handle_right = (kp.co.x + (END - V3_END) / 3.0, kp.co.y)
    fc.update()


# --------------------------------------------------------------------------------------
# Oil: shared shader pieces
# --------------------------------------------------------------------------------------

OIL_BLACK = (0.0035, 0.0032, 0.0045, 1.0)


def oil_bsdf(nb: NB, coords, scale: float, rough=(0.035, 0.09), film: float = 1.0):
    """Glossy black crude with a thin-film sheen: thickness wanders in slow swirls, so the
    highlights pick up bands of violet, green and bronze."""
    swirl = nb.noise(coords, 0.35 / scale, detail=3.0, rough=0.55, distortion=1.6)
    thickness = nb.maprange(swirl, 0.3, 0.75, 180.0 * film, 620.0 * film)
    grain = nb.noise(coords, 3.0 / scale, detail=2.0)
    bsdf = nb.principled(
        Base_Color=OIL_BLACK, Roughness=nb.maprange(grain, 0.3, 0.7, rough[0], rough[1]),
        Specular_IOR_Level=0.55, IOR=1.5, Thin_Film_Thickness=thickness, Thin_Film_IOR=1.38,
    )
    return bsdf


def coat_mask(nb: NB, body_coords, world_z, streak_scale: float, height_scale: float, drain):
    """1 where crude still coats a surface: everything near the oil line, thinning with
    height above it into vertical streaks; `drain` (a keyed value) dries it over time."""
    stretched = nb.vmath("MULTIPLY", body_coords, (streak_scale, streak_scale, streak_scale * 0.12))
    streak = nb.noise(stretched, 1.0, detail=3.0, rough=0.6)
    reach = nb.math("ADD", nb.math("MULTIPLY", streak, 1.6 * height_scale), nb.math("MULTIPLY", drain, -height_scale))
    sheet = nb.math("SUBTRACT", 1.0, nb.smoothstep(nb.math("SUBTRACT", reach, 0.25 * height_scale), reach, world_z))
    # Thin residual runs everywhere above it.
    runs = nb.smoothstep(0.58, 0.72, nb.noise(nb.vmath("MULTIPLY", body_coords, (streak_scale * 2.2, streak_scale * 2.2, streak_scale * 0.18)), 1.0, detail=2.0))
    return nb.math("MAXIMUM", sheet, nb.math("MULTIPLY", runs, 0.85))


def coated(nb: NB, shader, mask, coords, scale: float):
    oil = oil_bsdf(nb, coords, scale, rough=(0.03, 0.07))
    mix = nb.node("ShaderNodeMixShader")
    nb.link(mask, mix.inputs[0])
    nb.link(shader, mix.inputs[1])
    nb.link(oil.outputs[0], mix.inputs[2])
    return mix.outputs[0]


# --------------------------------------------------------------------------------------
# Sky, the Well on the horizon, distant shore
# --------------------------------------------------------------------------------------

WELL_DIR = Vector((0.12, 1.0, 0.035)).normalized() if bpy else None


def build_world() -> None:
    sc = bpy.context.scene
    world = bpy.data.worlds.new("BruisedSky")
    world.use_nodes = True
    tree = world.node_tree
    tree.nodes.clear()
    nb = NB(tree)
    out = nb.node("ShaderNodeOutputWorld")
    tc = nb.node("ShaderNodeTexCoord")
    d = nb.vmath("NORMALIZE", tc.outputs["Generated"])
    _, _, z = nb.sep(d)
    el = nb.math("MAXIMUM", z, 0.0)
    base = nb.mix(nb.smoothstep(0.0, 0.42, el), srgb("#4a2a6a", 1.3), srgb("#0b0714", 1.6))
    base = nb.mix(nb.smoothstep(0.0, 0.05, el), srgb("#6a3a88", 1.6), base)
    # Clouds: a ceiling plane projection; heavy, bruised, lit violet from below near the Well.
    plane = nb.vmath("DIVIDE", d, nb.comb(nb.math("ADD", z, 0.09), nb.math("ADD", z, 0.09), 1.0))
    c1 = nb.noise(nb.vmath("MULTIPLY", plane, (1.0, 1.0, 0.0)), 1.1, detail=7.0, rough=0.62, distortion=0.3)
    cloud = nb.smoothstep(0.42, 0.68, c1)
    lift = nb.noise(nb.vmath("MULTIPLY", plane, (1.0, 1.0, 0.0)), 3.2, detail=4.0)
    well_dot = nb.math("MAXIMUM", nb.vmath("DOT_PRODUCT", d, tuple(WELL_DIR)), 0.0)
    well_wide = nb.math("POWER", well_dot, 10.0)
    well_core = nb.math("POWER", well_dot, 160.0)
    cloud_col = nb.mix(nb.math("MULTIPLY", well_wide, nb.maprange(lift, 0.3, 0.7, 0.4, 1.0)), srgb("#1a0f26", 1.6), srgb("#7c48b0", 1.6))
    sky = nb.mix(nb.math("MULTIPLY", cloud, nb.smoothstep(0.0, 0.03, el)), base, cloud_col)
    glow = nb.mix(0.5, (0, 0, 0, 1), srgb("#a060ff"), blend="ADD")
    sky = nb.mix(nb.math("ADD", nb.math("MULTIPLY", well_wide, 0.35), nb.math("MULTIPLY", well_core, 1.5)), sky, srgb("#9a5cff"), blend="ADD")
    bg = nb.node("ShaderNodeBackground")
    nb.link(sky, bg.inputs["Color"])
    bg.inputs["Strength"].default_value = 0.3
    nb.link(bg.outputs[0], out.inputs["Surface"])
    del glow
    sc.world = world


def build_haze(coll) -> None:
    """A thin violet haze in a box round the set, so the rigs recede and the flares halo."""
    mesh = bpy.data.meshes.new("haze")
    mb = MB()
    mb.box((0.0, 300.0, 120.0), (2400.0, 2400.0, 260.0))
    mesh.from_pydata(mb.verts, [], mb.faces)
    obj = bpy.data.objects.new("Haze", mesh)
    coll.objects.link(obj)
    mat, nb, out = new_material("haze")
    vol = nb.node("ShaderNodeVolumePrincipled")
    vol.inputs["Color"].default_value = srgb("#5a4a86")[:3] + (1.0,)
    vol.inputs["Density"].default_value = 0.0004
    vol.inputs["Anisotropy"].default_value = 0.55
    nb.link(vol.outputs[0], out.inputs["Volume"])
    mesh.materials.append(mat)
    obj.visible_shadow = False


def swirl_material():
    """The Well, far off on the horizon: log-polar bands turning into a lilac core."""
    mat, nb, out = new_material("well_horizon")
    tc = nb.node("ShaderNodeTexCoord")
    x, y, _ = nb.sep(tc.outputs["Object"])
    r = nb.vmath("LENGTH", nb.comb(x, y, 0.0))
    ang = nb.math("ARCTAN2", y, x)
    spin = nb.value(0.0, "spin")
    band = nb.math("SINE", nb.math("ADD", nb.math("ADD", nb.math("MULTIPLY", ang, 3.0), nb.math("MULTIPLY", nb.math("LOGARITHM", nb.math("ADD", r, 0.02), 2.718), 5.5)), spin))
    turb = nb.noise(nb.comb(nb.math("MULTIPLY", ang, 2.0), nb.math("MULTIPLY", r, 4.0), spin), 2.0, detail=4.0)
    bands = nb.smoothstep(-0.2, 0.9, nb.math("ADD", band, nb.math("MULTIPLY", turb, 0.8)))
    core = nb.math("POWER", nb.math("SUBTRACT", 1.0, nb.math("MINIMUM", r, 1.0)), 3.0)
    col = nb.mix(bands, srgb("#1c0b33"), srgb("#8a52ff"))
    col = nb.mix(core, col, srgb("#e6d0ff"))
    em = nb.node("ShaderNodeEmission")
    nb.link(col, em.inputs["Color"])
    nb.link(nb.math("ADD", nb.math("MULTIPLY", bands, 1.6), nb.math("MULTIPLY", core, 6.0)), em.inputs["Strength"])
    edge = nb.math("SUBTRACT", 1.0, nb.smoothstep(0.55, 1.0, r))
    tr = nb.node("ShaderNodeBsdfTransparent")
    mix = nb.node("ShaderNodeMixShader")
    nb.link(edge, mix.inputs[0])
    nb.link(tr.outputs[0], mix.inputs[1])
    nb.link(em.outputs[0], mix.inputs[2])
    nb.link(mix.outputs[0], out.inputs["Surface"])
    mat.surface_render_method = "BLENDED"
    key_value(nb.nodes["spin"].outputs[0], [])
    s = nb.nodes["spin"].outputs[0]
    s.default_value = 0.0
    s.keyframe_insert("default_value", frame=1)
    s.default_value = -2.4
    s.keyframe_insert("default_value", frame=V3_END)
    carry_on(s, mat.node_tree, -2.4 * (END - 1) / (V3_END - 1))
    return mat


def build_horizon(coll) -> None:
    dist = 2600.0
    centre = WELL_DIR * dist
    centre.z = 105.0
    mesh = bpy.data.meshes.new("well_disc")
    verts, faces = [(0.0, 0.0, 0.0)], []
    n = 96
    for i in range(n):
        a = 2 * math.pi * i / n
        verts.append((math.cos(a), math.sin(a), 0.0))
        faces.append((0, 1 + i, 1 + (i + 1) % n))
    mesh.from_pydata(verts, [], faces)
    disc = bpy.data.objects.new("WellHorizon", mesh)
    coll.objects.link(disc)
    disc.location = centre
    disc.scale = (230.0, 130.0, 1.0)
    disc.rotation_euler = (math.radians(80.0), 0.0, math.atan2(-WELL_DIR.x, WELL_DIR.y))
    disc.data.materials.append(swirl_material())
    disc.visible_shadow = False
    # A low ridge of far shore, black against the sky.
    rng = random.Random(5)
    seg = 360
    verts, faces = [], []
    phase = [rng.uniform(0, 6.28) for _ in range(6)]
    for i in range(seg):
        a = 2 * math.pi * i / seg
        h = 18.0 + sum(math.sin(a * (k + 2) * 3 + phase[k]) * (34.0 / (k + 1)) for k in range(6))
        h = max(6.0, h + 30.0)
        r = 3400.0
        verts += [(r * math.cos(a), r * math.sin(a), -5.0), (r * math.cos(a), r * math.sin(a), h)]
    for i in range(seg):
        j = (i + 1) % seg
        faces.append((2 * i, 2 * j, 2 * j + 1, 2 * i + 1))
    mesh = bpy.data.meshes.new("shore")
    mesh.from_pydata(verts, [], faces)
    shore = bpy.data.objects.new("Shore", mesh)
    coll.objects.link(shore)
    mat, nb, out = new_material("shore")
    nb.link(nb.principled(Base_Color=(0.004, 0.003, 0.006, 1.0), Roughness=0.9).outputs[0], out.inputs["Surface"])
    shore.data.materials.append(mat)


# --------------------------------------------------------------------------------------
# Mesh builder for the procedural set
# --------------------------------------------------------------------------------------


class MB:
    def __init__(self):
        self.verts: List[Tuple[float, float, float]] = []
        self.faces: List[Tuple[int, ...]] = []
        self.mats: List[int] = []

    def add(self, verts, faces, mat: int = 0) -> None:
        base = len(self.verts)
        self.verts.extend(tuple(v) for v in verts)
        for f in faces:
            self.faces.append(tuple(base + i for i in f))
            self.mats.append(mat)

    def frustum(self, a, b, r0: float, r1: float, sides: int = 8, mat: int = 0, cap: bool = True, phase: float = 0.0) -> None:
        a, b = Vector(a), Vector(b)
        axis = (b - a).normalized()
        u = axis.orthogonal().normalized()
        v = axis.cross(u)
        verts = []
        for centre, r in ((a, r0), (b, r1)):
            for i in range(sides):
                t = 2 * math.pi * i / sides + phase
                verts.append(centre + (u * math.cos(t) + v * math.sin(t)) * r)
        faces = [(i, (i + 1) % sides, sides + (i + 1) % sides, sides + i) for i in range(sides)]
        if cap:
            faces.append(tuple(range(sides - 1, -1, -1)))
            faces.append(tuple(range(sides, 2 * sides)))
        self.add(verts, faces, mat)

    def box(self, centre, size, mat: int = 0, rot_z: float = 0.0) -> None:
        cx, cy, cz = centre
        sx, sy, sz = (s / 2 for s in size)
        c, s = math.cos(rot_z), math.sin(rot_z)
        verts = []
        for dz in (-sz, sz):
            for dx, dy in ((-sx, -sy), (sx, -sy), (sx, sy), (-sx, sy)):
                verts.append((cx + dx * c - dy * s, cy + dx * s + dy * c, cz + dz))
        faces = [(0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)]
        self.add(verts, faces, mat)

    def tube(self, points: Sequence[Vector], r: float, sides: int = 8, mat: int = 0) -> None:
        verts, faces = [], []
        prev_u = None
        for i, p in enumerate(points):
            t = (points[min(i + 1, len(points) - 1)] - points[max(i - 1, 0)]).normalized()
            u = prev_u if prev_u is not None else t.orthogonal().normalized()
            u = (u - t * u.dot(t)).normalized()
            prev_u = u
            v = t.cross(u)
            for k in range(sides):
                a = 2 * math.pi * k / sides
                verts.append(p + (u * math.cos(a) + v * math.sin(a)) * r)
        for i in range(len(points) - 1):
            for k in range(sides):
                faces.append((i * sides + k, i * sides + (k + 1) % sides, (i + 1) * sides + (k + 1) % sides, (i + 1) * sides + k))
        self.add(verts, faces, mat)

    def shield(self, centre: Vector, normal: Vector, w: float, h: float, depth: float, mat: int) -> None:
        """A heater shield plate standing proud of a wall."""
        normal = normal.normalized()
        right = Vector((0, 0, 1)).cross(normal).normalized()
        up = normal.cross(right)
        outline = []
        for i in range(14):
            t = i / 13.0
            if t < 0.5:   # left edge, top to point
                a = t / 0.5
                x, y = -w / 2 * (1 - smooth(max(0.0, a - 0.35) / 0.65) ** 1.4), h / 2 - a * h
            else:
                a = (t - 0.5) / 0.5
                x, y = w / 2 * (1 - smooth(max(0.0, 1 - a - 0.35) / 0.65) ** 1.4), -h / 2 + a * h
            outline.append((x, y))
        n = len(outline)
        verts = [centre + right * x + up * y for x, y in outline] + [centre + right * x * 0.9 + up * y * 0.92 + normal * depth for x, y in outline]
        faces = [tuple(range(n, 2 * n))] + [(i, (i + 1) % n, n + (i + 1) % n, n + i) for i in range(n)]
        self.add(verts, faces, mat)

    def build(self, name: str, materials, coll, smooth_shade: bool = False):
        mesh = bpy.data.meshes.new(name)
        mesh.from_pydata(self.verts, [], self.faces)
        for m in materials:
            mesh.materials.append(m)
        mesh.polygons.foreach_set("material_index", self.mats)
        mesh.polygons.foreach_set("use_smooth", [smooth_shade] * len(self.faces))
        mesh.validate()
        mesh.update()
        obj = bpy.data.objects.new(name, mesh)
        coll.objects.link(obj)
        return obj


# --------------------------------------------------------------------------------------
# Spires and basalt
# --------------------------------------------------------------------------------------


def spire_material():
    """Hardened tar: black, glossy where wet, duller ridges, with slow runs down it."""
    mat, nb, out = new_material("spire_tar")
    tc = nb.node("ShaderNodeTexCoord")
    obj = tc.outputs["Object"]
    runs = nb.noise(nb.vmath("MULTIPLY", obj, (6.0, 6.0, 0.5)), 1.0, detail=4.0, rough=0.6)
    lumps = nb.noise(obj, 2.5, detail=5.0, rough=0.6)
    oil = oil_bsdf(nb, obj, 2.0, rough=(0.05, 0.16), film=0.8)
    nb.link(nb.maprange(runs, 0.35, 0.7, 0.04, 0.38), oil.inputs["Roughness"])
    nb.link(nb.mix(nb.smoothstep(0.4, 0.7, lumps), OIL_BLACK, (0.012, 0.010, 0.014, 1.0)), oil.inputs["Base Color"])
    nb.link(nb.bump(nb.math("ADD", lumps, nb.math("MULTIPLY", runs, 0.6)), 0.5, 0.2), oil.inputs["Normal"])
    nb.link(oil.outputs[0], out.inputs["Surface"])
    return mat


def spire_mesh(name: str, seed: int, height: float, radius: float, lean: float):
    rng = random.Random(seed)
    sides, rings = 11, 26
    phases = [rng.uniform(0, 6.28) for _ in range(8)]
    bend = Vector((rng.uniform(-1, 1), rng.uniform(-1, 1), 0.0)).normalized() * lean
    verts, faces = [], []
    for j in range(rings + 1):
        t = j / rings
        prof = (1.0 - t) ** 1.25 * (1.0 + 0.9 * math.exp(-t * 9.0))
        knot = 1.0 + 0.22 * math.sin(t * 17.0 + phases[0]) * (1 - t) + 0.12 * math.sin(t * 41.0 + phases[1])
        r = max(0.015 * radius, radius * prof * knot)
        centre = bend * (t * t) * height + Vector((0.0, 0.0, t * height))
        twist = t * 1.6 + phases[2]
        for i in range(sides):
            a = 2 * math.pi * i / sides + twist
            wob = 1.0 + 0.24 * math.sin(a * 3 + phases[3] + t * 6.0) + 0.12 * math.sin(a * 5 + phases[4] - t * 9.0) + rng.uniform(-0.06, 0.06)
            verts.append(centre + Vector((math.cos(a), math.sin(a), 0.0)) * r * wob)
    for j in range(rings):
        for i in range(sides):
            faces.append((j * sides + i, j * sides + (i + 1) % sides, (j + 1) * sides + (i + 1) % sides, (j + 1) * sides + i))
    top = len(verts)
    verts.append(bend * height + Vector((0.0, 0.0, height * 1.02)))
    for i in range(sides):
        faces.append((rings * sides + i, rings * sides + (i + 1) % sides, top))
    for v in verts:
        pass
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata([tuple(v) for v in verts], [], faces)
    mesh.polygons.foreach_set("use_smooth", [True] * len(faces))
    mesh.update()
    return mesh


# Hero spires placed by hand for the compositions; the rest are scattered.
HERO_SPIRES = (
    # x, y, height, radius, seed
    (-11.0, -36.0, 17.0, 2.2, 1), (-15.5, -30.0, 9.0, 1.4, 2), (-8.0, -40.0, 5.0, 0.9, 3),
    (13.0, -28.0, 21.0, 2.6, 4), (17.0, -22.0, 8.0, 1.2, 5), (9.5, -32.0, 4.0, 0.8, 6),
    (-6.0, 4.0, 2.2, 0.45, 7), (-7.4, 6.2, 1.2, 0.3, 8), (6.5, -3.0, 1.6, 0.35, 9),
    (-24.0, 26.0, 22.0, 2.8, 10), (27.0, 34.0, 26.0, 3.0, 11), (-34.0, 50.0, 30.0, 3.4, 12),
    (40.0, 18.0, 14.0, 2.0, 13), (-30.0, 0.0, 12.0, 1.8, 14), (22.0, -8.0, 7.0, 1.0, 15),
    (-3.0, -22.0, 1.4, 0.4, 16), (3.5, -16.0, 0.9, 0.25, 17),
)


def build_spires(coll) -> List[object]:
    mat = spire_material()
    rng = random.Random(31)
    placed = []
    meshes = [spire_mesh(f"spire_{k}", 100 + k, 1.0, 0.16, rng.uniform(0.05, 0.25)) for k in range(6)]
    def drop(x, y, h, r, k):
        obj = bpy.data.objects.new(f"spire.{len(placed):03d}", meshes[k % len(meshes)])
        coll.objects.link(obj)
        obj.location = (x, y, -0.6)
        obj.scale = (r / 0.16, r / 0.16, h)
        obj.rotation_euler = (0.0, 0.0, rng.uniform(0, 6.28))
        placed.append(obj)
    for x, y, h, r, seed in HERO_SPIRES:
        drop(x, y, h, r, seed)
    # Scatter: avoid the action (pilot at the origin, machine 13 m behind) and the lines of sight.
    def blocks_1b(x, y):
        ax, ay, bx, by = -2.0, -46.0, -120.0, 230.0
        t = max(0.0, min(1.0, ((x - ax) * (bx - ax) + (y - ay) * (by - ay)) / ((bx - ax) ** 2 + (by - ay) ** 2)))
        return math.hypot(x - (ax + t * (bx - ax)), y - (ay + t * (by - ay))) < 22.0
    while len(placed) < 80:
        a = rng.uniform(0, 2 * math.pi)
        d = 30.0 + rng.expovariate(1 / 80.0)
        x, y = d * math.cos(a), d * math.sin(a)
        if (abs(x) < 16 and -70 < y < 40) or blocks_1b(x, y):
            continue
        h = rng.uniform(4.0, 16.0) * (1.0 + d / 260.0) * (1.8 if rng.random() < 0.15 else 1.0)
        drop(x, y, h, h * rng.uniform(0.09, 0.15), rng.randrange(6))
        if rng.random() < 0.5:
            drop(x + rng.uniform(-3, 3), y + rng.uniform(-3, 3), h * rng.uniform(0.25, 0.5), h * 0.06, rng.randrange(6))
    for m in meshes:
        m.materials.append(mat)
    # Basalt columns: clusters of hexagonal towers in the middle distance.
    basalt = MB()
    for cx, cy, n in ((130.0, 90.0, 16), (-200.0, 330.0, 20), (60.0, 440.0, 14), (260.0, 260.0, 18)):
        for _ in range(n):
            x, y = cx + rng.gauss(0, 4.5), cy + rng.gauss(0, 4.5)
            h = rng.uniform(4.0, 22.0) * (1.0 - 0.6 * min(1.0, math.hypot(x - cx, y - cy) / 10.0))
            r = rng.uniform(1.4, 2.4)
            basalt.frustum((x, y, -1.0), (x, y, h), r, r * 0.96, sides=6, phase=rng.uniform(0, 1), mat=0)
            basalt.frustum((x, y, h), (x, y, h + r * 0.5), r * 0.96, r * 0.3, sides=6, mat=0)
    bmat, nb, out = new_material("basalt")
    tc = nb.node("ShaderNodeTexCoord")
    n = nb.noise(tc.outputs["Object"], 0.4, detail=5.0)
    nb.link(nb.principled(Base_Color=nb.mix(n, (0.008, 0.007, 0.010, 1), (0.02, 0.016, 0.024, 1)), Roughness=nb.maprange(n, 0.3, 0.7, 0.2, 0.6), Specular_IOR_Level=0.4).outputs[0], out.inputs["Surface"])
    basalt.build("basalt", [bmat], coll)
    return placed


# --------------------------------------------------------------------------------------
# Rigs: gothic, biomechanical drilling towers
# --------------------------------------------------------------------------------------


def rig_materials():
    iron, nb, out = new_material("rig_iron")
    tc = nb.node("ShaderNodeTexCoord")
    o = tc.outputs["Object"]
    grime = nb.noise(nb.vmath("MULTIPLY", o, (0.4, 0.4, 0.06)), 1.0, detail=5.0)
    plates = nb.voronoi(nb.vmath("MULTIPLY", o, (0.25, 0.25, 0.25)), 1.0, "DISTANCE_TO_EDGE")
    col = nb.mix(nb.smoothstep(0.3, 0.7, grime), srgb("#2a2c30"), srgb("#0d0d10"))
    bsdf = nb.principled(Base_Color=col, Metallic=0.85, Roughness=nb.maprange(grime, 0.2, 0.8, 0.3, 0.65))
    nb.link(nb.bump(nb.smoothstep(0.0, 0.04, plates), 0.4, 0.15), bsdf.inputs["Normal"])
    nb.link(bsdf.outputs[0], out.inputs["Surface"])
    dark, nb, out = new_material("rig_dark")
    nb.link(nb.principled(Base_Color=(0.006, 0.006, 0.008, 1.0), Metallic=0.6, Roughness=0.25).outputs[0], out.inputs["Surface"])
    brass, nb, out = new_material("rig_heraldry")
    tc = nb.node("ShaderNodeTexCoord")
    g = nb.noise(tc.outputs["Object"], 0.8, detail=4.0)
    nb.link(nb.principled(Base_Color=nb.mix(g, srgb("#5a4422"), srgb("#2a1e10")), Metallic=1.0, Roughness=nb.maprange(g, 0.3, 0.7, 0.25, 0.5)).outputs[0], out.inputs["Surface"])
    green, nb, out = new_material("rig_green")
    em = nb.node("ShaderNodeEmission")
    em.inputs["Color"].default_value = srgb("#38ffb8")
    em.inputs["Strength"].default_value = 14.0
    nb.link(em.outputs[0], out.inputs["Surface"])
    return [iron, dark, brass, green]


def flame_material():
    mat, nb, out = new_material("flare_flame")
    tc = nb.node("ShaderNodeTexCoord")
    o = tc.outputs["Object"]
    t = nb.value(0.0, "time")
    info = nb.node("ShaderNodeObjectInfo")
    _, _, z = nb.sep(o)
    flick = nb.noise(nb.vmath("ADD", nb.vmath("MULTIPLY", o, (3.0, 3.0, 1.2)), nb.comb(0.0, 0.0, nb.math("MULTIPLY", t, -2.5))), 1.0, detail=4.0, w=None)
    flick = nb.math("ADD", flick, nb.math("MULTIPLY", info.outputs["Random"], 0.0))
    heat = nb.math("SUBTRACT", nb.math("MULTIPLY", flick, 1.4), nb.math("MULTIPLY", z, 0.55))
    col = nb.mix(nb.smoothstep(0.0, 0.8, heat), srgb("#ff3a08"), srgb("#ffd27a"))
    em = nb.node("ShaderNodeEmission")
    nb.link(col, em.inputs["Color"])
    nb.link(nb.math("MULTIPLY", nb.smoothstep(-0.1, 0.6, heat), 22.0), em.inputs["Strength"])
    tr = nb.node("ShaderNodeBsdfTransparent")
    mix = nb.node("ShaderNodeMixShader")
    nb.link(nb.smoothstep(-0.15, 0.25, heat), mix.inputs[0])
    nb.link(tr.outputs[0], mix.inputs[1])
    nb.link(em.outputs[0], mix.inputs[2])
    nb.link(mix.outputs[0], out.inputs["Surface"])
    mat.surface_render_method = "BLENDED"
    s = nb.nodes["time"].outputs[0]
    s.default_value = 0.0
    s.keyframe_insert("default_value", frame=1)
    s.default_value = END / FPS
    s.keyframe_insert("default_value", frame=END)
    for fc in _fcurves(mat.node_tree):
        for kp in fc.keyframe_points:
            kp.interpolation = "LINEAR"
    return mat


def _fcurves(idblock):
    ad = idblock.animation_data
    if ad is None or ad.action is None:
        return []
    act = ad.action
    if hasattr(act, "fcurves") and not hasattr(act, "layers"):
        return list(act.fcurves)
    out = []
    for layer in act.layers:
        for strip in layer.strips:
            for bag in strip.channelbags:
                out.extend(bag.fcurves)
    return out


def build_rig_mesh(name: str, seed: int, mats, coll):
    rng = random.Random(seed)
    mb = MB()
    IRON, DARK, HERALD, GREEN = 0, 1, 2, 3
    # The keep: an octagonal armoured drum on the oil, buttressed.
    R, top = 17.0, 11.0
    mb.frustum((0, 0, -3.0), (0, 0, top), R * 1.08, R, sides=8, mat=IRON, phase=math.pi / 8)
    mb.frustum((0, 0, top), (0, 0, top + 1.6), R * 1.18, R * 1.18, sides=8, mat=DARK, phase=math.pi / 8)
    for i in range(8):
        a = 2 * math.pi * i / 8
        c, s = math.cos(a), math.sin(a)
        mb.frustum((c * R * 1.25, s * R * 1.25, -2.0), (c * R * 0.98, s * R * 0.98, top + 3.0), 1.8, 1.0, sides=4, mat=DARK, phase=a + math.pi / 4)
        # Rows of sea-green ports between the buttresses.
        for row, z in enumerate((2.0, 5.5, 9.0)):
            for k in range(-2, 3):
                aa = a + math.pi / 8 + k * 0.07
                mb.box((math.cos(aa) * R * 1.03, math.sin(aa) * R * 1.03, z), (0.6, 0.6, 0.9 if row else 0.6), mat=GREEN, rot_z=aa)
    # Corner turrets with steep caps.
    for i in range(4):
        a = 2 * math.pi * i / 4 + math.pi / 4
        x, y = math.cos(a) * R * 0.95, math.sin(a) * R * 0.95
        h = top + rng.uniform(14.0, 20.0)
        mb.frustum((x, y, top), (x, y, h), 2.8, 2.4, sides=8, mat=IRON)
        mb.frustum((x, y, h), (x, y, h + 1.0), 3.1, 3.1, sides=8, mat=DARK)
        mb.frustum((x, y, h + 1.0), (x, y, h + 9.0), 3.0, 0.08, sides=8, mat=DARK)
        for z in (top + 4.0, top + 8.0):
            mb.box((x + math.cos(a) * 2.6, y + math.sin(a) * 2.6, z), (0.5, 0.5, 1.0), mat=GREEN, rot_z=a)
    # Central tower: stacked tapering storeys with heraldic plates.
    z = top + 1.6
    w = 13.0
    for storey in range(3):
        h = (12.0, 10.0, 8.0)[storey]
        mb.frustum((0, 0, z), (0, 0, z + h), w * 0.72, w * 0.6, sides=4, mat=IRON, phase=math.pi / 4)
        mb.frustum((0, 0, z + h), (0, 0, z + h + 0.9), w * 0.68, w * 0.68, sides=4, mat=DARK, phase=math.pi / 4)
        if storey < 2:
            for i in range(4):
                a = math.pi / 2 * i
                nrm = Vector((math.cos(a), math.sin(a), 0.0))
                inset = w * 0.72 * math.cos(math.pi / 4) * (1.0 - 0.08 * 0.5)
                mb.shield(nrm * (inset + 0.15) + Vector((0, 0, z + h * 0.52)), nrm, w * 0.34, h * 0.62, 0.6, HERALD)
                for k in (-1, 1):
                    side = nrm.cross(Vector((0, 0, 1)))
                    mb.box(tuple(nrm * (inset + 0.2) + side * k * w * 0.3 + Vector((0, 0, z + h * 0.25))), (0.5, 0.5, 0.5), mat=GREEN, rot_z=a)
        z += h + 0.9
        w *= 0.78
    # Derrick: a tapering lattice truss.
    z0, z1, w0, w1, levels = z, z + 42.0, w * 0.45, 1.1, 9
    corners = lambda zz, ww: [Vector((sx * ww, sy * ww, zz)) for sx, sy in ((1, 1), (-1, 1), (-1, -1), (1, -1))]
    prev = corners(z0, w0)
    for lv in range(1, levels + 1):
        t = lv / levels
        cur = corners(lerp(z0, z1, t), lerp(w0, w1, t ** 0.85))
        for k in range(4):
            mb.frustum(prev[k], cur[k], 0.45, 0.4, sides=4, mat=DARK)
            mb.frustum(cur[k], cur[(k + 1) % 4], 0.25, 0.25, sides=4, mat=IRON)
            mb.frustum(prev[k], cur[(k + 1) % 4], 0.16, 0.16, sides=4, mat=IRON)
            mb.frustum(prev[(k + 1) % 4], cur[k], 0.16, 0.16, sides=4, mat=IRON)
        if lv in (3, 6):
            for k in range(4):
                mb.box(tuple(cur[k]), (0.7, 0.7, 0.7), mat=GREEN)
        prev = cur
    mb.box((0, 0, z1 + 1.0), (3.0, 3.0, 2.0), mat=DARK)
    mb.frustum((0, 0, z1 + 2.0), (0, 0, z1 + 9.0), 0.9, 0.05, sides=6, mat=DARK)
    # Pipes, plunging into the oil like roots.
    for i in range(9):
        a = 2 * math.pi * i / 9 + rng.uniform(-0.15, 0.15)
        c, s = math.cos(a), math.sin(a)
        start = Vector((c * R * 0.95, s * R * 0.95, rng.uniform(3.0, 8.0)))
        reach = rng.uniform(10.0, 22.0)
        mid = Vector((c * (R + reach * 0.6), s * (R + reach * 0.6), start.z + rng.uniform(1.0, 4.0)))
        end = Vector((c * (R + reach), s * (R + reach), -4.0))
        pts = [(1 - t) ** 2 * start + 2 * (1 - t) * t * mid + t * t * end for t in (k / 14 for k in range(15))]
        r = rng.uniform(0.8, 1.7)
        mb.tube(pts, r, sides=10, mat=DARK)
        for t in (0.3, 0.6):
            p = pts[int(t * 14)]
            mb.frustum(p - (pts[int(t * 14) + 1] - p).normalized() * 0.4, p + (pts[int(t * 14) + 1] - p).normalized() * 0.4, r * 1.35, r * 1.35, sides=10, mat=IRON)
    obj = mb.build(name, mats, coll)
    return obj, z1


def build_flare_stack(mb: MB, x: float, y: float, h: float) -> Vector:
    mb.frustum((x, y, -2.0), (x, y, h), 1.4, 0.8, sides=8, mat=0)
    for z in range(8, int(h), 9):
        mb.frustum((x, y, z), (x, y, z + 0.6), 1.5, 1.5, sides=8, mat=1)
    mb.frustum((x, y, h), (x, y, h + 1.5), 1.3, 1.6, sides=8, mat=1)
    return Vector((x, y, h + 1.5))


# Rigs: (x, y, z-rotation, scale). The nearest stands off the 1A wide's left third.
RIGS = ((-120.0, 230.0, 0.3, 1.0), (150.0, 330.0, 1.1, 1.15), (-330.0, 520.0, 0.7, 1.2), (40.0, 640.0, 0.2, 1.3), (420.0, 560.0, 1.4, 1.2), (-640.0, 820.0, 0.5, 1.4))


def build_rigs(coll) -> List[Tuple[Vector, float]]:
    mats = rig_materials()
    base, top = build_rig_mesh("rig_base", 7, mats, coll)
    base.hide_render = True
    base.hide_viewport = True
    flame_mat = flame_material()
    flames: List[Tuple[Vector, float]] = []
    flame_mesh = bpy.data.meshes.new("flame")
    fm = MB()
    fm.frustum((0, 0, 0), (0, 0, 1.0), 0.45, 0.02, sides=10, mat=0, cap=False)
    for k in range(5):
        fm.frustum((0, 0, 0.1 * k), (0.05 * k, 0.0, 0.1 * k + 0.6), 0.32, 0.06, sides=8, mat=0, cap=False)
    flame_mesh.from_pydata(fm.verts, [], fm.faces)
    flame_mesh.materials.append(flame_mat)
    stack_mats = mats[:2]
    for i, (x, y, rot, sc) in enumerate(RIGS):
        inst = bpy.data.objects.new(f"rig.{i}", base.data)
        coll.objects.link(inst)
        inst.location = (x, y, 0.0)
        inst.rotation_euler = (0.0, 0.0, rot)
        inst.scale = (sc, sc, sc)
        smb = MB()
        tips = []
        for k, (dx, dy, h) in enumerate(((24.0, 6.0, 46.0), (-21.0, -12.0, 38.0))):
            c, s = math.cos(rot), math.sin(rot)
            px, py = x + (dx * c - dy * s) * sc, y + (dx * s + dy * c) * sc
            tips.append(build_flare_stack(smb, px, py, h * sc))
        tips.append(Vector((x, y, (top + 9.0) * sc)))
        smb.build(f"rig.{i}.stacks", stack_mats, coll)
        for k, tip in enumerate(tips[:2] + ([tips[2]] if i in (0, 3) else [])):
            flame = bpy.data.objects.new(f"flame.{i}.{k}", flame_mesh)
            coll.objects.link(flame)
            size = (7.0 if k < 2 else 4.0) * sc
            flame.location = tip
            flame.scale = (size * 0.55, size * 0.55, size * 1.6)
            flame.visible_shadow = False
            flames.append((tip + Vector((0, 0, size * 0.5)), sc))
    return flames


def build_flare_lights(coll, flames) -> None:
    for i, (p, sc) in enumerate(flames):
        light = bpy.data.lights.new(f"flare.{i}", "POINT")
        light.energy = 4.0e4 * sc
        light.color = (1.0, 0.42, 0.12)
        light.shadow_soft_size = 3.0
        light.use_shadow = False
        try:
            light.use_custom_distance = True
            light.cutoff_distance = 3000.0
        except AttributeError:
            pass
        obj = bpy.data.objects.new(f"flare_light.{i}", light)
        coll.objects.link(obj)
        obj.location = p


# --------------------------------------------------------------------------------------
# The machine: abyssal_model_v1.py without its main()
# --------------------------------------------------------------------------------------

D = None   # the abyssal module
G = None   # gw_rig_common
S = None   # its shared character state


def load_abyssal() -> None:
    global D, G, S
    text = ABYSSAL_SRC.read_text(encoding="utf-8")
    body, tail = text.rstrip().rsplit("\n", 1)
    if tail.strip() != "main()":
        raise SystemExit(f"{ABYSSAL_SRC.name} no longer ends with main(); update load_abyssal()")
    module = types.ModuleType("abyssal_model_v1")
    module.__file__ = str(ABYSSAL_SRC)
    sys.modules[module.__name__] = module
    exec(compile(body + "\n", str(ABYSSAL_SRC), "exec"), module.__dict__)
    import gw_rig_common  # the abyssal source put its folder on sys.path

    D, G, S = module, gw_rig_common, gw_rig_common.S


def machine_materials(drain_value_name: str = "drain") -> Dict[str, object]:
    """Gunmetal and blackened plate under a coat of crude; sea-green lenses and seams."""
    mats: Dict[str, object] = {}
    sc = MACHINE_SCALE
    for role, spec in D.PALETTE.items():
        mat, nb, out = new_material(f"AB_cg_{role}")
        if "emission" in spec:
            em = nb.node("ShaderNodeEmission", name="Emission")
            em.inputs["Color"].default_value = srgb(spec["emission"])
            em.inputs["Strength"].default_value = float(spec["strength"]) * (0.0 if role == "eye" else 0.35)
            glass = nb.principled(Base_Color=(0.0, 0.02, 0.015, 1.0), Roughness=0.05, Specular_IOR_Level=0.8)
            add = nb.node("ShaderNodeAddShader")
            nb.link(em.outputs[0], add.inputs[0])
            nb.link(glass.outputs[0], add.inputs[1])
            nb.link(add.outputs[0], out.inputs["Surface"])
            mats[role] = mat
            continue
        tc = nb.node("ShaderNodeTexCoord")
        geo = nb.node("ShaderNodeNewGeometry")
        rest = nb.vmath("SCALE", nb.node("ShaderNodeAttribute", attribute_type="GEOMETRY", attribute_name="rest").outputs["Vector"], scale=1.0)
        wz = nb.sep(geo.outputs["Position"])[2]
        scratches = nb.noise(nb.vmath("MULTIPLY", rest, (90.0, 90.0, 8.0)), 1.0, detail=2.0)
        # Hero detail: panel seams across the plates and a rivet line beside each seam.
        _, ry, rz = nb.sep(rest)
        band = nb.math("FRACT", nb.math("MULTIPLY", ry, 7.0))
        seam = nb.math("SUBTRACT", 1.0, nb.smoothstep(0.0, 0.035, nb.math("MINIMUM", band, nb.math("SUBTRACT", 1.0, band))))
        rivet = nb.math("MULTIPLY", nb.math("SUBTRACT", 1.0, nb.smoothstep(0.05, 0.11, nb.voronoi(nb.vmath("MULTIPLY", rest, (70.0, 70.0, 70.0)), 1.0))), nb.smoothstep(0.03, 0.06, nb.math("MINIMUM", band, nb.math("SUBTRACT", 1.0, band))))
        rivet = nb.math("MULTIPLY", rivet, nb.math("SUBTRACT", 1.0, nb.smoothstep(0.06, 0.09, nb.math("MINIMUM", band, nb.math("SUBTRACT", 1.0, band)))))
        grime = nb.noise(nb.vmath("MULTIPLY", rest, (6.0, 6.0, 6.0)), 1.0, detail=5.0, rough=0.6)
        base = srgb(spec["base"], 0.55)
        col = nb.mix(nb.smoothstep(0.45, 0.75, grime), base, srgb("#08080a"))
        col = nb.mix(nb.math("MULTIPLY", seam, 0.85), col, srgb("#050506"))
        rough = nb.maprange(scratches, 0.3, 0.7, 0.22, 0.48)
        bsdf = nb.principled(Base_Color=col, Metallic=float(spec.get("metallic", 0.5)) + 0.2, Roughness=rough, Specular_IOR_Level=0.5)
        relief = nb.math("ADD", nb.math("ADD", nb.math("MULTIPLY", scratches, 0.3), grime), nb.math("SUBTRACT", nb.math("MULTIPLY", rivet, 0.8), nb.math("MULTIPLY", seam, 1.2)))
        nb.link(nb.bump(relief, 0.35, 0.02), bsdf.inputs["Normal"])
        drain = nb.value(0.0, drain_value_name)
        mask = coat_mask(nb, rest, wz, 9.0, 1.0 * sc * 0.25, drain)
        nb.link(coated(nb, bsdf.outputs[0], mask, rest, 0.05), out.inputs["Surface"])
        mats[role] = mat
    return mats


def hero_pass() -> None:
    """Close-up upgrade for the cinematic only (the game model is untouched): every part gets
    a small bevel on its hard edges and a render-time subdivision on top, so the faceted
    plates keep their planes but lose the low-poly silhouette; sleeves, cores, lenses and
    clubs get a second level."""
    two = ("tentacle", "whip", "club", "eye_", "head", "crown", "sleeve", "core", "mantle")
    for obj in S.parts:
        sub = obj.modifiers.get("Subdivision")
        levels = max(sub.render_levels if sub else 0, 1)
        if sub is not None:
            obj.modifiers.remove(sub)
        if len(obj.data.polygons) > 6 and not obj.name.startswith(("eye_", "tentacle_seam", "crown_seam")):
            bev = obj.modifiers.new("HeroBevel", "BEVEL")
            bev.width = 0.004
            bev.segments = 2
            bev.limit_method = "ANGLE"
            bev.angle_limit = math.radians(32.0)
        for poly in obj.data.polygons:
            poly.use_smooth = True
        sub = obj.modifiers.new("Subdivision", "SUBSURF")
        sub.levels = 0
        sub.render_levels = 2 if obj.name.startswith(two) else levels


def store_rest(objs) -> None:
    """A 'rest' point attribute on every part (bind-pose coordinates) for solid textures."""
    for obj in objs:
        me = obj.data
        if "rest" in me.attributes:
            continue
        attr = me.attributes.new("rest", "FLOAT_VECTOR", "POINT")
        co = [0.0] * (len(me.vertices) * 3)
        me.vertices.foreach_get("co", co)
        attr.data.foreach_set("vector", co)


def build_machine(coll) -> Dict[str, object]:
    S.style = "plain"
    S.collection = coll
    G.build_materials()
    D.build_rig()
    S.rig.data.pose_position = "REST"
    D.build_character()
    S.rig.data.pose_position = "POSE"
    store_rest(S.parts)
    mats = machine_materials()
    eye_mats = []
    for obj in S.parts:
        role = obj.data.materials[0].name.removeprefix("AB_")
        if obj.name.startswith("eye_") and role == "eye":
            m = mats["eye"].copy()
            m.name = f"AB_cg_{obj.name}"
            obj.data.materials[0] = m
            eye_mats.append((obj, m))
        else:
            obj.data.materials[0] = mats.get(role, mats["armor"])
        sub = obj.modifiers.get("Subdivision")
        if sub is None and not obj.name.startswith(("eye_bezel", "tentacle_seam")):
            sub = obj.modifiers.new("Subdivision", "SUBSURF")
            sub.levels = 0
            sub.render_levels = 1
    hero_pass()
    S.rig.location = (MACHINE_AT[0], MACHINE_AT[1], -18.0)
    S.rig.scale = (MACHINE_SCALE,) * 3
    return {"mats": mats, "eyes": eye_mats}


# --- Machine performance --------------------------------------------------------------

def machine_keys():
    """Keyed poses in the model's own terms (see the bone-axis notes in abyssal_model_v1)."""
    tf = D.tentacle_fan
    fold_w = D.IDLE_WHIP_L
    # Whips: rising beside the body, opening wide (fingers spread), hooking in (fingers curl),
    # then raised beside the reared mantle like a mantis's arms.
    rise_w = ((0.22, -0.10, -0.10), (0.40, -0.02, 0.20), (0.50, 0.05, 0.55), (0.50, 0.02, 0.90), (0.44, -0.06, 1.18), (0.36, -0.14, 1.36))
    rise_wr = ((-0.22, -0.08, -0.12), (-0.42, 0.00, 0.16), (-0.54, 0.08, 0.48), (-0.55, 0.06, 0.84), (-0.50, -0.02, 1.12), (-0.42, -0.10, 1.30))
    open_w = ((0.26, -0.08, -0.08), (0.54, 0.00, 0.16), (0.76, 0.06, 0.44), (0.88, 0.04, 0.78), (0.92, -0.04, 1.10), (0.92, -0.10, 1.40))
    curl_w = ((0.24, -0.08, -0.08), (0.48, 0.02, 0.22), (0.62, 0.06, 0.58), (0.60, 0.02, 0.94), (0.44, -0.12, 1.12), (0.26, -0.26, 1.06))
    tower_w = ((0.30, 0.02, -0.22), (0.56, 0.22, -0.34), (0.78, 0.50, -0.40), (0.88, 0.82, -0.34), (0.86, 1.08, -0.18), (0.70, 1.20, 0.02))
    tower_w2 = ((0.30, 0.04, -0.22), (0.58, 0.26, -0.32), (0.80, 0.56, -0.36), (0.90, 0.88, -0.28), (0.84, 1.12, -0.10), (0.64, 1.20, 0.08))
    mirror = D.mirror_points
    fold_t = D.BOOST_TENTACLES
    rise_t = tf(30.0, -16.0, per_spread=4.0, growth=1.2)
    spread_t = tf(58.0, -5.0, per_spread=9.0, growth=1.0)
    curl_t = tf(40.0, -36.0, per_spread=-4.0, growth=1.22)
    tower_t = tf(46.0, -20.0, per_spread=6.0, growth=1.2)

    def P(body_pitch, whl, whr, tent, eyes=0.0, fin=(4.0, 0.0), extra=None):
        body = {"body": (body_pitch, 0.0, 0.0), "eyes": (eyes, 0.0, 0.0), **D.fins(*fin)}
        if extra:
            body.update(extra)
        return D.compose(body, whip_l=whl, whip_r=whr, tentacles=tent)

    K = G.Key
    keys = [
        K(226, P(6.0, fold_w, None, fold_t)),
        K(M_WHIPS, P(6.0, fold_w, None, fold_t)),
        K(272, P(7.0, rise_w, rise_wr, fold_t)),
        K(M_TENT + 22, P(8.0, rise_w, rise_wr, rise_t)),
        K(P_SPREAD + 10, P(8.0, open_w, mirror(open_w), spread_t)),
        K(P_WORK + 8, P(8.0, open_w, mirror(open_w), spread_t)),
        K(P_CURL + 12, P(10.0, curl_w, mirror(curl_w), curl_t)),
        K(M_REAR + 18, P(30.0, curl_w, mirror(curl_w), curl_t, eyes=-8.0, fin=(10.0, -4.0))),
        K(M_CROWN + 8, P(50.0, tower_w, mirror(tower_w2), tower_t, eyes=-22.0, fin=(14.0, -6.0))),
        K(M_TOP, P(60.0, tower_w, mirror(tower_w2), tower_t, eyes=-26.0, fin=(10.0, -2.0))),
        K(V3_END + 8, P(57.0, tower_w2, mirror(tower_w), tf(48.0, -22.0, per_spread=6.0, growth=1.2), eyes=-28.0, fin=(12.0, -2.0))),
        # v4, the ring-out: it towers and settles, a degree or two lower; nothing new happens.
        K(END + 8, P(55.5, tower_w2, mirror(tower_w2), tf(47.0, -23.0, per_spread=6.0, growth=1.2), eyes=-28.5, fin=(11.0, -2.5))),
    ]
    return keys


def machine_height(frame: float) -> float:
    """World z of the rig origin (the eye cluster sits 9 m above it)."""
    pts = ((226, -18.0), (M_WHIPS, -17.0), (274, -13.6), (P_WORK, -11.3), (M_REAR, -11.6), (M_CROWN, -8.6), (M_TOP, -4.4), (M_TOP + 14, -4.7), (V3_END + 10, -4.5), (END + 10, -4.58))
    if frame <= pts[0][0]:
        return pts[0][1]
    for (f0, z0), (f1, z1) in zip(pts, pts[1:]):
        if frame <= f1:
            x = (frame - f0) / (f1 - f0)
            return lerp(z0, z1, smoother(x))
    return pts[-1][1]


def machine_poses() -> Dict[int, Dict[str, Tuple[float, float, float]]]:
    keys = machine_keys()
    frames = list(range(220, END + 3))
    targets = []
    lag = 4.0   # the arms answer the fingers a beat behind
    for f in frames:
        pose = G.sample_keys(keys, f)
        # During the gesture each pair of short arms follows one finger: index -> the
        # dorsal pair, middle -> the middle pair, ring -> the ventral pair; the spread fans
        # them all. Blended in and out around shot 3B.
        w = smooth((f - (P_SPREAD - 8)) / 8.0) * (1.0 - smooth((f - (M_REAR + 6)) / 14.0))
        if w > 0.0:
            sp, cu = gesture(f - lag)
            pairs = {p + 1: (lerp(-6.0, -30.0, max(0.0, cu[fn])) - 4.0, lerp(-10.0, -40.0, max(-0.15, cu[fn]))) for p, fn in enumerate(FINGER_ORDER[:3])}
            finger_t = D.tentacle_fan(lerp(28.0, 64.0, sp), -14.0, per_spread=lerp(3.0, 10.0, sp), growth=1.18, pairs=pairs)
            for name, value in finger_t.items():
                base = pose.get(name, (0.0, 0.0, 0.0))
                pose[name] = tuple(lerp(b, v, w) for b, v in zip(base, value))
        phase = (f - 220) / 96.0
        pose = G.add_pose(pose, S.hover_motion(phase, 0.9 if f > M_WHIPS else 0.2))
        pose.pop("_loc", None)
        targets.append(pose)
    sprung = G.simulate_springs(targets, False, 0.5)
    return dict(zip(frames, sprung))


def bake_machine(poses) -> None:
    rig = S.rig
    rig.animation_data_create()
    for f, pose in poses.items():
        D.apply_pose(pose)
        for pb in rig.pose.bones:
            pb.keyframe_insert("rotation_euler", frame=f)
            if pb.name.startswith("whip"):
                pb.keyframe_insert("location", frame=f)
        rig.location.z = machine_height(f)
        rig.keyframe_insert("location", frame=f)
    rig.location.z = machine_height(230)
    rig.keyframe_insert("location", frame=1)
    # Hidden while it lies deep under the oil (saves the wide shots).
    for obj in [rig] + S.parts:
        obj.hide_render = True
        obj.keyframe_insert("hide_render", frame=1)
        obj.hide_render = False
        obj.keyframe_insert("hide_render", frame=M_WHIPS - 4)


def key_machine_eyes(eye_mats, light) -> None:
    order = sorted(eye_mats, key=lambda om: (om[0].name.split("_")[1].split(".")[0], om[0].name))
    rng = random.Random(3)
    rng.shuffle(order)
    for i, (obj, mat) in enumerate(order):
        sock = mat.node_tree.nodes["Emission"].inputs["Strength"]
        on = M_EYES + i * 1.6 + rng.uniform(0, 2)
        # v4: the flare peaks on M_FLARE, the score's last hit (v3 ramped 4 frames to M_FLARE + 2),
        # then the afterglow eases down with the ring-out to a steady glow; they never go out.
        key_value(sock, [(1, 0.0), (on - 1, 0.0), (on + 2, 14.0), (on + 6, 5.0), (M_FLARE - 2, 5.5), (M_FLARE, 22.0),
                         (M_FLARE + 8, 12.0), (M_FLARE + 30, 9.0), (END, 8.0)])
    key = light.data
    for f, e in ((1, 0.0), (M_EYES, 0.0), (M_EYES + 20, 2.2e4), (M_FLARE - 2, 2.4e4), (M_FLARE, 6.0e4), (M_FLARE + 8, 3.8e4),
                 (M_FLARE + 30, 3.2e4), (END, 3.0e4)):
        key.energy = e
        key.keyframe_insert("energy", frame=f)


# --------------------------------------------------------------------------------------
# The pilot (contract: PILOT_abyssal / PILOT_abyssal_rig, real metres, facing -Y)
# --------------------------------------------------------------------------------------

FINGERS = ("thumb", "index", "middle", "ring", "pinky")


def proxy_bones() -> List[Tuple[str, Tuple[float, float, float], Tuple[float, float, float], Optional[str], Tuple[float, float, float]]]:
    """(name, head, tail, parent, roll hint for the bone's Z axis). Heavyset, 1.82 m."""
    bones = [
        ("root", (0, 0, 0), (0, 0.25, 0), None, (0, 0, 1)),
        ("hips", (0, 0.01, 0.98), (0, 0.01, 1.12), "root", (0, -1, 0)),
        ("spine", (0, 0.01, 1.12), (0, 0.0, 1.32), "hips", (0, -1, 0)),
        ("chest", (0, 0.0, 1.32), (0, 0.01, 1.50), "spine", (0, -1, 0)),
        ("neck", (0, 0.01, 1.50), (0, -0.005, 1.60), "chest", (0, -1, 0)),
        ("head", (0, -0.005, 1.60), (0, -0.005, 1.82), "neck", (0, -1, 0)),
        ("jaw", (0, 0.0, 1.66), (0, -0.10, 1.60), "head", (0, 0, -1)),
    ]
    for s, x in (("L", 1.0), ("R", -1.0)):
        bones.append((f"eye.{s}", (0.036 * x, -0.085, 1.715), (0.036 * x, -0.12, 1.715), "head", (0, 0, 1)))
        bones += [
            (f"shoulder.{s}", (0.04 * x, 0.0, 1.47), (0.22 * x, 0.01, 1.48), "chest", (0, 0, 1)),
            (f"upper_arm.{s}", (0.24 * x, 0.01, 1.46), (0.36 * x, 0.03, 1.17), f"shoulder.{s}", (0, -1, 0)),
            (f"forearm.{s}", (0.36 * x, 0.03, 1.17), (0.42 * x, -0.02, 0.92), f"upper_arm.{s}", (0, -1, 0)),
            (f"hand.{s}", (0.42 * x, -0.02, 0.92), (0.44 * x, -0.025, 0.83), f"forearm.{s}", (-x, 0, 0)),
            (f"thigh.{s}", (0.12 * x, 0.01, 0.98), (0.13 * x, 0.0, 0.52), "hips", (0, -1, 0)),
            (f"shin.{s}", (0.13 * x, 0.0, 0.52), (0.13 * x, 0.03, 0.09), f"thigh.{s}", (0, -1, 0)),
            (f"foot.{s}", (0.13 * x, 0.03, 0.09), (0.14 * x, -0.10, 0.03), f"shin.{s}", (0, 0, 1)),
            (f"toe.{s}", (0.14 * x, -0.10, 0.03), (0.145 * x, -0.16, 0.02), f"foot.{s}", (0, 0, 1)),
        ]
        # Fingers hang from the hand, the palm facing the thigh (its Z axis points palm-side).
        knuckle_z = 0.83
        layout = {"index": (-0.032, 0.040), "middle": (-0.011, 0.045), "ring": (0.010, 0.042), "pinky": (0.029, 0.034)}
        for f, (dy, seg) in layout.items():
            head = Vector((0.445 * x, -0.025 + dy, knuckle_z))
            parent = f"hand.{s}"
            for k in range(3):
                l = seg * (1.0, 0.68, 0.55)[k]
                tail = head + Vector((0.004 * x, 0.0, -l))
                bones.append((f"{f}.0{k + 1}.{s}", tuple(head), tuple(tail), parent, (-x, 0, 0)))
                parent, head = f"{f}.0{k + 1}.{s}", tail
        head = Vector((0.425 * x, -0.06, 0.90))
        parent = f"hand.{s}"
        for k, l in enumerate((0.035, 0.032, 0.028)):
            tail = head + Vector((0.008 * x, -0.018, -l))
            bones.append((f"thumb.0{k + 1}.{s}", tuple(head), tuple(tail), parent, (-x, 0.5, 0)))
            parent, head = f"thumb.0{k + 1}.{s}", tail
    return bones


def pilot_materials() -> Dict[str, object]:
    mats = {}
    for role in ("skin", "suit", "cable", "port", "eye"):
        mat, nb, out = new_material(f"PILOT_abyssal_{role}")
        space = nb.node("ShaderNodeTexCoord")
        space.object = bpy.data.objects.get("PILOT_abyssal_space")
        body = space.outputs["Object"]
        geo = nb.node("ShaderNodeNewGeometry")
        wz = nb.sep(geo.outputs["Position"])[2]
        if role == "skin":
            mott = nb.noise(body, 60.0, detail=4.0)
            pores = nb.noise(body, 420.0, detail=1.0)
            col = nb.mix(nb.maprange(mott, 0.35, 0.65, 0.0, 1.0), srgb("#c9aea0"), srgb("#a88878"))
            bsdf = nb.principled(Base_Color=col, Roughness=nb.maprange(mott, 0.3, 0.7, 0.28, 0.42), Subsurface_Weight=0.35, Specular_IOR_Level=0.45)
            bsdf.inputs["Subsurface Radius"].default_value = (0.010, 0.004, 0.0025)
            nb.link(nb.bump(nb.math("ADD", pores, nb.math("MULTIPLY", mott, 0.5)), 0.15, 0.001), bsdf.inputs["Normal"])
        elif role == "suit":
            _, _, bz = nb.sep(body)
            ribs = nb.math("SINE", nb.math("MULTIPLY", bz, 140.0))
            bsdf = nb.principled(Base_Color=srgb("#121417"), Roughness=0.38, Specular_IOR_Level=0.5, Coat_Weight=0.4, Coat_Roughness=0.15)
            nb.link(nb.bump(ribs, 0.35, 0.003), bsdf.inputs["Normal"])
        elif role == "cable":
            bsdf = nb.principled(Base_Color=srgb("#0c0d0f"), Roughness=0.3, Metallic=0.3, Coat_Weight=0.5)
        elif role == "port":
            bsdf = nb.principled(Base_Color=srgb("#2a2d31"), Roughness=0.25, Metallic=0.9)
        else:
            tc = nb.node("ShaderNodeTexCoord")
            _, y, _ = nb.sep(nb.vmath("SCALE", tc.outputs["Object"], scale=1.0 / 0.0125))
            iris = nb.smoothstep(-0.62, -0.78, y)
            pupil = nb.smoothstep(-0.88, -0.94, y)
            col = nb.mix(iris, srgb("#d8d2c8"), srgb("#3a4a46"))
            col = nb.mix(pupil, col, (0.002, 0.002, 0.002, 1.0))
            bsdf = nb.principled(Base_Color=col, Roughness=0.02, Specular_IOR_Level=0.9, Coat_Weight=1.0, Coat_Roughness=0.0)
            nb.link(bsdf.outputs[0], out.inputs["Surface"])
            mats[role] = mat
            continue
        drain = nb.value(0.0, "drain")
        mask = coat_mask(nb, body, wz, 22.0, 0.55, drain)
        nb.link(coated(nb, bsdf.outputs[0], mask, body, 0.02), out.inputs["Surface"])
        mats[role] = mat
    return mats


def _sphere(name: str, radii, segs: int = 24, rings: int = 16):
    mesh = bpy.data.meshes.new(name)
    verts, faces = [], []
    for j in range(rings + 1):
        v = math.pi * j / rings
        for i in range(segs):
            u = 2 * math.pi * i / segs
            verts.append((radii[0] * math.sin(v) * math.cos(u), radii[1] * math.sin(v) * math.sin(u), radii[2] * math.cos(v)))
    for j in range(rings):
        for i in range(segs):
            faces.append((j * segs + i, j * segs + (i + 1) % segs, (j + 1) * segs + (i + 1) % segs, (j + 1) * segs + i))
    mesh.from_pydata(verts, [], faces)
    mesh.polygons.foreach_set("use_smooth", [True] * len(faces))
    mesh.validate()
    return mesh


def build_proxy_pilot(coll):
    """A heavyset mannequin on the contract's bones: shaped primitives parented to bones."""
    data = bpy.data.armatures.new("PILOT_abyssal_rig")
    rig = bpy.data.objects.new("PILOT_abyssal_rig", data)
    coll.objects.link(rig)
    bpy.context.view_layer.objects.active = rig
    bpy.ops.object.mode_set(mode="EDIT")
    for name, head, tail, parent, roll in proxy_bones():
        b = data.edit_bones.new(name)
        b.head, b.tail = head, tail
        b.align_roll(Vector(roll))
        if parent:
            b.parent = data.edit_bones[parent]
    bpy.ops.object.mode_set(mode="OBJECT")
    for pb in rig.pose.bones:
        pb.rotation_mode = "XYZ"
    mats = pilot_materials()

    def part(name, bone, radii, centre, mat, rot=(0.0, 0.0, 0.0), segs=24, rings=16):
        obj = bpy.data.objects.new(f"PILOT_{name}", _sphere(name, radii, segs, rings))
        coll.objects.link(obj)
        obj.data.materials.append(mats[mat])
        b = data.bones[bone]
        obj.matrix_world = Matrix.Translation(centre) @ Matrix.Rotation(rot[0], 4, "X") @ Matrix.Rotation(rot[1], 4, "Y") @ Matrix.Rotation(rot[2], 4, "Z")
        world = obj.matrix_world.copy()
        obj.parent = rig
        obj.parent_type = "BONE"
        obj.parent_bone = bone
        obj.matrix_parent_inverse = (rig.matrix_world @ b.matrix_local @ Matrix.Translation((0.0, b.length, 0.0))).inverted()
        obj.matrix_basis = world
        sub = obj.modifiers.new("Subdivision", "SUBSURF")
        sub.levels = 0
        sub.render_levels = 1
        return obj

    def limb(name, bone, r0, r1, mat, inset=0.0):
        b = data.bones[bone]
        h, t = b.head_local, b.tail_local
        mid = (h + t) / 2
        axis = (t - h).normalized()
        rot = Vector((0, 0, 1)).rotation_difference(axis).to_euler()
        L = (t - h).length / 2 + inset
        obj = part(name, bone, (r0, r1 if r1 else r0, L), mid, mat)
        obj.matrix_basis = Matrix.Translation(mid) @ rot.to_matrix().to_4x4()
        return obj

    V = Vector
    # Torso: a heavy belly and barrel chest under the ribbed suit.
    part("belly", "spine", (0.25, 0.21, 0.22), V((0, -0.035, 1.14)), "suit")
    part("pelvis", "hips", (0.22, 0.17, 0.14), V((0, 0.01, 1.0)), "suit")
    part("chest", "chest", (0.255, 0.18, 0.2), V((0, -0.005, 1.38)), "suit")
    part("traps", "chest", (0.21, 0.13, 0.08), V((0, 0.02, 1.48)), "suit")
    part("collar", "neck", (0.12, 0.115, 0.035), V((0, 0.0, 1.52)), "cable", segs=24, rings=8)
    part("neck", "neck", (0.085, 0.085, 0.07), V((0, 0.0, 1.565)), "skin")
    # Head: a big bald dome, heavy brow, jowls on the jaw.
    part("skull", "head", (0.093, 0.108, 0.118), V((0, 0.0, 1.725)), "skin")
    part("brow", "head", (0.075, 0.03, 0.02), V((0, -0.083, 1.745)), "skin")
    part("cheeks", "head", (0.088, 0.075, 0.05), V((0, -0.045, 1.66)), "skin")
    part("jowls", "jaw", (0.095, 0.08, 0.055), V((0, -0.035, 1.615)), "skin")
    part("chin", "jaw", (0.04, 0.035, 0.03), V((0, -0.085, 1.605)), "skin")
    part("nose", "head", (0.017, 0.025, 0.032), V((0, -0.1, 1.69)), "skin", rot=(0.3, 0, 0))
    part("lip", "jaw", (0.03, 0.012, 0.008), V((0, -0.093, 1.638)), "skin")
    for s, x in (("L", 1.0), ("R", -1.0)):
        part(f"ear.{s}", "head", (0.012, 0.024, 0.033), V((0.094 * x, 0.0, 1.705)), "skin")
        part(f"eye.{s}", f"eye.{s}", (0.0125, 0.0125, 0.0125), V((0.036 * x, -0.085, 1.715)), "eye")
        part(f"lid.{s}", "head", (0.018, 0.012, 0.007), V((0.036 * x, -0.087, 1.731)), "skin")
        part(f"bag.{s}", "head", (0.017, 0.010, 0.006), V((0.036 * x, -0.088, 1.700)), "skin")
        limb(f"delt.{s}", f"shoulder.{s}", 0.1, 0.1, "suit", inset=0.03)
        part(f"pad.{s}", f"shoulder.{s}", (0.11, 0.1, 0.06), V((0.21 * x, 0.01, 1.47)), "suit")
        limb(f"upper_arm.{s}", f"upper_arm.{s}", 0.075, 0.075, "suit", inset=0.03)
        limb(f"forearm.{s}", f"forearm.{s}", 0.062, 0.062, "suit", inset=0.03)
        limb(f"glove.{s}", f"hand.{s}", 0.022, 0.048, "skin", inset=0.012)
        limb(f"thigh.{s}", f"thigh.{s}", 0.12, 0.12, "suit", inset=0.04)
        limb(f"shin.{s}", f"shin.{s}", 0.075, 0.075, "suit", inset=0.02)
        limb(f"foot.{s}", f"foot.{s}", 0.05, 0.04, "suit", inset=0.03)
        for f in FINGERS:
            for k in range(3):
                bn = f"{f}.0{k + 1}.{s}"
                r = (0.011 if f != "pinky" else 0.0095) * (1.0, 0.92, 0.84)[k] * (1.15 if f == "thumb" else 1.0)
                limb(f"{f}{k + 1}.{s}", bn, r, r, "skin", inset=r * 0.6)
    # The chest port and the cables biting into the collar.
    port = part("port", "chest", (0.055, 0.03, 0.055), V((0, -0.175, 1.38)), "port")
    part("port_eye", "chest", (0.032, 0.012, 0.032), V((0, -0.2, 1.38)), "cable")
    for k, (x0, z0, x1, y1, z1) in enumerate(((0.07, 1.53, 0.16, -0.16, 1.3), (-0.07, 1.53, -0.18, -0.15, 1.28), (0.1, 1.52, 0.24, 0.1, 1.35), (-0.1, 1.52, -0.25, 0.1, 1.33), (0.03, 1.5, 0.06, -0.19, 1.44))):
        mb = MB()
        a, c = Vector((x0, -0.06, z0)), Vector((x1, y1, z1))
        b = (a + c) / 2 + Vector((0.0, -0.08, 0.04))
        pts = [(1 - t) ** 2 * a + 2 * (1 - t) * t * b + t * t * c for t in (i / 10 for i in range(11))]
        mb.tube(pts, 0.017, sides=10)
        obj = mb.build(f"PILOT_cable_{k}", [mats["cable"]], coll, smooth_shade=True)
        bb = data.bones["chest"]
        obj.parent = rig
        obj.parent_type = "BONE"
        obj.parent_bone = "chest"
        obj.matrix_parent_inverse = (rig.matrix_world @ bb.matrix_local @ Matrix.Translation((0.0, bb.length, 0.0))).inverted()
    del port
    return rig


def load_pilot(coll):
    """Prefer the real pilot (pilots/pilot_abyssal.blend), then the pilots agent's proxy,
    then the proxy built here. Returns (rig, source)."""
    blend = PILOT_BLEND or PILOTS_DIR / "pilot_abyssal.blend"
    if PILOT_BLEND is not None and not blend.exists():
        raise SystemExit(f"--pilot-blend {blend} not found")
    helper = PILOTS_DIR / "gw_pilots.py"
    if helper.exists():
        sys.path.insert(0, str(PILOTS_DIR))
        try:
            import gw_pilots  # type: ignore
            if blend.exists():
                gw_pilots.load_pilot("abyssal", path=str(blend))
                source = f"{blend.name} via gw_pilots"
            else:
                gw_pilots.build_proxy_pilot("abyssal")
                source = "gw_pilots proxy"
            rig = bpy.data.objects.get("PILOT_abyssal_rig")
            if rig is not None:
                return rig, source
        except Exception as exc:  # fall through to the local proxy
            print("PILOT gw_pilots failed:", exc)
    if blend.exists():
        with bpy.data.libraries.load(str(blend), link=False) as (src, dst):
            dst.collections = [c for c in src.collections if c == "PILOT_abyssal"]
        for c in dst.collections:
            bpy.context.scene.collection.children.link(c)
        rig = bpy.data.objects.get("PILOT_abyssal_rig")
        if rig is not None:
            return rig, "pilot_abyssal.blend"
    return build_proxy_pilot(coll), "local proxy"


# --- Measuring and dressing whichever pilot loaded --------------------------------------

PM: Dict[str, object] = {}

# Degrees at joints .01/.02/.03 for curl = 1 (as gw_pilots.FIST, so poses match its helpers).
FIST = {"thumb": (25.0, 35.0, 55.0), "index": (75.0, 95.0, 65.0), "middle": (80.0, 95.0, 65.0), "ring": (85.0, 95.0, 65.0), "pinky": (88.0, 95.0, 65.0)}
SPREAD_SCALE = {"thumb": 0.8, "index": 1.0, "middle": 0.15, "ring": 0.6, "pinky": 1.1}


def pilot_meshes(rig):
    return [o for o in bpy.data.objects if o.type == "MESH" and o.parent == rig]


def measure_pilot(rig) -> None:
    """Heights and waterline cross-sections from the rest mesh, so the rise, the meniscus and
    the hand targets fit any pilot (the local proxy, gw_pilots' proxy or the real one)."""
    import numpy as np

    bpy.context.view_layer.update()
    pts = []
    for o in pilot_meshes(rig):
        co = np.empty(len(o.data.vertices) * 3)
        o.data.vertices.foreach_get("co", co)
        m = np.array(o.matrix_world)
        pts.append(co.reshape(-1, 3) @ m[:3, :3].T + m[:3, 3])
    P = np.concatenate(pts)
    top = float(P[:, 2].max())
    rows = []
    for h in np.arange(top, top * 0.45, -0.015):
        sl = P[(np.abs(P[:, 2] - h) < 0.01) & (np.abs(P[:, 0]) < 0.42)]
        if len(sl) < 4:
            continue
        y0, y1 = float(sl[:, 1].min()), float(sl[:, 1].max())
        rows.append((float(h), float(np.abs(sl[:, 0]).max()), (y1 - y0) / 2.0, (y1 + y0) / 2.0))
    b = rig.data.bones
    sh = b["upper_arm.R"].head_local
    hand_l = b["hand.L"].head_local
    PM.update(top=top, eye=float(b["eye.L"].head_local.z), sh=Vector(sh), rows=rows,
              apose=(b["upper_arm.L"].head_local.z - hand_l.z) < 0.55, front=float(P[(np.abs(P[:, 2] - (sh.z - 0.1)) < 0.02) & (np.abs(P[:, 0]) < 0.2)][:, 1].min()))
    print(f"PILOT top {top:.3f} eyes {PM['eye']:.3f} shoulder {tuple(round(v, 3) for v in sh)} A-pose {PM['apose']}")


def _spread_sign(rig, finger: str, side: str) -> float:
    """+1 or -1: the local-Z rotation sign that fans a finger away from the middle finger."""
    b = rig.data.bones
    if finger == "middle":
        away = -(b[f"index.01.{side}"].head_local - b[f"middle.01.{side}"].head_local)
    else:
        away = b[f"{finger}.01.{side}"].head_local - b[f"middle.01.{side}"].head_local
    x_axis = b[f"{finger}.01.{side}"].matrix_local.to_3x3().col[0]
    return 1.0 if (-x_axis).dot(away) > 0 else -1.0


def hand_dict(rig, curl: float, spread: float, thumb: Optional[float] = None, profile=(1.0, 1.0, 1.0), stagger: float = 0.0, side: str = "R"):
    """gw_pilots.hand_pose as a pose dict (degrees), so it can be keyed, lagged and sprung."""
    out = {}
    for i, f in enumerate(("index", "middle", "ring", "pinky")):
        c = curl + stagger * i / 3.0
        sgn = _spread_sign(rig, f, side)
        for j in range(3):
            out[f"{f}.0{j + 1}.{side}"] = (FIST[f][j] * c * profile[j], 0.0, spread * SPREAD_SCALE[f] * sgn if j == 0 else 0.0)
    tc = curl * 0.6 if thumb is None else thumb
    sgn = _spread_sign(rig, "thumb", side)
    for j in range(3):
        out[f"thumb.0{j + 1}.{side}"] = (FIST["thumb"][j] * tc, 0.0, spread * SPREAD_SCALE["thumb"] * sgn if j == 0 else 0.0)
    return out


def pilot_cg_material(name: str, skin_attr: Optional[str]):
    """Pale skin and the dark ribbed suit (split by a skin-weight attribute on proxies), under
    a coat of crude that sheets off as he rises."""
    mat, nb, out = new_material(name)
    space = nb.node("ShaderNodeTexCoord")
    space.object = bpy.data.objects.get("PILOT_abyssal_space")
    body = space.outputs["Object"]
    geo = nb.node("ShaderNodeNewGeometry")
    wz = nb.sep(geo.outputs["Position"])[2]
    mott = nb.noise(body, 60.0, detail=4.0)
    pores = nb.noise(body, 420.0, detail=1.0)
    col = nb.mix(nb.maprange(mott, 0.35, 0.65, 0.0, 1.0), srgb("#c9aea0"), srgb("#a07e70"))
    skin = nb.principled(Base_Color=col, Roughness=nb.maprange(mott, 0.3, 0.7, 0.26, 0.4), Subsurface_Weight=0.35, Specular_IOR_Level=0.45)
    skin.inputs["Subsurface Radius"].default_value = (0.010, 0.004, 0.0025)
    nb.link(nb.bump(nb.math("ADD", pores, nb.math("MULTIPLY", mott, 0.5)), 0.12, 0.001), skin.inputs["Normal"])
    _, _, bz = nb.sep(body)
    ribs = nb.math("SINE", nb.math("MULTIPLY", bz, 140.0))
    suit = nb.principled(Base_Color=srgb("#111316"), Roughness=0.36, Specular_IOR_Level=0.5, Coat_Weight=0.4, Coat_Roughness=0.15)
    nb.link(nb.bump(ribs, 0.35, 0.003), suit.inputs["Normal"])
    mix = nb.node("ShaderNodeMixShader")
    if skin_attr:
        w = nb.node("ShaderNodeAttribute", attribute_type="GEOMETRY", attribute_name=skin_attr).outputs["Fac"]
        nb.link(nb.smoothstep(0.35, 0.65, w), mix.inputs[0])
    else:
        mix.inputs[0].default_value = 1.0
    nb.link(suit.outputs[0], mix.inputs[1])
    nb.link(skin.outputs[0], mix.inputs[2])
    drain = nb.value(0.0, "drain")
    mask = coat_mask(nb, body, wz, 22.0, 0.55, drain)
    nb.link(coated(nb, mix.outputs[0], mask, body, 0.02), out.inputs["Surface"])
    return mat


def wrap_with_coat(mat) -> None:
    """Real pilot: keep its own shading, put the crude coat over it (every output node, once)."""
    nt = mat.node_tree
    if nt is None or "drain" in nt.nodes:
        return
    nb = NB(nt)
    space = nb.node("ShaderNodeTexCoord")
    space.object = bpy.data.objects.get("PILOT_abyssal_space")
    geo = nb.node("ShaderNodeNewGeometry")
    drain = nb.value(0.0, "drain")
    mask = coat_mask(nb, space.outputs["Object"], nb.sep(geo.outputs["Position"])[2], 22.0, 0.55, drain)
    for out in [n for n in nt.nodes if n.type == "OUTPUT_MATERIAL"]:
        if out.inputs["Surface"].links:
            src = out.inputs["Surface"].links[0].from_socket
            nb.link(coated(nb, src, mask, space.outputs["Object"], 0.02), out.inputs["Surface"])


SKIN_BONES = ("head", "neck", "jaw", "eye.", "hand.", "thumb.", "index.", "middle.", "ring.", "pinky.")


def dress_pilot(rig, coll) -> None:
    proxy = bool(rig.get("gw_pilot_proxy", True))
    eye_mat = None
    for o in pilot_meshes(rig):
        if "eye" in o.name.lower() and len(o.data.vertices) < 2000:
            if eye_mat is None:
                eye_mat, nb, out = new_material("PILOT_abyssal_eye_wet")
                nb.link(nb.principled(Base_Color=(0.02, 0.025, 0.022, 1.0), Roughness=0.03, Specular_IOR_Level=0.9, Coat_Weight=1.0, Coat_Roughness=0.0).outputs[0], out.inputs["Surface"])
            if proxy:
                o.data.materials.clear()
                o.data.materials.append(eye_mat)
            continue
        if not proxy:
            for m in o.data.materials:
                if m and m.node_tree and not m.name.endswith(("glow", "hole", "mouth")):
                    wrap_with_coat(m)
            continue
        if o.name.startswith("PILOT_") and any(m and m.name.startswith("PILOT_abyssal_") and m.name.split("_")[-1] in ("skin", "suit", "cable", "port") for m in o.data.materials):
            continue   # the local proxy already wears its own coated materials
        # gw_pilots proxy: one mesh, one tint. Split skin from suit by bone weights.
        import numpy as np

        groups = {vg.index: vg.name for vg in o.vertex_groups}
        skin = np.zeros(len(o.data.vertices), dtype=np.float32)
        for v in o.data.vertices:
            for g in v.groups:
                if groups.get(g.group, "").startswith(SKIN_BONES):
                    skin[v.index] += g.weight
        attr = o.data.attributes.new("skin_w", "FLOAT", "POINT")
        attr.data.foreach_set("value", np.clip(skin, 0, 1))
        o.data.materials.clear()
        o.data.materials.append(pilot_cg_material("PILOT_abyssal_cg", "skin_w"))
    # The concept's suit details: a collar ring and the round chest port, on the chest bone.
    if proxy and "PILOT_collar" not in bpy.data.objects:
        mats = {}
        for role, col, rough, metal in (("cable", "#0c0d0f", 0.3, 0.3), ("port", "#2a2d31", 0.25, 0.9)):
            m, nb, out = new_material(f"PILOT_abyssal_{role}")
            nb.link(nb.principled(Base_Color=srgb(col), Roughness=rough, Metallic=metal, Coat_Weight=0.5).outputs[0], out.inputs["Surface"])
            mats[role] = m
        b = rig.data.bones
        neck = b["neck"].head_local
        for name, bone, radii, centre in (
            ("collar", "chest", (0.125, 0.11, 0.03), Vector((0.0, neck.y + 0.005, neck.z + 0.005))),
            ("port", "chest", (0.05, 0.03, 0.05), Vector((0.0, PM["front"] + 0.012, PM["sh"].z - 0.12))),
            ("port_eye", "chest", (0.03, 0.012, 0.03), Vector((0.0, PM["front"] - 0.012, PM["sh"].z - 0.12))),
        ):
            obj = bpy.data.objects.new(f"PILOT_{name}", _sphere(name, radii))
            coll.objects.link(obj)
            obj.data.materials.append(mats["cable" if name != "port" else "port"])
            bb = b[bone]
            obj.parent = rig
            obj.parent_type = "BONE"
            obj.parent_bone = bone
            obj.matrix_parent_inverse = (rig.matrix_world @ bb.matrix_local @ Matrix.Translation((0.0, bb.length, 0.0))).inverted()
            obj.matrix_basis = Matrix.Translation(centre)


# --- Pilot performance ----------------------------------------------------------------

PSPRINGS = {"neck": (2.2, 0.7), "head": (1.8, 0.62), "shoulder.R": (2.6, 0.7), "hand.R": (3.0, 0.55), "_ik": (2.4, 0.72)}
for _f in FINGERS:
    for _k in range(3):
        PSPRINGS[f"{_f}.0{_k + 1}.R"] = (4.2 - _k * 0.5, 0.5)


def finger_pose(curl: float, spread: float, thumb_curl: float = None) -> Dict[str, Tuple[float, float, float]]:
    """Right hand: curl (deg per joint) bends toward the palm; spread fans the fingers."""
    out = {}
    fan = {"index": -1.0, "middle": -0.25, "ring": 0.45, "pinky": 1.1}
    for f, w in fan.items():
        c = curl * (1.0 + 0.08 * (f == "pinky"))
        out[f"{f}.01.R"] = (c * 0.8, 0.0, spread * w)
        out[f"{f}.02.R"] = (c * 1.1, 0.0, 0.0)
        out[f"{f}.03.R"] = (c * 0.9, 0.0, 0.0)
    tc = curl * 0.6 if thumb_curl is None else thumb_curl
    out["thumb.01.R"] = (tc * 0.5, 0.0, -spread * 0.9)
    out["thumb.02.R"] = (tc, 0.0, 0.0)
    out["thumb.03.R"] = (tc * 0.8, 0.0, 0.0)
    return out


# The hand's local rotation that turns the raised hand palm down; solved against the IK
# forearm after a first bake (solve_palm_down), so it fits whichever pilot loaded.
PALM_DOWN = (-12.0, 0.0, 0.0)


def solve_palm_down(rig) -> Tuple[float, float, float]:
    """Euler XYZ (degrees) for hand.R so the hand points forward and a little out and down,
    with the palm (its local +Z, the side the fingers curl toward) facing the oil."""
    from mathutils import Matrix as M3

    bpy.context.scene.frame_set(P_WORK)
    pb = rig.pose.bones["hand.R"]
    fore = rig.pose.bones["forearm.R"]
    rest_off = (fore.bone.matrix_local.inverted() @ pb.bone.matrix_local).to_3x3()
    parent = (rig.matrix_world @ fore.matrix).to_3x3().normalized()
    y = Vector((-0.28, -1.0, -0.22)).normalized()
    z = Vector((0.0, 0.0, -1.0))
    z = (z - y * z.dot(y)).normalized()
    x = y.cross(z)
    want = M3((x, y, z)).transposed()
    local = (parent @ rest_off).inverted() @ want
    e = local.to_euler("XYZ")
    return tuple(math.degrees(v) for v in e)


def pilot_keys(rig):
    K = G.Key
    T = PM["top"]
    sh = PM["sh"]
    relax = hand_dict(rig, 0.18, 0.0)
    flat = hand_dict(rig, 0.04, 5.0, profile=(1.0, 0.8, 0.6))
    spread = hand_dict(rig, -0.12, 24.0, thumb=-0.2, profile=(1.0, 0.6, 0.4))
    claw = hand_dict(rig, 0.75, 11.0, thumb=0.5, profile=(0.35, 0.9, 1.25), stagger=0.15)
    claw2 = hand_dict(rig, 0.8, 10.0, thumb=0.55, profile=(0.35, 0.9, 1.25), stagger=0.15)
    belly = -0.535 * T
    rest_ik = (sh.x - 0.40, sh.y, 0.46 * T)   # hanging at his side under the oil, clear of the belly
    mid_ik = (sh.x - 0.40, sh.y - 0.20, sh.z - 0.16)   # out to his side, clear of the belly
    up_ik = (sh.x - 0.16, sh.y - 0.40, sh.z + 0.09)
    up_ik2 = (up_ik[0], up_ik[1] - 0.01, up_ik[2] + 0.02)
    up_ik3 = (up_ik[0], up_ik[1] + 0.01, up_ik[2] - 0.03)
    larm = {}
    if PM["apose"]:   # bring an A-posed left arm down to his side, under the oil
        larm = {"upper_arm.L": (8.0, 0.0, -34.0), "forearm.L": (12.0, 0.0, 0.0), "hand.L": (0.0, 0.0, 0.0)}

    def P(rise, head=0.0, neck=0.0, spine=0.0, ik=rest_ik, hand=(0.0, 0.0, 0.0), fingers=relax, chest=0.0, turn=0.0):
        p = {"_rise": (rise, 0.0, 0.0), "head": (head, turn, 0.0), "neck": (neck, 0.0, 0.0), "spine": (spine, 0.0, 0.0), "chest": (chest, 0.0, 0.0), "_ik": ik, "hand.R": hand}
        p.update(larm)
        p.update(fingers)
        p.update(hand_dict(rig, 0.25, 0.0, side="L"))
        return p

    # The puppeteer's hand: out in front of his right shoulder, palm down, the wrist a
    # little dropped so the fingers hang toward the strings.
    pup = (sh.x - 0.27, sh.y - 0.40, sh.z + 0.05)
    pup_pull = (pup[0], pup[1] + 0.03, pup[2] + 0.02)
    pup_hi = (pup[0] + 0.01, pup[1] - 0.02, pup[2] + 0.12)
    palm = PALM_DOWN
    return [
        K(1, P(-T - 0.38, head=10.0, neck=5.0)),
        K(P_STIR, P(-T - 0.36, head=10.0, neck=5.0)),
        K(P_BREAK, P(-T + 0.02, head=9.0, neck=5.0, spine=3.0)),
        K(186, P(-T + 0.42, head=3.0, neck=2.0, spine=2.0)),
        K(P_TOP, P(belly, head=-3.0, neck=-1.0, spine=0.0, turn=-2.0)),
        K(P_LIFT, P(belly + 0.01, head=-3.0, neck=-1.0, turn=-2.0)),
        K(P_LIFT + 12, P(belly + 0.015, head=-2.0, ik=mid_ik, hand=(-25.0, 0.0, 0.0), turn=-1.0)),
        K(P_RAISED, P(belly + 0.02, head=-1.0, ik=pup, hand=palm)),
        K(P_CURL, P(belly + 0.02, head=-1.5, ik=pup, hand=palm)),
        K(P_CURL + 12, P(belly + 0.02, head=-2.5, ik=pup_pull, hand=(palm[0] + 8.0, palm[1], palm[2]))),
        K(M_REAR + 10, P(belly + 0.02, head=-3.0, ik=pup_pull, hand=(palm[0] + 8.0, palm[1], palm[2]))),
        K(M_TOP, P(belly + 0.02, head=-4.0, chest=-1.0, ik=pup_hi, hand=(palm[0] + 4.0, palm[1], palm[2]))),
        K(V3_END + 8, P(belly + 0.02, head=-5.0, chest=-1.5, ik=(pup_hi[0], pup_hi[1], pup_hi[2] + 0.01), hand=(palm[0] + 4.0, palm[1], palm[2]))),
        # v4, the ring-out: he holds the strings taut, the claw drifting a touch higher.
        K(END + 8, P(belly + 0.02, head=-5.5, chest=-1.5, ik=(pup_hi[0], pup_hi[1] + 0.005, pup_hi[2] + 0.02), hand=(palm[0] + 5.0, palm[1], palm[2]))),
    ]


# Finger overlap: index leads, pinky trails; channels sample the keys this many frames late.
PLAGS = {"neck": 2.0, "head": 4.0, "hand.R": 2.0}
for _i, _f in enumerate(("index", "middle", "ring", "pinky", "thumb")):
    for _k in range(3):
        PLAGS[f"{_f}.0{_k + 1}.R"] = 1.0 + _i * 1.3 + _k * 0.8


def pilot_poses(rig) -> Dict[int, Dict[str, Tuple[float, float, float]]]:
    keys = pilot_keys(rig)
    signs = {fn: _spread_sign(rig, fn, "R") for fn in FINGER_ORDER + ("thumb",)}
    frames = list(range(1, END + 3))
    targets = []
    for f in frames:
        base = G.sample_keys(keys, f)
        for name, lag in PLAGS.items():
            base[name] = G.sample_keys(keys, f - lag).get(name, base.get(name))
        # Breath once he is up: a slow heave in the chest, shoulders riding it.
        b = smooth((f - P_TOP + 20) / 30.0) * math.sin(2 * math.pi * (f - P_TOP) / 86.0)
        base["chest"] = tuple(v + d for v, d in zip(base["chest"], (1.2 * b, 0.0, 0.0)))
        base["neck"] = tuple(v + d for v, d in zip(base["neck"], (-0.6 * b, 0.0, 0.0)))
        # The right hand's fingers: the puppeteer's gesture, joint by joint.
        sp, cu = gesture(f)
        claw = smooth((f - P_CURL) / 10.0)
        prof = tuple(lerp(a, b, claw) for a, b in zip((1.0, 0.7, 0.5), (0.45, 1.0, 1.15)))
        for fn in FINGER_ORDER + ("thumb",):
            for j in range(3):
                z = 26.0 * sp * SPREAD_SCALE[fn] * signs[fn] if j == 0 else 0.0
                base[f"{fn}.0{j + 1}.R"] = (FIST[fn][j] * cu[fn] * (prof[j] if fn != "thumb" else 1.0), 0.0, z)
        # A held tremor of tension in the claw.
        if f > P_CURL + 10:
            for i, fn in enumerate(("index", "middle", "ring", "pinky")):
                n = 0.9 * math.sin(f * 0.9 + i * 1.7) + 0.5 * math.sin(f * 2.3 + i)
                x, y, z = base[f"{fn}.02.R"]
                base[f"{fn}.02.R"] = (x + n, y, z)
        targets.append(base)
    # Damped springs on the sprung channels.
    state = {n: (list(targets[0].get(n, (0, 0, 0))), [0.0, 0.0, 0.0]) for n in PSPRINGS}
    out = {}
    sub, h = 8, 1.0 / (24.0 * 8)
    for f, t in zip(frames, targets):
        pose = dict(t)
        for n, (freq, damp) in PSPRINGS.items():
            goal = t.get(n, (0.0, 0.0, 0.0))
            pos, vel = state[n]
            w = 2 * math.pi * freq
            for _ in range(sub):
                for c in range(3):
                    vel[c] += (w * w * (goal[c] - pos[c]) - 2 * damp * w * vel[c]) * h
                    pos[c] += vel[c] * h
            pose[n] = tuple(pos)
        out[f] = pose
    return out


def setup_pilot_ik(rig, coll):
    ik = bpy.data.objects.new("PILOT_abyssal_ik.R", None)
    pole = bpy.data.objects.new("PILOT_abyssal_pole.R", None)
    gaze = bpy.data.objects.new("PILOT_abyssal_gaze", None)
    for e in (ik, pole, gaze):
        coll.objects.link(e)
        e.empty_display_size = 0.05
    ik.parent = rig
    pole.parent = rig
    pole.location = (PM["sh"].x - 0.6, 0.35, PM["sh"].z - 0.45)
    c = rig.pose.bones["forearm.R"].constraints.new("IK")
    c.target = ik
    c.pole_target = pole
    c.pole_angle = math.radians(-90.0)
    c.chain_count = 2
    for s in "LR":
        t = rig.pose.bones[f"eye.{s}"].constraints.new("DAMPED_TRACK")
        t.target = gaze
        t.track_axis = "TRACK_Y"
    return ik, gaze


def bake_pilot(rig, ik, poses) -> None:
    rig.animation_data_create()
    names = [n for n in next(iter(poses.values())) if not n.startswith("_")]
    for f, pose in poses.items():
        for n in names:
            pb = rig.pose.bones.get(n)
            if pb is None:
                continue
            pb.rotation_euler = tuple(math.radians(v) for v in pose[n])
            pb.keyframe_insert("rotation_euler", frame=f)
        rig.location = (0.0, 0.0, pose["_rise"][0])
        rig.keyframe_insert("location", frame=f)
        ik.location = pose["_ik"]
        ik.keyframe_insert("location", frame=f)


# --------------------------------------------------------------------------------------
# The lake surface: a polar grid displaced per frame (bulge, meniscus, ripple rings)
# --------------------------------------------------------------------------------------

LAKE = {}


def build_lake(coll):
    import numpy as np

    seg = 384
    radii = [0.0] + [0.012 * 1.05 ** k for k in range(240)]
    radii = [r for r in radii if r < 4200.0] + [4200.0]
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
    mesh = bpy.data.meshes.new("oil_lake")
    mesh.from_pydata(verts, [], faces)
    mesh.polygons.foreach_set("use_smooth", [True] * len(faces))
    mesh.update()
    obj = bpy.data.objects.new("OilLake", mesh)
    coll.objects.link(obj)
    mat, nb, out = new_material("oil_lake")
    tc = nb.node("ShaderNodeTexCoord")
    o = tc.outputs["Object"]
    t = nb.value(0.0, "time")
    swell = nb.noise(nb.vmath("MULTIPLY", o, (0.05, 0.05, 0.0)), 1.0, detail=3.0, dims="4D", w=t)
    bsdf = oil_bsdf(nb, o, 6.0, rough=(0.02, 0.06))
    nb.link(nb.bump(swell, 0.06, 0.5), bsdf.inputs["Normal"])
    nb.link(bsdf.outputs[0], out.inputs["Surface"])
    mesh.materials.append(mat)
    s = nb.nodes["time"].outputs[0]
    s.default_value = 0.0
    s.keyframe_insert("default_value", frame=1)
    s.default_value = V3_END / FPS * 0.15
    s.keyframe_insert("default_value", frame=V3_END)
    carry_on(s, mat.node_tree, END / FPS * 0.15)
    co = np.array(verts, dtype=np.float64)
    LAKE.update(obj=obj, mesh=mesh, xy=co[:, :2].copy(), r=np.hypot(co[:, 0], co[:, 1]), ring_r=np.array(radii[1:]), seg=seg, ripples=[])
    return obj


def add_ripple(frame: float, x: float, y: float, amp: float, speed: float, wavelength: float, decay: float) -> None:
    LAKE["ripples"].append((frame, x, y, amp, speed, wavelength, decay))


# Body half-widths (x, y) at a height on the pilot, for the meniscus.
BODY_WIDTHS = ((1.84, 0.0, 0.0), (1.80, 0.055, 0.06), (1.74, 0.095, 0.11), (1.66, 0.10, 0.11), (1.58, 0.095, 0.10), (1.52, 0.17, 0.13), (1.46, 0.33, 0.17), (1.36, 0.35, 0.2), (1.2, 0.33, 0.23), (1.05, 0.36, 0.25))


def body_width(h: float) -> Tuple[float, float, float]:
    rows = PM.get("rows") or [(r[0], r[1], r[2], 0.0) for r in BODY_WIDTHS]
    if h >= rows[0][0]:
        return 0.0, 0.0, 0.0
    for (h0, a0, b0, c0), (h1, a1, b1, c1) in zip(rows, rows[1:]):
        if h >= h1:
            t = (h0 - h) / (h0 - h1)
            return lerp(a0, a1, t), lerp(b0, b1, t), lerp(c0, c1, t)
    return rows[-1][1], rows[-1][2], rows[-1][3]


def ring_slice(rmin: float, rmax: float) -> slice:
    """Vertices of the polar grid between two radii: a contiguous run of rings."""
    import numpy as np

    rr, seg = LAKE["ring_r"], LAKE["seg"]
    j0 = int(np.searchsorted(rr, max(rmin, 0.0)))
    j1 = int(np.searchsorted(rr, rmax, side="right"))
    return slice(0 if j0 == 0 else 1 + j0 * seg, 1 + j1 * seg)


def lake_z(frame: float):
    import numpy as np

    xy = LAKE["xy"]
    z = np.zeros(len(xy))
    rise = LAKE["pilot_rise"](frame)
    top = rise + PM.get("top", 1.83)
    near = ring_slice(0.0, 1.2)
    x, y = xy[near, 0], xy[near, 1]
    # The dome as his crown pushes up, then the meniscus clinging round him.
    if -0.35 < top < 0.02:
        lift = smooth((top + 0.35) / 0.35) * 0.05
        z[near] += lift * np.exp(-(x * x + y * y) / (0.16 ** 2))
    if top >= 0.0:
        a, b, yc = body_width(-rise)
        a, b = max(a, 0.02), max(b, 0.02)
        rho = np.sqrt((x / a) ** 2 + ((y - yc) / b) ** 2)
        grow = smooth(top / 0.04)
        z[near] += grow * 0.028 * np.exp(-np.maximum(rho - 1.0, 0.0) * 4.0) * (1.0 - 0.6 * smooth((frame - P_TOP) / 60.0))
    for (f0, rx, ry, amp, speed, wl, decay) in LAKE["ripples"]:
        age = (frame - f0) / FPS
        if age <= 0.0 or age > decay * 3.0:
            continue
        front = speed * age
        reach = front + wl * 3.5
        rc = math.hypot(rx, ry)
        sl = ring_slice(rc - reach, rc + reach)
        px, py = xy[sl, 0] - rx, xy[sl, 1] - ry
        d = np.sqrt(px * px + py * py)
        env = np.exp(-((d - front) / (wl * 1.6)) ** 2) + 0.6 * np.exp(-((d - front * 0.6) / (wl * 1.2)) ** 2)
        z[sl] += amp * math.exp(-age / decay) * env * np.cos(2 * math.pi * (d - front) / wl) / np.sqrt(1.0 + d / (wl * 4.0))
    return z


@persistent
def lake_handler(scene, *_):
    if not LAKE:
        return
    import numpy as np

    frame = scene.frame_current + scene.frame_subframe
    z = lake_z(frame)
    co = np.zeros((len(z), 3), dtype=np.float32)
    co[:, :2] = LAKE["xy"]
    co[:, 2] = z
    mesh = LAKE["mesh"]
    mesh.vertices.foreach_set("co", co.ravel())
    mesh.update()


# --------------------------------------------------------------------------------------
# Drips: an analytic point cloud (hang, stretch, fall), instanced by geometry nodes
# --------------------------------------------------------------------------------------

DRIPS = {}


def drops_tree(mat):
    tree = bpy.data.node_groups.new("OilDrops", "GeometryNodeTree")
    tree.interface.new_socket("Geometry", in_out="INPUT", socket_type="NodeSocketGeometry")
    tree.interface.new_socket("Geometry", in_out="OUTPUT", socket_type="NodeSocketGeometry")
    nb = NB(tree)
    gi = nb.node("NodeGroupInput")
    go = nb.node("NodeGroupOutput")
    m2p = nb.node("GeometryNodeMeshToPoints")
    nb.link(gi.outputs[0], m2p.inputs["Mesh"])
    ico = nb.node("GeometryNodeMeshIcoSphere")
    ico.inputs["Radius"].default_value = 1.0
    ico.inputs["Subdivisions"].default_value = 2
    vel = nb.node("GeometryNodeInputNamedAttribute", data_type="FLOAT_VECTOR")
    vel.inputs["Name"].default_value = "vel"
    scl = nb.node("GeometryNodeInputNamedAttribute", data_type="FLOAT_VECTOR")
    scl.inputs["Name"].default_value = "scl"
    align = nb.node("FunctionNodeAlignRotationToVector", axis="Z")
    nb.link(vel.outputs["Attribute"], align.inputs["Vector"])
    inst = nb.node("GeometryNodeInstanceOnPoints")
    nb.link(m2p.outputs[0], inst.inputs["Points"])
    nb.link(ico.outputs["Mesh"], inst.inputs["Instance"])
    nb.link(align.outputs["Rotation"], inst.inputs["Rotation"])
    nb.link(scl.outputs["Attribute"], inst.inputs["Scale"])
    real = nb.node("GeometryNodeRealizeInstances")
    nb.link(inst.outputs[0], real.inputs["Geometry"])
    sm = nb.node("GeometryNodeSetShadeSmooth")
    nb.link(real.outputs[0], sm.inputs["Geometry"])
    setm = nb.node("GeometryNodeSetMaterial")
    setm.inputs["Material"].default_value = mat
    nb.link(sm.outputs[0], setm.inputs["Geometry"])
    nb.link(setm.outputs[0], go.inputs[0])
    return tree


def track_points(emitters, frames) -> Dict[str, List[Vector]]:
    """World positions of bone-attached emitter points on every frame (one depsgraph pass,
    with the machine's deforming parts switched off for speed)."""
    sc = bpy.context.scene
    heavy = [m for obj in (S.parts if S else []) for m in obj.modifiers if m.type in ("ARMATURE", "SUBSURF")]
    for m in heavy:
        m.show_viewport = False
    out = {name: [] for name in emitters}
    for f in frames:
        sc.frame_set(f)
        for name, (rig, bone, offset, _r, _k) in emitters.items():
            pb = rig.pose.bones[bone]
            m = rig.matrix_world @ pb.matrix
            lateral = offset[2] / MACHINE_SCALE if len(offset) > 2 else 0.0
            p = m @ Vector((lateral, pb.length * offset[0], 0.0))
            out[name].append(p + Vector((0.0, 0.0, -offset[1])))
    for m in heavy:
        m.show_viewport = True
    return out


def plan_drips(pilot_rig) -> None:
    """Emitters, breach events (ripples and splashes) and every drop's schedule."""
    import numpy as np

    rng = random.Random(77)
    em = {}
    # (rig, bone, (fraction along the bone, drop below it in metres), drop radius, kind)
    for bone, frac, below, r in (("head", 0.85, 0.0, 0.007), ("jaw", 1.0, 0.03, 0.009), ("head", 0.0, -0.06, 0.006),
                                 ("shoulder.L", 1.0, 0.05, 0.008), ("shoulder.R", 1.0, 0.05, 0.008), ("chest", 0.2, 0.0, 0.007),
                                 ("eye.L", 0.0, 0.03, 0.005), ("eye.R", 0.0, 0.03, 0.005)):
        em[f"p_{bone}_{frac}"] = (pilot_rig, bone, (frac, below), r, "pilot")
    for f in ("index", "middle", "ring", "pinky", "thumb"):
        em[f"p_{f}"] = (pilot_rig, f"{f}.03.R", (1.0, 0.004), 0.005, "pilot")
    em["p_elbow"] = (pilot_rig, "forearm.R", (0.0, 0.05), 0.007, "pilot")
    em["p_wrist"] = (pilot_rig, "hand.R", (0.0, 0.03), 0.006, "pilot")
    if S is not None:
        for side in "LR":
            for i, b in enumerate(D.whip_bones(side)):
                em[f"m_{b}"] = (S.rig, b, (1.0, 0.35), 0.07, "machine")
        for k in D.TENTACLES:
            for i, b in enumerate(D.tentacle_bones(k)):
                em[f"m_{b}"] = (S.rig, b, (1.0, 0.35), 0.07, "machine")
        for b, fr, below in (("mantle_1", 0.5, 1.5), ("mantle_2", 0.3, 1.3), ("mantle_2", 1.0, 1.0), ("mantle_3", 0.6, 0.7), ("mantle_3", 1.0, 0.1), ("fin.L", 1.0, 0.1), ("fin.R", 1.0, 0.1), ("body", 0.0, 1.4), ("eyes", 0.5, 1.6), ("jet.C", 1.0, 0.3)):
            em[f"m_{b}_{fr}"] = (S.rig, b, (fr, below), 0.1, "machine")
        for b in ("mantle_1", "mantle_2", "mantle_3"):
            for fr in (0.15, 0.5, 0.85):
                for side in (-1.0, 1.0):
                    em[f"m_{b}_{fr}_{side}"] = (S.rig, b, (fr, 0.4, side * (1.7 if b != "mantle_3" else 1.0)), 0.09, "machine")
    frames = list(range(100, END + 3))
    tracks = track_points(em, frames)
    f0 = frames[0]
    drops = []   # (t_hang, t_release, p0, v0, radius)
    # v4: v3 planned drops to V3_END + 2. Those keep their random draws (and their order); every
    # drop after that, and the trickle below, comes from a second stream and goes on the end.
    v3_last = V3_END + 2
    late, late_rng = [], random.Random(78)
    late_from = SHOTS[-1][1]
    pilot_rise = LAKE["pilot_rise"]
    for name, (_rig, _b, _o, radius, kind) in em.items():
        tr = tracks[name]
        wet_since = None
        next_drop = None
        next_late = None
        for i in range(1, len(tr)):
            f = frames[i]
            r, out = (rng, drops) if f <= v3_last else (late_rng, late)
            z0, z1 = tr[i - 1].z, tr[i].z
            # Breach: the point comes up through the surface.
            if z0 < 0.0 <= z1:
                wet_since = f
                next_drop = f + r.uniform(1, 4)
                next_late = None
                big = kind == "machine"
                if big:
                    add_ripple(f, tr[i].x, tr[i].y, 0.12, 2.4, 1.4, 1.2)
                    up = min(3.0, max(0.5, (z1 - z0) * FPS))
                    for _ in range(4):
                        a = r.uniform(0, 6.28)
                        v = Vector((math.cos(a) * r.uniform(0.4, 1.4), math.sin(a) * r.uniform(0.4, 1.4), up * r.uniform(0.3, 0.7) + r.uniform(0.5, 1.5)))
                        out.append((f, f, Vector((tr[i].x, tr[i].y, 0.05)), v, r.uniform(0.05, 0.14)))
                elif not name.startswith("p_head_1.0"):
                    add_ripple(f, tr[i].x, tr[i].y, 0.006, 0.45, 0.09, 0.9)
            elif z0 >= 0.0 > z1:
                wet_since = None
            if wet_since is None or z1 < 0.02:
                continue
            age = (f - wet_since) / FPS
            life = 5.0 if kind == "machine" else 4.5
            vel = (tr[min(i + 1, len(tr) - 1)] - tr[i - 1]) * (FPS / 2.0)
            if age > life:
                # v4: through 3D and the ring-out the machine keeps shedding oil: past its
                # wet life each part trickles on, thinning out (v3 stopped it dead).
                if kind != "machine" or f < late_from:
                    continue
                if next_late is None:
                    next_late = max(next_drop, f + late_rng.uniform(0.0, 8.0))
                if f >= next_late:
                    late.append((f, f + late_rng.uniform(2, 7), tr[i].copy(), vel * 0.15, radius * late_rng.uniform(0.5, 1.1)))
                    next_late = f + min(22.0, 11.0 + 2.0 * (age - life)) * late_rng.uniform(0.6, 1.4)
                continue
            if f >= next_drop:
                hang = r.uniform(2, 7) * (1.0 if kind == "machine" else 1.6)
                out.append((f, f + hang, tr[i].copy(), vel * (0.15 if kind == "machine" else 0.3), radius * r.uniform(0.6, 1.4)))
                gap = (1.2 + age * 2.0) if kind == "machine" else (3.0 + age * 5.0)
                next_drop = f + gap * r.uniform(0.6, 1.4)
    drops.extend(late)
    # Where the falling drops land: small rings (machine drops only, big enough to read).
    for k, (fh, fr, p0, v0, rad) in enumerate(drops):
        if rad < 0.07 or k % 2:
            continue
        a, b, c = 0.5 * -GRAVITY, v0.z, p0.z
        disc = b * b - 4 * a * c
        if disc < 0:
            continue
        t = (-b - math.sqrt(disc)) / (2 * a)
        if t > 0:
            land = p0 + v0 * t
            add_ripple(fr + t * FPS, land.x, land.y, 0.02 * rad / 0.1, 1.2, 0.5, 0.6)
    # The head's crown: one big ring as it breaks; the hand's breach: a ring.
    add_ripple(P_STIR, 0.0, 0.0, 0.004, 0.35, 0.12, 1.4)
    add_ripple(P_BREAK, 0.0, -0.02, 0.012, 0.4, 0.14, 1.6)
    add_ripple(P_BREAK + 16, 0.0, -0.04, 0.010, 0.38, 0.16, 1.6)
    add_ripple(186, 0.0, -0.06, 0.012, 0.4, 0.2, 1.6)
    DRIPS["drops"] = drops
    print(f"DRIPS {len(drops)} drops ({len(late)} after v3's plan), {len(LAKE['ripples'])} ripples")
    n = len(drops)
    mesh = bpy.data.meshes.new("oil_drops")
    mesh.vertices.add(n)
    mesh.attributes.new("vel", "FLOAT_VECTOR", "POINT")
    mesh.attributes.new("scl", "FLOAT_VECTOR", "POINT")
    DRIPS["mesh"] = mesh
    DRIPS["arr"] = (np.array([d[0] for d in drops]), np.array([d[1] for d in drops]), np.array([tuple(d[2]) for d in drops]), np.array([tuple(d[3]) for d in drops]), np.array([d[4] for d in drops]))


def build_drips(coll):
    # Crude, not glass: near-black, a soft single highlight, no thin film, no coat.
    mat, nb, out = new_material("oil_drop")
    nb.link(nb.principled(Base_Color=(0.0025, 0.0022, 0.003, 1.0), Roughness=0.38, Specular_IOR_Level=0.12, IOR=1.45).outputs[0], out.inputs["Surface"])
    obj = bpy.data.objects.new("OilDrops", DRIPS["mesh"])
    coll.objects.link(obj)
    mod = obj.modifiers.new("Drops", "NODES")
    mod.node_group = drops_tree(mat)
    DRIPS["obj"] = obj
    return obj


@persistent
def drips_handler(scene, *_):
    if "arr" not in DRIPS:
        return
    import numpy as np

    frame = scene.frame_current + scene.frame_subframe
    th, tr, p0, v0, rad = DRIPS["arr"]
    n = len(th)
    if n == 0:
        return
    pos = np.tile(np.array([0.0, 0.0, -50.0]), (n, 1))
    vel = np.tile(np.array([0.0, 0.0, -1.0]), (n, 1))
    scl = np.zeros((n, 3))
    hanging = (frame >= th) & (frame < tr)
    if hanging.any():
        k = np.clip((frame - th[hanging]) / np.maximum(tr[hanging] - th[hanging], 1e-3), 0, 1)
        r = rad[hanging] * (0.4 + 0.6 * k)
        pos[hanging] = p0[hanging] - np.outer(r * (0.5 + k), [0, 0, 1])
        scl[hanging] = np.stack([r, r, r * (1.0 + 1.8 * k)], axis=1)
    falling = frame >= tr
    if falling.any():
        t = (frame - tr[falling]) / FPS
        p = p0[falling] + v0[falling] * t[:, None] + np.outer(0.5 * t * t, [0, 0, -GRAVITY])
        v = v0[falling] + np.outer(t, [0, 0, -GRAVITY])
        speed = np.linalg.norm(v, axis=1)
        r = rad[falling] * np.clip(1.0 - t * 0.15, 0.4, 1.0)
        alive = p[:, 2] > -0.02
        stretch = 1.0 + np.clip(speed * 0.35, 0, 3.0)
        s = np.stack([r / np.sqrt(stretch), r / np.sqrt(stretch), r * stretch], axis=1)
        s[~alive] = 0.0
        p[~alive] = (0.0, 0.0, -50.0)
        pos[falling] = p
        vel[falling] = np.where(speed[:, None] > 1e-4, v, [0, 0, -1])
        scl[falling] = s
    mesh = DRIPS["mesh"]
    mesh.vertices.foreach_set("co", pos.astype(np.float32).ravel())
    mesh.attributes["vel"].data.foreach_set("vector", vel.astype(np.float32).ravel())
    mesh.attributes["scl"].data.foreach_set("vector", scl.astype(np.float32).ravel())
    mesh.update()


# --------------------------------------------------------------------------------------
# Cameras: one per cut, switched by timeline markers
# --------------------------------------------------------------------------------------


def eye_world(frame: int) -> Vector:
    """Approximate eye-cluster position of the machine (for aiming the late cameras)."""
    return Vector((MACHINE_AT[0], MACHINE_AT[1], machine_height(frame) + 9.0))


# id: list of (frame, location, look-at, lens, focus distance or None to use look-at, f-stop)
# Shot 3B, the puppeteer: low and in front of his right shoulder, the palm-down hand
# above, his face beyond it, the arms answering in the oil below and behind him.
CAM_3B = ((-0.24, -1.72, 0.38), (-0.34, 1.27, 0.59), 40.0)


def camera_plans() -> Dict[str, List[Tuple]]:
    V = Vector
    return {
        "1A_wide": [(1, V((-3.0, -70.0, 3.4)), V((-6.0, 200.0, 30.0)), 22.0, 60.0, 8.0),
                    (82, V((-2.4, -64.0, 2.9)), V((-5.0, 200.0, 29.0)), 22.0, 60.0, 8.0)],
        "1B_rig": [(83, V((-2.0, -46.0, 1.5)), V((-120.0, 230.0, 10.0)), 120.0, 300.0, 5.6),
                   (123, V((-2.2, -46.0, 1.5)), V((-120.0, 230.0, 32.0)), 120.0, 300.0, 5.6)],
        # v4: v3's 2A (58 mm, 124-165) and 2B (55 mm, 166-247) as one shot, so the cut at 166
        # no longer jumps. It opens on 2A's frame, the lens a hand's height off the oil, and
        # pushes in all the way, gathering into 2B's push and tilt as he rises; the tilt follows
        # the top of his head (oil at f142, eyes clear about f148, belly at f232). One lens
        # throughout; it ends about 5% tighter than v3's 2B, head to belly.
        "2A_rise": {
            "loc": ((124, (0.25, -3.40, 0.16)), (145, (0.25, -3.29, 0.17)), (165, (0.255, -3.18, 0.21)),
                    (205, (0.26, -2.86, 0.32)), (247, (0.27, -2.60, 0.42))),
            "look": ((124, (0.0, 0.0, 0.08)), (145, (0.0, 0.0, 0.11)), (166, (0.0, 0.0, 0.26)), (186, (0.0, 0.0, 0.42)),
                     (205, (0.0, 0.0, 0.59)), (228, (0.0, 0.0, 0.70)), (247, (0.0, 0.0, 0.72))),
            "lens": ((124, 58.0),),
            "focus": None,   # on the look-at point
            "fstop": ((124, 2.0), (150, 2.0), (220, 2.4), (247, 2.4)),
        },
        "3A_break": [(248, V((1.25, -3.9, 0.45)), V((-0.3, 7.0, 2.7)), 22.0, 4.0, 4.0),
                     (288, V((1.1, -3.5, 0.5)), V((-0.3, 7.0, 3.1)), 22.0, 3.6, 4.0)],
        "3B_hand": [(289, V(CAM_3B[0]), V(CAM_3B[1]), CAM_3B[2], 1.5, 4.0),
                    (329, V(CAM_3B[0]) + V((0.03, 0.08, 0.0)), V(CAM_3B[1]) + V((0.0, 0.0, 0.03)), CAM_3B[2], 1.5, 4.0)],
        "3C_tower": [(330, V((-7.0, -4.2, 0.35)), V((0.5, 8.0, 3.2)), 20.0, 7.6, 4.0),
                     (350, V((-6.8, -4.4, 0.55)), V((0.5, 8.5, 5.4)), 20.0, 7.6, 4.0),
                     (370, V((-6.6, -4.5, 0.7)), V((0.5, 8.5, 7.0)), 20.0, 7.6, 4.0)],
        # v4: v3's 371-411 move, then through the ring-out the push carries on, slowing to rest
        # by the end; the tilt eases out by 411 so his head and claw stay at the bottom of frame.
        "3D_crown": {
            "loc": ((371, (0.5, -4.2, 0.35)), (411, (0.43, -3.78, 0.395)), (END, (0.38, -3.46, 0.42))),
            "look": ((371, (0.0, 9.0, 4.8)), (411, (0.0, 9.0, 5.08)), (END, (0.0, 9.0, 5.12))),
            "lens": ((371, 32.0),),
            "focus": ((371, 13.0),),
            "fstop": ((371, 4.0),),
        },
    }


def sample_plan(plan, frame):
    if frame <= plan[0][0]:
        return plan[0]
    for a, b in zip(plan, plan[1:]):
        if frame <= b[0]:
            t = smooth((frame - a[0]) / (b[0] - a[0])) * 0.65 + 0.35 * (frame - a[0]) / (b[0] - a[0])
            fa = a[4] if a[4] is not None else None
            fb = b[4] if b[4] is not None else None
            return (frame, a[1].lerp(b[1], t), a[2].lerp(b[2], t), lerp(a[3], b[3], t), None if fa is None else lerp(fa, fb, t), lerp(a[5], b[5], t))
    return plan[-1]


def sample_spline_plan(plan, frame):
    """A plan given per channel, sampled with the rigs' monotone spline (G.sample_keys): one
    smooth move through every key, with no easing at the inner keys, so a long take never
    slows and restarts. Returns sample_plan's tuple."""
    def ch(keys):
        if keys is None:
            return None
        ks = [G.Key(f, {"v": tuple(v) if isinstance(v, tuple) else (v, 0.0, 0.0)}) for f, v in keys]
        return G.sample_keys(ks, frame)["v"]

    loc, look = Vector(ch(plan["loc"])), Vector(ch(plan["look"]))
    focus = ch(plan["focus"])
    return (frame, loc, look, ch(plan["lens"])[0], None if focus is None else focus[0], ch(plan["fstop"])[0])


def build_cameras(coll, focus_objects) -> Dict[str, object]:
    sc = bpy.context.scene
    cams = {}
    plans = camera_plans()
    rng = random.Random(9)
    phases = {name: [rng.uniform(0, 6.28) for _ in range(6)] for name in V3_SHOT_ORDER}
    for name, lo, hi in SHOTS:
        data = bpy.data.cameras.new(f"cam_{name}")
        data.sensor_width = 36.0
        data.clip_start = 0.02
        data.clip_end = 8000.0
        data.dof.use_dof = True
        cam = bpy.data.objects.new(f"CAM_{name}", data)
        coll.objects.link(cam)
        cams[name] = cam
        plan = plans[name]
        ph = phases[DRIFT_FROM.get(name, name)]
        sample = sample_spline_plan if isinstance(plan, dict) else sample_plan
        for f in range(lo - 1, hi + 2):
            _, loc, look, lens, fdist, fstop = sample(plan, f)
            # A faint operator drift: slow, weighted, never jittery.
            tt = f / FPS
            drift = Vector((math.sin(tt * 0.7 + ph[0]), math.sin(tt * 0.53 + ph[1]), math.sin(tt * 0.61 + ph[2]))) * 0.004 * (loc - look).length ** 0.5
            look = look + Vector((math.sin(tt * 0.9 + ph[3]), 0.0, math.sin(tt * 0.77 + ph[4]))) * 0.0015 * (loc - look).length
            cam.location = loc + drift
            cam.rotation_euler = (look - loc).to_track_quat("-Z", "Y").to_euler()
            cam.keyframe_insert("location", frame=f)
            cam.keyframe_insert("rotation_euler", frame=f)
            data.lens = lens
            data.keyframe_insert("lens", frame=f)
            data.dof.aperture_fstop = fstop
            data.dof.keyframe_insert("aperture_fstop", frame=f)
            if fdist is None:
                fdist = (look - loc).length
            data.dof.focus_distance = fdist
            data.dof.keyframe_insert("focus_distance", frame=f)
        m = sc.timeline_markers.new(name, frame=lo)
        m.camera = cam
    # The puppeteer insert holds focus on his hand, then racks to the arms behind him as
    # the fingers curl. The hand is measured from the baked pose.
    sc.frame_set(P_WORK + 4)
    rig = bpy.data.objects.get("PILOT_abyssal_rig")
    hand = (rig.matrix_world @ rig.pose.bones["hand.R"].tail) if rig else Vector((-0.3, -0.45, 0.55))
    data = cams["3B_hand"].data
    lo, hi = next((a, b) for n, a, b in SHOTS if n == "3B_hand")
    for f in range(lo - 1, hi + 2):
        near = (cams["3B_hand"].location - hand).length
        far = (cams["3B_hand"].location - Vector((0.0, 15.0, 1.0))).length
        k = smooth((f - (P_CURL + 2)) / 10.0)
        data.dof.focus_distance = lerp(near, far, k)
        data.dof.keyframe_insert("focus_distance", frame=f)
    sc.camera = cams[SHOTS[0][0]]
    return cams


# --------------------------------------------------------------------------------------
# Lights
# --------------------------------------------------------------------------------------


def add_light(coll, name, kind, loc, energy, colour, size=1.0, target=None, shadow=True):
    data = bpy.data.lights.new(name, kind)
    data.energy = energy
    data.color = colour
    data.use_shadow = shadow
    if kind == "AREA":
        data.size = size
    else:
        data.shadow_soft_size = size
    data.volume_factor = 0.0   # cheat lights must not glow in the haze
    obj = bpy.data.objects.new(name, data)
    coll.objects.link(obj)
    obj.location = loc
    if target is not None:
        obj.rotation_euler = (Vector(target) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()
    return obj


def build_lights(coll) -> Dict[str, object]:
    L = {}
    # The nearest flares, off his left shoulder and behind: an orange rim.
    L["rim"] = add_light(coll, "flare_rim", "AREA", (7.0, 9.0, 4.0), 900.0, (1.0, 0.45, 0.16), size=4.0, target=(0.0, 0.0, 0.6))
    L["rim2"] = add_light(coll, "flare_rim_r", "AREA", (-8.0, 7.0, 3.0), 380.0, (1.0, 0.5, 0.2), size=5.0, target=(0.0, 0.0, 0.6))
    # Sea-green bounce off the lit oil, from below and in front.
    L["green"] = add_light(coll, "green_bounce", "AREA", (0.8, -3.0, -0.25), 60.0, (0.25, 1.0, 0.72), size=3.0, target=(0.0, 0.0, 0.9))
    # A low orange key from camera left: a flare's light off the oil.
    L["key"] = add_light(coll, "flare_key", "AREA", (-3.2, -4.2, 1.1), 150.0, (1.0, 0.5, 0.22), size=1.6, target=(0.0, 0.0, 0.7))
    # The violet sky's cold top light.
    L["sky"] = add_light(coll, "sky_top", "SUN", (0.0, 0.0, 30.0), 0.12, (0.55, 0.45, 1.0), target=(0.2, 0.4, 0.0), shadow=False)
    # The machine: orange from the flares behind it, green from its own eyes.
    L["m_rim"] = add_light(coll, "machine_rim", "AREA", (16.0, 34.0, 18.0), 26000.0, (1.0, 0.42, 0.14), size=12.0, target=(0.0, 13.0, 5.0))
    L["m_fill"] = add_light(coll, "machine_fill", "AREA", (-22.0, -6.0, 6.0), 5200.0, (0.5, 0.35, 0.9), size=14.0, target=(0.0, 13.0, 5.0))
    return L


# --- James's v2 note: open his lids a touch from 2B on, so he reads awake and menacing ---
# A hooded, heavy-lidded stare, not wide eyes. Self-contained so it is easy to drop once the
# pilots agent's reworked face carries the look: set LID_LIFT and BROW_SCOWL to 0, or
# delete key_lids() and its call.
LID_LIFT = 0.3      # expr_blink pushed below zero lifts the upper lids
BROW_SCOWL = 0.2    # a little expr_brow_down keeps the lifted lids hooded and mean


def key_lids(rig, GP, eyes_out: int) -> None:
    """v3 snapped the lids open on 2B's first frame (2A was still v2's render). v4's rise is one
    shot, so they open while his eyes are still under the oil (`eyes_out`: the first frame they
    clear it), the brow a little earlier, as it surfaces first."""
    for o in pilot_meshes(rig):
        keys = o.data.shape_keys
        if keys and "expr_blink" in keys.key_blocks:
            keys.key_blocks["expr_blink"].slider_min = min(keys.key_blocks["expr_blink"].slider_min, -1.0)
    lift, scowl = -LID_LIFT, BROW_SCOWL
    print(f"LIDS eyes clear the oil at f{eyes_out}; lids lifted by f{eyes_out - 3}")
    for f, v in ((1, 0.0), (eyes_out - 10, 0.0), (eyes_out - 3, lift), (192, lift), (196, 1.0), (199, 1.0), (204, lift), (END + 2, lift)):
        GP.set_expr(rig, "blink", v, frame=f)
    for f, v in ((1, 0.0), (eyes_out - 13, 0.0), (eyes_out - 6, scowl), (END + 2, scowl)):
        GP.set_expr(rig, "brow_down", v, frame=f)


def build_arm_kicker(coll):
    """James's v2 note: a cool sea-green kicker from behind and to the side, on the answering
    arms only and only in shot 3B, so their wet silhouettes read against the dark oil."""
    arms = bpy.data.collections.new("KickerLit")
    for o in S.parts:
        if o.name.startswith(("whip_", "club_", "tentacle_core", "tentacle_sleeve", "tentacle_tip")):
            arms.objects.link(o)
    k = add_light(coll, "arm_kicker", "AREA", (-11.0, 31.0, 4.5), 0.0, (0.30, 1.0, 0.78), size=9.0, target=(-1.5, 17.0, 1.2))
    k.data.volume_factor = 0.0
    k.light_linking.receiver_collection = arms
    lo, hi = next((a, b) for n, a, b in SHOTS if n == "3B_hand")
    for f, e in ((1, 0.0), (lo - 1, 0.0), (lo, 38000.0), (hi, 38000.0), (hi + 1, 0.0)):
        k.data.energy = e
        k.data.keyframe_insert("energy", frame=f)
    for fc in _fcurves(k.data):
        for kp in fc.keyframe_points:
            kp.interpolation = "CONSTANT"
    return k


def link_cheat_lights(L, receivers) -> None:
    """The cheat lights touch only the pilot, the machine and the drops: the mirror-black
    lake would otherwise reflect their shapes."""
    coll = bpy.data.collections.new("CheatLit")
    for obj in receivers:
        coll.objects.link(obj)
    for key in ("rim", "rim2", "green", "key", "m_rim", "m_fill"):
        try:
            L[key].light_linking.receiver_collection = coll
        except AttributeError:
            L[key].data.specular_factor = 0.0


def build_eye_light(coll):
    data = bpy.data.lights.new("machine_eyes", "POINT")
    data.energy = 0.0
    data.color = (0.25, 1.0, 0.72)
    data.shadow_soft_size = 1.5
    obj = bpy.data.objects.new("machine_eyes", data)
    coll.objects.link(obj)
    obj.parent = S.rig
    obj.parent_type = "BONE"
    obj.parent_bone = "eyes"
    obj.location = (0.0, -0.05, -0.35)
    return obj


def key_lights(L) -> None:
    for key, keys in (("rim", ((1, 900.0), (P_LIFT, 900.0))), ("green", ((1, 42.0), (M_EYES, 42.0), (M_EYES + 30, 120.0)))):
        for f, e in keys:
            L[key].data.energy = e
            L[key].data.keyframe_insert("energy", frame=f)


def key_drains(pilot_mats, machine_mats) -> None:
    for mat in pilot_mats.values():
        n = mat.node_tree.nodes.get("drain")
        if n:
            key_value(n.outputs[0], [(1, -0.2), (P_TOP, 0.25), (V3_END, 0.9)])
            carry_on(n.outputs[0], mat.node_tree, 0.97)
    for mat in machine_mats.values():
        n = mat.node_tree.nodes.get("drain")
        if n:
            key_value(n.outputs[0], [(1, -0.5), (M_CROWN, 0.0), (V3_END, 0.6)])
            carry_on(n.outputs[0], mat.node_tree, 0.7)


# --------------------------------------------------------------------------------------
# Render setup and compositor
# --------------------------------------------------------------------------------------


def setup_render(res: int, samples: Optional[int]) -> None:
    sc = bpy.context.scene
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
    ee.use_volumetric_shadows = False
    ee.volumetric_tile_size = "8"
    ee.volumetric_samples = 48
    ee.volumetric_start = 0.5
    ee.volumetric_end = 1400.0
    ee.volumetric_sample_distribution = 0.95
    sc.view_settings.view_transform = "AgX"
    for look_name in ("AgX - Medium High Contrast", "Medium High Contrast"):
        try:
            sc.view_settings.look = look_name
            break
        except TypeError:
            continue
    sc.view_settings.exposure = 0.0
    sc.render.use_motion_blur = False   # layout speed; drops are stretched along their velocity instead
    sc.render.motion_blur_shutter = 0.5
    ee.motion_blur_steps = 1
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
    glare.inputs["Threshold"].default_value = 0.9
    glare.inputs["Strength"].default_value = 0.5
    glare.inputs["Size"].default_value = 0.6
    nb.link(rl.outputs["Image"], glare.inputs["Image"])
    lens = nb.node("CompositorNodeLensdist")
    lens.inputs["Dispersion"].default_value = 0.01
    lens.inputs["Distortion"].default_value = -0.004
    nb.link(glare.outputs[0], lens.inputs["Image"])
    image = lens.outputs[0]
    mask = nb.node("CompositorNodeEllipseMask")
    mask.inputs["Size"].default_value = (0.95, 0.82)
    blur = nb.node("CompositorNodeBlur")
    blur.inputs["Size"].default_value = (200, 200)
    nb.link(mask.outputs[0], blur.inputs["Image"])
    vig = nb.maprange(blur.outputs[0], 0.0, 1.0, 0.5, 1.0)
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
    grain = nb.mix(0.09, (0.5, 0.5, 0.5, 1.0), move.outputs[0])
    image = nb.mix(1.0, image, grain, blend="OVERLAY")
    nb.link(image, out.inputs[0])


# --------------------------------------------------------------------------------------
# Build
# --------------------------------------------------------------------------------------


def build_scene(res: int = 100, samples: Optional[int] = None) -> Dict[str, object]:
    t0 = time.time()
    load_abyssal()
    G.clear_scene()
    for coll in list(bpy.data.collections):
        bpy.data.collections.remove(coll)
    sc = bpy.context.scene
    colls = {}
    for name in ("Set", "Rigs", "Machine", "PILOT_abyssal", "Lights", "Cameras", "FX"):
        c = bpy.data.collections.new(name)
        sc.collection.children.link(c)
        colls[name] = c
    build_world()
    build_horizon(colls["Set"])
    build_haze(colls["Set"])
    build_spires(colls["Set"])
    flames = build_rigs(colls["Rigs"])
    build_flare_lights(colls["Lights"], flames)
    print(f"BUILD set {time.time() - t0:.1f}s")
    machine = build_machine(colls["Machine"])
    print(f"BUILD machine {time.time() - t0:.1f}s")
    space = bpy.data.objects.new("PILOT_abyssal_space", None)
    colls["PILOT_abyssal"].objects.link(space)
    pilot_rig, source = load_pilot(colls["PILOT_abyssal"])
    space.parent = pilot_rig
    print("PILOT", source)
    measure_pilot(pilot_rig)
    dress_pilot(pilot_rig, colls["PILOT_abyssal"])
    pilot_mats = {m.name: m for m in bpy.data.materials if m.name.startswith("PILOT_abyssal_") or m.node_tree and "drain" in m.node_tree.nodes and m.name.startswith("PILOT")}
    for m in pilot_mats.values():
        for n in m.node_tree.nodes:
            if n.type == "TEX_COORD":
                n.object = space
    ik, gaze = setup_pilot_ik(pilot_rig, colls["PILOT_abyssal"])
    ppos = pilot_poses(pilot_rig)
    bake_pilot(pilot_rig, ik, ppos)
    # Second pass: solve the palm-down wrist against the baked IK forearm, then rebake.
    global PALM_DOWN
    PALM_DOWN = solve_palm_down(pilot_rig)
    print("PALM_DOWN", tuple(round(v, 1) for v in PALM_DOWN))
    ppos = pilot_poses(pilot_rig)
    bake_pilot(pilot_rig, ik, ppos)
    rises = {f: p["_rise"][0] for f, p in ppos.items()}
    LAKE["pilot_rise"] = lambda fr: rises[max(1, min(END + 2, int(fr)))] + (rises[max(1, min(END + 2, int(fr) + 1))] - rises[max(1, min(END + 2, int(fr)))]) * (fr - int(fr))
    print(f"BUILD pilot {time.time() - t0:.1f}s")
    mposes = machine_poses()
    bake_machine(mposes)
    print(f"BUILD machine anim {time.time() - t0:.1f}s")
    lights = build_lights(colls["Lights"])
    eye_light = build_eye_light(colls["Lights"])
    key_machine_eyes(machine["eyes"], eye_light)
    key_lights(lights)
    receivers = [o for o in pilot_meshes(pilot_rig)] + list(S.parts)
    key_drains(pilot_mats, machine["mats"])
    cams = build_cameras(colls["Cameras"], {})
    # The pilot looks down the lens in the rise, then past it, calm (and holds it, v4's ring-out).
    for f, loc in ((1, (0.0, -3.0, 0.3)), (P_TOP, (0.3, -3.0, 0.45)), (P_LIFT + 20, (0.0, -6.0, 0.6)), (V3_END, (0.2, -8.0, 0.9))):
        gaze.location = loc
        gaze.keyframe_insert("location", frame=f)
    eyes_out = next(f for f in sorted(rises) if f > P_STIR and rises[f] + PM["eye"] > -0.03)
    try:
        sys.path.insert(0, str(PILOTS_DIR))
        import gw_pilots as GP  # type: ignore
        key_lids(pilot_rig, GP, eyes_out)
        for f, v in ((1, 0.15), (P_TOP, 0.2), (M_TOP, 0.2), (V3_END, 0.45)):
            GP.set_expr(pilot_rig, "contempt", v, frame=f)
    except Exception as exc:
        print("EXPR skipped:", exc)
    build_lake(colls["Set"])
    plan_drips(pilot_rig)
    build_drips(colls["FX"])
    link_cheat_lights(lights, receivers + [DRIPS["obj"]])
    build_arm_kicker(colls["Lights"])
    bpy.app.handlers.frame_change_pre.append(lake_handler)
    bpy.app.handlers.frame_change_pre.append(drips_handler)
    setup_render(res, samples)
    print(f"BUILD done {time.time() - t0:.1f}s")
    return {"cams": cams, "pilot": pilot_rig, "machine": S.rig}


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
# Clipping check: the pilot's raised arm against his head and body; the machine vs pilot
# --------------------------------------------------------------------------------------


CHECK_REGIONS = {
    "hand_R": ("hand.R", "thumb.", "index.", "middle.", "ring.", "pinky."),
    "arm_R": ("upper_arm.R", "forearm.R"),
    "head": ("head", "jaw", "neck", "eye."),
    "torso": ("chest", "spine", "hips", "shoulder."),
}
CHECK_PAIRS = (("hand_R", "head"), ("hand_R", "torso"), ("arm_R", "torso"), ("arm_R", "head"), ("machine", "pilot"))


def check_clipping(out: Path, pilot_rig) -> None:
    """Interpenetration report from the hand lift to the end, every 4 frames: the right
    hand and arm against his head and body (each face goes to the region of its dominant
    bone; the rest-pose count is subtracted), and the machine against the whole pilot."""
    import json
    from mathutils.bvhtree import BVHTree

    sc = bpy.context.scene
    meshes = pilot_meshes(pilot_rig)

    def region_of(o, poly, groups):
        best, w = None, 0.0
        for vi in poly.vertices:
            for g in o.data.vertices[vi].groups:
                if g.weight > w:
                    best, w = groups.get(g.group), g.weight
        if best is None and o.parent_type == "BONE":
            best = o.parent_bone
        for region, prefixes in CHECK_REGIONS.items():
            if best and best.startswith(prefixes) and (region != "hand_R" or best.endswith(".R")):
                return region
        return None

    faces = {}
    for o in meshes:
        groups = {vg.index: vg.name for vg in o.vertex_groups}
        faces[o.name] = [region_of(o, p, groups) for p in o.data.polygons]

    def trees():
        dg = bpy.context.evaluated_depsgraph_get()
        data = {k: ([], []) for k in list(CHECK_REGIONS) + ["pilot", "machine"]}
        for o in meshes + list(S.parts):
            ev = o.evaluated_get(dg)
            me = ev.to_mesh()
            mw = o.matrix_world
            verts = [mw @ v.co for v in me.vertices]
            regions = faces.get(o.name) if len(me.polygons) == len(o.data.polygons) else None
            for i, p in enumerate(me.polygons):
                keys = ["machine"] if o in S.parts else ["pilot"] + ([regions[i]] if regions and regions[i] else [])
                for k in keys:
                    vs, ps = data[k]
                    base = len(vs)
                    vs.extend(verts[j] for j in p.vertices)
                    ps.append(tuple(range(base, base + len(p.vertices))))
            ev.to_mesh_clear()
        return {k: BVHTree.FromPolygons(v, p) for k, (v, p) in data.items() if p}

    def counts(t):
        return {f"{a} x {b}": len(t[a].overlap(t[b])) for a, b in CHECK_PAIRS if a in t and b in t}

    sc.frame_set(1)
    pilot_rig.data.pose_position = "REST"
    bpy.context.view_layer.update()
    base = counts(trees())
    pilot_rig.data.pose_position = "POSE"
    report = {"baseline": base}
    for f in range(P_LIFT, END + 1, 4):
        sc.frame_set(f)
        c = counts(trees())
        hits = {k: v - base.get(k, 0) for k, v in c.items() if v - base.get(k, 0) > 0}
        if hits:
            report[str(f)] = hits
    out.mkdir(parents=True, exist_ok=True)
    (out / "check.json").write_text(json.dumps(report, indent=2) + "\n")
    print("CHECK", json.dumps(report))


# --------------------------------------------------------------------------------------
# Sound bed (the game's SFX only) and encoding
# --------------------------------------------------------------------------------------

AUDIO_RATE = 48000
# v4's ring-out layers (raw sample gains, before the bed's normalisation): the pour's rush, each
# drip, and how far the drips fade across the ring-out.
POUR_VOL = 0.035
DRIP_VOL = 0.03
DRIP_FADE_DB = 12.0


def lowpass(x, cutoff: float, q: float):
    """The RBJ low pass that aud's Sound.lowpass computes, run from rest (zero state), so every
    run gives the same samples. x: (samples, channels) at AUDIO_RATE."""
    import numpy as np

    w0 = 2.0 * math.pi * cutoff / AUDIO_RATE
    alpha = math.sin(w0) / (2.0 * q)
    c = math.cos(w0)
    norm = 1.0 + alpha
    b0 = b2 = (1.0 - c) / (2.0 * norm)
    b1 = (1.0 - c) / norm
    a1, a2 = -2.0 * c / norm, (1.0 - alpha) / norm
    out = np.empty(x.shape, dtype=np.float32)
    for ch in range(x.shape[1]):
        xs = x[:, ch].astype(np.float64).tolist()
        ys = [0.0] * len(xs)
        x1 = x2 = y1 = y2 = 0.0
        for i, v in enumerate(xs):
            y = b0 * v + b1 * x1 + b2 * x2 - a1 * y1 - a2 * y2
            ys[i] = y
            x2, x1, y2, y1 = x1, v, y1, y
        out[:, ch] = ys
    return out


def write_wav(path: Path, data, floating: bool = False) -> None:
    """A plain RIFF WAV of exactly these samples: 16-bit, or 32-bit float (which keeps values past
    1.0). aud's writer runs a few hundred samples past the end with stale data (v3's bed ended in
    752 of them, a pop on the cut to the Bell) and clamps floats to 1.0."""
    import struct

    import numpy as np

    data = np.asarray(data, dtype=np.float32)
    if floating:
        pcm, tag, bits = data.astype("<f4").tobytes(), 3, 32
    else:
        pcm, tag, bits = np.clip(np.round(data * 32767.0), -32768, 32767).astype("<i2").tobytes(), 1, 16
    ch = data.shape[1]
    align = ch * bits // 8
    fmt = struct.pack("<HHIIHH", tag, ch, AUDIO_RATE, AUDIO_RATE * align, align, bits) + (struct.pack("<H", 0) if floating else b"")
    body = b"fmt " + struct.pack("<I", len(fmt)) + fmt
    if floating:
        body += b"fact" + struct.pack("<II", 4, len(data))
    body += b"data" + struct.pack("<I", len(pcm)) + pcm
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(b"RIFF" + struct.pack("<I", 4 + len(body)) + b"WAVE" + body)


def sound_bed(path: Path, stem: Optional[Path] = None) -> Path:
    """The segment's sound: the game's SFX, slowed and filtered, over the score's section.

    The bed is g * (s * sfx + k * score): the effects normalised to 0.8 peak (s), the score's
    section to 0.55 peak (k), the sum to -1 dBFS (g). `stem` (v4) gets the effects alone in the
    score's units, s / k * sfx, with no g and no normalisation of its own, so laid under the
    score at unity it sits exactly as in this mix. It is 32-bit float, as it can peak above 1."""
    import aud
    import numpy as np

    def sfx(name: str):
        return aud.Sound(str(SFX_DIR / f"{name}.mp3")).resample(AUDIO_RATE, True).rechannel(aud.CHANNELS_STEREO)

    sec = lambda frame: (frame - 1) / FPS
    total = (END + TAIL_BLACK) / FPS
    cut = END / FPS
    hit = SCORE_HIT - SCORE_IN           # the score's last hit, in segment seconds
    DRONE_SINK = ((0.0, 1.0), (hit, 1.0), (hit + 0.8, 0.5), (hit + 1.6, 0.22), (hit + 2.4, 0.1), (cut - 0.3, 0.04), (cut, 0.0))
    bed = np.zeros((int(round(total * AUDIO_RATE)), 2), dtype=np.float32)

    def place(data, at: float, until: Optional[float] = None, into=None) -> None:
        into = bed if into is None else into
        start = int(round(at * AUDIO_RATE))
        if start < 0:
            data, start = data[-start:], 0
        end = min(len(into), start + len(data), int(round((until or total) * AUDIO_RATE)))
        if end > start:
            into[start:end] += data[: end - start]

    def layer(name: str, cutoff: float, pitch: float, vol: float, q: float = 0.7, fade_in: float = 0.0, fade_out: float = 0.0, length: float = 0.0):
        """Low-passed, slowed and scaled samples. v4: the low pass is lowpass() below, not aud's,
        which starts from uninitialised state: its output differed on every run, now and then
        blew up (reel_catch_2 nearly always, so v3 dropped it), so the effects' peak, and with
        it the whole mix's balance, shifted from run to run."""
        raw = sfx(name).data().astype(np.float32)
        d = aud.Sound.buffer(lowpass(raw, cutoff, q), AUDIO_RATE).pitch(pitch).resample(AUDIO_RATE, True).rechannel(aud.CHANNELS_STEREO).data().astype(np.float32)
        peak = float(np.abs(d).max()) if d.size else 0.0
        if not (math.isfinite(peak) and peak < 1.5):
            raise SystemExit(f"AUDIO {name}: low pass gave peak {peak}")
        data = d * vol
        if length:
            data = data[: int(length * AUDIO_RATE)]
        n = len(data)
        if fade_in:
            k = min(n, int(fade_in * AUDIO_RATE))
            data[:k] *= np.linspace(0.0, 1.0, k, dtype=np.float32)[:, None]
        if fade_out:
            k = min(n, int(fade_out * AUDIO_RATE))
            data[n - k:] *= np.linspace(1.0, 0.0, k, dtype=np.float32)[:, None]
        return data

    def onset(data) -> float:
        """Seconds from a layer's start to its attack (first sample at a third of its peak)."""
        a = np.abs(data).max(axis=1)
        return float(np.argmax(a >= a.max() / 3.0)) / AUDIO_RATE if a.size and a.max() > 0 else 0.0

    def envelope(points) -> "np.ndarray":
        """A gain curve over the bed from (seconds, gain) points, linear between them."""
        t = np.arange(len(bed), dtype=np.float64) / AUDIO_RATE
        xs, ys = zip(*points)
        return np.interp(t, xs, ys).astype(np.float32)[:, None]

    # A low, oily drone under everything: the Well's ambience slowed and darkened, looped. v4: from
    # the last hit it sinks with the ring-out, staying 6-9 dB under it, and is gone by the end.
    drone = np.zeros_like(bed)
    amb = layer("vortex_ambience_1", 1600.0, 0.55, 0.16, fade_in=1.2, fade_out=1.2)
    for k in range(5):
        place(amb, k * 4.6, cut, into=drone)
    bed += drone * envelope(DRONE_SINK)
    # The flares: a soft roar under the rig close-up.
    place(layer("thruster_loop_1", 900.0, 0.5, 0.22, fade_in=0.4, fade_out=0.5, length=1.8), sec(SHOTS[1][1]), sec(SHOTS[2][1]))
    # The head breaks the surface: a slow, heavy glug.
    place(layer("well_fall_1", 1400.0, 0.4, 0.35), sec(P_BREAK) - 0.05)
    place(layer("reel_catch_2", 2000.0, 0.45, 0.18), sec(P_BREAK + 4))
    # The arms break the oil behind him: big low surges and plate creaks.
    place(layer("well_fall_2", 700.0, 0.55, 0.55), sec(M_WHIPS + 8) - 0.3)
    place(layer("vanguard_servo_2", 3000.0, 0.45, 0.3), sec(M_TENT))
    place(layer("reel_catch_1", 2500.0, 0.5, 0.35), sec(M_TENT + 10))
    # The gesture: a tight servo whine as the arms spread; a metallic flex as they curl.
    place(layer("vanguard_servo_1", 5000.0, 0.6, 0.32), sec(P_SPREAD))
    for i in range(4):   # each finger's string: a small plate tick as its arm answers
        place(layer("vanguard_metal_1", 4000.0, 0.7 + 0.06 * i, 0.12), sec(P_WORK + 3.6 * i + 4))
    place(layer("vanguard_metal_3", 3500.0, 0.5, 0.4), sec(P_CURL + 2))
    # The mantle rears: a long swell, a slam, oil sheeting off.
    place(layer("well_fall_1", 600.0, 0.5, 0.6), sec(M_REAR + 6))
    place(layer("dunk_slam_2", 1200.0, 0.5, 0.8, 0.8), sec(M_CROWN) - 0.02)
    place(layer("vanguard_servo_3", 2500.0, 0.4, 0.3), sec(M_CROWN + 14))
    # The eyes: a cold rising tone, then the flare, its slam's attack on the score's last hit.
    place(layer("well_flash_1", 4000.0, 0.7, 0.3), sec(M_EYES))
    place(layer("special_2", 3000.0, 0.6, 0.35), sec(M_FLARE) - 0.1)
    slam = layer("dunk_slam_1", 800.0, 0.45, 0.6, 0.8)
    place(slam, hit - onset(slam))
    # v4, the ring-out: the lake carries on under it, quietly, and settles with it. Oil pours off
    # the towering machine (the flares' roar slowed right down and darkened to a heavy rush), and
    # drops fall back into the lake, thinning out: low plops, near and far.
    pour = np.zeros_like(bed)
    rush = layer("thruster_loop_1", 650.0, 0.42, POUR_VOL, fade_in=1.5, fade_out=1.5)
    place(rush, sec(M_TOP + 8), into=pour)
    place(rush[::-1].copy(), sec(M_TOP + 8) + 2.7, into=pour)
    bed += pour * envelope(((0.0, 1.0), (hit + 0.5, 1.0), (hit + 2.0, 0.5), (cut - 0.9, 0.3), (cut, 0.0)))
    drips = np.zeros_like(bed)
    drip_kinds = [layer("countdown_tick_2", 1600.0, p, 1.0) for p in (0.5, 0.56, 0.63, 0.7)]
    drip_kinds += [layer("countdown_tick_1", 1400.0, p, 0.8) for p in (0.42, 0.48, 0.55)]
    plops = [layer("ui_back_1", 900.0, p, 1.0, fade_out=0.15) for p in (0.42, 0.47)]
    rng = random.Random(23)
    t, t_end = sec(M_FLARE + 6), cut - 0.45
    while t < t_end:
        x = (t - sec(M_FLARE)) / (t_end - sec(M_FLARE))     # 0 -> 1 across the ring-out
        heavy = rng.random() < 0.12
        d = (rng.choice(plops) if heavy else rng.choice(drip_kinds)) * (DRIP_VOL * rng.uniform(0.6, 1.2) * 10 ** (-DRIP_FADE_DB * x / 20.0))
        pan = rng.uniform(-0.35, 0.35)
        place(d * np.array([1.0 - pan, 1.0 + pan], dtype=np.float32), t, into=drips)
        t += rng.uniform(0.18, 0.5) * (1.0 + 1.6 * x)
    bed += drips
    k = int(0.02 * AUDIO_RATE)    # no click at the cut
    bed[-k:] *= np.linspace(1.0, 0.0, k, dtype=np.float32)[:, None]
    # The score's section for this segment goes under the effects, sample-exact.
    sfx_peak = float(np.abs(bed).max()) or 1.0
    s_gain = 0.8 / sfx_peak
    bed *= s_gain
    if SCORE.exists():
        music = aud.Sound(str(SCORE)).resample(AUDIO_RATE, True).rechannel(aud.CHANNELS_STEREO).data().astype(np.float32)
        a = int(round(SCORE_IN * AUDIO_RATE))
        seg = music[a:a + len(bed)]
        k_gain = 0.55 / (float(np.abs(seg).max()) or 1.0)
        if stem is not None:
            fx = bed / k_gain
            write_wav(stem, fx, floating=True)
            db = lambda x: 20.0 * math.log10(float(np.sqrt(np.mean(np.square(x, dtype=np.float64)))) + 1e-12)
            print(f"AUDIO stem {stem}: {len(fx)} samples ({len(fx) / AUDIO_RATE * FPS:.2f} frames), the SFX at {s_gain / k_gain:.6f} x their raw sum "
                  f"(0.8 / SFX peak {sfx_peak:.4f}, over 0.55 / score peak {0.55 / k_gain:.4f}); peak {float(np.abs(fx).max()):.3f}, "
                  f"RMS {db(fx):.1f} dB; ring-out {db(fx[int(hit * AUDIO_RATE):]):.1f} dB vs the score's {db(seg[int(hit * AUDIO_RATE):]):.1f} dB")
            for t0 in np.arange(hit, cut, 0.5):
                i0, i1 = int(t0 * AUDIO_RATE), int(min(cut, t0 + 0.5) * AUDIO_RATE)
                print(f"AUDIO   {t0:5.2f}s (f{1 + t0 * FPS:5.1f}): SFX {db(fx[i0:i1]):6.1f} dB, score {db(seg[i0:i1]):6.1f} dB")
        seg = seg * k_gain
        bed[: len(seg)] += seg
        print(f"AUDIO score {SCORE.name} {SCORE_IN:.3f}-{SCORE_IN + len(bed) / AUDIO_RATE:.3f} s under the effects")
    else:
        if stem is not None:
            raise SystemExit(f"{SCORE} missing: the SFX stem is written in the score's units")
        print("AUDIO score missing; effects only")
    peak = float(np.abs(bed).max()) or 1.0
    gain = min(1.0, 10 ** (-1.0 / 20.0) / peak)
    bed *= gain
    print(f"AUDIO bed gain g {gain:.4f}")
    write_wav(path, bed)
    print(f"AUDIO {path}: {len(bed)} samples")
    return path


CARD_FONTS = REPO / "apps" / "game-web" / "public" / "assets" / "fonts"


def add_card(sc, start: int, end: int, channel: int = 4) -> None:
    """The fighter's name card, a temporary one: "THE ABYSSAL" in Syncopate 700 over a thin
    orchid rule, the role beneath in Syncopate 400, and a sea-green "NAME TBC" tag so it
    can't be mistaken for final. Event Horizon colours (src/view/menuThemes.ts). Fades and
    slides in from `start`."""
    W, H = sc.render.resolution_x, sc.render.resolution_y
    bold = bpy.data.fonts.load(str(CARD_FONTS / "Syncopate-700.woff2"), check_existing=True)
    light = bpy.data.fonts.load(str(CARD_FONTS / "Syncopate-400.woff2"), check_existing=True)
    se = sc.sequence_editor
    length = end - start + 1
    x0 = 0.062

    def text(name, body, font, size, colour, y, ch, delay, slide=0.012, shadow=True):
        t = se.strips.new_effect(name, "TEXT", ch, start, length=length)
        t.text = body
        t.font = font
        t.font_size = size * H
        t.color = colour + (1.0,)
        t.anchor_x, t.anchor_y, t.alignment_x = "LEFT", "BOTTOM", "LEFT"
        t.use_shadow = shadow
        t.shadow_color = (0.03, 0.0, 0.08, 0.85)
        t.shadow_offset = 0.04
        t.shadow_blur = 0.6
        t.blend_type = "ALPHA_OVER"
        for f, a, x in ((start + delay, 0.0, x0 + slide), (start + delay + 9, 1.0, x0)):
            t.blend_alpha = a
            t.keyframe_insert("blend_alpha", frame=f)
            t.location = (x, y)
            t.keyframe_insert("location", frame=f)
        return t

    text("card_tag", "NAME TBC  /  TEMP CARD", light, 0.019, (0.557, 0.941, 0.769), 0.252, channel, 6, slide=0.0)
    text("card_name", "THE ABYSSAL", bold, 0.074, (0.953, 0.910, 1.0), 0.160, channel + 1, 0, slide=0.02)
    rule = se.strips.new_effect("card_rule", "COLOR", channel + 2, start, length=length)
    rule.color = (0.851, 0.549, 1.0)
    rule.blend_type = "ALPHA_OVER"
    try:   # Blender 5: colour strips have their own size
        rule.width, rule.height = int(0.33 * W), max(2, int(round(0.0035 * H)))
    except (AttributeError, TypeError):
        rule.transform.scale_x, rule.transform.scale_y = 0.33, max(2.0, 0.0035 * H) / H
    rule.transform.offset_x = (x0 + 0.165 - 0.5) * W
    rule.transform.offset_y = (0.148 - 0.5) * H
    for f, a in ((start + 3, 0.0), (start + 12, 0.9)):
        rule.blend_alpha = a
        rule.keyframe_insert("blend_alpha", frame=f)
    text("card_role", "GRAPPLER", light, 0.024, (0.804, 0.722, 0.933), 0.100, channel + 3, 8, slide=0.0)


def card_still(src: Path, dst: Path) -> None:
    """Put the name card over a still (the shot-8 look frame)."""
    sc = bpy.data.scenes.new("card_still")
    from_img = bpy.data.images.load(str(src))
    sc.render.resolution_x, sc.render.resolution_y = from_img.size[0], from_img.size[1]
    sc.render.resolution_percentage = 100
    sc.view_settings.view_transform = "Standard"
    sc.frame_start = sc.frame_end = 30
    se = sc.sequence_editor_create()
    img = se.strips.new_image("still", str(src), 1, 1)
    img.frame_final_duration = 40
    add_card(sc, 1, 40)
    sc.render.use_sequencer = True
    sc.render.use_compositing = False
    sc.render.image_settings.file_format = "PNG"
    sc.render.filepath = str(dst)
    sc.frame_set(30)
    bpy.ops.render.render(write_still=True, scene=sc.name)
    print("CARD STILL", dst)


def encode(frames_dir: Path, audio: Path, target: Path, share: bool, base: Optional[Path] = None) -> None:
    sc = bpy.data.scenes.new(f"encode_{target.stem}")
    sc.render.fps = FPS
    sc.frame_start, sc.frame_end = 1, END + TAIL_BLACK
    sc.render.resolution_x, sc.render.resolution_y = (1280, 720) if share else (1920, 1080)
    sc.render.resolution_percentage = 100
    sc.render.resolution_percentage = 100
    sc.view_settings.view_transform = "Standard"
    se = sc.sequence_editor_create()
    strips = se.strips
    target_w = 1280 if share else 1920
    files = {int(f.stem): f for f in frames_dir.glob("*.png") if f.stem.isdigit()}
    if base is not None:
        # Untouched shots come from the previous delivery; re-rendered ranges sit on top.
        mv = strips.new_movie("base", str(base), 1, 1)
        mv.transform.filter = "BILINEAR"
        mv.transform.scale_x = mv.transform.scale_y = target_w / 1920.0
    elif len(files) < END:
        raise SystemExit(f"{frames_dir} has {len(files)} frames, expected {END}")
    runs, start = [], None
    for f in range(1, END + 2):
        if f in files and start is None:
            start = f
        elif f not in files and start is not None:
            runs.append((start, f - 1))
            start = None
    for lo, hi in runs:
        img = strips.new_image(f"picture_{lo}", str(files[lo]), 2, lo)
        for f in range(lo + 1, hi + 1):
            img.elements.append(files[f].name)
        img.transform.filter = "BILINEAR"
        img.transform.scale_x = img.transform.scale_y = target_w / 1280.0
    print("ENCODE ranges", runs, "over", base.name if base else "nothing")
    if TAIL_BLACK:
        black = strips.new_effect("black", "COLOR", 2, END + 1, length=TAIL_BLACK)
        black.color = (0.0, 0.0, 0.0)
    strips.new_sound("bed", str(audio), 3, 1)
    if NAME_CARD:
        add_card(sc, CARD_IN, END)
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


def audio_paths(frames_dir: Path) -> Tuple[Path, Path]:
    """The sound bed (score + SFX) and the SFX-only stem in the score's units."""
    return frames_dir / "audio" / "abyssal_oil_lake_bed.wav", frames_dir / "audio" / "abyssal_oil_lake_sfx_only.wav"


def encode_all(out: Path, frames_dir: Path, base: Optional[Path] = None, version: str = "v4") -> None:
    audio = sound_bed(*audio_paths(frames_dir))
    frames = frames_dir / "frames"
    tag = version if NAME_CARD else f"{version}_nocard"
    encode(frames, audio, out / f"abyssal_oil_lake_layout_{tag}_review_1080p.mp4", share=False, base=base)
    encode(frames, audio, out / f"abyssal_oil_lake_layout_{tag}_share_720p.mp4", share=True, base=base)


def make_sheets(out: Path, frames_dir: Path, frame_range=None, step: int = 1, version: str = "v4") -> None:
    """Three frames a shot; or, with frame_range, every `step`th frame of a range."""
    from PIL import Image, ImageDraw

    frames = frames_dir / "frames"
    picks = []
    if frame_range:
        lo, hi = frame_range
        keep = {f for f in (M_FLARE - 1, M_FLARE, M_FLARE + 1) if lo <= f <= hi}   # the flare, frame by frame
        picks = [(shot_of(f), f) for f in sorted(set(range(lo, hi + 1, step)) | keep)]
        cols, tw, th = 8, 320, 180
        name = f"abyssal_{version}_sheet_f{lo}-{hi}.jpg"
    else:
        for shot, lo, hi in SHOTS:
            for f in (lo + (hi - lo) // 5, (lo + hi) // 2, hi - (hi - lo) // 6):
                picks.append((shot, f))
        cols, tw, th = 6, 320, 180
        name = f"abyssal_layout_{version}_contact.jpg"
    rows = math.ceil(len(picks) / cols)
    sheet = Image.new("RGB", (cols * tw, rows * (th + 18)), (10, 8, 14))
    d = ImageDraw.Draw(sheet)
    for i, (shot, f) in enumerate(picks):
        p = frames / f"{f:04d}.png"
        if not p.exists():
            continue
        im = Image.open(p).convert("RGB").resize((tw, th))
        x, y = (i % cols) * tw, (i // cols) * (th + 18)
        sheet.paste(im, (x, y + 18))
        d.text((x + 4, y + 3), f"{shot}  f{f}" + ("  flare (score hit)" if f == M_FLARE else ""), fill=(200, 190, 220))
    out.mkdir(parents=True, exist_ok=True)
    sheet.save(out / name, quality=90)
    print("SHEET", out / name)


# --------------------------------------------------------------------------------------
# Modes
# --------------------------------------------------------------------------------------


def render_cycles_stills(out: Path, samples: Optional[int], cams, frames=None) -> None:
    sc = bpy.context.scene
    sc.render.engine = "CYCLES"
    cy = sc.cycles
    cy.samples = samples or 96
    cy.use_adaptive_sampling = True
    cy.adaptive_threshold = 0.02
    cy.use_denoising = True
    cy.denoiser = "OPENIMAGEDENOISE"
    cy.max_bounces = 8
    cy.diffuse_bounces = 3
    cy.glossy_bounces = 4
    cy.transmission_bounces = 4
    cy.volume_bounces = 0
    cy.transparent_max_bounces = 16
    cy.caustics_reflective = cy.caustics_refractive = False
    sc.render.resolution_x, sc.render.resolution_y = 1920, 1080
    sc.render.resolution_percentage = 100
    sc.render.use_motion_blur = True
    sc.render.motion_blur_shutter = 0.5
    times = {}
    for frame, name in ([(f, shot_of(f)) for f in frames] if frames else CYCLES_STILLS):
        t = render_frame(out / "cycles" / f"abyssal_look_{name}_f{frame:04d}.png", frame, cams)
        times[name] = t
        print(f"CYCLES {name} f{frame} {t:.1f}s")
    (out / "cycles" / ("times.txt" if not frames else "times_extra.txt")).write_text("".join(f"{k} {v:.1f}s\n" for k, v in times.items()))


def main() -> None:
    opts = parse_args(sys.argv)
    out = Path(opts["out"])
    frames_dir = Path(opts["frames_dir"])
    if opts["sheets"]:
        rng = opts["sheet_range"]
        make_sheets(out, frames_dir, rng, max(1, (rng[1] - rng[0]) // 60) if rng else 1, str(opts["version"]))
        return
    if opts["encode"]:
        encode_all(out, frames_dir, opts["base_video"], str(opts["version"]))
        return
    if opts["audio"]:
        sound_bed(*audio_paths(frames_dir))
        return
    if opts["card_still"]:
        card_still(*opts["card_still"])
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
        BLEND_PATH.parent.mkdir(parents=True, exist_ok=True)
        bpy.ops.wm.save_as_mainfile(filepath=str(BLEND_PATH), compress=True)


if __name__ == "__main__":
    if bpy is None:
        o = parse_args(sys.argv)
        r = o["sheet_range"]
        make_sheets(Path(o["out"]), Path(o["frames_dir"]), r, max(1, (r[1] - r[0]) // 60) if r else 1, str(o["version"]))
    else:
        main()
