"""The drop on the drip tip, in 3D: the shape surface tension and gravity give it.

A drop at a leaf's drip tip does not hang from a ring. The tip is a slanted
blade; the water sheathes its last few millimetres, and its contact line is the
loop where the blade enters the water: a thin slit (the blade's width by its
thickness), tilted with the tip. The drop's free surface spans from that loop,
and its shape is the one of least energy

    E = gamma * Area + rho * g * integral(height dV)      at fixed volume V

(Young-Laplace in 3D). It is found here by relaxing a mesh: the surface is
star-shaped about a point inside the drop, each vertex a radius along a fixed
direction, the loop's vertices pinned, and the energy minimised (L-BFGS on an
augmented Lagrangian for the volume). The result clings to the blade, leans
along it, and hangs as a pear below.

Units in here are millimetres (energies in gamma * mm^2); the build frame is y up.
"""

from __future__ import annotations

import math

import numpy as np
from scipy.interpolate import griddata
from scipy.optimize import minimize

from . import drops as W
from . import scene as S

BOND = W.RHO * W.G / W.GAMMA * 1e-6  # rho g / gamma in 1/mm^2
BLADE_HALF = S.BLADE_HALF * 1e3  # mm


def ring(u_c=None, n=64):
    """The contact loop at u_c (world, mm, rest pose): the blade's cross-section. Returns
    (points, centre, a_dir down the tip, e_w across it, e_n its normal)."""
    u_c = S.TIP_U if u_c is None else u_c
    P0 = S.world(np.array(u_c), np.array(0.0)) * 1e3
    e = 1e-4
    a_dir = (S.world(np.array(u_c + e), np.array(0.0)) - S.world(np.array(u_c - e), np.array(0.0)))
    a_dir /= np.linalg.norm(a_dir)
    m1 = S.world(np.array(u_c), np.array(1.0)) * 1e3
    m2 = S.world(np.array(u_c), np.array(-1.0)) * 1e3
    e_w = (m1 - m2) / np.linalg.norm(m1 - m2)
    e_w -= (e_w @ a_dir) * a_dir
    e_w /= np.linalg.norm(e_w)
    e_n = np.cross(a_dir, e_w)
    half_w = np.linalg.norm(m1 - m2) / 2
    ph = np.linspace(0, 2 * math.pi, n, endpoint=False)
    pts = P0 + half_w * np.cos(ph)[:, None] * e_w + BLADE_HALF * np.sin(ph)[:, None] * e_n
    return pts, P0, a_dir, e_w, e_n


def perimeter():
    pts, *_ = ring(n=400)
    return float(np.sum(np.linalg.norm(np.roll(pts, -1, 0) - pts, axis=1))) * 1e-3  # m


def _slerp(a, b, s):
    a = a / np.linalg.norm(a, axis=-1, keepdims=True)
    b = b / np.linalg.norm(b)
    om = np.arccos(np.clip(np.sum(a * b, -1), -1, 1))[..., None]
    so = np.sin(om)
    return np.where(so > 1e-6, (np.sin((1 - s) * om) * a + np.sin(s * om) * b) / np.maximum(so, 1e-9), a)


