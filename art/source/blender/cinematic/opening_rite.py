"""Opening cinematic, beat 4: the Rite (layout).

Vanguard against the Void Seer above the Well, 19 cuts on the temp score's beat grid
(opening_rite_timing.py), getting faster toward the crescendo:
  R03 the talon ignites, the fin-vanes snap open, it sinks into a low coil;
  R04/R05 its Talon Lunge straight into his lance: shockwave, then the grind;
  R06 the lock, side-on and wide, under the pilots' face-off (opening_rite_faceoff.py,
  superimposed R04-R07 in the edit); R07 the break;
  R08 the Void Step: it smears out and reappears behind him, vanes flaring;
  R09 his wing comes up as a wall and its Tail Lash cracks against it;
  R10/R11 his boost and the strike on its pauldron; R12 it recoils, eye flaring;
  R13 his wing guard parries the Execution's downward swing; R14 the climb;
  R15/R16 lance and talon raised; R17 the dunk, the white-out on the score's hard stop;
  R18/R19 one unreadable silhouette falls across the flash and into the throat.

THE VOID SEER is void_seer_model_v1.py (James approved the swap on 2026-12-09), executed
without its main() like Vanguard: its rig, parts, fx anchors and pose library (the Talon
Lunge, Execution, Void Step and Tail Lash poses, rebuilt with its own vanes/tail
solvers), with cinematic materials here. Both characters share gw_rig_common's single
state, so each one's state is saved after it is built and swapped in before it is
posed or baked (opening_rite_common.save_state / use_state). Its pilot is the dark-haired
young woman with the violet-glowing blindfold. Since James's note of 2026-12-10 both pilots
appear once, together, in the face-off over the clash, so R06 is mech action again and R12
stays the Seer itself recoiling (PILOT_INSERT turns the old R06 cockpit insert back on).

The fight is authored once in continuous "action time"; each shot maps its edit frames
onto a stretch of it (with slow motion and overlaps) and carries its own camera.

  BL=~/opt/blender-5.2.0-linux-x64/blender
  S=art/source/blender/cinematic/opening_rite.py
  $BL -b --factory-startup --python $S -- --frames 1-494          # EEVEE layout frames, 720p
  $BL -b --factory-startup --python $S -- --stills 60,180,300     # stills
  desk_render.sh rite_clash /home/james/gwrev-render/rite/desk art/source/blender/cinematic/opening_rite.py --cycles-stills
"""

from __future__ import annotations

import math
import random
import sys
from pathlib import Path
from typing import Dict, List, Tuple

sys.path.insert(0, str(Path(__file__).resolve().parent))
import opening_rite_common as C  # noqa: E402
import opening_rite_timing as T  # noqa: E402
import bpy  # noqa: E402
import bmesh  # noqa: E402
from mathutils import Euler, Matrix, Quaternion, Vector  # noqa: E402

ACTION_END = 300
P_CLASH = Vector((0.0, 0.0, 15.0))
T_CLASH = 84
T_BREAK = 110
T_STEP = 121                 # the Void Step: the smear leaves ...
T_ARRIVE = 126               # ... and it reappears behind him, vanes flaring
T_LASH = 138                 # the Tail Lash's barb meets his wing wall (the spin's 220-degree key)
T_STRIKE = 176
T_PARRY = 198
T_DUNK = 229                 # the white flash
T_SPLASH = 286               # the faller reaches the throat

GOLD = C.srgb("#ffc04a")[:3]
AMBER = C.srgb("#ff9a1a")[:3]
WHITE_GOLD = (1.0, 0.86, 0.6)
VIOLET = C.srgb("#a24bff")[:3]
VIOLET_HOT = (0.72, 0.42, 1.0)


# --------------------------------------------------------------------------------------
# The Void Seer: void_seer_model_v1 (its own rig, parts and pose library)
# --------------------------------------------------------------------------------------


def seer_cg_material(role: str, spec: Dict[str, object]):
    """Cinematic Void Seer: dark bottle-green plate with worn edges, chitin, near-black
    suit, pale steel claws; violet seams, eye, talon and translucent vanes, the only
    accent. Emission strengths live on Value nodes named 'strength' so they can be keyed."""
    h = C.load_hollow()
    mat, nb, out = h.new_material(f"VS_cg_{role}")
    if "emission" in spec:
        if role == "trim":   # engraved crests: pale metal, faintly lit
            b = h.principled(nb, Base_Color=C.srgb(spec["base"]), Metallic=0.9, Roughness=0.35,
                             Emission_Color=C.srgb(spec["emission"]), Emission_Strength=0.15)
            nb.link(b.outputs[0], out.inputs["Surface"])
            return mat
        boost = {"glow": 2.2, "eye": 4.0, "energy": 3.2, "energy_halo": 1.6}.get(role, 1.0)
        em = nb.node("ShaderNodeEmission")
        em.inputs["Color"].default_value = C.srgb(spec["emission"])
        nb.link(nb.value(float(spec["strength"]) * boost, "strength"), em.inputs["Strength"])
        surface = em.outputs[0]
        if "alpha" in spec:
            tr = nb.node("ShaderNodeBsdfTransparent")
            mx = nb.node("ShaderNodeMixShader")
            nb.link(nb.value(float(spec["alpha"]), "alpha"), mx.inputs[0])
            nb.link(tr.outputs[0], mx.inputs[1])
            nb.link(surface, mx.inputs[2])
            surface = mx.outputs[0]
            mat.surface_render_method = "BLENDED"
            mat.use_backface_culling = False
        nb.link(surface, out.inputs["Surface"])
        return mat
    tc = nb.node("ShaderNodeTexCoord")
    co = tc.outputs["Object"]
    ao = nb.node("ShaderNodeAmbientOcclusion")
    ao.inputs["Distance"].default_value = 0.04
    cavity = nb.math("SUBTRACT", 1.0, ao.outputs["AO"])
    grime = nb.noise(co, 10.0, detail=5.0, rough=0.6)
    base = C.srgb(spec["base"])
    dark = (base[0] * 0.35, base[1] * 0.35, base[2] * 0.35, 1.0)
    col = nb.mix(nb.maprange(grime, 0.3, 0.7, 0.0, 0.45), base, dark)
    col = nb.mix(nb.math("MINIMUM", nb.math("MULTIPLY", cavity, 1.5), 1.0), col, (0.006, 0.008, 0.007, 1.0))
    metal = float(spec.get("metallic", 0.0))
    rough = float(spec.get("roughness", 0.5))
    if role in ("armor", "armor_dark"):
        edge = nb.smoothstep(0.68, 0.72, nb.math("ADD", nb.noise(co, 34.0, detail=3.0), nb.math("MULTIPLY", cavity, -0.6)))
        col = nb.mix(nb.math("MULTIPLY", edge, 0.5), col, C.srgb("#6f8a7a"))
        b = h.principled(nb, Base_Color=col, Metallic=metal, Roughness=nb.maprange(grime, 0.3, 0.75, rough - 0.08, rough + 0.12),
                         Coat_Weight=0.45, Coat_Roughness=0.12)
        scales = nb.voronoi(nb.vmath("MULTIPLY", co, (40.0, 40.0, 40.0)), 1.0, "DISTANCE_TO_EDGE")
        nb.link(h.bump(nb, nb.math("ADD", nb.maprange(scales, 0.0, 0.06, 0.0, 1.0), nb.math("MULTIPLY", edge, -0.4)),
                       0.12 if role == "armor" else 0.25, 0.002), b.inputs["Normal"])
    else:
        b = h.principled(nb, Base_Color=col, Metallic=metal, Roughness=rough)
        nb.link(h.bump(nb, nb.noise(nb.vmath("MULTIPLY", co, (90.0, 90.0, 9.0)), 1.0, detail=2.0), 0.08, 0.001), b.inputs["Normal"])
    nb.link(b.outputs[0], out.inputs["Surface"])
    return mat


class SeerModel:
    """The Void Seer from void_seer_model_v1.py, executed without its main(): the game's
    rig, parts and pose library, with cinematic materials and two extra contact anchors.
    Build it AFTER Vanguard: loading the module overwrites the shared rig state, so
    Vanguard's state must already be saved (C.save_state("VG"))."""

    def __init__(self):
        M = C.load_void_seer()
        self.M = M
        self.rig = M.build_model(style="plain")
        self.root = self.rig
        M.build_clips()
        S = C.G.S
        self.coll = S.collection
        self.parts = list(S.parts)
        self.anchors = {o.name.split(".")[0]: o for o in S.fx_objects}
        self.anchors["talon_contact"] = self._anchor("talon_contact", "talon.R", M.bone_point("talon.R", 0.88))
        shoulder = Vector(M.mirrored(M.JOINTS_LEFT["shoulder"], 1)) + Vector((0.03, -0.07, 0.04))
        self.anchors["shoulder.L"] = self._anchor("shoulder_L", "upper_arm.L", shoulder)
        self.anchors["chest"] = self.anchors["fx_chest"]
        self.anchors["eye"] = self.anchors["fx_eye"]
        self.mats = {role: seer_cg_material(role, spec) for role, spec in M.PALETTE.items()}
        for o in self.parts:
            role = o.data.materials[0].name.split(".")[0].removeprefix("VS_")
            if role in self.mats:
                o.data.materials[0] = self.mats[role]
        C.G.apply_pose({})
        C.save_state("VS")

    def _anchor(self, name, bone, world):
        e = bpy.data.objects.new(f"VS_cine_{name}", None)
        self.coll.objects.link(e)
        e.parent = self.rig
        e.parent_type = "BONE"
        e.parent_bone = bone
        bpy.context.view_layer.update()
        e.matrix_world = Matrix.Translation(world)
        return e

    def apply(self, pose) -> None:
        C.use_state("VS")
        C.G.apply_pose(pose)

    def bake(self, frame: float) -> None:
        for pb in self.rig.pose.bones:
            pb.keyframe_insert("rotation_euler", frame=frame)
        self.rig.pose.bones["root"].keyframe_insert("location", frame=frame)

    def world(self, anchor: str) -> Vector:
        bpy.context.view_layer.update()
        return self.anchors[anchor].matrix_world.translation.copy()


