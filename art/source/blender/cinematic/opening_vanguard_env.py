"""Opening cinematic, Vanguard segment ("The Vigil"): the environment.

A roofless gothic abbey church on a sea cliff, built procedurally and deterministically:

  * the seaward nave wall (ragged top, lancet windows, one great breach), two gable ends,
    buttresses, engaged shafts, hood moulds and the foundations of the vanished near wall;
  * terrain: a flagstoned nave giving way to grass, rolling green hills inland;
  * the cliff, the sea (Blender's ocean modifier) with surf at the cliff base;
  * a huge gnarled, rooty tree in the nave (NURBS strands, roots and leaves);
  * wind in the grass and leaves (animated displace modifiers, no simulation caches);
  * the sky: a CC0 Poly Haven HDRI with its sun clamped out, a matching sun lamp, and the
    faint purple vortex of the call.

Textures and the HDRI come from the shared CC0 cache (gw-cine-assets/vanguard_vigil, see
gw-cine-assets/LICENSES.md). Used by opening_vanguard.py; nothing here is loaded by the game.
"""

from __future__ import annotations

import math
import random
from pathlib import Path
from typing import Dict, List, Optional, Sequence, Tuple

import bpy
import bmesh
import numpy as np
from mathutils import Matrix, Vector, noise
from mathutils.geometry import tessellate_polygon

SCRIPT = Path(__file__).resolve()
REPO = SCRIPT.parents[4]
ASSETS = REPO.parent / "gw-cine-assets" / "vanguard_vigil"
HDRI = ASSETS / "kloofendal_48d_partly_cloudy_puresky" / "kloofendal_48d_partly_cloudy_puresky_4k.hdr"
# Measured from the HDRI (brightest pixel): azimuth atan2(dy, -dx) = 34.2 deg, elevation 47.9 deg.
HDRI_SUN_PHI = math.radians(34.2)

# --------------------------------------------------------------------------------------
# Layout (metres; z up). The nave runs along X; the sea is +Y; the camera side (-Y) is the
# vanished near wall. Ground level in the nave is z = 0.
# --------------------------------------------------------------------------------------

NAVE_X0, NAVE_X1 = -20.0, 20.0
NAVE_Y0, NAVE_Y1 = -5.5, 5.5      # inner faces of the (vanished) near wall and the seaward wall
WALL_T = 1.2
SEA_Z = -36.0
TREE_C = Vector((3.9, 0.0, 0.0))
# The worn footpath from the west door out across the headland.
FOOTPATH = [(-21.0, 0.0), (-26.0, 0.1), (-32.0, -1.4), (-40.0, -4.8), (-52.0, -10.5), (-66.0, -18.5), (-86.0, -30.0), (-120.0, -46.0)]
SUN_ELEV = math.radians(45.0)
SUN_AZ = math.radians(-130.0)     # atan2(y, x) of the horizontal direction toward the sun: landward, left
WIND = Vector((-0.35, -1.0, 0.0)).normalized()   # off the sea, inland


def sun_direction() -> Vector:
    """Unit vector from the scene toward the sun."""
    return Vector((math.cos(SUN_ELEV) * math.cos(SUN_AZ), math.cos(SUN_ELEV) * math.sin(SUN_AZ), math.sin(SUN_ELEV)))


PROMONTORY = (3.5, 11.0, 16.0)   # centre x, half-width, how far it reaches out (m)
MECH_PAD = None                  # (x, y, r): level turf where the mech kneels (set by the shot script)


def edge_y(x: float) -> float:
    """The cliff edge: wiggles, a headland curving out to sea on the right (+X) and a gentle
    bay on the left."""
    # v2: a broad turf promontory runs out beyond the breach, where the Vanguard kneels.
    return (13.5 + 1.4 * math.sin(0.11 * x + 0.5) + 0.8 * math.sin(0.29 * x + 1.9)
            + 0.0035 * max(0.0, x - 28.0) ** 2 + 0.0016 * max(0.0, -x - 34.0) ** 2
            + PROMONTORY[2] * math.exp(-((x - PROMONTORY[0]) / PROMONTORY[1]) ** 2))


def smooth(x: float) -> float:
    x = max(0.0, min(1.0, x))
    return x * x * (3.0 - 2.0 * x)


def n2(x: float, y: float, z: float = 0.0) -> float:
    return noise.noise(Vector((x, y, z)))


def path_dist(x: float, y: float) -> float:
    best = 1e9
    for (ax, ay), (bx, by) in zip(FOOTPATH, FOOTPATH[1:]):
        vx, vy = bx - ax, by - ay
        t = max(0.0, min(1.0, ((x - ax) * vx + (y - ay) * vy) / (vx * vx + vy * vy)))
        best = min(best, math.hypot(x - ax - vx * t, y - ay - vy * t))
    return best


def flat_zone(x: float, y: float) -> float:
    """Distance (m) outside the level ground: the nave with a margin, and the threshold
    where he walks in."""
    dn = math.hypot(max(0.0, abs(x) - 22.7), max(0.0, y - 8.0, -y - 8.2))
    dd = math.hypot(max(0.0, -21.0 - x - 6.0, x + 21.0), max(0.0, abs(y) - 2.0)) if x < -20.0 else 99.0
    dp = max(0.0, math.hypot(x - MECH_PAD[0], y - MECH_PAD[1]) - MECH_PAD[2]) if MECH_PAD else 99.0
    return min(dn, dd, dp)


def ground_h(x: float, y: float) -> float:
    """Level round the abbey; uneven turf beyond it, rolling hills inland, a lip that
    rounds over at the cliff edge."""
    dx = max(0.0, abs(x) - 26.0)
    dy = max(0.0, -y - 12.0)
    d = math.hypot(dx, dy)
    w = smooth((d - 4.0) / 70.0)
    hills = 10.0 * n2(x * 0.005, y * 0.005, 0.3) + 3.5 * n2(x * 0.017, y * 0.017, 1.7) + 4.0 * w
    lip = edge_y(x) - y
    drop = -0.45 * (1.0 - smooth(lip / 3.5))
    turf = smooth(flat_zone(x, y) / 7.0)
    bumps = (0.75 * n2(x * 0.07, y * 0.07, 11.0) + 0.3 * n2(x * 0.22, y * 0.22, 12.0) + 0.08 * n2(x * 0.9, y * 0.9, 13.0)) * turf
    # The footpath is worn a little into the turf.
    worn = -0.08 * (1.0 - smooth(path_dist(x, y) / 1.4)) * turf
    return w * hills + bumps + worn + drop


def srgb(hex_color: str, scale: float = 1.0) -> Tuple[float, float, float, float]:
    value = hex_color.lstrip("#")
    out = []
    for i in (0, 2, 4):
        c = int(value[i:i + 2], 16) / 255.0
        out.append((c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4) * scale)
    return (out[0], out[1], out[2], 1.0)


# --------------------------------------------------------------------------------------
# Node helpers
# --------------------------------------------------------------------------------------


class NB:
    """Terse node-tree builder: every call returns output sockets, inputs take sockets or values."""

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

    def mix(self, fac, a, b, blend: str = "MIX", kind: str = "RGBA", clamp: bool = False):
        n = self.node("ShaderNodeMix", data_type=kind, blend_type=blend, clamp_result=clamp)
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

    def attr(self, name: str, out: str = "Fac"):
        n = self.node("ShaderNodeAttribute", attribute_type="GEOMETRY", attribute_name=name)
        return n.outputs[out]

    def maprange(self, x, a0, a1, b0, b1, clamp: bool = True, smooth_step: bool = False):
        n = self.node("ShaderNodeMapRange", clamp=clamp)
        if smooth_step:
            n.interpolation_type = "SMOOTHSTEP"
        self.put(n.inputs["Value"], x)
        self.put(n.inputs["From Min"], a0)
        self.put(n.inputs["From Max"], a1)
        self.put(n.inputs["To Min"], b0)
        self.put(n.inputs["To Max"], b1)
        return n.outputs["Result"]

    def coords(self, kind: str = "Object"):
        n = self.node("ShaderNodeTexCoord")
        return n.outputs[kind]

    def principled(self, **inputs):
        bsdf = self.node("ShaderNodeBsdfPrincipled")
        for key, value in inputs.items():
            self.put(bsdf.inputs[key.replace("_", " ")], value)
        return bsdf

    def bump(self, height, strength: float, distance: float = 0.02, normal=None):
        b = self.node("ShaderNodeBump")
        b.inputs["Strength"].default_value = strength
        b.inputs["Distance"].default_value = distance
        self.link(height, b.inputs["Height"])
        if normal is not None:
            self.link(normal, b.inputs["Normal"])
        return b.outputs[0]

    def image(self, path: Path, vec, colour: bool = True, box: bool = False):
        n = self.node("ShaderNodeTexImage")
        img = bpy.data.images.get(path.name) or bpy.data.images.load(str(path), check_existing=True)
        if not colour:
            img.colorspace_settings.name = "Non-Color"
        n.image = img
        if box:
            n.projection = "BOX"
            n.projection_blend = 0.3
        self.put(n.inputs["Vector"], vec)
        return n.outputs["Color"]


HAZE = (0.58, 0.68, 0.84, 1.0)


def with_haze(nb: NB, shader_socket, start: float = 60.0, end: float = 2500.0, most: float = 0.7):
    """Aerial perspective by camera distance: the surface fades into a lit haze."""
    cam = nb.node("ShaderNodeCameraData")
    k = nb.math("MULTIPLY", nb.math("POWER", nb.maprange(cam.outputs["View Distance"], start, end, 0.0, 1.0), 0.75), most)
    em = nb.node("ShaderNodeEmission")
    em.inputs["Color"].default_value = HAZE
    em.inputs["Strength"].default_value = 1.6
    mix = nb.node("ShaderNodeMixShader")
    nb.link(k, mix.inputs[0])
    nb.link(shader_socket, mix.inputs[1])
    nb.link(em.outputs[0], mix.inputs[2])
    return mix.outputs[0]


def new_material(name: str):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    mat.node_tree.nodes.clear()
    nb = NB(mat.node_tree)
    out = nb.node("ShaderNodeOutputMaterial")
    return mat, nb, out


def texset(nb: NB, name: str, vec, box: bool = False) -> Dict[str, object]:
    folder = ASSETS / name
    return {
        "col": nb.image(folder / f"{name}_diff_2k.jpg", vec, True, box),
        "rough": nb.image(folder / f"{name}_rough_2k.jpg", vec, False, box),
        "disp": nb.image(folder / f"{name}_disp_2k.jpg", vec, False, box),
        "ao": nb.image(folder / f"{name}_ao_2k.jpg", vec, False, box),
    }


def bw(nb: NB, colour_socket):
    n = nb.node("ShaderNodeRGBToBW")
    nb.link(colour_socket, n.inputs[0])
    return n.outputs[0]


# --------------------------------------------------------------------------------------
# Materials
# --------------------------------------------------------------------------------------


