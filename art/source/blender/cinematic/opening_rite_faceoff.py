"""The Rite's pilot face-off: James's note after the full animatic (2026-12-10), "when they
clash, fade in the two pilots' heads facing each other".

A pre-rendered-CG face-off (Soulcalibur / FF-style) laid over R04-R07: the two pilots' heads in
near-profile, large, facing each other across the clash's flash in the centre of frame. Screen
direction follows the mechs (Vanguard attacks from screen left, the Seer from the right), so his
pilot is on the left facing right, hers on the right facing left. James: 3D heads, stylised, "not
after realism".

  * Vigil (Vanguard's pilot, internal id "vanguard"): intense but alive. Brows set hard, lids
    narrowed and focused on her, a squint against the flash, the corner of his mouth pulling, the
    eyes making small corrections; they catch the amber flash (a catchlight on each cornea, the
    whites toned down so they don't glare; the pilot's own glass corneas render black in EEVEE).
    His hair takes its own amber rim.
  * The Seer's pilot (round 3: lean V face, short choppy black hair, a narrow cloth blindfold):
    her two violet eyes burn through the dark cloth and light her cheekbones and brow.
  * Chiaroscuro: each face is lit only in its own colour, amber or violet, from the flash between
    them (a hard key on the face front), a clean rim from behind on the back of the head, a kicker
    down the profile, and almost no fill, so the shadows go deep.

v5 (James on v4: "the face-off looks good but I wish they'd emote a bit"): the look, the lighting
and the framing are v4's; the faces now play the fight's beats (`arcs()`). He flinches from each
flash, bears down through the grind with his head pushing into her, snarls at the peak of the lock
and comes off it as it gives; she holds a cold calm, her glow flaring and her head lifting on each
flash, her lips tightening, then a breath and the calm cracks into a sneer. Both breathe and never
hold still. Only the pilots' own expression keys and bones are used (sliders opened in-scene).

Rendered as two transparent passes per frame (frames_vg/, frames_se/), so neither light touches
the other face. Each pass is finished in its own compositor: the hot eyes bloom (the bloom is kept
as semi-transparent glow outside the silhouette, so it lands on the fight like light), and the
neck and shoulders fade out below the jaw so the heads float. Frames are numbered in the Rite's own
frame numbers; opening_rite_edit.py lays them over the fight with an alpha-over, fading in on the
clash flash and out as the grind breaks.

  desk_render.sh <job> ~/gwrev-render/rite/faceoff_v5 art/source/blender/cinematic/opening_rite_faceoff.py --frames 160-200
  ... --stills 172,196,214,228 [--seer PATH] [--res 50]
"""

from __future__ import annotations

import math
import sys
import time
from pathlib import Path

import bpy
from mathutils import Euler, Matrix, Vector

SCRIPT = Path(__file__).resolve()
sys.path.insert(0, str(SCRIPT.parent))
import opening_rite_common as C  # noqa: E402
import opening_rite_timing as T  # noqa: E402

FO_FIRST, FO_LAST = 160, 240                 # Rite frames the overlay covers
F_CLASH = T.rite_frame("R04_clash", 84)      # 165.5: the flash
F_GRIND = next(r["start"] for r in T.RITE if r["name"] == "R05_grind")   # 186
F_LOCK = next(r["start"] for r in T.RITE if r["name"] == "R06_lock")     # 207
F_BREAK = T.rite_frame("R07_break", 110)     # 236.3: they break apart
F_CRACK = F_LOCK + 4.0                       # 211: her calm cracks as his push lands (v5)
F_PEAK = F_LOCK + 9.0                        # 216: the peak of the lock
F_REL = F_BREAK - 11.0                       # 225.3: the lock gives, into R07's break
FADE_IN = (F_CLASH - 1.5, F_CLASH + 16.0)    # used by the edit
FADE_OUT = (F_BREAK - 12.0, F_BREAK + 1.0)

VG_TURN, SE_TURN = 20.0, 35.0                # each face turned this far from profile toward the lens
AMBER = C.srgb("#ff9a1a")[:3]
VIOLET = C.srgb("#a24bff")[:3]
EYE_Z = 1.65
EYE_X = 0.115                                # each pilot's eyes this far from the centre line
LOOK = "AgX - High Contrast"
EXPOSURE = 0.0
# Per pass: the flash key (on the face front), the rim (behind, high, outside), the kicker
# (behind the gap, down the profile) and a breath of fill so the shadows stay deep but not dead.
LIGHT_E = {
    "vg": {"key": 1.3, "rim": 220.0, "kick": 12.0, "fill": 0.08, "hair": 700.0},
    "se": {"key": 0.9, "rim": 220.0, "kick": 12.0, "fill": 0.06},
}
# Her eyes through the cloth: the band's own almond glows (its broad wash cut to `broad` of the
# pilot's), hot almond cores on the cloth, and a light off each eye onto her cheekbones and brow.
SE_GLOW = {"cloth": 4.0, "broad": 0.12, "core": 50.0, "light": 1.0}
VG_SCLERA = 0.45                             # his eyes' albedo under the flash, so the whites don't glare
VG_CATCH = 9.0                               # the flash's catchlight in his eyes (emission strength)
BLOOM = {"threshold": 2.5, "strength": 1.0, "size": 0.55}
NECK_FADE = (0.03, 0.20)                     # alpha ramps up over this height of frame (from the bottom)
# v5's expression ranges (in-scene key values, on top of each pilot's baked neutral). In
# near-profile his mouth keys read only when pushed well past their sliders (and are masked to
# the mouth, mouth_masks); her sneer's cheek crease cuts too hard past SE_SNEER, and her brow
# dents the band past about 0.3 of brow_down with it.
EXPR_MAX = 3.0                               # the sliders are opened to this in the scene
VG_BROW_MAX = 1.3
SE_SNEER = 1.9                               # her smile_cruel (the near corner) at the crack


