"""Small position-based simulators for the pilots' hair and cloth (numpy + BVH collisions).

Used at build time only; the results are baked into the .blend as static curves / shape keys:
  - sim_strands():  follow-the-leader inextensible strands (hair guides) with gravity or water,
                    root anchoring, smoothing, collisions against body/garment surfaces.
  - flow_strands(): grow strands along a 2D curl-noise water current on a surface layer
                    (the starting shape of hair fanned through water, relaxed by sim_strands).
  - children():     interpolate render strands from simulated guides, with clumping.
  - sim_cloth():    Jacobi PBD cloth (stretch/shear/bend) with pins, gravity, buoyancy, collisions.
  - lbs_matrices() / inverse_lbs(): bake a posed (simulated) result back into rest-space shape keys.
"""

from __future__ import annotations

import math
from typing import Callable, List, Optional, Sequence

import numpy as np
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree


def smooth01(x):
    x = np.clip(x, 0.0, 1.0)
    return x * x * (3 - 2 * x)


def bvh_from_meshes(parts: Sequence[tuple]) -> BVHTree:
    """parts: (co (n,3) world, polys list of index tuples). Normals must face outward."""
    allv, allf, off = [], [], 0
    for co, polys in parts:
        allv.append(np.asarray(co))
        allf += [tuple(i + off for i in p) for p in polys]
        off += len(co)
    v = np.concatenate(allv, 0)
    return BVHTree.FromPolygons([tuple(p) for p in v], allf)


def collide(P: np.ndarray, bvh: BVHTree, offset, maxd: float = 0.06, active: Optional[np.ndarray] = None) -> np.ndarray:
    """Push points to at least `offset` (scalar or per-point) outside the surface. In place on a
    flat view; returns the push magnitude per point."""
    flat = P.reshape(-1, 3)
    off = np.broadcast_to(np.asarray(offset, float).reshape(-1) if np.ndim(offset) else np.full(len(flat), float(offset)),
                          (len(flat),))
    push = np.zeros(len(flat))
    idx = range(len(flat)) if active is None else np.nonzero(active.reshape(-1))[0]
    for i in idx:
        q, n, _f, _d = bvh.find_nearest(Vector(flat[i]), maxd)
        if q is None:
            continue
        h = (flat[i, 0] - q[0]) * n[0] + (flat[i, 1] - q[1]) * n[1] + (flat[i, 2] - q[2]) * n[2]
        if h < off[i]:
            dd = off[i] - h
            flat[i, 0] += n[0] * dd
            flat[i, 1] += n[1] * dd
            flat[i, 2] += n[2] * dd
            push[i] = dd
    return push


def _ftl(P: np.ndarray, seg: np.ndarray, pin: int) -> np.ndarray:
    """Follow-the-leader: restore segment lengths from the root outward. Returns the per-point
    correction (for the velocity fix)."""
    corr = np.zeros_like(P)
    for k in range(pin, P.shape[1]):
        d = P[:, k] - P[:, k - 1]
        L = np.linalg.norm(d, axis=1, keepdims=True)
        newp = P[:, k - 1] + d / np.maximum(L, 1e-9) * seg[:, k - 1:k]
        corr[:, k] = newp - P[:, k]
        P[:, k] = newp
    return corr