def seer_keys(M):
    """The Seer's side of the fight, from its own pose library (KEY_POSES and the clip
    poses rebuilt with its compose/vanes/tail solvers), timed in action frames. Clip
    sequences keep their authored spacing and eases, shifted onto the fight's beats."""
    G = C.G
    K = M.KEY_POSES
    cmp, mix = M.compose, M.mix_aims
    idle, idle_b = K["idle"], K["idle_b"]
    snap_open = cmp(G.add_pose(M.HUNCH_BODY, {"chest": (-6.0, 0.0, 0.0), "head": (-10.0, 0.0, 0.0)}), M.FIN_FLARE, M.TAIL_HIGH)
    coil_open = cmp(M.COIL_BODY, mix(M.FIN_FLARE, M.FIN_HALF, 0.5), M.TAIL_COIL)
    coil, coil_tense = K["lunge_coil"], K["coil_tense"]
    thrust, thrust_far = K["lunge_thrust"], K["thrust_far"]
    push_a, push_b = M.shudder(thrust_far, 1.6, 11), M.shudder(thrust, 1.6, 13)
    recoil = cmp(G.add_pose(M.THRUST_BODY, {"hips": (-8.0, 0.0, 0.0), "upper_arm.R": (-14.0, 0.0, 0.0), "forearm.R": (12.0, 0.0, 0.0),
                                           "thigh.L": (30.0, 0.0, 0.0), "shin.L": (-30.0, 0.0, 0.0), "_loc": (0.0, 0.06, 0.0)}), M.FIN_TRAIL, M.TAIL_STREAM)
    crouch, smear, arrive, arrive_slide = K["void_crouch"], K["void_smear"], K["void_arrive"], K["void_arrive_slide"]
    crouch_tense = M.shudder(cmp(G.add_pose(M.CROUCH_BODY, {"hips": (3.0, 0.0, 0.0), "_loc": (0.0, 0.0, -0.015)}), M.FIN_TIGHT, M.TAIL_COIL), 1.6, 9)
    smear_far = cmp(G.add_pose(M.SMEAR_BODY, {"hips": (4.0, 0.0, 0.0), "_loc": (0.0, -0.08, 0.0)}), M.FIN_TIGHT, M.TAIL_STREAM_B)
    wind = K["lash_wind"]
    lash = cmp(M.LASH_BODY, M.FIN_FLARE, M.TAIL_LASH_LAG, tail_frame="hips")
    lash_crack = cmp(M.LASH_BODY, M.FIN_FLARE, M.TAIL_LASH_CRACK, tail_frame="hips")
    stagger = cmp(M.STAGGER_BODY, M.FIN_HALF, M.TAIL_IDLE)
    back = K["move_back"]
    gut_hit = K["gut_hit"]
    gut_peak = cmp(M.GUT_HIT_PEAK, M.FIN_FLUNG, M.TAIL_FLAIL_B)
    flail = cmp(M.GUT_FLAIL_A, mix(M.FIN_FLUNG, M.FIN_FLARE, 0.5), M.TAIL_FLAIL_A)
    dip = cmp(G.add_pose(M.HUNCH_BODY, {"hips": (8.0, 0.0, 0.0), "thigh.L": (14.0, 0.0, 0.0), "shin.L": (-16.0, 0.0, 0.0), "thigh.R": (20.0, 0.0, 0.0),
                                       "shin.R": (-24.0, 0.0, 0.0), "upper_arm.R": (-14.0, 0.0, 0.0), "_loc": (0.0, 0.0, -0.06)}), M.FIN_TIGHT, M.TAIL_COIL)
    rise = cmp(M.EXEC_RISE_BODY, M.FIN_FLARE, M.TAIL_HANG)
    apex = K["exec_apex"]
    apex_tense = M.shudder(cmp(G.add_pose(M.EXEC_APEX_BODY, {"chest": (-3.0, 0.0, 0.0), "upper_arm.R": (3.0, 0.0, 0.0), "_loc": (0.0, 0.0, 0.015)}),
                               M.FIN_FLARE, M.TAIL_HANG), 1.2, 5)
    strike, press = K["exec_strike"], K["exec_press"]
    release = cmp(G.add_pose(M.HUNCH_BODY, {"hips": (-10.0, 0.0, 0.0), "upper_arm.R": (40.0, 0.0, 0.0), "forearm.R": (-30.0, 0.0, 0.0),
                                           "_loc": (0.0, 0.04, 0.06)}), M.FIN_FLARE, M.TAIL_IDLE)
    return [
        (1, idle, "spline"), (24, idle_b, "spline"), (40, idle, "spline"), (46, idle, "spline"),
        # R03: the talon ignites (material), the vanes snap open, then it sinks into a low coil
        (50, snap_open, "out"), (58, snap_open, "spline"), (66, coil_open, "spline"), (73, coil_open, "spline"),
        # R04/R05: the Talon Lunge (the game clip's frames 6-13, impact on the clash at 84), then the push
        (80, coil, "out"), (82, coil_tense, "spline"), (83.6, thrust, "in"), (85, thrust_far, "out"), (87, thrust, "spline"),
        (92, push_a, "spline"), (97, push_b, "spline"), (102, push_a, "spline"), (107, push_b, "spline"), (110, thrust, "spline"),
        (113, recoil, "out"),
        # R08: the Void Step: crouch (eye flares), smear (the vanish), reappear behind him, vanes flaring
        (117, crouch, "out"), (119, crouch_tense, "spline"), (121, crouch, "spline"), (122.5, smear, "out"), (125, smear_far, "spline"),
        (126, arrive, "out"), (130, arrive_slide, "spline"),
        # R09: the Tail Lash against his wing wall (the game clip's spin, barb meeting the wall at 141)
        (132, M.spun(wind, 1, 0.0), "out"), (135, M.spun(lash, 1, 90.0), "in"), (138, M.spun(lash, 1, 220.0), "linear"),
        (141, M.spun(lash, 1, 330.0), "linear"), (143, M.spun(lash_crack, 1, 360.0), "out"), (147, M.spun(stagger, 1, 360.0), "spline"),
        # it slips back out of reach; then the strike lands
        (153, back, "spline"), (163, idle, "spline"), (172, idle_b, "spline"), (176, idle_b, "spline"),
        (177, gut_hit, "out"), (179.5, gut_peak, "spline"), (182, flail, "spline"),
        # R13: the Execution (the game clip's frames 4-37), its downward swing parried at 198
        (184, dip, "out"), (188, rise, "spline"), (192.6, apex, "out"), (195.1, apex_tense, "spline"), (198, strike, "in"),
        (200.6, press, "out"), (205, release, "out"), (209, idle_b, "spline"),
        # R16/R17: the Execution's raise again (talon point up, eye flaring), then the drop at the dunk
        (213, rise, "spline"), (217, apex, "out"), (221, apex_tense, "spline"), (225.5, strike, "in"), (228, press, "out"), (300, press, "spline"),
    ]


# --------------------------------------------------------------------------------------
# Effects
# --------------------------------------------------------------------------------------


class FX:
    def __init__(self):
        self.coll = C.new_collection("FX")
        self.items: List = []   # callables (frame, t) -> None, that key their objects

    def mesh(self, name, bm, mat, shadow=False):
        me = bpy.data.meshes.new(name)
        bm.to_mesh(me)
        bm.free()
        for p in me.polygons:
            p.use_smooth = True
        me.materials.append(mat)
        obj = bpy.data.objects.new(name, me)
        self.coll.objects.link(obj)
        obj.visible_shadow = shadow
        return obj

    def sphere(self, name, mat, r=1.0):
        bm = bmesh.new()
        bmesh.ops.create_uvsphere(bm, u_segments=24, v_segments=14, radius=r)
        return self.mesh(name, bm, mat)

    def ring(self, name, mat, r=1.0, w=0.12):
        bm = bmesh.new()
        segs = 64
        inner = [bm.verts.new((math.cos(2 * math.pi * i / segs) * (r - w), math.sin(2 * math.pi * i / segs) * (r - w), 0)) for i in range(segs)]
        mid = [bm.verts.new((math.cos(2 * math.pi * i / segs) * r, math.sin(2 * math.pi * i / segs) * r, 0)) for i in range(segs)]
        outer = [bm.verts.new((math.cos(2 * math.pi * i / segs) * (r + w * 2.5), math.sin(2 * math.pi * i / segs) * (r + w * 2.5), 0)) for i in range(segs)]
        for i in range(segs):
            j = (i + 1) % segs
            bm.faces.new((inner[i], inner[j], mid[j], mid[i]))
            bm.faces.new((mid[i], mid[j], outer[j], outer[i]))
        obj = self.mesh(name, bm, mat)
        # alpha by radius: hot core line, soft outer falloff (vertex colour drives the shader)
        return obj

    def streak(self, name, mat, length=1.0, r=0.02):
        bm = bmesh.new()
        bmesh.ops.create_cone(bm, cap_ends=True, segments=6, radius1=r, radius2=r * 0.2, depth=length)
        bmesh.ops.translate(bm, vec=(0, 0, -length / 2), verts=bm.verts)
        return self.mesh(name, bm, mat)


def key_obj(obj, frame, loc, quat=None, scale=(1, 1, 1)):
    obj.rotation_mode = "QUATERNION"
    obj.location = loc
    obj.keyframe_insert("location", frame=frame)
    if quat is not None:
        obj.rotation_quaternion = quat
        obj.keyframe_insert("rotation_quaternion", frame=frame)
    obj.scale = scale
    obj.keyframe_insert("scale", frame=frame)


HIDE = (0.0001, 0.0001, 0.0001)


def ring_material(name, colour):
    """Shock ring: a thin hot line at radius 1 with a soft halo trailing outward,
    transparent everywhere else (object space, so it holds as the ring scales)."""
    h = C.load_hollow()
    mat, nb, out = h.new_material(name)
    tc = nb.node("ShaderNodeTexCoord")
    x, y, _ = nb.sep(tc.outputs["Object"])
    d = nb.math("SQRT", nb.math("ADD", nb.math("MULTIPLY", x, x), nb.math("MULTIPLY", y, y)))
    off = nb.math("SUBTRACT", d, 1.0)
    line = nb.math("EXPONENT", nb.math("MULTIPLY", nb.math("MULTIPLY", off, off), -1.0 / (0.022 ** 2)))
    halo = nb.math("MULTIPLY", nb.math("EXPONENT", nb.math("MULTIPLY", nb.math("MULTIPLY", off, off), -1.0 / (0.07 ** 2))), 0.35)
    a = nb.math("MINIMUM", nb.math("ADD", line, halo), 1.0)
    sv = nb.value(18.0, "strength")
    em = nb.node("ShaderNodeEmission")
    em.inputs["Color"].default_value = tuple(colour[:3]) + (1.0,)
    nb.link(sv, em.inputs["Strength"])
    tr = nb.node("ShaderNodeBsdfTransparent")
    mx = nb.node("ShaderNodeMixShader")
    nb.link(a, mx.inputs[0])
    nb.link(tr.outputs[0], mx.inputs[1])
    nb.link(em.outputs[0], mx.inputs[2])
    nb.link(mx.outputs[0], out.inputs["Surface"])
    mat.surface_render_method = "BLENDED"
    return mat


