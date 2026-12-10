"""Opening cinematic, beat 6: the logo (layout).

A white flash, then the game's "Event Horizon" logo: the well-rings mark above the
wordmark, held over the Well's glow. Both come from the game's own brand assets:

  * the mark's rings, stroke widths, opacities and core are read from
    apps/game-web/public/assets/brand/gravity-well-mark.svg (parsed, not redrawn by hand),
    and animated the way src/view/brand.ts + styles.css animate it on the title screen:
    glints orbit each ring (inner rings faster, neighbours turning opposite ways) and a
    pulse leaves the core and climbs the rings;
  * the wordmark is set in Syncopate 700 (public/assets/fonts) as a Blender text object,
    wide-tracked, with the title's pink -> white -> lilac gradient.

The logo rides the camera at a fixed distance; the Well turns behind it, out of focus.

  BL=~/opt/blender-5.2.0-linux-x64/blender
  S=art/source/blender/cinematic/opening_logo.py
  $BL -b --factory-startup --python $S -- --frames 1-120
  GW_DESK_SYNC="apps/game-web/public/assets/brand apps/game-web/public/assets/fonts" \\
    desk_render.sh rite_logo /home/james/gwrev-render/rite/desk art/source/blender/cinematic/opening_logo.py --cycles-stills
"""

from __future__ import annotations

import math
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import opening_rite_common as C  # noqa: E402
import bpy  # noqa: E402
import bmesh  # noqa: E402
from mathutils import Euler, Matrix, Quaternion, Vector  # noqa: E402

PICTURE_END = 120
CYCLES_STILLS = ((100, "logo"),)
DIST = 10.0          # logo distance from the lens (m)
K = 0.0283           # metres per SVG unit: the outer ring is 2.6 m across at 10 m
BAND = C.srgb("#e7b2ff")[:3]
GLINT_PINK = C.srgb("#ff9ae6")[:3]
F_FLASH = 1
F_RINGS = 5          # rings bloom out from the core
F_TITLE = 20         # the wordmark tracks in
F_PULSE = 62         # the core flares and the pulse climbs the rings
RING_ASPECT = 0.34   # brand.ts: ring height over width


def read_mark():
    """Rings (cx, cy, rx, ry, stroke, opacity) and the core (cx, cy, r) from the SVG."""
    ns = {"s": "http://www.w3.org/2000/svg"}
    root = ET.parse(C.BRAND_DIR / "gravity-well-mark.svg").getroot()
    rings = []
    for e in root.iter("{http://www.w3.org/2000/svg}ellipse"):
        rings.append(tuple(float(e.get(k, "1")) for k in ("cx", "cy", "rx", "ry", "stroke-width", "opacity")))
    core = next(root.iter("{http://www.w3.org/2000/svg}circle"))
    return rings, tuple(float(core.get(k)) for k in ("cx", "cy", "r"))


def to_local(x: float, y: float, oy: float) -> Vector:
    return Vector(((x - 50.0) * K, -(y - 40.0) * K + oy, 0.0))


def curve_obj(name, pts, width, mat, coll, cyclic=True):
    cu = bpy.data.curves.new(name, "CURVE")
    cu.dimensions = "3D"
    cu.bevel_depth = width / 2
    cu.bevel_resolution = 3
    sp = cu.splines.new("POLY")
    sp.points.add(len(pts) - 1)
    for p, v in zip(sp.points, pts):
        p.co = (v.x, v.y, v.z, 1.0)
    sp.use_cyclic_u = cyclic
    cu.materials.append(mat)
    obj = bpy.data.objects.new(name, cu)
    coll.objects.link(obj)
    return obj


