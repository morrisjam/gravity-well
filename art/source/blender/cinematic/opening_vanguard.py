"""Opening cinematic, segment 1: Vanguard, "The Vigil" (layout animatic + look frames).

A roofless gothic abbey on a sea cliff on a sunny day. The pilot stands before a huge
gnarled tree, kneels, rises; as he stands, the Vanguard pushes up in the same pose beyond
the breach in the seaward wall. He turns to look over his left shoulder at the sky, the mech
mirroring him, and a violet vortex opens over the sea: the call to the Rite.

v3: six shots (v2 had nine), 494 frames (20.571 s) at 24 fps, conformed to the opening score
(take 3 edit), "The Vigil" (10.286-30.857 s, 12 bars at 140 BPM). The scene is rebuilt from
scratch on every run and is deterministic (seeded randomness, no simulation caches):

  * environment: opening_vanguard_env.py (abbey, terrain, cliff, ocean, tree, grass, sky);
  * pilot, mech, performance and retargeting: opening_vanguard_cast.py;
  * this file: story clock, shots and cameras, lights, render, checks, sound, encoding.

Run with Blender 5.2; paths resolve from this file.

  BL=/home/james/gwrev-render/bin/hb_blender     # homebox: never the blender binary directly
  S=art/source/blender/cinematic/opening_vanguard.py
  $BL -b --factory-startup --python $S -- --layout                  # one EEVEE still per shot
  desk_render.sh vanguard_e1 <dir> $S --flat --frames 1-247         # animatic frames, on the desktop
  desk_render.sh vanguard_c1 <dir> $S --flat --cycles-final --samples 128 --frames 1-206   # Cycles final
  $BL -b --factory-startup --python $S -- --check                   # mech hidden? clipping?
  $BL -b --factory-startup --python $S -- --cycles-stills           # look frames (desktop GPU)
  $BL -b --factory-startup --python $S -- --encode                  # sound bed + review/share MP4s
  python3 $S --sheets --work DIR --out DIR                          # contact and cut sheets

Options: --out DIR (deliverables; default /tmp/gwrev/opening/vanguard), --work DIR (frames;
default /home/james/gwrev-render/vanguard), --res PCT, --samples N, --stills 12,300,
--threads N, --save-blend, --cycles-final (render --frames/--stills with the look frames' Cycles
settings: 1920x1080, denoised, motion blur).
"""

from __future__ import annotations

import math
import random
import sys
import time
import zlib
from pathlib import Path
from typing import Dict, List, Optional, Sequence, Tuple

SCRIPT = Path(__file__).resolve()
sys.path.insert(0, str(SCRIPT.parent))
REPO = SCRIPT.parents[4]
SFX_DIR = REPO / "apps" / "game-web" / "public" / "assets" / "audio" / "sfx"
DEFAULT_OUT = Path("/tmp/gwrev/opening/vanguard")
DEFAULT_WORK = Path("/home/james/gwrev-render/vanguard")
BLEND_PATH = SCRIPT.with_suffix(".blend")
FPS = 24

try:
    import bpy
    from mathutils import Euler, Matrix, Quaternion, Vector
    import opening_vanguard_env as E
    import opening_vanguard_cast as C
    import opening_vanguard_fx as X
except ImportError:   # plain Python: only --sheets
    bpy = None


# --------------------------------------------------------------------------------------
# The edit: (name, frames, story start key, framing, move, action)
# --------------------------------------------------------------------------------------

SHOTS = [
    ("ruin", 123, "Wide, high, from the land side, to a full shot of him", "Crane down and in", "The sunlit ruin on its cliff; the camera comes down and in and finds him standing before the tree."),
    ("tree", 83, "Low, from his boots up to a low-angle medium", "Tilts and cranes up from his boots", "His boots planted among the roots; up to him looking up into the tree; he lowers his head to kneel."),
    ("vigil", 123, "Medium of the kneel, pushing in to a close-up", "Slow push in, arcing to his profile", "He kneels; head bowed, eyes closed. A far thud and a ground rumble; he lifts his head."),
    ("mirror", 82, "Low, beside him, 16 mm", "Rises and tilts up with them; at full height, tilts and pushes in to its head", "Beyond the breach the Vanguard kneels in his pose; they rise together and it settles, towering."),
    ("eyes", 21, "Close-up of its helmet, 3/4 front, at its own eye height", "Slow push", "Its eyes flare amber on the swell."),
    ("call", 62, "Worm's-eye behind him, out to a low wide", "Holds, then a slow pull back", "He turns over his left shoulder and looks up; the Vanguard mirrors him a beat later. The Well opens over the sea."),
]
TOTAL = sum(s[1] for s in SHOTS)
# Conformed to the opening score (take 3 edit), "The Vigil": 10.286-30.857 s, 12 bars at 140 BPM.
# One bar is 41.14 frames. v3 cuts on bars 3, 5, 8 and 10, and the eyes-to-call cut stays on
# bar 10.5 as in v2. The drums enter on bar 6 (inside the vigil) and the swell peaks on bar
# 10 (frame 412): the Vanguard is fully up as the eyes close-up opens and its eyes flare.
SCORE = Path("/home/james/gwrev-render/music_opening/opening_score_take3_edit.mp3")
SCORE_IN, SCORE_OUT = 10.286, 30.857
F_SWELL = 412
# v3: the reveal opens 0.3 s before he starts to rise (v2: 0.5 s), so the vigil's last
# frames hold his head lifting (the cut lands on it) and the call opens as he turns.
REVEAL_AT = -0.3


def shot_index(name: str) -> int:
    return [s[0] for s in SHOTS].index(name)


def shot_ranges() -> List[Tuple[str, int, int]]:
    out, f = [], 1
    for name, n, *_ in SHOTS:
        out.append((name, f, f + n - 1))
        f += n
    return out


def story_starts(perf) -> Dict[str, float]:
    """Story time (s) at each shot's first frame. v3 is one continuous take of story time:
    no cut skips or repeats any. Anchored on the reveal; every other shot follows on."""
    out: Dict[str, float] = {}
    t = perf.t_rise + REVEAL_AT
    i = shot_index("mirror")
    for name, n, *_ in SHOTS[i:]:
        out[name] = t
        t += n / FPS
    t = out["mirror"]
    for name, n, *_ in reversed(SHOTS[:i]):
        t -= n / FPS
        out[name] = t
    # v2: the walk is cut. Shot 1 finds him already standing still before the tree.
    assert out["ruin"] > perf.t_arrive + 1.0, "the opening must find him settled"
    return out


def parse_args(argv: Sequence[str]) -> Dict[str, object]:
    args = list(argv[argv.index("--") + 1:]) if "--" in argv else list(argv[1:])
    o: Dict[str, object] = {"out": DEFAULT_OUT, "work": DEFAULT_WORK, "layout": False, "frames": None, "check": False, "cycles_stills": False,
                            "encode": False, "sheets": False, "flat": False, "res": None, "samples": None, "stills": None, "threads": 0, "save_blend": False, "cycles_final": False}
    i = 0
    while i < len(args):
        a = args[i]
        if a in ("--out", "--work"):
            i += 1
            o[a[2:]] = Path(args[i]).expanduser()
        elif a == "--layout":
            o["layout"] = True
        elif a == "--frames":
            i += 1
            lo, _, hi = args[i].partition("-")
            o["frames"] = (int(lo), int(hi or lo))
        elif a == "--stills":
            i += 1
            o["stills"] = [int(x) for x in args[i].split(",") if x]
        elif a in ("--check", "--encode", "--sheets", "--save-blend", "--flat", "--cycles-final"):
            o[a[2:].replace("-", "_")] = True
        elif a == "--cycles-stills":
            o["cycles_stills"] = True
        elif a in ("--res", "--samples", "--threads"):
            i += 1
            o[a[2:]] = int(args[i])
        else:
            raise SystemExit(f"Unknown argument {a!r}")
        i += 1
    return o


# --------------------------------------------------------------------------------------
# Pilot: IK evaluation per story frame, then baked to FK
# --------------------------------------------------------------------------------------

UPPER = ("hips", "spine", "chest", "neck", "head", "shoulder.L", "shoulder.R", "upper_arm.L", "upper_arm.R", "forearm.L", "forearm.R", "hand.L", "hand.R")
MECH_FROM_PILOT = UPPER + ("thigh.L", "thigh.R", "shin.L", "shin.R", "foot.L", "foot.R")


