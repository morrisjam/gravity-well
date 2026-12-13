"""The Vigil (v2): the weight of the Vanguard's rise.

Grit and sand shaken off its armour, turf clods and stones thrown up where its knee
leaves the ground, dust where its foot plants and as it settles. Every particle is
analytic (a launch point, a velocity, a launch frame, then gravity down to the turf), so
any frame renders the same on its own: desktop jobs can split the range anywhere. A
frame-change handler writes the vertex positions; nothing is cached or baked.

Imported by opening_vanguard.py, never run on its own.
"""

from __future__ import annotations

import math
import random
from typing import Dict, List, Sequence, Tuple

import bpy
import numpy as np
from mathutils import Vector

import opening_vanguard_env as E

FPS = 24
GRAV = 9.81
HIDE_Z = -5000.0

_STATE: Dict[str, object] = {}


# --------------------------------------------------------------------------------------
# Events from the mech's contacts
# --------------------------------------------------------------------------------------


def find_events(mech, s2f: Dict[int, int], t_rise: float) -> Dict[str, object]:
    """Screen frames and places: the knee leaving the turf, the rear foot planting, full
    height. `s2f` maps story frames to screen frames for the continuous shots 7-9."""
    sc = mech.contacts
    frames = sorted(f for f in sc if f in s2f)
    rear = "R" if mech.front == "L" else "L"
    knee_r = 0.075 * mech.rig.scale[0]
    ankle_r = 0.105 * mech.rig.scale[0]

    def above(sf, key, r):
        p = sc[sf][key]
        return p.z - r - E.ground_h(p.x, p.y)

    rise_sf = int(round(t_rise * FPS))
    lift = next((sf for sf in frames if sf > rise_sf and above(sf, f"knee.{rear}", knee_r) > 0.4), None)
    if lift is None:
        lift = rise_sf + 12
    knee = sc[max(frames[0], lift - 1)][f"knee.{rear}"].copy()
    knee.z = E.ground_h(knee.x, knee.y)
    # The rear foot plants: first frame after the lift where it is down and still.
    plant = None
    for sf in frames:
        if sf <= lift + 4 or sf + 1 not in sc:
            continue
        v = (sc[sf + 1][f"ankle.{rear}"] - sc[sf][f"ankle.{rear}"]).length * FPS
        if above(sf, f"ankle.{rear}", ankle_r) < 0.25 and v < 0.6:
            plant = sf
            break
    if plant is None:
        plant = lift + 30
    foot = sc[plant][f"ankle.{rear}"].copy()
    foot.z = E.ground_h(foot.x, foot.y)
    full = int(round(mech.t_full * FPS))
    feet = [sc[min(max(full, frames[0]), frames[-1])][f"ankle.{s}"].copy() for s in "LR"]
    for p in feet:
        p.z = E.ground_h(p.x, p.y)
    return {"lift_sf": lift, "knee": knee, "plant_sf": plant, "foot": foot, "full_sf": full, "feet": feet,
            "lift": s2f.get(lift), "plant": s2f.get(plant), "full": s2f.get(full)}


# --------------------------------------------------------------------------------------
# Particles
# --------------------------------------------------------------------------------------


def _floor(x: float, y: float) -> float:
    return E.ground_h(x, y) if y < E.edge_y(x) - 0.3 else E.SEA_Z


def _land_time(z0: np.ndarray, vz: np.ndarray, floor: np.ndarray) -> np.ndarray:
    h = np.maximum(z0 - floor, 0.0)
    return (vz + np.sqrt(vz * vz + 2.0 * GRAV * h)) / GRAV


