"""Parts for build_pilots.py: likeness sculpting, suits, eyes, hair, materials and face shape keys.

Everything that defines a region does it in BASE coordinates: the Blender Studio realistic male as
shipped (1.684 m, facing -Y, arms hanging), stored on the body as the `base_co` attribute, so the
masks don't move when the arms are re-posed or the body is scaled.
"""

from __future__ import annotations

import math
from typing import Dict, List, Optional, Sequence, Tuple

import bmesh
import bpy
import numpy as np
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree

# ---------------------------------------------------------------------------------------------
# numpy utilities (duplicated small helpers so this module stands alone)
# ---------------------------------------------------------------------------------------------


def smooth01(x):
    x = np.clip(x, 0.0, 1.0)
    return x * x * (3 - 2 * x)


def gauss(co, c, r):
    d = (co - np.asarray(c, float)) / np.asarray(r, float)
    return np.exp(-(d * d).sum(-1))


def get_co(me) -> np.ndarray:
    a = np.empty(len(me.vertices) * 3)
    me.vertices.foreach_get("co", a)
    return a.reshape(-1, 3)


def set_co(me, co):
    me.vertices.foreach_set("co", np.asarray(co, float).ravel())
    me.update()


def vnormals(me) -> np.ndarray:
    a = np.empty(len(me.vertices) * 3)
    me.vertex_normals.foreach_get("vector", a)
    return a.reshape(-1, 3)


def set_attr(me, name, values, kind="FLOAT", domain="POINT"):
    a = me.attributes.get(name)
    if a is None:
        a = me.attributes.new(name, kind, domain)
    key = "vector" if kind in ("FLOAT_VECTOR", "FLOAT2") else ("color" if kind in ("FLOAT_COLOR",) else "value")
    a.data.foreach_set(key, np.asarray(values, float).ravel())
    return a


def get_attr(me, name, width=1):
    a = me.attributes[name]
    key = "vector" if width > 1 else "value"
    out = np.empty(len(a.data) * width)
    a.data.foreach_get(key, out)
    return out.reshape(-1, width) if width > 1 else out


def mirror(blobs):
    out = []
    for c, r, d, amp in blobs:
        out.append((c, r, d, amp))
        if abs(c[0]) > 1e-6:
            out.append(((-c[0], c[1], c[2]), r, (-d[0], d[1], d[2]), amp))
    return out


def blob_field(cb, blobs):
    off = np.zeros_like(cb)
    for c, r, d, amp in blobs:
        dd = np.asarray(d, float)
        n = np.linalg.norm(dd)
        off += gauss(cb, c, r)[:, None] * (dd / max(n, 1e-9) * amp)
    return off


HEAD_SETS = (17, 2, 3, 4, 5, 7, 8, 22)

# ---------------------------------------------------------------------------------------------
# Likeness: sculpt-style displacement of the head (base units)
# ---------------------------------------------------------------------------------------------

VANGUARD_FACE = mirror([
    # heavy brow ridge, set low and level
    ((0.034, -0.127, 1.598), (0.024, 0.014, 0.009), (0, -1, 0.15), 0.0060),
    ((0.0, -0.131, 1.594), (0.012, 0.010, 0.010), (0, -1, 0), 0.0024),
    ((0.036, -0.124, 1.603), (0.026, 0.02, 0.010), (0, -0.2, -1), 0.0026),
    ((0.014, -0.130, 1.597), (0.010, 0.012, 0.008), (0, -0.3, -1), 0.0026),
    ((0.034, -0.125, 1.586), (0.016, 0.010, 0.006), (0, -0.3, -1), 0.0012),
    ((0.030, -0.135, 1.525), (0.010, 0.012, 0.022), (-0.3, 1, 0.2), 0.0016),
    # square jaw: wider gonial angles, a firmer jaw line, squarer stronger chin
    ((0.060, -0.050, 1.488), (0.020, 0.030, 0.020), (1, 0, -0.35), 0.0080),
    ((0.048, -0.092, 1.474), (0.022, 0.022, 0.012), (0.6, 0, -1), 0.0038),
    ((0.0, -0.139, 1.474), (0.018, 0.012, 0.012), (0, -1, -0.4), 0.0040),
    ((0.015, -0.135, 1.476), (0.010, 0.012, 0.012), (1, -0.4, 0), 0.0016),
    # high cheekbones, hollow cheeks (lean, hard face)
    ((0.054, -0.100, 1.566), (0.018, 0.016, 0.012), (0.5, -1, 0.2), 0.0022),
    ((0.050, -0.102, 1.526), (0.016, 0.020, 0.015), (-0.4, 1, 0), 0.0045),
    ((0.027, -0.130, 1.509), (0.008, 0.010, 0.007), (0.1, 0.3, -1), 0.0018),
    # straight nose: slightly higher, straighter bridge
    ((0.0, -0.150, 1.566), (0.008, 0.012, 0.016), (0, -1, 0), 0.0020),
    ((0.0, -0.163, 1.545), (0.010, 0.010, 0.008), (0, 0.4, -0.3), 0.0010),
    # thinner, firmer lips
    ((0.0, -0.150, 1.507), (0.024, 0.010, 0.010), (0, 1, 0), 0.0010),
    # round 2, toward the portrait: chiselled cheekbones over hollow cheeks, a defined jaw edge and a
    # firmer, more forward chin; a lean temple
    ((0.056, -0.098, 1.566), (0.016, 0.014, 0.010), (0.6, -0.8, 0.1), 0.0020),
    ((0.052, -0.100, 1.524), (0.016, 0.020, 0.016), (-0.4, 1, 0), 0.0032),
    ((0.050, -0.085, 1.478), (0.012, 0.020, 0.008), (0.5, -0.2, -1), 0.0026),
    ((0.0, -0.141, 1.468), (0.014, 0.010, 0.010), (0, -1, -0.6), 0.0022),
    ((0.062, -0.060, 1.610), (0.014, 0.030, 0.020), (-1, 0, 0), 0.0025),
])

BELL_FACE = mirror([
    # round 3 (James: "the girls are too similar"): the approved portrait's SOFT, ROUNDED OVAL. No
    # tapering jaw and no hollows (that is the Seer now): full apple cheeks, a filled-out lower face
    # with a rounded jaw line, a small soft chin, full lips, a small soft nose, a gentle smooth brow.
    ((0.058, -0.055, 1.490), (0.020, 0.030, 0.022), (-1, 0, 0.2), 0.0058),      # a soft jaw angle: a gentle oval taper
    ((0.046, -0.095, 1.476), (0.020, 0.022, 0.012), (-0.8, 0.2, 0.4), 0.0022),  # ...rounded along the jaw line
    ((0.040, -0.118, 1.540), (0.016, 0.012, 0.014), (0.3, -1, 0.35), 0.0042),   # full apple cheeks
    ((0.052, -0.100, 1.522), (0.016, 0.018, 0.016), (0.6, -0.6, 0), 0.0034),    # filled-out mid cheeks
    ((0.046, -0.104, 1.498), (0.016, 0.018, 0.014), (1, -0.25, -0.2), 0.0024),  # a rounded lower face (outward, not a muzzle)
    ((0.052, -0.100, 1.565), (0.018, 0.016, 0.014), (0.4, -1, 0.4), 0.0012),    # soft cheekbones
    ((0.0, -0.140, 1.470), (0.014, 0.012, 0.010), (0, 0.1, 1), 0.0026),         # a small chin: shorter, not receding
    ((0.013, -0.136, 1.476), (0.010, 0.012, 0.012), (-1, 0, 0), 0.0016),        # ...and soft, not pointed
    ((0.0, -0.150, 1.519), (0.017, 0.008, 0.006), (0, -0.3, 1), 0.0018),        # fuller upper lip (taller, not pushed out)
    ((0.0, -0.148, 1.503), (0.016, 0.008, 0.006), (0, -0.5, -1), 0.0030),       # a full lower lip
    ((0.0, -0.150, 1.512), (0.020, 0.010, 0.016), (0, 1, 0), 0.0020),           # the mouth set back: no pout/muzzle in profile
    ((0.0, -0.152, 1.530), (0.010, 0.010, 0.006), (0, 0, 1), 0.0008),           # a shorter philtrum
    ((0.026, -0.131, 1.511), (0.007, 0.010, 0.008), (-1, 0.3, 0), 0.0007),      # slightly smaller mouth
    ((0.0, -0.163, 1.545), (0.012, 0.012, 0.010), (0, 1, 0), 0.0026),           # smaller nose tip (not upturned)
    ((0.014, -0.150, 1.540), (0.006, 0.010, 0.008), (-1, 0, 0), 0.0036),        # narrow alae
    ((0.0, -0.160, 1.552), (0.010, 0.012, 0.020), (0, 1, 0), 0.0012),           # a less prominent nose
    ((0.0, -0.152, 1.566), (0.005, 0.010, 0.014), (0, -1, 0), 0.0006),          # a fine, low bridge
    ((0.034, -0.126, 1.601), (0.022, 0.014, 0.009), (0, 0.4, 1), 0.0012),       # a gentle, smooth brow
    ((0.0, -0.126, 1.628), (0.040, 0.020, 0.025), (0, -1, 0.2), 0.0012),        # a rounded forehead
])