def args():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    o = {"out": C.OUT_ROOT / "faceoff_v5", "frames": None, "stills": None, "seer": None, "res": 100, "samples": 24}
    i = 0
    while i < len(argv):
        a = argv[i]
        if a == "--out":
            i += 1; o["out"] = Path(argv[i]).expanduser()
        elif a == "--frames":
            i += 1; lo, _, hi = argv[i].partition("-"); o["frames"] = (int(lo), int(hi or lo))
        elif a == "--stills":
            i += 1; o["stills"] = [int(x) for x in argv[i].split(",") if x]
        elif a == "--seer":
            i += 1; o["seer"] = argv[i]
        elif a == "--res":
            i += 1; o["res"] = int(argv[i])
        elif a == "--samples":
            i += 1; o["samples"] = int(argv[i])
        else:
            raise SystemExit(f"Unknown argument {a!r}")
        i += 1
    return o


def smooth(x):
    return C.smooth(x)


def pulse(f: float, at: float, width: float) -> float:
    return math.exp(-((f - at) / width) ** 2)


def eye_mid(P, rig) -> Vector:
    bpy.context.view_layer.update()
    return (P.bone_world(rig, "eye.L") + P.bone_world(rig, "eye.R")) / 2


def place(P, rig, facing_deg: float, eye_target: Vector) -> None:
    rig.rotation_mode = "XYZ"
    rig.rotation_euler = Euler((0.0, 0.0, math.radians(facing_deg)))
    rig.location = Vector((0, 0, 0))
    bpy.context.view_layer.update()
    rig.location = eye_target - eye_mid(P, rig)
    bpy.context.view_layer.update()


def facing(deg: float) -> Vector:
    a = math.radians(deg)
    return Vector((math.sin(a), -math.cos(a), 0.0))


def tremble(f: float, amp: float, seed: int) -> float:
    """The grind's shudder through the heads: on from the clash, strongest in the lock."""
    g = smooth((f - F_CLASH) / 3.0) * (0.5 + 0.5 * smooth((f - F_GRIND) / 4.0)) * (1 - smooth((f - F_BREAK) / 3.0))
    return amp * g * (math.sin(f * 2.31 + seed) * 0.6 + math.sin(f * 3.73 + 2 * seed) * 0.4)


def rise(f: float, a: float, b: float) -> float:
    """0 until a, easing to 1 at b."""
    return smooth((f - a) / (b - a))


def hit(f: float, at: float, attack: float, decay: float) -> float:
    """A reaction: up to 1 over `attack` frames, peaking at `at`, then dying away (time constant
    `decay` frames)."""
    if f <= at:
        return smooth((f - at + attack) / attack)
    return math.exp(-(f - at) / decay)


def arcs(f: float) -> dict:
    """v5 (James on v4: "I wish they'd emote a bit"): the two faces' arcs as 0..1 curves, keyed to
    the fight's beats and to each other. The clash flash lands while the heads are only starting
    to fade in, so each reaction to it dies away slowly enough to read, and the grind's own flash
    (R05's first frames, at full opacity) hits them again.

      him:  flinches from each flash; bears down through the grind (brows driving down, jaw set,
            the head pushing forward into her); strains into a snarl at the peak of the lock;
            narrows against her flare; comes off it as the lock gives.
      her:  cold calm; the glow flares and her head lifts on each flash; the lips tighten through
            the grind; a breath, then, as his push lands, the calm cracks into a sneer, the glow
            flaring again; the sneer half-holds as they come apart."""
    rel = rise(f, F_REL, F_REL + 7.0)
    return {
        "release": rel,
        # him
        "flash": max(hit(f, F_CLASH + 1.0, 1.5, 7.0), 0.85 * hit(f, F_GRIND + 1.0, 1.0, 5.0)),
        "grind": rise(f, F_CLASH + 4.0, F_LOCK + 2.0),
        "push": rise(f, F_GRIND - 2.0, F_LOCK + 4.0) * (1.0 - 0.85 * rel),
        "snarl": rise(f, F_LOCK + 1.0, F_PEAK + 1.0) * (1.0 - 0.7 * rel),
        "glare": hit(f, F_CRACK + 3.0, 1.5, 6.0),        # his eyes narrow against her flare
        # her
        "flare": max(hit(f, F_CLASH + 1.5, 2.0, 10.0), 0.8 * hit(f, F_GRIND + 1.5, 1.5, 7.0),
                     0.9 * hit(f, F_CRACK + 2.0, 2.0, 9.0)),
        "tight": rise(f, F_CLASH + 8.0, F_LOCK),
        "breath": hit(f, F_CRACK - 1.0, 5.0, 5.0),       # her intake before it cracks
        "crack": rise(f, F_CRACK, F_PEAK + 2.0) * (1.0 - 0.4 * rel),
    }