def build(coll, mech, s2f: Dict[int, int], ev: Dict[str, object], stone_mat) -> None:
    rng = random.Random(77)
    contacts = mech.contacts
    body_keys = [k for k in next(iter(contacts.values())) if k.startswith("body.")] + [f"knee.{s}" for s in "LR"]
    f2s = {f: sf for sf, f in s2f.items()}

    grit: List[Tuple] = []   # (frame, p0, v0, size, tint)

    def point_vel(sf: int, key: str) -> Tuple[Vector, Vector]:
        a = contacts.get(sf, {}).get(key)
        b = contacts.get(sf + 1, {}).get(key)
        if a is None or b is None:
            return a, Vector((0.0, 0.0, 0.0))
        return a, (b - a) * FPS

    # 1. Grit and sand shaken off the armour as it pushes up, thinning after full height.
    lift_sf, full_sf = ev["lift_sf"], ev["full_sf"]
    for sf in range(lift_sf - 8, full_sf + 30):
        if sf not in s2f or sf + 1 not in contacts:
            continue
        k = 1.0 if sf <= full_sf else max(0.0, 1.0 - (sf - full_sf) / 30.0)
        for _ in range(int(round(14 * k))):
            key = rng.choice(body_keys)
            p, v = point_vel(sf, key)
            if p is None:
                continue
            off = Vector((rng.gauss(0, 1), rng.gauss(0, 1), rng.gauss(0, 1))).normalized() * rng.uniform(0.3, 1.6)
            fine = rng.random() < 0.65
            size = rng.uniform(0.04, 0.1) if fine else rng.uniform(0.12, 0.32)
            vel = v * 0.85 + Vector((rng.gauss(0, 0.5), rng.gauss(0, 0.5), rng.uniform(-0.5, 0.6)))
            tint = (0.42, 0.37, 0.3) if fine else (0.27, 0.25, 0.23)
            grit.append((s2f[sf], p + off, vel, size, tint))
    # 2. Clods and stones thrown up where the knee leaves the turf.
    knee = ev["knee"]
    f_lift = ev["lift"] or s2f.get(lift_sf)
    if f_lift:
        for _ in range(70):
            a = rng.uniform(0, math.tau)
            out = rng.uniform(1.0, 4.5)
            vel = Vector((math.cos(a) * out, math.sin(a) * out, rng.uniform(2.5, 8.0)))
            p = knee + Vector((rng.gauss(0, 0.9), rng.gauss(0, 0.9), 0.2))
            turf = rng.random() < 0.55
            size = rng.uniform(0.15, 0.55)
            tint = (0.2, 0.26, 0.1) if turf else (0.33, 0.31, 0.28)
            grit.append((f_lift + rng.randint(-1, 2), p, vel, size, tint))
    # 3. A spatter where the rear foot plants.
    if ev["plant"]:
        foot = ev["foot"]
        for _ in range(22):
            a = rng.uniform(0, math.tau)
            vel = Vector((math.cos(a) * rng.uniform(1.0, 3.0), math.sin(a) * rng.uniform(1.0, 3.0), rng.uniform(1.0, 4.0)))
            grit.append((ev["plant"], foot + Vector((rng.gauss(0, 1.0), rng.gauss(0, 1.0), 0.2)), vel, rng.uniform(0.1, 0.35), (0.25, 0.27, 0.15)))

    puffs: List[Tuple] = []   # (frame, p0, v0, r0, r1, life, alpha)

    def burst(f, at: Vector, n: int, speed: float, big: float, life: float, alpha: float):
        for _ in range(n):
            a = rng.uniform(0, math.tau)
            sp = rng.uniform(0.4, 1.0) * speed
            vel = Vector((math.cos(a) * sp, math.sin(a) * sp, rng.uniform(0.2, 1.2)))
            p = at + Vector((rng.gauss(0, 0.8), rng.gauss(0, 0.8), rng.uniform(0.2, 0.9)))
            puffs.append((f + rng.randint(0, 4), p, vel, rng.uniform(0.5, 1.0), big * rng.uniform(0.6, 1.2), life * rng.uniform(0.8, 1.2), alpha * rng.uniform(0.7, 1.0)))

    # Its landing, just before the reveal: slow dust still hanging round the knee and feet.
    f_first = min(s2f.values())
    first_sf = min(s2f)
    if first_sf in contacts:
        for key in [f"knee.{s}" for s in "LR"] + [f"ankle.{s}" for s in "LR"]:
            p = contacts[first_sf][key].copy()
            p.z = E.ground_h(p.x, p.y)
            burst(f_first - 10, p, 5, 2.5, 4.0, 4.5, 0.16)
    if f_lift:
        burst(f_lift, knee, 22, 4.5, 4.0, 3.4, 0.3)
    if ev["plant"]:
        burst(ev["plant"], ev["foot"], 14, 3.5, 3.0, 3.0, 0.26)
    if ev["full"]:
        for p in ev["feet"]:
            burst(ev["full"], p, 6, 2.0, 2.2, 2.6, 0.18)
    # Fine dust trailing off the body while it rises.
    for sf in range(lift_sf, full_sf + 6, 3):
        if sf in s2f and sf in contacts:
            key = rng.choice(body_keys)
            p = contacts[sf][key]
            puffs.append((s2f[sf], p + Vector((rng.gauss(0, 1), rng.gauss(0, 1), 0)), Vector((0, 0, -1.5)), 0.4, 1.8, 2.0, 0.18))

    _make_objects(coll, grit, puffs, stone_mat)