SEER_FACE = mirror([
    # round 3: LEAN AND ANGULAR, away from Bell's soft oval (the approved portrait: dark, sharp, a
    # little feral): defined high cheekbones over hollow cheeks, a narrow tapering jaw to a pointed
    # chin, thinner firmer lips, a narrow straight nose, lean temples. (A V-taper of the lower face
    # is applied on top in build(); see seer_taper.)
    ((0.034, -0.126, 1.598), (0.022, 0.014, 0.009), (0, -0.4, -1), 0.0014),    # level brows
    ((0.055, -0.098, 1.566), (0.015, 0.013, 0.010), (0.6, -0.8, 0.2), 0.0044),  # defined high cheekbones
    ((0.050, -0.104, 1.524), (0.015, 0.020, 0.016), (-0.4, 1, 0), 0.0062),      # hollow cheeks below them
    ((0.040, -0.118, 1.528), (0.010, 0.012, 0.012), (-0.2, 1, 0), 0.0016),
    ((0.058, -0.055, 1.490), (0.020, 0.030, 0.022), (-1, 0, 0.2), 0.0085),      # narrow jaw angle
    ((0.046, -0.095, 1.476), (0.020, 0.022, 0.012), (-0.8, 0.2, 0.4), 0.0050),  # tapering jaw line
    ((0.030, -0.118, 1.472), (0.012, 0.014, 0.012), (-1, 0.2, 0), 0.0028),
    ((0.064, -0.070, 1.530), (0.016, 0.030, 0.020), (-1, 0, 0), 0.0034),        # slimmer lower cheeks
    ((0.013, -0.135, 1.477), (0.009, 0.012, 0.012), (-1, 0, 0), 0.0030),        # narrow chin
    ((0.0, -0.141, 1.467), (0.009, 0.010, 0.009), (0, -1, -0.7), 0.0032),       # pointed chin, forward and down
    ((0.0, -0.150, 1.519), (0.016, 0.008, 0.005), (0, 0.6, -1), 0.0016),        # thinner, firmer lips
    ((0.0, -0.148, 1.504), (0.015, 0.008, 0.005), (0, 0.6, 1), 0.0016),
    ((0.024, -0.133, 1.511), (0.006, 0.010, 0.008), (0.2, 0.6, 0), 0.0007),     # set corners
    ((0.014, -0.150, 1.540), (0.006, 0.010, 0.008), (-1, 0, 0), 0.0028),        # narrow straight nose
    ((0.0, -0.152, 1.566), (0.005, 0.010, 0.014), (0, -1, 0), 0.0012),
    ((0.0, -0.163, 1.545), (0.012, 0.012, 0.010), (0, 1, 0.2), 0.0012),
    ((0.062, -0.060, 1.610), (0.014, 0.030, 0.020), (-1, 0, 0), 0.0020),        # lean temples
])

ABYSSAL_FACE = mirror([
    # heavy brow ridge, brow hanging over small eyes
    ((0.034, -0.126, 1.599), (0.028, 0.015, 0.011), (0, -1, -0.3), 0.0080),
    ((0.0, -0.130, 1.594), (0.014, 0.012, 0.012), (0, -1, -0.2), 0.0050),
    ((0.012, -0.130, 1.596), (0.010, 0.012, 0.008), (-0.3, -0.3, -1), 0.0030),
    ((0.034, -0.124, 1.592), (0.022, 0.016, 0.008), (0, -0.3, -1), 0.0030),
    # hooded heavy upper lids (soft tissue drops over the lid crease)
    ((0.034, -0.126, 1.583), (0.018, 0.010, 0.006), (0, -0.4, -1), 0.0028),
    # puffy lower lids / cheeks crowding the eyes from below
    ((0.036, -0.122, 1.561), (0.016, 0.010, 0.007), (0, -0.6, 1), 0.0025),
    # broad flat nose
    ((0.012, -0.152, 1.540), (0.012, 0.012, 0.010), (1, -0.2, 0), 0.0035),
    ((0.0, -0.160, 1.546), (0.012, 0.010, 0.012), (0, 1, -0.2), 0.0025),
    ((0.0, -0.150, 1.570), (0.010, 0.012, 0.014), (0, 1, 0), 0.0020),
    # fat cheeks and jowls
    ((0.056, -0.100, 1.540), (0.028, 0.030, 0.028), (1, -0.6, 0), 0.0140),
    ((0.052, -0.085, 1.490), (0.030, 0.034, 0.026), (1, -0.3, -0.6), 0.0230),
    ((0.032, -0.120, 1.478), (0.022, 0.022, 0.018), (0.4, -0.6, -1), 0.0130),
    ((0.040, -0.115, 1.520), (0.016, 0.016, 0.014), (0.3, -1, -0.2), 0.0060),
    # downturned mouth corners, heavy lower lip
    ((0.028, -0.128, 1.508), (0.008, 0.010, 0.008), (0.2, 0.3, -1), 0.0042),
    ((0.034, -0.122, 1.500), (0.010, 0.012, 0.012), (0.3, 0, -1), 0.0025),
    ((0.0, -0.150, 1.502), (0.018, 0.010, 0.008), (0, -1, -0.5), 0.0015),
    # the double chin
    ((0.0, -0.125, 1.462), (0.045, 0.032, 0.020), (0, -0.6, -1), 0.0240),
    ((0.0, -0.095, 1.445), (0.060, 0.045, 0.028), (0, -1, -0.6), 0.0300),
    # a broader, rounder skull
    ((0.065, -0.010, 1.620), (0.030, 0.060, 0.050), (1, 0, 0), 0.0060),
])


def groove_field(cb, polyline, width, depth, direction):
    """A crease along a polyline (base units): displacement `depth` along `direction` (into the
    face), gaussian across `width`."""
    best = np.full(len(cb), np.inf)
    for a, b in zip(polyline[:-1], polyline[1:]):
        a = np.asarray(a, float)
        b = np.asarray(b, float)
        ab = b - a
        t = np.clip(((cb - a) @ ab) / max(ab @ ab, 1e-12), 0, 1)
        d = np.linalg.norm(cb - (a + t[:, None] * ab), axis=1)
        best = np.minimum(best, d)
    dd = np.asarray(direction, float)
    dd = dd / np.linalg.norm(dd)
    return np.exp(-(best / width) ** 2)[:, None] * dd * depth


def mirror_x(poly):
    return [(-p[0], p[1], p[2]) for p in poly]


def face_grooves(cb, spec):
    """spec: list of (polyline, width, depth, direction, mirrored)."""
    off = np.zeros_like(cb)
    for poly, w, d, direc, mir in spec:
        off += groove_field(cb, poly, w, d, direc)
        if mir:
            off += groove_field(cb, mirror_x(poly), w, d, (-direc[0], direc[1], direc[2]))
    return off


ABYSSAL_GROOVES = [
    # frown lines between the brows
    ([(0.006, -0.133, 1.587), (0.007, -0.132, 1.604)], 0.0011, 0.0014, (0, 1, 0), True),
    # forehead creases
    ([(-0.045, -0.118, 1.616), (0.0, -0.128, 1.618), (0.045, -0.118, 1.616)], 0.0013, 0.0009, (0, 1, 0), False),
    ([(-0.042, -0.115, 1.629), (0.0, -0.125, 1.632), (0.042, -0.115, 1.629)], 0.0013, 0.0008, (0, 1, 0), False),
    ([(-0.038, -0.110, 1.642), (0.0, -0.120, 1.645), (0.038, -0.110, 1.642)], 0.0013, 0.0006, (0, 1, 0), False),
    # deep nasolabial folds and marionette lines
    ([(0.020, -0.143, 1.541), (0.030, -0.139, 1.523), (0.034, -0.131, 1.506), (0.034, -0.121, 1.490)], 0.0022, 0.0030,
     (-0.3, 1, 0), True),
    ([(0.030, -0.131, 1.505), (0.036, -0.122, 1.482)], 0.0018, 0.0018, (-0.3, 1, 0), True),
    # chin and neck rolls
    ([(-0.05, -0.11, 1.452), (0.0, -0.125, 1.450), (0.05, -0.11, 1.452)], 0.0028, 0.0035, (0, 1, 0.3), False),
    ([(-0.06, -0.09, 1.428), (0.0, -0.105, 1.424), (0.06, -0.09, 1.428)], 0.0030, 0.0040, (0, 1, 0.3), False),
]

VANGUARD_GROOVES = [
    ([(0.006, -0.133, 1.589), (0.007, -0.132, 1.602)], 0.0009, 0.0008, (0, 1, 0), True),
    ([(0.020, -0.143, 1.541), (0.029, -0.139, 1.523), (0.032, -0.132, 1.508)], 0.0016, 0.0010, (-0.3, 1, 0), True),
]

BELL_GROOVES = []

ABYSSAL_FACE_EXTRA = mirror([
    # an overhanging brow ridge and fat hanging over the lids
    ((0.032, -0.128, 1.600), (0.030, 0.016, 0.012), (0, -1, -0.5), 0.0160),
    ((0.0, -0.132, 1.596), (0.016, 0.014, 0.012), (0, -1, -0.4), 0.0095),
    ((0.035, -0.126, 1.587), (0.020, 0.012, 0.008), (0, -0.5, -1), 0.0045),
    # the frown: chin pushed up into a pressed, pouting lower lip
    ((0.0, -0.140, 1.485), (0.016, 0.010, 0.010), (0, -0.6, 1), 0.0045),
    ((0.0, -0.148, 1.505), (0.012, 0.008, 0.005), (0, -0.3, 1), 0.0020),
    # fleshy cheeks pulled down, sagging jowls
    ((0.045, -0.115, 1.525), (0.022, 0.020, 0.020), (0.3, -1, -0.5), 0.0100),
    ((0.050, -0.100, 1.485), (0.028, 0.030, 0.025), (0.6, -0.3, -1), 0.0200),
    # downturned corners, thin pressed lips
    ((0.027, -0.130, 1.508), (0.010, 0.011, 0.009), (0.05, 0.3, -1), 0.0115),
    ((0.022, -0.137, 1.513), (0.008, 0.010, 0.006), (0, 0.2, -1), 0.0040),
    ((0.034, -0.126, 1.500), (0.012, 0.012, 0.012), (0.2, 0.2, -1), 0.0050),
    ((0.012, -0.131, 1.596), (0.012, 0.012, 0.009), (-0.6, -0.3, -1), 0.0040),
    ((0.0, -0.150, 1.518), (0.025, 0.010, 0.005), (0, 1, -0.5), 0.0018),
    ((0.0, -0.148, 1.505), (0.025, 0.010, 0.005), (0, 1, 0.6), 0.0018),
    # the chins hang over the collar
    ((0.0, -0.120, 1.455), (0.050, 0.035, 0.022), (0, -0.5, -1), 0.0300),
    ((0.0, -0.085, 1.430), (0.070, 0.050, 0.030), (0, -1, -0.3), 0.0350),
])