class Mesh:
    """A star-shaped surface about c spanning the contact loop: rows from the loop (s=0) to a pole."""

    def __init__(self, c, ring_pts, pole_dir, ns=36):
        self.c = c
        self.nphi = len(ring_pts)
        self.ns = ns
        u_ring = ring_pts - c
        self.r_ring = np.linalg.norm(u_ring, axis=1)
        u_ring /= self.r_ring[:, None]
        s = np.linspace(0, 1, ns + 1)[:-1]  # rows; the pole is apart
        U = np.stack([_slerp(u_ring, pole_dir, sk) for sk in s], 0)  # (ns, nphi, 3)
        self.U = np.concatenate([U.reshape(-1, 3), pole_dir[None] / np.linalg.norm(pole_dir)], 0)
        n = self.nphi
        tris = []
        for k in range(ns - 1):
            for j in range(n):
                a, b = k * n + j, k * n + (j + 1) % n
                c_, d = (k + 1) * n + j, (k + 1) * n + (j + 1) % n
                tris += [(a, c_, b), (b, c_, d)]
        pole = ns * n
        for j in range(n):
            tris.append(((ns - 1) * n + j, pole, (ns - 1) * n + (j + 1) % n))
        self.T = np.array(tris)
        self.free = np.ones(len(self.U), bool)
        self.free[:n] = False
        # orient outward: volume from c must come out positive for a sphere
        X = self.U * 1.0
        if self._vol(X) < 0:
            self.T = self.T[:, [0, 2, 1]]

    def X(self, r):
        return self.c + r[:, None] * self.U

    def _vol(self, Y):
        a, b, c = Y[self.T[:, 0]], Y[self.T[:, 1]], Y[self.T[:, 2]]
        return float(np.sum(np.einsum("ij,ij->i", a, np.cross(b, c))) / 6)

    def energy(self, r):
        """Surface energy + gravity (in gamma mm^2) and volume, with gradients in r."""
        Y = r[:, None] * self.U
        X = self.c + Y
        ia, ib, ic = self.T[:, 0], self.T[:, 1], self.T[:, 2]
        a, b, c = X[ia], X[ib], X[ic]
        cr = np.cross(b - a, c - a)
        ln = np.linalg.norm(cr, axis=1) + 1e-15
        A = 0.5 * ln.sum()
        nh = cr / ln[:, None]
        gA = np.zeros_like(X)
        np.add.at(gA, ia, 0.5 * np.cross(nh, c - b))  # dA/da etc. (outward normal, counter-clockwise)
        np.add.at(gA, ib, 0.5 * np.cross(nh, a - c))
        np.add.at(gA, ic, 0.5 * np.cross(nh, b - a))
        ya, yb, yc = Y[ia], Y[ib], Y[ic]
        vt = np.einsum("ij,ij->i", ya, np.cross(yb, yc)) / 6
        V = vt.sum()
        gV = np.zeros_like(X)
        np.add.at(gV, ia, np.cross(yb, yc) / 6)
        np.add.at(gV, ib, np.cross(yc, ya) / 6)
        np.add.at(gV, ic, np.cross(ya, yb) / 6)
        zc = self.c[1] + (ya[:, 1] + yb[:, 1] + yc[:, 1]) / 4
        Eg = BOND * np.sum(vt * zc)
        gE = np.zeros_like(X)
        for idx, g in ((ia, np.cross(yb, yc) / 6), (ib, np.cross(yc, ya) / 6), (ic, np.cross(ya, yb) / 6)):
            np.add.at(gE, idx, BOND * zc[:, None] * g)
            np.add.at(gE, idx, BOND * vt[:, None] * np.array([0, 0.25, 0]))
        to_r = lambda G: np.einsum("ij,ij->i", G, self.U)
        return A + Eg, to_r(gA + gE), V, to_r(gV)

    def relax(self, volume_mm3, r0, iters=400):
        """The least-energy shape at this volume, from the start r0 (loop fixed)."""
        r = r0.copy()
        fr = self.free
        lam, mu = 0.0, 50.0
        for _ in range(6):
            def f(x):
                r[fr] = x
                E, gE, V, gV = self.energy(r)
                dv = V - volume_mm3
                L = E - lam * dv + 0.5 * mu * dv * dv
                g = gE - lam * gV + mu * dv * gV
                return L, g[fr]

            res = minimize(f, r[fr], jac=True, method="L-BFGS-B", bounds=[(0.02, 20.0)] * int(fr.sum()), options=dict(maxiter=iters))
            r[fr] = res.x
            _, _, V, _ = self.energy(r)
            lam -= mu * (V - volume_mm3)
        return r


def _cast(c, dirs, X, T):
    """Distance from c along each direction to the surface (X, T): Moller-Trumbore, all pairs."""
    a, b, cc = X[T[:, 0]], X[T[:, 1]], X[T[:, 2]]
    e1, e2 = b - a, cc - a
    out = np.full(len(dirs), np.nan)
    for i0 in range(0, len(dirs), 256):
        d = dirs[i0 : i0 + 256][:, None, :]
        p = np.cross(d, e2[None])
        det = np.sum(e1[None] * p, -1)
        inv = 1 / np.where(np.abs(det) < 1e-12, 1e-12, det)
        tv = c - a[None]
        u = np.sum(tv * p, -1) * inv
        q = np.cross(tv, e1[None])
        v = np.sum(d * q, -1) * inv
        t = np.sum(e2[None] * q, -1) * inv
        ok = (u >= -1e-6) & (v >= -1e-6) & (u + v <= 1 + 1e-6) & (t > 0)
        t = np.where(ok, t, np.inf)
        out[i0 : i0 + 256] = t.min(1)
    return out


def family(volumes_m3):
    """Shapes at these volumes (m^3), smallest first, each grown from the last. As the drop
    lengthens the mesh's centre is moved down inside it (a star-shaped surface needs a centre
    that sees all of it). Returns [(mesh, radii)] per volume."""
    pts, P0, a_dir, e_w, e_n = ring()
    down = np.array([0.0, -1.0, 0.0])
    c = P0 + a_dir * 0.9 + down * 1.3
    m = Mesh(c, pts, c - P0)
    r = np.full(len(m.U), 1.6)
    r[: m.nphi] = m.r_ring
    out = []
    for v in volumes_m3:
        r = m.relax(v * 1e9, r)
        X = m.X(r)
        bottom = X[np.argmin(X[:, 1])]
        c_new = P0 + (bottom - P0) * 0.45  # inside the bulb's top, below the neck, sees all of it
        if np.linalg.norm(c_new - m.c) > 0.05:
            m2 = Mesh(c_new, pts, c_new - P0)
            r2 = _cast(c_new, m2.U, X, m.T)
            r2[: m2.nphi] = m2.r_ring
            r2 = np.where(np.isfinite(r2), r2, np.nanmedian(r2))
            m, r = m2, m2.relax(v * 1e9, r2)
        out.append((m, r.copy()))
    return out