class SparkBurst:
    """Hot streaks thrown from a point: each flies straight, slows, stretches along its
    velocity and shrinks out. Positions are pure functions of action time."""

    def __init__(self, fx: FX, name, count, mat, seed, t0, duration, origin_fn, speed=(0.15, 0.45), life=(5, 10), spread=None, axis=None, length=0.5):
        rng = random.Random(seed)
        self.objs, self.params = [], []
        for i in range(count):
            o = fx.streak(f"{name}_{i:02d}", mat, length=length, r=0.012)
            d = Vector((rng.gauss(0, 1), rng.gauss(0, 1), rng.gauss(0, 1))).normalized()
            if axis is not None:
                d = (d + Vector(axis) * spread).normalized()
            self.objs.append(o)
            self.params.append((t0 + rng.uniform(0, duration), d, rng.uniform(*speed), rng.uniform(*life), rng.uniform(0.6, 1.3)))
        self.origin_fn = origin_fn

    def key(self, frame, t):
        for o, (ts, d, sp, life, sc) in zip(self.objs, self.params):
            age = t - ts
            if age < 0 or age > life:
                key_obj(o, frame, (0, 0, -500), Quaternion(), HIDE)
                continue
            x = age / life
            o0 = self.origin_fn(ts)
            dist = sp * life * (1 - (1 - x) ** 2) / 2
            q = d.to_track_quat("-Z", "Y")
            stretch = sc * (1.0 - x) * (0.6 + 1.6 * (1 - x))
            key_obj(o, frame, o0 + d * dist, q, (1.0 - 0.5 * x, 1.0 - 0.5 * x, max(0.0001, stretch)))


# --------------------------------------------------------------------------------------
# Pilots (inserts): pilots/gw_pilots.py, real pilot_<id>.blend if present, else its proxy
# --------------------------------------------------------------------------------------

VG_PIT = Vector((600.0, 0.0, 0.0))
PILOT_INSERT = False     # the old R06 cockpit insert; the face-off replaced it (2026-12-10)


def seated(P, rig):
    for side, s in (("L", 1), ("R", -1)):
        P.set_bone_rot(rig, f"thigh.{side}", 85, 0, 4 * s)
        P.set_bone_rot(rig, f"shin.{side}", 88, 0, 0)
        P.set_bone_rot(rig, f"upper_arm.{side}", 38, 0, -8 * s)
        P.set_bone_rot(rig, f"forearm.{side}", 62, 0, 0)


def pilot_pose_vanguard(t: float) -> Dict[str, Tuple[float, float, float]]:
    """Straining against the clash: hunched, pushing the grips forward, head shaking."""
    strain = C.smooth((t - 84) / 6.0) * (1 - C.smooth((t - 112) / 8.0))
    j = lambda k, a: a * strain * math.sin(t * k)
    return {
        "spine": (8 + 10 * strain + j(2.9, 1.0), 0, 0),
        "chest": (6 + 10 * strain + j(3.7, 1.5), j(2.3, 2.0), 0),
        "neck": (-8 * strain, 0, 0),
        "head": (4 - 6 * strain + j(4.1, 3.0), j(3.3, 4.0), j(2.7, 2.0)),
        "jaw": (2 + 4 * strain, 0, 0),
        "shoulder.L": (6 * strain, 0, 0), "shoulder.R": (6 * strain, 0, 0),
        "upper_arm.L": (38 + 18 * strain + j(5.0, 2.0), 0, -8), "upper_arm.R": (38 + 18 * strain + j(4.4, 2.0), 0, 8),
        "forearm.L": (62 - 20 * strain, 0, 0), "forearm.R": (62 - 20 * strain, 0, 0),
    }


def build_pilots(fx: FX) -> Dict[str, object]:
    P = C.load_pilots()
    out = {}
    # Vanguard's cockpit: a dark shell, two grips, amber readouts below eye level.
    rig = P.load_pilot("vanguard")
    rig.location = VG_PIT
    P.reset_pose(rig)
    seated(P, rig)
    for side in ("L", "R"):
        try:
            P.hand_pose(rig, side, curl=0.85)
        except Exception as exc:   # the helper is still being built by the pilots agent
            print("hand_pose", exc)
    out["vg_rig"] = rig
    coll = C.new_collection("Cockpit_Vanguard")
    h = C.load_hollow()
    shell, nb, o = h.new_material("cockpit_vg_shell")
    b = h.principled(nb, Base_Color=C.srgb("#11151f"), Metallic=0.7, Roughness=0.4)
    nb.link(b.outputs[0], o.inputs["Surface"])
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=32, v_segments=16, radius=1.0)
    bmesh.ops.transform(bm, matrix=Matrix.Diagonal((1.0, 1.2, 1.0, 1.0)), verts=bm.verts)
    bmesh.ops.reverse_faces(bm, faces=bm.faces)
    pod = fx.mesh("cockpit_vg_pod", bm, shell, shadow=True)
    link(pod, coll)
    pod.location = VG_PIT + Vector((0, -0.1, 1.3))
    hud = C.emissive("cockpit_vg_hud", AMBER, 2.5)
    for i, (x, z, w) in enumerate(((-0.32, 0.95, 0.22), (0.32, 0.95, 0.22), (0.0, 0.85, 0.3))):
        bm = bmesh.new()
        bmesh.ops.create_grid(bm, x_segments=1, y_segments=1, size=w / 2)
        pl = fx.mesh(f"cockpit_vg_hud{i}", bm, hud)
        link(pl, coll)
        pl.location = VG_PIT + Vector((x, -0.72, z))
        pl.rotation_euler = (math.radians(70), 0, math.radians(-x * 40))
    out["vg_hud"] = hud
    C.add_light("L_vg_hud", "AREA", VG_PIT + Vector((0.0, -0.75, 0.95)), 18.0, AMBER, size=0.5, target=VG_PIT + Vector((0, 0, 1.55)), coll=coll)
    C.add_light("L_vg_rim", "AREA", VG_PIT + Vector((-0.5, 0.6, 2.1)), 22.0, (0.55, 0.65, 1.0), size=0.6, target=VG_PIT + Vector((0, 0, 1.5)), coll=coll)
    out["vg_flash"] = C.add_light("L_vg_flash", "POINT", VG_PIT + Vector((0.3, -0.9, 1.6)), 0.0, WHITE_GOLD, size=0.2, coll=coll)

    return out


def link(obj, coll):
    C.link(obj, coll)


# --------------------------------------------------------------------------------------
# The fight in action time
# --------------------------------------------------------------------------------------


def vanguard_keys(L):
    return [
        (1, L["float"]), (36, L["float"]), (46, L["launch_coil"]), (58, L["boost"]), (66, L["boost_a"]),
        (72, L["boost_b"]), (78, L["boost"]), (84, L["boost_a"]), (90, L["boost_b"]), (96, L["boost_a"]),
        (102, L["boost_b"]), (108, L["boost"]), (112, L["break"]), (118, L["stagger"]), (126, L["float"]),
        (131, L["wall"]), (135, L["bastion"]), (138, L["bastion_plant"]), (142, L["bastion"]), (149, L["bastion"]),
        (153, L["float"]), (157, L["launch_chamber"]), (164, L["launch_coil"]),
        (170, L["launch_strike"]), (176, L["launch_strike"]), (182, L["launch_extend"]), (190, L["float"]),
        (195, L["guard"]), (204, L["guard"]), (209, L["float"]), (213, L["dunk_dip"]), (219, L["dunk_chamber"]),
        (224, L["dunk_peak"]), (227, L["dunk_drive"]), (231, L["dunk_thrust"]), (300, L["dunk_thrust"]),
    ]