class PilotSolver:
    def __init__(self, rig, perf, vrest, vparents, vorder):
        self.rig, self.perf = rig, perf
        self.vrest, self.vparents, self.vorder = vrest, vparents, vorder
        self.rest, self.parents, self.order = C.rest_rots(rig), C.parents_of(rig), C.hierarchy(rig)
        for pb in rig.pose.bones:
            pb.rotation_mode = "QUATERNION"
        coll = rig.users_collection[0]
        self.targets, self.poles = {}, {}
        for s in "LR":
            t = bpy.data.objects.new(f"PILOT_ik_foot.{s}", None)
            p = bpy.data.objects.new(f"PILOT_ik_knee.{s}", None)
            coll.objects.link(t)
            coll.objects.link(p)
            self.targets[s], self.poles[s] = t, p
            ik = rig.pose.bones[f"shin.{s}"].constraints.new("IK")
            ik.name = "VV_IK"
            ik.target = t
            ik.pole_target = p
            ik.chain_count = 2
            ik.use_stretch = False
            cr = rig.pose.bones[f"foot.{s}"].constraints.new("COPY_ROTATION")
            cr.name = "VV_foot"
            cr.target = t
        self.h_stand = rig.data.bones["hips"].head_local.z - 0.012
        self.h_kneel = 0.5
        self.calibrate_poles()
        self.h_kneel = self.solve_kneel_height()
        self.records: Dict[int, Dict[str, Matrix]] = {}

    # --- one story time ----------------------------------------------------------------
    def pose_at(self, t: float, h_override: Optional[float] = None) -> None:
        perf = self.perf
        feet = perf.feet(t)
        pxy, yaw = perf.pelvis(t, feet)
        canon = C.lag_pose(perf, perf.upper, t, feet, yaw, pxy)
        basis = {n: C.euler_basis(v) for n, v in canon.items()}
        Rc = C.fk(self.vrest, self.vparents, self.vorder, basis)
        Rz = C.rot_z(yaw)
        src = {n: Rz @ Rc[n] for n in UPPER}
        own = {"root": self.rest["root"].transposed() @ Rz @ self.rest["root"]}
        names = set(UPPER) & set(self.rest)
        b, pose = C.retarget(self.vrest, src, self.rest, self.parents, self.order, names, own)
        # Toes: flat on the ground while the ball is pinned, else following the foot.
        for s in "LR":
            ankle, fyaw, pitch, pinned = feet[s]
            Rf = C.rot_z(fyaw) @ Matrix.Rotation(-pitch, 3, "X")
            foot_pose = Rf @ self.rest[f"foot.{s}"]
            toe_pose = C.rot_z(fyaw) @ (Matrix.Identity(3) if pinned else Matrix.Rotation(-pitch, 3, "X")) @ self.rest[f"toe.{s}"]
            b[f"toe.{s}"] = (self.rest[f"foot.{s}"].transposed() @ self.rest[f"toe.{s}"]).transposed() @ foot_pose.transposed() @ toe_pose
            self.targets[s].matrix_world = Matrix.Translation(ankle) @ foot_pose.to_4x4()
        # Pelvis height: stand tall, limited by leg reach (the walk's bob), or the kneel.
        hip_rest = self.rig.data.bones["hips"].head_local
        h = self.h_stand
        for s in "LR":
            hip = Vector((pxy.x, pxy.y, 0.0)) + Rz @ Vector((perf.hip_off[s].x, perf.hip_off[s].y, 0.0))
            ankle = feet[s][0]
            horiz = (Vector((hip.x - ankle.x, hip.y - ankle.y))).length
            reach = ankle.z + math.sqrt(max(0.0, (0.992 * perf.leg_len[s]) ** 2 - horiz ** 2)) - perf.hip_off[s].z
            h = min(h, reach)
        down = C.smooth((t - (perf.t_kneel + 0.2)) / 1.25)
        up = C.smooth((t - (perf.t_rise + 0.05)) / 1.15)
        kk = down * (1.0 - up)
        if kk > 0.0:
            # A small dip as the knee takes the weight, and a push before the rise.
            dip = -0.012 * math.sin(math.pi * C.smooth((t - (perf.t_knelt - 0.1)) / 0.45))
            h = h + (self.h_kneel + dip - h) * kk
        if h_override is not None:
            h = h_override
        offset = Vector((pxy.x, pxy.y, h)) - Rz @ hip_rest
        self.rig.pose.bones["root"].location = self.rest["root"].transposed() @ (offset)
        for name, m in b.items():
            pb = self.rig.pose.bones[name]
            pb.rotation_quaternion = m.to_quaternion()
        for s in "LR":
            hip = Vector((pxy.x, pxy.y, h)) + Rz @ perf.hip_off[s]
            fyaw = feet[s][1]
            self.poles[s].location = hip + C.rot_z(fyaw) @ Vector((0.0, -0.9, -0.35))

    def calibrate_poles(self) -> None:
        bl = self.rig.data.bones
        best = {}
        for s in "LR":
            errs = []
            for ang in (-180.0, -135.0, -90.0, -45.0, 0.0, 45.0, 90.0, 135.0):
                self.rig.pose.bones[f"shin.{s}"].constraints["VV_IK"].pole_angle = math.radians(ang)
                ankle = bl[f"foot.{s}"].head_local + Vector((0.0, 0.0, 0.18))
                self.targets[s].matrix_world = Matrix.Translation(ankle) @ self.rest[f"foot.{s}"].to_4x4()
                self.poles[s].location = bl[f"shin.{s}"].head_local + Vector((0.0, -0.8, 0.0))
                bpy.context.view_layer.update()
                knee = self.rig.pose.bones[f"shin.{s}"].head
                hip = self.rig.pose.bones[f"thigh.{s}"].head
                side = abs(knee.x - hip.x)
                errs.append((-(hip.y - knee.y) + 2.0 * side, ang))
            best[s] = min(errs)[1]
            self.rig.pose.bones[f"shin.{s}"].constraints["VV_IK"].pole_angle = math.radians(best[s])
        print("PILOT pole angles", best)

    def solve_kneel_height(self) -> float:
        t = self.perf.t_knelt + 0.6
        lo, hi = 0.25, 0.95
        for _ in range(14):
            mid = 0.5 * (lo + hi)
            self.pose_at(t, h_override=mid)
            bpy.context.view_layer.update()
            knee = self.rig.matrix_world @ self.rig.pose.bones["shin.R"].head
            if knee.z > 0.075:
                hi = mid
            else:
                lo = mid
        print(f"PILOT kneel pelvis height {0.5 * (lo + hi):.3f} m")
        return 0.5 * (lo + hi)

    def record(self, story_frames: Sequence[int]) -> None:
        """Evaluate the IK per story frame. The pilot's meshes and hair are hidden from the
        depsgraph meanwhile; only the armature needs evaluating."""
        t0 = time.time()
        hidden = [o for o in bpy.data.objects if o.type in ("MESH", "CURVES") and (o.parent == self.rig or (o.parent is not None and o.parent.parent == self.rig))]
        for o in hidden:
            o.hide_viewport = True
        for sf in sorted(set(story_frames)):
            self.pose_at(sf / FPS)
            bpy.context.view_layer.update()
            self.records[sf] = {pb.name: pb.matrix.copy() for pb in self.rig.pose.bones}
        for o in hidden:
            o.hide_viewport = False
        print(f"PILOT recorded {len(self.records)} story frames in {time.time() - t0:.1f}s")

    def rot(self, sf: int) -> Dict[str, Matrix]:
        rec = self.records[sf]
        return {n: m.to_3x3().normalized() for n, m in rec.items()}

    def bake(self, screen_to_story: Dict[int, int]) -> None:
        """Plain FK keys from the IK-evaluated records; the constraints and targets go."""
        rig = self.rig
        for s in "LR":
            rig.pose.bones[f"shin.{s}"].constraints.remove(rig.pose.bones[f"shin.{s}"].constraints["VV_IK"])
            rig.pose.bones[f"foot.{s}"].constraints.remove(rig.pose.bones[f"foot.{s}"].constraints["VV_foot"])
            bpy.data.objects.remove(self.targets[s], do_unlink=True)
            bpy.data.objects.remove(self.poles[s], do_unlink=True)
        rig.animation_data_create()
        rig.animation_data.action = bpy.data.actions.new("PILOT_vigil")
        root_rest = rig.data.bones["root"].matrix_local
        prev: Dict[str, Quaternion] = {}
        for f in sorted(screen_to_story):
            pose = self.rot(screen_to_story[f])
            rec = self.records[screen_to_story[f]]
            for name in self.order:
                pb = rig.pose.bones[name]
                q = C.local_basis(self.rest, self.parents, name, pose).to_quaternion()
                if name in prev:
                    q.make_compatible(prev[name])
                prev[name] = q
                pb.rotation_quaternion = q
                pb.keyframe_insert("rotation_quaternion", frame=f)
            loc = root_rest.to_3x3().transposed() @ (rec["root"].to_translation() - root_rest.to_translation())
            rig.pose.bones["root"].location = loc
            rig.pose.bones["root"].keyframe_insert("location", frame=f)
        for fc in E._fcurves(rig.animation_data.action):
            for kp in fc.keyframe_points:
                kp.interpolation = "LINEAR"

    def world_point(self, sf: int, bone: str, tail: bool = False) -> Vector:
        m = self.records[sf][bone]
        if tail:
            return self.rig.matrix_world @ (m @ Vector((0.0, self.rig.data.bones[bone].length, 0.0)))
        return self.rig.matrix_world @ m.to_translation()


# --------------------------------------------------------------------------------------
# The mech: retargeted from the baked pilot, late and sprung
# --------------------------------------------------------------------------------------

MECH_LAG = 3          # frames behind the pilot
MECH_HEAD_LAG = 2     # and the head a little more
CALL_LAG = 6          # with MECH_LAG and the head lag, about a beat at 140 BPM
MECH_RISE = 2.5       # seconds over which the cape-wing lifts in the rise
RISE_LAG = 5          # v2: extra frames late while it pushes up off the knee (its weight)
CALL_BACK = 22.0      # how far behind him the call ends (m; v2: 32)
# v2: the mech kneels on the promontory beyond the breach, in his pose, from an unseen
# arrival during the vigil; it pushes up off its knee with him. Its front (left) foot is
# pinned and its lowest contact (foot, toe or knee) rests on the turf: no sliding, no float.
SHAKE: List[Tuple[float, float]] = []   # (story time, degrees): the mech's knee lift, foot plant, settle
RUMBLE: List[float] = []                # story times the rise rumbles between
# It lands in the elision at the cut from the vigil to the reveal: we hear it (a far thud
# and a ground rumble under the end of the vigil, as he lifts his head) and the reveal
# opens on it kneeling in his pose, its landing dust still drifting.