def stone_material():
    """Weathered buff sandstone: CC0 masonry, darker and greener toward the ground, moss on
    the tops of walls and fallen blocks."""
    mat, nb, out = new_material("VV_stone")
    obj = nb.coords("Object")
    vec = nb.vmath("SCALE", obj, scale=1.0 / 3.2)
    t = texset(nb, "medieval_blocks_03", vec, box=True)
    _, _, z = nb.sep(obj)
    world = nb.coords("Object")
    grey = bw(nb, t["col"])
    col = nb.mix(0.6, t["col"], grey)
    col = nb.mix(0.5, col, srgb("#b9b09c"), blend="MULTIPLY")
    col = nb.mix(0.3, col, srgb("#cfc4aa"), blend="OVERLAY")
    stain = nb.noise(nb.vmath("MULTIPLY", world, (0.6, 0.6, 0.12)), 1.0, detail=4.0)
    col = nb.mix(nb.maprange(stain, 0.45, 0.75, 0.0, 0.35), col, srgb("#4a4436"), blend="MULTIPLY")
    damp = nb.maprange(z, 0.0, 1.6, 0.45, 0.0)
    col = nb.mix(damp, col, srgb("#3a3a26"), blend="MULTIPLY")
    geo = nb.node("ShaderNodeNewGeometry")
    _, _, nz = nb.sep(geo.outputs["Normal"])
    moss_n = nb.noise(nb.vmath("SCALE", world, scale=1.0), 1.4, detail=5.0, rough=0.6)
    moss = nb.math("MULTIPLY", nb.maprange(nz, 0.55, 0.85, 0.0, 1.0), nb.maprange(moss_n, 0.42, 0.58, 0.0, 1.0))
    moss = nb.math("MAXIMUM", moss, nb.math("MULTIPLY", nb.maprange(z, 0.0, 0.8, 0.5, 0.0), nb.maprange(moss_n, 0.5, 0.62, 0.0, 1.0)))
    col = nb.mix(moss, col, srgb("#4f6a26"))
    col = nb.mix(nb.maprange(bw(nb, t["ao"]), 0.0, 1.0, 0.6, 0.0), col, (0.0, 0.0, 0.0, 1.0), blend="MULTIPLY")
    bsdf = nb.principled(Base_Color=col, Roughness=nb.maprange(bw(nb, t["rough"]), 0.0, 1.0, 0.7, 0.98), Specular_IOR_Level=0.3)
    nb.link(nb.bump(bw(nb, t["disp"]), 0.9, 0.05), bsdf.inputs["Normal"])
    nb.link(with_haze(nb, bsdf.outputs[0], 80.0, 2500.0, 0.6), out.inputs["Surface"])
    return mat


def ground_material():
    """Flagstones in the nave, grass everywhere else, mixed by the 'grassmask' attribute;
    large-scale colour variation hides tiling on the hills."""
    mat, nb, out = new_material("VV_ground")
    obj = nb.coords("Object")
    stone = texset(nb, "stone_tiles_02", nb.vmath("SCALE", obj, scale=1.0 / 2.6))
    grass = texset(nb, "leafy_grass", nb.vmath("SCALE", obj, scale=1.0 / 2.2))
    macro = nb.noise(nb.vmath("SCALE", obj, scale=1.0), 0.02, detail=3.0)
    meso = nb.noise(nb.vmath("SCALE", obj, scale=1.0), 0.12, detail=3.0)
    gbw = bw(nb, grass["col"])
    gcol = nb.mix(nb.maprange(gbw, 0.05, 0.5, 0.0, 1.0), srgb("#2f5216"), srgb("#86b048"))
    gcol = nb.mix(0.35, gcol, grass["col"])
    gcol = nb.mix(nb.maprange(macro, 0.35, 0.65, 0.0, 0.5), gcol, srgb("#9fb850"), blend="OVERLAY")
    gcol = nb.mix(nb.maprange(meso, 0.4, 0.7, 0.0, 0.35), gcol, srgb("#3f5a20"), blend="MULTIPLY")
    scol = nb.mix(0.35, stone["col"], srgb("#c4b498"), blend="MULTIPLY")
    scol = nb.mix(nb.maprange(meso, 0.3, 0.7, 0.0, 0.3), scol, srgb("#5d5a3c"), blend="MULTIPLY")
    mask = nb.attr("grassmask")
    # Grass creeps into the joints first: the stone's height map gates the mix.
    joints = nb.maprange(bw(nb, stone["disp"]), 0.15, 0.45, 0.35, -0.35)
    m = nb.math("ADD", mask, joints, clamp=True)
    m = nb.maprange(m, 0.35, 0.65, 0.0, 1.0)
    # Wildflowers: daisies, buttercups and thrift as specks in the turf.
    specks = nb.voronoi(nb.vmath("SCALE", obj, scale=1.0), 9.0, "F1")
    pick = nb.voronoi(nb.vmath("SCALE", obj, scale=1.0), 9.0, "F1", output="Color")
    pr, pg, _ = nb.sep(pick)
    flower = nb.math("MULTIPLY", nb.maprange(specks, 0.04, 0.02, 0.0, 1.0), nb.math("GREATER_THAN", pg, 0.72))
    fcol = nb.mix(nb.math("GREATER_THAN", pr, 0.6), nb.mix(nb.math("GREATER_THAN", pr, 0.3), srgb("#f2f0e6"), srgb("#f2c933")), srgb("#e79ab8"))
    gcol = nb.mix(nb.math("MULTIPLY", flower, nb.maprange(macro, 0.3, 0.6, 0.4, 1.0)), gcol, fcol)
    col = nb.mix(m, scol, gcol)
    # The worn footpath: bare earth with grass at its edges.
    pm = nb.math("MULTIPLY", nb.attr("pathmask"), nb.maprange(meso, 0.2, 0.8, 0.75, 1.0))
    dirt = nb.mix(nb.maprange(bw(nb, grass["disp"]), 0.2, 0.8, 0.0, 1.0), srgb("#6b5a41"), srgb("#8e7a5a"))
    col = nb.mix(pm, col, dirt)
    # Bare rock breaking through the turf toward the cliff edge.
    rt = texset(nb, "rock_face_03", nb.vmath("SCALE", obj, scale=1.0 / 5.0))
    rm = nb.maprange(nb.math("ADD", nb.attr("rockmask"), nb.math("MULTIPLY", bw(nb, rt["disp"]), 0.5)), 0.55, 0.75, 0.0, 1.0)
    col = nb.mix(rm, col, nb.mix(0.4, rt["col"], srgb("#9a8d74"), blend="MULTIPLY"))
    rough = nb.mix(m, nb.maprange(bw(nb, stone["rough"]), 0, 1, 0.65, 0.95), 0.9, kind="FLOAT")
    height = nb.mix(m, bw(nb, stone["disp"]), nb.math("MULTIPLY", bw(nb, grass["disp"]), 0.6), kind="FLOAT")
    height = nb.mix(rm, height, nb.math("MULTIPLY", bw(nb, rt["disp"]), 1.6), kind="FLOAT")
    bsdf = nb.principled(Base_Color=col, Roughness=rough, Specular_IOR_Level=0.3)
    nb.link(nb.bump(height, 0.7, 0.03), bsdf.inputs["Normal"])
    nb.link(with_haze(nb, bsdf.outputs[0]), out.inputs["Surface"])
    return mat


def cliff_material():
    mat, nb, out = new_material("VV_cliff")
    obj = nb.coords("Object")
    t = texset(nb, "rock_face_03", nb.vmath("SCALE", obj, scale=1.0 / 7.0), box=True)
    _, _, z = nb.sep(obj)
    strata = nb.noise(nb.vmath("MULTIPLY", obj, (0.05, 0.05, 0.9)), 1.0, detail=3.0)
    col = nb.mix(0.4, t["col"], srgb("#a39478"), blend="MULTIPLY")
    col = nb.mix(nb.maprange(strata, 0.4, 0.7, 0.0, 0.5), col, srgb("#6b5b47"), blend="MULTIPLY")
    wet = nb.maprange(z, SEA_Z + 1.0, SEA_Z + 4.5, 1.0, 0.0)
    col = nb.mix(nb.math("MULTIPLY", wet, 0.75), col, srgb("#1d1a16"))
    geo = nb.node("ShaderNodeNewGeometry")
    _, _, nz = nb.sep(geo.outputs["Normal"])
    gn = nb.noise(obj, 0.5, detail=4.0)
    green = nb.math("MULTIPLY", nb.maprange(nz, 0.45, 0.75, 0.0, 1.0), nb.maprange(gn, 0.4, 0.55, 0.0, 1.0))
    green = nb.math("MAXIMUM", green, nb.math("MULTIPLY", nb.maprange(z, -2.2, -0.6, 0.0, 1.0), nb.maprange(nz, 0.1, 0.5, 0.0, 1.0)))
    col = nb.mix(green, col, srgb("#4f7426"))
    bsdf = nb.principled(Base_Color=col, Roughness=nb.maprange(wet, 0.0, 1.0, 0.92, 0.35), Specular_IOR_Level=0.35)
    nb.link(nb.bump(bw(nb, t["disp"]), 1.0, 0.25), bsdf.inputs["Normal"])
    nb.link(with_haze(nb, bsdf.outputs[0], 80.0, 2500.0, 0.65), out.inputs["Surface"])
    return mat


def sea_material():
    """Deep blue-green water, a turquoise lift in the shallows, ocean-modifier foam on the
    crests and a churned band of surf against the cliff ('coast' attribute, metres)."""
    mat, nb, out = new_material("VV_sea")
    obj = nb.coords("Object")
    tn = nb.node("ShaderNodeValue", name="time", label="time")
    coast = nb.attr("coast")
    foam_attr = nb.attr("foam", out="Fac")
    churn = nb.noise(obj, 0.22, detail=6.0, rough=0.65, dims="4D", w=tn.outputs[0])
    band = nb.maprange(coast, 1.0, 13.0, 1.0, 0.0)
    surf = nb.math("MULTIPLY", band, nb.maprange(churn, nb.maprange(band, 0.0, 1.0, 0.62, 0.38), 0.66, 0.0, 1.0))
    crest = nb.maprange(foam_attr, 0.35, 0.9, 0.0, 0.85)
    foam = nb.math("MAXIMUM", surf, crest)
    shallow = nb.maprange(coast, 0.0, 40.0, 1.0, 0.0)
    water = nb.mix(shallow, srgb("#0b2d40"), srgb("#1f6f73"))
    col = nb.mix(foam, water, srgb("#eef4f2"))
    bsdf = nb.principled(Base_Color=col, Roughness=nb.maprange(foam, 0.0, 1.0, 0.04, 0.7), IOR=1.33, Specular_IOR_Level=0.5)
    ripples = nb.noise(nb.vmath("MULTIPLY", obj, (1.0, 1.6, 1.0)), 0.9, detail=6.0, dims="4D", w=nb.math("MULTIPLY", tn.outputs[0], 0.6))
    nb.link(nb.bump(ripples, 0.25, 0.3), bsdf.inputs["Normal"])
    nb.link(with_haze(nb, bsdf.outputs[0], 150.0, 4000.0, 0.75), out.inputs["Surface"])
    return mat


def bark_material():
    mat, nb, out = new_material("VV_bark")
    obj = nb.coords("Object")
    furrow = nb.noise(nb.vmath("MULTIPLY", obj, (7.0, 7.0, 1.4)), 1.0, detail=6.0, rough=0.62, distortion=0.6)
    knots = nb.voronoi(nb.vmath("SCALE", obj, scale=1.0), 2.5, "F1")
    fine = nb.noise(obj, 18.0, detail=4.0)
    col = nb.mix(nb.maprange(furrow, 0.35, 0.7, 0.0, 1.0), srgb("#2b2219"), srgb("#6e6150"))
    col = nb.mix(nb.maprange(fine, 0.3, 0.7, 0.0, 0.4), col, srgb("#8f8470"), blend="OVERLAY")
    geo = nb.node("ShaderNodeNewGeometry")
    _, _, nz = nb.sep(geo.outputs["Normal"])
    mossn = nb.noise(obj, 1.2, detail=4.0)
    moss = nb.math("MULTIPLY", nb.maprange(nz, 0.55, 0.95, 0.0, 0.8), nb.maprange(mossn, 0.5, 0.65, 0.0, 1.0))
    col = nb.mix(moss, col, srgb("#4b6822"))
    h = nb.math("ADD", nb.math("MULTIPLY", furrow, 1.0), nb.math("MULTIPLY", nb.maprange(knots, 0.0, 0.25, -0.4, 0.0), 1.0))
    bsdf = nb.principled(Base_Color=col, Roughness=0.88, Specular_IOR_Level=0.25)
    nb.link(nb.bump(nb.math("ADD", h, nb.math("MULTIPLY", fine, 0.3)), 0.9, 0.04), bsdf.inputs["Normal"])
    nb.link(bsdf.outputs[0], out.inputs["Surface"])
    return mat