class Breath:
    """A breathing cycle whose rate can change (the phase is integrated frame by frame)."""

    def __init__(self, phase: float = 0.0):
        self.phase, self.f = phase, None

    def __call__(self, f: float, period: float) -> float:
        if self.f is not None:
            self.phase += 2 * math.pi * (f - self.f) / period
        self.f = f
        return math.sin(self.phase)


def area_light(name: str, colour, energy: float, loc: Vector, aim: Vector, size: float, coll, shadow=True) -> bpy.types.Object:
    d = bpy.data.lights.new(name, "AREA")
    d.color = colour
    d.energy = energy
    d.size = size
    d.use_shadow = shadow
    o = bpy.data.objects.new(name, d)
    coll.objects.link(o)
    o.location = loc
    o.rotation_mode = "QUATERNION"
    o.rotation_quaternion = (aim - loc).to_track_quat("-Z", "Y")
    return o


def glow_bead(name: str, colour, strength: float, radius: float, power: float, parent, bone: str, world: Vector, coll, shape=None):
    """A soft emissive sphere (bright face-on, fading to nothing at its silhouette); `shape`, a
    3x3 matrix in world axes, squashes it (e.g. into an almond along the band)."""
    import bmesh
    mat = C.fresnel_glow(name, colour, strength, power=power)
    me = bpy.data.meshes.new(name)
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=24, v_segments=12, radius=radius)
    if shape is not None:
        for v in bm.verts:
            v.co = shape @ v.co
    bm.to_mesh(me)
    bm.free()
    me.materials.append(mat)
    ob = bpy.data.objects.new(name, me)
    coll.objects.link(ob)
    ob.parent = parent
    ob.parent_type = "BONE"
    ob.parent_bone = bone
    bpy.context.view_layer.update()
    ob.matrix_world = Matrix.Translation(world)
    ob.visible_shadow = False
    return ob


# --- Vigil ---------------------------------------------------------------------------------------

def vg_corneas(vg) -> None:
    """The pilot's glass corneas refract a black world in EEVEE and render black. This scene's copy
    swaps their material for a clear coat (transparent plus a glossy reflection), so the iris reads
    through (the catchlight is vg_lights()'s)."""
    mat = bpy.data.materials.new("FO_vg_cornea_gloss")
    nt = mat.node_tree if mat.node_tree else None
    if nt is None:
        mat.use_nodes = True
        nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    tr = nt.nodes.new("ShaderNodeBsdfTransparent")
    gl = nt.nodes.new("ShaderNodeBsdfGlossy")
    gl.inputs["Color"].default_value = (0.3, 0.3, 0.3, 1.0)
    gl.inputs["Roughness"].default_value = 0.02
    add = nt.nodes.new("ShaderNodeAddShader")
    nt.links.new(tr.outputs[0], add.inputs[0])
    nt.links.new(gl.outputs[0], add.inputs[1])
    nt.links.new(add.outputs[0], out.inputs["Surface"])
    mat.surface_render_method = "BLENDED"
    mat.use_backface_culling = True
    for ob in vg.children_recursive:
        if "cornea" in ob.name and ob.type == "MESH":
            for slot in ob.material_slots:
                slot.material = mat
            ob.hide_render = False
            ob.visible_shadow = False
    # The whites under a flash this close glare like lamps: this scene's copy of his eye material
    # is darkened, so the iris and the catchlight carry the eye.
    em = bpy.data.materials.get("PILOT_vanguard_eye")
    bsdf = next((n for n in em.node_tree.nodes if n.type == "BSDF_PRINCIPLED"), None) if em else None
    if bsdf is not None:
        nt = em.node_tree
        mul = nt.nodes.new("ShaderNodeMix")
        mul.data_type, mul.blend_type = "RGBA", "MULTIPLY"
        ins = {i.identifier: i for i in mul.inputs}
        ins["Factor_Float"].default_value = 1.0
        ins["B_Color"].default_value = (VG_SCLERA, VG_SCLERA, VG_SCLERA, 1.0)
        bc = bsdf.inputs["Base Color"]
        if bc.is_linked:
            nt.links.new(bc.links[0].from_socket, ins["A_Color"])
        else:
            ins["A_Color"].default_value = bc.default_value
        nt.links.new({o.identifier: o for o in mul.outputs}["Result_Color"], bc)
    # His near-black hair takes no rim in EEVEE: lift it to a very dark brown (this scene's copy).
    hm = bpy.data.materials.get("PILOT_vanguard_hair")
    for n in (hm.node_tree.nodes if hm else []):
        if n.type == "BSDF_HAIR_PRINCIPLED" and n.parametrization == "COLOR" and not n.inputs["Color"].is_linked:
            n.inputs["Color"].default_value = (0.045, 0.032, 0.024, 1.0)