def sculpt_head(cb: np.ndarray, labels: np.ndarray, blobs, target: Optional[np.ndarray] = None) -> np.ndarray:
    """Blob displacement evaluated in base space (cb) and added to `target` (default cb), so a
    warped head still gets each blob on the right feature."""
    mask = np.isin(labels, HEAD_SETS) | ((labels == 1) & (cb[:, 2] > 1.40))
    off = blob_field(cb, blobs)
    off[~mask] = 0.0
    # keep the eyeball sockets clean: no displacement on the lid inner surfaces
    off[np.isin(labels, (2, 3))] *= 0.3
    return (cb if target is None else target) + off


# ---------------------------------------------------------------------------------------------
# Body warps (the Abyssal's mass) — capsules along the re-posed rest bones
# ---------------------------------------------------------------------------------------------


def capsule_inflate(co: np.ndarray, a, b, scale_profile: Sequence[Tuple[float, float]], reach: float,
                    weight: Optional[np.ndarray] = None, anis: Tuple[float, float, float] = (1, 1, 1)) -> np.ndarray:
    """Push points away from segment a-b: radial distance * k(t) with k from (t, k) pairs.
    reach: distance beyond which a point is unaffected (falls off smoothly)."""
    a = np.asarray(a, float)
    b = np.asarray(b, float)
    ab = b - a
    L2 = ab @ ab
    t_raw = ((co - a) @ ab) / L2
    t = np.clip(t_raw, 0, 1)
    c = a + t[:, None] * ab
    r = co - c
    d = np.linalg.norm(r, axis=1)
    ts = np.array([p[0] for p in scale_profile])
    ks = np.array([p[1] for p in scale_profile])
    k = np.interp(t_raw, ts, ks)
    fall = smooth01((reach - d) / (reach * 0.35))
    if weight is not None:
        fall = fall * weight
    disp = r * ((k - 1.0) * fall)[:, None] * np.asarray(anis)
    return disp


# ---------------------------------------------------------------------------------------------
# Suit fields: plates as signed distances on the base body
# ---------------------------------------------------------------------------------------------


def sd_superellipse(u, v, cu, cv, ru, rv, p=2.6):
    f = (np.abs((u - cu) / ru) ** p + np.abs((v - cv) / rv) ** p) ** (1.0 / p)
    return (f - 1.0) * min(ru, rv)


def limb_coords(cb, a, b, ref):
    """(t along a->b, angle from the reference direction around the axis in degrees, radial dist)."""
    a = np.asarray(a, float)
    b = np.asarray(b, float)
    ax = b - a
    Lm = np.linalg.norm(ax)
    ax /= Lm
    ref = np.asarray(ref, float)
    ref = ref - ax * (ref @ ax)
    ref /= np.linalg.norm(ref)
    side = np.cross(ax, ref)
    r = cb - a
    t = (r @ ax) / Lm
    rr = r - np.outer(r @ ax, ax)
    ang = np.degrees(np.arctan2(rr @ side, rr @ ref))
    return t, ang, np.linalg.norm(rr, axis=1)


def sd_limb_plate(cb, a, b, ref, t0, t1, half_angle, radius_hint):
    t, ang, rad = limb_coords(cb, a, b, ref)
    Lm = np.linalg.norm(np.asarray(b) - np.asarray(a))
    du = np.maximum(t0 - t, t - t1) * Lm                         # along the limb
    dv = (np.abs(ang) - half_angle) / 57.3 * radius_hint         # around it
    # rounded-rectangle combination
    o = np.sqrt(np.maximum(du, 0) ** 2 + np.maximum(dv, 0) ** 2)
    i = np.minimum(np.maximum(du, dv), 0)
    return o + i


def plate_union(ds):
    return np.minimum.reduce(ds)


def vanguard_plates(cb: np.ndarray, L: Dict[str, Vector]) -> Dict[str, np.ndarray]:
    """name -> signed distance (m, base units; negative inside the plate)."""
    x, y, z = cb[:, 0], cb[:, 1], cb[:, 2]
    ax = np.abs(x)
    out = {}
    front = y < -0.03
    back = y > 0.0
    # pectoral plates, split down the sternum
    d = sd_superellipse(ax, z, 0.083, 1.292, 0.074, 0.062, 2.5)
    d = np.maximum(d, 0.012 - ax)
    out["chest"] = np.where(front, d, 1.0)
    # segmented abdomen: four rows, split at the centre line
    rows = []
    for k in range(4):
        zc = 1.170 - k * 0.054
        rows.append(np.maximum(sd_superellipse(ax, z, 0.055, zc, 0.050 - 0.004 * k, 0.021, 3.5), 0.006 - ax))
    out["abs"] = np.where(y < -0.02, plate_union(rows), 1.0)
    # spine plates and shoulder blades
    rows = []
    for k in range(7):
        zc = 1.365 - k * 0.052
        rows.append(sd_superellipse(x, z, 0.0, zc, 0.048 - 0.002 * k, 0.020, 3.0))
    sp = np.where(back, plate_union(rows), 1.0)
    scap = np.where(y > 0.03, sd_superellipse(ax, z, 0.095, 1.275, 0.058, 0.070, 2.4), 1.0)
    out["back"] = np.minimum(sp, scap)
    # shoulder caps (two lames) and upper arm plates
    for sd, sgn in (("L", 1), ("R", -1)):
        sj = np.array(L[f"shoulder_joint.{sd}"])
        el = np.array(L[f"elbow.{sd}"])
        wr = np.array(L[f"wrist.{sd}"])
        cap_c = sj + np.array([0.02 * sgn, 0.0, 0.035])
        d1 = np.linalg.norm(cb - cap_c, axis=1) - 0.075
        d1 = np.maximum(d1, 1.30 - z)
        t, ang, _ = limb_coords(cb, sj, el, (sgn, 0, 0.3))
        d2 = sd_limb_plate(cb, sj, el, (sgn, 0, 0.3), 0.22, 0.42, 80, 0.05)
        d3 = sd_limb_plate(cb, sj, el, (sgn, -0.2, 0), 0.5, 0.82, 60, 0.045)
        out[f"shoulder.{sd}"] = d1
        out[f"lame.{sd}"] = d2
        out[f"upperarm.{sd}"] = d3
        out[f"forearm.{sd}"] = sd_limb_plate(cb, el, wr, (sgn, 0.3, 0.2), 0.14, 0.86, 70, 0.04)
        hp = np.array(L[f"hip.{sd}"])
        kn = np.array(L[f"knee.{sd}"])
        an = np.array(L[f"ankle.{sd}"])
        out[f"thigh.{sd}"] = sd_limb_plate(cb, hp, kn, (0.25 * sgn, -1, 0), 0.18, 0.80, 55, 0.07)
        out[f"knee.{sd}"] = np.linalg.norm(cb - (kn + np.array([0, -0.045, 0.005])), axis=1) - 0.045
        out[f"shin.{sd}"] = sd_limb_plate(cb, kn, an, (0.15 * sgn, -1, 0), 0.14, 0.78, 50, 0.05)
        # hip tassets
        out[f"tasset.{sd}"] = np.where(x * sgn > 0.08, sd_superellipse(y, z, -0.01, 0.905, 0.075, 0.055, 2.5), 1.0)
    return out


def abyssal_plates(cb: np.ndarray, L: Dict[str, Vector]) -> Dict[str, np.ndarray]:
    """Biomech plates for the Abyssal's ribbed suit (base coords, before his width warp)."""
    x, y, z = cb[:, 0], cb[:, 1], cb[:, 2]
    ax = np.abs(x)
    out = {}
    front = y < -0.03
    d = sd_superellipse(ax, z, 0.088, 1.285, 0.070, 0.066, 2.3)
    out["chest"] = np.where(front, np.maximum(d, 0.016 - ax), 1.0)
    rows = []
    for k in range(3):
        rows.append(sd_superellipse(x, z, 0.0, 1.150 - k * 0.062, 0.118 - 0.01 * k, 0.025, 3.2))
    out["belly"] = np.where(y < -0.02, plate_union(rows), 1.0)
    rows = []
    for k in range(8):
        rows.append(sd_superellipse(x, z, 0.0, 1.37 - k * 0.05, 0.05, 0.019, 3.0))
    out["spine"] = np.where(y > 0.0, plate_union(rows), 1.0)
    for sd, sgn in (("L", 1), ("R", -1)):
        sj = np.array(L[f"shoulder_joint.{sd}"])
        el = np.array(L[f"elbow.{sd}"])
        wr = np.array(L[f"wrist.{sd}"])
        c = sj + np.array([0.015 * sgn, 0.0, 0.03])
        out[f"shoulder.{sd}"] = np.maximum(np.linalg.norm(cb - c, axis=1) - 0.085, 1.28 - z)
        out[f"shoulder2.{sd}"] = sd_limb_plate(cb, sj, el, (sgn, 0, 0.3), 0.25, 0.45, 85, 0.06)
        out[f"forearm.{sd}"] = sd_limb_plate(cb, el, wr, (sgn, 0.3, 0.2), 0.15, 0.85, 75, 0.045)
        hp = np.array(L[f"hip.{sd}"])
        kn = np.array(L[f"knee.{sd}"])
        an = np.array(L[f"ankle.{sd}"])
        out[f"thigh.{sd}"] = sd_limb_plate(cb, hp, kn, (0.25 * sgn, -1, 0), 0.2, 0.78, 50, 0.08)
        out[f"shin.{sd}"] = sd_limb_plate(cb, kn, an, (0.15 * sgn, -1, 0), 0.12, 0.75, 50, 0.055)
    return out


# ---------------------------------------------------------------------------------------------
# Applying the suit to the body: offset, plates, cuffs, ribs, material masks
# ---------------------------------------------------------------------------------------------