def leaf_material():
    """Leaf cards: a pointed oval cut from the card's UVs, translucent in the sun."""
    mat, nb, out = new_material("VV_leaf")
    uv = nb.coords("UV")
    u, v, _ = nb.sep(uv)
    half = nb.math("MULTIPLY", nb.math("POWER", nb.math("SINE", nb.math("MULTIPLY", v, math.pi)), 0.75), 0.46)
    inside = nb.math("LESS_THAN", nb.math("ABSOLUTE", nb.math("SUBTRACT", u, 0.5)), half)
    var = nb.attr("leafvar")
    col = nb.mix(var, srgb("#3f6a1c"), srgb("#86a63a"))
    bsdf = nb.principled(Base_Color=col, Roughness=0.55, Specular_IOR_Level=0.35)
    tr = nb.node("ShaderNodeBsdfTranslucent")
    nb.put(tr.inputs["Color"], nb.mix(0.0, col, srgb("#a8c84a")))
    leaf = nb.node("ShaderNodeMixShader")
    leaf.inputs[0].default_value = 0.3
    nb.link(bsdf.outputs[0], leaf.inputs[1])
    nb.link(tr.outputs[0], leaf.inputs[2])
    transp = nb.node("ShaderNodeBsdfTransparent")
    cut = nb.node("ShaderNodeMixShader")
    nb.link(inside, cut.inputs[0])
    nb.link(transp.outputs[0], cut.inputs[1])
    nb.link(leaf.outputs[0], cut.inputs[2])
    nb.link(cut.outputs[0], out.inputs["Surface"])
    mat.surface_render_method = "DITHERED"
    mat.use_backface_culling = False
    return mat


def grass_material():
    mat, nb, out = new_material("VV_grass")
    uv = nb.coords("UV")
    _, v, _ = nb.sep(uv)
    var = nb.attr("bladevar")
    base = nb.mix(var, srgb("#33501a"), srgb("#4f6e22"))
    tip = nb.mix(var, srgb("#8aa83e"), srgb("#c2be6a"))
    col = nb.mix(nb.math("POWER", v, 1.3), base, tip)
    # About one blade in twenty carries a flower head at its tip.
    fl = nb.math("MULTIPLY", nb.math("LESS_THAN", var, 0.05), nb.math("GREATER_THAN", v, 0.8))
    fcol = nb.mix(nb.math("GREATER_THAN", var, 0.033), nb.mix(nb.math("GREATER_THAN", var, 0.016), srgb("#f4f1e8"), srgb("#f0c62c")), srgb("#d986b0"))
    col = nb.mix(fl, col, fcol)
    bsdf = nb.principled(Base_Color=col, Roughness=0.6, Specular_IOR_Level=0.3)
    tr = nb.node("ShaderNodeBsdfTranslucent")
    nb.put(tr.inputs["Color"], col)
    mix = nb.node("ShaderNodeMixShader")
    mix.inputs[0].default_value = 0.3
    nb.link(bsdf.outputs[0], mix.inputs[1])
    nb.link(tr.outputs[0], mix.inputs[2])
    nb.link(mix.outputs[0], out.inputs["Surface"])
    mat.use_backface_culling = False
    return mat


def ramp(nb, fac, stops, interp: str = "EASE"):
    node = nb.node("ShaderNodeValToRGB")
    cr = node.color_ramp
    cr.interpolation = interp
    cr.elements[0].position, cr.elements[0].color = stops[0][0], (*stops[0][1], 1.0)
    cr.elements[-1].position, cr.elements[-1].color = stops[-1][0], (*stops[-1][1], 1.0)
    for pos, rgb in stops[1:-1]:
        cr.elements.new(pos).color = (*rgb, 1.0)
    nb.put(node.inputs["Fac"], fac)
    return node.outputs["Color"]


def vortex_material():
    """The call: a faint violet spiral in the sky, additive over the daylight. Its 'level'
    value node is keyed by the shot script; 'spin' turns it."""
    mat, nb, out = new_material("VV_vortex")
    uv = nb.coords("UV")
    level = nb.node("ShaderNodeValue", name="level", label="level")
    spin = nb.node("ShaderNodeValue", name="spin", label="spin")
    u, v, _ = nb.sep(uv)
    x = nb.math("SUBTRACT", u, 0.5)
    y = nb.math("SUBTRACT", v, 0.5)
    r = nb.math("MAXIMUM", nb.math("SQRT", nb.math("ADD", nb.math("MULTIPLY", x, x), nb.math("MULTIPLY", y, y))), 0.002)
    ang = nb.math("ARCTAN2", y, x)
    logr = nb.math("LOGARITHM", r, math.e)
    swirl = nb.math("ADD", nb.math("ADD", ang, nb.math("MULTIPLY", logr, 3.2)), spin.outputs[0])
    coord = nb.comb(nb.math("MULTIPLY", nb.math("COSINE", swirl), nb.math("MULTIPLY", r, 6.0)), nb.math("MULTIPLY", nb.math("SINE", swirl), nb.math("MULTIPLY", r, 6.0)), nb.math("MULTIPLY", spin.outputs[0], 0.2))
    arms = nb.math("MULTIPLY", nb.math("ADD", nb.math("SINE", nb.math("MULTIPLY", swirl, 3.0)), 1.0), 0.5)
    clouds = nb.noise(coord, 1.6, detail=6.0, rough=0.6, distortion=0.4)
    body = nb.math("MULTIPLY", nb.maprange(clouds, 0.35, 0.75, 0.0, 1.0), nb.maprange(arms, 0.1, 1.0, 0.25, 1.0))
    falloff = nb.math("MULTIPLY", nb.maprange(r, 0.08, 0.5, 1.0, 0.0, smooth_step=True), nb.maprange(r, 0.0, 0.06, 0.25, 1.0))
    eye = nb.maprange(r, 0.0, 0.05, 1.0, 0.0, smooth_step=True)
    amount = nb.math("MULTIPLY", nb.math("ADD", nb.math("MULTIPLY", body, falloff), nb.math("MULTIPLY", eye, 0.6)), level.outputs[0])
    # v2: the violet of the Well in the Rite, the cold open and the logo (the look test's
    # band ramp): deep violet arms, mid violet, a pale lavender core.
    col = ramp(nb, nb.math("ADD", nb.math("MULTIPLY", body, 0.55), nb.maprange(r, 0.0, 0.3, 0.45, 0.0)),
                  [(0.0, (0.12, 0.06, 0.34)), (0.35, (0.33, 0.22, 0.76)), (0.7, (0.56, 0.45, 0.98)), (1.0, (0.85, 0.8, 1.0))], "EASE")
    em = nb.node("ShaderNodeEmission")
    nb.link(col, em.inputs["Color"])
    nb.link(amount, em.inputs["Strength"])
    tr = nb.node("ShaderNodeBsdfTransparent")
    # The arms also filter the blue sky toward violet, so they read as purple, not white.
    nb.put(tr.inputs["Color"], nb.mix(nb.math("MINIMUM", nb.math("MULTIPLY", amount, 0.6), 0.9), (1.0, 1.0, 1.0, 1.0), (0.42, 0.22, 0.72, 1.0)))
    add = nb.node("ShaderNodeAddShader")
    nb.link(tr.outputs[0], add.inputs[0])
    nb.link(em.outputs[0], add.inputs[1])
    nb.link(add.outputs[0], out.inputs["Surface"])
    mat.surface_render_method = "BLENDED"
    return mat


# --------------------------------------------------------------------------------------
# Mesh helpers
# --------------------------------------------------------------------------------------


def mesh_object(name: str, verts, faces, material, collection, smooth_shade: bool = False, uvs=None):
    me = bpy.data.meshes.new(name)
    me.from_pydata([tuple(v) for v in verts], [], [tuple(f) for f in faces])
    me.validate(clean_customdata=False)
    if uvs is not None:
        layer = me.uv_layers.new(name="UVMap")
        layer.data.foreach_set("uv", np.asarray(uvs, dtype=np.float32).ravel())
    if smooth_shade:
        me.shade_smooth()
    obj = bpy.data.objects.new(name, me)
    collection.objects.link(obj)
    if material is not None:
        me.materials.append(material)
    return obj


def bm_object(name: str, bm, material, collection, smooth_shade: bool = False):
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    if smooth_shade:
        me.shade_smooth()
    obj = bpy.data.objects.new(name, me)
    collection.objects.link(obj)
    if material is not None:
        me.materials.append(material)
    return obj


def add_box(bm, centre, size, rot_z: float = 0.0, rot=None):
    m = Matrix.Translation(Vector(centre))
    if rot is not None:
        m = m @ rot.to_4x4()
    else:
        m = m @ Matrix.Rotation(rot_z, 4, "Z")
    m = m @ Matrix.Diagonal((size[0], size[1], size[2], 1.0))
    bmesh.ops.create_cube(bm, size=1.0, matrix=m)


def solid_from_outline(bm, loops2d: Sequence[Sequence[Tuple[float, float]]], plane: str, d0: float, d1: float) -> None:
    """Extrude an elevation (outer loop plus hole loops, 2D) through [d0, d1].
    plane 'XZ': 2D (x, z), depth along y.  plane 'YZ': 2D (y, z), depth along x."""

    def p3(a: float, b: float, d: float) -> Vector:
        return Vector((a, d, b)) if plane == "XZ" else Vector((d, a, b))

    flat = [p for loop in loops2d for p in loop]
    tris = tessellate_polygon([[Vector((a, b, 0.0)) for a, b in loop] for loop in loops2d])
    front = [bm.verts.new(p3(a, b, d0)) for a, b in flat]
    back = [bm.verts.new(p3(a, b, d1)) for a, b in flat]
    for tri in tris:
        try:
            bm.faces.new([front[i] for i in tri])
            bm.faces.new([back[i] for i in reversed(tri)])
        except ValueError:
            pass
    start = 0
    for loop in loops2d:
        n = len(loop)
        for i in range(n):
            a, b = start + i, start + (i + 1) % n
            try:
                bm.faces.new([front[a], front[b], back[b], back[a]])
            except ValueError:
                pass
        start += n


def pointed_arch(cx: float, width: float, sill: float, spring: float, steps: int = 10, jag: float = 0.0, rng=None) -> List[Tuple[float, float]]:
    """A lancet opening, counter-clockwise: sill, right jamb, the two arcs (centres on the
    opposite jambs, an equilateral arch), left jamb."""
    h = width / 2.0
    r = width
    pts = [(cx - h, sill), (cx + h, sill), (cx + h, spring)]
    apex_ang = math.acos(0.5)
    for i in range(1, steps + 1):
        a = apex_ang * i / steps
        pts.append((cx - h + r * math.cos(a), spring + r * math.sin(a)))
    for i in range(steps - 1, -1, -1):
        a = apex_ang * i / steps
        pts.append((cx + h - r * math.cos(a), spring + r * math.sin(a)))
    if jag and rng is not None:
        pts = [(x + rng.uniform(-jag, jag), z + rng.uniform(-jag, jag)) for x, z in pts]
    return pts