def vg_lights(P, vg, coll, eye: Vector, key_light, cam_pos: Vector) -> dict:
    """The catchlights and the hair rim.
      * The soft key is kept off his corneas (its reflection washed the whole glass into a bright
        slit). The flash shows in each eye as a small hot bead on the cornea, where the cornea's
        normal bisects the lens and the flash: EEVEE's reflection of a light that small is under a
        pixel. Lids and brows cover it when they cover the eye.
      * The hair takes its own rim from high behind, so his silhouette holds against the dark fight."""
    corneas = [o for o in vg.children_recursive if "cornea" in o.name and o.type == "MESH"]
    hair = [o for o in vg.children_recursive if o.type == "CURVES"]
    dg = bpy.context.evaluated_depsgraph_get()
    pcoll = vg.users_collection[0]
    flash = key_light.location.copy()
    for sd in ("L", "R"):
        c = P.bone_world(vg, f"eye.{sd}")
        n = ((cam_pos - c).normalized() + (flash - c).normalized()).normalized()
        cornea = next((o for o in corneas if o.name.endswith(f"eye.{sd}_cornea")), None)
        hit = None
        if cornea is not None:
            inv = cornea.matrix_world.inverted()
            ok, loc, _, _ = cornea.evaluated_get(dg).ray_cast(inv @ (c + n * 0.05), (inv.to_3x3() @ -n).normalized())
            hit = cornea.matrix_world @ loc if ok else None
        p = (hit if hit is not None else c + n * 0.0125) + n * 0.0003
        glow_bead(f"FO_vg_catch_{sd}", (1.0, 0.86, 0.66), VG_CATCH, 0.0009, 1.5, vg, "head", p, pcoll)
        print(f"FACEOFF catchlight {sd}: {'on the cornea' if hit is not None else 'estimated'} at {tuple(round(x, 4) for x in p)}")
    hr = area_light("FO_vg_hair", AMBER, LIGHT_E["vg"]["hair"], Vector((-0.30, 0.45, EYE_Z + 0.42)), eye + Vector((-0.05, 0.02, 0.09)), 0.30, coll)
    light_link([hr], hair, "INCLUDE", "FO_vg_hair_only")
    light_link([key_light], corneas, "EXCLUDE", "FO_vg_no_corneas")
    return {"hair": hr}


def open_sliders(P, rig) -> None:
    """Let the expression keys run past their sliders (in this scene only; the pilot files are
    untouched), so the near-profile face can be pushed far enough to read."""
    for ob in P._expr_meshes(rig):
        for kb in ob.data.shape_keys.key_blocks:
            if kb.name.startswith("expr_"):
                kb.slider_max = max(kb.slider_max, EXPR_MAX)


def mouth_masks(P, rig, near_side: str = "") -> None:
    """The sneer keys also raise the cheeks around the eyes (on Vigil, contempt about 4 mm per
    unit at each eye and smile_cruel 5 mm at the far one). Pushed to 2-3 to read in profile, his
    far eye's lower lid juts out past his nose bridge, and her near lower lid shows through the
    band. In this scene only, mask smile_cruel and contempt to the mouth and lower cheeks with
    vertex groups (`near_side` "R" keeps that side's half of contempt whole: his near cheek
    drawing up into his eye is part of the snarl)."""
    body = max(P._expr_meshes(rig), key=lambda o: len(o.data.vertices))
    to_rig = rig.matrix_world.inverted() @ body.matrix_world
    eye_z = rig.data.bones["eye.L"].head_local.z
    groups = {k: body.vertex_groups.new(name=f"FO_{k}_mask") for k in ("expr_contempt", "expr_smile_cruel")}
    buckets = {k: {} for k in groups}
    for v in body.data.vertices:
        p = to_rig @ v.co
        mouth = 1.0 - smooth((p.z - (eye_z - 0.045)) / 0.02)    # below the cheekbones
        near = 1.0 - smooth((p.x + 0.005) / 0.02) if near_side == "R" else 0.0   # the right side (x < 0)
        for k, w in (("expr_contempt", max(mouth, near)), ("expr_smile_cruel", mouth)):
            w = round(w, 2)
            if w > 0.0:
                buckets[k].setdefault(w, []).append(v.index)
    for k, vgroup in groups.items():
        for w, idx in buckets[k].items():
            vgroup.add(idx, w, "REPLACE")
        body.data.shape_keys.key_blocks[k].vertex_group = vgroup.name


