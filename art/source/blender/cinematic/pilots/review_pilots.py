"""Review renders for the pilots (reads pilots/pilot_<id>.blend through gw_pilots.load_pilot).

    blender -b --factory-startup --python review_pilots.py -- --pilot vanguard --mode checks [--blend PATH] --out DIR
    modes:
      checks      workbench pose checks: rest front/side with bones, kneel, hand gestures, look back
      turnaround  front, three-quarter, side, back (Cycles unless --eevee)
      closeup     head-and-shoulders close-up (paired with the reference portrait by sheets); for Bell
                  and the Seer also the bare head (hair hidden: front, three-quarter, profile) and
                  the back of the head
      girls       just those close-ups (no float or blindfold-off shots): quick looks
      expr        expression strip: neutral + each expr_* key
      turntable   360-degree turntable frames (--frames A-B, 24 fps, 96 frames a turn)
    --samples N, --res PCT, --eevee
"""

from __future__ import annotations

import math
import sys
from pathlib import Path

import bpy
from mathutils import Vector

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import gw_pilots as GP  # noqa: E402

ARGS = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []


def arg(name, default=None):
    return ARGS[ARGS.index(name) + 1] if name in ARGS else default


PID = arg("--pilot", "vanguard")
MODE = arg("--mode", "checks")
OUT = Path(arg("--out", f"/home/james/gwrev-render/pilots/review/{PID}"))
BLEND = arg("--blend")
SAMPLES = int(arg("--samples", "64"))
RES = int(arg("--res", "100"))
EEVEE = "--eevee" in ARGS


def clear():
    for o in list(bpy.data.objects):
        bpy.data.objects.remove(o)


def setup_render(engine: str, w: int, h: int):
    sc = bpy.context.scene
    sc.render.resolution_x, sc.render.resolution_y = w, h
    sc.render.resolution_percentage = RES
    if engine == "WORKBENCH":
        sc.render.engine = "BLENDER_WORKBENCH"
        sc.display.shading.light = "STUDIO"
        sc.display.shading.color_type = "MATERIAL"
        sc.display.shading.show_cavity = True
        return
    sc.view_settings.view_transform = "AgX"
    sc.view_settings.look = "AgX - Medium High Contrast"
    sc.view_settings.exposure = -0.6
    if engine == "CYCLES":
        sc.render.engine = "CYCLES"
        sc.cycles.samples = SAMPLES
        sc.cycles.use_denoising = True
        sc.cycles.max_bounces = 8
        sc.cycles.transparent_max_bounces = 16
    else:
        sc.render.engine = "BLENDER_EEVEE"
        sc.eevee.taa_render_samples = SAMPLES


