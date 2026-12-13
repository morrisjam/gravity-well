"""Shared Blender machinery for the scripted, rigged fighters (Vanguard, Duelist).

Each character script owns its palette, skeleton, body, poses, clips and effect cues,
configures `S` with them, then calls these helpers: cel materials and ink outlines,
lofted, sculpted, plated and projected parts skinned to bones, keyed poses run through
damped springs, baking, the clipping check, review rendering, glTF export and metrics.
Helpers read the character state from `S` at call time.
"""

from __future__ import annotations

import json
import math
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable, Dict, List, Optional, Sequence, Tuple

import bmesh
import bpy
from mathutils import Euler, Matrix, Vector
from mathutils.bvhtree import BVHTree


@dataclass(frozen=True)
class IkChain:
    """A two-bone IK arm: `solver` carries the IK constraint toward `target`, `follower`
    copies the target's rotation, and poses blend it in with `weight_key` (x channel) and
    place the target with `location_key`."""

    target: str
    solver: str
    follower: str
    weight_key: str
    location_key: str


@dataclass
class CharacterState:
    prefix: str = "VG"
    asset_id: str = ""
    collection_name: str = ""
    style: str = "toon"
    palette: Dict[str, Dict[str, object]] = field(default_factory=dict)
    materials: Dict[str, "bpy.types.Material"] = field(default_factory=dict)
    bones: Dict[str, "BoneSpec"] = field(default_factory=dict)
    rig: Optional["bpy.types.Object"] = None
    collection: Optional["bpy.types.Collection"] = None
    parts: List["bpy.types.Object"] = field(default_factory=list)
    fx_objects: List["bpy.types.Object"] = field(default_factory=list)
    group_for_bone: Callable[[str], str] = lambda bone: bone
    springs: Dict[str, Tuple[float, float]] = field(default_factory=dict)
    hover_motion: Callable[[float, float], Dict[str, Tuple[float, float, float]]] = lambda phase, amount: {}
    ik_chains: Tuple[IkChain, ...] = ()
    clips: Tuple["Clip", ...] = ()
    key_poses: Dict[str, Dict[str, Tuple[float, float, float]]] = field(default_factory=dict)
    check_pairs: Tuple[Tuple[str, str], ...] = ()
    fx_events: Dict[str, List[Dict[str, object]]] = field(default_factory=dict)
    glb_path: Path = Path()
    fx_events_path: Path = Path()
    metrics_path: Path = Path()
    clipping_path: Path = Path()
    clips_dir: Path = Path()


S = CharacterState()


Vec3 = Tuple[float, float, float]


Vec2 = Tuple[float, float]


Pose = Dict[str, Vec3]


Weights = Dict[str, float]


FRONT: Vec3 = (0.0, -1.0, 0.0)


BACK: Vec3 = (0.0, 1.0, 0.0)


UP: Vec3 = (0.0, 0.0, 1.0)


# Cel shading: bands multiply the base colour; shadows lean cool, like the painted sheets.
TOON_BANDS = ((0.0, (0.50, 0.56, 0.82)), (0.16, (0.78, 0.82, 0.95)), (0.48, (1.0, 1.0, 1.0)))


TOON_RIM = (0.10, 0.15, 0.28)


TOON_OUTLINE = "#0a0e1c"


TOON_OUTLINE_WIDTH = 0.009


TOON_BRIGHTEN = 1.18


NO_OUTLINE = ("glow", "energy", "energy_halo")


def rgba(hex_color: str) -> Tuple[float, float, float, float]:
    value = hex_color.lstrip("#")
    # Hex values are authored in sRGB; Blender material inputs are linear.
    channels = []
    for offset in (0, 2, 4):
        c = int(value[offset : offset + 2], 16) / 255.0
        channels.append(c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4)
    return (channels[0], channels[1], channels[2], 1.0)


def ramp(nodes, stops: Sequence[Tuple[float, Sequence[float]]]) -> bpy.types.Node:
    node = nodes.new("ShaderNodeValToRGB")
    node.color_ramp.interpolation = "CONSTANT"
    elements = node.color_ramp.elements
    elements[0].position, elements[0].color = stops[0][0], (*stops[0][1], 1.0)
    elements[1].position, elements[1].color = stops[-1][0], (*stops[-1][1], 1.0)
    for position, color in stops[1:-1]:
        elements.new(position).color = (*color, 1.0)
    return node


def add_colour(tree, current, colour_socket) -> bpy.types.NodeSocket:
    node = tree.nodes.new("ShaderNodeVectorMath")
    node.operation = "ADD"
    tree.links.new(current, node.inputs[0])
    tree.links.new(colour_socket, node.inputs[1])
    return node.outputs["Vector"]


def light_bands(tree, shader_type: str, stops) -> bpy.types.NodeSocket:
    """Quantise one light response (diffuse or gloss) into flat colour bands."""
    try:
        shader = tree.nodes.new(shader_type)
    except RuntimeError:
        # Blender 4+ merged Glossy into the Anisotropic node type.
        shader = tree.nodes.new("ShaderNodeBsdfAnisotropic")
    if "Color" in shader.inputs:
        shader.inputs["Color"].default_value = (1.0, 1.0, 1.0, 1.0)
    to_rgb = tree.nodes.new("ShaderNodeShaderToRGB")
    tree.links.new(shader.outputs[0], to_rgb.inputs[0])
    bands = ramp(tree.nodes, stops)
    tree.links.new(to_rgb.outputs["Color"], bands.inputs["Fac"])
    return bands.outputs["Color"], shader