def vg_face(P, vg, f: float, a: dict) -> float:
    """Intense and alive: set and glaring before the clash; screwing his eyes up and grimacing at
    each flash; the brows driving down and the jaw setting (the near corner of the mouth dragged
    back) as he bears down; a teeth-set snarl at the peak of the lock; a squint against her flare;
    the brows lifting off as the lock gives. Returns the lids' closure (the catchlights go under
    them)."""
    fl, g, sn, rel = a["flash"], a["grind"], a["snarl"], a["release"]
    strain = sn * math.sin(f * 0.55) * math.sin(f * 0.23 + 1.0)    # the snarl surges, never held
    brow = 0.35 + 0.45 * g + 0.35 * sn + 0.40 * fl - 0.45 * rel + 0.08 * strain
    lids = 0.04 + 0.05 * g + 0.08 * sn + 0.55 * fl + 0.10 * a["glare"] - 0.04 * rel
    lids += 0.03 * math.sin(f * 0.9) * math.sin(f * 0.37)      # never quite still
    P.set_expr(vg, "brow_down", min(VG_BROW_MAX, brow), frame=f)
    P.set_expr(vg, "blink", max(0.0, lids), frame=f)
    P.set_expr(vg, "brow_up", 0.30 * rel, frame=f)
    P.set_expr(vg, "contemplative", -0.20 * rel, frame=f)      # (the neutral carries 0.25: the lid on the iris)
    # contempt is his near (right) corner, smile_cruel the far one: dragged back and up they set
    # his jaw and bare the snarl (masked to the mouth in this scene: mouth_masks)
    P.set_expr(vg, "contempt", 0.15 + 0.80 * g + 2.00 * sn + 0.90 * fl + 0.35 * strain, frame=f)
    P.set_expr(vg, "smile_cruel", 0.10 * g + 1.20 * sn + 0.40 * fl + 0.20 * strain, frame=f)
    # Eyes on her (her eyes sit exactly +X of his), held a little short so the iris still reads
    # from the lens; a correction as the lock takes, a flick back as the grind shudders, and a
    # snap to her as she cracks.
    dart = 1.6 * pulse(f, F_LOCK - 1, 1.6) - 1.2 * pulse(f, F_GRIND + 7, 1.4) + 1.4 * pulse(f, F_CRACK + 1, 1.5)
    P.look_eyes(vg, yaw=0.55 * VG_TURN + dart, pitch=3.0 + 0.8 * dart, frame=f)
    return lids


# --- the Seer ---------------------------------------------------------------------------------------

def se_glow_points(se):
    """World positions of her two eyes' glow on the cloth's front: the blindfold material's own
    glow centres (object space x = +-0.034, z = 1.59), ray-cast onto the band."""
    bpy.context.view_layer.update()
    bands = [o for o in se.children_recursive if o.name in ("PILOT_seer_blindfold", "PILOT_seer_blindfold_wrap2")]
    dg = bpy.context.evaluated_depsgraph_get()
    pts = {}
    for sd, x in (("L", 0.03408), ("R", -0.03408)):
        best = None                                   # the frontmost cloth surface (either wrap) over the eye
        for band in bands:
            ev = band.evaluated_get(dg)
            o = Vector((x, 0.0, 1.59))
            for _ in range(6):
                ok, hit, _, _ = ev.ray_cast(o, Vector((0.0, -1.0, 0.0)), distance=0.3)
                if not ok:
                    break
                w = band.matrix_world @ hit
                if best is None or hit.y < best[0]:
                    best = (hit.y, w)
                o = hit + Vector((0.0, -0.0003, 0.0))
        pts[sd] = best[1] if best else bands[0].matrix_world @ Vector((x, -0.11, 1.59))
        print(f"FACEOFF seer glow {sd} at band y {best[0] if best else None}")
    return pts


def se_glow(P, se, coll):
    """Her signature, dominant: the two violet eyes burning through the cloth.
      * the band's own two almond glows (this scene's copy of its material) burn hotter, and its
        broad wash across the whole front is cut back, so they read as two eyes, not a visor;
      * a white-hot almond core sits on the cloth over each eye (the compositor's bloom carries it
        past her profile as light);
      * a small violet light just off the cloth below each eye lights her cheekbones, brow, the
        band and the strands of hair across it (EEVEE doesn't light from emission)."""
    m = bpy.data.materials.get("PILOT_seer_blindfold_mat")
    if m and m.node_tree:
        nt = m.node_tree
        em = next((n for n in nt.nodes if n.type == "EMISSION"), None)
        if em is not None and em.inputs["Strength"].is_linked:
            link = em.inputs["Strength"].links[0]
            mul = nt.nodes.new("ShaderNodeMath")
            mul.operation = "MULTIPLY"
            mul.inputs[1].default_value = SE_GLOW["cloth"]
            nt.links.new(link.from_socket, mul.inputs[0])
            nt.links.new(mul.outputs[0], em.inputs["Strength"])
        # the broad wash: 0.5 * halo ** 0.35 in the pilot's graph
        pw = next((n for n in nt.nodes if n.type == "MATH" and n.operation == "POWER"
                   and abs(n.inputs[1].default_value - 0.35) < 1e-4), None)
        wash = pw.outputs[0].links[0].to_node if pw is not None and pw.outputs[0].links else None
        if wash is not None and wash.type == "MATH" and wash.operation == "MULTIPLY":
            wash.inputs[1].default_value *= SE_GLOW["broad"]
        else:
            print("FACEOFF the blindfold's broad glow term was not found; left as built")
    pts = se_glow_points(se)
    face = facing(-90.0 + SE_TURN)
    across = Vector((-face.y, face.x, 0.0))                   # along the band, across her eyes
    up = Vector((0.0, 0.0, 1.0))
    basis = Matrix((across, up, face)).transposed()           # columns: across, up, out of the cloth
    almond = basis @ Matrix.Diagonal((1.9, 0.8, 0.6)) @ basis.transposed()
    pcoll = se.users_collection[0]
    beads, lights = [], []
    for sd, p in pts.items():
        beads.append(glow_bead(f"FO_se_core_{sd}", (0.86, 0.72, 1.0), SE_GLOW["core"], 0.0036, 2.0, se, "head", p + face * 0.0015, pcoll, shape=almond))
        d = bpy.data.lights.new(f"FO_se_eyelight_{sd}", "POINT")
        d.color = (0.62, 0.36, 1.0)
        d.energy = SE_GLOW["light"]
        d.shadow_soft_size = 0.004
        d.use_shadow = True
        lo = bpy.data.objects.new(f"FO_se_eyelight_{sd}", d)
        coll.objects.link(lo)
        lo.parent = se
        lo.parent_type = "BONE"
        lo.parent_bone = "head"
        bpy.context.view_layer.update()
        lo.matrix_world = Matrix.Translation(p + face * 0.016 + up * -0.006)
        lights.append(lo)
    return beads, lights