def wall_top(x0: float, x1: float, base: float, rng, floor_fn=None, step: float = 0.45, ceil_fn=None) -> List[Tuple[float, float]]:
    """A ragged masonry top from x1 back to x0, broken in courses (0.32 m)."""
    pts = []
    n = int(abs(x1 - x0) / step)
    for i in range(n + 1):
        x = x1 + (x0 - x1) * i / n
        h = base + 1.1 * n2(x * 0.31, 2.0) + 1.7 * n2(x * 0.07, 7.0)
        if floor_fn is not None:
            h = max(h, floor_fn(x))
        if ceil_fn is not None:
            h = min(h, ceil_fn(x))
        h = round(h / 0.32) * 0.32 + rng.uniform(-0.05, 0.05)
        pts.append((x + rng.uniform(-0.08, 0.08), h))
    return pts


# --------------------------------------------------------------------------------------
# The abbey
# --------------------------------------------------------------------------------------


class Abbey:
    def __init__(self, breach_x: Tuple[float, float]):
        self.breach = breach_x
        self.windows: List[Tuple[float, float, float, float]] = []   # cx, width, sill, spring (seaward wall)


def build_abbey(coll, stone, breach_x: Tuple[float, float], keepout: Sequence[Tuple[float, float, float]]) -> Abbey:
    rng = random.Random(41)
    ab = Abbey(breach_x)
    bx0, bx1 = breach_x
    cx0, cx1 = -14.6, bx0 - 1.3      # these bays have fallen to a few courses
    bc = 0.5 * (bx0 + bx1)
    # Seaward wall windows: one lancet per 5 m bay, except where the breach is.
    bays = [-17.5, -12.5, -7.5, -2.5, 2.5, 7.5, 12.5, 17.5]
    holes = []
    for cx in bays:
        if bx0 - 1.6 < cx < bx1 + 8.5 or cx0 - 1.2 < cx < cx1 + 1.2:
            continue
        broken = cx in (-7.5, 12.5)
        sill = 2.2 if broken else 3.4
        w = 2.3 if not broken else 2.7
        ab.windows.append((cx, w, sill, 12.2))
        holes.append(pointed_arch(cx, w, sill, 12.2, jag=0.18 if broken else 0.0, rng=rng))
    # v2: the breach is open to the sky (the old window and the wall above it fell), so the
    # mech's head shows above it from inside the nave. The outline steps down into it to a
    # ragged sill of rubble a knee high (ceil_fn below); no hole is cut.
    bw_ = bx1 - bx0
    arch = pointed_arch(bc, min(3.6, bw_ * 0.55), 0.0, 11.6)[2:-1]   # the arch head only
    br = [(bx0 + 0.1, 0.65)]
    for i in range(1, 9):
        x = bx0 + bw_ * i / 9
        br.append((x + rng.uniform(-0.15, 0.15), 0.55 + 0.35 * abs(n2(x * 0.7, 3.0)) + rng.uniform(0, 0.2)))
    br.append((bx1 - 0.1, 0.8))
    right = [(bx1 - 0.05 - 0.25 * i / 6 + rng.uniform(-0.25, 0.25), 0.8 + (10.6 * i / 6)) for i in range(1, 7)]
    left = [(bx0 + 0.05 + 0.25 * i / 6 + rng.uniform(-0.25, 0.25), 0.8 + (10.6 * i / 6)) for i in range(6, 0, -1)]
    breach = br + right + arch + left
    ab.breach_poly = breach

    def floor_fn(x: float) -> float:
        lo = 15.0
        for cx, w, sill, spring in ab.windows:
            if abs(x - cx) < w * 0.5 + 0.6:
                lo = max(lo, spring + w * 0.87 + 1.0)
        if x > 17.5:
            lo = max(lo, 20.5)
        if x < -18.0:
            lo = max(lo, 19.0)
        return lo

    def ceil_fn(x: float) -> float:
        # Stepped masonry down into the collapse and back up.
        k = min(smooth((x - (cx0 - 1.5)) / 2.5), smooth(((cx1 + 1.5) - x) / 2.5))
        c = 99.0 if k <= 0.0 else 17.5 - k * (17.5 - (4.6 + 1.2 * abs(n2(x * 0.5, 4.0))))
        kb = min(smooth((x - (bx0 - 1.4)) / 1.4), smooth(((bx1 + 1.4) - x) / 1.4))
        if kb > 0.0:
            c = min(c, 17.5 - kb * (17.5 - (0.7 + 0.35 * abs(n2(x * 0.7, 3.0)))))
        # v2: the bays east of the breach are broken down to about 10 m, so the machine
        # stands well clear above them from the far wide.
        if x > bx1:
            c = min(c, 17.5 - 7.5 * (1.0 - smooth((x - (bx1 + 4.5)) / 3.5)) + 0.8 * n2(x * 0.6, 9.0))
        return c

    x0, x1 = NAVE_X0 - WALL_T, NAVE_X1 + WALL_T
    outer = [(x0, -0.8), (x1, -0.8)] + wall_top(x0, x1, 16.8, rng, floor_fn, ceil_fn=ceil_fn)
    bm = bmesh.new()
    solid_from_outline(bm, [outer] + holes, "XZ", NAVE_Y1, NAVE_Y1 + WALL_T)
    # West gable (x0..-20): door notch in the outline, a great window above, the near end
    # crumbling where the near wall fell.
    def gable(xa: float, xb: float, peak: float, windows: List[List[Tuple[float, float]]], door: bool) -> None:
        y0, y1 = NAVE_Y0 - WALL_T, NAVE_Y1 + WALL_T
        pts = [(y0, -0.8)]
        if door:
            door_pts = pointed_arch(0.0, 3.4, -0.8, 5.2)[1:-1]   # right jamb to left jamb, CCW
            # The outline runs left to right along the bottom; the door notch is traversed
            # from its left jamb up and over to its right jamb.
            notch = list(reversed(door_pts))
            pts += [(-1.7, -0.8)] + notch + [(1.7, -0.8)]
        pts += [(y1, -0.8), (y1, 18.6)]
        # gable slope up to the peak, then down toward the near side and broken
        for i in range(1, 9):
            y = y1 + (0.3 - y1) * i / 8
            pts.append((y + rng.uniform(-0.05, 0.05), 18.6 + (peak - 18.6) * i / 8 + rng.uniform(-0.12, 0.12)))
        ragged = [(-1.3, peak - 2.2), (-2.0, peak - 2.6), (-2.6, peak - 5.0), (-3.4, peak - 5.6), (-3.9, 13.5), (-4.6, 12.2), (-5.3, 6.5), (-6.0, 5.2), (y0, 3.0)]
        pts += [(y + rng.uniform(-0.1, 0.1), z + rng.uniform(-0.2, 0.2)) for y, z in ragged]
        solid_from_outline(bm, [pts] + windows, "YZ", xa, xb)

    gable(NAVE_X0 - WALL_T, NAVE_X0, 28.5, [pointed_arch(0.0, 4.4, 8.5, 17.0, jag=0.1, rng=rng)], True)
    gable(NAVE_X1, NAVE_X1 + WALL_T, 30.0, [pointed_arch(0.0, 1.8, 4.0, 18.5), pointed_arch(-2.6, 1.4, 4.6, 15.3), pointed_arch(2.6, 1.4, 4.6, 15.3)], False)
    # A broken chancel arch across the east end of the nave: the north pier still carries
    # a fragment of the arch ring; the south pier stands alone, snapped off.
    spring, ri, ro = 12.6, 8.0, 9.3
    frag = [(4.0, -0.8), (NAVE_Y1, -0.8), (NAVE_Y1, spring + 0.6)]
    for i in range(1, 9):
        a = math.radians(4.0 + 34.0 * i / 8)
        frag.append((-4.0 + ro * math.cos(a), spring + ro * math.sin(a)))
    frag += [(-4.0 + 8.6 * math.cos(math.radians(36.0)), spring + 8.6 * math.sin(math.radians(36.0)) + 0.4)]
    for i in range(8, -1, -1):
        a = math.radians(33.0 * i / 8)
        frag.append((-4.0 + ri * math.cos(a), spring + ri * math.sin(a)))
    solid_from_outline(bm, [frag], "YZ", 14.4, 15.8)
    solid_from_outline(bm, [[(-5.5, -0.8), (-4.0, -0.8), (-4.0, 9.9), (-4.4, 10.8), (-4.9, 10.3), (-5.5, 11.2)]], "YZ", 14.4, 15.8)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    walls = bm_object("VV_walls", bm, stone, coll)

    # Buttresses on the seaward face, stepped, at the bay divisions (not where the breach is).
    bm = bmesh.new()
    for x in (-20.0, -15.0, -10.0, -5.0, 0.0, 5.0, 10.0, 15.0, 20.0):
        if bx0 - 0.9 < x < bx1 + 0.9:
            continue
        h = 11.0 + rng.uniform(-1.5, 1.5)
        if bx1 < x < bx1 + 8.0:
            h = min(h, 8.0)
        add_box(bm, (x, NAVE_Y1 + WALL_T + 0.75, h * 0.32 - 0.6), (1.4, 1.5, h * 0.64 + 1.2))
        add_box(bm, (x, NAVE_Y1 + WALL_T + 0.5, h * 0.78 - 0.3), (1.15, 1.0, h * 0.44))
    # Engaged shafts with capitals on the inner face; broken off at varied heights.
    for x in (-15.0, -10.0, -5.0, 0.0, 5.0, 10.0, 15.0):
        if bx0 - 0.5 < x < bx1 + 0.5:
            continue
        h = 12.0 if rng.random() > 0.3 else rng.uniform(3.5, 8.0)
        if cx0 - 1.0 < x < cx1 + 1.0:
            h = min(h, 3.8)
        if bx1 < x < bx1 + 8.0:
            h = min(h, 7.5)
        bmesh.ops.create_cone(bm, cap_ends=True, segments=14, radius1=0.3, radius2=0.3, depth=h, matrix=Matrix.Translation((x, NAVE_Y1 - 0.05, h / 2)))
        bmesh.ops.create_cone(bm, cap_ends=True, segments=14, radius1=0.42, radius2=0.42, depth=0.35, matrix=Matrix.Translation((x, NAVE_Y1 - 0.05, 0.17)))
        if h > 11.0:
            bmesh.ops.create_cone(bm, cap_ends=True, segments=14, radius1=0.32, radius2=0.48, depth=0.5, matrix=Matrix.Translation((x, NAVE_Y1 - 0.08, h + 0.2)))
    # Foundations of the vanished near wall: low broken courses and pier bases.
    x = NAVE_X0 - 0.6
    while x < NAVE_X1:
        length = rng.uniform(1.0, 4.5)
        if rng.random() > 0.25:
            h = rng.uniform(0.15, 0.6)
            add_box(bm, (x + length / 2, NAVE_Y0 - WALL_T / 2 + rng.uniform(-0.1, 0.1), h / 2 - 0.1), (length, WALL_T * rng.uniform(0.75, 1.0), h + 0.2), rot_z=rng.uniform(-0.03, 0.03))
        x += length + rng.uniform(0.2, 1.4)
    for x in (-15.0, -10.0, -5.0, 0.0, 5.0, 10.0, 15.0):
        h = rng.uniform(0.3, 0.75)
        add_box(bm, (x + rng.uniform(-0.2, 0.2), NAVE_Y0 - 0.3, h / 2), (1.3, 1.3, h), rot_z=rng.uniform(-0.1, 0.1))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm_object("VV_masonry", bm, stone, coll)

    # Hood moulds over the windows (inner face).
    for cx, w, sill, spring in ab.windows:
        hood_mould(coll, stone, cx, w, spring, NAVE_Y1 - 0.06)

    # Rubble: fallen blocks, heaped under the breach and along the walls.
    bm = bmesh.new()

    def clear(x: float, y: float, r: float) -> bool:
        return all(math.hypot(x - kx, y - ky) > kr + r for kx, ky, kr in keepout)

    placed = 0
    for i in range(900):
        if placed > 190:
            break
        zone = rng.random()
        if zone < 0.45:   # the breach heap, inside and out
            x = rng.uniform(bx0 - 0.5, bx1 + 0.5)
            y = NAVE_Y1 + rng.choice((-1, 1)) * rng.expovariate(1 / 1.3) + WALL_T / 2
        elif zone < 0.75:   # along the seaward wall
            x = rng.uniform(NAVE_X0, NAVE_X1)
            y = NAVE_Y1 - rng.expovariate(1 / 0.8)
        else:   # along the near foundations and the gables
            x = rng.uniform(NAVE_X0 - 3, NAVE_X1 + 3)
            y = NAVE_Y0 + rng.uniform(-3.5, 1.0)
        s = rng.uniform(0.25, 0.8)
        if not clear(x, y, s) or edge_y(x) - y < 1.0:
            continue
        if NAVE_Y1 - 0.1 < y < NAVE_Y1 + WALL_T + 0.1 and not (bx0 < x < bx1):
            continue
        size = (s * rng.uniform(1.0, 1.8), s * rng.uniform(0.7, 1.2), s * rng.uniform(0.5, 0.9))
        z = size[2] * 0.35 + (0.5 if bx0 < x < bx1 and NAVE_Y1 - 0.1 < y < NAVE_Y1 + WALL_T + 0.1 else 0.0)
        rot = Matrix.Rotation(rng.uniform(0, math.tau), 3, "Z") @ Matrix.Rotation(rng.uniform(-0.25, 0.25), 3, "X") @ Matrix.Rotation(rng.uniform(-0.25, 0.25), 3, "Y")
        add_box(bm, (x, y, z), size, rot=rot)
        placed += 1
    bmesh.ops.bevel(bm, geom=list(bm.edges), offset=0.04, segments=1, affect="EDGES")
    rubble = bm_object("VV_rubble", bm, stone, coll)
    walls["gw_region"] = "walls"
    return ab