def gradient_text_material():
    """Pink -> white -> lilac across the word (styles.css .gw-wordmark), self-lit."""
    h = C.load_hollow()
    mat, nb, out = h.new_material("logo_wordmark")
    tc = nb.node("ShaderNodeTexCoord")
    gx, _, _ = nb.sep(tc.outputs["Generated"])
    col = nb.ramp(gx, [(0.0, C.srgb("#ffd6f5")), (0.5, (1.0, 1.0, 1.0, 1.0)), (1.0, C.srgb("#d6b3ff"))], "LINEAR")
    em = nb.node("ShaderNodeEmission")
    nb.link(col, em.inputs["Color"])
    sv = nb.value(2.2, "strength")
    nb.link(sv, em.inputs["Strength"])
    av = nb.value(0.0, "alpha")
    tr = nb.node("ShaderNodeBsdfTransparent")
    mx = nb.node("ShaderNodeMixShader")
    nb.link(av, mx.inputs[0])
    nb.link(tr.outputs[0], mx.inputs[1])
    nb.link(em.outputs[0], mx.inputs[2])
    nb.link(mx.outputs[0], out.inputs["Surface"])
    mat.surface_render_method = "BLENDED"
    return mat


def halo_material():
    h = C.load_hollow()
    mat, nb, out = h.new_material("logo_halo")
    tc = nb.node("ShaderNodeTexCoord")
    d = nb.vmath("LENGTH", tc.outputs["Object"])
    fall = nb.math("POWER", nb.maprange(d, 0.0, 1.0, 1.0, 0.0), 2.0)
    av = nb.value(0.3, "alpha")
    em = nb.node("ShaderNodeEmission")
    em.inputs["Color"].default_value = GLINT_PINK + (1.0,)
    sv = nb.value(3.0, "strength")
    nb.link(sv, em.inputs["Strength"])
    tr = nb.node("ShaderNodeBsdfTransparent")
    mx = nb.node("ShaderNodeMixShader")
    nb.link(nb.math("MULTIPLY", fall, av), mx.inputs[0])
    nb.link(tr.outputs[0], mx.inputs[1])
    nb.link(em.outputs[0], mx.inputs[2])
    nb.link(mx.outputs[0], out.inputs["Surface"])
    mat.surface_render_method = "BLENDED"
    return mat