def light_link(lights, objs, state: str, name: str) -> None:
    """Light linking: `state` "EXCLUDE" keeps these lights off `objs`; "INCLUDE" lets them light
    only `objs`."""
    rc = bpy.data.collections.new(name)
    for o in objs:
        rc.objects.link(o)
    for lo in lights:
        try:
            lo.light_linking.receiver_collection = rc
            for co in rc.collection_objects:
                co.light_linking.link_state = state
        except (AttributeError, KeyError, TypeError) as exc:
            print("FACEOFF light linking unavailable:", exc)


def se_face(P, se, f: float, a: dict) -> None:
    """Her eyes are under the band, so the mouth, cheek, jaw and the brow above the band carry
    it: a cold calm; the lips tightening and the brow knitting through the grind; then the calm
    cracks into a sneer (the near corner lifting, the cheek creasing), half-held as they part."""
    t, cr, fl = a["tight"], a["crack"], a["flare"]
    P.set_expr(se, "calm", 0.45 * (1 - t) * (1 - cr), frame=f)
    P.set_expr(se, "focus", min(1.1, 0.50 + 0.30 * t + 0.25 * cr + 0.20 * fl), frame=f)
    P.set_expr(se, "flinch", 0.45 * t * (1 - 0.6 * cr), frame=f)    # thin, pressed lips
    P.set_expr(se, "brow_down", 0.10 + 0.10 * t + 0.10 * cr, frame=f)   # (past ~0.3, with the sneer, the brow dents the band)
    # smile_cruel is her near (left) corner, contempt the far one
    P.set_expr(se, "smile_cruel", SE_SNEER * cr, frame=f)
    P.set_expr(se, "contempt", 0.70 * cr, frame=f)


# --- compositing ------------------------------------------------------------------------------------

def build_compositor() -> None:
    """Bloom the hot eyes, keeping the bloom as glow (alpha = its brightness) so it lands on the
    fight as light past the silhouette; fade the neck and shoulders out below the jaw."""
    h = C.load_hollow()
    sc = bpy.context.scene
    tree = bpy.data.node_groups.new("FO_comp", "CompositorNodeTree")
    sc.compositing_node_group = tree
    tree.interface.new_socket("Image", in_out="OUTPUT", socket_type="NodeSocketColor")
    nb = h.NB(tree)
    rl = nb.node("CompositorNodeRLayers")
    out = nb.node("NodeGroupOutput")
    glare = nb.node("CompositorNodeGlare")
    glare.inputs["Type"].default_value = "Bloom"
    glare.inputs["Quality"].default_value = "High"
    glare.inputs["Threshold"].default_value = BLOOM["threshold"]
    glare.inputs["Strength"].default_value = BLOOM["strength"]
    glare.inputs["Size"].default_value = BLOOM["size"]
    nb.link(rl.outputs["Image"], glare.inputs["Image"])
    img = nb.node("CompositorNodeSeparateColor")
    nb.link(rl.outputs["Image"], img.inputs[0])
    gl = nb.node("CompositorNodeSeparateColor")
    nb.link(glare.outputs["Glare"], gl.inputs[0])
    glow_a = nb.math("MINIMUM", nb.math("MAXIMUM", nb.math("MAXIMUM", gl.outputs[0], gl.outputs[1]), gl.outputs[2]), 1.0)
    alpha = nb.math("MAXIMUM", img.outputs[3], glow_a)
    coords = nb.node("CompositorNodeImageCoordinates")
    nb.link(rl.outputs["Image"], coords.inputs[0])
    _, y, _ = nb.sep(coords.outputs["Normalized"])
    fade = nb.smoothstep(NECK_FADE[0], NECK_FADE[1], y)
    comb = nb.node("CompositorNodeCombineColor")
    for k in range(3):
        nb.link(nb.math("MULTIPLY", nb.math("ADD", img.outputs[k], gl.outputs[k]), fade), comb.inputs[k])
    nb.link(nb.math("MULTIPLY", alpha, fade), comb.inputs[3])
    nb.link(comb.outputs[0], out.inputs[0])
    sc.render.use_compositing = True


# --- the scene ------------------------------------------------------------------------------------