def build_toon_material(name: str, spec: Dict[str, object]) -> bpy.types.Material:
    material = bpy.data.materials.new(name=f"{S.prefix}_{name}")
    material.use_nodes = True
    material.diffuse_color = rgba(spec["base"])
    tree = material.node_tree
    tree.nodes.clear()
    output = tree.nodes.new("ShaderNodeOutputMaterial")
    emission = tree.nodes.new("ShaderNodeEmission")
    if "emission" in spec:
        # Glows stay flat and bright; cel shading only applies to lit surfaces.
        emission.inputs["Color"].default_value = rgba(spec["emission"])
        emission.inputs["Strength"].default_value = min(2.2, float(spec["strength"]))
        surface = emission.outputs[0]
        if "alpha" in spec:
            transparent = tree.nodes.new("ShaderNodeBsdfTransparent")
            mix = tree.nodes.new("ShaderNodeMixShader")
            mix.inputs[0].default_value = spec["alpha"]
            tree.links.new(transparent.outputs[0], mix.inputs[1])
            tree.links.new(emission.outputs[0], mix.inputs[2])
            surface = mix.outputs[0]
            material.surface_render_method = "BLENDED"
        tree.links.new(surface, output.inputs["Surface"])
        return material
    base = [min(1.0, c * TOON_BRIGHTEN) for c in rgba(spec["base"])[:3]]
    bands, _ = light_bands(tree, "ShaderNodeBsdfDiffuse", TOON_BANDS)
    tint = tree.nodes.new("ShaderNodeVectorMath")
    tint.operation = "MULTIPLY"
    tint.inputs[0].default_value = base
    tree.links.new(bands, tint.inputs[1])
    current = tint.outputs["Vector"]
    metallic = float(spec.get("metallic", 0.0))
    if metallic > 0.1:
        # One hard highlight band; brighter on steel than on painted armour.
        strength = 0.55 if metallic > 0.5 else 0.2
        gloss, shader = light_bands(tree, "ShaderNodeBsdfGlossy", ((0.0, (0.0, 0.0, 0.0)), (0.6, (strength, strength * 1.05, strength * 1.2))))
        shader.inputs["Roughness"].default_value = 0.28
        current = add_colour(tree, current, gloss)
    facing = tree.nodes.new("ShaderNodeLayerWeight")
    facing.inputs["Blend"].default_value = 0.35
    rim = ramp(tree.nodes, ((0.0, (0.0, 0.0, 0.0)), (0.82, TOON_RIM)))
    tree.links.new(facing.outputs["Facing"], rim.inputs["Fac"])
    current = add_colour(tree, current, rim.outputs["Color"])
    tree.links.new(current, emission.inputs["Color"])
    emission.inputs["Strength"].default_value = 1.0
    tree.links.new(emission.outputs[0], output.inputs["Surface"])
    return material


def build_outline_material() -> bpy.types.Material:
    material = bpy.data.materials.new(name=f"{S.prefix}_outline")
    material.use_nodes = True
    material.use_backface_culling = True
    tree = material.node_tree
    tree.nodes.clear()
    output = tree.nodes.new("ShaderNodeOutputMaterial")
    emission = tree.nodes.new("ShaderNodeEmission")
    emission.inputs["Color"].default_value = rgba(TOON_OUTLINE)
    tree.links.new(emission.outputs[0], output.inputs["Surface"])
    return material


def apply_outlines() -> None:
    """Inverted-hull ink lines: a flipped, back-face-culled shell around each part.

    The shell renders but stays out of the viewport evaluation used by projection and
    the clipping check.
    """
    for obj in S.parts:
        if obj.data.materials[0].name.removeprefix(f"{S.prefix}_") in NO_OUTLINE:
            continue
        outline = obj.modifiers.new("Outline", "SOLIDIFY")
        outline.thickness = TOON_OUTLINE_WIDTH
        outline.offset = 1.0
        outline.use_flip_normals = True
        outline.use_rim = False
        outline.material_offset = 1
        outline.show_viewport = False
        outline.show_render = True


def build_materials() -> None:
    if S.style == "toon":
        for name, spec in S.palette.items():
            S.materials[name] = build_toon_material(name, spec)
        S.materials["outline"] = build_outline_material()
        return
    for name, spec in S.palette.items():
        material = bpy.data.materials.new(name=f"{S.prefix}_{name}")
        material.use_nodes = True
        material.diffuse_color = rgba(spec["base"])
        shader = material.node_tree.nodes["Principled BSDF"]
        shader.inputs["Base Color"].default_value = rgba(spec["base"])
        shader.inputs["Metallic"].default_value = spec.get("metallic", 0.0)
        shader.inputs["Roughness"].default_value = spec.get("roughness", 0.5)
        if "emission" in spec:
            shader.inputs["Emission Color"].default_value = rgba(spec["emission"])
            shader.inputs["Emission Strength"].default_value = spec["strength"]
        if "alpha" in spec:
            shader.inputs["Alpha"].default_value = spec["alpha"]
            material.surface_render_method = "BLENDED"
        S.materials[name] = material


@dataclass(frozen=True)
class BoneSpec:
    name: str
    head: Vec3
    tail: Vec3
    parent: Optional[str]
    roll_hint: Vec3


def mirrored(point: Vec3 | Vector, sign: int) -> Vec3:
    return (point[0] * sign, point[1], point[2])


def finish_part(
    name: str,
    mesh: bpy.types.Mesh,
    material: str,
    bone: Optional[str],
    *,
    weights: Optional[Sequence[Weights]] = None,
    group: Optional[str] = None,
    smooth: bool = True,
    subsurf: int = 0,
    bevel: float = 0.0,
    flat_faces: Sequence[int] = (),
) -> bpy.types.Object:
    bm = bmesh.new()
    bm.from_mesh(mesh)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(mesh)
    bm.free()
    for polygon in mesh.polygons:
        polygon.use_smooth = smooth
    for index in flat_faces:
        mesh.polygons[index].use_smooth = False
    mesh.materials.append(S.materials[material])
    if "outline" in S.materials:
        mesh.materials.append(S.materials["outline"])
    obj = bpy.data.objects.new(name, mesh)
    S.collection.objects.link(obj)
    obj.parent = S.rig
    if weights is None:
        vertex_group = obj.vertex_groups.new(name=bone)
        vertex_group.add(list(range(len(mesh.vertices))), 1.0, "REPLACE")
    else:
        groups: Dict[str, bpy.types.VertexGroup] = {}
        for index, vertex_weights in enumerate(weights):
            for bone_name, weight in vertex_weights.items():
                if weight <= 1e-4:
                    continue
                if bone_name not in groups:
                    groups[bone_name] = obj.vertex_groups.new(name=bone_name)
                groups[bone_name].add([index], weight, "REPLACE")
    armature = obj.modifiers.new("Armature", "ARMATURE")
    armature.object = S.rig
    if bevel > 0.0:
        bevel_mod = obj.modifiers.new("Bevel", "BEVEL")
        bevel_mod.width = bevel
        bevel_mod.segments = 2
        bevel_mod.limit_method = "ANGLE"
        bevel_mod.angle_limit = math.radians(35.0)
        bevel_mod.harden_normals = True
    if subsurf > 0:
        sub = obj.modifiers.new("Subdivision", "SUBSURF")
        # Viewport level drives the (headless) clipping check; render level drives images.
        sub.levels = 1
        sub.render_levels = subsurf
    obj["gw_group"] = group or S.group_for_bone(bone)
    S.parts.append(obj)
    return obj