def suit_displace(me, cb, labels, suit_v: np.ndarray, plates: Dict[str, np.ndarray], spec: dict) -> Dict[str, np.ndarray]:
    """Displace suit vertices along normals; returns per-vertex masks for the materials."""
    co = get_co(me)
    n = vnormals(me)
    s = spec["scale"]
    off = np.zeros(len(co))
    off[suit_v] = spec.get("suit_offset", 0.004)
    # distance from the suit's edge (wrists, neck) for cuffs
    from mathutils.kdtree import KDTree
    edge_v = spec["edge_verts"]
    kd = KDTree(len(edge_v))
    for i, v in enumerate(edge_v):
        kd.insert(cb[v], i)
    kd.balance()
    dist_edge = np.full(len(co), 1.0)
    for v in np.nonzero(suit_v)[0]:
        _c, _i, dd = kd.find(cb[v])
        dist_edge[v] = dd
    cuff = suit_v & (dist_edge < spec.get("cuff_w", 0.018))
    off += np.where(cuff, spec.get("cuff_h", 0.0025) * smooth01((dist_edge - 0.002) / 0.004), 0.0)
    plate_mask = np.zeros(len(co))
    accent = np.zeros(len(co))
    groove = np.zeros(len(co))
    for name, d in plates.items():
        h = spec.get("plate_h", {}).get(name.split(".")[0], spec.get("plate_default_h", 0.006))
        inside = smooth01(-d / spec.get("bevel", 0.005))
        off += np.where(suit_v, h * inside, 0.0)
        g = np.exp(-((d - 0.0015) / 0.0012) ** 2)
        groove = np.maximum(groove, g)
        plate_mask = np.maximum(plate_mask, smooth01(-d / 0.0012 + 0.5))
        if name in spec.get("accent", ()):
            accent = np.maximum(accent, smooth01(-d / 0.0012 + 0.5))
    off -= np.where(suit_v, spec.get("groove_d", 0.0012) * groove * (1 - plate_mask), 0.0)
    if spec.get("ribs"):
        period, amp = spec["ribs"]
        rib = 0.5 + 0.5 * np.cos(2 * np.pi * cb[:, 2] / period)
        rib = rib ** 3
        rib_mask = suit_v & (plate_mask < 0.5)
        off += np.where(rib_mask, amp * rib, 0.0)
    for lo, hi_ in spec.get("shrink_sets", ()):
        sel = (labels >= lo) & (labels <= hi_)
        off[sel] = -0.002
    co = co + n * (off * s)[:, None]
    set_co(me, co)
    plate_mask[~suit_v] = 0.0
    return dict(plate=plate_mask, accent=accent, groove=groove * suit_v)


# ---------------------------------------------------------------------------------------------
# Separate rigid parts: collars, hoses, boots, ports, cables
# ---------------------------------------------------------------------------------------------


def make_obj(name, me, col, mat=None):
    o = bpy.data.objects.new(name, me)
    col.objects.link(o)
    if mat:
        me.materials.append(mat)
    for p in me.polygons:
        p.use_smooth = True
    return o


def lathe_ring(name, centre, axis_up, rings: List[Tuple[float, float, float]], seg=48, col=None, mat=None,
               front_dip: float = 0.0, squash=(1.0, 1.0)):
    """rings: (height along axis, radius, extra) from bottom to top; returns object (world coords).
    front_dip lowers the top rings at the front (-Y) by that much (cos falloff)."""
    up = Vector(axis_up).normalized()
    side = Vector((1, 0, 0))
    fwd = up.cross(side).normalized()        # = -Y-ish
    side = fwd.cross(up).normalized()
    verts = []
    for k, (h, r, _e) in enumerate(rings):
        for i in range(seg):
            a = 2 * math.pi * i / seg
            frontness = max(0.0, -math.sin(a))  # -Y side when a ~ 270 deg
            dip = front_dip * frontness ** 2 * (k / max(1, len(rings) - 1))
            p = Vector(centre) + up * (h - dip) + side * (math.cos(a) * r * squash[0]) + fwd * (-math.sin(a) * r * squash[1])
            verts.append(p)
    faces = []
    for k in range(len(rings) - 1):
        for i in range(seg):
            a = k * seg + i
            b = k * seg + (i + 1) % seg
            faces.append((a, b, b + seg, a + seg))
    me = bpy.data.meshes.new(name)
    me.from_pydata([tuple(v) for v in verts], [], faces)
    return make_obj(name, me, col, mat)


def sweep_tube(name, pts: Sequence[Vector], radius: float, col, mat=None, ribs: float = 0.0, rib_len: float = 0.008,
               seg=16, taper: Sequence[float] = (1.0, 1.0), samples: int = 0, cap=True, rib_sharp=3.0):
    """A corrugated tube along a smooth (Catmull-Rom) path."""
    P = [Vector(p) for p in pts]
    # densify with Catmull-Rom
    dense = []
    n = len(P)
    total = sum((P[i + 1] - P[i]).length for i in range(n - 1))
    per = max(6, int(total / (rib_len / 3 if ribs else 0.01)))
    for i in range(n - 1):
        p0 = P[max(0, i - 1)]
        p1, p2 = P[i], P[i + 1]
        p3 = P[min(n - 1, i + 2)]
        steps = max(2, int(per * (p2 - p1).length / max(total, 1e-6)))
        for k in range(steps):
            t = k / steps
            t2, t3 = t * t, t * t * t
            q = 0.5 * ((2 * p1) + (-p0 + p2) * t + (2 * p0 - 5 * p1 + 4 * p2 - p3) * t2 + (-p0 + 3 * p1 - 3 * p2 + p3) * t3)
            dense.append(q)
    dense.append(P[-1])
    # parallel transport frames
    tangents = []
    for i in range(len(dense)):
        a = dense[max(0, i - 1)]
        b = dense[min(len(dense) - 1, i + 1)]
        tangents.append((b - a).normalized())
    ref = Vector((0, 0, 1)) if abs(tangents[0].z) < 0.9 else Vector((1, 0, 0))
    nrm = (ref - tangents[0] * ref.dot(tangents[0])).normalized()
    verts, faces = [], []
    acc = 0.0
    for i, p in enumerate(dense):
        if i > 0:
            acc += (dense[i] - dense[i - 1]).length
            t_prev, t_cur = tangents[i - 1], tangents[i]
            axis = t_prev.cross(t_cur)
            if axis.length > 1e-8:
                ang = t_prev.angle(t_cur)
                nrm = Matrix.Rotation(ang, 3, axis.normalized()) @ nrm
        binrm = tangents[i].cross(nrm)
        u = acc / max(total, 1e-6)
        r = radius * (taper[0] + (taper[1] - taper[0]) * u)
        if ribs:
            r *= 1.0 + ribs * (0.5 + 0.5 * math.cos(2 * math.pi * acc / rib_len)) ** rib_sharp
        for k in range(seg):
            a = 2 * math.pi * k / seg
            verts.append(p + (nrm * math.cos(a) + binrm * math.sin(a)) * r)
    rings = len(dense)
    for i in range(rings - 1):
        for k in range(seg):
            a = i * seg + k
            b = i * seg + (k + 1) % seg
            faces.append((a, b, b + seg, a + seg))
    if cap:
        faces.append(tuple(range(seg))[::-1])
        faces.append(tuple(range((rings - 1) * seg, rings * seg)))
    me = bpy.data.meshes.new(name)
    me.from_pydata([tuple(v) for v in verts], [], faces)
    return make_obj(name, me, col, mat)


def convex_boot(name, co: np.ndarray, sel: np.ndarray, col, mat=None, inflate=0.004, sole=0.008):
    bm = bmesh.new()
    pts = co[sel].copy()
    pts[:, 2] = np.maximum(pts[:, 2], pts[:, 2].min())
    for p in pts:
        bm.verts.new(p)
    res = bmesh.ops.convex_hull(bm, input=bm.verts[:])
    for v in res.get("geom_interior", []):
        if isinstance(v, bmesh.types.BMVert) and v.is_valid:
            pass
    bmesh.ops.delete(bm, geom=[v for v in bm.verts if not v.link_faces], context="VERTS")
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    bmesh.ops.subdivide_edges(bm, edges=bm.edges[:], cuts=1, use_grid_fill=True)
    bmesh.ops.triangulate(bm, faces=bm.faces[:])
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    co2 = get_co(me)
    me.update()
    n = vnormals(me)
    co2 += n * inflate
    zmin = co2[:, 2].min()
    co2[:, 2] = np.where(co2[:, 2] < zmin + sole, zmin + (co2[:, 2] - zmin) * 0.5, co2[:, 2])
    co2[:, 2] -= zmin - 0.0
    set_co(me, co2)
    o = make_obj(name, me, col, mat)
    m = o.modifiers.new("Smooth", "SUBSURF")
    m.levels = 1
    m.render_levels = 2
    return o


# ---------------------------------------------------------------------------------------------
# Eyes
# ---------------------------------------------------------------------------------------------


def make_eye(name, centre: Vector, radius: float, col, mat_eye, mat_cornea, iris_frac=0.5):
    """Eyeball (looking -Y) with a recessed iris, plus a cornea shell with a bulge."""
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=48, v_segments=32, radius=radius)
    for v in bm.verts:
        p = v.co
        # rotate so the pole looks down -Y
        v.co = Vector((p.x, -p.z, p.y))
    iris_cos = math.sqrt(1 - iris_frac ** 2)
    for v in bm.verts:
        d = v.co.normalized()
        c = -d.y
        if c > iris_cos:
            # flatten into a slightly concave iris plane
            plane = radius * iris_cos
            rr = math.sqrt(max(0.0, 1 - c * c)) * radius
            depth = plane + 0.0004 * (1 - (rr / (radius * iris_frac)) ** 2)
            v.co = Vector((v.co.x, -depth, v.co.z))
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    eye = make_obj(name, me, col, mat_eye)
    eye.location = centre
    # cornea
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=48, v_segments=32, radius=radius * 1.012)
    for v in bm.verts:
        p = v.co
        v.co = Vector((p.x, -p.z, p.y))
        d = v.co.normalized()
        c = -d.y
        if c > 0.80:
            bulge = (c - 0.80) / 0.20
            v.co = d * radius * (1.012 + 0.17 * math.sin(bulge * math.pi / 2) ** 1.2)
    me = bpy.data.meshes.new(name + "_cornea")
    bm.to_mesh(me)
    bm.free()
    cor = make_obj(name + "_cornea", me, col, mat_cornea)
    cor.location = centre
    return eye, cor


def bone_parent_keep(obj, rig, bone):
    mw = obj.matrix_world.copy()
    obj.parent = rig
    obj.parent_type = "BONE"
    obj.parent_bone = bone
    bpy.context.view_layer.update()
    pb = rig.pose.bones[bone]
    bone_tail_mat = rig.matrix_world @ pb.matrix @ Matrix.Translation((0, pb.bone.length, 0))
    obj.matrix_parent_inverse = bone_tail_mat.inverted()
    obj.matrix_basis = mw