class Mech:
    def __init__(self, rig, pilot: PilotSolver, perf, anchor: Vector):
        self.rig, self.pilot, self.perf = rig, pilot, perf
        self.rest, self.parents, self.order = C.rest_rots(rig), C.parents_of(rig), C.hierarchy(rig)
        self.anchor = anchor      # world position of its hips when standing
        sf_stand = int(round((perf.t_stood + 0.8) * FPS))
        self.pilot_hips_stand = pilot.world_point(sf_stand, "hips")
        self.t_full = perf.t_stood + (MECH_LAG + RISE_LAG) / FPS + 0.15   # it reaches full height
        self.contacts: Dict[int, Dict[str, Vector]] = {}

    def lag_at(self, t: float) -> int:
        p = self.perf
        rise = C.smooth((t - (p.t_rise - 0.3)) / 0.3) * (1.0 - C.smooth((t - (p.t_stood + 0.4)) / 0.8))
        call = C.smooth((t - (p.t_turn - 0.6)) / 0.5)
        return MECH_LAG + int(round(RISE_LAG * rise)) + int(round(CALL_LAG * call))

    def settle_pose(self, t: float) -> Dict[str, Tuple[float, float, float]]:
        """At full height: a slow overshoot back and a recoil forward through the torso."""
        out: Dict[str, Tuple[float, float, float]] = {}
        # v2: in the call its head and chest tip right back to the Well (more than his do),
        # so the look-up reads on a 28 m silhouette from far off.
        k = C.smooth((t - (self.perf.t_turn + 0.85 + self.lag_at(t) / FPS)) / 0.7)
        if k > 0.0:
            out = {"spine": (-4.0 * k, 0.0, 0.0), "chest": (-8.0 * k, 0.0, 0.0), "neck": (-12.0 * k, 0.0, 0.0), "head": (-16.0 * k, 0.0, 0.0)}
        u = t - self.t_full
        if u <= 0.0:
            return out
        a = math.exp(-u / 0.55) * math.sin(math.tau * u / 1.05)
        for n, v in (("spine", -2.0 * a), ("chest", -3.5 * a), ("neck", 2.0 * a), ("head", 1.5 * a)):
            o = out.get(n, (0.0, 0.0, 0.0))
            out[n] = (o[0] + v, o[1], o[2])
        return out

    def wing_and_lance(self, t: float) -> Dict[str, Tuple[float, float, float]]:
        cape = dict(C.V.WING_CAPE)
        rise = C.smooth((t - (self.perf.t_rise + 0.2)) / MECH_RISE)
        lift = math.sin(math.pi * rise) * 0.8      # air lifts the cape as it surges up
        turn = C.smooth((t - (self.perf.t_turn + 0.3)) / 1.6)
        spread = C.V.WING_SPREAD_OPEN
        pose: Dict[str, Tuple[float, float, float]] = {}
        for name in ("wing_1", "wing_2", "wing_3", "wing_feather_1", "wing_feather_2", "wing_feather_3"):
            a = cape.get(name, (0.0, 0.0, 0.0))
            b = spread.get(name, (0.0, 0.0, 0.0))
            k = 0.22 * lift + 0.28 * turn
            pose[name] = tuple(x + (y - x) * k for x, y in zip(a, b))
        pose["lance"] = (-22.0, 0.0, 0.0)
        return pose

    def poses(self, story_frames: Sequence[int]) -> Dict[int, Dict[str, Tuple[float, float, float]]]:
        G = C.G
        out: Dict[int, Dict] = {}
        prev: Dict[str, Euler] = {}
        targets = []
        for sf in story_frames:
            t = sf / FPS
            # In the call the machine answers a beat behind him (6 frames more).
            lag = self.lag_at(t)
            src = self.pilot.rot(max(min(self.pilot.records), sf - lag))
            src_h = self.pilot.rot(max(min(self.pilot.records), sf - lag - MECH_HEAD_LAG))
            for n in ("neck", "head"):
                src[n] = src_h[n]
            own = {n: C.euler_basis(v) for n, v in self.wing_and_lance(t).items()}
            names = set(MECH_FROM_PILOT) & set(self.rest)
            basis, _ = C.retarget(self.pilot.rest, src, self.rest, self.parents, self.order, names, own)
            pose: Dict[str, Tuple[float, float, float]] = {}
            for name, m in basis.items():
                if name in ("root", "hand_ik.R", "elbow_pole.R"):
                    continue
                e = m.to_euler("YZX", prev[name]) if name in prev else m.to_euler("YZX")
                prev[name] = e
                pose[name] = tuple(math.degrees(a) for a in e)
            for n, v in self.settle_pose(t).items():
                if n in pose:
                    pose[n] = tuple(a + b for a, b in zip(pose[n], v))
            hips_p = self.pilot.world_point(max(min(self.pilot.records), sf - lag), "hips")
            target = self.anchor + Vector((0.0, 0.0, (hips_p.z - self.pilot_hips_stand.z) * C.MECH_SCALE))
            rest_hips = self.rig.data.bones["hips"].head_local
            loc = (target - self.rig.location) / C.MECH_SCALE - rest_hips
            pose["_loc"] = tuple(loc)
            pose["_ik"] = (0.0, 0.0, 0.0)
            targets.append(pose)
        C.S.springs = dict(C.V.SPRINGS)
        sprung = G.simulate_springs(targets, False, 0.8)
        for sf, p in zip(story_frames, sprung):
            out[sf] = p
        self.plant(out, story_frames)
        return out

    # --- contacts: pin the front foot, rest the lowest point on the turf ----------------
    def _measure(self, pose) -> Dict[str, Vector]:
        C.G.apply_pose(pose)
        bpy.context.view_layer.update()
        mw = self.rig.matrix_world
        pb = self.rig.pose.bones
        out = {"hips": mw @ pb["hips"].head}
        for s in "LR":
            out[f"ankle.{s}"] = mw @ pb[f"foot.{s}"].head
            out[f"toe.{s}"] = mw @ pb[f"foot.{s}"].tail
            out[f"knee.{s}"] = mw @ pb[f"shin.{s}"].head
        for n in ("chest", "neck", "upper_arm.L", "upper_arm.R", "forearm.L", "forearm.R", "thigh.L", "thigh.R", "shin.L", "shin.R"):
            out[f"body.{n}"] = mw @ pb[n].tail
        return out

    def plant(self, poses: Dict[int, Dict], frames: Sequence[int]) -> None:
        sc = C.MECH_SCALE
        r = {"ankle": 0.105 * sc, "toe": 0.03 * sc, "knee": 0.075 * sc}
        # How the root's location channel moves the hips in the world (probe it once).
        base = dict(poses[frames[0]])
        h0 = self._measure(base)["hips"]
        J = Matrix.Identity(3)
        for i in range(3):
            p = dict(base)
            l = list(base["_loc"])
            l[i] += 0.1
            p["_loc"] = tuple(l)
            d = (self._measure(p)["hips"] - h0) / 0.1
            for k in range(3):
                J[k][i] = d[k]
        Ji = J.inverted()
        # The front foot: the one that moves least in his performance from kneel to stand.
        m0, m1 = self._measure(poses[frames[0]]), self._measure(poses[frames[-1]])
        hips_move = {s: ((m1[f"ankle.{s}"] - m1["hips"]) - (m0[f"ankle.{s}"] - m0["hips"])).length for s in "LR"}
        front = min(hips_move, key=hips_move.get)
        pin = None
        for sf in frames:
            pose = poses[sf]
            for _ in range(3):
                m = self._measure(pose)
                if pin is None:
                    pin = Vector((self.anchor.x, self.anchor.y)) + (m[f"ankle.{front}"] - m["hips"]).xy
                err = Vector((pin.x - m[f"ankle.{front}"].x, pin.y - m[f"ankle.{front}"].y, 0.0))
                low = min(m[f"{k}.{s}"].z - r[k] - E.ground_h(m[f"{k}.{s}"].x, m[f"{k}.{s}"].y) for k in r for s in "LR")
                err.z = -low
                if err.length < 0.01:
                    break
                d = Ji @ err
                pose["_loc"] = tuple(a + b for a, b in zip(pose["_loc"], d))
            self.contacts[sf] = self._measure(pose)
        self.front = front

    def bake(self, screen_to_story: Dict[int, int], poses: Dict[int, Dict]) -> None:
        G = C.G
        rig = self.rig
        rig.animation_data_create()
        rig.animation_data.action = bpy.data.actions.new("VG_vigil")
        first = min(poses)
        for f in sorted(screen_to_story):
            sf = screen_to_story[f]
            pose = poses.get(sf, poses[first])
            G.apply_pose(pose)
            for pb in rig.pose.bones:
                pb.keyframe_insert("rotation_euler", frame=f)
            rig.pose.bones["root"].keyframe_insert("location", frame=f)
        for fc in E._fcurves(rig.animation_data.action):
            for kp in fc.keyframe_points:
                kp.interpolation = "LINEAR"


# --------------------------------------------------------------------------------------
# Cameras
# --------------------------------------------------------------------------------------


def ease(u: float) -> float:
    return C.smooth(u)


def lerpv(a, b, t) -> Vector:
    return Vector(a).lerp(Vector(b), t)


class Rig:
    """Per-frame facts the cameras frame: the pilot's head and hips, the mech's head."""

    def __init__(self, pilot: PilotSolver, mech_head: Dict[int, Vector], mech_helmet: Dict[int, Vector], mech_eyes: Dict[int, Vector]):
        self.pilot = pilot
        self.mech_head = mech_head
        self.mech_helmet = mech_helmet   # v3: the helmet's centre and the eyes' centre per story frame
        self.mech_eyes = mech_eyes

    def head(self, sf: int) -> Vector:
        return self.pilot.world_point(sf, "head") + Vector((0.0, 0.0, 0.08))

    def hips(self, sf: int) -> Vector:
        return self.pilot.world_point(sf, "hips")

    def foot(self, sf: int, side: str) -> Vector:
        return self.pilot.world_point(sf, f"foot.{side}")


MECH_SCREEN_SHIFT = -0.22   # v2: a little to the sea side of him, so the tree never covers it in the call
MECH_DIST = 25.0            # from the reveal camera: about 5 m beyond the cliff edge
# v2 geography: every camera stays on the land (south) side of the nave, looking north to
# north-east, so the sea, the cliff and the breach are always behind him or screen-left and
# the tree screen-right. The reveal camera is low, south-south-west of him, with the tree
# beside him in frame; the final wide pulls back along the same line.
CAM7_START = C.KNEEL_SPOT + Vector((-1.12, -5.5, 0.32)) if bpy else None
CAM7_END = C.KNEEL_SPOT + Vector((-1.1, -5.4, 0.7)) if bpy else None


def mech_anchor() -> Vector:
    """Place the mech so that, from the reveal camera, it stands to the right of the pilot,
    beyond the cliff, about 40 m out."""
    to_pilot = (C.KNEEL_SPOT - CAM7_END)
    to_pilot.z = 0.0
    ang = math.atan2(to_pilot.y, to_pilot.x) - MECH_SCREEN_SHIFT
    p = CAM7_END + Vector((math.cos(ang), math.sin(ang), 0.0)) * MECH_DIST
    return Vector((p.x, p.y, 0.0))


def shake(t: float) -> Tuple[float, float]:
    """Camera shake (yaw, pitch in degrees) from the mech's weight: a decaying jolt at each
    event and a low tremor while it rises."""
    amp = 0.0
    for t0, deg in SHAKE:
        if t >= t0:
            amp += deg * math.exp(-(t - t0) / 0.32)
        else:
            amp += deg * 0.25 * math.exp((t - t0) / 0.05)
    if len(RUMBLE) == 2:
        amp += 0.07 * C.smooth((t - RUMBLE[0]) / 0.3) * (1.0 - C.smooth((t - RUMBLE[1]) / 0.6))
    yaw = amp * (0.6 * math.sin(t * 71.0) + 0.4 * math.sin(t * 113.0 + 1.3))
    pitch = amp * (0.6 * math.sin(t * 89.0 + 0.7) + 0.4 * math.sin(t * 131.0 + 2.1))
    return yaw, pitch


def shaken(loc: Vector, aim: Vector, t: float) -> Vector:
    yaw, pitch = shake(t)
    d = aim - loc
    dist = d.length
    fwd = d.normalized()
    right = fwd.cross(Vector((0.0, 0.0, 1.0))).normalized()
    up = right.cross(fwd)
    return aim + (right * math.tan(math.radians(yaw)) + up * math.tan(math.radians(pitch))) * dist