def _make_objects(coll, grit, puffs, stone_mat) -> None:
    rng = np.random.default_rng(5)
    # Grit: one cube per particle, randomly turned.
    n = len(grit)
    cube = np.array([[x, y, z] for x in (-0.5, 0.5) for y in (-0.5, 0.5) for z in (-0.5, 0.5)], dtype=np.float32)
    faces = [(0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3)]
    tmpl = np.zeros((n, 8, 3), dtype=np.float32)
    for i, g in enumerate(grit):
        q = rng.normal(size=4)
        q /= np.linalg.norm(q)
        w, x, y, z = q
        R = np.array([[1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)],
                      [2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)],
                      [2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)]], dtype=np.float32)
        squash = np.array([1.0, rng.uniform(0.6, 1.0), rng.uniform(0.4, 0.9)], dtype=np.float32)
        tmpl[i] = (cube * squash) @ R.T * g[3]
    me = bpy.data.meshes.new("VV_grit")
    me.from_pydata([(0, 0, HIDE_Z)] * (8 * n), [], [tuple(i * 8 + k for k in f) for i in range(n) for f in faces])
    tint = me.color_attributes.new("tint", "FLOAT_COLOR", "POINT")
    cols = np.repeat(np.array([list(g[4]) + [1.0] for g in grit], dtype=np.float32), 8, axis=0)
    tint.data.foreach_set("color", cols.ravel())
    grit_obj = bpy.data.objects.new("VV_grit", me)
    coll.objects.link(grit_obj)
    me.materials.append(grit_material())
    f0 = np.array([g[0] for g in grit], dtype=np.float32)
    p0 = np.array([tuple(g[1]) for g in grit], dtype=np.float32)
    v0 = np.array([tuple(g[2]) for g in grit], dtype=np.float32)
    floor = np.array([_floor(float(p[0]), float(p[1])) for p in p0], dtype=np.float32)
    tl = _land_time(p0[:, 2], v0[:, 2], floor)

    # Dust: soft icospheres.
    import bmesh
    bm = bmesh.new()
    bmesh.ops.create_icosphere(bm, subdivisions=2, radius=1.0)
    ico_v = np.array([tuple(v.co) for v in bm.verts], dtype=np.float32)
    ico_f = [tuple(v.index for v in f.verts) for f in bm.faces]
    bm.free()
    m = len(puffs)
    nv = len(ico_v)
    me2 = bpy.data.meshes.new("VV_dust")
    me2.from_pydata([(0, 0, HIDE_Z)] * (nv * m), [], [tuple(i * nv + k for k in f) for i in range(m) for f in ico_f])
    me2.shade_smooth()
    me2.attributes.new("fade", "FLOAT", "POINT")
    dust_obj = bpy.data.objects.new("VV_dust", me2)
    coll.objects.link(dust_obj)
    me2.materials.append(dust_material())
    dust_obj.visible_shadow = False
    d = {
        "f0": np.array([p[0] for p in puffs], dtype=np.float32),
        "p0": np.array([tuple(p[1]) for p in puffs], dtype=np.float32),
        "v0": np.array([tuple(p[2]) for p in puffs], dtype=np.float32),
        "r0": np.array([p[3] for p in puffs], dtype=np.float32),
        "r1": np.array([p[4] for p in puffs], dtype=np.float32),
        "life": np.array([p[5] for p in puffs], dtype=np.float32),
        "alpha": np.array([p[6] for p in puffs], dtype=np.float32),
    }
    _STATE.update({"grit": (grit_obj.name, f0, p0, v0, floor, tl, tmpl), "dust": (dust_obj.name, d, ico_v)})
    register()
    update(bpy.context.scene.frame_current)
    print(f"FX grit {n}, dust puffs {m}")