def build(opts):
    C.clear_scene()
    C.build_world(stars=0.6)
    C.build_well(spin_per_frame=0.014, frames=PICTURE_END + 2, settle_keys=[(1, 1.5), (14, 1.0), (F_PULSE, 1.0), (F_PULSE + 4, 1.12), (F_PULSE + 24, 1.0)])
    C.build_well_lights(0.6)
    C.build_mist(radius=150.0, top=30.0, density=0.004, swirl_rate=0.012, frames=PICTURE_END + 2)
    # Camera: high over the Well, the throat glowing low behind the logo; a slow push.
    cam_data = bpy.data.cameras.new("CAM_L01_logo")
    cam_data.lens = 50.0
    cam_data.clip_start = 0.1
    cam_data.clip_end = 3000.0
    cam_data.dof.use_dof = True
    cam_data.dof.aperture_fstop = 2.0
    cam_data.dof.focus_distance = DIST
    cam = bpy.data.objects.new("CAM_L01_logo", cam_data)
    bpy.context.scene.collection.objects.link(cam)
    bpy.context.scene.camera = cam
    for f in range(0, PICTURE_END + 3):
        u = f / PICTURE_END
        loc = Vector((0.0, C.lerp(-92.0, -84.0, C.ease_out(u, 2.0)), C.lerp(46.0, 42.0, C.ease_out(u, 2.0))))
        C.key_transform(cam, f, loc, C.look_quat(loc, Vector((0.0, 0.0, 14.0)), 0.0))
    C.set_interp(cam, "LINEAR")
    coll = C.new_collection("Logo")
    root = bpy.data.objects.new("logo_root", None)
    coll.objects.link(root)
    root.parent = cam
    root.location = (0.0, 0.0, -DIST)
    rings, core = read_mark()
    oy = 0.42   # the mark sits above the wordmark; the pair is centred in frame
    n = len(rings)
    ring_objs = []
    for i, (cx, cy, rx, ry, sw, op) in enumerate(rings):
        idx = n - 1 - i  # counted from the core outwards, as in brand.ts
        mat = C.emissive(f"logo_band_{idx}", BAND, 3.0, alpha=0.0)
        centre = to_local(cx, cy, oy)
        pts = [centre + Vector((rx * K * math.cos(a), ry * K * math.sin(a), 0.0)) for a in (2 * math.pi * j / 160 for j in range(160))]
        band = curve_obj(f"logo_band_{idx}", pts, sw * K, mat, coll)
        band.parent = root
        # Glints: two short arcs per ring (stroke-dasharray 13 37 of 100) orbiting it.
        piv = bpy.data.objects.new(f"logo_glint_pivot_{idx}", None)
        coll.objects.link(piv)
        piv.parent = root
        piv.location = centre + Vector((0, 0, 0.01))
        piv.scale = (1.0, ry / rx, 1.0)
        gmat = C.emissive(f"logo_glint_{idx}", (1.0, 0.93, 0.98), 9.0, alpha=0.0)
        arc = []
        for half in (0.0, 0.5):
            arc_pts = [Vector((rx * K * math.cos(2 * math.pi * (half + 0.13 * j / 20)), rx * K * math.sin(2 * math.pi * (half + 0.13 * j / 20)), 0.0)) for j in range(21)]
            g = curve_obj(f"logo_glint_{idx}_{int(half * 2)}", arc_pts, sw * K * 1.15, gmat, coll, cyclic=False)
            g.parent = piv
            arc.append(g)
        ring_objs.append((idx, op, mat, gmat, piv, band, ry / rx, arc))
    cx, cy, r = core
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=24, v_segments=12, radius=r * K)
    me = bpy.data.meshes.new("logo_core")
    bm.to_mesh(me)
    bm.free()
    core_mat = C.emissive("logo_core", (1.0, 0.95, 1.0), 16.0)
    me.materials.append(core_mat)
    core_obj = bpy.data.objects.new("logo_core", me)
    coll.objects.link(core_obj)
    core_obj.parent = root
    core_obj.location = to_local(cx, cy, oy)
    # Halo behind the core (brand.ts: an ellipse 22 x 12 at the core, pink, soft)
    bm = bmesh.new()
    bmesh.ops.create_circle(bm, cap_ends=True, segments=48, radius=1.0)
    me = bpy.data.meshes.new("logo_halo")
    bm.to_mesh(me)
    bm.free()
    halo_mat = halo_material()
    me.materials.append(halo_mat)
    halo = bpy.data.objects.new("logo_halo", me)
    coll.objects.link(halo)
    halo.parent = root
    halo.location = to_local(cx, cy - 4.0, oy) + Vector((0, 0, -0.02))
    halo.scale = (22 * K * 1.4, 12 * K * 1.4, 1.0)
    # The wordmark: Syncopate 700, uppercase, wide-tracked.
    font = bpy.data.fonts.load(str(C.FONT_DIR / "Syncopate-700.woff2"))
    tcu = bpy.data.curves.new("logo_wordmark", "FONT")
    tcu.body = "GRAVITY WELL"
    tcu.font = font
    em = (92.0 * K) / 7.5       # .gw-mark is 7.5em wide: 1 em in metres
    tcu.size = em
    tcu.space_character = 1.22
    tcu.align_x = "CENTER"
    tcu.align_y = "CENTER"
    word_mat = gradient_text_material()
    tcu.materials.append(word_mat)
    word = bpy.data.objects.new("logo_wordmark", tcu)
    coll.objects.link(word)
    word.parent = root
    mark_bottom = to_local(50, 70, oy).y
    word_y = mark_bottom - 0.6 * em - 0.36 * em   # .gw-logo gap 0.6em, then half the cap height
    # White flash card in front of the lens.
    bm = bmesh.new()
    bmesh.ops.create_grid(bm, x_segments=1, y_segments=1, size=1.0)
    me = bpy.data.meshes.new("logo_flash")
    bm.to_mesh(me)
    bm.free()
    flash_mat = C.emissive("logo_flash", (1.0, 0.97, 0.94), 30.0, alpha=1.0)
    me.materials.append(flash_mat)
    flash = bpy.data.objects.new("logo_flash", me)
    coll.objects.link(flash)
    flash.parent = cam
    flash.location = (0, 0, -0.2)
    flash.scale = (0.3, 0.3, 0.3)
    # ---- animation
    for f in range(0, PICTURE_END + 3):
        # flash: full white, then lets go fast with a soft tail
        C.key_value(flash_mat, "alpha", f, 1.0 - C.ease_out((f - F_FLASH) / 12.0, 2.2))
        # rings bloom outward from the core, three frames apart
        for idx, op, mat, gmat, piv, band, aspect, arc in ring_objs:
            a = C.ease_out((f - F_RINGS - 3 * idx) / 10.0, 2.0)
            pulse = math.exp(-((f - (F_PULSE + 3 + 3.1 * idx)) / 3.5) ** 2)
            C.key_value(mat, "alpha", f, op * 0.8 * a)
            C.key_value(mat, "strength", f, 3.0 * (1 + 1.6 * pulse) * (1 + 0.6 * (1 - a)))
            C.key_value(gmat, "alpha", f, a)
            s = 0.75 + 0.25 * a
            band.scale = (s, s, 1.0)
            band.keyframe_insert("scale", frame=f)
            period = 72.0 + idx * 26.4          # 3 s + ring * 1.1 s at 24 fps
            sign = -1.0 if idx % 2 else 1.0
            ang = sign * 2 * math.pi * (f / period) + idx * 1.3
            for g in arc:   # rotate inside the squash, so the glints ride the ellipse
                g.rotation_euler = (0.0, 0.0, ang)
                g.keyframe_insert("rotation_euler", frame=f)
            piv.scale = (s, s * aspect, 1.0)
            piv.keyframe_insert("scale", frame=f)
        cf = math.exp(-((f - F_PULSE) / 3.0) ** 2) + math.exp(-((f - F_RINGS) / 3.0) ** 2) * 1.5
        cs = 1.0 + 0.35 * cf
        core_obj.scale = (cs, cs, cs)
        core_obj.keyframe_insert("scale", frame=f)
        C.key_value(core_mat, "strength", f, 16.0 * (1 + 1.5 * cf) * C.ease_out((f - 2) / 6.0))
        C.key_value(halo_mat, "alpha", f, (0.28 + 0.37 * cf) * C.ease_out((f - 3) / 10.0))
        halo.scale = (22 * K * 1.4 * (0.9 + 0.25 * cf), 12 * K * 1.4 * (0.9 + 0.25 * cf), 1.0)
        halo.keyframe_insert("scale", frame=f)
        # wordmark: tracks in and fades up; catches the light as the pulse reaches the outer ring
        w = C.ease_out((f - F_TITLE) / 22.0, 2.5)
        C.key_value(word_mat, "alpha", f, w)
        catch = math.exp(-((f - (F_PULSE + 20)) / 5.0) ** 2)
        C.key_value(word_mat, "strength", f, 2.2 * (1 + 0.7 * catch))
        word.location = (0.0, word_y - 0.04 * (1 - w), 0.0)
        word.scale = (1.0 + 0.06 * (1 - w), 1.0 + 0.06 * (1 - w), 1.0)
        word.keyframe_insert("location", frame=f)
        word.keyframe_insert("scale", frame=f)
        lr = 1.0 + 0.025 * C.smooth(f / PICTURE_END)
        root.scale = (lr, lr, lr)
        root.keyframe_insert("scale", frame=f)
    for o in bpy.data.objects:
        C.set_interp(o, "LINEAR")
    for m in bpy.data.materials:
        if m.node_tree and m.node_tree.animation_data:
            C.set_interp(m.node_tree, "LINEAR")
    C.setup_render(PICTURE_END, int(opts["res"]), opts["samples"], exposure=-0.4)


def main() -> None:
    opts = C.parse_args({})
    out = Path(opts["out"] or (C.OUT_ROOT / "logo"))
    build(opts)
    C.run_modes(opts, out, PICTURE_END, CYCLES_STILLS, "logo")


if __name__ == "__main__":
    main()