def camera(loc, target, lens=50.0, ortho=None):
    sc = bpy.context.scene
    cam = sc.camera
    if cam is None:
        cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam"))
        sc.collection.objects.link(cam)
        sc.camera = cam
    cam.location = Vector(loc)
    cam.rotation_euler = (Vector(target) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()
    cam.data.lens = lens
    if ortho:
        cam.data.type = "ORTHO"
        cam.data.ortho_scale = ortho
    else:
        cam.data.type = "PERSP"
    cam.data.clip_start = 0.01
    cam.data.dof.use_dof = False
    return cam


def studio_lights(key_dir=(-0.6, -1.0, 0.7), dark=False):
    """Three-point studio: warm key, cool fill, hard rim; a grey backdrop world."""
    sc = bpy.context.scene
    world = bpy.data.worlds.new("studio") if not sc.world else sc.world
    sc.world = world
    world.use_nodes = True
    bg = world.node_tree.nodes.get("Background")
    bg.inputs["Color"].default_value = (0.02, 0.022, 0.025, 1) if dark else (0.05, 0.05, 0.055, 1)
    bg.inputs["Strength"].default_value = 1.0

    def area(name, loc, target, power, size, color):
        L = bpy.data.lights.new(name, "AREA")
        L.energy = power
        L.size = size
        L.color = color
        o = bpy.data.objects.new(name, L)
        o.location = Vector(loc)
        o.rotation_euler = (Vector(target) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()
        sc.collection.objects.link(o)
        return o

    area("key", (-2.0, -1.5, 2.7), (0, 0, 1.4), 420, 0.9, (1.0, 0.92, 0.82))
    area("fill", (2.2, -1.8, 1.4), (0, 0, 1.3), 35, 2.0, (0.8, 0.88, 1.0))
    area("rim", (1.2, 2.2, 2.2), (0, 0, 1.5), 240, 0.8, (0.85, 0.92, 1.0))
    area("rimL", (-1.5, 2.0, 1.9), (0, 0, 1.4), 150, 0.8, (1.0, 0.95, 0.9))


def floor():
    me = bpy.data.meshes.new("floor")
    import bmesh
    bm = bmesh.new()
    bmesh.ops.create_grid(bm, x_segments=1, y_segments=1, size=6)
    bm.to_mesh(me)
    bm.free()
    o = bpy.data.objects.new("floor", me)
    bpy.context.scene.collection.objects.link(o)
    m = bpy.data.materials.new("floor")
    m.diffuse_color = (0.25, 0.25, 0.25, 1)
    m.use_nodes = True
    m.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (0.025, 0.025, 0.028, 1)
    m.node_tree.nodes["Principled BSDF"].inputs["Roughness"].default_value = 0.85
    me.materials.append(m)
    return o


def render(name):
    OUT.mkdir(parents=True, exist_ok=True)
    sc = bpy.context.scene
    sc.render.filepath = str(OUT / name)
    bpy.ops.render.render(write_still=True)


def checks(rig):
    setup_render("WORKBENCH", 1000, 1000)
    floor()
    rig.data.display_type = "STICK"
    h = rig.data.bones["head"].tail_local.z
    camera((0, -6, h * 0.55), (0, 0, h * 0.5), ortho=h * 1.12)
    render("rest_front.png")
    camera((6, 0, h * 0.55), (0, 0, h * 0.5), ortho=h * 1.12)
    render("rest_side.png")
    GP.kneel_pose(rig, hand="knee")
    camera((2.6, -2.8, 1.0), (0, 0, 0.55), lens=40)
    render("kneel_34.png")
    camera((3.6, 0.0, 0.6), (0, 0, 0.5), lens=45)
    render("kneel_side.png")
    GP.reset_pose(rig)
    GP.kneel_pose(rig, hand="ground")
    camera((2.0, -2.6, 0.9), (0, -0.2, 0.45), lens=40)
    render("kneel_ground.png")
    GP.reset_pose(rig)
    GP.look_over_left_shoulder(rig)
    camera((0.6, -2.6, 1.6), (0, 0, 1.45), lens=60)
    render("look_back.png")
    GP.reset_pose(rig)
    for sd in ("L", "R"):
        GP.set_bone_rot(rig, f"upper_arm.{sd}", 60, 0, 0)
        GP.set_bone_rot(rig, f"forearm.{sd}", 30, 0, 0)
    GP.spread_hand(rig, "R")
    GP.curl_hand(rig, "L")
    camera((0.0, -1.6, 1.35), (0, -0.3, 1.2), lens=50)
    render("hands.png")
    GP.reset_pose(rig)
    GP.set_bone_rot(rig, "jaw", 18, 0, 0)
    hz = rig.data.bones["head"].head_local.z
    camera((0.35, -0.9, hz + 0.05), (0, -0.05, hz + 0.03), lens=85)
    render("jaw.png")


def head_centre(rig):
    b = rig.data.bones["head"]
    return b.head_local + Vector((0, -0.03, 0.08)) * (b.length / 0.2)


EXPR_POSE = {
    "seer": {"focus": 0.4},
    "vanguard": {"brow_down": 0.3},
    "abyssal": {"brow_down": 0.25},
}


def look_setup(engine):
    setup_render(engine, 1080, 1080)
    studio_lights(dark=True)
    sc = bpy.context.scene
    sc.render.film_transparent = False
    if engine == "CYCLES":
        sc.cycles.use_denoising = True
        sc.render.use_persistent_data = True


def bare_views(rig, hc):
    """Bell and the Seer: the bare head (scalp hair and blindfold hidden; brows and lashes stay,
    the Seer's eyes glowing faintly) from the close-up's front camera, three-quarter and profile,
    so the two faces can be compared without their hair (girls_compare.jpg)."""
    hidden = [o for o in rig.children_recursive if o.name.startswith((f"PILOT_{PID}_hair", f"PILOT_{PID}_blindfold"))]
    state = [(o, o.hide_render) for o in hidden]
    for o in hidden:
        o.hide_render = True
    if PID == "seer":
        GP.set_blindfold(rig, on=False, glow=0.35)
    cam = camera(hc + Vector((0.12, -0.95, -0.02)), hc + Vector((0, 0, -0.07)), lens=85)
    cam.data.dof.focus_distance = (cam.location - (hc + Vector((0, -0.1, 0)))).length
    render("closeup_bare.png")
    cam = camera(hc + Vector((0.55, -0.80, 0.0)), hc + Vector((0, 0, -0.05)), lens=85)
    cam.data.dof.focus_distance = (cam.location - hc).length
    render("closeup_bare_34.png")
    cam = camera(hc + Vector((0.97, -0.02, -0.02)), hc + Vector((0, -0.03, -0.06)), lens=85)
    cam.data.dof.focus_distance = (cam.location - hc).length
    render("closeup_bare_side.png")
    if PID == "seer":
        GP.set_blindfold(rig, on=True, glow=0.6)
    for o, h in state:
        o.hide_render = h


def back_view(rig, hc):
    """The back of the head (the Seer's knot and tails, the hair's back and its ends)."""
    cam = camera(hc + Vector((-0.45, 0.85, 0.06)), hc + Vector((0, 0, -0.08)), lens=85)
    cam.data.dof.focus_distance = (cam.location - hc).length
    render("closeup_back.png")


def closeup(rig, extras=True):
    look_setup("BLENDER_EEVEE" if EEVEE else "CYCLES")
    for k, v in EXPR_POSE.get(PID, {}).items():
        GP.set_expr(rig, k, v)
    hc = head_centre(rig)
    cam = camera(hc + Vector((0.12, -0.95, -0.02)), hc + Vector((0, 0, -0.07)), lens=85)
    cam.data.dof.use_dof = True
    cam.data.dof.focus_distance = (cam.location - (hc + Vector((0, -0.1, 0)))).length
    cam.data.dof.aperture_fstop = 2.8
    render("closeup.png")
    for k in EXPR_POSE.get(PID, {}):
        GP.set_expr(rig, k, 0.0)
    cam = camera(hc + Vector((0.55, -0.80, 0.0)), hc + Vector((0, 0, -0.05)), lens=85)
    cam.data.dof.focus_distance = (cam.location - hc).length
    render("closeup_34.png")
    if PID in ("bell", "seer"):
        bare_views(rig, hc)
        back_view(rig, hc)
    if not extras:
        return
    if PID == "seer":
        # the blindfold is on by default (closeup / closeup_34); here: off, eyes glowing faintly
        GP.set_blindfold(rig, on=False, glow=0.35)
        camera(hc + Vector((0.12, -0.95, -0.02)), hc + Vector((0, 0, -0.07)), lens=85)
        render("closeup_noblindfold.png")
        GP.set_blindfold(rig, on=True, glow=0.6)
    if PID == "bell":
        import bmesh as _bm
        GP.float_supine(rig, water_z=0.0)
        GP.set_hair_mode(rig, "float")
        GP.set_drape(rig, 1.0)
        GP.set_expr(rig, "eyes_closed", 1.0)
        me = bpy.data.meshes.new("water")
        bm = _bm.new()
        _bm.ops.create_grid(bm, x_segments=1, y_segments=1, size=4)
        bm.to_mesh(me)
        bm.free()
        wo = bpy.data.objects.new("water", me)
        bpy.context.scene.collection.objects.link(wo)
        wm = bpy.data.materials.new("water")
        wm.use_nodes = True
        bsdf = wm.node_tree.nodes["Principled BSDF"]
        bsdf.inputs["Base Color"].default_value = (0.04, 0.09, 0.10, 1)
        bsdf.inputs["Roughness"].default_value = 0.04
        bsdf.inputs["Transmission Weight"].default_value = 0.9
        bsdf.inputs["IOR"].default_value = 1.333
        # dark water below the surface, so submerged parts read faintly through it
        me2 = bpy.data.meshes.new("waterbed")
        bm2 = _bm.new()
        _bm.ops.create_grid(bm2, x_segments=1, y_segments=1, size=4)
        bm2.to_mesh(me2)
        bm2.free()
        wb = bpy.data.objects.new("waterbed", me2)
        bpy.context.scene.collection.objects.link(wb)
        bm_ = bpy.data.materials.new("waterbed")
        bm_.use_nodes = True
        bm_.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (0.004, 0.012, 0.016, 1)
        me2.materials.append(bm_)
        wb.location = (0, 1.0, -0.35)
        me.materials.append(wm)
        wo.location = (0, 1.0, -0.004)
        camera((0.0, 0.95, 3.4), (0, 1.0, 0.0), lens=35)
        render("float_top.png")
        hb = GP.bone_world(rig, "head")
        camera(hb + Vector((0.9, 0.9, 0.75)), hb + Vector((0, -0.25, -0.05)), lens=40)
        render("float_head.png")
        GP.reset_pose(rig)
        GP.set_hair_mode(rig, "normal")
        GP.set_drape(rig, 0.0)
        GP.set_expr(rig, "eyes_closed", 0.0)
        bpy.data.objects.remove(wo)
        bpy.data.objects.remove(wb)


def turnaround(rig):
    look_setup("BLENDER_EEVEE" if EEVEE else "CYCLES")
    bpy.context.scene.render.resolution_x = 900
    bpy.context.scene.render.resolution_y = 1500
    floor()
    h = rig.data.bones["head"].tail_local.z
    tgt = Vector((0, 0, h * 0.5))
    for name, ang in (("front", 0), ("34", 35), ("side", 90), ("back", 180)):
        a = math.radians(ang)
        d = 6.0
        loc = Vector((math.sin(a) * d, -math.cos(a) * d, h * 0.55))
        camera(loc, tgt, lens=58)
        render(f"turn_{name}.png")


def expr_strip(rig):
    look_setup("BLENDER_EEVEE" if EEVEE else "CYCLES")
    sc = bpy.context.scene
    sc.render.resolution_x = 720
    sc.render.resolution_y = 720
    hc = head_centre(rig)
    camera(hc + Vector((0.18, -0.9, 0.0)), hc + Vector((0, 0, -0.04)), lens=85)
    keys = ["neutral"] + [k.replace("expr_", "") for k in GP.list_exprs(rig)]
    if PID == "seer":
        GP.set_blindfold(rig, on=False, glow=0.0)       # expressions need the eyes visible
    for k in keys:
        for e in GP.list_exprs(rig):
            GP.set_expr(rig, e, 0.0)
        GP.look_eyes(rig, 0, 0)
        if k != "neutral":
            GP.set_expr(rig, k, 0.8 if k == "jaw_open" else 1.0)
        render(f"expr_{k}.png")


def turntable(rig):
    look_setup("BLENDER_EEVEE" if EEVEE else "CYCLES")
    sc = bpy.context.scene
    sc.render.resolution_x = 1920
    sc.render.resolution_y = 1080
    floor()
    h = rig.data.bones["head"].tail_local.z
    camera((0, -5.2, h * 0.55), (0, 0, h * 0.5), lens=50)
    fr = arg("--frames", "1-96")
    a, b = (int(v) for v in fr.split("-"))
    total = int(arg("--total", "72"))
    for f in range(a, b + 1):
        rig.rotation_euler = (0, 0, 2 * math.pi * (f - 1) / total)
        sc.frame_set(f)
        render(f"tt_{f:04d}.png")


def encode():
    """Turntable frames (two turns) -> review 1080p (CRF 15) and share 720p (CRF 28, AAC 128k)."""
    src = Path(arg("--src"))
    files = sorted(src.glob("tt_*.png"))
    if not files:
        raise SystemExit(f"no frames in {src}")
    loops = int(arg("--loops", "2"))
    for share in (False, True):
        sc = bpy.data.scenes.new("enc_share" if share else "enc_review")
        sc.render.fps = 24
        n = len(files)
        sc.frame_start, sc.frame_end = 1, n * loops
        sc.render.resolution_x, sc.render.resolution_y = (1280, 720) if share else (1920, 1080)
        sc.render.resolution_percentage = 100
        sc.view_settings.view_transform = "Standard"
        se = sc.sequence_editor_create()
        for k in range(loops):
            img = se.strips.new_image(f"tt{k}", str(files[0]), 1, 1 + k * n)
            for f in files[1:]:
                img.elements.append(f.name)
            img.transform.filter = "BILINEAR"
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
        ff.gopsize = 24
        ff.audio_codec = "AAC"
        ff.audio_bitrate = 128 if share else 192
        ff.audio_channels = "STEREO"
        r.use_sequencer = True
        r.use_compositing = False
        target = OUT / f"{PID}_turntable_{'share_720p' if share else 'review_1080p'}.mp4"
        OUT.mkdir(parents=True, exist_ok=True)
        r.filepath = str(target)
        bpy.ops.render.render(animation=True, scene=sc.name)
        for cand in sorted(target.parent.glob(target.stem + "*")):
            if cand != target and cand.suffix == ".mp4":
                cand.rename(target)
        print("ENCODED", target)


def main():
    if MODE == "encode":
        encode()
        return
    clear()
    rig = GP.load_pilot(PID, path=BLEND)
    if MODE == "checks":
        checks(rig)
    elif MODE == "closeup":
        closeup(rig)
    elif MODE == "girls":
        closeup(rig, extras=False)      # front, three-quarter, bare head, back (no float / no blindfold-off)
    elif MODE == "turnaround":
        turnaround(rig)
    elif MODE == "expr":
        expr_strip(rig)
    elif MODE == "turntable":
        turntable(rig)
    elif MODE == "all_stills":
        closeup(rig)
        GP.reset_pose(rig)
        expr_strip(rig)
        GP.reset_pose(rig)
        turnaround(rig)


if __name__ == "__main__":
    main()