# ---------------------------------------------------------------------------------------------
# Hair: curves bound to the body surface (Deform Curves on Surface follows armature + shape keys)
# ---------------------------------------------------------------------------------------------


def surface_sampler(me, tri_mask_fn, rng, count):
    """Area-weighted random points on triangles whose 3 verts pass the mask. Returns
    (points, normals, uvs, tri vertex ids, barycentric)."""
    me.calc_loop_triangles()
    nt = len(me.loop_triangles)
    tv = np.empty(nt * 3, dtype=np.int64)
    me.loop_triangles.foreach_get("vertices", tv)
    tv = tv.reshape(-1, 3)
    tl = np.empty(nt * 3, dtype=np.int64)
    me.loop_triangles.foreach_get("loops", tl)
    tl = tl.reshape(-1, 3)
    co = get_co(me)
    keep = tri_mask_fn(tv)
    idx = np.nonzero(keep)[0]
    a, b, c = co[tv[idx, 0]], co[tv[idx, 1]], co[tv[idx, 2]]
    area = 0.5 * np.linalg.norm(np.cross(b - a, c - a), axis=1)
    p = area / area.sum()
    pick = rng.choice(len(idx), size=count, p=p)
    r1 = np.sqrt(rng.random(count))
    r2 = rng.random(count)
    bary = np.stack([1 - r1, r1 * (1 - r2), r1 * r2], 1)
    T = idx[pick]
    pts = (co[tv[T]] * bary[:, :, None]).sum(1)
    vn = vnormals(me)
    nrm = (vn[tv[T]] * bary[:, :, None]).sum(1)
    nrm /= np.linalg.norm(nrm, axis=1, keepdims=True)
    uvl = me.uv_layers.active.data
    uv = np.empty(len(uvl) * 2)
    uvl.foreach_get("uv", uv)
    uv = uv.reshape(-1, 2)
    uvs = (uv[tl[T]] * bary[:, :, None]).sum(1)
    return pts, nrm, uvs, tv[T], bary


def deform_on_surface_group():
    ng = bpy.data.node_groups.get("GW_DeformCurvesOnSurface")
    if ng:
        return ng
    ng = bpy.data.node_groups.new("GW_DeformCurvesOnSurface", "GeometryNodeTree")
    ng.interface.new_socket(name="Geometry", in_out="INPUT", socket_type="NodeSocketGeometry")
    ng.interface.new_socket(name="Geometry", in_out="OUTPUT", socket_type="NodeSocketGeometry")
    gi = ng.nodes.new("NodeGroupInput")
    go = ng.nodes.new("NodeGroupOutput")
    dn = ng.nodes.new("GeometryNodeDeformCurvesOnSurface")
    ng.links.new(gi.outputs[0], dn.inputs[0])
    ng.links.new(dn.outputs[0], go.inputs[0])
    return ng


def make_hair_object(name, strands: List[np.ndarray], radii: List[np.ndarray], uvs: np.ndarray, body, col, mat):
    curves = bpy.data.hair_curves.new(name)
    sizes = [len(s) for s in strands]
    curves.add_curves(sizes)
    pos = np.concatenate(strands, 0)
    curves.position_data.foreach_set("vector", pos.ravel())
    rad = np.concatenate(radii, 0)
    ra = curves.attributes.get("radius") or curves.attributes.new("radius", "FLOAT", "POINT")
    ra.data.foreach_set("value", rad)
    uva = curves.attributes.get("surface_uv_coordinate") or curves.attributes.new("surface_uv_coordinate", "FLOAT2", "CURVE")
    uva.data.foreach_set("vector", uvs.ravel())
    curves.surface = body
    curves.surface_uv_map = body.data.uv_layers.active.name
    curves.materials.append(mat)
    o = bpy.data.objects.new(name, curves)
    col.objects.link(o)
    o.parent = body
    o.matrix_parent_inverse = body.matrix_world.inverted()
    mod = o.modifiers.new("Surface", "NODES")
    mod.node_group = deform_on_surface_group()
    return o


def grow_strands(roots, normals, dirs_fn, lengths, n_pts, bvh: BVHTree, rng, lift=0.6, stiff=0.55,
                 offset=0.0012, noise=0.25, clump=None, gravity_ramp=0.0):
    """Grow simple strands: start along the normal blended with the comb direction, bend toward the
    comb direction and gravity, kept outside the scalp. Returns list of (n_pts,3) arrays."""
    out = []
    g = np.array([0, 0, -1.0])
    for i in range(len(roots)):
        p = roots[i].copy()
        n = normals[i]
        comb = dirs_fn(p, n)
        jit = rng.normal(0, noise, 3)
        d = n * lift + comb * (1 - lift) + jit * 0.5
        d /= np.linalg.norm(d)
        L = lengths[i]
        step = L / (n_pts - 1)
        pts = [p.copy()]
        for k in range(1, n_pts):
            target = comb + g * (0.25 + gravity_ramp * k / n_pts) + jit * 0.6
            target /= np.linalg.norm(target)
            d = d * stiff + target * (1 - stiff)
            d /= np.linalg.norm(d)
            p = p + d * step
            hit = bvh.find_nearest(Vector(p))
            if hit[0] is not None:
                q, nn, _i, dist = hit
                q = np.array(q)
                nn = np.array(nn)
                h = (p - q) @ nn
                need = offset * (1 + 2.5 * k / n_pts)
                if h < need:
                    p = p + nn * (need - h)
            pts.append(p.copy())
        out.append(np.array(pts))
    return out


def strips_from_strands(name, strands, radii, normals):
    """Thin camera-agnostic ribbons (two verts per point) for brows and lashes, as a mesh."""
    verts, faces, owner = [], [], []
    for si, (pts, rad, n) in enumerate(zip(strands, radii, normals)):
        base = len(verts)
        m = len(pts)
        for k in range(m):
            t = pts[min(k + 1, m - 1)] - pts[max(k - 1, 0)]
            t = t / max(np.linalg.norm(t), 1e-9)
            side = np.cross(t, n)
            nn = np.linalg.norm(side)
            side = side / nn if nn > 1e-9 else np.array([1.0, 0, 0])
            verts.append(pts[k] + side * rad[k])
            verts.append(pts[k] - side * rad[k])
            owner += [si, si]
        for k in range(m - 1):
            a = base + 2 * k
            faces.append((a, a + 1, a + 3, a + 2))
    me = bpy.data.meshes.new(name)
    me.from_pydata([tuple(v) for v in verts], [], faces)
    return me, np.array(owner)


# ---------------------------------------------------------------------------------------------
# Materials
# ---------------------------------------------------------------------------------------------


class NB:
    def __init__(self, mat):
        mat.use_nodes = True
        self.nt = mat.node_tree
        self.nt.nodes.clear()
        self.out = self.nt.nodes.new("ShaderNodeOutputMaterial")

    def n(self, kind, **props):
        node = self.nt.nodes.new(kind)
        for k, v in props.items():
            if k.startswith("in_"):
                key = k[3:].replace("__", " ")
                node.inputs[key].default_value = v
            else:
                setattr(node, k, v)
        return node

    def link(self, a, b):
        self.nt.links.new(a, b)

    def attr(self, name, out="Fac"):
        a = self.n("ShaderNodeAttribute", attribute_name=name, attribute_type="GEOMETRY")
        return a.outputs[out]

    def math(self, op, a, b=None, clamp=False):
        m = self.n("ShaderNodeMath", operation=op, use_clamp=clamp)
        for i, v in enumerate((a, b)):
            if v is None:
                continue
            if isinstance(v, (int, float)):
                m.inputs[i].default_value = v
            else:
                self.link(v, m.inputs[i])
        return m.outputs[0]

    def mix(self, fac, a, b):
        m = self.n("ShaderNodeMix", data_type="RGBA", blend_type="MIX")
        if isinstance(fac, (int, float)):
            m.inputs["Factor"].default_value = fac
        else:
            self.link(fac, m.inputs["Factor"])
        for sock, v in ((m.inputs[6], a), (m.inputs[7], b)):
            if isinstance(v, (tuple, list)):
                sock.default_value = (*v[:3], 1.0)
            else:
                self.link(v, sock)
        return m.outputs[2]

    def maprange(self, x, a0, a1, b0=0.0, b1=1.0):
        m = self.n("ShaderNodeMapRange", clamp=True)
        self.link(x, m.inputs["Value"])
        m.inputs["From Min"].default_value = a0
        m.inputs["From Max"].default_value = a1
        m.inputs["To Min"].default_value = b0
        m.inputs["To Max"].default_value = b1
        return m.outputs[0]