def part_from_data(name: str, verts, faces, material: str, bone: Optional[str], **kwargs) -> bpy.types.Object:
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata([tuple(v) for v in verts], [], faces)
    mesh.update()
    return finish_part(name, mesh, material, bone, **kwargs)


@dataclass(frozen=True)
class Sec:
    """One loft cross-section: position along the axis, half-width, half-depth, offsets, shape."""

    t: float
    w: float
    d: float
    fo: float = 0.0  # offset along the section's front axis
    so: float = 0.0  # offset along the section's lateral axis
    p: float = 2.0  # superellipse exponent: 1 diamond, 2 ellipse, >2 boxier


def section_frame(axis: Vector, front_hint: Vec3) -> Tuple[Vector, Vector]:
    """Front axis follows the hint; lateral completes the frame. Stable along bent chains."""
    front = Vector(front_hint) - axis * Vector(front_hint).dot(axis)
    if front.length < 0.2:
        front = Vector(UP) - axis * axis.z
    front.normalize()
    return front.cross(axis).normalized(), front


def ring(center: Vector, lat: Vector, front: Vector, sec: Sec, segments: int) -> List[Vector]:
    exponent = 2.0 / sec.p
    points = []
    for k in range(segments):
        theta = 2.0 * math.pi * k / segments
        c, s = math.cos(theta), math.sin(theta)
        x = sec.w * math.copysign(abs(c) ** exponent, c)
        z = sec.d * math.copysign(abs(s) ** exponent, s)
        points.append(center + lat * (x + sec.so) + front * (z + sec.fo))
    return points


def lofted_mesh(rings: Sequence[List[Vector]], centers: Sequence[Vector], axes: Sequence[Vector], radii: Tuple[float, float], cap: float):
    segments = len(rings[0])
    verts = [v for r in rings for v in r]
    faces: List[Tuple[int, ...]] = []
    for i in range(len(rings) - 1):
        for k in range(segments):
            k2 = (k + 1) % segments
            faces.append((i * segments + k, i * segments + k2, (i + 1) * segments + k2, (i + 1) * segments + k))
    verts.append(centers[0] - axes[0] * cap * radii[0])
    verts.append(centers[-1] + axes[-1] * cap * radii[1])
    start_cap, end_cap = len(verts) - 2, len(verts) - 1
    tail = (len(rings) - 1) * segments
    for k in range(segments):
        k2 = (k + 1) % segments
        faces.append((start_cap, k2, k))
        faces.append((end_cap, tail + k, tail + k2))
    return verts, faces


def loft(
    name: str,
    start: Vec3 | Vector,
    end: Vec3 | Vector,
    sections: Sequence[Sec],
    material: str,
    bone: str,
    *,
    segments: int = 20,
    front_hint: Vec3 = FRONT,
    cap: float = 0.45,
    subsurf: int = 2,
    smooth: bool = True,
) -> bpy.types.Object:
    """Rigid loft of superellipse rings along start->end. Section t is a fraction of the length."""
    a = Vector(start)
    axis_vec = Vector(end) - a
    length = axis_vec.length
    axis = axis_vec.normalized()
    lat, front = section_frame(axis, front_hint)
    rings, centers = [], []
    for sec in sections:
        center = a + axis * (sec.t * length)
        centers.append(center)
        rings.append(ring(center, lat, front, sec, segments))
    radii = (min(sections[0].w, sections[0].d), min(sections[-1].w, sections[-1].d))
    verts, faces = lofted_mesh(rings, centers, [axis] * len(rings), radii, cap)
    return part_from_data(name, verts, faces, material, bone, subsurf=subsurf, smooth=smooth)


def bone_loft(name: str, bone: str, sections: Sequence[Sec], material: str, **kwargs) -> bpy.types.Object:
    spec = S.bones[bone]
    return loft(name, spec.head, spec.tail, sections, material, bone, **kwargs)


def smoothstep(x: float) -> float:
    x = min(1.0, max(0.0, x))
    return x * x * (3.0 - 2.0 * x)


def chain_loft(
    name: str,
    joints: Sequence[Vec3 | Vector],
    bones: Sequence[str],
    sections: Sequence[Sec],
    material: str,
    *,
    blends: Sequence[float],
    group: str,
    segments: int = 22,
    front_hint: Vec3 = FRONT,
    cap: float = 0.45,
    subsurf: int = 2,
) -> bpy.types.Object:
    """Continuous skin along a bone chain. Section t is metres along the chain.

    Each ring is weighted to its segment's bone and cross-fades to the next bone over
    +/- blends[k] metres around joint k, so the surface bends smoothly instead of gapping.
    """
    pts = [Vector(p) for p in joints]
    dirs = [(pts[i + 1] - pts[i]).normalized() for i in range(len(pts) - 1)]
    cumulative = [0.0]
    for i in range(len(pts) - 1):
        cumulative.append(cumulative[-1] + (pts[i + 1] - pts[i]).length)
    rings, centers, axes, ring_weights = [], [], [], []
    for sec in sections:
        index = 0
        for i in range(len(dirs)):
            if cumulative[i] <= sec.t:
                index = i
        center = pts[index] + dirs[index] * (sec.t - cumulative[index])
        axis = dirs[index]
        weights: Weights = {bones[index]: 1.0}
        for k in range(1, len(dirs)):
            width = blends[k - 1]
            offset = sec.t - cumulative[k]
            if abs(offset) < width:
                x = smoothstep((offset + width) / (2.0 * width))
                axis = dirs[k - 1].lerp(dirs[k], x).normalized()
                weights = {bones[k - 1]: 1.0 - x}
                weights[bones[k]] = weights.get(bones[k], 0.0) + x
        lat, front = section_frame(axis, front_hint)
        rings.append(ring(center, lat, front, sec, segments))
        centers.append(center)
        axes.append(axis)
        ring_weights.append(weights)
    radii = (min(sections[0].w, sections[0].d), min(sections[-1].w, sections[-1].d))
    verts, faces = lofted_mesh(rings, centers, axes, radii, cap)
    vertex_weights = [w for w in ring_weights for _ in range(segments)] + [ring_weights[0], ring_weights[-1]]
    return part_from_data(name, verts, faces, material, None, weights=vertex_weights, group=group, subsurf=subsurf)