class Fight:
    def __init__(self):
        self.vg = C.build_vanguard()
        self.rig = self.vg["rig"]
        self.anchor = self.vg["anchors"]
        self.lib = C.vanguard_poses()
        self.vg_poses = C.simulate_vanguard(vanguard_keys(self.lib), ACTION_END, hover=0.6, snap=1.3)
        C.save_state("VG")
        self.seer = SeerModel()
        M = self.seer.M
        keys = tuple(C.G.Key(f, p, e) for f, p, e in seer_keys(M))
        targets = []
        for t in range(1, ACTION_END + 1):
            amount = 0.45 * (1.0 - 0.8 * C.smooth((t - 76) / 6) * (1 - C.smooth((t - 112) / 6)))
            targets.append(C.G.add_pose(C.G.sample_keys(keys, t), C.G.S.hover_motion(((t - 1) / 48.0) % 1.0, amount)))
        self.seer_poses = C.G.simulate_springs(targets, False, 1.7)   # the vanes and tail follow through
        C.use_state("VG")
        self._tracks()

    def _tracks(self):
        vg = {1: (-8.0, 1.0, 14.2), 36: (-7.7, 0.7, 14.3), 58: (-8.4, 0.4, 14.0), 70: (-7.0, 0.2, 14.4),
              84: (-1.9, 0.0, 14.6), 96: (-1.9, 0.0, 14.6), 108: (-1.9, 0.0, 14.6), 116: (-4.4, -0.8, 14.5),
              121: (-4.6, -0.9, 14.4), 146: (-5.4, -1.0, 14.1), 156: (-5.8, -1.2, 13.9), 164: (-6.2, -1.3, 13.8),
              190: (3.0, 1.2, 16.6), 198: (2.4, 1.0, 16.5), 206: (2.2, 1.0, 16.8), 219: (2.0, 1.0, 19.6), 231: (2.4, 1.4, 21.0)}
        se = {1: (8.0, -0.6, 14.6), 46: (8.2, -0.5, 14.6), 60: (8.6, -0.4, 14.5), 73: (8.8, -0.3, 14.5),
              84: (1.9, 0.0, 14.4), 96: (1.9, 0.0, 14.4), 108: (1.9, 0.0, 14.4), 113: (4.2, 1.2, 15.6), 116: (5.4, 2.4, 16.9),
              121: (5.8, 2.6, 17.1), 126: (-7.9, 0.9, 14.6), 132: (-7.4, 0.6, 14.4), 138: (-7.4, 0.6, 14.4), 147: (-7.9, 0.9, 14.7),
              160: (5.2, 2.5, 17.2), 172: (5.2, 2.5, 17.2), 186: (6.2, 3.2, 17.8), 192.6: (3.8, 1.8, 18.9), 198: (3.2, 1.4, 17.6),
              206: (4.4, 2.2, 17.4), 219: (4.2, 2.0, 20.3), 231: (3.9, 1.8, 21.3)}
        self.vg_track = {k: Vector(v) for k, v in vg.items()}
        self.se_track = {k: Vector(v) for k, v in se.items()}
        self.strike_yaw = C.yaw_to(Vector(vg[164]), Vector(se[172]))
        # Facings held through the Tail Lash, so placing it there converges.
        self.lash_se_yaw = C.yaw_to(Vector(se[138]), Vector(vg[121]))
        self.lash_vg_yaw = C.yaw_to(Vector(vg[121]), Vector(se[138]))
        self._rekey()
        # Residual passes: place both, measure the real contact points, correct the keys.
        for _ in range(6):
            for t in (T_CLASH, 96, 108):   # lance tip meets talon point (facings locked here)
                jitter = Vector((0.0, 0.0, 0.05 * math.sin(t)))
                self.vg_track[t] += (P_CLASH + jitter + Vector((-0.075, 0, 0))) - self.world_vg(t, "fx_lance_tip")
                self.se_track[t] += (P_CLASH + jitter + Vector((0.075, 0, 0))) - self.world_seer(t, "talon_contact")
            # the Tail Lash: the barb meets the middle of his raised wing, a hand's width short
            wing = self.world_vg(T_LASH, "fx_wing_mid")
            barb = self.world_seer(T_LASH, "fx_tail_barb")
            away = (self.se_pos(T_LASH) - self.vg_pos(T_LASH)).normalized()
            delta = (wing + away * 0.12) - barb
            for k in (132, T_LASH):
                self.se_track[k] = self.se_track[k] + delta
            self.se_track[126] = self.se_track[T_LASH] + Vector((-0.5, 0.25, 0.15))
            self.se_track[147] = self.se_track[T_LASH] + Vector((-0.55, 0.3, 0.3))
            # the strike: his lance tip lands on its left pauldron
            shoulder = self.world_seer(T_STRIKE, "shoulder.L")
            tip = self.world_vg(T_STRIKE, "fx_lance_tip")
            along = (tip - self.vg_pos(T_STRIKE)).normalized()
            self.vg_track[T_STRIKE] = self.vg_track.get(T_STRIKE, Vector(C.track(self.vg_keys, T_STRIKE))) + (shoulder - along * 0.10) - tip
            self.vg_track[180] = self.vg_track[T_STRIKE] + Vector((0.5, 0.2, 0.15))
            self.vg_track[170] = self.vg_track[T_STRIKE] - (self.vg_track[T_STRIKE] - self.vg_track[164]) * 0.25
            # the parry: the Execution's talon comes down on top of his wing guard
            wing = self.world_vg(T_PARRY, "fx_wing_mid")
            talon = self.world_seer(T_PARRY, "talon_contact")
            self.se_track[T_PARRY] += (wing + Vector((0.0, 0.0, 0.14))) - talon
            self._rekey()

    def _rekey(self):
        self.vg_keys = sorted((k, tuple(v)) for k, v in self.vg_track.items())
        self.se_keys = sorted((k, tuple(v)) for k, v in self.se_track.items())

    def world_vg(self, t, name):
        C.use_state("VG")
        C.G.apply_pose(C.pose_at(self.vg_poses, t))
        self.rig.matrix_world = Matrix.LocRotScale(self.vg_pos(t), self.vg_quat(t), None)
        bpy.context.view_layer.update()
        return self.anchor[name].matrix_world.translation.copy()

    def world_seer(self, t, name):
        self.seer.apply(C.pose_at(self.seer_poses, t))
        self.seer.root.matrix_world = Matrix.LocRotScale(self.se_pos(t), self.se_quat(t), None)
        v = self.seer.world(name)
        C.use_state("VG")
        return v

    def vg_pos(self, t) -> Vector:
        p = Vector(C.track(self.vg_keys, t))
        if t >= T_LASH:   # the lash shoves the wall back
            away = (Vector(C.track(self.vg_keys, T_LASH)) - Vector(C.track(self.se_keys, T_LASH))).normalized()
            p += away * 0.35 * C.ease_out((t - T_LASH) / 4.0) * (1 - C.smooth((t - T_LASH - 8) / 10))
        return p

    def se_pos(self, t) -> Vector:
        p = Vector(C.track(self.se_keys, t))
        if t >= T_STRIKE:
            p += Vector((0.5, 0.35, 0.25)) * C.ease_out((t - T_STRIKE) / 5.0) * (1 - 0.6 * C.smooth((t - T_STRIKE - 8) / 10))
        return p

    def seer_scale(self, t) -> float:
        """The Void Step's vanish: it collapses into the smear and pops back out of it."""
        out = C.smooth((t - (T_STEP + 1.0)) / 1.5)
        back = C.smooth((t - (T_ARRIVE - 0.6)) / 0.8)
        return max(0.0001, 1.0 - out + back) if T_STEP <= t <= T_ARRIVE + 1 else 1.0

    @staticmethod
    def _lock(base, locked, w):
        return base + (((locked - base + 180.0) % 360.0) - 180.0) * w

    def vg_yaw(self, t):
        # He turns after the Void Step rather than snapping (his facing chases where it
        # was), and holds it through the Tail Lash.
        lag = 4.0 if 118 <= t <= 152 else 0.0
        base = C.yaw_to(self.vg_pos(t), self.se_pos(t - lag))
        base = self._lock(base, self.lash_vg_yaw, C.smooth((t - 129) / 3) * (1 - C.smooth((t - 147) / 4)))
        base = self._lock(base, 90.0, C.smooth((t - 72) / 6) * (1 - C.smooth((t - 110) / 6)))
        return self._lock(base, self.strike_yaw, C.smooth((t - 158) / 6) * (1 - C.smooth((t - 182) / 6)))

    def se_yaw(self, t):
        base = C.yaw_to(self.se_pos(t), self.vg_pos(t))
        base = self._lock(base, self.lash_se_yaw, C.smooth((t - 126) / 3) * (1 - C.smooth((t - 148) / 4)))
        return self._lock(base, -90.0, C.smooth((t - 72) / 6) * (1 - C.smooth((t - 110) / 6)))

    def vg_quat(self, t):
        y = self.vg_yaw(t)
        bank = 0.0
        if 206 <= t <= 231:   # the climb: bank into the spiral
            bank = 18.0 * C.smooth((t - 206) / 10)
        return Euler((0.0, math.radians(bank), math.radians(y))).to_quaternion()

    def se_quat(self, t):
        y = self.se_yaw(t)
        pitch = 0.0
        if T_STRIKE <= t <= 196:
            pitch = -14.0 * C.ease_out((t - T_STRIKE) / 4.0) * (1 - C.smooth((t - 186) / 10))
        twist = 20.0 * C.ease_out((t - T_STRIKE) / 5.0) * (1 - C.smooth((t - 184) / 10)) if t >= T_STRIKE else 0.0
        return Euler((math.radians(pitch), 0.0, math.radians(y + twist))).to_quaternion()

    def vg_centre(self, t) -> Vector:
        return self.vg_pos(t) + Vector((0, 0, 1.25))

    def se_centre(self, t) -> Vector:
        return self.se_pos(t) + Vector((0, 0, 0.95))


# --------------------------------------------------------------------------------------
# Shots
# --------------------------------------------------------------------------------------