def mat_skin(name, tone=(0.62, 0.43, 0.34), red=(0.62, 0.25, 0.22), pale=False, beard=0.0, scar=True,
             scalp_col=(0.05, 0.04, 0.035), scalp_amt=0.85, detail=1.0, mottle=0.30, red_amt=0.55,
             lip_col=(0.55, 0.27, 0.25), lip_amt=0.5, sss=0.75):
    """red_amt: how far the m_red mask (cheeks, nose, ears, lids, knuckles) goes toward `red`;
    lip_col/lip_amt: the lips' tint; sss: subsurface weight (the defaults are the original look)."""
    m = bpy.data.materials.new(name)
    nb = NB(m)
    bsdf = nb.n("ShaderNodeBsdfPrincipled")
    nb.link(bsdf.outputs[0], nb.out.inputs[0])
    pos = nb.attr("base_co", "Vector")
    # mottling at two scales
    n1 = nb.n("ShaderNodeTexNoise", in_Scale=60.0, in_Detail=4.0, in_Roughness=0.55)
    nb.link(pos, n1.inputs["Vector"])
    n2 = nb.n("ShaderNodeTexNoise", in_Scale=420.0, in_Detail=2.0)
    nb.link(pos, n2.inputs["Vector"])
    mott = nb.maprange(n1.outputs["Fac"], 0.35, 0.65, -1.0, 1.0)
    base = nb.mix(nb.maprange(nb.attr("m_red"), 0.0, 1.0, 0.0, red_amt), tone, red)
    # darker blotches / freckle noise
    dark = tuple(c * 0.78 for c in tone)
    base = nb.mix(nb.math("MULTIPLY", nb.math("ADD", mott, 1.0), mottle), base, dark)
    if beard > 0:
        bc = nb.maprange(nb.attr("m_beard"), 0.0, 1.0, 0.0, beard)
        base = nb.mix(bc, base, (0.085, 0.07, 0.068))
    scalp = nb.maprange(nb.attr("m_scalp"), 0.0, 1.0, 0.0, scalp_amt if not pale else 0.0)
    base = nb.mix(scalp, base, scalp_col)
    lips = nb.maprange(nb.attr("m_lips"), 0.0, 1.0, 0.0, lip_amt)
    base = nb.mix(lips, base, lip_col)
    if scar:
        sc = nb.attr("m_scar")
        base = nb.mix(nb.maprange(sc, 0.1, 0.8, 0.0, 0.75), base, (0.78, 0.55, 0.50))
    nb.link(base, bsdf.inputs["Base Color"])
    bsdf.inputs["Subsurface Weight"].default_value = sss
    bsdf.inputs["Subsurface Radius"].default_value = (1.0, 0.36, 0.18)
    bsdf.inputs["Subsurface Scale"].default_value = 0.0016
    try:
        bsdf.subsurface_method = "RANDOM_WALK_SKIN"
    except TypeError:
        bsdf.subsurface_method = "RANDOM_WALK"
    rough = nb.maprange(n2.outputs["Fac"], 0.3, 0.7, 0.46, 0.62)
    if scar:
        rough = nb.math("SUBTRACT", rough, nb.maprange(nb.attr("m_scar"), 0.2, 0.9, 0.0, 0.18))
    nb.link(rough, bsdf.inputs["Roughness"])
    bsdf.inputs["Specular IOR Level"].default_value = 0.36
    # pores + fine wrinkles
    vor = nb.n("ShaderNodeTexVoronoi", in_Scale=1800.0, feature="F1")
    nb.link(pos, vor.inputs["Vector"])
    pores = nb.maprange(vor.outputs["Distance"], 0.0, 0.5, 0.0, 1.0)
    h = nb.math("ADD", pores, nb.math("MULTIPLY", n2.outputs["Fac"], 0.6))
    if scar:
        h = nb.math("SUBTRACT", h, nb.math("MULTIPLY", nb.attr("m_scar"), 1.6))
    bump = nb.n("ShaderNodeBump", in_Strength=min(1.0, 0.35 * detail), in_Distance=0.0005)
    nb.link(h, bump.inputs["Height"])
    nb.link(bump.outputs[0], bsdf.inputs["Normal"])
    m.diffuse_color = (*tone, 1.0)
    return m


def mat_simple(name, color, rough=0.5, metal=0.0, sss=0.0, emission=None, coat=0.0, sheen=0.0, alpha=1.0):
    m = bpy.data.materials.new(name)
    nb = NB(m)
    b = nb.n("ShaderNodeBsdfPrincipled")
    nb.link(b.outputs[0], nb.out.inputs[0])
    b.inputs["Base Color"].default_value = (*color, 1)
    b.inputs["Roughness"].default_value = rough
    b.inputs["Metallic"].default_value = metal
    if sss:
        b.inputs["Subsurface Weight"].default_value = sss
        b.inputs["Subsurface Scale"].default_value = 0.003
    if emission:
        b.inputs["Emission Color"].default_value = (*emission[0], 1)
        b.inputs["Emission Strength"].default_value = emission[1]
    b.inputs["Coat Weight"].default_value = coat
    b.inputs["Sheen Weight"].default_value = sheen
    m.diffuse_color = (*color, 1)
    return m


def mat_suit(name, fabric=(0.018, 0.02, 0.026), armour=(0.03, 0.036, 0.046), accent=(0.05, 0.16, 0.42),
             armour_rough=0.3, metal=0.35, rib_scale=0.0, fabric_rough=0.72, seam_emit=None, sheen=0.08,
             edge_col=(0.12, 0.13, 0.15), spec=0.5):
    m = bpy.data.materials.new(name)
    nb = NB(m)
    fab = nb.n("ShaderNodeBsdfPrincipled")
    arm = nb.n("ShaderNodeBsdfPrincipled")
    pos = nb.attr("base_co", "Vector")
    # fabric: fine twill bump and a sheen
    wave = nb.n("ShaderNodeTexWave", wave_type="BANDS", in_Scale=260.0, in_Distortion=0.6)
    nb.link(pos, wave.inputs["Vector"])
    nz = nb.n("ShaderNodeTexNoise", in_Scale=90.0, in_Detail=6.0)
    nb.link(pos, nz.inputs["Vector"])
    fab.inputs["Base Color"].default_value = (*fabric, 1)
    nb.link(nb.maprange(nz.outputs["Fac"], 0.3, 0.7, fabric_rough - 0.08, fabric_rough + 0.06), fab.inputs["Roughness"])
    fab.inputs["Sheen Weight"].default_value = sheen
    fab.inputs["Sheen Roughness"].default_value = 0.5
    fab.inputs["Specular IOR Level"].default_value = spec
    fb = nb.n("ShaderNodeBump", in_Strength=0.25, in_Distance=0.0006)
    nb.link(wave.outputs["Fac"], fb.inputs["Height"])
    nb.link(fb.outputs[0], fab.inputs["Normal"])
    # armour: dark lacquered organic plates, edge wear, accent panels
    acc = nb.attr("m_accent")
    edge = nb.maprange(nb.attr("m_groove"), 0.2, 0.9, 0.0, 1.0)
    col = nb.mix(acc, armour, accent)
    col = nb.mix(nb.math("MULTIPLY", edge, 0.5), col, edge_col)
    nb.link(col, arm.inputs["Base Color"])
    arm.inputs["Metallic"].default_value = metal
    nb.link(nb.maprange(nz.outputs["Fac"], 0.3, 0.7, armour_rough - 0.08, armour_rough + 0.1), arm.inputs["Roughness"])
    arm.inputs["Coat Weight"].default_value = 0.6
    arm.inputs["Coat Roughness"].default_value = 0.12
    an = nb.n("ShaderNodeTexNoise", in_Scale=35.0, in_Detail=3.0)
    nb.link(pos, an.inputs["Vector"])
    ab = nb.n("ShaderNodeBump", in_Strength=0.12, in_Distance=0.002)
    nb.link(an.outputs["Fac"], ab.inputs["Height"])
    nb.link(ab.outputs[0], arm.inputs["Normal"])
    mix = nb.n("ShaderNodeMixShader")
    nb.link(nb.maprange(nb.attr("m_plate"), 0.4, 0.6), mix.inputs[0])
    nb.link(fab.outputs[0], mix.inputs[1])
    nb.link(arm.outputs[0], mix.inputs[2])
    out_sh = mix.outputs[0]
    if seam_emit:
        # thin glowing seams along the plate outlines
        em = nb.n("ShaderNodeEmission")
        em.inputs["Color"].default_value = (*seam_emit[0], 1)
        nb.link(nb.math("MULTIPLY", nb.maprange(nb.attr("m_groove"), 0.55, 0.95), seam_emit[1]), em.inputs["Strength"])
        add = nb.n("ShaderNodeAddShader")
        nb.link(out_sh, add.inputs[0])
        nb.link(em.outputs[0], add.inputs[1])
        out_sh = add.outputs[0]
    nb.link(out_sh, nb.out.inputs[0])
    m.diffuse_color = (*fabric, 1)
    return m


def mat_cloth(name, color=(0.80, 0.78, 0.74)):
    """Soft white cloth: sheen, slight translucency, a fine weave."""
    m = bpy.data.materials.new(name)
    nb = NB(m)
    b = nb.n("ShaderNodeBsdfPrincipled")
    nb.link(b.outputs[0], nb.out.inputs[0])
    b.inputs["Base Color"].default_value = (*color, 1)
    b.inputs["Roughness"].default_value = 0.75
    b.inputs["Sheen Weight"].default_value = 0.5
    b.inputs["Sheen Roughness"].default_value = 0.4
    b.inputs["Subsurface Weight"].default_value = 0.25
    b.inputs["Subsurface Scale"].default_value = 0.004
    tc = nb.n("ShaderNodeTexCoord")
    wave = nb.n("ShaderNodeTexWave", wave_type="BANDS", in_Scale=700.0, in_Distortion=0.3)
    nb.link(tc.outputs["Object"], wave.inputs["Vector"])
    bump = nb.n("ShaderNodeBump", in_Strength=0.12, in_Distance=0.0003)
    nb.link(wave.outputs["Fac"], bump.inputs["Height"])
    nb.link(bump.outputs[0], b.inputs["Normal"])
    m.diffuse_color = (*color, 1)
    return m