ShapeFn = Callable[[float, float, float], Vec3]


def sculpt_sphere(
    name: str,
    center: Vec3 | Vector,
    radii: Vec3,
    material: str,
    bone: str,
    *,
    shape: Optional[ShapeFn] = None,
    box: float = 0.0,
    rotation: Vec3 = (0.0, 0.0, 0.0),
    cuts: int = 6,
    subsurf: int = 2,
) -> bpy.types.Object:
    """Quad-sphere deformed by an analytic shape function in unit space, then scaled."""
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=2.0)
    bmesh.ops.subdivide_edges(bm, edges=bm.edges[:], cuts=cuts, use_grid_fill=True)
    matrix = Euler(tuple(math.radians(v) for v in rotation)).to_matrix()
    origin = Vector(center)
    for vert in bm.verts:
        cube = vert.co.copy()
        unit = cube.normalized().lerp(cube, box)
        x, y, z = unit
        if shape is not None:
            x, y, z = shape(x, y, z)
        vert.co = origin + matrix @ Vector((x * radii[0], y * radii[1], z * radii[2]))
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    return finish_part(name, mesh, material, bone, subsurf=subsurf)


def polygon_area(points: Sequence[Vec2]) -> float:
    return 0.5 * sum(
        points[i][0] * points[(i + 1) % len(points)][1] - points[(i + 1) % len(points)][0] * points[i][1]
        for i in range(len(points))
    )


def inset_polygon(points: Sequence[Vec2], distance: float) -> List[Vec2]:
    """Mitred inward offset of a simple polygon."""
    pts = [Vector(p) for p in points]
    if polygon_area(points) < 0:
        pts.reverse()
    count = len(pts)
    lines = []
    for i in range(count):
        p0, p1 = pts[i], pts[(i + 1) % count]
        edge = (p1 - p0).normalized()
        lines.append((p0 + Vector((-edge.y, edge.x)) * distance, edge))
    result = []
    for i in range(count):
        (q0, d0), (q1, d1) = lines[i - 1], lines[i]
        denom = d0.x * d1.y - d0.y * d1.x
        if abs(denom) < 1e-9:
            result.append(tuple(q1))
            continue
        diff = q1 - q0
        t = (diff.x * d1.y - diff.y * d1.x) / denom
        result.append(tuple(q0 + d0 * t))
    return result


def subdivide_outline(points: Sequence[Vec2], samples: int) -> List[Vec2]:
    """Add points along each edge in proportion to its length, keeping every corner."""
    pts = [Vector(p) for p in points]
    lengths = [(pts[(i + 1) % len(pts)] - pts[i]).length for i in range(len(pts))]
    total = sum(lengths)
    result: List[Vec2] = []
    for i, p0 in enumerate(pts):
        p1 = pts[(i + 1) % len(pts)]
        steps = max(1, round(samples * lengths[i] / total))
        for step in range(steps):
            result.append(tuple(p0.lerp(p1, step / steps)))
    return result


RING_SCALES = (1.0, 0.68, 0.36)


def filled_polygon(outline: Sequence[Vec2], samples: int) -> Tuple[List[Tuple[float, float, float]], List[Tuple[int, ...]], int]:
    """Fill an outline with concentric rings toward its centroid: (a, b, ring scale) coords."""
    pts = subdivide_outline(outline, samples)
    cx = sum(p[0] for p in pts) / len(pts)
    cy = sum(p[1] for p in pts) / len(pts)
    coords = [(cx + (x - cx) * s, cy + (y - cy) * s, s) for s in RING_SCALES for x, y in pts]
    coords.append((cx, cy, 0.0))
    count = len(pts)
    center = len(coords) - 1
    faces: List[Tuple[int, ...]] = []
    for r in range(len(RING_SCALES) - 1):
        for k in range(count):
            faces.append((r * count + k, r * count + (k + 1) % count, (r + 1) * count + (k + 1) % count, (r + 1) * count + k))
    last = (len(RING_SCALES) - 1) * count
    for k in range(count):
        faces.append((last + k, last + (k + 1) % count, center))
    return coords, faces, count


def solid_from_layers(front: List[Vector], back: List[Vector], faces: List[Tuple[int, ...]], rim: int):
    """Join two filled layers into a closed solid; returns verts, faces and rim face indices."""
    offset = len(front)
    all_faces = list(faces) + [tuple(i + offset for i in face) for face in faces]
    rim_faces = []
    for k in range(rim):
        rim_faces.append(len(all_faces))
        all_faces.append((k, offset + k, offset + (k + 1) % rim, (k + 1) % rim))
    return front + back, all_faces, rim_faces


def plate(
    name: str,
    outline: Sequence[Vec2],
    origin: Vec3 | Vector,
    u_axis: Vector,
    v_axis: Vector,
    thickness: float,
    material: str,
    bone: str,
    *,
    normal_offset: float = 0.0,
    bevel: float = 0.003,
    taper: Optional[Tuple[str, float]] = None,
    curve: float = 0.0,
    curve_mid: Optional[float] = None,
    samples: int = 28,
) -> bpy.types.Object:
    """Plate from a 2D outline in the (u, v) plane, extruded along u x v.

    taper=("u" or "v", ratio) thins the plate toward the far end of that axis.
    curve bends the plate about the v axis, pulling its u edges back against the normal.
    """
    o = Vector(origin)
    normal = u_axis.cross(v_axis).normalized()
    us = [p[0] for p in outline]
    mid = curve_mid if curve_mid is not None else 0.5 * (min(us) + max(us))

    def local_thickness(a: float, b: float) -> float:
        if taper is None:
            return thickness
        axis = 0 if taper[0] == "u" else 1
        values = [p[axis] for p in outline]
        x = ((a, b)[axis] - min(values)) / max(1e-9, max(values) - min(values))
        return thickness * (1.0 + (taper[1] - 1.0) * min(1.0, max(0.0, x)))

    coords, faces, rim = filled_polygon(outline, samples)
    layers = []
    for side in (0.5, -0.5):
        layers.append(
            [o + u_axis * a + v_axis * b + normal * (normal_offset + side * local_thickness(a, b) - curve * (a - mid) ** 2) for a, b, _ in coords]
        )
    verts, all_faces, rim_faces = solid_from_layers(layers[0], layers[1], faces, rim)
    return part_from_data(name, verts, all_faces, material, bone, smooth=True, bevel=bevel, flat_faces=rim_faces)


