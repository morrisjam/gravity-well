"""In-game armour construction in the original fighter's rest space.

Build before rig scaling. Large pieces join the field layer. The character
camera additionally draws pieces named close_* on the very same skeleton.
"""
from contextlib import contextmanager
from math import hypot

import bpy

from gw_rig_common import S, Sec, loft, part_from_data


def panel(name, surface, outline, material, bone, height, *, bevel=0.14, crown=0.001, sides=None):
    """Conform a stepped plate to the existing shell. All outlines are convex,
    or star-shaped about their centre. The lip sinks into the host surface."""
    cx = sum(x for x, _ in outline) / len(outline)
    cy = sum(y for _, y in outline) / len(outline)
    count = len(outline)
    verts, faces = [], []
    for scale, depth in ((1, -0.002), (1, height * 0.68), (1 - bevel, height)):
        verts.extend(surface(cx + (x - cx) * scale, cy + (y - cy) * scale, depth) for x, y in outline)
    verts.append(surface(cx, cy, height + crown))
    for i in range(count):
        j = (i + 1) % count
        for k in (0, count):
            faces.append((k+i, k+j, k+j+count, k+i+count))
        faces.append((2*count+i, 2*count+j, 3*count))
    faces.append(tuple(reversed(range(count))))
    obj = part_from_data(name, verts, faces, material, bone, smooth=False)
    if sides:
        obj.data.materials.append(S.materials[sides])
        for i in range(count):
            obj.data.polygons[3*i].material_index = 1
    return obj


def on(projector, sign=1, z=0):
    def surface(x, y, depth):
        point, normal = projector(sign*x, y+z)
        return point + (normal - projector.ray).normalized() * depth
    return surface


def band(name, bone, material, start, end, w, d, *, segments=16):
    return loft(name, start, end, [
        Sec(0, w*0.93, d*0.93), Sec(0.18, w, d), Sec(0.82, w, d),
        Sec(1, w*0.93, d*0.93),
    ], material, bone, subsurf=0, segments=segments, cap=0, smooth=False)


def combine(parts, name):
    """Two additional nodes, regardless of the number of small armour pieces.
    Joining keeps the vertex groups and material slots on the skinned mesh."""
    bpy.ops.object.select_all(action='DESELECT')
    for part in parts:
        part.select_set(True)
    bpy.context.view_layer.objects.active = parts[0]
    bpy.ops.object.join()
    parts[0].name = name
    S.parts.append(parts[0])


@contextmanager
def armour_layers():
    start = len(S.parts)
    yield
    for part in S.parts[start:]:
        part["gw_layer"] = "close_armour" if part.name.startswith("close_") else "field_armour"


def merge_armour():
    """Join only at export so clipping checks still see each part's body region."""
    layers = {}
    for part in S.parts:
        if "gw_layer" in part:
            layers.setdefault(part["gw_layer"], []).append(part)
    S.parts[:] = [part for part in S.parts if "gw_layer" not in part]
    for name in ("field_armour", "close_armour"):
        if name in layers:
            combine(layers[name], name)
            del layers[name][0]["gw_layer"]


def ridge(name, surface, path, material, bone, height, *, sides=None):
    """A tapered ridge cut to the host surface, with a buried foot on either side.
    Path entries give the two surface coordinates and the local half-width.
    """
    verts, faces = [], []
    last = len(path) - 1
    for i, (x, y, width) in enumerate(path):
        a, b = path[max(i-1, 0)], path[min(i+1, last)]
        dx, dy = b[0]-a[0], b[1]-a[1]
        scale = width / hypot(dx, dy)
        for across, depth in ((-1, -0.002), (-0.83, 0.55*height), (0, height),
                              (0.83, 0.55*height), (1, -0.002)):
            verts.append(surface(x-dy*scale*across, y+dx*scale*across, depth))
        if i:
            for j in range(5):
                k, m = 5*(i-1)+j, 5*(i-1)+(j+1)%5
                faces.append((k, m, m+5, k+5))
    faces.extend([tuple(range(4, -1, -1)), tuple(range(5*last, 5*last+5))])
    obj = part_from_data(name, verts, faces, material, bone, smooth=False)
    if sides:
        obj.data.materials.append(S.materials[sides])
        for i in range(last):
            for j in (0, 3):
                obj.data.polygons[5*i+j].material_index = 1
    return obj