def mat_blindfold(name, eyes, size=(0.011, 0.0065), glow_default=0.6):
    """Soft dark woven cloth. Two violet eyes glow through the weave from behind: the glow is
    strongest in the gaps between threads, with a soft halo. `eyes` are the two eye centres in the
    blindfold objects' own coordinates (rest space). The Value node named "Glow" (0..1) is the
    control (set_eye_glow / set_blindfold)."""
    m = bpy.data.materials.new(name)
    nb = NB(m)
    b = nb.n("ShaderNodeBsdfPrincipled")
    b.inputs["Base Color"].default_value = (0.011, 0.010, 0.013, 1)
    b.inputs["Roughness"].default_value = 0.85
    b.inputs["Sheen Weight"].default_value = 0.2
    b.inputs["Sheen Roughness"].default_value = 0.45
    b.inputs["Sheen Tint"].default_value = (0.5, 0.48, 0.56, 1)
    b.inputs["Specular IOR Level"].default_value = 0.3
    # the weave, from the band's UVs (u around the head, v across): ~1 mm threads
    uv = nb.n("ShaderNodeUVMap")
    sep = nb.n("ShaderNodeSeparateXYZ")
    nb.link(uv.outputs[0], sep.inputs[0])
    su = nb.math("SINE", nb.math("MULTIPLY", sep.outputs["X"], 2 * math.pi * 520.0))
    sv = nb.math("SINE", nb.math("MULTIPLY", sep.outputs["Y"], 2 * math.pi * 44.0))
    gap = nb.math("SUBTRACT", 1.15, nb.math("ADD", nb.math("ABSOLUTE", su), nb.math("ABSOLUTE", sv)), clamp=True)
    thread = nb.math("MULTIPLY", su, sv)
    nz = nb.n("ShaderNodeTexNoise", in_Scale=240.0, in_Detail=3.0)
    tc = nb.n("ShaderNodeTexCoord")
    nb.link(tc.outputs["Object"], nz.inputs["Vector"])
    bump = nb.n("ShaderNodeBump", in_Strength=0.35, in_Distance=0.0004)
    nb.link(nb.math("ADD", nb.math("MULTIPLY", thread, 0.5), nb.math("MULTIPLY", nz.outputs["Fac"], 0.6)), bump.inputs["Height"])
    nb.link(bump.outputs[0], b.inputs["Normal"])
    # two eye glows from behind, in object space
    sepo = nb.n("ShaderNodeSeparateXYZ")
    nb.link(tc.outputs["Object"], sepo.inputs[0])
    spots, cores = [], []
    for e in eyes:
        dx = nb.math("DIVIDE", nb.math("SUBTRACT", sepo.outputs["X"], float(e[0])), size[0])
        dz = nb.math("DIVIDE", nb.math("SUBTRACT", sepo.outputs["Z"], float(e[2])), size[1])
        r2 = nb.math("ADD", nb.math("MULTIPLY", dx, dx), nb.math("MULTIPLY", dz, dz))
        front = nb.maprange(sepo.outputs["Y"], float(e[1]) + 0.03, float(e[1]) + 0.005)
        spots.append(nb.math("MULTIPLY", nb.math("EXPONENT", nb.math("MULTIPLY", r2, -1.0)), front))
        cores.append(nb.math("MULTIPLY", nb.math("EXPONENT", nb.math("MULTIPLY", r2, -5.0)), front))
    spot = nb.math("ADD", spots[0], spots[1])
    core = nb.math("ADD", cores[0], cores[1])
    glow = nb.n("ShaderNodeValue")
    glow.name = "Glow"
    glow.label = "Glow"
    glow.outputs[0].default_value = glow_default
    through = nb.math("ADD", 0.25, nb.math("MULTIPLY", gap, 1.4))
    strength = nb.math("ADD", nb.math("MULTIPLY", nb.math("MULTIPLY", spot, through), 9.0),
                       nb.math("MULTIPLY", nb.math("MULTIPLY", core, through), 14.0))
    strength = nb.math("ADD", strength, nb.math("MULTIPLY", nb.math("POWER", spot, 0.35), 0.5))
    strength = nb.math("MULTIPLY", strength, glow.outputs[0])
    em = nb.n("ShaderNodeEmission")
    nb.link(nb.mix(core, (0.50, 0.12, 1.0), (0.78, 0.55, 1.0)), em.inputs["Color"])
    nb.link(strength, em.inputs["Strength"])
    add = nb.n("ShaderNodeAddShader")
    nb.link(b.outputs[0], add.inputs[0])
    nb.link(em.outputs[0], add.inputs[1])
    nb.link(add.outputs[0], nb.out.inputs[0])
    m.diffuse_color = (0.03, 0.03, 0.035, 1)
    return m


def mat_eye(name, iris=(0.10, 0.14, 0.18), iris2=(0.25, 0.22, 0.16), sclera=(0.80, 0.76, 0.72), glow=None):
    m = bpy.data.materials.new(name)
    nb = NB(m)
    b = nb.n("ShaderNodeBsdfPrincipled")
    nb.link(b.outputs[0], nb.out.inputs[0])
    tc = nb.n("ShaderNodeTexCoord")
    sep = nb.n("ShaderNodeSeparateXYZ")
    nb.link(tc.outputs["Object"], sep.inputs[0])
    vl = nb.n("ShaderNodeVectorMath", operation="LENGTH")
    nb.link(tc.outputs["Object"], vl.inputs[0])
    # radial distance from the visual axis (object -Y) in the x/z plane, normalised by the radius
    rxz = nb.n("ShaderNodeVectorMath", operation="MULTIPLY")
    nb.link(tc.outputs["Object"], rxz.inputs[0])
    rxz.inputs[1].default_value = (1.0, 0.0, 1.0)
    rl = nb.n("ShaderNodeVectorMath", operation="LENGTH")
    nb.link(rxz.outputs[0], rl.inputs[0])
    front = nb.math("LESS_THAN", sep.outputs["Y"], 0.0)
    r = nb.math("DIVIDE", rl.outputs["Value"], vl.outputs["Value"])  # sin(angle)
    iris_m = nb.math("MULTIPLY", nb.maprange(r, 0.50, 0.47), front)
    pupil_m = nb.math("MULTIPLY", nb.maprange(r, 0.20, 0.17), front)
    limbal = nb.math("MULTIPLY", nb.maprange(r, 0.40, 0.49), iris_m)
    # radial iris fibres
    grad = nb.n("ShaderNodeTexGradient", gradient_type="RADIAL")
    mp = nb.n("ShaderNodeMapping")
    nb.link(tc.outputs["Object"], mp.inputs[0])
    mp.inputs["Rotation"].default_value = (math.pi / 2, 0, 0)
    nb.link(mp.outputs[0], grad.inputs[0])
    fib = nb.n("ShaderNodeTexNoise", in_Scale=6.0, in_Detail=8.0)
    comb = nb.n("ShaderNodeCombineXYZ")
    nb.link(nb.math("MULTIPLY", grad.outputs["Fac"], 60.0), comb.inputs[0])
    nb.link(nb.math("MULTIPLY", r, 8.0), comb.inputs[1])
    nb.link(comb.outputs[0], fib.inputs["Vector"])
    ic = nb.mix(nb.maprange(fib.outputs["Fac"], 0.35, 0.75), iris, iris2)
    ic = nb.mix(nb.maprange(r, 0.30, 0.20), ic, tuple(c * 1.6 for c in iris2))
    ic = nb.mix(limbal, ic, (0.02, 0.02, 0.025))
    # sclera with faint veins toward the corners
    vein = nb.n("ShaderNodeTexNoise", in_Scale=2500.0, in_Detail=6.0, in_Distortion=1.2)
    nb.link(tc.outputs["Object"], vein.inputs["Vector"])
    sc = nb.mix(nb.math("MULTIPLY", nb.maprange(vein.outputs["Fac"], 0.55, 0.7), nb.maprange(r, 0.6, 0.95, 0.0, 0.5)),
                sclera, (0.62, 0.30, 0.28))
    col = nb.mix(iris_m, sc, ic)
    col = nb.mix(pupil_m, col, (0.005, 0.005, 0.006))
    nb.link(col, b.inputs["Base Color"])
    b.inputs["Roughness"].default_value = 0.35
    b.inputs["Subsurface Weight"].default_value = 0.25
    b.inputs["Subsurface Scale"].default_value = 0.002
    if glow is not None:
        # the iris burns violet with the same "Glow" control as the blindfold
        gv = nb.n("ShaderNodeValue")
        gv.name = "Glow"
        gv.label = "Glow"
        gv.outputs[0].default_value = glow[1]
        b.inputs["Emission Color"].default_value = (*glow[0], 1)
        ring = nb.math("SUBTRACT", iris_m, nb.math("MULTIPLY", pupil_m, 0.7))
        nb.link(nb.math("MULTIPLY", nb.math("MULTIPLY", ring, gv.outputs[0]), 4.0), b.inputs["Emission Strength"])
    m.diffuse_color = (*sclera, 1)
    return m


def mat_cornea(name):
    m = bpy.data.materials.new(name)
    nb = NB(m)
    b = nb.n("ShaderNodeBsdfPrincipled")
    nb.link(b.outputs[0], nb.out.inputs[0])
    b.inputs["Base Color"].default_value = (1, 1, 1, 1)
    b.inputs["Transmission Weight"].default_value = 1.0
    b.inputs["Roughness"].default_value = 0.0
    b.inputs["IOR"].default_value = 1.376
    try:
        m.surface_render_method = "BLENDED"
        m.use_transparency_overlap = False
    except AttributeError:
        pass
    m.use_screen_refraction = True if hasattr(m, "use_screen_refraction") else False
    m.diffuse_color = (1, 1, 1, 0.1)
    return m


def mat_hair(name, melanin=0.92, redness=0.18, rough=0.36, color=(0.018, 0.013, 0.010), random_color=0.1):
    """Two outputs: Cycles gets physically based melanin hair; EEVEE gets direct colouring
    (EEVEE renders melanin as orange)."""
    m = bpy.data.materials.new(name)
    nb = NB(m)
    nb.out.target = "CYCLES"
    h = nb.n("ShaderNodeBsdfHairPrincipled")
    try:
        h.model = "CHIANG"
    except Exception:
        pass
    h.parametrization = "MELANIN"
    h.inputs["Melanin"].default_value = melanin
    h.inputs["Melanin Redness"].default_value = redness
    h.inputs["Roughness"].default_value = rough
    h.inputs["Radial Roughness"].default_value = 0.4
    if "Coat" in h.inputs:
        h.inputs["Coat"].default_value = 0.0
    if "Random Roughness" in h.inputs:
        h.inputs["Random Roughness"].default_value = 0.25
    if "Random Color" in h.inputs:      # varies melanin per strand; at melanin ~1 even 0.1 turns some
        h.inputs["Random Color"].default_value = random_color   # strands auburn (0 keeps black hair black)
    nb.link(h.outputs[0], nb.out.inputs[0])
    out2 = nb.n("ShaderNodeOutputMaterial", target="EEVEE")
    h2 = nb.n("ShaderNodeBsdfHairPrincipled")
    try:
        h2.parametrization = "COLOR"
    except Exception:
        pass
    h2.inputs["Color"].default_value = (*color, 1)
    h2.inputs["Roughness"].default_value = rough
    nb.link(h2.outputs[0], out2.inputs[0])
    m.diffuse_color = (*color, 1)
    return m


# ---------------------------------------------------------------------------------------------
# Face shape keys (expr_*)
# ---------------------------------------------------------------------------------------------