def hood_mould(coll, stone, cx: float, w: float, spring: float, y: float, broken: bool = False) -> None:
    cu = bpy.data.curves.new(f"VV_hood_{cx:.1f}", "CURVE")
    cu.dimensions = "3D"
    cu.bevel_depth = 0.1
    cu.bevel_resolution = 1
    cu.use_fill_caps = True
    h = w / 2.0 + 0.22
    r = w + 0.22
    apex = math.acos(0.5)
    pts = [(cx - h - 0.35, spring - 0.05)]
    pts.append((cx - h, spring))
    steps = 9
    for i in range(1, steps + 1):
        a = apex * i / steps
        pts.append((cx - h + r * math.cos(a), spring + r * math.sin(a)))
    for i in range(steps - 1, -1, -1):
        a = apex * i / steps
        pts.append((cx + h - r * math.cos(a), spring + r * math.sin(a)))
    pts.append((cx + h + 0.35, spring - 0.05))
    if broken:
        pts = pts[3:-2]
    sp = cu.splines.new("POLY")
    sp.points.add(len(pts) - 1)
    for p, (x, z) in zip(sp.points, pts):
        p.co = (x, y, z, 1.0)
    obj = bpy.data.objects.new(cu.name, cu)
    coll.objects.link(obj)
    cu.materials.append(stone)


# --------------------------------------------------------------------------------------
# Terrain, cliff, sea
# --------------------------------------------------------------------------------------


NEAR_X = (-38.0, 38.0)
NEAR_Y0 = -24.0


def grass_mask(x: float, y: float) -> float:
    """1 = grass, 0 = flagstones. The nave floor is paved, broken up by grassy patches that
    thicken toward the walls and the open (near) side."""
    if not (NAVE_X0 - 0.5 < x < NAVE_X1 + 0.5 and NAVE_Y0 - 1.5 < y < NAVE_Y1 + 0.5):
        return 1.0
    inner = min(x - NAVE_X0, NAVE_X1 - x, y - NAVE_Y0 + 1.2, NAVE_Y1 - y)
    patch = n2(x * 0.21, y * 0.21, 9.0) + 0.5 * n2(x * 0.6, y * 0.6, 2.0)
    m = 0.42 + 0.75 * patch - 0.11 * inner
    # Around the tree the roots have lifted the paving; moss and grass between them.
    d_tree = math.hypot(x - TREE_C.x, y - TREE_C.y)
    m += 0.35 * (1.0 - smooth((d_tree - 2.0) / 3.5))
    return max(0.0, min(1.0, m))


GROUND_X = (-110.0, 110.0)
GROUND_Y0 = -95.0


def build_ground(coll, mat) -> Tuple[object, object]:
    """Near ground: 0.4 m in the core round the abbey, 1.5 m out to the surroundings (so the
    join with the far ground lies outside every shot), with grass, footpath and rock masks."""
    xs = np.concatenate([np.arange(GROUND_X[0], NEAR_X[0], 1.5), np.arange(NEAR_X[0], NEAR_X[1] + 0.001, 0.4), np.arange(NEAR_X[1] + 1.5, GROUND_X[1] + 0.001, 1.5)])
    outer_rows = np.linspace(GROUND_Y0, NEAR_Y0, 48)[:-1]
    rows = 100
    verts, mask, pmask, rmask = [], [], [], []
    for x in xs:
        ey = edge_y(float(x)) + 0.6
        ys = list(outer_rows) + [NEAR_Y0 + (ey - NEAR_Y0) * j / rows for j in range(rows + 1)]
        for y in ys:
            y = float(y)
            verts.append((float(x), y, ground_h(float(x), y)))
            mask.append(grass_mask(float(x), y))
            pmask.append(1.0 - smooth((path_dist(float(x), y) - 0.45) / 0.7) if x < -20.0 else 0.0)
            lip = edge_y(float(x)) - y
            rmask.append(max(0.0, min(1.0, (1.0 - smooth((lip - 0.3) / 2.8)) * (0.6 + 0.8 * n2(x * 0.5, y * 0.5, 21.0)))))
    nx, ny = len(xs), len(outer_rows) + rows + 1
    faces = [(i * ny + j, (i + 1) * ny + j, (i + 1) * ny + j + 1, i * ny + j + 1) for i in range(nx - 1) for j in range(ny - 1)]
    near = mesh_object("VV_ground_near", verts, faces, mat, coll)
    attr = near.data.attributes.new("grassmask", "FLOAT", "POINT")
    attr.data.foreach_set("value", np.asarray(mask, dtype=np.float32))
    for name, vals in (("pathmask", pmask), ("rockmask", rmask)):
        a = near.data.attributes.new(name, "FLOAT", "POINT")
        a.data.foreach_set("value", np.asarray(vals, dtype=np.float32))
    # Far: 6 m grid out to the hills, sunk under the near patch.
    xs = np.arange(-600.0, 600.1, 6.0)
    rows = 120
    verts = []
    for x in xs:
        ey = edge_y(float(x)) + 0.6
        for j in range(rows + 1):
            t = j / rows
            y = -700.0 + (ey + 700.0) * (1.0 - (1.0 - t) ** 1.6)
            z = ground_h(float(x), y)
            if GROUND_X[0] + 2.0 < x < GROUND_X[1] - 2.0 and y > GROUND_Y0 + 2.0:
                z -= 0.6
            verts.append((float(x), y, z))
    nx, ny = len(xs), rows + 1
    faces = [(i * ny + j, (i + 1) * ny + j, (i + 1) * ny + j + 1, i * ny + j + 1) for i in range(nx - 1) for j in range(ny - 1)]
    far = mesh_object("VV_ground_far", verts, faces, mat, coll)
    m = far.data.attributes.new("grassmask", "FLOAT", "POINT")
    m.data.foreach_set("value", np.ones(len(verts), dtype=np.float32))
    for name in ("pathmask", "rockmask"):
        a = far.data.attributes.new(name, "FLOAT", "POINT")
        a.data.foreach_set("value", np.zeros(len(verts), dtype=np.float32))
    for o in (near, far):
        o.data.shade_smooth()
    return near, far


def cliff_profile(depth: float) -> float:
    """Horizontal offset (seaward +) of the cliff face at a depth below the lip: a rounded
    grassy lip, a sheer face, a talus foot."""
    if depth < 2.0:
        return -0.2 + 0.7 * (depth / 2.0) ** 2
    if depth < SEA_Z * -1 - 4.0:
        return 0.5 + 0.06 * (depth - 2.0)
    return 0.5 + 0.06 * (-SEA_Z - 6.0) + 0.9 * (depth + SEA_Z + 4.0)


def build_cliff(coll, mat):
    us: List[float] = []
    u = -700.0
    while u <= 700.0:
        us.append(u)
        u += 1.0 if abs(u) < 90 else (3.0 if abs(u) < 250 else 8.0)
    depths = [0.05, 0.3, 0.8, 1.5, 2.4, 3.3] + [4.2 + 1.1 * i for i in range(31)] + [-SEA_Z + 2.0, -SEA_Z + 6.0, -SEA_Z + 12.0]
    verts = []
    for u in us:
        e = edge_y(u)
        # normal of the edge curve (seaward)
        de = (edge_y(u + 0.5) - edge_y(u - 0.5))
        nrm = Vector((-de, 1.0, 0.0)).normalized()
        g = ground_h(u, e - 0.4)
        for depth in depths:
            z = g - depth if depth < 6.0 else -depth
            off = cliff_profile(depth)
            jag = 0.0
            if depth > 1.5:
                jag = 2.2 * n2(u * 0.09, z * 0.11, 4.0) + 0.9 * n2(u * 0.35, z * 0.3, 8.0) + 0.35 * math.sin(z * 1.7 + 2.0 * n2(u * 0.05, 0.0, 1.0))
            p = Vector((u, e, z)) + nrm * (off + jag)
            verts.append(tuple(p))
    nz = len(depths)
    faces = [(i * nz + j, i * nz + j + 1, (i + 1) * nz + j + 1, (i + 1) * nz + j) for i in range(len(us) - 1) for j in range(nz - 1)]
    obj = mesh_object("VV_cliff", verts, faces, mat, coll)
    obj.data.shade_smooth()
    # A few sea stacks off the headland, for the wide shots.
    bm = bmesh.new()
    rng = random.Random(5)
    for x, y, r, h in ((58.0, 46.0, 4.0, 22.0), (66.0, 52.0, 2.5, 14.0), (-48.0, 40.0, 3.0, 12.0), (120.0, 92.0, 6.0, 26.0)):
        ret = bmesh.ops.create_cone(bm, cap_ends=True, segments=9, radius1=r * 1.3, radius2=r * 0.7, depth=h - SEA_Z, matrix=Matrix.Translation((x, y, (h + SEA_Z) / 2 - 3.0)))
        for v in ret["verts"]:
            v.co.x += rng.uniform(-0.6, 0.6) * r * 0.3
            v.co.y += rng.uniform(-0.6, 0.6) * r * 0.3
    stacks = bm_object("VV_stacks", bm, mat, coll, smooth_shade=False)
    return obj