def sim_strands(P0: np.ndarray, steps: int, accel_fn: Callable, bvh: Optional[BVHTree] = None, offset=0.0015,
                dt: float = 1 / 60, damping: float = 0.92, pin: int = 2, anchor: Optional[np.ndarray] = None,
                smooth: float = 0.08, post_fn: Optional[Callable] = None, collide_every: int = 1,
                collide_from: int = 0) -> np.ndarray:
    """P0: (S, N, 3) strands (root first). accel_fn(P, V) -> (S, N, 3). anchor: (N,) 0..1 shape
    memory toward P0 (root stiffness). offset: scalar or (S, N). Returns the settled strands."""
    P = P0.copy()
    V = np.zeros_like(P)
    seg = np.linalg.norm(P0[:, 1:] - P0[:, :-1], axis=2)
    S, N, _ = P.shape
    off = np.broadcast_to(np.asarray(offset, float), (S, N)) if np.ndim(offset) else np.full((S, N), float(offset))
    act = np.zeros((S, N), dtype=bool)
    act[:, max(pin, collide_from):] = True
    for step in range(steps):
        A = accel_fn(P, V)
        Pn = P + V * dt + A * dt * dt
        Pn[:, :pin] = P0[:, :pin]
        if anchor is not None:
            Pn += anchor[None, :, None] * (P0 - Pn)
        if smooth > 0:
            mid = 0.5 * (Pn[:, :-2] + Pn[:, 2:])
            Pn[:, 1:-1] += smooth * (mid - Pn[:, 1:-1]) * (np.arange(1, N - 1) >= pin)[None, :, None]
        if post_fn is not None:
            post_fn(Pn)
        corr = _ftl(Pn, seg, pin)
        if bvh is not None and (step % collide_every == 0 or step == steps - 1):
            collide(Pn, bvh, off, active=act)
            if post_fn is not None:
                post_fn(Pn)
            corr += _ftl(Pn, seg, pin)
        Vn = (Pn - P) / dt
        # FTL velocity correction (Mueller et al. 2012): damps the length-fix jitter
        Vn[:, :-1] -= 0.9 * corr[:, 1:] / dt
        V = Vn * damping
        P = Pn
    return P


def curl2d(x: np.ndarray, y: np.ndarray, seed: int = 3, scale: float = 0.16, octaves: int = 3):
    """Divergence-free 2D flow from a sum-of-sines stream function. Returns (vx, vy)."""
    rng = np.random.default_rng(seed)
    vx = np.zeros_like(x)
    vy = np.zeros_like(y)
    for o in range(octaves):
        for _ in range(3):
            k = (2 * math.pi / scale) * (1.9 ** o) * (0.7 + 0.6 * rng.random())
            th = rng.random() * math.pi
            kx, ky = k * math.cos(th), k * math.sin(th)
            ph = rng.random() * 6.28
            amp = 1.0 / (1.9 ** o) / k
            # psi = amp sin(kx x + ky y + ph); v = (dpsi/dy, -dpsi/dx)
            c = np.cos(kx * x + ky * y + ph) * amp
            vx += c * ky
            vy -= c * kx
    return vx, vy


def flow_strands(roots: np.ndarray, lengths: np.ndarray, n_pts: int, start_dir: np.ndarray, layer_z: np.ndarray,
                 centre: np.ndarray, away: np.ndarray, curl_amp: float = 0.9, seed: int = 3, scale: float = 0.16,
                 settle: float = 0.25) -> np.ndarray:
    """Grow strands from roots (world, water plane z = layer) along a water current: radial from
    `centre` (in xy), biased by `away` (xy unit vector, e.g. away from the body), plus curl noise.
    The first `settle` fraction blends from the root/start direction down onto the layer."""
    S = len(roots)
    P = np.zeros((S, n_pts, 3))
    P[:, 0] = roots
    step = lengths / (n_pts - 1)
    d = start_dir / np.linalg.norm(start_dir, axis=1, keepdims=True)
    for k in range(1, n_pts):
        p = P[:, k - 1]
        rel = p[:, :2] - centre[None, :2]
        rad = rel / np.maximum(np.linalg.norm(rel, axis=1, keepdims=True), 1e-6)
        fx, fy = curl2d(p[:, 0], p[:, 1], seed=seed, scale=scale)
        fl = np.stack([fx, fy], 1)
        fl /= max(np.abs(fl).max(), 1e-9)
        tgt2 = rad + 0.55 * away[None, :] + curl_amp * fl
        tgt = np.c_[tgt2, np.zeros(S)]
        tgt /= np.maximum(np.linalg.norm(tgt, axis=1, keepdims=True), 1e-9)
        t = k / (n_pts - 1)
        w = float(smooth01(np.array(t / settle)))
        nd = d * (1 - w) * 0.6 + tgt * (0.4 + 0.6 * w)
        nd /= np.linalg.norm(nd, axis=1, keepdims=True)
        d = nd
        q = p + d * step[:, None]
        # sink/rise onto the layer as the strand leaves the head
        q[:, 2] = q[:, 2] * (1 - w) + layer_z * w if np.ndim(layer_z) == 0 else q[:, 2] * (1 - w) + layer_z * w
        P[:, k] = q
    return P