def make_shots(F: Fight, pits) -> List[C.Shot]:
    S = C.Shot
    sh = C.shake
    vc, sc = F.vg_centre, F.se_centre

    def r01(u, t):   # establishing: very wide, crane down toward the pair over the Well
        a = math.radians(-118 + 16 * C.smooth(u))
        r = C.lerp(22.0, 17.0, C.smooth(u))
        loc = Vector((r * math.cos(a), r * math.sin(a), C.lerp(22.0, 17.5, C.smooth(u))))
        return loc, Vector((0, 0, 12.5)), -4.0, None, None

    def r02(u, t):   # Vanguard, low three-quarter, boost charging
        c = vc(t)
        loc = c + Vector((3.2, -4.6, -2.4)) + sh(t, 0.02 + 0.05 * C.smooth((t - 60) / 10), 1.4, 1)
        return loc, c + Vector((0.4, 0, 0.3)), 6.0, None, None

    def r03(u, t):   # the Seer, medium, low on its talon side: ignite, vanes snap open, the coil
        c = sc(t)
        loc = c + Vector((-2.6, -4.2, -0.7)) + Vector((0.5 * u, 0.4 * u, 0)) + sh(t, 0.02 + 0.03 * C.smooth((t - 49) / 2) * (1 - C.smooth((t - 52) / 5)), 1.2, 2)
        return loc, c + Vector((0.0, 0, 0.15)), -5.0, None, None

    def r04(u, t):   # side-on wide: the rush and the clash (slow motion)
        loc = P_CLASH + Vector((C.lerp(-1.0, 0.3, u), -9.5, 0.9)) + sh(t, 0.25 * C.smooth((t - T_CLASH) / 1.0) * (1 - C.smooth((t - T_CLASH - 6) / 8)), 3.0, 3)
        return loc, P_CLASH + Vector((0, 0, -0.4)), 0.0, None, None

    def r05(u, t):   # insert: the lance tip grinding on the blade
        loc = P_CLASH + Vector((0.5, -2.2, 0.75)) + Vector((-0.3 * u, 0.25 * u, 0)) + sh(t, 0.035, 2.4, 4)
        return loc, P_CLASH, 12.0, None, 2.3

    def r06(u, t):   # the lock, side-on and wide from R04's side, low: the pair small in the centre, the
        # flash between them, room either side for the superimposed pilots
        loc = P_CLASH + Vector((C.lerp(0.5, 0.1, u), -8.2, -0.9)) + sh(t, 0.045, 2.6, 5)
        return loc, P_CLASH + Vector((0.0, 0.0, 0.15)), 1.5, None, None

    def r07(u, t):   # reverse: over the Seer's shoulder at Vanguard, they break apart
        s = sc(t)
        loc = s + Vector((2.6, -2.8, 1.3)) + sh(t, 0.03 + 0.08 * C.smooth((t - T_BREAK) / 2) * (1 - C.smooth((t - T_BREAK - 5) / 6)), 2.5, 6)
        return loc, vc(t) + Vector((0, 0, 0.1)), -4.0, None, None

    step_from = sc(T_STEP) + Vector((0, 0, 0.1))
    step_to = sc(T_ARRIVE + 4) + Vector((0, 0, 0.1))
    step_cam = (step_from + step_to) / 2 + Vector((0.6, -10.5, 1.4))

    def r08(u, t):   # the Void Step: on the Seer as it crouches, then a whip pan after the smear to where it lands
        w = C.smooth((t - (T_STEP + 0.5)) / 6.5)
        tgt = step_from.lerp(step_to, w) + Vector((0, 0, -0.1))
        loc = step_cam + sh(t, 0.03 + 0.05 * C.smooth((t - T_STEP) / 2) * (1 - C.smooth((t - T_STEP - 4) / 6)), 1.8, 7)
        return loc, tgt, 3.0 * (1 - 2 * w), None, None

    def r09(u, t):   # his wing up as a wall against the Tail Lash: low two-shot across the line between them
        m = (vc(t) + sc(t)) / 2
        d = (sc(t) - vc(t)).normalized()
        side = d.cross(Vector((0.0, 0.0, 1.0))).normalized()
        if side.y > 0:
            side = -side
        kick = C.ease_out((t - T_LASH) / 2.0) * (1 - C.smooth((t - T_LASH - 2) / 5))
        loc = m + side * 5.6 + Vector((0.0, 0.0, -0.9)) + sh(t, 0.02 + 0.14 * kick, 3.0, 8)
        return loc, m + Vector((0.0, 0.0, 0.1)), -6.0, None, None

    def r10(u, t):   # boost charge: tight behind Vanguard's back thrusters, past him to the Seer
        c = vc(t)
        d = (sc(t) - c).normalized()
        side = d.cross(Vector((0, 0, 1))).normalized()
        loc = c - d * 2.6 + side * 0.9 + Vector((0, 0, 0.55)) + sh(t, 0.02 + 0.06 * C.smooth((t - 158) / 8), 2.2, 9)
        return loc, c + d * 2.0 + Vector((0, 0, 0.1)), 8.0, None, 2.7

    def r11(u, t):   # the strike: whip-pan wide as he drives through
        s = sc(T_STRIKE)
        loc = s + Vector((-0.8, -6.5, 0.6)) + sh(t, 0.35 * C.smooth((t - T_STRIKE) / 1) * (1 - C.smooth((t - T_STRIKE - 3) / 6)), 4.0, 10)
        tgt = vc(t).lerp(sc(t), C.smooth((t - 166) / 10))
        return loc, tgt, 0.0, None, None

    r12_base = {}

    r12_base = {}

    def r12(u, t):   # tight on the Seer's upper body as the lance lands: it snaps back, the eye flares
        chest = F.seer.world("chest")
        q = F.se_quat(t)
        front = q @ Vector((0.0, -1.0, 0.0))
        side = front.cross(Vector((0.0, 0.0, 1.0))).normalized()
        if not r12_base or u <= 0.0:
            r12_base["c"], r12_base["front"], r12_base["side"] = chest.copy(), front.copy(), side.copy()
        b, fr, sd = r12_base["c"], r12_base["front"], r12_base["side"]
        jolt = 0.06 * C.smooth((t - T_STRIKE) / 1) * (1 - C.smooth((t - T_STRIKE - 4) / 6))
        loc = b + fr * 2.3 + sd * 1.3 + Vector((0.0, 0.0, 0.55)) + sh(t, 0.012 + jolt, 3.0, 11)
        return loc, b.lerp(chest, 0.6) + Vector((0.0, 0.0, 0.28)), -5.0, None, None

    def r13(u, t):   # the counter-slash, parried: medium two-shot, low
        m = (vc(t) + sc(t)) / 2
        loc = m + Vector((0.8, -4.8, -1.4)) + sh(t, 0.04 + 0.15 * C.smooth((t - T_PARRY) / 1) * (1 - C.smooth((t - T_PARRY - 3) / 5)), 3.0, 12)
        return loc, m, 4.0, None, None

    def r14(u, t):   # the climb: straight up from below, the pair spiralling up into the stars
        m = (vc(t) + sc(t)) / 2
        loc = m + Vector((1.5, -1.5, -9.0)) + sh(t, 0.05, 2.0, 13)
        return loc, m + Vector((0, 0, 1.0)), 30.0 * u, None, None

    def r15(u, t):   # Vanguard raises the lance point-down: tight, low, against the stars
        c = vc(t)
        loc = c + Vector((1.4, -2.0, -1.4)) + sh(t, 0.03, 3.0, 14)
        return loc, c + Vector((0.0, 0.0, 0.5)), -10.0, None, None

    def r16(u, t):   # the Seer raises the talon point up (the Execution's raise); its eye flares
        c = sc(t)
        loc = c + Vector((-1.4, -2.4, -1.2)) + sh(t, 0.03, 3.0, 15)
        return loc, c + Vector((0.0, 0.0, 0.75)), 10.0, None, None

    def r17(u, t):   # the dunk: they drive into each other; the flash takes the frame
        m = (vc(t) + sc(t)) / 2
        loc = m + Vector((0.4, -7.0, 0.8)) + sh(t, 0.3 * C.smooth((t - T_DUNK + 1) / 1), 4.0, 16)
        return loc, m, 0.0, None, None

    dunk_mid = (vc(T_DUNK) + sc(T_DUNK)) / 2

    fall_dir = Vector((0.3, -2.0, -0.6)).normalized()   # the faller starts this way from the flash

    def r18(u, t):   # on the line through the flash: one dark shape tumbles down across it
        loc = dunk_mid + fall_dir * 13.0 + Vector((0.0, 0.0, -0.5 * u)) + sh(t, 0.04, 1.5, 17)
        return loc, dunk_mid + Vector((0.0, 0.0, -2.0 - 1.4 * u)), 4.0 - 3.0 * u, None, None

    def r19(u, t):   # very high over the Well: the same speck falls into the throat
        loc = Vector((10.0, -16.0, C.lerp(64.0, 58.0, u)))
        return loc, Vector((0.6, 0.4, 4.0)), 8.0 * u, None, None

    spec = {
        "R01_overture": (24, 0.0, "the two face off over the turning Well", "extreme wide, high", "crane down, slow orbit", r01),
        "R02_vanguard_charges": (35, 0.0, "boost charges: thrusters and lance flare amber; he couches the lance", "medium, low 3/4", "handheld, shake builds", r02),
        "R03_seer_ignites": (32, 0.0, "the talon ignites violet, the fin-vanes snap open, it sinks into a low coil", "medium, low on its talon side", "slow drift", r03),
        "R04_clash": (30, 0.0, "the rush: the Talon Lunge straight into the lance on the bar line, shockwave (slow motion)", "wide, side-on", "slow truck; impact shake", r04),
        "R05_grind": (70, 16.0, "lance point and talon point locked, grinding, sparks", "insert, tight", "drift in, shake", r05),
        "R06_lock": (35, 0.0, "the lock, side-on: lance and talon grinding at the flash, under the pilots' face-off", "wide, side-on, low", "slow creep; grind shake", r06),
        "R07_break": (30, 0.0, "over the Seer's shoulder: they break apart", "over-shoulder medium", "impact shake", r07),
        "R08_void_step": (28, 0.0, "the Void Step: it crouches, smears out, and reappears behind him with the vanes flaring", "wide", "whip pan after the smear", r08),
        "R09_wall": (30, 0.0, "his wing comes up as a wall; the Tail Lash cracks against it", "low two-shot across them", "jolt on the hit", r09),
        "R10_boost": (24, 11.0, "super boost charge, then he launches", "tight, behind his back", "shake builds", r10),
        "R11_strike": (30, 0.0, "he drives through: the lance hits the Seer's shoulder", "wide", "whip to the hit", r11),
        "R12_seer_recoils": (40, 0.0, "the Seer itself recoils from the hit, its eye flaring (to become her flinch once pilot_seer exists)", "tight, head and shoulder", "impact jolt", r12),
        "R13_parry": (32, 0.0, "his wing guard parries the Execution's downward swing", "medium two-shot, low", "impact shake", r13),
        "R14_climb": (20, 0.0, "they spiral up together", "from directly below", "roll with the spiral", r14),
        "R15_lance_up": (40, 0.0, "Vanguard raises the lance point-down", "tight, low", "locked", r15),
        "R16_blade_up": (40, 0.0, "the Seer raises the talon point up (the Execution's raise); its eye flares", "tight, low", "locked", r16),
        "R17_dunk": (30, 0.0, "the dunk: his lance and its Execution both drive down; the white-out lands on the hard stop", "medium-wide", "shake into white", r17),
        "R18_silhouette": (35, 0.0, "out of the white: one dark, unreadable shape tumbles down across the flash", "low angle up into the flash", "slow drift down with the fall", r18),
        "R19_the_fall": (30, 0.0, "the speck falls into the throat; the Well flares", "extreme wide, high, top-down", "slow descent and roll", r19),
    }
    shots = []
    for row in T.RITE:
        lens, fstop, note, framing, move, cam = spec[row["name"]]
        t0, speed = row["extra"]
        shots.append(S(row["name"], row["frames"], t0, speed, lens, fstop, note, framing, move, cam))
    return shots


# --------------------------------------------------------------------------------------
# Build and bake
# --------------------------------------------------------------------------------------


def build(opts):
    C.clear_scene()
    C.build_world(stars=1.0)
    well = C.build_well(spin_per_frame=0.02, frames=560)
    lights = C.build_well_lights(0.8)
    key = C.add_light("L_key_cool", "SUN", (0, 0, 60), 1.4, (0.70, 0.76, 1.0))
    key.rotation_euler = Euler((math.radians(40), 0.0, math.radians(-35)))
    key.data.angle = math.radians(3.0)
    C.build_mist(radius=150.0, top=30.0, density=0.003, swirl_rate=0.02, frames=560)
    fx = FX()
    F = Fight()
    pits = build_pilots(fx) if PILOT_INSERT else None
    shots = make_shots(F, pits)
    end = C.layout_shots(shots)
    C.build_cameras(shots)
    fall = shots[-1]
    e_splash = fall.start + (T_SPLASH - fall.t0) / fall.speed
    for key in ("funnel", "lip", "pool"):
        obj = well[key]
        for frame, value in ((e_splash - 1, 1.0), (e_splash + 2, 1.9), (e_splash + 8, 1.4), (fall.end + 1, 1.2)):
            obj["settle"] = value
            obj.keyframe_insert('["settle"]', frame=frame)
    effects = build_effects(fx, F, pits)
    bake(F, shots, effects, pits)
    C.setup_render(end, int(opts["res"]), opts["samples"], exposure=-0.2)
    return shots, end