def build_sea(coll, mat, frames: int):
    """Near water: a 2 m grid displaced by the ocean modifier, with a 'coast' attribute
    (metres from the cliff foot) for the surf; far water: a flat plane to the horizon."""
    xs = np.arange(-300.0, 300.1, 2.0)
    rows = 150
    verts, coast = [], []
    for x in xs:
        e = edge_y(float(x)) + cliff_profile(-SEA_Z) - 3.0
        for j in range(rows + 1):
            t = j / rows
            y = e + 320.0 * t ** 1.5
            verts.append((float(x), y, SEA_Z))
            coast.append(max(0.0, y - (edge_y(float(x)) + cliff_profile(-SEA_Z))))
    nx, ny = len(xs), rows + 1
    faces = [(i * ny + j, (i + 1) * ny + j, (i + 1) * ny + j + 1, i * ny + j + 1) for i in range(nx - 1) for j in range(ny - 1)]
    sea = mesh_object("VV_sea", verts, faces, mat, coll)
    a = sea.data.attributes.new("coast", "FLOAT", "POINT")
    a.data.foreach_set("value", np.asarray(coast, dtype=np.float32))
    sea.data.shade_smooth()
    oc = sea.modifiers.new("Ocean", "OCEAN")
    oc.geometry_mode = "DISPLACE"
    oc.resolution = 10
    oc.spatial_size = 80
    oc.wave_scale = 0.9
    oc.wind_velocity = 11.0
    oc.choppiness = 0.9
    oc.wave_alignment = 0.4
    oc.wave_direction = math.atan2(WIND.y, WIND.x)
    oc.depth = 60.0
    oc.random_seed = 3
    oc.use_normals = True
    oc.use_foam = True
    oc.foam_layer_name = "foam"
    oc.foam_coverage = 0.25
    oc.time = 0.0
    oc.keyframe_insert("time", frame=1)
    oc.time = frames / 24.0
    oc.keyframe_insert("time", frame=frames + 1)
    tnode = mat.node_tree.nodes["time"]
    tnode.outputs[0].default_value = 0.0
    tnode.outputs[0].keyframe_insert("default_value", frame=1)
    tnode.outputs[0].default_value = frames / 24.0 * 0.35
    tnode.outputs[0].keyframe_insert("default_value", frame=frames + 1)
    for owner in (sea, mat.node_tree):
        ad = owner.animation_data
        if ad and ad.action:
            for fc in _fcurves(ad.action):
                for kp in fc.keyframe_points:
                    kp.interpolation = "LINEAR"
    bm = bmesh.new()
    bmesh.ops.create_grid(bm, x_segments=1, y_segments=1, size=12000.0, matrix=Matrix.Translation((0.0, 0.0, SEA_Z - 0.4)))
    far = bm_object("VV_sea_far", bm, mat, coll)
    a = far.data.attributes.new("coast", "FLOAT", "POINT")
    a.data.foreach_set("value", np.full(len(far.data.vertices), 300.0, dtype=np.float32))
    return sea


def _fcurves(action):
    try:
        return list(action.fcurves)
    except AttributeError:
        out = []
        for layer in action.layers:
            for strip in layer.strips:
                for bag in strip.channelbags:
                    out.extend(bag.fcurves)
        return out


# --------------------------------------------------------------------------------------
# Grass blades with wind
# --------------------------------------------------------------------------------------


def wind_displace(obj, group: str, strength: float, size: float, speed: float, frames: int, name: str) -> None:
    """Wind: a displace modifier reads a cloud texture through an empty drifting downwind,
    weighted by a vertex group (roots 0, tips 1)."""
    tex = bpy.data.textures.new(f"{name}_tex", "CLOUDS")
    tex.noise_scale = size
    tex.noise_depth = 2
    drift = bpy.data.objects.new(f"{name}_drift", None)
    obj.users_collection[0].objects.link(drift)
    drift.location = (0.0, 0.0, 0.0)
    drift.keyframe_insert("location", frame=1)
    drift.location = tuple(-WIND * speed * frames / 24.0)
    drift.keyframe_insert("location", frame=frames + 1)
    for fc in _fcurves(drift.animation_data.action):
        for kp in fc.keyframe_points:
            kp.interpolation = "LINEAR"
    for axis, s in (("X", WIND.x), ("Y", WIND.y)):
        mod = obj.modifiers.new(f"{name}_{axis}", "DISPLACE")
        mod.texture = tex
        mod.texture_coords = "OBJECT"
        mod.texture_coords_object = drift
        mod.direction = axis
        mod.mid_level = 0.35
        mod.strength = strength * s
        mod.vertex_group = group


GRASS_CLEAR: List[Tuple[float, float, float, float, float]] = []   # segments (x0, y0, x1, y1, r) kept free of blades


def build_grass(coll, mat, density_fn, frames: int, seed: int = 3):
    """Python-generated blades (no particle cache): 3 segments each, bent, scattered by a
    density function, coloured per blade."""
    rng = np.random.default_rng(seed)
    cells = []
    xs = np.arange(NEAR_X[0], NEAR_X[1], 0.5)
    ys = np.arange(NEAR_Y0 + 2, 20.0, 0.5)
    pts = []
    for x in xs:
        for y in ys:
            if y > edge_y(float(x)) - 0.4:
                continue
            d = density_fn(float(x), float(y))
            if d <= 0.0:
                continue
            n = rng.poisson(d * 0.25)
            if n:
                p = np.column_stack([x + rng.random(n) * 0.5, y + rng.random(n) * 0.5])
                pts.append(p)
    pts = np.concatenate(pts)
    n = len(pts)
    h = rng.uniform(0.12, 0.36, n) * (1.0 + 0.6 * (rng.random(n) > 0.85))
    yaw = rng.uniform(0, math.tau, n)
    lean = rng.uniform(0.05, 0.55, n)
    lean_dir = yaw + rng.uniform(-0.6, 0.6, n)
    w = rng.uniform(0.006, 0.011, n)
    var = rng.random(n).astype(np.float32)
    # v2: no blade right at a lens (a blurred blade popping out as the boots insert creeps
    # in). Filtered after every random draw, so the rest of the grass is unchanged.
    if GRASS_CLEAR:
        keep = np.ones(n, dtype=bool)
        for ax, ay, bx_, by_, r in GRASS_CLEAR:
            a = np.array([ax, ay])
            ab = np.array([bx_ - ax, by_ - ay])
            t = np.clip(((pts - a) @ ab) / max(float(ab @ ab), 1e-9), 0.0, 1.0)
            keep &= np.linalg.norm(pts - (a + t[:, None] * ab), axis=1) > r
        pts, h, yaw, lean, lean_dir, w, var = pts[keep], h[keep], yaw[keep], lean[keep], lean_dir[keep], w[keep], var[keep]
        n = len(pts)
    z0 = np.array([ground_h(float(x), float(y)) for x, y in pts]) - 0.01
    # 7 verts per blade: 3 pairs + tip.
    ts = np.array([0.0, 0.38, 0.72, 1.0])
    widths = np.array([1.0, 0.85, 0.55, 0.0])
    verts = np.zeros((n, 7, 3), dtype=np.float32)
    weights = np.zeros((n, 7), dtype=np.float32)
    uvs_v = np.zeros((n, 7), dtype=np.float32)
    side = np.column_stack([np.cos(yaw), np.sin(yaw)])
    ldir = np.column_stack([np.cos(lean_dir), np.sin(lean_dir)])
    k = 0
    for i, t in enumerate(ts):
        bend = lean * t * t
        cx = pts[:, 0] + ldir[:, 0] * bend * h
        cy = pts[:, 1] + ldir[:, 1] * bend * h
        cz = z0 + h * t * (1.0 - 0.25 * bend)
        if i < 3:
            for s in (-1, 1):
                verts[:, k, 0] = cx + side[:, 0] * w * widths[i] * s
                verts[:, k, 1] = cy + side[:, 1] * w * widths[i] * s
                verts[:, k, 2] = cz
                weights[:, k] = t ** 1.5
                uvs_v[:, k] = t
                k += 1
        else:
            verts[:, k] = np.column_stack([cx, cy, cz])
            weights[:, k] = 1.0
            uvs_v[:, k] = 1.0
    base = (np.arange(n) * 7)[:, None]
    quads = np.array([[0, 1, 3, 2], [2, 3, 5, 4]])
    tri = np.array([[4, 5, 6]])
    me = bpy.data.meshes.new("VV_grass")
    me.vertices.add(n * 7)
    me.vertices.foreach_set("co", verts.ravel())
    loops = np.concatenate([(base + quads[0]).ravel().reshape(n, 4), (base + quads[1]).ravel().reshape(n, 4), (base + tri[0]).reshape(n, 3)], axis=1)
    # polygons: 2 quads + 1 tri per blade
    loop_idx = loops.ravel()
    sizes = np.tile(np.array([4, 4, 3]), n)
    starts = np.concatenate([[0], np.cumsum(sizes)[:-1]])
    me.loops.add(len(loop_idx))
    me.loops.foreach_set("vertex_index", loop_idx.astype(np.int32))
    me.polygons.add(len(sizes))
    me.polygons.foreach_set("loop_start", starts.astype(np.int32))
    me.update(calc_edges=True)
    me.validate()
    uv = me.uv_layers.new(name="UVMap")
    vv = uvs_v.ravel()[loop_idx]
    uu = np.zeros_like(vv)
    uv.data.foreach_set("uv", np.column_stack([uu, vv]).astype(np.float32).ravel())
    a = me.attributes.new("bladevar", "FLOAT", "POINT")
    a.data.foreach_set("value", np.repeat(var, 7))
    me.materials.append(mat)
    obj = bpy.data.objects.new("VV_grass", me)
    coll.objects.link(obj)
    vg = obj.vertex_groups.new(name="tips")
    flat_w = weights.ravel()
    for wv in np.unique(np.round(flat_w, 3)):
        idx = np.nonzero(np.abs(flat_w - wv) < 0.0006)[0].tolist()
        if wv > 0 and idx:
            vg.add(idx, float(wv), "REPLACE")
    wind_displace(obj, "tips", 0.10, 1.6, 2.2, frames, "VV_grasswind")
    print(f"GRASS {n} blades")
    return obj


# --------------------------------------------------------------------------------------
# The tree
# --------------------------------------------------------------------------------------