class Projector:
    """Map 2D plate coordinates onto a part's evaluated surface by ray casting."""

    def __init__(self, target: bpy.types.Object, origin: Vec3, u_axis: Vec3, v_axis: Vec3, ray: Vec3):
        bpy.context.view_layer.update()
        depsgraph = bpy.context.evaluated_depsgraph_get()
        self.bvh = BVHTree.FromObject(target.evaluated_get(depsgraph), depsgraph)
        self.origin = Vector(origin)
        self.u = Vector(u_axis)
        self.v = Vector(v_axis)
        self.ray = Vector(ray).normalized()

    def __call__(self, a: float, b: float) -> Tuple[Vector, Vector]:
        start = self.origin + self.u * a + self.v * b
        hit, normal, _, _ = self.bvh.ray_cast(start, self.ray, 4.0)
        if hit is None:
            hit, normal, _, _ = self.bvh.find_nearest(start + self.ray * 1.0)
        if normal.dot(self.ray) > 0.0:
            normal = -normal
        return hit, normal


def front_projector(target: bpy.types.Object) -> Projector:
    return Projector(target, (0.0, -1.0, 0.0), (1.0, 0.0, 0.0), (0.0, 0.0, 1.0), BACK)


def back_projector(target: bpy.types.Object) -> Projector:
    return Projector(target, (0.0, 1.0, 0.0), (1.0, 0.0, 0.0), (0.0, 0.0, 1.0), FRONT)


def side_projector(target: bpy.types.Object, sign: int) -> Projector:
    """Outline coordinates are (y, z); sign +1 projects onto the character's left side."""
    return Projector(target, (sign * 1.0, 0.0, 0.0), (0.0, 1.0, 0.0), (0.0, 0.0, 1.0), (-sign * 1.0, 0.0, 0.0))


def shell_patch(
    name: str,
    outline: Sequence[Vec2],
    projector: Projector,
    material: str,
    bone: str,
    *,
    out: float = 0.01,
    inn: float = 0.01,
    bulge: float = 0.0,
    samples: int = 28,
) -> bpy.types.Object:
    """Raised plate conformed to a surface. bulge domes the centre outward (lens eyes)."""
    coords, faces, rim = filled_polygon(outline, samples)
    hits = [projector(a, b) for a, b, _ in coords]
    # Lean offsets toward the viewer on grazing surfaces so silhouette edges don't spike out.
    lift = [(normal - projector.ray).normalized() for _, normal in hits]
    front = [hit + d * (out + bulge * (1.0 - s * s)) for (hit, _), d, (_, _, s) in zip(hits, lift, coords)]
    back = [hit - d * inn for (hit, _), d in zip(hits, lift)]
    verts, all_faces, rim_faces = solid_from_layers(front, back, faces, rim)
    return part_from_data(name, verts, all_faces, material, bone, smooth=True, flat_faces=rim_faces)


def mirror_outline(points: Sequence[Vec2]) -> List[Vec2]:
    return [(-x, y) for x, y in points]


def oval(center: Vec2, axis: Vec2, half_length: float, half_width: float, *, points: int = 16, squareness: float = 2.4, taper: float = 1.0) -> List[Vec2]:
    """Rounded plate outline laid along a 2D axis, like a muscle lobe.

    squareness is the superellipse exponent (2 ellipse, higher boxier); taper < 1 narrows
    the outline toward the +axis end.
    """
    c, a = Vector(center), Vector(axis).normalized()
    n = Vector((-a.y, a.x))
    exponent = 2.0 / squareness
    outline = []
    for k in range(points):
        theta = 2.0 * math.pi * k / points
        u = half_length * math.copysign(abs(math.cos(theta)) ** exponent, math.cos(theta))
        w = half_width * math.copysign(abs(math.sin(theta)) ** exponent, math.sin(theta))
        w *= 1.0 + (taper - 1.0) * (u / half_length + 1.0) * 0.5
        outline.append(tuple(c + a * u + n * w))
    return outline


def bezier(p0: Vec3, p1: Vec3, p2: Vec3, samples: int) -> List[Vector]:
    """Quadratic Bezier from p0 to p2 pulled toward p1."""
    a, b, c = Vector(p0), Vector(p1), Vector(p2)
    return [a * (1 - t) ** 2 + b * 2 * (1 - t) * t + c * t * t for t in (i / (samples - 1) for i in range(samples))]


def sweep(
    name: str,
    path: Sequence[Vector],
    sizes: Sequence[Tuple[float, float]],
    material: str,
    bone: str,
    *,
    front_hint: Vec3 = FRONT,
    p: float = 2.0,
    segments: int = 12,
    cap: float = 0.3,
    subsurf: int = 1,
) -> bpy.types.Object:
    """Rigid tube along a curved path; sizes are (half-width, half-depth) per path point."""
    rings, centers, axes = [], [], []
    last = len(path) - 1
    for index, point in enumerate(path):
        axis = (path[min(index + 1, last)] - path[max(index - 1, 0)]).normalized()
        lat, front = section_frame(axis, front_hint)
        w, d = sizes[index]
        rings.append(ring(point, lat, front, Sec(0.0, w, d, p=p), segments))
        centers.append(point)
        axes.append(axis)
    verts, faces = lofted_mesh(rings, centers, axes, (min(sizes[0]), min(sizes[-1])), cap)
    return part_from_data(name, verts, faces, material, bone, subsurf=subsurf)


def merged(base: Pose, overrides: Pose) -> Pose:
    pose = dict(base)
    pose.update(overrides)
    return pose


def add_pose(a: Pose, b: Pose) -> Pose:
    result = dict(a)
    for name, offset in b.items():
        result[name] = tuple(x + y for x, y in zip(result.get(name, (0.0, 0.0, 0.0)), offset))
    return result