def build_effects(fx: FX, F: Fight, pits):
    E = {}
    rig = F.rig
    a = F.anchor
    # Thruster plumes on Vanguard's back and feet (bone-riding anchors from the game model)
    plume_mat = C.fresnel_glow("fx_plume", AMBER, 6.0, 1.2)
    core_mat = C.emissive("fx_plume_core", WHITE_GOLD, 12.0)
    plumes = []
    for name, size in (("fx_back", 1.0), ("fx_foot_l", 0.45), ("fx_foot_r", 0.45)):
        for mat, r, ln in ((plume_mat, 0.11, 0.9), (core_mat, 0.04, 0.5)):
            bm = bmesh.new()
            bmesh.ops.create_cone(bm, cap_ends=True, segments=16, radius1=r, radius2=0.005, depth=ln)
            bmesh.ops.translate(bm, vec=(0, 0, ln / 2), verts=bm.verts)
            o = fx.mesh(f"fx_plume_{name}_{len(plumes)}", bm, mat)
            plumes.append((o, size, name))
    E["plumes"] = plumes
    thr_light = C.add_light("L_thrust", "POINT", (0, 0, 0), 0.0, AMBER, size=0.2, coll=fx.coll)
    thr_light.parent = a["fx_back"]
    E["thr_light"] = thr_light
    lance_light = C.add_light("L_lance", "POINT", (0, 0, 0), 0.0, GOLD, size=0.1, coll=fx.coll)
    lance_light.parent = a["fx_lance_tip"]
    E["lance_light"] = lance_light
    blade_light = C.add_light("L_blade", "POINT", (0, 0, 0), 0.0, VIOLET, size=0.1, coll=fx.coll)
    blade_light.parent = F.seer.anchors["talon_contact"]
    E["blade_light"] = blade_light
    eye_light = C.add_light("L_seer_eye_mech", "POINT", (0, -0.05, 0), 30.0, VIOLET, size=0.05, coll=fx.coll)
    eye_light.parent = F.seer.anchors["eye"]
    E["eye_light"] = eye_light
    # Clash: flash core, two shock rings (gold leading, violet behind), a big light, sparks.
    flash_mat = C.fresnel_glow("fx_flash", WHITE_GOLD, 14.0, 2.2)
    E["clash_core"] = fx.sphere("fx_clash_core", flash_mat)
    ring_gold = ring_material("fx_ring_gold", GOLD)
    ring_violet = ring_material("fx_ring_violet", VIOLET_HOT)
    E["ring_gold_mat"], E["ring_violet_mat"] = ring_gold, ring_violet
    E["ring_gold"] = fx.ring("fx_ring_gold", ring_gold, 1.0, 0.08)
    E["ring_violet"] = fx.ring("fx_ring_violet", ring_violet, 1.0, 0.08)
    E["clash_light"] = C.add_light("L_clash", "POINT", P_CLASH, 0.0, WHITE_GOLD, size=0.3, coll=fx.coll)
    gold_spark = C.emissive("fx_spark_gold", WHITE_GOLD, 40.0)
    violet_spark = C.emissive("fx_spark_violet", VIOLET_HOT, 30.0)
    E["sparks"] = [
        SparkBurst(fx, "fx_spark_clash_g", 26, gold_spark, 1, T_CLASH, 24, lambda ts: P_CLASH, speed=(0.25, 0.6), life=(4, 9)),
        SparkBurst(fx, "fx_spark_clash_v", 16, violet_spark, 2, T_CLASH, 24, lambda ts: P_CLASH, speed=(0.2, 0.5), life=(4, 8)),
    ]
    # Bolts: glowing slugs from the Seer's palm to the wing wall, then a splash each.
    # The Void Step: a violet smear along its path, a flash where it leaves, and a ring
    # where it reappears; then the Tail Lash's impact on his wing wall.
    E["step_streak"] = fx.streak("fx_step_streak", C.fresnel_glow("fx_step_streak", VIOLET_HOT, 16.0, 0.9), length=1.0, r=0.35)
    E["step_streak_mat"] = E["step_streak"].data.materials[0]
    E["step_leave"] = fx.sphere("fx_step_leave", C.fresnel_glow("fx_step_leave", VIOLET_HOT, 18.0, 1.3))
    E["step_ring_mat"] = ring_material("fx_step_ring", VIOLET_HOT)
    E["step_ring"] = fx.ring("fx_step_ring", E["step_ring_mat"], 1.0, 0.08)
    E["step_light"] = C.add_light("L_step", "POINT", (0, 0, 0), 0.0, VIOLET, size=0.2, coll=fx.coll)
    E["lash_core"] = fx.sphere("fx_lash_core", C.fresnel_glow("fx_lash", (0.95, 0.8, 1.0), 22.0, 1.4))
    E["lash_light"] = C.add_light("L_lash", "POINT", (0, 0, 0), 0.0, (0.9, 0.7, 1.0), size=0.2, coll=fx.coll)
    E["sparks"].append(SparkBurst(fx, "fx_spark_lash_g", 16, gold_spark, 40, T_LASH, 3, lambda ts: E["lash_point"], speed=(0.3, 0.6), life=(3, 8)))
    E["sparks"].append(SparkBurst(fx, "fx_spark_lash_v", 12, violet_spark, 41, T_LASH, 3, lambda ts: E["lash_point"], speed=(0.2, 0.5), life=(3, 8)))
    # Strike and parry
    E["strike_core"] = fx.sphere("fx_strike_core", C.fresnel_glow("fx_strike", WHITE_GOLD, 26.0, 1.4))
    E["strike_light"] = C.add_light("L_strike", "POINT", (0, 0, 0), 0.0, WHITE_GOLD, size=0.2, coll=fx.coll)
    E["sparks"].append(SparkBurst(fx, "fx_spark_strike_g", 18, gold_spark, 20, T_STRIKE, 4, lambda ts: E["strike_point"], speed=(0.3, 0.7), life=(3, 8)))
    E["sparks"].append(SparkBurst(fx, "fx_spark_strike_v", 12, violet_spark, 21, T_STRIKE, 4, lambda ts: E["strike_point"], speed=(0.2, 0.5), life=(4, 9)))
    E["parry_core"] = fx.sphere("fx_parry_core", C.fresnel_glow("fx_parry", (1.0, 0.8, 0.95), 22.0, 1.4))
    E["parry_light"] = C.add_light("L_parry", "POINT", (0, 0, 0), 0.0, (1.0, 0.7, 0.9), size=0.2, coll=fx.coll)
    E["sparks"].append(SparkBurst(fx, "fx_spark_parry", 18, gold_spark, 30, T_PARRY, 3, lambda ts: E["parry_point"], speed=(0.3, 0.6), life=(3, 7)))
    E["sparks"].append(SparkBurst(fx, "fx_spark_parry_v", 10, violet_spark, 31, T_PARRY, 3, lambda ts: E["parry_point"], speed=(0.2, 0.5), life=(3, 7)))
    # The dunk: a white-out card in front of whichever camera is live, and the faller.
    card_mat = C.emissive("fx_whiteout", (1.0, 0.95, 0.9), 40.0, alpha=0.0)
    bm = bmesh.new()
    bmesh.ops.create_grid(bm, x_segments=1, y_segments=1, size=1.0)
    E["card"] = fx.mesh("fx_whiteout_card", bm, card_mat)
    E["card_mat"] = card_mat
    E["dunk_core"] = fx.sphere("fx_dunk_core", C.fresnel_glow("fx_dunk", WHITE_GOLD, 40.0, 1.2))
    E["dunk_light"] = C.add_light("L_dunk", "POINT", (0, 0, 0), 0.0, WHITE_GOLD, size=0.5, coll=fx.coll)
    E["faller"] = build_faller(fx)
    E["throat_flash"] = C.add_light("L_throat_flash", "AREA", (0, 0, C.POOL_TOP + 1.0), 0.0, (0.85, 0.75, 1.0), size=20.0, coll=fx.coll)
    E["throat_flash"].rotation_euler = (math.pi, 0, 0)
    E["fall_rim"] = C.add_light("L_fall_rim", "SPOT", (0, 0, 0), 0.0, (0.75, 0.6, 1.0), size=0.5, coll=fx.coll, spot_deg=25)
    # Effects lights cast no shadows: too many shadowed lights overflow EEVEE's shadow
    # buffer ("Shadow buffer full ... lower performance"), and these are small glows.
    for o in fx.coll.objects:
        if o.type == "LIGHT":
            o.data.use_shadow = False
    return E