# v3 framing parameters (metres from the kneeling spot K unless noted; lenses in mm).
RUIN_CAM0, RUIN_AIM0 = (-33.0, -45.0, 21.0), (-5.0, 3.0, 5.0)     # v2's opening wide
RUIN_CAM1, RUIN_AIM1 = (-5.0, -5.5, 1.7), (1.6, 0.6, 1.9)         # a full shot of him, the tree right
TREE_CAM0, TREE_AIM0 = (-0.35, -1.55, 0.2), (0.05, 0.0, 0.26)     # low on his planted boots
TREE_CAM1, TREE_HEAD, TREE_AIM1 = (0.0, -2.5, 0.5), (0.25, 0.1, 1.7), (1.6, 0.6, 2.9)   # due south: his right profile
VIGIL_AIM0, VIGIL_OFF0, VIGIL_LENS0 = (0.9, 0.2, 0.7), (-2.5, -4.2, 0.3), 35.0   # medium of the kneel, from the SSW
CALL_START_BACK, CALL_START_SIDE = 3.2, -1.2      # v2's worm's-eye behind him
CALL_END_SIDE = -3.0
EYES_FROM = (7.0, -22.0, -7.0)    # from its helmet at the flare: land side, south-east, a little below


def camera_specs(rig: Rig, starts: Dict[str, float], perf, mech_anchor_pt: Vector, vortex_dir: Vector):
    """Shot name -> function(u, sf) -> (location, aim, lens mm, focus point, f-stop).

    v3 is six shots: each camera move does work v2 split over cuts. Every camera stands on
    the land (south) side, so east (the tree) is always screen right and the sea and the
    breach behind him or screen left."""
    K = C.KNEEL_SPOT
    V3 = lambda v: K + Vector(v)
    mech_head_stand = mech_anchor_pt + Vector((0.0, 0.0, 0.85 * C.MECH_SCALE))
    sf_flare = int(round((starts["eyes"]) * FPS))

    def ruin(u, sf):
        # The opening crane, continued: from v2's high wide of the ruin down and in to a
        # full shot of him standing before the tree (it absorbs v2's "approach"). The
        # distance to the target shrinks geometrically, so the push reads at an even rate,
        # and the view swings a little from south-south-west to south-west as it levels off.
        k = ease(u)
        c0, a0, c1, a1 = Vector(RUIN_CAM0), Vector(RUIN_AIM0), V3(RUIN_CAM1), V3(RUIN_AIM1)
        d0, d1 = c0 - a0, c1 - a1
        aim = a0.lerp(a1, k)
        dist = d0.length * (d1.length / d0.length) ** k
        loc = aim + d0.normalized().slerp(d1.normalized(), k) * dist
        return loc, aim, 30.0, rig.head(sf), 11.0 - 6.0 * k

    def tree(u, sf):
        # One move from his planted boots up to him looking up into the tree: it holds on
        # the boots, tilts up his body as his head lifts, follows his look into the canopy,
        # rising and easing back; the trunk stays screen right. He lowers his head to kneel
        # on the cut.
        km = ease((u - 0.04) / 0.62)
        loc = V3(TREE_CAM0).lerp(V3(TREE_CAM1), km)
        a = V3(TREE_AIM0).lerp(V3(TREE_HEAD), ease((u - 0.04) / 0.34))
        aim = a.lerp(V3(TREE_AIM1), ease((u - 0.28) / 0.42))
        lens = 30.0 + (20.0 - 30.0) * km
        focus = V3((0.0, 0.0, 0.15)).lerp(rig.head(sf), ease((u - 0.1) / 0.3))
        return loc, aim, lens, focus, 2.8 + 2.8 * km

    def vigil(u, sf):
        # The kneel in a medium from the land side (the trunk at the right edge, the breach
        # behind him); once he is down, a slow push in, arcing round to v2's close-up of his
        # right profile: head bowed, eyes closed, then lifting at the far thud.
        h = rig.head(sf) + Vector((0.06, 0.0, -0.12))
        a0 = V3(VIGIL_AIM0)
        d0 = Vector(VIGIL_OFF0)
        d1 = Vector((-0.1, -1.0, -0.12)).normalized() * (1.5 - 0.22 * ease(u))
        a1 = h + Vector((0.0, 0.0, 0.02))
        k = ease((u - 0.14) / 0.66)
        aim = a0.lerp(a1, k)
        loc = aim + d0.normalized().slerp(d1.normalized(), k) * (d0.length * (d1.length / d0.length) ** k)
        lens = VIGIL_LENS0 * (85.0 / VIGIL_LENS0) ** k
        focus = (rig.hips(sf) + Vector((0.0, 0.0, 0.4))).lerp(h, k)
        return loc, aim, lens, focus, 5.6 * (2.2 / 5.6) ** k

    def mirror(u, sf):
        # v2's reveal: low beside the tree, five and a half metres off him; it rises and
        # tilts up as they stand and arcs 2.4 m to screen left so the standing machine clears
        # the breach's right pier and the tree. v3: the rise comes 5 frames sooner (the
        # reveal opens later in the story), so the move's windows open 0.06 sooner; and at
        # full height it tilts on up and pushes in to its head as it settles, into the eyes.
        loc = CAM7_START.lerp(CAM7_END, ease((u - 0.04) / 0.8))
        h = rig.head(sf)
        d = (K - CAM7_END)
        d.z = 0.0
        d.normalize()
        arc = ease((u - 0.24) / 0.6)
        side = Vector((-d.y, d.x, 0.0))
        loc = loc + side * 2.4 * arc
        tilt = math.radians(14.0 + 10.0 * ease((u - 0.04) / 0.75))
        to_m = (mech_anchor_pt - loc)
        to_m.z = 0.0
        to_m.normalize()
        fx = d.lerp(to_m, 0.25 + 0.3 * arc).normalized()
        fwd = Vector((fx.x * math.cos(tilt), fx.y * math.cos(tilt), math.sin(tilt)))
        kh = ease((u - 0.70) / 0.30)
        lens = 16.0
        focus = h
        if kh > 0.0:
            head = rig.mech_helmet.get(sf, mech_head_stand) + Vector((0.0, 0.0, -1.2))
            fwd = fwd.slerp((head - loc).normalized(), kh)
            lens = 16.0 * (34.0 / 16.0) ** kh
            focus = h.lerp(head, kh)
        aim = loc + fwd * 10.0
        return loc, shaken(loc, aim, sf / FPS), lens, focus, 8.0

    eyes_cam = [None]

    def eyes(u, sf):
        # v3: a close-up of its helmet from its right front, at its own eye height, from the
        # land side (south-east): clear of the lance, the eyes flare on the swell.
        if eyes_cam[0] is None:
            eyes_cam[0] = rig.mech_helmet.get(sf_flare, mech_head_stand) + Vector(EYES_FROM)
        e = rig.mech_eyes.get(sf, mech_head_stand)
        hm = rig.mech_helmet.get(sf, mech_head_stand)
        aim = hm.lerp(e, 0.5) + Vector((0.0, 0.0, -0.9))
        return eyes_cam[0], aim, 85.0 + 10.0 * ease(u), e, 5.6

    def call(u, sf):
        # A worm's-eye behind his left shoulder holds while he turns and looks up at the
        # Well and the machine follows; then a slow pull back, low and wide, so the mech in
        # the breach dwarfs him and the ruin, and the Well hangs above them, sea side (left).
        # v3: the pull back starts as he turns and eases out over the whole shot (v2 flew
        # 29 m in 1.4 s), and ends nearer.
        h = rig.head(sf)
        back = (CAM7_END - K)
        back.z = 0.0
        back.normalize()
        side = Vector((1.0, 0.0, 0.0))
        kh = ease((u - 0.12) / 0.83)
        dist = CALL_START_BACK * (CALL_BACK / CALL_START_BACK) ** kh
        loc = K + back * dist + side * (CALL_START_SIDE + (CALL_END_SIDE - CALL_START_SIDE) * kh)
        loc.z = E.ground_h(loc.x, loc.y) + 0.45 + 2.05 * kh
        # Worm's-eye first: his head and the machine's both against the sky as they look up.
        to_pilot = (K - loc)
        to_pilot.z = 0.0
        yaw = math.atan2(to_pilot.y, to_pilot.x) + math.radians(8.0) * kh
        el = math.radians(29.0 + (14.0 - 29.0) * ease((u - 0.25) / 0.65))
        aim = loc + Vector((math.cos(yaw) * math.cos(el), math.sin(yaw) * math.cos(el), math.sin(el))) * 30.0
        lens = 18.0 + (16.0 - 18.0) * kh
        return loc, aim, lens, h, 11.0

    return {"ruin": ruin, "tree": tree, "vigil": vigil, "mirror": mirror, "eyes": eyes, "call": call}


def camera_ground_points(perf) -> List[Vector]:
    """Where the cameras stand, so nothing is placed on top of them."""
    K = C.KNEEL_SPOT
    back = (CAM7_END - K)
    back.z = 0.0
    back.normalize()
    pts = [CAM7_START, CAM7_END, K + Vector((-1.0, -2.8, 0.0)), K + back * 3.6 + Vector((-1.4, 0.0, 0.0)), K + back * 24.0 + Vector((-1.5, 0.0, 0.0)),
           Vector((-11.0, -1.2, 0.0)), Vector((-9.6, -0.9, 0.0)), K + Vector((-0.75, -0.65, 0.0))]
    for t in [x * 0.5 for x in range(0, 60)]:
        p, _ = perf.path.at(perf.s_at(t))
        pts.append(p + Vector((-1.2, -2.3, 0.0)))
    return pts