def mix_pose(a: Pose, b: Pose, weight: float) -> Pose:
    result: Pose = {}
    for name in set(a) | set(b):
        va = a.get(name, (0.0, 0.0, 0.0))
        vb = b.get(name, (0.0, 0.0, 0.0))
        result[name] = tuple(x + (y - x) * weight for x, y in zip(va, vb))
    return result


def ease(kind: str, x: float) -> float:
    if kind == "linear":
        return x
    if kind == "in":
        return x * x * x
    if kind == "out":
        return 1.0 - (1.0 - x) ** 3
    if kind == "back":
        # Ease out with a small overshoot that settles back onto the key.
        c1 = 1.4
        return 1.0 + (c1 + 1.0) * (x - 1.0) ** 3 + c1 * (x - 1.0) ** 2
    return x * x * (3.0 - 2.0 * x)


@dataclass(frozen=True)
class Key:
    frame: float
    pose: Pose
    ease: str = "spline"  # spline flows through keys; inout/in/out/back/linear ease per segment


def key_slope(v0: Optional[float], v1: float, v2: Optional[float], t0: float, t1: float, t2: float) -> float:
    """Monotone slope at a key: zero at extrema and holds, so motion never overshoots a key.

    Overshoot is authored as explicit keys instead, which keeps holds perfectly still.
    """
    if v0 is None or v2 is None:
        return 0.0
    s0 = (v1 - v0) / (t1 - t0)
    s1 = (v2 - v1) / (t2 - t1)
    if s0 * s1 <= 0.0:
        return 0.0
    slope = 0.5 * (s0 + s1)
    return math.copysign(min(abs(slope), 3.0 * min(abs(s0), abs(s1))), slope)


def sample_keys(keys: Sequence[Key], frame: float, loop: bool = False) -> Pose:
    if frame <= keys[0].frame:
        return keys[0].pose
    if frame >= keys[-1].frame:
        return keys[-1].pose
    index = max(i for i in range(len(keys) - 1) if keys[i].frame <= frame)
    a, b = keys[index], keys[index + 1]
    x = (frame - a.frame) / (b.frame - a.frame)
    if b.ease != "spline":
        return mix_pose(a.pose, b.pose, ease(b.ease, x))
    period = keys[-1].frame - keys[0].frame
    before = keys[index - 1] if index > 0 else (Key(keys[-2].frame - period, keys[-2].pose) if loop else None)
    after = keys[index + 2] if index + 2 < len(keys) else (Key(keys[1].frame + period, keys[1].pose) if loop else None)
    duration = b.frame - a.frame
    h00, h10 = 2 * x**3 - 3 * x**2 + 1, x**3 - 2 * x**2 + x
    h01, h11 = -2 * x**3 + 3 * x**2, x**3 - x**2
    zero = (0.0, 0.0, 0.0)
    result: Pose = {}
    for name in set(a.pose) | set(b.pose):
        p1, p2 = a.pose.get(name, zero), b.pose.get(name, zero)
        p0 = before.pose.get(name, zero) if before else None
        p3 = after.pose.get(name, zero) if after else None
        values = []
        for c in range(3):
            m1 = key_slope(p0[c] if p0 else None, p1[c], p2[c], before.frame if before else 0.0, a.frame, b.frame)
            m2 = key_slope(p1[c], p2[c], p3[c] if p3 else None, a.frame, b.frame, after.frame if after else 0.0)
            values.append(h00 * p1[c] + h10 * m1 * duration + h01 * p2[c] + h11 * m2 * duration)
        result[name] = tuple(values)
    return result


def simulate_springs(targets: Sequence[Pose], loop: bool, snap: float) -> List[Pose]:
    """Run each sprung channel through a damped spring chasing its per-frame target.

    Loops run three cycles and keep the last, so the springs have settled into the cycle.
    """
    substeps = 8
    h = 1.0 / (24.0 * substeps)
    state: Dict[str, Tuple[List[float], List[float]]] = {
        name: (list(targets[0].get(name, (0.0, 0.0, 0.0))), [0.0, 0.0, 0.0]) for name in S.springs
    }
    result: List[Pose] = []
    for cycle in range(3 if loop else 1):
        result = []
        for target in targets:
            pose = dict(target)
            for name, (frequency, damping) in S.springs.items():
                goal = target.get(name, (0.0, 0.0, 0.0))
                position, velocity = state[name]
                omega = 2.0 * math.pi * frequency * snap
                for _ in range(substeps):
                    for c in range(3):
                        velocity[c] += (omega * omega * (goal[c] - position[c]) - 2.0 * damping * omega * velocity[c]) * h
                        position[c] += velocity[c] * h
                pose[name] = tuple(position)
            result.append(pose)
    return result


@dataclass(frozen=True)
class Clip:
    name: str
    frames: int
    keys: Tuple[Key, ...]
    loop: bool = False
    camera_azimuth: float = -62.0
    camera_elevation: float = 8.0
    hover: float = 1.0
    hover_cycles: float = 1.0
    snap: float = 1.0  # scales spring stiffness; above 1 keeps fast moves crisp
    notes: str = ""


def pose_bone_world(name: str) -> Matrix:
    return S.rig.matrix_world @ S.rig.pose.bones[name].matrix


def evaluate(pose: Pose) -> None:
    apply_pose(pose)
    bpy.context.view_layer.update()


def root_location(world: Vec3) -> Vec3:
    # Root bone: local X = world X, local Y = world Z, local Z = world -Y.
    return (world[0], world[2], -world[1])


def apply_pose(pose: Pose) -> None:
    for pose_bone in S.rig.pose.bones:
        rx, ry, rz = pose.get(pose_bone.name, (0.0, 0.0, 0.0))
        pose_bone.rotation_euler = (math.radians(rx), math.radians(ry), math.radians(rz))
        pose_bone.location = (0.0, 0.0, 0.0)
    S.rig.pose.bones["root"].location = root_location(pose.get("_loc", (0.0, 0.0, 0.0)))
    for chain in S.ik_chains:
        S.rig.pose.bones[chain.target].location = pose.get(chain.location_key, (0.0, 0.0, 0.0))
        ik = pose.get(chain.weight_key, (0.0, 0.0, 0.0))[0]
        S.rig.pose.bones[chain.solver].constraints["IK"].influence = ik
        S.rig.pose.bones[chain.follower].constraints["Copy Rotation"].influence = ik