# ---------------------------------------------------------------- the release volume, and the shapes for drawing

DATA = __import__("pathlib").Path(__file__).parent / "data" / "tipdrop.json"


def _key():
    import hashlib
    import inspect

    h = hashlib.sha1()
    for f in (ring, Mesh, family, S.leaf_old, S.world, S.half_width):
        h.update(inspect.getsource(f).encode())
    h.update(repr((S.TIP_U, S.BLADE_HALF, BOND, S.R0.round(12).tolist(), S.H.tolist())).encode())
    return h.hexdigest()[:12]


def critical(step=0.5):
    """The largest volume the tip holds (m^3): grow the drop in small steps until no
    equilibrium is left (it runs away downward), then bisect. Cached in nuh/data/tipdrop.json."""
    import json

    key = _key()
    if DATA.exists():
        d = json.loads(DATA.read_text())
        if d.get("key") == key:
            return d["v_crit_mm3"] * 1e-9
    pts, P0, *_ = ring()

    def hang(m, r):
        return P0[1] - m.X(r)[:, 1].min()

    v = 10.0
    fam = family([v * 1e-9])
    m, r = fam[-1]
    last = (v, m, r, hang(m, r))
    while True:
        v += step
        m2, r2 = family_from(last[1], last[2], v)
        h = hang(m2, r2)
        if h - last[3] > 1.5 or r2[m2.free].min() < 0.1:
            lo, hi = last[0], v
            break
        last = (v, m2, r2, h)
    for _ in range(5):
        mid = (lo + hi) / 2
        m2, r2 = family_from(last[1], last[2], mid)
        if hang(m2, r2) - last[3] > 1.5 * (mid - last[0]) / step or r2[m2.free].min() < 0.1:
            hi = mid
        else:
            lo = mid
    DATA.parent.mkdir(parents=True, exist_ok=True)
    DATA.write_text(json.dumps({"key": key, "v_crit_mm3": round(lo, 3), "note": "largest volume with an equilibrium shape on the tip (nuh.tipdrop.critical)"}, indent=1))
    return lo * 1e-9


def family_from(m, r, v_mm3):
    """One continuation step: relax at v_mm3 from (m, r), re-centring as family() does."""
    pts, P0, *_ = ring()
    r = m.relax(v_mm3, r)
    X = m.X(r)
    bottom = X[np.argmin(X[:, 1])]
    c_new = P0 + (bottom - P0) * 0.45
    if np.linalg.norm(c_new - m.c) > 0.05:
        m2 = Mesh(c_new, pts, c_new - P0)
        r2 = _cast(c_new, m2.U, X, m.T)
        r2[: m2.nphi] = m2.r_ring
        r2 = np.where(np.isfinite(r2), r2, np.nanmedian(r2))
        return m2, m2.relax(v_mm3, r2)
    return m, r


NTH, NPH = 96, 128


def grids(v_lo, v_hi, step=0.5):
    """Shapes from v_lo to v_hi (m^3) for drawing, each as radii on a regular grid of directions
    about its own centre (theta from the axis pointing away from the loop). Directions that leave
    through the loop's opening get the distance to the loop's plane, and are flagged.
    Returns dict(vols, c (n,3), axis (n,3,3), r (n,NTH,NPH), opening (n,NTH,NPH)) in mm."""
    vols = np.arange(v_lo * 1e9, v_hi * 1e9 + 1e-6, step)
    pts, P0, a_dir, e_w, e_n = ring()
    fam = family([vols[0] * 1e-9])
    m, r = fam[-1]
    out = dict(vols=[], c=[], axis=[], r=[], opening=[])
    th = (np.arange(NTH) + 0.5) / NTH * math.pi
    ph = np.arange(NPH) / NPH * 2 * math.pi
    TH, PH = np.meshgrid(th, ph, indexing="ij")
    for k, v in enumerate(vols):
        if k:
            m, r = family_from(m, r, v)
        X = m.X(r)
        c = m.c
        z = (c - P0) / np.linalg.norm(c - P0)  # away from the loop
        x = np.cross([0.0, 0.0, 1.0], z)
        x /= np.linalg.norm(x)
        y = np.cross(z, x)
        dirs = (np.cos(TH)[..., None] * z + np.sin(TH)[..., None] * (np.cos(PH)[..., None] * x + np.sin(PH)[..., None] * y)).reshape(-1, 3)
        rr = _cast(c, dirs, X, m.T)
        den = dirs @ a_dir
        plane = np.where(den < -1e-6, ((P0 - c) @ a_dir) / np.where(den < -1e-6, den, -1), np.inf)
        opening = ~np.isfinite(rr) | (plane < rr)
        rr = np.where(opening, plane, rr)
        rr = np.where(np.isfinite(rr), rr, 0.0)
        out["vols"].append(v)
        out["c"].append(c)
        out["axis"].append(np.stack([x, y, z]))
        out["r"].append(rr.reshape(NTH, NPH))
        out["opening"].append(opening.reshape(NTH, NPH))
    return {k_: np.array(v_) for k_, v_ in out.items()}