def build_faller(fx: FX):
    """The shape that falls. Seen only as a silhouette against the flash and as a speck
    from above, so it must not say whose body it is: a generic tumbling figure (no horned
    helm, crest, lance or eye), limbs flung out, and ONE ragged flap trailing from a
    shoulder that could be either fighter's wing."""
    h = C.load_hollow()
    mat, nb, out = h.new_material("fx_faller")
    b = h.principled(nb, Base_Color=(0.006, 0.005, 0.009, 1.0), Roughness=0.7, Specular_IOR_Level=0.1)
    nb.link(b.outputs[0], out.inputs["Surface"])
    root = bpy.data.objects.new("fx_faller", None)
    fx.coll.objects.link(root)

    def part(name, bm):
        o = fx.mesh(f"fx_faller_{name}", bm, mat, shadow=False)
        o.parent = root
        return o

    def blob(name, centre, radii):
        bm = bmesh.new()
        bmesh.ops.create_uvsphere(bm, u_segments=14, v_segments=8, radius=1.0)
        bmesh.ops.transform(bm, matrix=Matrix.Translation(centre) @ Matrix.Diagonal((*radii, 1.0)), verts=bm.verts)
        part(name, bm)

    def limb(name, a, c, r1, r2):
        a, c = Vector(a), Vector(c)
        bm = bmesh.new()
        bmesh.ops.create_cone(bm, cap_ends=True, segments=10, radius1=r1, radius2=r2, depth=(c - a).length)
        q = (c - a).normalized().to_track_quat("Z", "Y")
        bmesh.ops.transform(bm, matrix=Matrix.Translation((a + c) / 2) @ q.to_matrix().to_4x4(), verts=bm.verts)
        part(name, bm)

    blob("torso", (0, 0, 0.25), (0.22, 0.15, 0.32))
    blob("hips", (0, 0, -0.12), (0.17, 0.13, 0.14))
    blob("head", (0.03, -0.02, 0.72), (0.10, 0.12, 0.12))
    limb("arm_l", (0.24, 0, 0.45), (0.62, -0.1, 0.78), 0.07, 0.05)
    limb("fore_l", (0.62, -0.1, 0.78), (0.86, -0.2, 0.62), 0.055, 0.04)
    limb("arm_r", (-0.24, 0, 0.45), (-0.55, 0.12, 0.2), 0.07, 0.05)
    limb("fore_r", (-0.55, 0.12, 0.2), (-0.62, 0.0, -0.15), 0.055, 0.04)
    limb("thigh_l", (0.1, 0, -0.2), (0.32, -0.25, -0.6), 0.09, 0.06)
    limb("shin_l", (0.32, -0.25, -0.6), (0.38, 0.05, -0.98), 0.06, 0.045)
    limb("thigh_r", (-0.1, 0, -0.2), (-0.18, 0.2, -0.66), 0.09, 0.06)
    limb("shin_r", (-0.18, 0.2, -0.66), (-0.42, 0.1, -1.02), 0.06, 0.045)
    bm = bmesh.new()   # the ragged flap: torn, irregular, trailing up from the left shoulder
    rng = random.Random(12)
    pts = [(0.22, 0.05, 0.5), (0.5, 0.25, 1.0), (0.42, 0.3, 1.35), (0.18, 0.32, 1.12), (0.05, 0.3, 1.28), (-0.1, 0.25, 0.95), (0.05, 0.12, 0.55)]
    vs = [bm.verts.new((x + rng.uniform(-0.03, 0.03), y, z + rng.uniform(-0.04, 0.04))) for x, y, z in pts]
    centre = bm.verts.new((0.18, 0.2, 0.85))
    for a, c in zip(vs, vs[1:] + vs[:1]):
        bm.faces.new((centre, a, c))
    part("flap", bm)
    return root


def bake(F: Fight, shots, E, pits):
    P = C.P
    rig = F.rig
    seer = F.seer
    vg_energy = F.vg["materials"]["energy"]
    vg_glow = F.vg["materials"]["glow"]
    blade_mat = seer.mats["energy"]      # the talon blade (and the chest core)
    eye_mat = seer.mats["eye"]
    samples = C.edit_samples(shots)
    hits = []
    # Pre-compute contact points (world) that sparks use as origins.
    world_vg_anchor, world_seer_anchor = F.world_vg, F.world_seer

    E["lash_point"] = (world_vg_anchor(T_LASH, "fx_wing_mid") + world_seer_anchor(T_LASH, "fx_tail_barb")) / 2
    E["step_from"] = F.se_centre(T_STEP)
    E["step_to"] = F.se_centre(T_ARRIVE)
    E["strike_point"] = world_vg_anchor(T_STRIKE, "fx_lance_tip")
    E["parry_point"] = (world_vg_anchor(T_PARRY, "fx_wing_mid") + world_seer_anchor(T_PARRY, "talon_contact")) / 2
    E["dunk_point"] = (world_vg_anchor(T_DUNK, "fx_lance_tip") + world_seer_anchor(T_DUNK, "fx_lance_tip")) / 2
    print("CONTACT clash", P_CLASH, "lance", world_vg_anchor(T_CLASH, "fx_lance_tip"), "talon", world_seer_anchor(T_CLASH, "talon_contact"))
    print("CONTACT lash wing", world_vg_anchor(T_LASH, "fx_wing_mid"), "barb", world_seer_anchor(T_LASH, "fx_tail_barb"))
    print("CONTACT strike lance", E["strike_point"], "shoulder", world_seer_anchor(T_STRIKE, "shoulder.L"))
    print("CONTACT parry wing", world_vg_anchor(T_PARRY, "fx_wing_mid"), "talon", world_seer_anchor(T_PARRY, "talon_contact"))

    rng = random.Random(9)
    # The pilot set renders only in its own insert: the real pilot (pilot_vanguard.blend)
    # is heavy, and evaluating it on every frame of the fight cost ~3.6 s a frame.
    pit_objs = set()
    if pits:
        pit_objs = set(pits["vg_rig"].users_collection[0].all_objects)
        pit_objs |= set(bpy.data.collections["Cockpit_Vanguard"].all_objects)
        pit_objs |= {o for o in bpy.data.objects if o.name.startswith("L_vg_")}
    for f, s in samples:
        t = s.action_time(f)
        in_pit = PILOT_INSERT and s.name == "R06_vanguard_pilot"
        for o in pit_objs:
            o.hide_render = not in_pit
            o.keyframe_insert("hide_render", frame=f)
        # Vanguard
        C.use_state("VG")
        C.G.apply_pose(C.pose_at(F.vg_poses, t))
        C.bake_rig_pose(rig, f)
        vis = t < T_DUNK + 1
        C.key_transform(rig, f, F.vg_pos(t) if vis else Vector((0, 0, -900)), F.vg_quat(t))
        # The Seer (its own rig state), shrinking into the Void Step's smear and back out
        seer.apply(C.pose_at(F.seer_poses, t))
        seer.bake(f)
        k = F.seer_scale(t)
        C.key_transform(seer.root, f, F.se_pos(t) if vis else Vector((0, 0, -900)), F.se_quat(t), (k, k, k))
        C.use_state("VG")
        # Charge glow on the lance and thrusters
        charge = C.smooth((t - 44) / 22) * (1 - C.smooth((t - 112) / 8)) + 1.4 * C.smooth((t - 152) / 14) * (1 - C.smooth((t - 182) / 6))
        charge += 0.8 * C.smooth((t - 214) / 8)
        C.key_value(vg_energy, "strength", f, 8.3 * (1 + 1.2 * charge))
        C.key_value(vg_glow, "strength", f, 8.8 * (1 + 0.8 * charge))
        E["lance_light"].data.energy = 40 + 220 * charge
        E["lance_light"].data.keyframe_insert("energy", frame=f)
        thrust = C.smooth((t - 50) / 10) * (1 - C.smooth((t - 110) / 4)) + 1.5 * C.smooth((t - 160) / 8) * (1 - C.smooth((t - 184) / 6)) \
            + 0.8 * C.smooth((t - 206) / 6)
        flick = 1 + 0.12 * math.sin(t * 2.7) + 0.08 * math.sin(t * 5.3)
        bpy.context.view_layer.update()
        back = Euler((0.0, 0.0, math.radians(F.vg_yaw(t)))).to_matrix() @ Vector((0.0, 1.0, -0.25))
        qb = back.normalized().to_track_quat("Z", "Y")
        for o, size, anchor in E["plumes"]:
            k = max(0.0001, thrust * size * flick)
            key_obj(o, f, F.anchor[anchor].matrix_world.translation.copy() if vis else Vector((0, 0, -900)), qb, (0.6 + 0.6 * k, 0.6 + 0.6 * k, k * 1.4))
        E["thr_light"].data.energy = 400 * thrust * flick
        E["thr_light"].data.keyframe_insert("energy", frame=f)
        # The talon ignites violet (a flare as it catches, then its working glow) and the eye
        ign = C.ease_out((t - 46) / 5, 2.0)
        catch = math.exp(-((t - 48.5) / 2.0) ** 2)
        C.key_value(blade_mat, "strength", f, 7.0 * (0.12 + 0.88 * ign + 1.4 * catch) * (1 + 0.6 * C.smooth((t - 216) / 6)))
        E["blade_light"].data.energy = 160 * ign
        E["blade_light"].data.keyframe_insert("energy", frame=f)
        eye = 1 + 1.8 * C.smooth((t - 216) / 6) + 1.2 * C.ease_out((t - 48) / 3) * (1 - C.smooth((t - 54) / 8)) \
            + 1.6 * math.exp(-((t - 119.5) / 2.5) ** 2) + 2.4 * math.exp(-((t - T_STRIKE - 1.5) / 2.5) ** 2)
        C.key_value(eye_mat, "strength", f, 7.2 * eye)
        E["eye_light"].data.energy = 30 * eye
        E["eye_light"].data.keyframe_insert("energy", frame=f)
        # Clash
        age = t - T_CLASH
        burst = C.ease_out(age / 2.0) * (1 - C.smooth((age - 2) / 6)) if age >= 0 else 0.0
        hold = (1 - C.smooth((t - T_BREAK) / 3)) if age >= 0 else 0.0
        core = max(0.0001, 0.10 + 0.75 * burst + 0.03 * math.sin(t * 3.1)) * hold if age >= 0 else 0.0001
        key_obj(E["clash_core"], f, P_CLASH, None, (core, core, core))
        E["clash_light"].data.energy = (16000 * burst + 1500 * hold * (1 + 0.3 * math.sin(t * 2.3))) if age >= 0 else 0.0
        E["clash_light"].data.keyframe_insert("energy", frame=f)
        axis_q = Vector((1.0, -0.75, 0.35)).normalized().to_track_quat("Z", "Y")
        for name, mat, delay, grow in (("ring_gold", E["ring_gold_mat"], 0.0, 1.0), ("ring_violet", E["ring_violet_mat"], 1.5, 0.8)):
            ra = age - delay
            if 0 <= ra <= 14:
                rad = 0.3 + 9.0 * grow * C.ease_out(ra / 14.0, 2.5)
                key_obj(E[name], f, P_CLASH, axis_q, (rad, rad, rad))
                C.key_value(mat, "strength", f, 18.0 * (1 - C.smooth(ra / 14.0)))
            else:
                key_obj(E[name], f, P_CLASH, axis_q, HIDE)
                C.key_value(mat, "strength", f, 0.0)
        # The Void Step: the smear streaks from where it was to where it lands, then fades
        sa = t - T_STEP
        grow = C.smooth((sa - 0.5) / 4.5)
        fade = 1.0 - C.smooth((t - (T_ARRIVE + 1)) / 6.0)
        if -1 <= sa <= T_ARRIVE - T_STEP + 8 and grow > 0.0:
            a0, a1 = E["step_from"], E["step_from"].lerp(E["step_to"], grow)
            d = a1 - a0
            tail = a0.lerp(a1, C.smooth((t - (T_ARRIVE - 1)) / 5.0))
            length = max(0.0001, (a1 - tail).length)
            key_obj(E["step_streak"], f, tail, (a1 - tail).normalized().to_track_quat("-Z", "Y") if length > 0.001 else Quaternion(),
                    (0.55 * fade + 0.05, 0.55 * fade + 0.05, length))
        else:
            key_obj(E["step_streak"], f, E["step_from"], Quaternion(), HIDE)
        C.key_value(E["step_streak_mat"], "strength", f, 16.0 * fade)
        leave = (0.2 + 0.9 * C.ease_out((sa - 1) / 2)) * (1 - C.smooth((sa - 2) / 5)) if 1 <= sa <= 8 else 0.0001
        key_obj(E["step_leave"], f, E["step_from"], None, (leave, leave, leave))
        ra = t - T_ARRIVE
        if 0 <= ra <= 10:
            rad = 0.3 + 3.2 * C.ease_out(ra / 10.0, 2.5)
            key_obj(E["step_ring"], f, E["step_to"], Vector((0, 0, 1)).to_track_quat("Z", "Y"), (rad, rad, rad))
            C.key_value(E["step_ring_mat"], "strength", f, 16.0 * (1 - C.smooth(ra / 10.0)))
        else:
            key_obj(E["step_ring"], f, E["step_to"], None, HIDE)
            C.key_value(E["step_ring_mat"], "strength", f, 0.0)
        E["step_light"].location = E["step_from"] if sa < 4 else E["step_to"]
        E["step_light"].data.energy = (3000 * math.exp(-((sa - 2) / 1.5) ** 2) + 4000 * math.exp(-((ra - 0.5) / 2.0) ** 2))
        E["step_light"].keyframe_insert("location", frame=f)
        E["step_light"].data.keyframe_insert("energy", frame=f)
        # The Tail Lash hits the wall
        la = t - T_LASH
        lsz = (0.12 + 0.55 * C.ease_out(la / 2)) * (1 - C.smooth((la - 1) / 6)) if 0 <= la <= 7 else 0.0001
        key_obj(E["lash_core"], f, E["lash_point"], None, (lsz, lsz, lsz))
        E["lash_light"].location = E["lash_point"]
        E["lash_light"].data.energy = 10000 * (1 - C.smooth(la / 7)) if 0 <= la <= 7 else 0.0
        E["lash_light"].keyframe_insert("location", frame=f)
        E["lash_light"].data.keyframe_insert("energy", frame=f)
        # Strike and parry flashes
        for core_key, light_key, tp, where, power in (("strike_core", "strike_light", T_STRIKE, E["strike_point"], 12000),
                                                     ("parry_core", "parry_light", T_PARRY, E["parry_point"], 8000)):
            pa = t - tp
            sz = (0.12 + 0.5 * C.ease_out(pa / 2)) * (1 - C.smooth((pa - 1) / 6)) if 0 <= pa <= 7 else 0.0001
            key_obj(E[core_key], f, where, None, (sz, sz, sz))
            E[light_key].location = where
            E[light_key].data.energy = power * (1 - C.smooth(pa / 7)) if 0 <= pa <= 7 else 0.0
            E[light_key].keyframe_insert("location", frame=f)
            E[light_key].data.keyframe_insert("energy", frame=f)
        for burst_obj in E["sparks"]:
            burst_obj.key(f, t)
        # The dunk: core blooms, then the white card takes the frame and lets go.
        da = t - T_DUNK
        # the flash holds as a white-hot backdrop for the silhouette, then dies before R19
        dsz = 0.0001 if da < -2 else (0.4 + 1.4 * C.ease_in((da + 2) / 3, 2.0)) * (1 - C.smooth((da - 12) / 18))
        key_obj(E["dunk_core"], f, E["dunk_point"], None, (max(dsz, 0.0001),) * 3)
        E["dunk_light"].location = E["dunk_point"]
        E["dunk_light"].data.energy = 0.0 if da < -2 else 150000 * C.smooth((da + 2) / 3) * (1 - C.smooth((da - 2) / 12))
        E["dunk_light"].keyframe_insert("location", frame=f)
        E["dunk_light"].data.keyframe_insert("energy", frame=f)
        if s.name == "R17_dunk":
            white = C.smooth((da + 1.5) / 2.0)
        elif s.name == "R18_silhouette":   # the white-out lets go fast, leaving the flash behind the shape
            white = 1.0 - C.smooth((t - s.t0) / 3.5)
        else:
            white = 0.0
        cam_loc, cam_tgt, roll, _, _ = s.cam(s.u(f), t)
        q = C.look_quat(Vector(cam_loc), Vector(cam_tgt), roll)
        fwd = q @ Vector((0, 0, -1))
        key_obj(E["card"], f, Vector(cam_loc) + fwd * 0.12, q, (0.3, 0.3, 0.3))
        C.key_value(E["card_mat"], "alpha", f, white)
        # The faller: from the flash down into the throat, tumbling.
        fa = t - (T_DUNK + 1)
        if fa >= 0:
            start = E["dunk_point"] + Vector((0.3, -2.0, -0.6))   # starts in front of the flash, not inside it
            x = min(1.0, fa / (T_SPLASH - T_DUNK - 1))
            pos = Vector((C.lerp(start.x, 0.4, C.smooth(x)), C.lerp(start.y, 0.3, C.smooth(x)), C.lerp(start.z, C.POOL_TOP - 1.0, x ** 1.6)))
            q = Euler((fa * 0.21, fa * 0.13, fa * 0.07)).to_quaternion()
            key_obj(E["faller"], f, pos, q, (1, 1, 1) if x < 1 else HIDE)
            E["fall_rim"].location = pos + Vector((0, 0, -6))
            E["fall_rim"].rotation_mode = "QUATERNION"
            E["fall_rim"].rotation_quaternion = Vector((0, 0, 1)).to_track_quat("-Z", "Y")
            E["fall_rim"].data.energy = 800.0 * (1 - x)
        else:
            key_obj(E["faller"], f, (0, 0, -900), Quaternion(), HIDE)
            E["fall_rim"].data.energy = 0.0
        E["fall_rim"].keyframe_insert("location", frame=f)
        E["fall_rim"].keyframe_insert("rotation_quaternion", frame=f)
        E["fall_rim"].data.keyframe_insert("energy", frame=f)
        sa = t - T_SPLASH
        E["throat_flash"].data.energy = 250000 * C.ease_out(sa / 2) * (1 - C.smooth((sa - 2) / 14)) if sa >= 0 else 0.0
        E["throat_flash"].data.keyframe_insert("energy", frame=f)
        # Pilots (the old R06 insert, off since the face-off)
        if pits:
            prig = pits["vg_rig"]
            for bone, (x, y, z) in pilot_pose_vanguard(t).items():
                if bone in prig.pose.bones:
                    P.set_bone_rot(prig, bone, x, y, z, frame=f)
            vf = 12 * (0.6 + 0.4 * math.sin(t * 1.9) * math.sin(t * 3.3)) * C.smooth((t - 84) / 2) * (1 - C.smooth((t - 112) / 4))
            pits["vg_flash"].data.energy = vf
            pits["vg_flash"].data.keyframe_insert("energy", frame=f)
        # Camera
        C.key_camera(s, f, t)
    for o in bpy.data.objects:
        C.set_interp(o, "LINEAR")
        if o.data is not None and hasattr(o.data, "animation_data"):
            C.set_interp(o.data, "LINEAR")
    for m in bpy.data.materials:
        if m.node_tree and m.node_tree.animation_data:
            C.set_interp(m.node_tree, "LINEAR")