def build_cameras(specs, ranges, screen_to_story):
    sc = bpy.context.scene
    coll = bpy.data.collections.new("Cameras")
    sc.collection.children.link(coll)
    cams = {}
    for name, f0, f1 in ranges:
        data = bpy.data.cameras.new(f"CAM_{name}")
        data.sensor_width = 36.0
        data.sensor_fit = "HORIZONTAL"
        data.clip_start = 0.05
        data.clip_end = 4000.0
        data.dof.use_dof = True
        cam = bpy.data.objects.new(f"CAM_{name}", data)
        coll.objects.link(cam)
        # crc32, not hash(): Blender's Python salts str hashes per run, so hash() gave every run
        # (and every job of a split final) a slightly different handheld drift.
        drift = random.Random(zlib.crc32(name.encode()) & 0xFFFF)
        ph = drift.uniform(0, 6.0)
        for f in range(f0, f1 + 1):
            u = (f - f0) / max(1, f1 - f0)
            sf = screen_to_story[f]
            loc, aim, lens, focus, fstop = specs[name](u, sf)
            # Handheld breath, barely there, so no move feels mechanical.
            j = 0.006 if name in ("vigil", "eyes") else 0.003
            loc = Vector(loc) + Vector((j * math.sin(f * 0.13 + ph), j * 0.6 * math.sin(f * 0.087 + ph * 2), j * math.sin(f * 0.071 + ph * 3)))
            d = Vector(aim) - loc
            cam.location = loc
            cam.rotation_euler = d.to_track_quat("-Z", "Y").to_euler()
            data.lens = lens
            data.dof.focus_distance = max(0.2, (Vector(focus) - loc).dot(d.normalized()))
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
    ee.taa_render_samples = samples or 16
    ee.use_shadows = True
    ee.shadow_ray_count = 1
    ee.shadow_step_count = 6
    ee.use_raytracing = False
    sc.render.use_motion_blur = False
    sc.view_settings.view_transform = "AgX"
    for look_name in ("AgX - Medium High Contrast", "Medium High Contrast"):
        try:
            sc.view_settings.look = look_name
            break
        except TypeError:
            continue
    sc.view_settings.exposure = 0.0
    sc.render.film_transparent = False
    vl = sc.view_layers[0]
    vl.use_pass_mist = True
    w = sc.world
    w.mist_settings.start = 40.0
    w.mist_settings.depth = 1800.0
    w.mist_settings.falloff = "LINEAR"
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
    """Aerial haze from the mist pass (not on the sky itself), a soft bloom, a gentle
    vignette and fine grain."""
    sc = bpy.context.scene
    tree = bpy.data.node_groups.new("VV_comp", "CompositorNodeTree")
    sc.compositing_node_group = tree
    tree.interface.new_socket("Image", in_out="OUTPUT", socket_type="NodeSocketColor")
    nb = E.NB(tree)
    rl = nb.node("CompositorNodeRLayers")
    out = nb.node("NodeGroupOutput")
    image = rl.outputs["Image"]
    glare = nb.node("CompositorNodeGlare")
    glare.inputs["Type"].default_value = "Bloom"
    glare.inputs["Quality"].default_value = "Medium"
    glare.inputs["Threshold"].default_value = 1.4
    glare.inputs["Strength"].default_value = 0.25
    glare.inputs["Size"].default_value = 0.55
    nb.link(image, glare.inputs["Image"])
    image = glare.outputs[0]
    mask = nb.node("CompositorNodeEllipseMask")
    mask.inputs["Size"].default_value = (0.95, 0.85)
    blur = nb.node("CompositorNodeBlur")
    blur.inputs["Size"].default_value = (200, 200)
    nb.link(mask.outputs[0], blur.inputs["Image"])
    vig = nb.maprange(blur.outputs[0], 0.0, 1.0, 0.78, 1.0)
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
    grain = nb.mix(0.06, (0.5, 0.5, 0.5, 1.0), move.outputs[0])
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
    for block in (bpy.data.meshes, bpy.data.materials, bpy.data.armatures, bpy.data.cameras, bpy.data.lights, bpy.data.actions, bpy.data.curves):
        for b in list(block):
            block.remove(b)


def key_expressions(rig, perf, s2s: Dict[int, int]) -> None:
    """Face shape keys through the contract API, when the pilot has them: the eyes lower in
    the vigil and open as he rises; an unhurried blink in the close-up."""
    try:
        import gw_pilots as P
    except ImportError:
        return
    have = set(P.list_exprs(rig))
    if "expr_contemplative" not in have:
        return

    def level(t: float) -> float:
        down = C.smooth((t - (perf.t_knelt - 0.2)) / 1.0)
        up = C.smooth((t - (perf.t_rise - 0.3)) / 0.5)
        return 1.0 * down * (1.0 - up)

    for f in range(1, TOTAL + 1, 2):
        P.set_expr(rig, "contemplative", level(s2s[f] / FPS), frame=f)
    if "expr_blink" in have:
        vig0 = shot_ranges()[shot_index("vigil")][1] + 84   # v3: once the push reaches his face
        for f, v in ((1, 0.0), (vig0, 0.0), (vig0 + 3, 1.0), (vig0 + 7, 0.0)):
            P.set_expr(rig, "blink", v, frame=f)


SUBSURF_LEVELS: Dict[Tuple[str, str], int] = {}   # the pilot's own render levels, for Cycles


def build_scene(res=None, samples=None, light: bool = False) -> Dict[str, object]:
    t0 = time.time()
    C.load_vanguard_module()
    clear()
    sc = bpy.context.scene
    cast = bpy.data.collections.new("Cast")
    env = bpy.data.collections.new("Environment")
    sc.collection.children.link(cast)
    sc.collection.children.link(env)

    # 1. The pilot and his performance (IK evaluated per story frame, baked to FK).
    pilot_rig, pilot_source = C.load_pilot(cast)
    perf = C.Performance(pilot_rig)
    mech_rig = C.build_mech(cast)
    vrest, vparents, vorder = C.rest_rots(mech_rig), C.parents_of(mech_rig), C.hierarchy(mech_rig)
    solver = PilotSolver(pilot_rig, perf, vrest, vparents, vorder)
    ranges = shot_ranges()
    starts = story_starts(perf)
    screen_to_story: Dict[int, int] = {}
    for name, f0, f1 in ranges:
        s0 = int(round(starts[name] * FPS))
        for f in range(f0, f1 + 1):
            screen_to_story[f] = s0 + (f - f0)
    f_arrive = ranges[shot_index("mirror")][1]                    # the first frame of the reveal
    # The mech's springs and contact solve start where v2's did (story time), so its
    # performance is v2's frame for frame; it stays hidden until the reveal.
    sf_mech0 = min(screen_to_story[f_arrive], int(round((perf.t_rise - 0.5) * FPS))) - 2
    sf_last = screen_to_story[TOTAL]
    mech_frames = list(range(sf_mech0, sf_last + 1))
    stand_sf = int(round((perf.t_stood + 0.8) * FPS))
    need = set(screen_to_story.values()) | set(range(sf_mech0 - MECH_LAG - MECH_HEAD_LAG - CALL_LAG - 2, sf_last + 1)) | {stand_sf}
    solver.record(sorted(need))
    solver.bake(screen_to_story)
    key_expressions(pilot_rig, perf, screen_to_story)

    # 2. The mech: placed from the reveal camera, retargeted from the pilot, baked.
    anchor = mech_anchor()
    E.MECH_PAD = (anchor.x, anchor.y, 10.0)
    anchor.z = E.ground_h(anchor.x, anchor.y) + 0.97 * C.MECH_SCALE
    mech_rig.location = anchor - mech_rig.data.bones["hips"].head_local * C.MECH_SCALE
    mech = Mech(mech_rig, solver, perf, anchor)
    mposes = mech.poses(mech_frames)
    # Unseen until it lands during the vigil.
    for o in [mech_rig] + list(C.S.parts):
        for f, hidden in ((1, True), (f_arrive, False)):
            o.hide_render = o.hide_viewport = hidden
            o.keyframe_insert("hide_render", frame=f)
            o.keyframe_insert("hide_viewport", frame=f)
    mech.bake(screen_to_story, mposes)
    mech_head, mech_helmet, mech_eyes = {}, {}, {}
    helmet = [o for o in C.S.parts if o.name == "helmet"]
    eye_parts = [o for o in C.S.parts if o.name in ("eye.L", "eye.R")]

    def bbox_centre(objs):
        pts = [o.matrix_world @ Vector(c) for o in objs for c in o.bound_box]
        return sum(pts, Vector()) / len(pts)

    for sf in mech_frames:
        C.G.apply_pose(mposes[sf])
        bpy.context.view_layer.update()
        mech_head[sf] = mech_rig.matrix_world @ mech_rig.pose.bones["head"].head + Vector((0.0, 0.0, 0.9))
        if helmet and eye_parts:
            mech_helmet[sf] = bbox_centre(helmet)
            mech_eyes[sf] = bbox_centre(eye_parts)
    print(f"MECH anchor {tuple(round(v, 2) for v in anchor)}, front foot {mech.front}")
    # Its weight: grit, clods and dust from the knee, the foot and the settle; camera shake.
    s2f = {sf: f for f, sf in screen_to_story.items() if f >= f_arrive}
    ev = X.find_events(mech, s2f, perf.t_rise)
    print(f"FX events lift {ev['lift']} plant {ev['plant']} full {ev['full']}")
    X.build(env, mech, s2f, ev, None)
    SHAKE[:] = [(ev["lift_sf"] / FPS, 0.55), (ev["plant_sf"] / FPS, 0.35), (ev["full_sf"] / FPS, 0.3)]
    RUMBLE[:] = [perf.t_rise, ev["full_sf"] / FPS]
    info_events = ev
    eye = bpy.data.materials.get("VG_cine_eye")
    if eye is not None:
        st = eye.node_tree.nodes["Emission"].inputs["Strength"]
        base = st.default_value
        for f, k in ((1, 1.0), (F_SWELL - 3, 1.0), (F_SWELL + 1, 2.8), (F_SWELL + 14, 1.6), (TOTAL, 1.4)):
            st.default_value = base * k
            st.keyframe_insert("default_value", frame=f)

    # 3. Gaze for the call: the pilot's final head direction (canonical front axis).
    sf_gaze = screen_to_story[TOTAL] - 6
    hm = solver.records[sf_gaze]["head"].to_3x3().normalized()
    front_axis = solver.rest["head"].transposed() @ Vector((0.0, -1.0, 0.0))
    gaze = (hm @ front_axis).normalized()
    print(f"GAZE {tuple(round(v, 3) for v in gaze)}")

    # 4. Environment. Keep-out zones protect the action from roots and rubble.
    to_mech = anchor - CAM7_END
    to_mech.z = 0.0
    k = (E.NAVE_Y1 - CAM7_END.y) / to_mech.y
    bx = CAM7_END.x + to_mech.x * k
    breach = (bx - 4.2, bx + 5.0)
    kb = C.KNEEL_SPOT + C.local((0.0, 0.3, 0.0))
    keep = [(kb.x, kb.y, 1.05), (CAM7_END.x, CAM7_END.y, 0.6), (CAM7_START.x, CAM7_START.y, 0.6), (-1.2, 3.4, 0.5), (anchor.x, anchor.y, 13.0)]
    for i in range(1, 6):   # a clear sightline from the reveal camera to him
        q = CAM7_END.lerp(C.KNEEL_SPOT, i / 6)
        keep.append((q.x, q.y, 0.45))
    for t in [x * 0.5 for x in range(0, 60)]:
        p, _ = perf.path.at(perf.s_at(t))
        if p.x > -12.0:
            keep.append((p.x, p.y, 0.55))
    mats = {"stone": E.stone_material(), "ground": E.ground_material(), "cliff": E.cliff_material(), "sea": E.sea_material(),
            "bark": E.bark_material(), "leaf": E.leaf_material(), "grass": E.grass_material()}
    abbey = E.build_abbey(env, mats["stone"], breach, keep)
    E.build_ground(env, mats["ground"])
    E.build_cliff(env, mats["cliff"])
    E.build_sea(env, mats["sea"], TOTAL)
    E.build_tree(env, mats["bark"], mats["leaf"], keep, TOTAL)
    cam_keep = [(K_.x, K_.y, 2.5) for K_ in camera_ground_points(perf)]
    E.build_surroundings(env, mats["stone"], mats["cliff"], keep + cam_keep)
    path_pts = [perf.path.at(perf.s_at(t))[0] for t in [x * 0.4 for x in range(0, 70)]]
    hot = path_pts + [C.KNEEL_SPOT, Vector((-1.2, 3.4, 0)), Vector((CAM7_END.x, CAM7_END.y, 0)), Vector((bx, 6.0, 0)), Vector((bx, 9.0, 0)), Vector((bx - 2.0, 11.0, 0))]

    def density(x: float, y: float) -> float:
        d = min(math.hypot(x - p.x, y - p.y) for p in hot)
        near = 1.0 - C.smooth((d - 1.5) / 7.0)
        m = E.grass_mask(x, y)
        return m * (14.0 + 150.0 * near)

    if not light:
        # v3: the lens path of the low move up from his boots (fixed in the world).
        E.GRASS_CLEAR[:] = []
        for p0, p1 in (((-0.35, -1.55), (0.0, -2.5)), ((-0.5, -1.55), (-0.9, -2.5))):
            a, b = C.KNEEL_SPOT + Vector((*p0, 0.0)), C.KNEEL_SPOT + Vector((*p1, 0.0))
            E.GRASS_CLEAR.append((a.x, a.y, b.x, b.y, 0.45))
        E.build_grass(env, mats["grass"], density, TOTAL)
    world = E.build_world(1.0)
    sun = E.build_sun(env, 4.2)
    # The Well opens where they end up looking: high in the sky over the sea (their final
    # eyeline, kept on the sea side of north and at least 28 degrees up).
    g_az = math.atan2(gaze.y, gaze.x)
    g_az = min(max(g_az, math.radians(95.0)), math.radians(108.0))
    g_el = max(math.radians(30.0), min(math.radians(40.0), math.asin(max(-1.0, min(1.0, gaze.z)))))
    vdir = Vector((math.cos(g_el) * math.cos(g_az), math.cos(g_el) * math.sin(g_az), math.sin(g_el)))
    vortex, vmat = E.build_vortex(env, vdir, distance=1400.0, size=1000.0)
    lv = vmat.node_tree.nodes["level"].outputs[0]
    sp = vmat.node_tree.nodes["spin"].outputs[0]
    f_call = ranges[shot_index("call")][1]
    for f, v in ((1, 0.12), (f_arrive, 0.16), (F_SWELL, 0.3), (f_call + 6, 0.35), (f_call + 30, 2.4), (TOTAL, 3.8)):
        lv.default_value = v
        lv.keyframe_insert("default_value", frame=f)
    for f, v in ((1, 0.0), (TOTAL, -1.6)):
        sp.default_value = v
        sp.keyframe_insert("default_value", frame=f)
    vortex.hide_render = False

    # 5. Cameras, a soft bounce for the faces, render settings.
    rigfacts = Rig(solver, mech_head, mech_helmet, mech_eyes)
    specs = camera_specs(rigfacts, starts, perf, anchor, vdir)
    cams = build_cameras(specs, ranges, screen_to_story)
    bounce = bpy.data.lights.new("VV_bounce", "AREA")
    bounce.energy = 60.0
    bounce.size = 3.0
    bounce.color = (1.0, 0.92, 0.82)
    bounce.use_shadow = False
    bo = bpy.data.objects.new("VV_bounce", bounce)
    env.objects.link(bo)
    bo.location = C.KNEEL_SPOT + Vector((0.6, -2.2, 0.15))
    bo.rotation_euler = (C.KNEEL_SPOT + Vector((0.0, 0.3, 1.2)) - bo.location).to_track_quat("-Z", "Y").to_euler()
    setup_render(res, samples)
    # Render-time subdivision on the real pilot's boots and collar costs about 4 s an EEVEE
    # frame (even at one level). The animatic turns it off; Cycles stills restore it (see
    # render_cycles_stills).
    for o in bpy.data.objects:
        if o.name.startswith("PILOT_") and o.type == "MESH":
            for m in o.modifiers:
                if m.type == "SUBSURF":
                    SUBSURF_LEVELS[(o.name, m.name)] = m.render_levels
                    m.render_levels = 0
    print(f"BUILD {time.time() - t0:.1f}s  pilot={pilot_source}")
    return {"perf": perf, "pilot": solver, "mech": mech, "mech_head": mech_head, "cams": cams, "ranges": ranges, "s2s": screen_to_story,
            "abbey": abbey, "anchor": anchor, "pilot_source": pilot_source, "gaze": gaze, "vortex": vortex, "events": info_events, "f_arrive": f_arrive}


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