def children(guides: np.ndarray, groots: np.ndarray, roots: np.ndarray, rng, clump_root: float, clump_tip: float,
             k_near: int = 3, frizz: float = 0.0, length_var: float = 0.1, clump_pow: float = 0.7,
             gside: Optional[np.ndarray] = None, cside: Optional[np.ndarray] = None) -> np.ndarray:
    """Render strands: each child takes the inverse-distance blend of its k nearest guides' shapes
    from its own root, then clumps toward its nearest guide by clump(t). gside/cside (ints) keep
    children with guides of the same group (e.g. the side of a parting)."""
    from mathutils.kdtree import KDTree
    S, N, _ = guides.shape
    if gside is None:
        gside = np.zeros(S, dtype=int)
        cside = np.zeros(len(roots), dtype=int)
    trees = {}
    for gv in np.unique(gside):
        ids = np.nonzero(gside == gv)[0]
        kd = KDTree(len(ids))
        for j in ids:
            kd.insert(groots[j], int(j))
        kd.balance()
        trees[gv] = kd
    u = np.linspace(0, 1, N)
    shapes = guides - guides[:, :1]
    out = np.zeros((len(roots), N, 3))
    for i, r in enumerate(roots):
        kd = trees.get(cside[i], next(iter(trees.values())))
        nb = kd.find_n(r, k_near)
        ws = np.array([1.0 / (d + 1e-4) for (_c, _j, d) in nb])
        js = [j for (_c, j, _d) in nb]
        ws /= ws.sum()
        sh = (shapes[js] * ws[:, None, None]).sum(0)
        sc = 1.0 + length_var * (rng.random() - 0.5) * 2
        own = r + sh * sc
        g = guides[js[0]]
        c = clump_root + (clump_tip - clump_root) * u ** clump_pow
        out[i] = own * (1 - c[:, None]) + (g + (r - g[0]) * 0.15) * c[:, None]
        if frizz > 0:
            out[i] += rng.normal(0, frizz, (N, 3)) * u[:, None] ** 1.5
        out[i, 0] = r
    return out


def edges_grid(nr: int, na: int, closed: bool = True):
    """Structural / shear / bend constraint pairs for a ring grid (rows of na verts, nr rows)."""
    idx = np.arange(nr * na).reshape(nr, na)
    nxt = np.roll(idx, -1, axis=1) if closed else idx[:, 1:]
    cur = idx if closed else idx[:, :-1]
    st = [np.c_[cur.ravel(), nxt.ravel()], np.c_[idx[:-1].ravel(), idx[1:].ravel()]]
    sh = [np.c_[cur[:-1].ravel(), nxt[1:].ravel()], np.c_[nxt[:-1].ravel(), cur[1:].ravel()]]
    n2 = np.roll(idx, -2, axis=1) if closed else idx[:, 2:]
    c2 = idx if closed else idx[:, :-2]
    bd = [np.c_[c2.ravel(), n2.ravel()], np.c_[idx[:-2].ravel(), idx[2:].ravel()]]
    return np.concatenate(st), np.concatenate(sh), np.concatenate(bd)