def rot_about_x(q, ang):
    c, s = np.cos(ang), np.sin(ang)
    y = q[:, 1] * c - q[:, 2] * s
    z = q[:, 1] * s + q[:, 2] * c
    return np.stack([q[:, 0], y, z], 1)


def lid_rotation(cb, labels, eye_c, eye_r, ang_up_deg, ang_low_deg, side_sign):
    """Rotate upper/lower lid tissue around the eye centre (base units). Returns displacement."""
    q = cb - eye_c
    dist = np.linalg.norm(q, axis=1)
    x_ok = smooth01((0.021 - np.abs(q[:, 0])) / 0.006)
    front = smooth01((-q[:, 1] + 0.003) / 0.006)
    elev = np.degrees(np.arctan2(q[:, 2], -q[:, 1]))
    near = smooth01((0.0215 - dist) / 0.008)
    upper = smooth01((elev - 2.0) / 8.0) * near * x_ok * front
    lower = smooth01((-elev - 4.0) / 8.0) * near * x_ok * front
    # the falloff toward the brow/cheek
    upper *= smooth01((0.024 - dist) / 0.010)
    lower *= smooth01((0.020 - dist) / 0.007)
    head = np.isin(labels, HEAD_SETS)
    upper *= head
    lower *= head
    disp = np.zeros_like(cb)
    if ang_up_deg:
        qr = rot_about_x(q, np.radians(ang_up_deg) * upper)
        disp += qr - q
    if ang_low_deg:
        qr = rot_about_x(q, -np.radians(ang_low_deg) * lower)
        disp += qr - q
    # keep the lids outside the eyeball/cornea
    qn = q + disp
    dn = np.linalg.norm(qn, axis=1)
    cosf = -qn[:, 1] / np.maximum(dn, 1e-9)
    bulge = np.where(cosf > 0.8, 0.17 * np.sin(np.clip((cosf - 0.8) / 0.2, 0, 1) * np.pi / 2) ** 1.2, 0.0)
    rmin = eye_r * (1.02 + bulge) + 0.0004
    moving = (upper + lower) > 0.05
    push = np.where(moving & (dn < rmin), rmin / np.maximum(dn, 1e-9), 1.0)
    qn = qn * push[:, None]
    return qn - q


def build_face_keys(body, cb, labels, L, s, jaw_mask, warp_fn=None, extra: Optional[dict] = None, extras=(),
                    bake: Optional[dict] = None, key_gain: Optional[dict] = None):
    """Create expr_* shape keys on the body mesh. cb: base coords of each vertex. Displacements are
    computed in base units and scaled by s. warp_fn maps base landmarks into the character's face."""
    me = body.data
    basis = get_co(me)
    head = np.isin(labels, HEAD_SETS).astype(float)
    pending = []

    W = (lambda p: np.asarray(p, float)) if warp_fn is None else warp_fn
    eyes = {sd: W(np.array(L[f"eye.{sd}"])) for sd in ("L", "R")}
    eye_r = 0.0105
    tmj = W(np.array(L["tmj"]))

    def add_key(name, disp):
        pending.append((name, disp * (key_gain or {}).get(name, 1.0)))

    def lids(up, low):
        d = np.zeros_like(cb)
        for sd in ("L", "R"):
            d += lid_rotation(cb, labels, eyes[sd], eye_r, up, low, 1 if sd == "L" else -1)
        return d

    def field(blobs):
        return blob_field(cb, blobs) * head[:, None]

    # blink: upper lids close over the cornea, lower lids rise a little
    add_key("blink", lids(40.0, 8.0) + field(mirror([((0.034, -0.124, 1.590), (0.02, 0.012, 0.008), (0, -0.2, -1), 0.0015)])))
    # brow down: brows drop and knit, glabella bunches, lids compress
    bd = mirror([
        ((0.030, -0.126, 1.600), (0.026, 0.02, 0.012), (-0.35, -0.2, -1), 0.0042),
        ((0.012, -0.130, 1.596), (0.010, 0.014, 0.010), (-0.8, -0.3, -0.5), 0.0028),
        ((0.034, -0.124, 1.586), (0.016, 0.012, 0.006), (0, -0.2, -1), 0.0020),
        ((0.006, -0.133, 1.594), (0.003, 0.01, 0.010), (0, 1, 0), 0.0008),
    ])
    add_key("brow_down", field(bd) + lids(6.0, 4.0))
    bu = mirror([
        ((0.032, -0.126, 1.604), (0.030, 0.024, 0.016), (0, -0.1, 1), 0.0050),
        ((0.032, -0.120, 1.625), (0.040, 0.03, 0.03), (0, 0, 1), 0.0020),
    ])
    d = field(bu)
    # forehead wrinkles
    fz = cb[:, 2]
    fore = head * smooth01((fz - 1.605) / 0.01) * smooth01((1.655 - fz) / 0.012) * smooth01((-cb[:, 1] - 0.09) / 0.02)
    d[:, 1] += 0.0006 * np.sin(2 * np.pi * (fz - 1.6) / 0.011) * fore
    add_key("brow_up", d + lids(-5.0, 0.0))
    # jaw open: rotate the jaw region around the TMJ; lips part (upper lip lifts a touch)
    q = cb - tmj
    ang = np.radians(16.0) * jaw_mask
    d = (rot_about_x(q, ang) - q)
    d += field(mirror([((0.0, -0.152, 1.520), (0.02, 0.01, 0.006), (0, 0.1, 1), 0.0012)]))
    add_key("jaw_open", d)
    # cruel smile on the character's LEFT corner (+x): pulled up/back/out, cheek bunching, squint
    sm = [
        ((0.028, -0.128, 1.512), (0.010, 0.012, 0.009), (0.5, 0.5, 0.8), 0.0050),
        ((0.040, -0.115, 1.535), (0.016, 0.016, 0.014), (0.2, -0.4, 1), 0.0022),
        ((0.020, -0.140, 1.519), (0.008, 0.01, 0.006), (0.3, 0.2, 1), 0.0016),
        ((-0.024, -0.130, 1.512), (0.008, 0.012, 0.008), (0.2, 0.2, 0.1), 0.0008),
    ]
    d = field(sm) + lid_rotation(cb, labels, eyes["L"], eye_r, 4.0, 10.0, 1)
    add_key("smile_cruel", d)
    # contempt: the RIGHT corner (-x) tightens up and back, upper lip and nostril raise that side,
    # lids lower a touch, chin lifts slightly
    ct = [
        ((-0.027, -0.128, 1.512), (0.009, 0.012, 0.008), (-0.4, 0.7, 0.5), 0.0035),
        ((-0.012, -0.150, 1.522), (0.010, 0.008, 0.006), (0, 0.0, 1), 0.0018),
        ((-0.016, -0.150, 1.540), (0.007, 0.008, 0.007), (-0.4, 0, 1), 0.0014),
        ((0.0, -0.140, 1.478), (0.020, 0.012, 0.012), (0, -0.3, 1), 0.0016),
    ]
    add_key("contempt", field(ct) + lids(4.0, 2.0))
    # contemplative: heavy lowered lids, a slight lift of the inner brows
    cp = mirror([((0.014, -0.130, 1.600), (0.012, 0.014, 0.010), (0, -0.1, 1), 0.0016)])
    add_key("contemplative", field(cp) + lids(22.0, 2.0))
    if "eyes_closed" in extras:
        # relaxed full closure (no squeeze): animate 1 -> 0 for the eyes opening
        add_key("eyes_closed", lids(41.0, 7.0))
    if "calm" in extras:
        cm_ = mirror([((0.014, -0.130, 1.600), (0.012, 0.014, 0.010), (0, -0.1, 1), 0.0008),
                      ((0.027, -0.129, 1.511), (0.008, 0.010, 0.008), (0.2, 0.3, 0.4), 0.0006)])
        add_key("calm", field(cm_) + lids(10.0, 2.0))
    if "focus" in extras:
        fc_ = mirror([((0.020, -0.128, 1.599), (0.016, 0.016, 0.010), (-0.5, -0.2, -1), 0.0028),
                      ((0.036, -0.122, 1.563), (0.014, 0.010, 0.007), (0, -0.4, 1), 0.0014),
                      ((0.026, -0.130, 1.511), (0.008, 0.010, 0.008), (-0.3, 0.6, 0), 0.0010)])
        add_key("focus", field(fc_) + lids(5.0, 8.0))
    if "flinch" in extras:
        fl_ = mirror([((0.018, -0.130, 1.598), (0.016, 0.016, 0.012), (-0.6, -0.2, -1), 0.0045),
                      ((0.036, -0.120, 1.560), (0.018, 0.014, 0.010), (0, -0.3, 1), 0.0030),
                      ((0.012, -0.152, 1.540), (0.008, 0.008, 0.008), (0, -0.2, 1), 0.0016),
                      ((0.027, -0.129, 1.511), (0.009, 0.010, 0.008), (0.6, 0.8, 0.2), 0.0030)])
        add_key("flinch", field(fl_) + lids(44.0, 12.0))
    if "serene" in extras:
        sr = mirror([
            ((0.014, -0.130, 1.600), (0.012, 0.014, 0.010), (0, -0.1, 1), 0.0010),
            ((0.036, -0.125, 1.603), (0.024, 0.02, 0.012), (0, 0, 1), 0.0006),
            ((0.028, -0.128, 1.512), (0.008, 0.010, 0.008), (0.3, 0.4, 0.7), 0.0012),
        ])
        add_key("serene", field(sr) + lids(13.0, 2.0))
    if extra:
        for k, v in extra.items():
            add_key(k, v)
    # bake part of the character's signature expression into the neutral, then write the keys
    neutral = basis.copy()
    for name, disp in pending:
        neutral += disp * s * (bake or {}).get(name, 0.0)
    set_co(me, neutral)
    if me.shape_keys is None:
        body.shape_key_add(name="Basis", from_mix=False)
    for name, disp in pending:
        k = body.shape_key_add(name=f"expr_{name}", from_mix=False)
        k.data.foreach_set("co", (neutral + disp * s).ravel())
        k.slider_min = -1.0 if name in (bake or {}) else 0.0
        k.slider_max = 1.5
        k.value = 0.0   # Blender 5 creates new keys at 1.0