class TreeBuilder:
    def __init__(self, keepout: Sequence[Tuple[float, float, float]], seed: int = 7):
        self.rng = random.Random(seed)
        self.keepout = keepout
        self.splines: List[Tuple[List[Vector], List[float]]] = []
        self.twigs: List[Tuple[List[Vector], List[float]]] = []
        self.roots: List[Tuple[List[Vector], List[float]]] = []

    def blocked(self, p: Vector, r: float) -> Optional[Vector]:
        for kx, ky, kr in self.keepout:
            d = Vector((p.x - kx, p.y - ky, 0.0))
            if d.length < kr + r:
                return d.normalized() if d.length > 1e-6 else Vector((1.0, 0.0, 0.0))
        return None

    def grow(self, start: Vector, direction: Vector, length: float, r0: float, r1: float, seg: float, wander: float, up: float, depth: int) -> None:
        rng = self.rng
        pts, radii = [start.copy()], [r0]
        d = direction.normalized()
        n = max(3, int(length / seg))
        p = start.copy()
        for i in range(1, n + 1):
            axis = Vector((rng.uniform(-1, 1), rng.uniform(-1, 1), rng.uniform(-1, 1))).normalized()
            d = (Matrix.Rotation(rng.uniform(-wander, wander), 3, axis) @ d)
            d.z += up
            if p.y > 4.2:        # keep limbs inside the seaward wall
                d.y -= 0.35
            if abs(p.x) > 13.0:
                d.x -= math.copysign(0.2, p.x)
            if p.x < TREE_C.x - 1.8:   # windswept: nothing reaches back over the kneeling spot
                d.x += 0.45
            d.normalize()
            p = p + d * (length / n)
            pts.append(p.copy())
            radii.append(r0 + (r1 - r0) * (i / n) ** 0.8)
        self.splines.append((pts, radii)) if depth < 3 else self.twigs.append((pts, radii))
        if depth >= 3:
            return
        kids = {0: 3, 1: 3, 2: 2}[depth]
        for k in range(kids):
            t = rng.uniform(0.35, 0.9)
            i = min(len(pts) - 2, int(t * (len(pts) - 1)))
            base_dir = (pts[i + 1] - pts[i]).normalized()
            side = Vector((rng.uniform(-1, 1), rng.uniform(-1, 1), rng.uniform(-0.2, 0.6))).normalized()
            nd = (base_dir + side * rng.uniform(0.6, 1.1)).normalized()
            nl = length * rng.uniform(0.38, 0.6)
            nr0 = radii[i] * rng.uniform(0.5, 0.7)
            self.grow(pts[i], nd, nl, nr0, max(0.008, nr0 * 0.25), seg * 0.75, wander * 1.2, up * 0.8, depth + 1)

    def root(self, start: Vector, direction: Vector, length: float, r0: float, depth: int) -> None:
        rng = self.rng
        flare = depth == 0
        pts, radii = [start.copy()], [r0 + (0.2 if flare else 0.0)]
        d = Vector((direction.x, direction.y, 0.0)).normalized()
        seg = 0.32
        n = int(length / seg)
        p = start.copy()
        phase = rng.uniform(0, math.tau)
        for i in range(1, n + 1):
            d = Matrix.Rotation(rng.uniform(-0.28, 0.28), 3, "Z") @ d
            away = self.blocked(p + d * seg, 0.15)
            if away is not None:
                turn = 0.7 if d.cross(away).z > 0 else -0.7
                d = Matrix.Rotation(turn, 3, "Z") @ d
                if self.blocked(p + d * seg, 0.1) is not None:
                    break
            t = i / n
            r = r0 * (1.0 - t) ** 1.25 + 0.025
            p = p + d * seg
            # Half-sunk in the floor, humping up here and there.
            hump = max(0.0, math.sin(phase + i * 0.55)) * 0.16 * (1.0 - t)
            p.z = r * 0.35 + hump - 0.02
            if flare:   # buttress: the root climbs the trunk before it meets the ground
                k = max(0.0, 1.0 - i * seg / 1.3)
                p.z += 0.8 * k * k
                r += 0.2 * k
            pts.append(p.copy())
            radii.append(r)
        if len(pts) < 3:
            return
        self.roots.append((pts, radii))
        if depth < 1:
            for k in range(self.rng.randint(1, 2)):
                i = self.rng.randint(len(pts) // 4, max(len(pts) // 4 + 1, len(pts) * 3 // 4))
                i = min(i, len(pts) - 2)
                base = (pts[i + 1] - pts[i]).normalized()
                nd = Matrix.Rotation(self.rng.choice((-1, 1)) * self.rng.uniform(0.5, 1.0), 3, "Z") @ base
                self.root(pts[i], nd, length * self.rng.uniform(0.35, 0.6), radii[i] * 0.6, depth + 1)


def gnarl(curve_obj, coll):
    """The trunk and roots as a mesh with real relief: vertical bark ridges and knotted
    hollows (displace modifiers on a subdivided copy of the curves)."""
    dg = bpy.context.evaluated_depsgraph_get()
    me = bpy.data.meshes.new_from_object(curve_obj.evaluated_get(dg))
    obj = bpy.data.objects.new("VV_tree", me)
    coll.objects.link(obj)
    name = curve_obj.name
    bpy.data.objects.remove(curve_obj, do_unlink=True)
    obj.name = name
    me.shade_smooth()
    sub = obj.modifiers.new("Subdivision", "SUBSURF")
    sub.levels, sub.render_levels = 0, 1
    coords = bpy.data.objects.new("VV_bark_coords", None)
    coll.objects.link(coords)
    coords.scale = (0.45, 0.45, 2.6)   # stretched up the trunk: ridges, not blobs
    ridges = bpy.data.textures.new("VV_bark_ridges", "CLOUDS")
    ridges.noise_scale = 0.35
    ridges.noise_depth = 3
    knots = bpy.data.textures.new("VV_bark_knots", "VORONOI")
    knots.noise_scale = 0.8
    for tex, strength, mid, nm in ((ridges, 0.11, 0.5, "ridges"), (knots, -0.07, 0.15, "knots")):
        d = obj.modifiers.new(f"Bark_{nm}", "DISPLACE")
        d.texture = tex
        d.texture_coords = "OBJECT"
        d.texture_coords_object = coords if nm == "ridges" else None
        if nm == "knots":
            d.texture_coords = "GLOBAL"
        d.strength = strength
        d.mid_level = mid
    return obj


def build_tree(coll, bark, leaf, keepout, frames: int):
    tb = TreeBuilder(keepout)
    rng = tb.rng
    c = TREE_C
    strands = 8
    tops = []
    for i in range(strands):
        a0 = math.tau * i / strands + rng.uniform(-0.2, 0.2)
        pts, radii = [], []
        for k in range(16):
            t = k / 15
            z = -0.4 + 5.6 * t
            rr = 0.62 + 1.0 * (1.0 - t) ** 3.0 + 0.12 * math.sin(7 * t + 1.7 * i)
            ang = a0 + 1.7 * t + 0.3 * math.sin(3.0 * t + i)
            lean = Vector((0.55 * t + 0.25 * math.sin(2.1 * t + 0.4), 0.12 * math.sin(1.7 * t), 0.0))   # windswept east
            pts.append(c + lean + Vector((rr * math.cos(ang), rr * math.sin(ang), z)))
            radii.append(0.30 + 0.26 * (1.0 - t) ** 2 - 0.06 * t + 0.04 * math.sin(11 * t + i))
        tb.splines.append((pts, radii))
        tops.append((pts[-1], a0 + 1.7 + 0.3 * math.sin(3.0 + i)))
        # Two roots from each strand's foot, outward along the floor.
        base = pts[1]
        out = Vector((math.cos(a0), math.sin(a0), 0.0))
        for s in (-0.35, 0.35):
            tb.root(Vector((base.x, base.y, 0.95)), Matrix.Rotation(s + rng.uniform(-0.2, 0.2), 3, "Z") @ out, rng.uniform(3.5, 6.8), 0.4, 0)
    # The core, so the strands never show daylight through the trunk.
    tb.splines.append(([c + Vector((0.2 * math.sin(t * 2.0), -0.1 * t, -0.4 + 5.4 * t)) for t in np.linspace(0, 1, 8)], [0.62 - 0.2 * t for t in np.linspace(0, 1, 8)]))
    for (top, ang) in tops:
        out = Vector((math.cos(ang), math.sin(ang), 0.0))
        if out.y > 0.3:
            out.y *= 0.3
        if out.x < 0.25:     # windswept east: the canopy keeps clear of the reveal's sightline
            out = Vector((0.35 + 0.5 * abs(out.x), out.y * 0.9, 0.0))
        elev = rng.uniform(0.45, 1.0)
        d = (out + Vector((0.0, 0.0, elev))).normalized()
        tb.grow(top, d, rng.uniform(5.5, 7.8), 0.32, 0.07, 0.55, 0.22, 0.03, 0)
    # Curves: NURBS strands with per-point radius.
    def curve_obj(name, items, res: int, bevel_res: int):
        cu = bpy.data.curves.new(name, "CURVE")
        cu.dimensions = "3D"
        cu.bevel_depth = 1.0
        cu.bevel_resolution = bevel_res
        cu.resolution_u = res
        cu.use_fill_caps = True
        cu.twist_mode = "MINIMUM"
        for pts, radii in items:
            sp = cu.splines.new("NURBS")
            sp.points.add(len(pts) - 1)
            for p, (v, r) in zip(sp.points, zip(pts, radii)):
                p.co = (v.x, v.y, v.z, 1.0)
                p.radius = r
            sp.order_u = 4 if len(pts) >= 4 else len(pts)
            sp.use_endpoint_u = True
        obj = bpy.data.objects.new(name, cu)
        coll.objects.link(obj)
        cu.materials.append(bark)
        return obj

    wood = curve_obj("VV_tree", tb.splines + tb.roots, 5, 5)
    wood = gnarl(wood, coll)
    twigs = curve_obj("VV_twigs", tb.twigs, 2, 1)
    # Leaves on the twigs and the outer branches.
    leaves = []
    for pts, radii in tb.twigs + [s for s in tb.splines if s[1][-1] < 0.05]:
        for i in range(1, len(pts)):
            for k in range(rng.randint(5, 9)):
                p = pts[i] + Vector((rng.gauss(0, 0.28), rng.gauss(0, 0.28), rng.gauss(0, 0.18)))
                leaves.append((p, rng.uniform(0.14, 0.24), rng.uniform(0, math.tau), rng.uniform(-0.9, 0.9), rng.random()))
    verts, faces, uvs, var, wts = [], [], [], [], []
    for p, s, yaw, tilt, v in leaves:
        rot = Matrix.Rotation(yaw, 3, "Z") @ Matrix.Rotation(tilt, 3, "X")
        a = rot @ Vector((s * 0.5, 0.0, 0.0))
        b = rot @ Vector((0.0, s, 0.0))
        base = len(verts)
        for du, dv in ((-1, 0), (1, 0), (1, 1), (-1, 1)):
            verts.append(p + a * du + b * dv - b * 0.15)
            wts.append(0.4 + 0.6 * dv)
        faces.append((base, base + 1, base + 2, base + 3))
        uvs += [(0, 0), (1, 0), (1, 1), (0, 1)]
        var += [v] * 4
    lo = mesh_object("VV_leaves", verts, faces, leaf, coll, uvs=uvs)
    a = lo.data.attributes.new("leafvar", "FLOAT", "POINT")
    a.data.foreach_set("value", np.asarray(var, dtype=np.float32))
    vg = lo.vertex_groups.new(name="flutter")
    for i, w in enumerate(wts):
        vg.add([i], w, "REPLACE")
    wind_displace(lo, "flutter", 0.16, 0.9, 3.0, frames, "VV_leafwind")
    print(f"TREE {len(tb.splines)} limbs/roots, {len(tb.twigs)} twigs, {len(leaves)} leaves")
    return wood, twigs, lo


# --------------------------------------------------------------------------------------
# Sky, sun and the vortex
# --------------------------------------------------------------------------------------


def build_world(strength: float = 1.0):
    world = bpy.data.worlds.new("VV_sky")
    world.use_nodes = True
    nt = world.node_tree
    nt.nodes.clear()
    nb = NB(nt)
    out = nb.node("ShaderNodeOutputWorld")
    bg = nb.node("ShaderNodeBackground")
    env = nb.node("ShaderNodeTexEnvironment")
    env.image = bpy.data.images.load(str(HDRI), check_existing=True)
    tc = nb.node("ShaderNodeTexCoord")
    mp = nb.node("ShaderNodeMapping")
    s = sun_direction()
    phi_s = math.atan2(s.y, -s.x)
    mp.inputs["Rotation"].default_value = (0.0, 0.0, phi_s - HDRI_SUN_PHI)
    nb.link(tc.outputs["Generated"], mp.inputs["Vector"])
    nb.link(mp.outputs["Vector"], env.inputs["Vector"])
    # The sun lamp carries the sun; clamp the HDRI's own disk out of the sky.
    clamp = nb.vmath("MINIMUM", env.outputs["Color"], (14.0, 14.0, 14.0))
    nb.link(clamp, bg.inputs["Color"])
    bg.inputs["Strength"].default_value = strength
    nb.link(bg.outputs[0], out.inputs["Surface"])
    bpy.context.scene.world = world
    return world


def build_sun(coll, energy: float = 4.2):
    data = bpy.data.lights.new("VV_sun", "SUN")
    data.energy = energy
    data.color = (1.0, 0.955, 0.89)
    data.angle = math.radians(0.8)
    obj = bpy.data.objects.new("VV_sun", data)
    coll.objects.link(obj)
    obj.rotation_euler = (-sun_direction()).to_track_quat("-Z", "Y").to_euler()
    return obj


def build_vortex(coll, centre_dir: Vector, distance: float = 1400.0, size: float = 900.0):
    bm = bmesh.new()
    bmesh.ops.create_grid(bm, x_segments=1, y_segments=1, size=size / 2.0)
    uv = bm.loops.layers.uv.new("UVMap")
    for f in bm.faces:
        for loop in f.loops:
            co = loop.vert.co
            loop[uv].uv = (co.x / size + 0.5, co.y / size + 0.5)
    mat = vortex_material()
    obj = bm_object("VV_vortex", bm, mat, coll)
    d = centre_dir.normalized()
    obj.location = d * distance
    obj.rotation_euler = (-d).to_track_quat("Z", "Y").to_euler()
    obj.visible_shadow = False
    try:
        obj.visible_diffuse = obj.visible_glossy = False
    except AttributeError:
        pass
    return obj, mat


# --------------------------------------------------------------------------------------
# The surroundings: churchyard, walls, gorse and heather, the broken cliff lip, headlands
# --------------------------------------------------------------------------------------


def _clear(x: float, y: float, r: float, keepout) -> bool:
    if NAVE_X0 - 3.0 < x < NAVE_X1 + 3.0 and NAVE_Y0 - 3.0 < y < NAVE_Y1 + 3.0:
        return False
    if path_dist(x, y) < 1.4 + r:
        return False
    if edge_y(x) - y < 1.5 + r:
        return False
    return all(math.hypot(x - kx, y - ky) > kr + r for kx, ky, kr in keepout)


def gravestone(bm, rng, x: float, y: float) -> None:
    w, h, t = rng.uniform(0.45, 0.75), rng.uniform(0.6, 1.15), rng.uniform(0.09, 0.15)
    top = [(math.cos(a) * w / 2, h - w / 2 + math.sin(a) * w / 2 * rng.uniform(0.5, 0.9)) for a in np.linspace(0.0, math.pi, 7)]
    outline = [(w / 2, -0.35)] + top + [(-w / 2, -0.35)]
    if rng.random() < 0.25:   # a few plain crosses
        a, c = w * 0.18, h * 0.62
        outline = [(a, -0.35), (a, c), (w / 2, c), (w / 2, c + 2 * a), (a, c + 2 * a), (a, h), (-a, h), (-a, c + 2 * a), (-w / 2, c + 2 * a), (-w / 2, c), (-a, c), (-a, -0.35)]
    tmp = bmesh.new()
    solid_from_outline(tmp, [outline], "XZ", -t / 2, t / 2)
    m = (Matrix.Translation((x, y, ground_h(x, y))) @ Matrix.Rotation(rng.uniform(-0.6, 0.6) + math.pi * 0.0, 4, "Z")
         @ Matrix.Rotation(rng.uniform(-0.22, 0.22), 4, "X") @ Matrix.Rotation(rng.uniform(-0.12, 0.12), 4, "Y"))
    bmesh.ops.transform(tmp, matrix=m, verts=tmp.verts)
    me = bpy.data.meshes.new("tmp_grave")
    tmp.to_mesh(me)
    tmp.free()
    bm.from_mesh(me)
    bpy.data.meshes.remove(me)


def blob(bm, rng, centre, radii, rough: float = 0.25, subdiv: int = 2) -> None:
    ret = bmesh.ops.create_icosphere(bm, subdivisions=subdiv, radius=1.0)
    seed = rng.uniform(0, 100)
    for v in ret["verts"]:
        n = v.co.normalized()
        k = 1.0 + rough * noise.noise(n * 1.7 + Vector((seed, 0.0, 0.0)))
        v.co = Vector(centre) + Vector((n.x * radii[0] * k, n.y * radii[1] * k, n.z * radii[2] * k))


def bush_material(name: str, base: str, base2: str, fleck: str, fleck_amount: float):
    mat, nb, out = new_material(name)
    obj = nb.coords("Object")
    v = nb.voronoi(nb.vmath("SCALE", obj, scale=1.0), 26.0, "F1")
    n = nb.noise(obj, 3.0, detail=4.0)
    col = nb.mix(nb.maprange(n, 0.35, 0.65, 0.0, 1.0), srgb(base), srgb(base2))
    col = nb.mix(nb.math("MULTIPLY", nb.maprange(v, 0.12, 0.05, 0.0, 1.0), fleck_amount), col, srgb(fleck))
    bsdf = nb.principled(Base_Color=col, Roughness=0.85, Specular_IOR_Level=0.2)
    nb.link(nb.bump(nb.noise(obj, 22.0, detail=3.0), 0.8, 0.05), bsdf.inputs["Normal"])
    nb.link(with_haze(nb, bsdf.outputs[0], 80.0, 2500.0, 0.6), out.inputs["Surface"])
    return mat


def build_surroundings(coll, stone, cliff, keepout) -> Dict[str, object]:
    rng = random.Random(77)
    out: Dict[str, object] = {}
    # Churchyard: leaning gravestones south of the ruin, either side of the path.
    bm = bmesh.new()
    n = 0
    for i in range(600):
        if n >= 46:
            break
        x, y = rng.uniform(-44.0, 30.0), rng.uniform(-30.0, -10.5)
        if not _clear(x, y, 0.8, keepout):
            continue
        # graves stand in loose rows facing east
        y = round(y / 2.4) * 2.4 + rng.uniform(-0.3, 0.3)
        gravestone(bm, rng, x, y)
        n += 1
    out["graves"] = bm_object("VV_graves", bm, stone, coll)
    # Fallen and half-buried stones in the turf.
    bm = bmesh.new()
    n = 0
    for i in range(800):
        if n >= 40:
            break
        x, y = rng.uniform(-70.0, 60.0), rng.uniform(-60.0, 12.0)
        if not _clear(x, y, 0.8, keepout):
            continue
        s_ = rng.uniform(0.3, 0.9)
        rot = Matrix.Rotation(rng.uniform(0, math.tau), 3, "Z") @ Matrix.Rotation(rng.uniform(-0.3, 0.3), 3, "X")
        add_box(bm, (x, y, ground_h(x, y) + s_ * 0.15), (s_ * rng.uniform(1.0, 2.2), s_, s_ * 0.6), rot=rot)
        n += 1
    bmesh.ops.bevel(bm, geom=list(bm.edges), offset=0.04, segments=1, affect="EDGES")
    out["fallen"] = bm_object("VV_fallen", bm, stone, coll)
    # Dry-stone precinct walls, broken in places, with a gap where the path runs through.
    loop = [(-52.0, edge_y(-52.0) - 1.0), (-52.0, -38.0), (44.0, -38.0), (44.0, edge_y(44.0) - 1.0)]
    bm = bmesh.new()
    for (ax, ay), (bx_, by_) in zip(loop, loop[1:]):
        L = math.hypot(bx_ - ax, by_ - ay)
        steps = int(L / 0.9)
        for k in range(steps):
            t0, t1 = k / steps, (k + 1) / steps
            x0, y0 = ax + (bx_ - ax) * t0, ay + (by_ - ay) * t0
            x1, y1 = ax + (bx_ - ax) * t1, ay + (by_ - ay) * t1
            xm, ym = (x0 + x1) / 2, (y0 + y1) / 2
            if path_dist(xm, ym) < 2.2 or rng.random() < 0.05:
                continue
            h = 1.0 + 0.15 * n2(xm * 0.3, ym * 0.3, 31.0) - (0.6 if rng.random() < 0.06 else 0.0)
            ang = math.atan2(y1 - y0, x1 - x0)
            add_box(bm, (xm, ym, ground_h(xm, ym) + h / 2 - 0.15), (0.95, 0.7 + rng.uniform(-0.05, 0.05), h), rot_z=ang + rng.uniform(-0.03, 0.03))
            # coping stones on edge
            add_box(bm, (xm, ym, ground_h(xm, ym) + h - 0.05), (0.9, 0.3, 0.32), rot_z=ang + rng.uniform(-0.1, 0.1))
    bmesh.ops.bevel(bm, geom=list(bm.edges), offset=0.05, segments=1, affect="EDGES")
    out["walls"] = bm_object("VV_drystone", bm, stone, coll)
    # Gorse (dark green, yellow flowers) and heather (purple) in clumps, densest along the
    # walls and toward the cliff; wildflowers are in the turf shader and the grass.
    gorse = bush_material("VV_gorse", "#2c3f17", "#3e5a1c", "#f0c419", 0.85)
    heather = bush_material("VV_heather", "#4a3a3c", "#6b4a63", "#b46aa8", 0.7)
    for name, mat, count, size in (("VV_gorse", gorse, 70, (0.7, 1.6)), ("VV_heather", heather, 90, (0.5, 1.2))):
        bm = bmesh.new()
        n = 0
        for i in range(3000):
            if n >= count:
                break
            if rng.random() < 0.45:   # along a wall
                (ax, ay), (bx_, by_) = rng.choice(list(zip(loop, loop[1:])))
                t = rng.random()
                x, y = ax + (bx_ - ax) * t + rng.uniform(-2.5, 2.5), ay + (by_ - ay) * t + rng.uniform(-2.5, 2.5)
            elif rng.random() < 0.6:   # toward the cliff
                x = rng.uniform(-80.0, 70.0)
                y = edge_y(x) - rng.uniform(2.5, 14.0)
            else:
                x, y = rng.uniform(-90.0, 80.0), rng.uniform(-80.0, 8.0)
            r = rng.uniform(*size)
            if not _clear(x, y, r, keepout):
                continue
            for k in range(rng.randint(1, 3)):
                ox, oy = rng.uniform(-r, r), rng.uniform(-r, r)
                rr = r * rng.uniform(0.6, 1.0)
                blob(bm, rng, (x + ox, y + oy, ground_h(x + ox, y + oy) + rr * 0.25), (rr, rr * rng.uniform(0.8, 1.2), rr * (0.7 if name == "VV_gorse" else 0.4)), 0.3)
            n += 1
        out[name] = bm_object(name, bm, mat, coll, smooth_shade=True)
    # The cliff lip breaks into rock: boulders and slabs along the edge, some overhanging.
    bm = bmesh.new()
    x = -90.0
    while x < 85.0:
        x += rng.uniform(0.8, 3.0)
        if not all(math.hypot(x - kx, edge_y(x) - ky) > kr + 1.0 for kx, ky, kr in keepout):
            continue
        r = rng.uniform(0.4, 1.8)
        y = edge_y(x) + rng.uniform(-1.2, 0.8)
        blob(bm, rng, (x, y, ground_h(x, min(y, edge_y(x) - 0.2)) - r * 0.35), (r * rng.uniform(1.0, 1.8), r, r * rng.uniform(0.5, 0.9)), 0.35, 1)
    out["lip"] = bm_object("VV_lip_rocks", bm, cliff, coll)
    # Distant headlands along the coast: low green tops on sheer cliffs, in the haze.
    bm = bmesh.new()
    for (cx, cy, length, width, height, ang) in ((-760.0, 620.0, 520.0, 160.0, 45.0, 0.5), (420.0, 1650.0, 700.0, 220.0, 60.0, -0.25), (1350.0, 900.0, 600.0, 180.0, 50.0, 0.9)):
        ret = bmesh.ops.create_grid(bm, x_segments=48, y_segments=16, size=0.5)
        R = Matrix.Rotation(ang, 3, "Z")
        for v in ret["verts"]:
            u, w = v.co.x * 2.0, v.co.y * 2.0
            r = max(abs(u) ** 2.2, abs(w) ** 2.2) ** (1 / 2.2)
            top = height * (1.0 - smooth((r - 0.55) / 0.35)) * (1.0 + 0.15 * n2(u * 3.0, w * 3.0, cx * 0.01))
            p = R @ Vector((u * length / 2, w * width / 2, 0.0))
            v.co = Vector((cx + p.x, cy + p.y, SEA_Z - 6.0 + top + 6.0 * (1.0 - smooth((r - 0.9) / 0.1))))
    out["headlands"] = bm_object("VV_headlands", bm, cliff, coll, smooth_shade=True)
    return out