def build(o):
    C.clear_scene()
    P = C.load_pilots()
    sc = bpy.context.scene
    C.setup_render(FO_LAST, o["res"], o["samples"], mblur=False, volumes=False, exposure=EXPOSURE)
    sc.view_settings.look = LOOK
    sc.render.film_transparent = True
    sc.render.image_settings.color_mode = "RGBA"
    sc.frame_start, sc.frame_end = FO_FIRST, FO_LAST
    world = bpy.data.worlds.new("faceoff_black")
    world.use_nodes = True
    world.node_tree.nodes["Background"].inputs["Strength"].default_value = 0.0
    sc.world = world
    build_compositor()

    vg = P.load_pilot("vanguard")
    se = P.load_pilot("seer", path=o["seer"])
    vg_corneas(vg)
    # Profiles: the rest face looks down -Y. His turns to +X (screen right), hers to -X, each
    # turned a little toward the lens so his eyes and the front of her blindfold read.
    place(P, vg, 90.0 - VG_TURN, Vector((-EYE_X, 0.0, EYE_Z)))
    place(P, se, -90.0 + SE_TURN, Vector((EYE_X, 0.0, EYE_Z)))
    print("FACEOFF exprs vg", P.list_exprs(vg), "se", P.list_exprs(se))

    lights = {}
    for key, col, side in (("vg", AMBER, -1), ("se", VIOLET, 1)):
        coll = C.new_collection(f"FO_lights_{key}")
        eye = Vector((side * EYE_X, 0.0, EYE_Z))
        E = LIGHT_E[key]
        ls = {
            # the flash, in the gap between them at brow height: a hard key on the face front
            "key": area_light(f"FO_{key}_key", col, E["key"], Vector((side * 0.012, -0.045, EYE_Z - 0.015)), eye + Vector((side * -0.02, 0, -0.005)), 0.08, coll),
            # behind, high and outside: the back of the head, the hair and the nape
            "rim": area_light(f"FO_{key}_rim", col, E["rim"], Vector((side * 0.36, 0.42, EYE_Z + 0.30)), eye + Vector((side * 0.07, 0.03, 0.06)), 0.22, coll),
            # behind the gap: a clean line down the brow, nose, lips and chin
            "kick": area_light(f"FO_{key}_kick", col, E["kick"], Vector((side * 0.02, 0.36, EYE_Z + 0.06)), eye + Vector((side * -0.04, 0, -0.03)), 0.12, coll),
            "fill": area_light(f"FO_{key}_fill", tuple(0.35 + 0.65 * c for c in col), E["fill"], Vector((side * 0.12, -0.9, EYE_Z - 0.05)), eye, 0.6, coll, shadow=False),
        }
        lights[key] = (coll, ls)
    beads, eye_lights = se_glow(P, se, lights["se"][0])
    # her violet key and fill stay off the cloth, so its own glow leads (the rim and kicker stay,
    # for the band's silhouette)
    # (and her eye lights light her face and hair, not the band, so the band stays dark around
    # the two almond glows and they read as eyes, not a lit visor)
    cloth = [o for o in se.children_recursive if o.name.startswith("PILOT_seer_blindfold") and o.type == "MESH"]
    light_link([lights["se"][1]["key"], lights["se"][1]["fill"]] + eye_lights, cloth, "EXCLUDE", "FO_se_no_cloth")
    lights["vg"][1].update(vg_lights(P, vg, lights["vg"][0], Vector((-EYE_X, 0.0, EYE_Z)), lights["vg"][1]["key"],
                                     Vector((0.0, -1.44, EYE_Z - 0.04))))

    cam_data = bpy.data.cameras.new("FO_cam")
    cam_data.lens = 85.0
    cam_data.sensor_width = 36.0
    cam_data.clip_start = 0.05
    cam = bpy.data.objects.new("FO_cam", cam_data)
    sc.collection.objects.link(cam)
    sc.camera = cam

    P.reset_pose(vg)
    P.reset_pose(se)
    P.set_blindfold(se, on=True)
    open_sliders(P, vg)
    open_sliders(P, se)
    mouth_masks(P, vg, near_side="R")
    mouth_masks(P, se)
    catch = [bpy.data.objects[f"FO_vg_catch_{sd}"] for sd in ("L", "R")]
    vg_breath, se_breath = Breath(0.4), Breath(2.1)
    for f in range(FO_FIRST - 2, FO_LAST + 3):
        u = (f - FO_FIRST) / (FO_LAST - FO_FIRST)
        lean = smooth((f - F_CLASH) / 24.0)          # they press in toward each other through the lock
        a = arcs(f)
        rel = a["release"]
        shudder = 1.0 + 0.8 * a["snarl"]             # the strain shakes them hardest at the peak
        # Vigil: chin level (a touch up, so his eyes clear the fringe), glaring from under his brows.
        # Each flash: a flinch (the head snaps back and away, a sharp intake). The grind: the neck
        # drives the head forward into her, the chin tucking as he bears down; the shudder in his
        # neck; breathing faster as he strains; a breath out as the lock gives.
        fl, push = a["flash"], a["push"]
        breath = vg_breath(f, 34.0 - 12.0 * a["grind"])
        exhale = hit(f, F_REL + 3.0, 3.0, 7.0)
        P.set_bone_rot(vg, "chest", -0.9 * breath - 1.6 * fl + 0.7 * exhale, 0, 0, frame=f)
        P.set_bone_rot(vg, "neck", 1 + 0.5 * lean + 7.0 * push + tremble(f, 0.8 * shudder, 1), 0, 0, frame=f)
        P.set_bone_rot(vg, "head",
                       -2.0 + 0.3 * lean - 6.0 * push + 2.0 * a["snarl"] - 7.0 * fl - 2.0 * rel + tremble(f, 1.2 * shudder, 2),
                       -4.0 * fl + tremble(f, 0.8 * shudder, 3),
                       3.0 * fl + tremble(f, 0.6 * shudder, 4), frame=f)
        lids = vg_face(P, vg, f, a)
        for b in catch:                              # the catchlights go under his lids as he squints
            C.key_value(b.active_material, "strength", f, VG_CATCH * (1.0 - smooth((lids - 0.25) / 0.25)))
        # The Seer's pilot: level and still at first; each flare of the glow lifts and tilts her
        # head; a slow breath, then a deep one before the crack, where her head tips toward him;
        # her chin rises as they come apart.
        fl, cr = a["flare"], a["crack"]
        breath = se_breath(f, 46.0 - 10.0 * a["tight"])
        P.set_bone_rot(se, "chest", -0.7 * breath - 1.8 * a["breath"] + 0.8 * cr, 0, 0, frame=f)
        P.set_bone_rot(se, "neck", -2 + 3.0 * cr - 1.5 * rel + tremble(f, 0.5 * shudder, 5), 0, 0, frame=f)
        P.set_bone_rot(se, "head",
                       -4 - 2 * lean - 6.0 * fl - 1.5 * a["breath"] - 3.0 * rel + tremble(f, 0.9 * shudder, 6),
                       -2.5 * cr + tremble(f, 0.6 * shudder, 7),
                       3 + 4.5 * fl + 3.5 * cr + tremble(f, 0.5 * shudder, 8), frame=f)
        se_face(P, se, f, a)
        # The glow: up with the clash, steady (with a shimmer) through the lock, flaring over its
        # steady level with each flare (v4 held the cloth at 1.0)
        base = (0.55 + 0.45 * smooth((f - F_CLASH + 2) / 8.0)) * (1.0 + 0.10 * math.sin(f * 1.7) * math.sin(f * 0.61))
        glow = base + 0.30 * fl
        P.set_blindfold(se, glow=min(1.0, base) + 0.25 * fl, frame=f)
        for b in beads:
            C.key_value(b.active_material, "strength", f, SE_GLOW["core"] * glow)
        for lo in eye_lights:
            lo.data.energy = SE_GLOW["light"] * glow
            lo.data.keyframe_insert("energy", frame=f)
        # The two heads ease in toward the flash by a centimetre and a half each, and come back
        # apart as the lock gives.
        for rig, side in ((vg, -1), (se, 1)):
            base = rig.get("fo_base")
            if base is None:
                rig["fo_base"] = list(rig.location)
                base = rig["fo_base"]
            rig.location = Vector(base) + Vector((-side * (0.015 * lean - 0.012 * rel), 0, 0))
            rig.keyframe_insert("location", frame=f)
        # The flash flares with the clash and flickers with the grind; the rims hold steadier.
        flick = 1.0 + 0.6 * pulse(f, F_CLASH, 4.0) + 0.15 * math.sin(f * 2.9) * smooth((f - F_GRIND) / 3)
        for key in ("vg", "se"):
            _, ls = lights[key]
            for name, lo in ls.items():
                k = flick if name == "key" else 1.0 + 0.4 * (flick - 1.0)
                lo.data.energy = LIGHT_E[key][name] * k
                lo.data.keyframe_insert("energy", frame=f)
        # Camera: a slow push in on the gap between them.
        d = C.lerp(1.50, 1.38, smooth(u))
        cam.location = Vector((0.0, -d, EYE_Z - 0.04))
        cam.rotation_mode = "QUATERNION"
        cam.rotation_quaternion = (Vector((0.0, 0.0, EYE_Z - 0.015)) - cam.location).to_track_quat("-Z", "Y")
        cam.keyframe_insert("location", frame=f)
        cam.keyframe_insert("rotation_quaternion", frame=f)
    return P, vg, se, {k: v[0] for k, v in lights.items()}


def render_passes(o, frames, sub="frames"):
    P, vg, se, light_colls = build(o)
    out = Path(o["out"])
    vg_objs = set(vg.users_collection[0].all_objects) | {vg}
    se_objs = set(se.users_collection[0].all_objects) | {se}
    orig = {ob: ob.hide_render for ob in vg_objs | se_objs}    # as the pilot files (and the blindfold) left them
    for f in frames:
        for key, show, hide in (("vg", vg_objs, se_objs), ("se", se_objs, vg_objs)):
            for ob in hide:
                ob.hide_render = True
            for ob in show:
                ob.hide_render = orig[ob]
            for k2, coll in light_colls.items():
                coll.hide_render = (k2 != key)
            t = C.render_frame(out / f"{sub}_{key}" / f"{f:04d}.png", f)
            print(f"FACEOFF {sub} {key} f{f} {t:.1f}s", flush=True)


def main():
    o = args()
    if o["stills"]:
        render_passes(o, o["stills"], "stills")
    if o["frames"]:
        lo, hi = o["frames"]
        t0 = time.time()
        render_passes(o, range(lo, hi + 1))
        print(f"FACEOFF frames {lo}-{hi} {time.time() - t0:.0f}s", flush=True)


if __name__ == "__main__":
    main()