def check_contacts(shots, out: Path) -> None:
    """Interpenetration between the fighters on every other rendered frame of the fight
    (R04-R17), split into body x body, lance x Seer body, blade x Vanguard body and
    weapon x weapon (the clash wants the last one). Writes check.json."""
    import json
    from mathutils.bvhtree import BVHTree

    sc = bpy.context.scene
    vg_parts = list(C.STATES["VG"]["parts"])
    seer_objs = list(C.STATES["VS"]["parts"])
    groups = {
        "vg_body": [o for o in vg_parts if not o.name.startswith("lance")],
        "vg_lance": [o for o in vg_parts if o.name.startswith("lance")],
        "seer_blade": [o for o in seer_objs if o.name.startswith("talon")],
        "seer_body": [o for o in seer_objs if not o.name.startswith("talon")],
    }

    def tree(objs, dg):
        verts, polys = [], []
        for o in objs:
            ev = o.evaluated_get(dg)
            me = ev.to_mesh()
            base = len(verts)
            mw = ev.matrix_world
            verts += [mw @ v.co for v in me.vertices]
            polys += [tuple(base + i for i in p.vertices) for p in me.polygons]
            ev.to_mesh_clear()
        return BVHTree.FromPolygons(verts, polys)

    pairs = (("vg_body", "seer_body"), ("vg_lance", "seer_body"), ("seer_blade", "vg_body"), ("vg_lance", "seer_blade"))
    report = {}
    for s in shots:
        if s.name < "R04" or s.name > "R17":
            continue
        for f in range(s.start, s.end + 1, 2):
            sc.frame_set(f)
            dg = bpy.context.evaluated_depsgraph_get()
            trees = {k: tree(v, dg) for k, v in groups.items()}
            hits = {f"{a} x {b}": len(trees[a].overlap(trees[b])) for a, b in pairs}
            hits = {k: v for k, v in hits.items() if v}
            if hits:
                report[f"{s.name} f{f} (t{s.action_time(f):.0f})"] = hits
    out.mkdir(parents=True, exist_ok=True)
    (out / "check.json").write_text(json.dumps(report, indent=1) + "\n")
    for k, v in report.items():
        print("CHECK", k, v)
    print(f"CHECK {len(report)} frames with contact")


CYCLES_STILLS = ((178, "clash"),)   # R04 on the beat grid; the reviewed frame was 182 in the old cut


def main() -> None:
    opts = C.parse_args({})
    out = Path(opts["out"] or (C.OUT_ROOT / "rite"))
    shots, end = build(opts)
    for s in shots:
        print(f"SHOT {s.name} {s.start}-{s.end} ({s.frames / 24:.2f}s) action {s.t0}-{s.action_time(s.end):.0f}")
    if opts["check"]:
        check_contacts(shots, out)
    C.run_modes(opts, out, end, CYCLES_STILLS, "rite")


if __name__ == "__main__":
    main()