def update(frame: float) -> None:
    if "grit" not in _STATE:
        return
    name, f0, p0, v0, floor, tl, tmpl = _STATE["grit"]
    obj = bpy.data.objects.get(name)
    if obj is not None:
        tau = (frame - f0) / FPS
        live = tau >= 0.0
        t = np.minimum(np.maximum(tau, 0.0), tl)
        pos = p0 + v0 * t[:, None] + np.stack([np.zeros_like(t), np.zeros_like(t), -0.5 * GRAV * t * t], axis=1)
        pos[:, 2] = np.maximum(pos[:, 2], floor)
        verts = tmpl + pos[:, None, :]
        verts[~live] = (0.0, 0.0, HIDE_Z)
        obj.data.vertices.foreach_set("co", verts.astype(np.float32).ravel())
        obj.data.update()
    name, d, ico = _STATE["dust"]
    obj = bpy.data.objects.get(name)
    if obj is not None:
        tau = (frame - d["f0"]) / FPS
        live = (tau >= 0.0) & (tau < d["life"])
        t = np.maximum(tau, 0.0)
        drift = (1.0 - np.exp(-t / 0.7)) * 0.7
        wind = np.array([E.WIND.x * 1.3, E.WIND.y * 1.3, 0.35], dtype=np.float32)
        c = d["p0"] + d["v0"] * drift[:, None] + wind[None, :] * t[:, None]
        r = d["r0"] + d["r1"] * (1.0 - np.exp(-t / 0.9))
        a = d["alpha"] * np.clip(t / 0.15, 0.0, 1.0) * (1.0 - np.clip(t / d["life"], 0.0, 1.0)) ** 1.5
        verts = ico[None, :, :] * r[:, None, None] + c[:, None, :]
        verts[~live] = (0.0, 0.0, HIDE_Z)
        obj.data.vertices.foreach_set("co", verts.astype(np.float32).ravel())
        fade = np.repeat(np.where(live, a, 0.0).astype(np.float32), len(ico))
        obj.data.attributes["fade"].data.foreach_set("value", fade)
        obj.data.update()


def _handler(scene, depsgraph=None):
    update(scene.frame_current + scene.frame_subframe)


def register() -> None:
    hs = bpy.app.handlers.frame_change_pre
    for h in list(hs):
        if getattr(h, "__name__", "") == "_handler" and getattr(h, "__module__", "") == __name__:
            hs.remove(h)
    hs.append(_handler)


# --------------------------------------------------------------------------------------
# Materials
# --------------------------------------------------------------------------------------


def grit_material():
    mat, nb, out = E.new_material("VV_grit")
    attr = nb.node("ShaderNodeAttribute")
    attr.attribute_name = "tint"
    bsdf = nb.node("ShaderNodeBsdfPrincipled")
    nb.link(attr.outputs["Color"], bsdf.inputs["Base Color"])
    bsdf.inputs["Roughness"].default_value = 0.95
    nb.link(bsdf.outputs[0], out.inputs["Surface"])
    return mat


def dust_material():
    """Soft, sunlit dust: fades toward its silhouette and with the per-puff 'fade'."""
    mat, nb, out = E.new_material("VV_dust")
    attr = nb.node("ShaderNodeAttribute")
    attr.attribute_name = "fade"
    lw = nb.node("ShaderNodeLayerWeight")
    lw.inputs["Blend"].default_value = 0.5
    core = nb.math("POWER", nb.math("SUBTRACT", 1.0, lw.outputs["Facing"]), 3.0)
    tc = nb.node("ShaderNodeTexCoord")
    grain = nb.noise(tc.outputs["Object"], 0.6, detail=4.0, rough=0.6)
    alpha = nb.math("MULTIPLY", nb.math("MULTIPLY", core, attr.outputs["Fac"]), nb.maprange(grain, 0.35, 0.7, 0.0, 1.0))
    bsdf = nb.node("ShaderNodeBsdfPrincipled")
    bsdf.inputs["Base Color"].default_value = E.srgb("#b7a588")
    bsdf.inputs["Roughness"].default_value = 1.0
    nb.link(nb.math("MINIMUM", alpha, 1.0), bsdf.inputs["Alpha"])
    nb.link(bsdf.outputs[0], out.inputs["Surface"])
    mat.surface_render_method = "BLENDED"
    return mat