def layout_frames(ranges) -> List[int]:
    return [f0 + int((f1 - f0) * 0.6) for _, f0, f1 in ranges]


def check(scene_info, out: Path) -> Dict[str, object]:
    """Is the mech hidden before he stands? (ray casts from each camera to a sample of the
    mech's surface); and does the pilot clip the tree, rubble or himself at key frames?"""
    import json
    from mathutils.bvhtree import BVHTree

    sc = bpy.context.scene
    dg = bpy.context.evaluated_depsgraph_get()
    mech_parts = [o for o in C.S.parts if o.type == "MESH"]
    mech_names = {o.name for o in mech_parts}
    perf = scene_info["perf"]
    ranges = scene_info["ranges"]
    s2s = scene_info["s2s"]
    # v2: it kneels in view from the first frame of the reveal (shot 7) and rises with him,
    # so the test is now: never seen in shots 1-6 (it lands, unseen, during the vigil).
    f_reveal = next(a for nm, a, b in ranges if nm == "mirror")
    report: Dict[str, object] = {"mech_visible_before_stand": {}}
    for f in range(1, TOTAL + 1, 3):
        if f >= f_reveal:
            break
        sc.frame_set(f)
        dg = bpy.context.evaluated_depsgraph_get()
        cam = sc.camera
        cm = cam.matrix_world
        origin = cm.to_translation()
        from bpy_extras.object_utils import world_to_camera_view

        visible = 0
        samples = 0
        for o in mech_parts:
            if o.hide_render:
                continue
            ev = o.evaluated_get(dg)
            me = ev.to_mesh()
            step = max(1, len(me.vertices) // 40)
            for vi in range(0, len(me.vertices), step):
                p = ev.matrix_world @ me.vertices[vi].co
                ndc = world_to_camera_view(sc, cam, p)
                if not (0.0 <= ndc.x <= 1.0 and 0.0 <= ndc.y <= 1.0 and ndc.z > 0):
                    continue
                samples += 1
                d = p - origin
                hit, loc, nrm, idx, obj, mat = sc.ray_cast(dg, origin, d.normalized(), distance=d.length - 0.3)
                if not hit or (obj is not None and obj.name in mech_names):
                    visible += 1
            ev.to_mesh_clear()
        if visible:
            report["mech_visible_before_stand"][f] = {"camera": cam.name, "visible_samples": visible, "in_frame_samples": samples}
    # Pilot clipping against the tree, rubble, walls and ground at key frames.
    pilot_objs = [o for o in scene_info["pilot"].rig.children if o.type == "MESH"]
    env_names = ("VV_tree", "VV_rubble", "VV_walls", "VV_masonry")
    keyframes = layout_frames(ranges) + [f1 for _, _, f1 in ranges]
    clip: Dict[str, Dict[str, int]] = {}
    for f in sorted(set(keyframes)):
        sc.frame_set(f)
        dg = bpy.context.evaluated_depsgraph_get()

        def tree_of(objs):
            verts, polys = [], []
            for o in objs:
                ev = o.evaluated_get(dg)
                me = ev.to_mesh()
                base = len(verts)
                verts.extend(ev.matrix_world @ v.co for v in me.vertices)
                polys.extend(tuple(base + i for i in p.vertices) for p in me.polygons)
                ev.to_mesh_clear()
            return BVHTree.FromPolygons(verts, polys) if polys else None

        pt = tree_of(pilot_objs)
        row = {}
        for n in env_names:
            o = bpy.data.objects.get(n)
            if o is None or pt is None:
                continue
            et = tree_of([o])
            if et is not None:
                c = len(pt.overlap(et))
                if c:
                    row[n] = c
        # Below-ground: any pilot vertex under the floor (z < -0.02) inside the nave.
        under = 0
        for o in pilot_objs:
            ev = o.evaluated_get(dg)
            me = ev.to_mesh()
            under += sum(1 for v in me.vertices if (ev.matrix_world @ v.co).z < -0.02)
            ev.to_mesh_clear()
        if under:
            row["below_floor_verts"] = under
        if row:
            clip[str(f)] = row
    report["pilot_overlaps"] = clip
    report["geography"] = geography(scene_info)
    # Feet: the lowest boot point per frame while he is on screen walking or kneeling.
    boots = [o for o in pilot_objs if "boot" in o.name] or pilot_objs
    low = {}
    for f in range(1, TOTAL + 1, 2):
        sc.frame_set(f)
        dg = bpy.context.evaluated_depsgraph_get()
        z = 9.0
        for o in boots:
            ev = o.evaluated_get(dg)
            me = ev.to_mesh()
            z = min(z, min((ev.matrix_world @ v.co).z for v in me.vertices))
            ev.to_mesh_clear()
        if z < -0.015:
            low[f] = round(z, 3)
    report["boot_below_floor"] = low
    out.mkdir(parents=True, exist_ok=True)
    (out / "check.json").write_text(json.dumps(report, indent=2) + "\n")
    print("CHECK", json.dumps({k: v for k, v in report.items() if k != "geography"}))
    geo = report["geography"]
    for name, rows in geo.items():
        if name in ("cuts", "all_pass"):
            continue
        for r in rows:
            print(f"GEO {name:7s} f{r['frame']:4d} {'ok  ' if r['pass'] else 'FAIL'} " + " ".join(f"{k}={v}" for k, v in r["screen_x"].items()) + (f"  failed={r['failed']}" if r["failed"] else ""))
    for c in geo["cuts"]:
        print(f"CUT {c['cut']:18s} f{c['frame']} {'ok  ' if c['pass'] else 'FAIL'} " + " ".join(f"{m}:{v['out']}->{v['in']}" for m, v in c["checks"].items()))
    print("GEO all_pass", geo["all_pass"])
    return report


def geography(info) -> Dict[str, object]:
    """The 180-degree rule and the place's screen geography, checked. For every shot's
    first, middle and last frame, project the sea, the breach, the tree, his head, the
    mech's helmet (from the reveal on) and the Well to the screen (x and y from -1 to 1
    across the frame; off-screen values kept; None behind the lens) and require:

      * the camera stands on the land side (south of the nave's centre line) and east
        reads screen right (its right vector points east);
      * the tree right of him and the breach left of the tree (v2), the tree never left of
        frame centre wherever it is ahead of the lens, and the breach never right of him;
      * the sea left of him or behind him (v2), wherever he is in or near frame;
      * the mech left of the tree (clear of it, on the sea side) wherever both are in view;
      * the Well on the sea side: left of him or above him, and never in the right half of
        the frame.

    v3 adds the cut table: across every cut, the tree and the breach keep their sides, and
    where the same landmark is in view on both sides of the cut its screen x moves less
    than 0.9 (most of a half frame)."""
    sc = bpy.context.scene
    bx0, bx1 = info["abbey"].breach
    marks = {"sea": Vector((C.KNEEL_SPOT.x, 400.0, E.SEA_Z)), "breach": Vector(((bx0 + bx1) / 2, E.NAVE_Y1 + 0.6, 3.0)), "tree": E.TREE_C + Vector((0.0, 0.0, 3.0)),
             "well": info["vortex"].matrix_world.translation.copy()}
    f_reveal = info["f_arrive"]
    helmet = [o for o in C.S.parts if o.name == "helmet"]
    near = lambda v: v is not None and abs(v[0]) <= 1.3 and abs(v[1]) <= 1.3
    inview = lambda v: v is not None and abs(v[0]) <= 1.0 and abs(v[1]) <= 1.0
    result: Dict[str, object] = {}
    ends: Dict[str, Tuple[Dict, Dict]] = {}
    ok_all = True
    for name, f0, f1 in info["ranges"]:
        rows = []
        for f in (f0, (f0 + f1) // 2, f1):
            sc.frame_set(f)
            cam = sc.camera
            mw = cam.matrix_world
            inv = mw.inverted()
            pts = dict(marks)
            # His head: the part every shot of him frames (the hips leave the close-ups).
            pts["pilot"] = info["pilot"].rig.matrix_world @ info["pilot"].rig.pose.bones["head"].head
            if f >= f_reveal and helmet:
                hb = [helmet[0].matrix_world @ Vector(c) for c in helmet[0].bound_box]
                pts["mech"] = sum(hb, Vector()) / len(hb)
            tan_x = (cam.data.sensor_width / 2.0) / cam.data.lens
            tan_y = tan_x * sc.render.resolution_y / sc.render.resolution_x
            xy = {}
            for k, p in pts.items():
                q = inv @ p
                xy[k] = None if q.z >= -0.01 else (round((q.x / -q.z) / tan_x, 3), round((q.y / -q.z) / tan_y, 3))
            x = {k: (v[0] if v is not None else None) for k, v in xy.items()}
            right = mw.to_3x3() @ Vector((1.0, 0.0, 0.0))
            loc = mw.translation
            rules = [("camera on the land side", loc.y < 0.0), ("east is screen right", right.x > 0.3)]
            if x["tree"] is not None and x["pilot"] is not None:
                rules.append(("tree right of pilot", x["tree"] > x["pilot"]))
            if x["tree"] is not None:
                rules.append(("tree never left of centre", x["tree"] > 0.0))
            if x["breach"] is not None and x["tree"] is not None:
                rules.append(("breach left of tree", x["breach"] < x["tree"]))
            if x["breach"] is not None and near(xy["pilot"]):
                rules.append(("breach behind or left of pilot", x["breach"] <= x["pilot"] + 0.35))
            if x["sea"] is not None and near(xy["pilot"]):
                rules.append(("sea left of or behind pilot", x["sea"] <= x["pilot"] + 0.25))
            if inview(xy.get("mech")) and x["tree"] is not None and abs(x["tree"]) < 1.6:
                rules.append(("mech left of tree", x["mech"] < x["tree"]))
            if x["well"] is not None and abs(x["well"]) < 1.6:
                if near(xy["pilot"]):
                    rules.append(("the Well on the sea side (left of or above him)", x["well"] <= x["pilot"] + 0.25))
                if inview(xy["well"]):
                    rules.append(("the Well not in the right half", x["well"] <= 0.25))
            ok = all(r[1] for r in rules)
            ok_all = ok_all and ok
            rows.append({"frame": f, "screen_x": x, "screen_y": {k: (v[1] if v is not None else None) for k, v in xy.items()},
                         "in_view": sorted(k for k, v in xy.items() if inview(v)), "pass": ok, "failed": [r[0] for r in rules if not r[1]]})
        result[name] = rows
        ends[name] = (rows[0], rows[-1])
    # Across each cut: the outgoing shot's last frame against the incoming shot's first.
    cuts = []
    names = [n for n, _, _ in info["ranges"]]
    for a, b in zip(names, names[1:]):
        out_, in_ = ends[a][1], ends[b][0]
        row = {"cut": f"{a} -> {b}", "frame": in_["frame"], "checks": {}}
        for mark in ("tree", "breach", "pilot", "mech"):
            xa, xb = out_["screen_x"].get(mark), in_["screen_x"].get(mark)
            va, vb = mark in out_["in_view"], mark in in_["in_view"]
            row["checks"][mark] = {"out": xa, "in": xb, "in_view": [va, vb], "dx": round(xb - xa, 3) if (va and vb) else None}
        ok = True
        t = row["checks"]["tree"]
        if t["out"] is not None and t["in"] is not None:
            ok = ok and (t["out"] > 0.0) == (t["in"] > 0.0)
        for mark in ("tree", "breach", "mech"):
            dx = row["checks"][mark]["dx"]
            if dx is not None:
                ok = ok and abs(dx) < 0.9
        row["pass"] = ok
        ok_all = ok_all and ok
        cuts.append(row)
    result["cuts"] = cuts
    result["all_pass"] = ok_all
    return result


CYCLES_STILLS = (("ruin_wide", "ruin", 0.3), ("vigil_closeup", "vigil", 0.9), ("mirror_reveal", "mirror", 0.6))


def setup_cycles(samples: Optional[int]) -> None:
    """The look frames' settings, also used for the Cycles final (--cycles-final --frames)."""
    sc = bpy.context.scene
    sc.render.engine = "CYCLES"
    for o in bpy.data.objects:
        for m in o.modifiers:
            if m.type == "SUBSURF" and (o.name, m.name) in SUBSURF_LEVELS:
                m.render_levels = SUBSURF_LEVELS[(o.name, m.name)]
    cy = sc.cycles
    cy.samples = samples or 96
    cy.use_adaptive_sampling = True
    cy.adaptive_threshold = 0.02
    cy.use_denoising = True
    cy.max_bounces = 6
    cy.diffuse_bounces = 3
    cy.glossy_bounces = 3
    cy.transmission_bounces = 4
    # The dust is dozens of overlapping alpha-blended puffs (two surfaces each): at 16, rays through
    # the knee-lift and foot-plant clouds ran out of transparent bounces and went black, so the dust
    # rendered as a dark opaque mound (v3 final, frames 345-460). 128 matches the layout's soft puffs.
    cy.transparent_max_bounces = 128
    cy.caustics_reflective = cy.caustics_refractive = False
    sc.render.resolution_x, sc.render.resolution_y = 1920, 1080
    sc.render.resolution_percentage = 100
    sc.render.use_motion_blur = True
    sc.render.motion_blur_shutter = 0.5


def render_cycles_stills(scene_info, out: Path, samples: Optional[int]) -> None:
    setup_cycles(samples)
    ranges = {n: (a, b) for n, a, b in scene_info["ranges"]}
    times = {}
    for label, shot, u in CYCLES_STILLS:
        a, b = ranges[shot]
        f = a + int((b - a) * u)
        t = render_frame(out / "cycles" / f"{label}_f{f:04d}.png", f)
        times[label] = t
        print(f"CYCLES {label} f{f} {t:.1f}s")
    (out / "cycles" / "times.txt").write_text("".join(f"{k} {v:.1f}s\n" for k, v in times.items()))


# --------------------------------------------------------------------------------------
# Sound bed and encoding
# --------------------------------------------------------------------------------------

AUDIO_RATE = 48000


def sound_bed(path: Path, info: Dict[str, object]) -> Path:
    """Wind and surf (filtered noise, made here, nothing generated by a model), soft
    footsteps, and the game's own SFX for the machine and the call."""
    import aud
    import numpy as np

    total = TOTAL / FPS
    n = int(round(total * AUDIO_RATE))
    rng = np.random.default_rng(5)
    bed = np.zeros((n, 2), dtype=np.float32)

    def lowpass(x, cutoff):
        # FFT brick-ish low pass with a soft knee (fast, offline)
        X = np.fft.rfft(x, axis=0)
        f = np.fft.rfftfreq(len(x), 1.0 / AUDIO_RATE)
        g = 1.0 / (1.0 + (f / cutoff) ** 4)
        return np.fft.irfft(X * g[:, None] if X.ndim == 2 else X * g, n=len(x), axis=0).astype(np.float32)

    # The temp bed is the opening score's "Vigil" section; a whisper of wind and surf
    # (filtered noise made here) sits under it.
    t = np.arange(n) / AUDIO_RATE
    wind = lowpass(rng.normal(0, 1, (n, 2)).astype(np.float32), 900.0)
    surf = lowpass(rng.normal(0, 1, (n, 2)).astype(np.float32), 320.0)
    swell = 0.35 + 0.65 * np.clip(np.sin(2 * np.pi * t / 6.4), 0, 1) ** 2
    bed += 0.025 * wind + 0.045 * surf * swell[:, None]
    if SCORE.exists():
        music = aud.Sound(str(SCORE)).resample(AUDIO_RATE, True).rechannel(aud.CHANNELS_STEREO).limit(SCORE_IN, SCORE_OUT).data().astype(np.float32)
        m = min(n, len(music))
        bed[:m] += 1.0 * music[:m]

    def sfx(name: str):
        return aud.Sound(str(SFX_DIR / f"{name}.mp3")).resample(AUDIO_RATE, True).rechannel(aud.CHANNELS_STEREO)

    def place(sound, at: float, gain: float = 1.0):
        data = sound.data().astype(np.float32) * gain
        s = int(round(at * AUDIO_RATE))
        if s < 0:
            data, s = data[-s:], 0
        e = min(n, s + len(data))
        if e > s:
            bed[s:e] += data[: e - s]

    sec = lambda f: (f - 1) / FPS
    ranges = {nm: (a, b) for nm, a, b in info["ranges"]}
    s2s = info["s2s"]
    perf = info["perf"]
    # Footsteps: short soft thumps at each plant that lands on screen.
    inv: Dict[int, int] = {}
    for f, sf in s2s.items():
        inv.setdefault(sf, f)
    for step in perf.steps:
        sf = int(round(step[0] * FPS))
        if sf in inv:
            f = inv[sf]
            shot = next(nm for nm, (a, b) in ranges.items() if a <= f <= b)
            g = {"ruin": 0.03, "tree": 0.12}.get(shot, 0.0)
            if g:
                k = int(0.09 * AUDIO_RATE)
                thump = lowpass(rng.normal(0, 1, (k, 2)).astype(np.float32), 500.0) * np.exp(-np.arange(k) / (0.02 * AUDIO_RATE))[:, None]
                s = int(round(sec(f) * AUDIO_RATE))
                bed[s:s + k] += g * thump[: max(0, min(k, n - s))]
    # The knee down.
    def at_story(ts: float) -> Optional[float]:
        sf = int(round(ts * FPS))
        return sec(inv[sf]) if sf in inv else None

    kn = at_story(perf.t_knelt - 0.1)
    if kn is not None:
        k = int(0.14 * AUDIO_RATE)
        thump = lowpass(rng.normal(0, 1, (k, 2)).astype(np.float32), 250.0) * np.exp(-np.arange(k) / (0.035 * AUDIO_RATE))[:, None]
        s = int(round(kn * AUDIO_RATE))
        bed[s:s + k] += 0.15 * thump[: max(0, min(k, n - s))]
    # v2: it lands unseen at the end of the vigil: a deep far thud and a long ground rumble.
    arrive = sec(info["f_arrive"]) - 0.6   # under the end of the vigil, as he lifts his head
    place(sfx("dunk_slam_2").lowpass(300.0, 0.7).pitch(0.45), arrive, 0.3)
    k = int(2.4 * AUDIO_RATE)
    rum = lowpass(rng.normal(0, 1, (k, 2)).astype(np.float32), 90.0) * (np.exp(-np.arange(k) / (0.7 * AUDIO_RATE)) * (1 - np.exp(-np.arange(k) / (0.03 * AUDIO_RATE))))[:, None]
    s0 = int(round(arrive * AUDIO_RATE))
    bed[s0:s0 + k] += 0.5 * rum[: max(0, min(k, n - s0))]
    # The machine rises with him, heavy: servos slowed, the knee tearing out of the turf,
    # the foot coming down, a metal groan as it settles at full height.
    ev = info["events"]
    rise = at_story(perf.t_rise + 0.12) or sec(ranges["mirror"][0])
    place(sfx("vanguard_servo_2").lowpass(5000.0, 0.7).pitch(0.5), rise + 0.1, 0.16)
    place(sfx("vanguard_servo_1").lowpass(5000.0, 0.7).pitch(0.45), rise + 0.8, 0.12)
    for key, name, cut, pitch, gain in (("lift", "break_1", 1800.0, 0.55, 0.32), ("plant", "dunk_slam_1", 600.0, 0.5, 0.34), ("full", "vanguard_metal_2", 2500.0, 0.55, 0.26)):
        if ev.get(key):
            place(sfx(name).lowpass(cut, 0.7).pitch(pitch), sec(ev[key]), gain)
    # The eyes on the swell: a soft engage hum.
    place(sfx("engage_1").lowpass(4000.0, 0.7).pitch(0.75), sec(F_SWELL), 0.14)
    # The call: the Well's ambience rises under the score.
    call0 = sec(ranges["call"][0])
    place(sfx("vortex_ambience_1").lowpass(2400.0, 0.7).fadein(0.0, 1.5).volume(0.5), call0, 0.35)
    # Fade out the tail.
    fade = int(0.6 * AUDIO_RATE)
    bed[-fade:] *= np.linspace(1.0, 0.0, fade, dtype=np.float32)[:, None]
    peak = float(np.abs(bed).max()) or 1.0
    bed *= 10 ** (-2.0 / 20.0) / peak
    path.parent.mkdir(parents=True, exist_ok=True)
    aud.Sound.buffer(bed, AUDIO_RATE).write(str(path), rate=AUDIO_RATE, channels=aud.CHANNELS_STEREO, format=aud.FORMAT_S16, container=aud.CONTAINER_WAV, codec=aud.CODEC_PCM)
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
    # 1080p frames: without this the sequencer's cache of the first encode is still held during the
    # second, and the pair outgrew hb_blender's 6 GB cap (v3 Cycles final).
    se.use_cache_raw = se.use_cache_final = False
    bpy.context.preferences.system.memory_cache_limit = 1024
    files = sorted(frames_dir.glob("*.png"))
    if len(files) < TOTAL:
        raise SystemExit(f"{frames_dir} has {len(files)} frames, expected {TOTAL}")
    img = se.strips.new_image("picture", str(files[0]), 1, 1, fit_method="ORIGINAL")
    for f in files[1:TOTAL]:
        img.elements.append(f.name)
    img.transform.filter = "BILINEAR"
    probe = bpy.data.images.load(str(files[0]))   # 1280 (animatic) or 1920 (Cycles final)
    src_w = probe.size[0]
    bpy.data.images.remove(probe)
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
    bpy.data.scenes.remove(sc)
    print(f"ENCODED {target} {time.time() - t:.0f}s")


# --------------------------------------------------------------------------------------
# Contact sheet (plain Python + Pillow)
# --------------------------------------------------------------------------------------


def make_sheet(work: Path, out: Path) -> None:
    """The contact sheet (v3: each shot's first, middle and last frame, since the camera
    moves now carry what cuts used to) and the cut sheet (the frames either side of every
    cut)."""
    import textwrap
    from PIL import Image, ImageDraw, ImageFont

    def font(size):
        for name in ("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", "/usr/share/fonts/TTF/DejaVuSans.ttf"):
            if Path(name).exists():
                return ImageFont.truetype(name, size)
        return ImageFont.load_default()

    frames = work / "frames"

    def tile(f, w, h):
        src = frames / f"{f:04d}.png"
        return Image.open(src).convert("RGB").resize((w, h), Image.LANCZOS) if src.exists() else Image.new("RGB", (w, h), (40, 40, 40))

    ranges = shot_ranges()
    out.mkdir(parents=True, exist_ok=True)
    # Contact sheet: one row per shot.
    w, h, pad, lab = 400, 225, 8, 24
    sheet = Image.new("RGB", (3 * w + 4 * pad + 330, len(ranges) * (h + pad) + pad + 44), (14, 16, 20))
    draw = ImageDraw.Draw(sheet)
    first = frames / "0001.png"
    kind = "Cycles final" if first.exists() and Image.open(first).size[0] >= 1920 else "layout animatic"
    draw.text((10, 10), f"Vanguard: The Vigil v3 ({kind}, {len(SHOTS)} shots, {TOTAL / FPS:.2f} s, on the score's 12 bars)", fill=(235, 225, 200), font=font(22))
    for i, ((name, f0, f1), (_, n, framing, move, action)) in enumerate(zip(ranges, SHOTS)):
        y = 44 + i * (h + pad)
        for j, f in enumerate((f0, (f0 + f1) // 2, f1)):
            x = pad + j * (w + pad)
            sheet.paste(tile(f, w, h), (x, y))
            draw.text((x + 6, y + 4), f"f{f}", fill=(255, 230, 120), font=font(14))
        tx = pad + 3 * (w + pad) + 4
        draw.text((tx, y + 4), f"{i + 1}. {name}", fill=(255, 220, 140), font=font(20))
        draw.text((tx, y + 32), f"f{f0}-{f1}  {n / FPS:.2f} s  bars {(f0 - 1) / (FPS * 60 / 140 * 4):.1f}-{f1 / (FPS * 60 / 140 * 4):.1f}", fill=(220, 220, 220), font=font(15))
        for k, line in enumerate(textwrap.wrap(framing + ". " + move + ".", 38)[:7]):
            draw.text((tx, y + 58 + k * 19), line, fill=(190, 190, 190), font=font(14))
    sheet.save(out / "vanguard_vigil_contact.png")
    print("SHEET", out / "vanguard_vigil_contact.png")
    # Cut sheet: the frames either side of every cut, two cuts to a row.
    w, h = 480, 270
    cuts = [(a, b) for a, b in zip(ranges, ranges[1:])]
    rows = (len(cuts) + 1) // 2
    cs = Image.new("RGB", (4 * w, rows * h), (0, 0, 0))
    draw = ImageDraw.Draw(cs)
    for i, ((na, _, a1), (nb, b0, _)) in enumerate(cuts):
        for j, f in enumerate((a1, b0)):
            x, y = ((i % 2) * 2 + j) * w, (i // 2) * h
            cs.paste(tile(f, w, h), (x, y))
            draw.text((x + 6, y + 4), f"cut {i + 1}->{i + 2} ({na} -> {nb}) f{f}", fill=(255, 255, 0), font=font(15))
    cs.save(out / "vanguard_vigil_cuts.jpg", quality=90)
    print("SHEET", out / "vanguard_vigil_cuts.jpg")


def main() -> None:
    o = parse_args(sys.argv)
    out, work = Path(o["out"]), Path(o["work"])
    if o["flat"]:   # desktop jobs: everything under the job's --out
        work = out
    if o["sheets"]:
        make_sheet(work, out)
        return
    info = build_scene(o["res"], o["samples"])
    if o["threads"]:
        bpy.context.scene.render.threads_mode = "FIXED"
        bpy.context.scene.render.threads = int(o["threads"])
    if o["cycles_final"]:
        setup_cycles(o["samples"])
    if o["check"]:
        check(info, work)
    if o["layout"]:
        times = []
        for (name, f0, f1), f in zip(info["ranges"], layout_frames(info["ranges"])):
            times.append(render_frame(work / "layout" / f"{list(n for n, *_ in SHOTS).index(name) + 1}_{name}_f{f:04d}.png", f))
        print(f"LAYOUT mean {sum(times) / len(times):.1f}s/frame")
    if o["stills"]:
        for f in o["stills"]:
            render_frame(work / "stills" / f"f{f:04d}.png", f)
    if o["frames"]:
        lo, hi = o["frames"]
        times = []
        for f in range(lo, hi + 1):
            times.append(render_frame(work / "frames" / f"{f:04d}.png", f))
            if o["cycles_final"] or f % 24 == 0:
                print(f"FRAME {f} {times[-1]:.2f}s", flush=True)
        print(f"FRAMES {lo}-{hi} mean {sum(times) / len(times):.2f}s/frame total {sum(times):.0f}s")
    if o["cycles_stills"]:
        render_cycles_stills(info, out, o["samples"])
    if o["encode"]:
        audio = sound_bed(work / "audio" / "vanguard_vigil_bed.wav", info)
        encode(work / "frames", audio, out / "vanguard_vigil_review_1080p.mp4", share=False)
        encode(work / "frames", audio, out / "vanguard_vigil_share_720p.mp4", share=True)
    if o["save_blend"]:
        bpy.ops.wm.save_as_mainfile(filepath=str(work / "opening_vanguard.blend"), compress=True)


if __name__ == "__main__":
    if bpy is None:
        options = parse_args(sys.argv)
        make_sheet(Path(options["work"]), Path(options["out"]))
    else:
        main()