_CLIP_POSES: Dict[str, List[Pose]] = {}


def clip_poses(clip: Clip) -> List[Pose]:
    """Per-frame poses: keyed targets plus hover, then run through the springs."""
    if clip.name not in _CLIP_POSES:
        targets = []
        for frame in range(1, clip.frames + 1):
            phase = clip.hover_cycles * (frame - 1) / clip.frames
            targets.append(add_pose(sample_keys(clip.keys, frame, clip.loop), S.hover_motion(phase, clip.hover)))
        _CLIP_POSES[clip.name] = simulate_springs(targets, clip.loop, clip.snap)
    return _CLIP_POSES[clip.name]


def bake_clip(clip: Clip) -> bpy.types.Action:
    S.rig.animation_data_create()
    action = bpy.data.actions.new(f"{S.prefix}_{clip.name}")
    action.use_fake_user = True
    S.rig.animation_data.action = action
    for frame, pose in enumerate(clip_poses(clip), start=1):
        apply_pose(pose)
        for pose_bone in S.rig.pose.bones:
            pose_bone.keyframe_insert("rotation_euler", frame=frame)
        S.rig.pose.bones["root"].keyframe_insert("location", frame=frame)
        for chain in S.ik_chains:
            S.rig.pose.bones[chain.target].keyframe_insert("location", frame=frame)
            S.rig.pose.bones[chain.solver].constraints["IK"].keyframe_insert("influence", frame=frame)
            S.rig.pose.bones[chain.follower].constraints["Copy Rotation"].keyframe_insert("influence", frame=frame)
    return action


def region_trees() -> Dict[str, BVHTree]:
    bpy.context.view_layer.update()
    depsgraph = bpy.context.evaluated_depsgraph_get()
    data: Dict[str, Tuple[List[Vector], List[Tuple[int, ...]]]] = {}
    for obj in S.parts:
        group = obj["gw_group"]
        if group == "mount":
            continue
        evaluated = obj.evaluated_get(depsgraph)
        mesh = evaluated.to_mesh()
        verts, polys = data.setdefault(group, ([], []))
        base = len(verts)
        matrix = obj.matrix_world
        verts.extend(matrix @ v.co for v in mesh.vertices)
        polys.extend(tuple(base + i for i in p.vertices) for p in mesh.polygons)
        evaluated.to_mesh_clear()
    return {group: BVHTree.FromPolygons(verts, polys) for group, (verts, polys) in data.items()}


def overlaps() -> Dict[str, int]:
    trees = region_trees()
    return {f"{a} x {b}": len(trees[a].overlap(trees[b])) for a, b in S.check_pairs}


def check_clipping(names: Sequence[str]) -> Dict[str, Dict[str, object]]:
    """Report frames where body regions interpenetrate, above the rest-pose baseline."""
    apply_pose({})
    baseline = overlaps()
    report: Dict[str, Dict[str, object]] = {}
    for clip in S.clips:
        if names and clip.name not in names:
            continue
        per_pair: Dict[str, List[Tuple[int, int]]] = {}
        poses = clip_poses(clip)
        for frame in range(1, clip.frames + 1, 2):
            apply_pose(poses[frame - 1])
            for pair, count in overlaps().items():
                excess = count - baseline[pair]
                if excess > 0:
                    per_pair.setdefault(pair, []).append((frame, excess))
        report[clip.name] = {
            pair: {"frames": f"{hits[0][0]}-{hits[-1][0]}", "sampledFrames": len(hits), "maxTriangles": max(c for _, c in hits)}
            for pair, hits in per_pair.items()
        }
    for name, pose in S.key_poses.items():
        apply_pose(pose)
        hits = {pair: count - baseline[pair] for pair, count in overlaps().items() if count > baseline[pair]}
        report[f"pose:{name}"] = hits
    apply_pose({})
    report["baseline"] = baseline
    S.clipping_path.parent.mkdir(parents=True, exist_ok=True)
    S.clipping_path.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    for name, value in report.items():
        if name != "baseline":
            print(f"CLIPPING {name}: {json.dumps(value)}")
    return report


def clear_scene() -> None:
    for obj in list(bpy.data.objects):
        bpy.data.objects.remove(obj, do_unlink=True)
    for collection in (bpy.data.meshes, bpy.data.materials, bpy.data.armatures, bpy.data.cameras, bpy.data.lights, bpy.data.actions):
        for block in list(collection):
            collection.remove(block)


def aim(obj: bpy.types.Object, direction: Vector) -> None:
    obj.rotation_euler = direction.normalized().to_track_quat("-Z", "Y").to_euler()


def setup_scene() -> bpy.types.Object:
    scene = bpy.context.scene
    S.collection = bpy.data.collections.new(S.collection_name)
    scene.collection.children.link(S.collection)
    scene.render.engine = "BLENDER_EEVEE"
    scene.eevee.taa_render_samples = 32
    scene.render.film_transparent = True
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGBA"
    scene.render.fps = 24
    scene.view_settings.view_transform = "Standard" if S.style == "toon" else "AgX"
    world = bpy.data.worlds.new(f"{S.prefix}_World")
    world.use_nodes = True
    background = world.node_tree.nodes["Background"]
    background.inputs["Color"].default_value = (0.16, 0.18, 0.23, 1.0)
    # Toon bands read one key light only, so the world adds no ambient light.
    background.inputs["Strength"].default_value = 0.0 if S.style == "toon" else 0.9
    scene.world = world
    if S.style == "toon":
        # Strength pi makes a white diffuse surface read 1.0 facing the light.
        lights = (("key", math.pi, 1.0, (1.0, 1.0, 1.0), Vector((0.4, 1.0, -0.9))),)
    else:
        lights = (
            ("key", 3.2, 1.0, (1.0, 0.96, 0.9), Vector((0.5, 1.0, -1.2))),
            ("rim", 4.0, 1.0, (0.75, 0.85, 1.0), Vector((-0.7, -1.0, -0.6))),
            ("bounce", 0.8, 0.0, (1.0, 0.7, 0.45), Vector((0.0, 1.0, 0.35))),
        )
    for name, energy, specular, color, direction in lights:
        light_data = bpy.data.lights.new(name, "SUN")
        light_data.energy = energy
        light_data.specular_factor = specular
        light_data.color = color
        light_data.use_shadow = S.style != "toon"
        light_data.angle = math.radians(6.0)
        light = bpy.data.objects.new(name, light_data)
        scene.collection.objects.link(light)
        aim(light, direction)
    camera_data = bpy.data.cameras.new(f"{S.prefix}_Camera")
    camera = bpy.data.objects.new(f"{S.prefix}_Camera", camera_data)
    scene.collection.objects.link(camera)
    scene.camera = camera
    return camera