def sim_cloth(X0: np.ndarray, cons: Sequence[tuple], steps: int, accel_fn: Callable, pin_w: np.ndarray,
              bvh: Optional[BVHTree] = None, offset: float = 0.004, dt: float = 1 / 60, iters: int = 6,
              damping_fn: Optional[Callable] = None, post_fn: Optional[Callable] = None, collide_every: int = 2) -> np.ndarray:
    """Jacobi PBD. cons: (pairs (m,2), stretch_k, compress_k). pin_w: 0..1 per vertex (1 = follows
    X0 exactly). accel_fn(X, V) -> (n,3). damping_fn(X) -> per-vertex velocity factor."""
    X = X0.copy()
    V = np.zeros_like(X)
    n = len(X)
    rests = [np.linalg.norm(X0[p[:, 1]] - X0[p[:, 0]], axis=1) for p, _a, _b in cons]
    free = 1.0 - np.clip(pin_w, 0, 1)
    for step in range(steps):
        A = accel_fn(X, V)
        Xn = X + V * dt + A * dt * dt
        for _ in range(iters):
            dx = np.zeros_like(Xn)
            cnt = np.zeros(n)
            for (pairs, ks, kc), rest in zip(cons, rests):
                a, b = pairs[:, 0], pairs[:, 1]
                d = Xn[b] - Xn[a]
                L = np.linalg.norm(d, axis=1)
                C = L - rest
                k = np.where(C > 0, ks, kc)
                wa, wb = free[a], free[b]
                ws = wa + wb
                ok = ws > 1e-6
                g = np.where(ok, k * C / np.maximum(L, 1e-9) / np.maximum(ws, 1e-9), 0.0)[:, None] * d
                np.add.at(dx, a, g * wa[:, None])
                np.add.at(dx, b, -g * wb[:, None])
                np.add.at(cnt, a, ok * 1.0)
                np.add.at(cnt, b, ok * 1.0)
            Xn += 1.5 * dx / np.maximum(cnt, 1)[:, None]
            Xn = Xn * free[:, None] + X0 * (1 - free[:, None])
        if post_fn is not None:
            post_fn(Xn)
        if bvh is not None and (step % collide_every == 0 or step == steps - 1):
            collide(Xn, bvh, offset * free + 1e-9, active=free > 0.02)
        Vn = (Xn - X) / dt
        V = Vn * (damping_fn(Xn)[:, None] if damping_fn is not None else 0.98)
        X = Xn
    return X


def lbs_matrices(obj, rig):
    """Per-vertex linear-blend skinning matrices (armature space) for obj's vertex groups at the
    rig's current pose. Returns (B (n,4,4), has_weight (n,))."""
    names = [vg.name for vg in obj.vertex_groups]
    nv = len(obj.data.vertices)
    W = np.zeros((nv, len(names)))
    for v in obj.data.vertices:
        for g in v.groups:
            if names[g.group] in rig.pose.bones:
                W[v.index, g.group] = g.weight
    tot = W.sum(1)
    Ms = []
    for nm in names:
        pb = rig.pose.bones.get(nm)
        Ms.append(np.array(pb.matrix @ pb.bone.matrix_local.inverted()) if pb is not None else np.eye(4))
    Ms = np.array(Ms) if Ms else np.zeros((0, 4, 4))
    Wn = W / np.maximum(tot, 1e-9)[:, None]
    B = np.einsum("vj,jab->vab", Wn, Ms) if len(names) else np.zeros((nv, 4, 4))
    B[tot <= 1e-9] = np.eye(4)
    return B, tot > 1e-9


def apply_lbs(B: np.ndarray, rest: np.ndarray) -> np.ndarray:
    return np.einsum("vab,vb->va", B[:, :3, :3], rest) + B[:, :3, 3]


def inverse_lbs(B: np.ndarray, posed: np.ndarray) -> np.ndarray:
    return np.linalg.solve(B[:, :3, :3], (posed - B[:, :3, 3])[:, :, None])[:, :, 0]


def bone_tail_matrix(rig, bone: str) -> Matrix:
    pb = rig.pose.bones[bone]
    return rig.matrix_world @ pb.matrix @ Matrix.Translation((0, pb.bone.length, 0))


def bone_rest_tail_matrix(rig, bone: str) -> Matrix:
    b = rig.data.bones[bone]
    return rig.matrix_world @ b.matrix_local @ Matrix.Translation((0, b.length, 0))