@dataclass(frozen=True)
class Shot:
    name: str
    azimuth: float  # 0 = front, -90 = his right side (faces screen right), 180 = back
    elevation: float = 6.0
    target: Vec3 = (0.0, 0.0, 1.0)
    ortho: Optional[float] = 2.5  # None = perspective
    lens: float = 85.0
    size: Tuple[int, int] = (600, 900)
    distance: float = 8.0


def place_camera(camera: bpy.types.Object, shot: Shot) -> None:
    az, el = math.radians(shot.azimuth), math.radians(shot.elevation)
    target = Vector(shot.target)
    offset = Vector((math.sin(az) * math.cos(el), -math.cos(az) * math.cos(el), math.sin(el))) * shot.distance
    camera.location = target + offset
    aim(camera, -offset)
    if shot.ortho is not None:
        camera.data.type = "ORTHO"
        camera.data.ortho_scale = shot.ortho
    else:
        camera.data.type = "PERSP"
        camera.data.lens = shot.lens
    camera.data.sensor_fit = "AUTO"
    camera.data.clip_end = 100.0
    scene = bpy.context.scene
    scene.render.resolution_x, scene.render.resolution_y = shot.size
    scene.render.resolution_percentage = 100


def render_to(path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    bpy.context.scene.render.filepath = str(path)
    bpy.ops.render.render(write_still=True)


def render_clips(camera: bpy.types.Object, names: Sequence[str]) -> None:
    scene = bpy.context.scene
    for clip in S.clips:
        if names and clip.name not in names:
            continue
        S.rig.animation_data.action = bpy.data.actions[f"{S.prefix}_{clip.name}"]
        scene.frame_start, scene.frame_end = 1, clip.frames
        place_camera(camera, Shot(clip.name, clip.camera_azimuth, clip.camera_elevation, (0.0, -0.1, 1.0), 3.5, size=(512, 512)))
        out_dir = S.clips_dir / clip.name
        out_dir.mkdir(parents=True, exist_ok=True)
        for old in out_dir.glob("*.png"):
            old.unlink()
        scene.render.filepath = str(out_dir / "####")
        bpy.ops.render.render(animation=True)
    S.rig.animation_data.action = None
    apply_pose({})


def export_glb() -> None:
    """Skinned glTF with every baked action, for the three.js character workshop.

    Run with --style plain so materials export as standard PBR colours; the workshop
    rebuilds the cel look in its own shaders.
    """
    S.rig.animation_data.action = None
    apply_pose({})
    if any("gw_layer" in part for part in S.parts):
        from gw_armour import merge_armour
        merge_armour()
    bpy.ops.object.select_all(action="DESELECT")
    for obj in (S.rig, *S.parts, *S.fx_objects):
        obj.select_set(True)
    bpy.context.view_layer.objects.active = S.rig
    S.glb_path.parent.mkdir(parents=True, exist_ok=True)
    bpy.ops.export_scene.gltf(
        filepath=str(S.glb_path),
        export_format="GLB",
        use_selection=True,
        export_apply=True,
        export_animations=True,
        export_animation_mode="ACTIONS",
        export_force_sampling=True,
        export_cameras=False,
        export_lights=False,
        export_yup=True,
    )
    print(f"GLB {S.glb_path} {S.glb_path.stat().st_size} bytes")
    events = {"fps": 24, "clips": {f"{S.prefix}_{name}": cues for name, cues in S.fx_events.items()}}
    S.fx_events_path.write_text(json.dumps(events, indent=2) + "\n", encoding="utf-8")


def write_metrics() -> None:
    bpy.context.view_layer.update()
    depsgraph = bpy.context.evaluated_depsgraph_get()
    triangles = 0
    for obj in S.parts:
        mesh = obj.evaluated_get(depsgraph).to_mesh()
        mesh.calc_loop_triangles()
        triangles += len(mesh.loop_triangles)
        obj.evaluated_get(depsgraph).to_mesh_clear()
    metrics = {
        "assetId": S.asset_id,
        "blenderVersion": bpy.app.version_string,
        "parts": len(S.parts),
        "bones": len(S.rig.data.bones),
        "viewportTriangles": triangles,
        "clips": {clip.name: {"frames": clip.frames, "fps": 24, "loop": clip.loop, "notes": clip.notes} for clip in S.clips},
    }
    S.metrics_path.parent.mkdir(parents=True, exist_ok=True)
    S.metrics_path.write_text(json.dumps(metrics, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(metrics, indent=2))


def parse_args(argv: Sequence[str]) -> Dict[str, object]:
    args = list(argv[argv.index("--") + 1 :]) if "--" in argv else []
    options: Dict[str, object] = {"stills": False, "poses": False, "pose_names": [], "clips": None, "check": False, "save": True, "style": "toon", "export": False}
    explicit = False

    def names_after(index: int) -> Tuple[int, List[str]]:
        if index + 1 < len(args) and not args[index + 1].startswith("--"):
            return index + 1, [name for name in args[index + 1].split(",") if name]
        return index, []

    index = 0
    while index < len(args):
        arg = args[index]
        if arg == "--stills":
            options["stills"] = explicit = True
        elif arg == "--poses":
            options["poses"] = explicit = True
            index, options["pose_names"] = names_after(index)
        elif arg == "--clips":
            index, options["clips"] = names_after(index)
            explicit = True
        elif arg == "--check":
            options["check"] = explicit = True
        elif arg == "--no-save":
            options["save"] = False
        elif arg == "--style":
            index += 1
            options["style"] = args[index]
        elif arg == "--export-glb":
            options["export"] = explicit = True
            options["style"] = "plain"
        else:
            raise SystemExit(f"Unknown argument {arg!r}")
        index += 1
    if not explicit:
        options.update({"stills": True, "poses": True, "clips": [], "check": True})
    return options
