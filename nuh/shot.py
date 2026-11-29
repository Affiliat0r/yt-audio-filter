"""The leaf in the rain, drawn in numpy: no renderer, seconds a frame.

    python -m nuh.shot --still 24                 # one frame, developed: output/nuh/shot/still_0024.png
    python -m nuh.shot --still 24 --scale 0.5     # the same at half size, faster
    python -m nuh.shot --frames 0:192             # the loop as linear EXR (output/nuh/raw), then
    python -m nuh.photocraft                      #   developed and cut to the recitation

The same shot the Blender build made, from the same numbers (nuh.scene), drawn
directly. Each part is drawn the way its optics work:

* The leaf in focus is shaded per pixel from its vein, height and translucency
  textures: the moon behind it shines through (translucency), the sky lights
  its face, its wet cuticle reflects. It swings on its stalk as the physics says.
* Water is ray-cast: every drop is a real shape (a hanging drop's Young-Laplace
  profile, a cap on the leaf, a falling sphere ringing), and each pixel's ray
  is refracted through it (Snell, both surfaces) and reflected (Fresnel). What
  it sees is the scene as it is, unblurred: a drop is in focus, and the moon
  it holds is a sharp point.
* Everything behind is a layer at its own distance, blurred by the lens's disc
  for that distance (thin lens, f/22, focused at 33 cm): sky, moon and clouds,
  the wooded ridge, the trunk, the limbs and leaves of the leaf's own tree.
* Rain falls 2.5-6 m back at the rate the leaf's catch sets, each drop a streak
  over the shutter, glowing by the moon's forward-scattered light. It loops:
  every drop is back where it started after one loop.

Static layers are cached in output/nuh/cache; only the moving parts are drawn
per frame. Output is linear light, like a camera's raw file; PhotoCraft
develops it (nuh.photocraft).
"""

from __future__ import annotations

import argparse
import hashlib
import inspect
import math
import sys
import time
from pathlib import Path

import cv2
import numpy as np

from . import drops as W
from . import scene as S
from .paint import smooth

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "output" / "nuh"
CACHE = OUT / "cache"
RAW = OUT / "raw"
SHOT = OUT / "shot"

RAIN_GAIN = 0.2  # how strongly the rain reads: the strength of the Blender stills (their layer x6 = this x0.2)
N_WATER = 1.333
SKY_A = np.array([0.0025, 0.0045, 0.012], np.float32)  # night sky away from the moon
SKY_B = np.array([0.03, 0.045, 0.08], np.float32)  # toward it
MOON_COL = np.array([0.78, 0.86, 1.0], np.float32)  # moonlight's colour
# where the cloud pattern sits. This noise is not Blender's, so its own offset, found by search
# (scratch: cloud_search): the moon's face clear but for the band across its lower part, light
# cloud behind the hanging drop, the sky to the left part clouded.
CLOUD_OFFSET = (6.5, 4.5, 0.0)
# a light band along the moon's lower part: strong, it drew a ruled line across it; this weak, the
# clouds' own edge does the crossing
CLOUD_BAND = (0.08, -0.6, -12.0)


def cache_key(*parts):
    """A short hash of what a cached layer is built from (numbers, and the source of the functions
    that build it), so a change anywhere rebuilds it and nothing stale is ever reviewed."""
    h = hashlib.sha1()
    for p in parts:
        if callable(p):
            p = inspect.getsource(p)
        elif isinstance(p, np.ndarray):
            p = np.round(p.astype(np.float64), 12).tobytes()
        h.update(repr(p).encode() if not isinstance(p, bytes) else p)
    return h.hexdigest()[:12]


# ---------------------------------------------------------------- noise (Perlin, as Blender's)

_G = np.array([[1, 1, 0], [-1, 1, 0], [1, -1, 0], [-1, -1, 0], [1, 0, 1], [-1, 0, 1], [1, 0, -1], [-1, 0, -1],
               [0, 1, 1], [0, -1, 1], [0, 1, -1], [0, -1, -1]], np.float32)


def _perm(seed):
    p = np.random.default_rng(seed).permutation(256)
    return np.concatenate([p, p])


def perlin3(x, y, z, perm):
    xi, yi, zi = (np.floor(a).astype(np.int64) for a in (x, y, z))
    xf, yf, zf = x - xi, y - yi, z - zi
    xi, yi, zi = xi & 255, yi & 255, zi & 255
    fu, fv, fw = (t * t * t * (t * (t * 6 - 15) + 10) for t in (xf, yf, zf))

    def g(ix, iy, iz, dx, dy, dz):
        h = perm[perm[perm[ix] + iy] + iz] % 12
        gg = _G[h]
        return gg[..., 0] * dx + gg[..., 1] * dy + gg[..., 2] * dz

    x1, y1, z1 = (xi + 1) & 255, (yi + 1) & 255, (zi + 1) & 255
    lerp = lambda a, b, t: a + t * (b - a)
    c00 = lerp(g(xi, yi, zi, xf, yf, zf), g(x1, yi, zi, xf - 1, yf, zf), fu)
    c10 = lerp(g(xi, y1, zi, xf, yf - 1, zf), g(x1, y1, zi, xf - 1, yf - 1, zf), fu)
    c01 = lerp(g(xi, yi, z1, xf, yf, zf - 1), g(x1, yi, z1, xf - 1, yf, zf - 1), fu)
    c11 = lerp(g(xi, y1, z1, xf, yf - 1, zf - 1), g(x1, y1, z1, xf - 1, yf - 1, zf - 1), fu)
    return lerp(lerp(c00, c10, fv), lerp(c01, c11, fv), fw)


def noise_fac(p, scale, detail, rough, distortion=0.0, seed=0):
    """Blender's Noise texture 'Fac': fractal Perlin, normalised to ~0..1 around 0.5."""
    x, y, z = (p[..., i] * scale for i in range(3))
    if distortion:
        x = x + perlin3(x + 13.5, y, z, _perm(seed + 1)) * distortion
        y = y + perlin3(x, y + 7.2, z, _perm(seed + 2)) * distortion
        z = z + perlin3(x, y, z + 3.1, _perm(seed + 3)) * distortion
    perm = _perm(seed)
    tot, amp, norm, f = 0.0, 1.0, 0.0, 1.0
    for _ in range(int(detail) + 1):
        tot = tot + amp * perlin3(x * f, y * f, z * f, perm)
        norm += amp
        amp *= rough
        f *= 2.0
    return 0.5 + 0.5 * tot / norm


def remap_pts(img, xs, ys, interp=cv2.INTER_LINEAR):
    """cv2.remap at scattered points (its maps must be under 32767 on a side, so fold them)."""
    xs = np.asarray(xs, np.float32).ravel()
    ys = np.asarray(ys, np.float32).ravel()
    n = len(xs)
    w = 1024
    rows = (n + w - 1) // w
    X = np.zeros(rows * w, np.float32)
    Y = np.zeros(rows * w, np.float32)
    X[:n], Y[:n] = xs, ys
    out = cv2.remap(img, X.reshape(rows, w), Y.reshape(rows, w), interp, borderMode=cv2.BORDER_REPLICATE)
    return out.reshape(rows * w, -1)[:n]


def smoothstep(e0, e1, x):
    t = np.clip((x - e0) / (e1 - e0), 0, 1)
    return t * t * (3 - 2 * t)


# ---------------------------------------------------------------- the camera and the lens


class Cam:
    def __init__(self, scale=1.0, mech=None):
        self.s = scale
        self.w, self.h = round(1920 * scale), round(1080 * scale)
        cx, cy = S.camera_xy()
        self.o = np.array([cx, cy, S.CAM_Z])
        mech = mech or S.mechanics()
        path0 = mech["strikes"][0]["path"]
        fu, fv = path0[len(path0) // 2]
        self.focus = float(S.CAM_Z - S.world(np.array(fu), np.array(fv))[2])
        f = S.FOCAL_MM / 1000
        self.K = f * f / (S.FSTOP * (self.focus - f)) / (S.SENSOR_MM / 1000) * 1920  # blur disc, px at 1920, per |d-s|/d

    def project(self, P):
        P = np.asarray(P, np.float64)
        d = self.o[2] - P[..., 2]
        px = (960 + (P[..., 0] - self.o[0]) / d / S.HFOV_T * 960) * self.s
        py = (540 - (P[..., 1] - self.o[1]) / d / S.VFOV_T * 540) * self.s
        return px, py, d

    def rays(self, px, py):
        """Unit view directions through pixel centres (this resolution's pixel coordinates)."""
        x = (px / self.s - 960) / 960 * S.HFOV_T
        y = (540 - py / self.s) / 540 * S.VFOV_T
        v = np.stack([x, y, -np.ones_like(x)], -1)
        return v / np.linalg.norm(v, axis=-1, keepdims=True)

    def grid(self):
        j, i = np.mgrid[0 : self.h, 0 : self.w].astype(np.float32)
        return i + 0.5, j + 0.5

    def coc(self, depth):
        """Blur disc diameter in this resolution's pixels for a point `depth` m from the camera."""
        return self.K * np.abs(depth - self.focus) / depth * self.s

    def dir_to_px(self, d):
        """Where a direction lands in the frame (for things at infinity)."""
        z = np.where(d[..., 2] < -1e-6, -d[..., 2], 1e-6)
        px = (960 + d[..., 0] / z / S.HFOV_T * 960) * self.s
        py = (540 - d[..., 1] / z / S.VFOV_T * 540) * self.s
        return px, py


def moon_dir():
    x = (S.MOON_PX[0] - 960) / 960 * S.HFOV_T
    y = (540 - S.MOON_PX[1]) / 540 * S.VFOV_T
    v = np.array([x, y, -1.0])
    return v / np.linalg.norm(v)


MD = moon_dir()


def disc_blur(img, diameter):
    """The lens: convolution with a uniform disc (round iris), edge antialiased."""
    if diameter < 0.8:
        return img
    R = diameter / 2
    n = int(R) + 2
    y, x = np.mgrid[-n : n + 1, -n : n + 1]
    k = np.clip(R + 0.5 - np.hypot(x, y), 0, 1).astype(np.float32)
    k /= k.sum()
    if n > 12:  # large: FFT
        h, w = img.shape[:2]
        H, Wd = cv2.getOptimalDFTSize(h + 2 * n + 1), cv2.getOptimalDFTSize(w + 2 * n + 1)
        K = np.fft.rfft2(k, (H, Wd))
        chans = img[..., None] if img.ndim == 2 else img
        out = np.empty_like(chans)
        for c in range(chans.shape[2]):
            pad = np.zeros((H, Wd), np.float32)
            pad[:h, :w] = chans[..., c]
            pad[:h, w:w + n] = chans[:, -1:, c]  # edge-extend so the frame's border doesn't darken
            pad[h:h + n, :w] = chans[-1:, :, c]
            pad[H - n:, :w] = chans[:1, :, c]
            pad[:h, Wd - n:] = chans[:, :1, c]
            r = np.fft.irfft2(np.fft.rfft2(pad) * K, (H, Wd))
            out[..., c] = np.roll(np.roll(r, -n, 0), -n, 1)[:h, :w]
        return out[..., 0] if img.ndim == 2 else out
    return cv2.filter2D(img, -1, k, borderType=cv2.BORDER_REPLICATE)


# ---------------------------------------------------------------- the world far away: sky, moon, clouds


def sky(d):
    """The night sky's radiance in direction d (Blender's world: brighter toward the moon)."""
    t = np.clip(d @ MD, 0, None) ** 60
    return SKY_A + (SKY_B - SKY_A) * t[..., None]


def far_plate(cam, k=1.0):
    """Sky, moon, clouds and the wooded ridge, sharp: what is at infinity, as it is.
    k > 1 widens the field k times (a drop sees far more of the world than the lens)."""
    px, py = cam.grid()
    d = cam.rays(px, py)
    if k != 1.0:
        d = d * np.array([k, k, 1.0], np.float32)
        d /= np.linalg.norm(d, axis=-1, keepdims=True)
    fpx = 960 + d[..., 0] / -d[..., 2] / S.HFOV_T * 960  # where it would sit in the frame, at 1920
    fpy = 540 - d[..., 1] / -d[..., 2] / S.VFOV_T * 540
    img = sky(d).astype(np.float32)
    # the moon: a sphere 120 m out, seas and highlands, glowing below clipping
    rm = 120.0 * math.tan(math.radians(S.MOON_DEG / 2))
    C = MD * 120.0
    b = d @ C
    disc = b * b - (C @ C - rm * rm)
    m = disc > 0
    th = b[m] - np.sqrt(disc[m])
    P = d[m] * th[:, None] - C  # moon-centred, metres
    ca, sa = math.cos(0.4), math.sin(0.4)
    P = P @ np.array([[ca, 0, -sa], [0, 1, 0], [sa, 0, ca]], np.float32).T
    big = noise_fac(P, 1.1 / rm, 3, 0.5, seed=38)  # of 16 seeds, the most moon-like: seas grouped to one side
    seas = 1.0 + (0.36 - 1.0) * smoothstep(0.47, 0.56, big)
    mott = 0.85 + 0.27 * noise_fac(P, 6.0 / rm, 8, 0.5, seed=37)
    img[m] = (seas * mott)[:, None] * np.array([0.82, 0.88, 1.0], np.float32) * S.MOON_STRENGTH
    # clouds: a sheet 110 m out, in front of the moon
    dist = 110.0
    w_, h_ = 2 * dist * S.HFOV_T * 1.6, 2 * dist * S.VFOV_T * 1.6
    hit = d * (dist / -d[..., 2:3])
    ox, oy = hit[..., 0] / w_, hit[..., 1] / h_
    vec = np.stack([ox * w_ * 0.45 / 10, oy * h_ / 10, np.zeros_like(ox)], -1) + np.array(CLOUD_OFFSET, np.float32)
    nz = noise_fac(vec, 1.1, 9, 0.62, distortion=0.35, seed=41)
    hit0 = MD * (dist / -MD[2])
    r_m = dist * math.tan(math.radians(S.MOON_DEG / 2))
    amp, offs, ang = CLOUD_BAND
    a_ = math.radians(ang)
    nrm = np.array([-math.sin(a_), math.cos(a_)])
    p0 = hit0[:2] + nrm * offs * r_m
    rel = np.stack([ox * w_ - p0[0], oy * h_ - p0[1]], -1)
    band = np.exp(-(((rel @ nrm) / (0.9 * r_m)) ** 2)) * amp + nz
    dens = smoothstep(0.47, 0.66, band)
    mxy = hit0[:2] / np.array([w_, h_])
    glow = 1 / (1 + (np.hypot(ox - mxy[0], oy - mxy[1]) * w_ / 6.0) ** 2)
    lit = np.clip((dens * (1 - dens) * 5 + 0.3) * glow, 0, 1)
    col = np.array([0.006, 0.008, 0.013], np.float32) + (np.array([0.30, 0.33, 0.40], np.float32) - np.array([0.006, 0.008, 0.013], np.float32)) * lit[..., None]
    cov = (0.93 * dens)[..., None]
    img = img * (1 - cov) + col * cov
    # the wooded ridge and the wood's edge (tree crowns, seen from a slope)
    rng = np.random.default_rng(4407)
    for name, dist_, top, crown, height, haze in (
        ("ridge", 100.0, 800, (220, 380), (90, 170), (0.022, 0.028, 0.045)),
        ("wood", 75.0, 900, (300, 520), (140, 260), (0.006, 0.008, 0.012)),
    ):
        xs = np.linspace(-300, 2220, 600)
        prof = np.full_like(xs, float(top))
        x = -300.0
        while x < 2220:
            w = float(rng.uniform(*crown))
            hh = float(rng.uniform(*height))
            t = np.clip(1 - ((xs - x) / (w / 2)) ** 2, 0, None)
            prof = np.minimum(prof, top - hh * np.sqrt(t) * (1 + 0.08 * np.sin(xs / 9.0 + x)))
            x += w * float(rng.uniform(0.45, 0.8))
        near_tip = np.clip(1 - np.abs(xs - KEEP_CLEAR[0][0][0]) / 320, 0, 1)
        prof = np.maximum(prof, 780 * near_tip + prof * (1 - near_tip))
        edge = np.interp(fpx, xs, prof)
        a = np.clip((fpy - edge) * cam.s / k + 0.5, 0, 1)[..., None]
        img = img * (1 - a) + np.array(haze, np.float32) * a
    return img.astype(np.float32)


class Env:
    """What a drop sees in any direction: the far world, sharp, over a field four times the
    lens's; past that the sky, and the dark wooded land below the horizon."""

    K = 4.0

    def __init__(self, cam):
        self.cam = cam
        f = CACHE / f"env_{cam.w}x{cam.h}_{cache_key(far_plate, sky, perlin3, noise_fac, cam.o, MD, CLOUD_OFFSET, CLOUD_BAND, KEEP_CLEAR, S.MOON_DEG, S.MOON_STRENGTH, self.K)}.npy"
        if not f.exists():
            np.save(f, far_plate(cam, self.K))
        self.img = np.load(f)

    def look(self, d):
        out = sky(d).astype(np.float32)
        below = smoothstep(0.0, -0.05, d[..., 1])[..., None]
        out = out * (1 - below) + np.array([0.004, 0.005, 0.008], np.float32) * below
        cam, k = self.cam, self.K
        z = np.where(d[..., 2] < -1e-6, -d[..., 2], 1e-6)
        px = (960 + d[..., 0] / z / (S.HFOV_T * k) * 960) * cam.s
        py = (540 - d[..., 1] / z / (S.VFOV_T * k) * 540) * cam.s
        inside = (d[..., 2] < -0.05) & (px >= 0) & (px < cam.w - 1) & (py >= 0) & (py < cam.h - 1)
        if inside.any():
            out[inside] = remap_pts(self.img, px[inside], py[inside])
        return out


# ---------------------------------------------------------------- the tree behind (the limbs, twigs and leaves of the leaf's own tree)

KEEP_CLEAR = [((1185, 650), 230), ((1560, 395), 270)]  # pixels at 1920: the hanging drop, the moon
BRANCHES = [  # start px, end px, depth behind the leaf (m), radius (m)
    ((-120, 60), (640, 220), 1.4, 0.008),
    ((-120, 480), (600, 600), 1.8, 0.010),
    ((-120, 940), (880, 860), 2.4, 0.013),
    ((420, -120), (260, 480), 2.0, 0.009),
    ((2060, 1010), (1440, 920), 2.8, 0.012),
    ((2060, -100), (1900, 80), 2.2, 0.008),
]


def _at_px(px, py, depth, o):
    x = (px - 960) / 960 * S.HFOV_T
    y = (540 - py) / 540 * S.VFOV_T
    d = np.array([x, y, -1.0])
    return o + d * (S.CAM_Z + depth)


def _to_px(p, o):
    d = p - o
    return 960 + d[0] / -d[2] / S.HFOV_T * 960, 540 - d[1] / -d[2] / S.VFOV_T * 540


def _clear(p, o, pad=0.0):
    x, y = _to_px(p, o)
    return all(math.hypot(x - a, y - b) > r + pad for (a, b), r in KEEP_CLEAR)


def _px_size(length, p, o):
    return length / ((o[2] - p[2]) * 2 * S.HFOV_T) * 1920


def _bez(pts, n=24):
    """A smooth curve through the points (Catmull-Rom, as Blender's auto handles)."""
    P = np.array(pts, float)
    P = np.vstack([2 * P[0] - P[1], P, 2 * P[-1] - P[-2]])
    out = []
    for i in range(1, len(P) - 2):
        p0, p1, p2, p3 = P[i - 1], P[i], P[i + 1], P[i + 2]
        for t in np.linspace(0, 1, n, endpoint=False):
            out.append(0.5 * (2 * p1 + (-p0 + p2) * t + (2 * p0 - 5 * p1 + 4 * p2 - p3) * t * t + (-p0 + 3 * p1 - 3 * p2 + p3) * t**3))
    out.append(P[-2])
    return np.array(out)


def tree_parts(o):
    """The same limbs, twigs and leaves the Blender build placed (same seed, same order).
    Returns a list of (kind, points3d, radii or None, data)."""
    rng = np.random.default_rng(7310)
    down = S.DOWN
    parts = []

    def leaf(base, axis, length):
        axis = axis / np.linalg.norm(axis)
        centre = base + axis * (length * 0.55)
        if not _clear(centre, o, pad=40 + 0.6 * _px_size(length, centre, o)):
            return
        side = np.cross(axis, [0, 1, 0])
        if np.linalg.norm(side) < 1e-3:
            side = np.array([1.0, 0, 0])
        side /= np.linalg.norm(side)
        up = np.cross(side, axis)
        up /= np.linalg.norm(up)
        roll = float(rng.uniform(-0.9, 0.9))
        nrm = up * math.cos(roll) + side * math.sin(roll)
        nrm /= np.linalg.norm(nrm)
        y = np.cross(nrm, axis)
        y /= np.linalg.norm(y)
        xs = np.linspace(-0.5, 0.5, 33)
        hw = 0.5 * np.clip(1 - (2 * xs) ** 2, 0, None) ** 1.1
        outline = np.concatenate([np.stack([xs, hw], 1), np.stack([xs[::-1], -hw[::-1]], 1)])
        pts = centre + outline[:, :1] * axis * length + outline[:, 1:] * y * length * 0.38
        parts.append(("leaf", pts, None, nrm))
        if rng.random() < 0.5:  # the beads the build put on it: drawn too small to matter, drawn from the seed all the same
            for _ in range(int(rng.integers(1, 4))):
                rng.uniform(-0.3, 0.3)
                rng.uniform(0.0012, 0.0025)

    for (x0, y0), (x1, y1), depth, rad in BRANCHES:
        a, b = _at_px(x0, y0, depth, o), _at_px(x1, y1, depth * 0.92, o)
        span = np.linalg.norm(b - a)
        sag = down * span * 0.06
        pts = [a + (b - a) * t + sag * math.sin(math.pi * t) + np.array([0, 0, float(rng.uniform(-0.1, 0.1)) * span * t]) for t in (0, 0.35, 0.7, 1.0)]
        parts.append(("wood", _bez(pts), np.interp(np.linspace(0, 1, len(_bez(pts))), [0, 0.35, 0.7, 1], [1, 0.8, 0.6, 0.35]) * rad, None))
        along = (b - a) / np.linalg.norm(b - a)
        t = float(rng.uniform(0.15, 0.25))
        side_ = 1
        while t < 1.0:
            p0 = a + (b - a) * t + sag * math.sin(math.pi * t)
            side_ = -side_
            perp = np.cross(along, [0, 0, 1])
            perp = perp / np.linalg.norm(perp) * side_
            tw = along * 0.7 + perp * 0.6 + down * 0.25 + np.array([0, 0, float(rng.uniform(-0.4, 0.4))])
            tw /= np.linalg.norm(tw)
            tw_len = float(rng.uniform(0.12, 0.24))
            p1 = p0 + tw * tw_len
            if not _clear(p1, o, pad=40):
                t += float(rng.uniform(0.11, 0.17))
                continue
            c = _bez([p0, p0 + tw * tw_len * 0.5 + down * 0.01, p1])
            parts.append(("wood", c, np.interp(np.linspace(0, 1, len(c)), [0, 0.5, 1], [1, 0.7, 0.4]) * rad * 0.3, None))
            k = 0
            for u in np.arange(0.25, 1.0, 0.2):
                base = p0 + tw * tw_len * float(u)
                k += 1
                sgn = 1 if k % 2 else -1
                lp = np.cross(tw, [0, 0, 1])
                lp = lp / np.linalg.norm(lp) * sgn
                leaf(base, tw * 0.5 + lp * 0.6 + down * float(rng.uniform(0.3, 0.8)), float(rng.uniform(0.075, 0.11)))
            leaf(p1, tw + down * 0.6, float(rng.uniform(0.08, 0.11)))
            t += float(rng.uniform(0.11, 0.17))
    # the trunk, a few metres back to the left
    tb, tt = _at_px(260, 1300, 7.0, o), _at_px(150, -250, 7.4, o)
    fork = tb + (tt - tb) * 0.62
    c = _bez([tb, tb + (tt - tb) * 0.4 + np.array([0.08, 0, 0]), fork, tt])
    parts.append(("wood", c, np.interp(np.linspace(0, 1, len(c)), [0, 0.33, 0.66, 1], [1, 0.92, 0.8, 0.7]) * 0.24, None))
    c = _bez([fork, fork + np.array([0.35, 0.6, 0.1]), _at_px(560, -250, 7.6, o)])
    parts.append(("wood", c, np.interp(np.linspace(0, 1, len(c)), [0, 0.5, 1], [1, 0.8, 0.6]) * 0.13, None))
    return parts


def leaf_radiance(nrm, view):
    """A background leaf, flat: dark wet face lit by the sky, the moon behind shining through."""
    n = nrm if nrm @ view > 0 else -nrm
    back = max(-(n @ MD), 0.0)
    front = max(n @ MD, 0.0)
    trans = np.array([0.05, 0.12, 0.02]) / math.pi * S.MOONLIGHT * back * MOON_COL
    face = np.array([0.01, 0.02, 0.006]) * (SKY_A * 3 + S.MOONLIGHT * front * MOON_COL / math.pi)
    return (0.5 * trans + 0.5 * face).astype(np.float32)


def tree_layers(cam):
    """The tree, drawn sharp at its depths and blurred by the lens, back to front: a list of
    premultiplied RGBA layers, each at one blur."""
    o = cam.o
    parts = tree_parts(o)
    bark = np.array([0.03, 0.028, 0.018]) * (SKY_A * 3 + S.MOONLIGHT * 0.25 * MOON_COL / math.pi)
    items = []
    for kind, pts, radii, nrm in parts:
        px, py, d = cam.project(pts)
        depth = float(np.mean(d))
        if kind == "leaf":
            poly = np.stack([px, py], 1)
            col = leaf_radiance(nrm, np.array([0, 0, 1.0]))
            items.append((depth, "poly", poly, col))
        else:
            w = radii / d * (1920 / (2 * S.HFOV_T)) * cam.s  # radius in px
            items.append((depth, "tube", (px, py, w), bark.astype(np.float32)))
    # bins by blur
    cocs = np.array([cam.coc(it[0]) for it in items])
    edges = np.quantile(cocs, np.linspace(0, 1, 7))
    layers = []
    order = np.argsort([-it[0] for it in items])
    for bi in range(6):
        sel = [i for i in order if (edges[bi] <= cocs[i] <= edges[bi + 1]) and not any(i in L for L in [lay[2] for lay in layers])]
        if not sel:
            continue
        ss = 2
        rgb = np.zeros((cam.h * ss, cam.w * ss, 3), np.float32)
        a = np.zeros((cam.h * ss, cam.w * ss), np.float32)
        for i in sel:  # far to near within the bin
            depth, kind, geo, col = items[i]
            m = np.zeros_like(a, np.uint8)
            if kind == "poly":
                cv2.fillPoly(m, [np.round(geo * ss * 16).astype(np.int32)], 255, cv2.LINE_AA, shift=4)
            else:
                px, py, w = geo
                for k in range(len(px) - 1):
                    cv2.line(m, (int(px[k] * ss * 16), int(py[k] * ss * 16)), (int(px[k + 1] * ss * 16), int(py[k + 1] * ss * 16)), 255,
                             max(1, int(round(2 * w[k] * ss))), cv2.LINE_AA, shift=4)
            mm = m.astype(np.float32) / 255
            rgb = rgb * (1 - mm[..., None]) + col * mm[..., None]
            a = a * (1 - mm) + mm
        rgb = cv2.resize(rgb, (cam.w, cam.h), interpolation=cv2.INTER_AREA)
        a = cv2.resize(a, (cam.w, cam.h), interpolation=cv2.INTER_AREA)
        dia = float(np.median(cocs[sel]))
        layers.append((dia, np.concatenate([rgb, a[..., None]], -1), set(sel)))
    return [(dia, disc_blur(rgba, dia)) for dia, rgba, _ in layers]


# ---------------------------------------------------------------- the leaf in focus


def leaf_tex():
    CACHE.mkdir(parents=True, exist_ok=True)
    f = CACHE / "leaf_tex.npz"
    if not f.exists():
        veins, height, trans, front = S.leaf_textures(2048, 1024)
        np.savez_compressed(f, veins=veins, height=height, trans=trans.astype(np.float32), front=front.astype(np.float32))
    z = np.load(f)
    return {k: z[k] for k in z.files}


class Leaf:
    """The leaf's (u, v) at every pixel at rest, found once by splatting the surface densely;
    each frame the swing is a small rotation, carried by a homography."""

    SS = 2  # supersampling

    def __init__(self, cam, mech):
        self.cam, self.mech = cam, mech
        self.tex = leaf_tex()
        nv_, nu_ = self.tex["height"].shape
        # the wet tracks: every bead's path, and the lower edge the rivulet runs down, stay wet:
        # a film too thin to see as water, seen as a darker, glossier leaf
        wet = np.zeros((nv_, nu_), np.float32)
        to_px = lambda uv: np.array([[u * (nu_ - 1), (v + 1) / 2 * (nv_ - 1)] for u, v in uv], np.int32)
        for b in mech["strikes"]:
            cv2.polylines(wet, [to_px(b["path"])], False, 1.0, 9, cv2.LINE_AA)
        cv2.polylines(wet, [to_px([(u, -0.95) for u in np.linspace(0.5, 1, 80)])], False, 1.0, 16, cv2.LINE_AA)
        self.tex["wet"] = cv2.GaussianBlur(wet, (0, 0), 3)
        hgt = self.tex["height"].astype(np.float32) * 0.00015  # metres of relief
        self.hu = np.gradient(hgt, 1 / (nu_ - 1), axis=1)  # per unit u
        self.hv = np.gradient(hgt, 2 / (nv_ - 1), axis=0)
        # local geometry on a (u, v) grid: hinge-local position and tangents
        nu, nv = 512, 256
        U, V = np.meshgrid(np.linspace(0, 1, nu), np.linspace(-1, 1, nv))
        Pl = S.local(U, V)
        self.Pu = np.gradient(Pl, 1 / (nu - 1), axis=1).astype(np.float32)
        self.Pv = np.gradient(Pl, 2 / (nv - 1), axis=0).astype(np.float32)
        self.Pl = Pl.astype(np.float32)
        # rest: (u, v) per supersampled pixel (cached: it is the slow part)
        ss = self.SS
        self.pad = 200 * ss
        key = cache_key(S.leaf_old, S.local, S.world, S.half_width, S.R0, S.H, cam.o, cam.w, Leaf.__init__)
        f = CACHE / f"leafuv_{cam.w}x{cam.h}_{key}.npz"
        if f.exists():
            z = np.load(f)
            self.u0, self.v0, self.a0 = z["u"], z["v"], z["a"]
        else:
            self._splat(cam)
            np.savez_compressed(f, u=self.u0, v=self.v0, a=self.a0)
        # points for the per-frame homography
        Uh, Vh = np.meshgrid(np.linspace(0.02, 1, 30), np.linspace(-0.95, 0.95, 12))
        self.Uh, self.Vh = Uh.ravel(), Vh.ravel()
        hx, hy, _ = cam.project(S.world(self.Uh, self.Vh))
        self.h_rest = np.stack([hx * ss + self.pad, hy * ss + self.pad], 1).astype(np.float32)

    def _splat(self, cam):
        ss = self.SS
        U, V = np.meshgrid(np.linspace(0, 1, 5200), np.linspace(-1, 1, 2000))
        P = S.world(U, V)
        px, py, d = cam.project(P)
        ix, iy = np.floor(px * ss).astype(np.int64), np.floor(py * ss).astype(np.int64)
        W_, H_ = cam.w * ss, cam.h * ss
        pad = 200 * ss
        ok = (ix >= -pad) & (ix < W_ + pad) & (iy >= -pad) & (iy < H_ + pad)
        ix, iy, d, U, V = ix[ok] + pad, iy[ok] + pad, d[ok], U[ok], V[ok]
        order = np.argsort(-d)  # far first, near last wins
        Wp, Hp = W_ + 2 * pad, H_ + 2 * pad
        self.pad = pad
        uu = np.full((Hp, Wp), np.nan, np.float32)
        vv = np.full((Hp, Wp), np.nan, np.float32)
        uu[iy[order], ix[order]] = U[order]
        vv[iy[order], ix[order]] = V[order]
        cover = ~np.isnan(uu)
        # close pinholes
        k = np.ones((3, 3), np.uint8)
        filled = cv2.morphologyEx(cover.astype(np.uint8), cv2.MORPH_CLOSE, k).astype(bool)
        holes = filled & ~cover
        if holes.any():
            u0, v0 = np.nan_to_num(uu), np.nan_to_num(vv)
            w = cv2.blur(cover.astype(np.float32), (3, 3)) + 1e-6
            uu[holes] = (cv2.blur(u0, (3, 3)) / w)[holes]
            vv[holes] = (cv2.blur(v0, (3, 3)) / w)[holes]
        self.u0, self.v0, self.a0 = np.nan_to_num(uu), np.nan_to_num(vv), filled.astype(np.float32)

    def R(self, t):
        m = self.mech
        th = float(np.interp(t % S.LOOP_P, m["fine"], m["theta"]))
        return S.rot(m["A"], th) @ S.R0

    def buffers(self, t):
        """(u, v, alpha) per supersampled pixel at time t, cropped to the frame."""
        ss, pad = self.SS, self.pad
        hx, hy, _ = self.cam.project(S.world(self.Uh, self.Vh, self.R(t)))
        now = np.stack([hx * ss + pad, hy * ss + pad], 1).astype(np.float32)
        Hm, _ = cv2.findHomography(self.h_rest, now, 0)
        Hm = np.array([[1, 0, -pad], [0, 1, -pad], [0, 0, 1]]) @ Hm
        size = (self.cam.w * ss, self.cam.h * ss)
        u = cv2.warpPerspective(self.u0, Hm, size, flags=cv2.INTER_LINEAR)
        v = cv2.warpPerspective(self.v0, Hm, size, flags=cv2.INTER_LINEAR)
        a = cv2.warpPerspective(self.a0, Hm, size, flags=cv2.INTER_LINEAR)
        return u, v, a

    def shade(self, t):
        """Linear radiance and alpha of the leaf at the frame's resolution, and its depth."""
        cam, ss = self.cam, self.SS
        u, v, a = self.buffers(t)
        m = a > 0.002
        uu, vv = np.clip(u[m], 0, 1), np.clip(v[m], -1, 1)
        nv_, nu_ = self.tex["height"].shape
        tx = (uu * (nu_ - 1)).astype(np.float32).reshape(-1, 1)
        ty = ((vv + 1) / 2 * (nv_ - 1)).astype(np.float32).reshape(-1, 1)
        smp = lambda img: remap_pts(img, tx, ty)
        front = smp(self.tex["front"])
        trans = smp(self.tex["trans"])
        wet = smp(self.tex["wet"])[:, 0]
        front = front * (1 - 0.35 * wet)[:, None]
        hu, hv = smp(self.hu.astype(np.float32))[:, 0], smp(self.hv.astype(np.float32))[:, 0]
        gx = (uu * 511).astype(np.float32).reshape(-1, 1)
        gy = ((vv + 1) / 2 * 255).astype(np.float32).reshape(-1, 1)
        g = lambda arr: remap_pts(arr, gx, gy)
        Pu, Pv, Pl = g(self.Pu), g(self.Pv), g(self.Pl)
        R = self.R(t).astype(np.float32)
        Pu, Pv = Pu @ R.T, Pv @ R.T
        P = S.H.astype(np.float32) + Pl @ R.T
        n = np.cross(Pu, Pv)
        n /= np.linalg.norm(n, axis=1, keepdims=True) + 1e-12
        # relief: the height field's slope tilts the normal
        lu = np.linalg.norm(Pu, axis=1, keepdims=True) + 1e-9
        lv = np.linalg.norm(Pv, axis=1, keepdims=True) + 1e-9
        n_geo = n.copy()
        n = n - (hu[:, None] / lu) * (Pu / lu) - (hv[:, None] / lv) * (Pv / lv)
        n /= np.linalg.norm(n, axis=1, keepdims=True)
        view = cam.o.astype(np.float32) - P
        view /= np.linalg.norm(view, axis=1, keepdims=True)
        n = np.where((np.sum(n * view, 1) < 0)[:, None], -n, n)
        n_geo = np.where((np.sum(n_geo * view, 1) < 0)[:, None], -n_geo, n_geo)
        nl = n @ MD.astype(np.float32)
        E = S.MOONLIGHT * MOON_COL
        through = trans / math.pi * E * np.clip(-nl, 0, None)[:, None]
        face = front / math.pi * E * np.clip(nl, 0, None)[:, None] + front * SKY_A * (0.5 + 0.5 * np.clip(n[:, 1], 0, 1))[:, None]
        cosv = np.clip(np.sum(n * view, 1), 0, 1)
        F = 0.04 + 0.96 * (1 - cosv) ** 5
        r = 2 * cosv[:, None] * n - view
        spec = F[:, None] * sky(r) * (1 + 3 * wet)[:, None]
        # the moon in the wet cuticle (coat, roughness 0.13, GGX): only where the leaf turns toward
        # it, along the curled margin, which is where it glints
        hv_ = view + MD.astype(np.float32)
        hv_ /= np.linalg.norm(hv_, axis=1, keepdims=True)
        wsm = (0.7 + 0.3 * wet)[:, None]  # the glint sees the leaf's shape more than its fine relief; water fills the relief entirely
        ns = n * (1 - wsm) + n_geo * wsm
        ns /= np.linalg.norm(ns, axis=1, keepdims=True)
        nh = np.clip(np.sum(ns * hv_, 1), 0, 1)
        al = 0.13**2
        Dg = al * al / (math.pi * (nh * nh * (al * al - 1) + 1) ** 2)
        nlp = np.clip(nl, 0, None)
        Fh = 0.04 + 0.96 * (1 - np.clip(np.sum(view * hv_, 1), 0, 1)) ** 5
        spec = spec + (Fh * Dg * nlp / (4 * np.maximum(cosv, 0.05) * np.maximum(nlp, 1e-3)) * nlp)[:, None] * E
        rad = 0.62 * (face + spec) + 0.38 * through
        img = np.zeros((cam.h * ss, cam.w * ss, 3), np.float32)
        img[m] = rad
        depth = np.zeros((cam.h * ss, cam.w * ss), np.float32)
        depth[m] = cam.o[2] - P[:, 2]
        img = cv2.resize(img * a[..., None], (cam.w, cam.h), interpolation=cv2.INTER_AREA)
        alpha = cv2.resize(a, (cam.w, cam.h), interpolation=cv2.INTER_AREA)
        dep = cv2.resize(depth * a, (cam.w, cam.h), interpolation=cv2.INTER_AREA) / np.maximum(alpha, 1e-6)
        return img, alpha, dep


# ---------------------------------------------------------------- water


def _refract(d, n, eta):
    """Refract unit d through unit n (n against d). Returns (t, ok)."""
    c = -np.sum(d * n, -1, keepdims=True)
    k = 1 - eta * eta * (1 - c * c)
    ok = k[..., 0] > 0
    t = eta * d + (eta * c - np.sqrt(np.clip(k, 0, None))) * n
    return t, ok


def _fresnel(cosi):
    f0 = ((N_WATER - 1) / (N_WATER + 1)) ** 2
    return f0 + (1 - f0) * (1 - np.clip(cosi, 0, 1)) ** 5


def _unit(v):
    return v / np.maximum(np.linalg.norm(v, axis=-1, keepdims=True), 1e-12)


def _leaf_at(Q, cam, leaf_img):
    qx, qy, _ = cam.project(Q)
    return remap_pts(leaf_img, qx, qy)


def _out_of_water(t1, Q, n2, E, cam, leaf_img, leaf_plane):
    """A ray inside the water reaching its surface at Q (outward normal n2): it leaves, refracted,
    and sees the world, or the leaf if it heads into it; or it is reflected back inside (total
    internal reflection), and is taken as mostly lost."""
    t2, ok = _refract(t1, -n2, N_WATER)
    t2 = _unit(t2)
    col = E.look(t2)
    if leaf_plane is not None:
        p0, nL = leaf_plane
        into = np.sum(t2 * nL, -1) < -1e-3
        if into.any():
            s_ = np.sum((p0 - Q[into]) * nL, -1) / np.sum(t2[into] * nL, -1)
            col[into] = _leaf_at(Q[into] + t2[into] * np.clip(s_, 0, 0.01)[..., None], cam, leaf_img)
    tir = E.look(_unit(t1 - 2 * np.sum(t1 * n2, -1, keepdims=True) * n2)) * 0.45
    return np.where(ok[..., None], col, tir)


def surface_colour(D, n, exit_fn, E, cam, leaf_img=None, leaf_plane=None):
    """Radiance seen along D where it enters water with outward normal n: Fresnel reflection of the
    world, plus what the refracted ray finds: the leaf under the water, or the world through the
    far surface. exit_fn(t1) -> (Q, n2, on_leaf, Q_leaf)."""
    cosi = np.clip(-np.sum(D * n, -1), 0, 1)
    F = _fresnel(cosi)[..., None]
    refl = E.look(_unit(D + 2 * cosi[..., None] * n))
    t1, _ = _refract(D, n, 1 / N_WATER)
    t1 = _unit(t1)
    Q, n2, on_leaf, QL = exit_fn(t1)
    tr = _out_of_water(t1, Q, n2, E, cam, leaf_img, leaf_plane)
    if on_leaf is not None and on_leaf.any():
        # the leaf under the cap: the cap is a lens over a backlit, translucent leaf and gathers its
        # light (as bright as the Cycles stills show it); toward the rim the ray meets the leaf at a
        # glancing angle far from where it entered, and sees it darker
        glance = np.clip(-np.sum(t1[on_leaf] * leaf_plane[1], -1), 0, 1) if leaf_plane is not None else np.full(int(on_leaf.sum()), 0.85)
        tr[on_leaf] = _leaf_at(QL[on_leaf], cam, leaf_img) * (1.7 * glance**1.5)[..., None]
    return F * refl + (1 - F) * tr


class Canvas:
    """Supersampled RGBA for the water, drawn over the leaf."""

    SS = 2

    def __init__(self, cam):
        self.cam = cam
        self.rgb = np.zeros((cam.h * self.SS, cam.w * self.SS, 3), np.float32)
        self.a = np.zeros((cam.h * self.SS, cam.w * self.SS), np.float32)

    def box(self, cx, cy, r):
        """Supersampled pixel centres around (cx, cy) +- r (frame pixels); None if off frame."""
        ss = self.SS
        x0, x1 = int(max(0, (cx - r) * ss)), int(min(self.cam.w * ss, (cx + r) * ss + 1))
        y0, y1 = int(max(0, (cy - r) * ss)), int(min(self.cam.h * ss, (cy + r) * ss + 1))
        if x1 <= x0 or y1 <= y0:
            return None
        j, i = np.mgrid[y0:y1, x0:x1].astype(np.float32)
        return (x0, x1, y0, y1), (i + 0.5) / ss, (j + 0.5) / ss

    def put(self, sl, rgb, a, weight=1.0):
        x0, x1, y0, y1 = sl
        aa = a * weight
        self.rgb[y0:y1, x0:x1] = self.rgb[y0:y1, x0:x1] * (1 - aa[..., None]) + rgb * aa[..., None]
        self.a[y0:y1, x0:x1] = self.a[y0:y1, x0:x1] * (1 - aa) + aa

    def down(self):
        ss = self.SS
        rgb = cv2.resize(self.rgb * self.a[..., None], (self.cam.w, self.cam.h), interpolation=cv2.INTER_AREA)
        a = cv2.resize(self.a, (self.cam.w, self.cam.h), interpolation=cv2.INTER_AREA)
        return rgb, a


def ellipsoid(cv, cam, E, centre, axes, frame_R, leaf_img=None, leaf_plane=None, blur=None):
    """Ray-trace an ellipsoid of water (semi-axes `axes` along the columns of frame_R): in at the
    near surface, out at the far one. leaf_plane=(p, n): a drop sitting on the leaf, cut by it;
    rays inside that reach the leaf see the leaf. blur: centres over the shutter."""
    centres = [centre] if blur is None else blur
    rmax = max(axes)
    pts = np.array(centres)
    px, py, d = cam.project(pts)
    if len(pts) > 1:  # enough samples over the shutter that no step shows: under a pixel apart
        travel = float(np.sum(np.hypot(np.diff(px), np.diff(py)))) * cv.SS
        k = int(np.clip(np.ceil(travel / 0.8) + 1, len(pts), 160))
        f = np.linspace(0, len(pts) - 1, k)
        pts = np.stack([np.interp(f, np.arange(len(pts)), pts[:, i]) for i in range(3)], 1)
        centres = list(pts)
        px, py, d = cam.project(pts)
    pr = rmax / d.min() * 1920 / (2 * S.HFOV_T) * cam.s
    bx = cv.box(float((px.min() + px.max()) / 2), float((py.min() + py.max()) / 2), float(max(px.max() - px.min(), py.max() - py.min()) / 2 + pr + 2))
    if bx is None:
        return
    sl, X, Y = bx
    D = cam.rays(X, Y)
    O = cam.o
    Rm = np.asarray(frame_R, float)
    ax = np.array(axes, float)
    inv = Rm.T / ax[:, None]  # world -> unit sphere
    rgb_sum = np.zeros(X.shape + (3,), np.float32)
    a_sum = np.zeros(X.shape, np.float32)
    for c in centres:
        o_ = (O - c) @ inv.T
        d_ = D @ inv.T
        A = np.sum(d_ * d_, -1)
        B = 2 * np.sum(d_ * o_, -1)
        disc = B * B - 4 * A * (o_ @ o_ - 1)
        hit = disc > 0
        if not hit.any():
            continue
        tt = (-B - np.sqrt(np.clip(disc, 0, None))) / (2 * A)
        P = O + D * tt[..., None]
        if leaf_plane is not None:
            hit &= np.sum((P - leaf_plane[0]) * leaf_plane[1], -1) > 0
        if not hit.any():
            continue
        Ph, Dh = P[hit], D[hit]
        nrm = lambda Q: _unit(((Q - c) @ Rm / ax**2) @ Rm.T)

        def exit_fn(t1, Ph=Ph):
            o2 = (Ph - c) @ inv.T
            d2 = t1 @ inv.T
            A2 = np.sum(d2 * d2, -1)
            B2 = 2 * np.sum(d2 * o2, -1)
            C2 = np.sum(o2 * o2, -1) - 1
            s_out = (-B2 + np.sqrt(np.clip(B2 * B2 - 4 * A2 * C2, 0, None))) / (2 * A2)
            Q = Ph + t1 * s_out[:, None]
            if leaf_plane is None:
                return Q, nrm(Q), None, None
            p0, nL = leaf_plane
            down = np.sum(t1 * nL, -1)
            s_leaf = np.where(down < -1e-6, np.sum((p0 - Ph) * nL, -1) / np.where(down < -1e-6, down, -1), np.inf)
            on = s_leaf < s_out
            return Q, nrm(Q), on, Ph + t1 * np.minimum(s_leaf, s_out)[:, None]

        col = np.zeros(X.shape + (3,), np.float32)
        col[hit] = surface_colour(Dh, nrm(Ph), exit_fn, E, cam, leaf_img, leaf_plane)
        rgb_sum += col * hit[..., None]
        a_sum += hit
    k = len(centres)
    rgb = rgb_sum / np.maximum(a_sum, 1e-6)[..., None]
    cv.put(sl, rgb, a_sum / k)


def pendant(cv, cam, E, contact, profile, leaf_img, scale=(1.0, 1.0), inner=None, neck=None):
    """The hanging drop: a body of revolution about the vertical through its contact, from the
    Young-Laplace profile (x radius, z height above the apex). Rays go in, cross it, and leave by
    the far side (found by stepping through it), so it holds the world upside down, as a drop does.
    Rays that leave through the top meet the leaf's tip, which the drop wraps."""
    x, z = profile
    sx, sy = scale
    ys = (z - z[-1]) * sy  # along the arc from the apex: 0 at the contact, negative below
    xs = x * sx
    if neck is not None:
        # the water climbs the tip above its contact ring as a meniscus that narrows into the
        # leaf (concave, as a fillet against a blade): a teardrop hanging off the tip, not a ball
        # with its top cut off
        hgt, r_top = neck
        k = np.linspace(0, 1, 24)[1:]
        r0 = xs[-1]
        ys = np.concatenate([ys, k * hgt])
        xs = np.concatenate([xs, r_top + (r0 - r_top) * (1 - k) ** 2])
    dx, dy = np.gradient(xs), np.gradient(ys)
    nn = np.hypot(dx, dy) + 1e-15
    nr_s, ny_s = dy / nn, -dx / nn  # outward normal in the (radius, height) plane
    ymin = float(ys.min())
    rmax = float(xs.max())
    rho = lambda Y: np.interp(Y, ys, xs, left=0, right=0)
    cpx, cpy, cd = cam.project(contact)
    ppm = 1920 / (2 * S.HFOV_T * cd) * cam.s
    bx = cv.box(float(cpx), float(cpy - (ymin + ys.max()) / 2 * ppm), float(max(rmax, (ys.max() - ymin) / 2) * ppm + 3))
    if bx is None:
        return
    sl, X, Y = bx
    D = cam.rays(X, Y)
    # local frame: origin at the contact, axes as the world's (x right, y up, z to the camera)
    Xm = (X - cpx) / ppm
    Ym = -(Y - cpy) / ppm
    r_ = rho(Ym)
    ytop = float(ys.max())
    inside = (np.abs(Xm) < r_) & (Ym <= ytop) & (Ym >= ymin)
    if not inside.any():
        return

    def normal(Q):
        r = np.maximum(np.hypot(Q[..., 0], Q[..., 2]), 1e-9)
        nr, ny = np.interp(Q[..., 1], ys, nr_s), np.interp(Q[..., 1], ys, ny_s)
        return _unit(np.stack([nr * Q[..., 0] / r, ny, nr * Q[..., 2] / r], -1))

    Xi, Yi = Xm[inside], Ym[inside]
    Zi = np.sqrt(np.clip(rho(Yi) ** 2 - Xi**2, 0, None))
    Pin = np.stack([Xi, Yi, Zi], -1)
    Di = D[inside]

    def inside_at(Q):
        return (np.hypot(Q[..., 0], Q[..., 2]) < rho(Q[..., 1])) & (Q[..., 1] <= ytop) & (Q[..., 1] >= ymin)

    def exit_fn(t1):
        span = 2.2 * max(rmax, -ymin)
        steps = np.linspace(0, span, 72)[1:]
        lo = np.zeros(len(t1))
        hi = np.full(len(t1), span)
        found = np.zeros(len(t1), bool)
        for s_ in steps:
            out = ~inside_at(Pin + t1 * s_) & ~found
            hi[out] = s_
            found |= out
        lo = np.maximum(hi - span / 71, 0)
        for _ in range(8):
            mid = (lo + hi) / 2
            ins = inside_at(Pin + t1 * mid[:, None])
            lo, hi = np.where(ins, mid, lo), np.where(ins, hi, mid)
        Q = Pin + t1 * hi[:, None]
        top = Q[:, 1] > ytop - 1e-6  # left through the top: into the leaf
        return Q, normal(Q), top, Q

    col = np.zeros(X.shape + (3,), np.float32)
    # positions in the local frame -> world for the leaf lookups
    shift = np.asarray(contact, float)

    class _CamShift:
        def project(self_, Q):
            return cam.project(Q + shift)

    col[inside] = surface_colour(Di, normal(Pin), exit_fn, E, _CamShift(), leaf_img)
    if inner is not None:
        # the leaf's tip runs down inside the drop: seen through the water, a little darker, with
        # the drop's own reflection over it
        rgb_l, a_l = inner
        xi, yi = X[inside].ravel(), Y[inside].ravel()
        al = remap_pts(a_l[..., None].repeat(3, -1).astype(np.float32), xi, yi)[:, 0]
        lp = remap_pts(rgb_l, xi, yi)
        cosi = np.clip(-np.sum(Di * normal(Pin), -1), 0, 1)
        Fr = _fresnel(cosi)[:, None]
        seen = Fr * E.look(_unit(Di + 2 * cosi[:, None] * normal(Pin))) + (1 - Fr) * lp * 0.8
        col[inside] = col[inside] * (1 - al[:, None]) + seen * al[:, None]
    cv.put(sl, col, inside.astype(np.float32))


# ---------------------------------------------------------------- the moving water, from the mechanics


RIVULET_U = (0.55, S.MERGE_U)  # the rivulet down the lower edge, from the top of the frame to the drop
RIVULET_V = -0.95
RIVULET_W = 0.00055  # its width (m) where it is thin; bulges run down it
RIVULET_H = 0.00009
BULGE_L = 0.0025  # bulge spacing (m): a whole number of them pass in one loop, so it loops
BULGE_C = 0.03  # m/s down the edge


def _lognormal_radii(rng, total, mean, sigma, lo, hi):
    out, vol = [], 0.0
    while vol < total and len(out) < 220:
        r = float(np.clip(mean * math.exp(rng.normal(0, sigma)), lo, hi))
        out.append(r)
        vol += 4 / 3 * math.pi * r**3
    return out


class Water:
    """Everything that moves as water, from the mechanics: the hanging drop (fed by the rivulet and
    the beads, wobbling as each joins, necking, letting go), the drops forming on the edge, the
    beads on their wet tracks, the rivulet, and each impact's splash."""

    def __init__(self, cam, mech, leaf):
        self.cam, self.mech, self.leaf = cam, mech, leaf
        fam = mech["fam"]
        self.vols = np.array([f[0] for f in fam])
        self.profiles = [W.resample_profile(f[1], f[2], 160) for f in fam]
        xc, zc = self.profiles[-1]
        self.crit = (xc, zc)
        self.necks = [S.neck_profile(xc, zc, k / 3) for k in (1, 2, 3)]
        mf = W.pendant_family(0.00045)  # drops hanging off the margin: the edge is ~0.9 mm thick in water
        self.m_vols = np.array([f[0] for f in mf])
        self.m_profiles = [W.resample_profile(f[1], f[2], 120) for f in mf]
        # drops resting on the leaf (as the build placed them)
        path_p = np.array([S.local(np.array(u), np.array(v)) for b in mech["strikes"] for u, v in b["path"]])
        r = np.random.default_rng(6401)
        self.resting = []
        for _ in range(400):
            if len(self.resting) >= 44:
                break
            u = float(r.uniform(0.2, 0.95))
            v = float(r.uniform(-0.85, 0.85))
            vol = (float(r.random()) ** 2.2) * 2.3e-9 + 0.03e-9
            Rr = W.cap_radius(vol, S.THETA)
            pl = S.local(np.array(u), np.array(v))
            if np.min(np.linalg.norm(path_p - pl, axis=1)) < Rr + 0.0015:
                continue
            if np.linalg.norm(pl - S.local(np.array(S.TIP_U), np.array(0.0))) < 0.0055:
                continue
            if v < -0.8:  # the rivulet's track
                continue
            self.resting.append((u, v, vol))
        # the rivulet: sample points along the lower edge, by arc length
        us = np.linspace(*RIVULET_U, 600)
        P = S.local(us, np.full_like(us, RIVULET_V))
        sarc = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(P, axis=0), axis=1))])
        step = 0.00028
        self.riv = [(float(np.interp(sk, sarc, us)), float(sk)) for sk in np.arange(0, sarc[-1], step)]
        self.riv_len = float(sarc[-1])
        # each impact's splash (raindrops and canopy drips; not the drops forming on the edge)
        self.splash = []
        for i, b in enumerate(mech["strikes"]):
            if b["margin"]:
                continue
            rng = np.random.default_rng(17 + i)
            D = 2 * b["r"]
            We = W.RHO * b["speed"] ** 2 * D / W.GAMMA
            beta = min(0.9 * We**0.25, 5.5)  # how far the sheet spreads, in drop radii
            t_max = 2.0 * D / b["speed"]  # it spreads in about this long
            out = (1 - S.SPLASH_KEEP) * b["v_rain"]
            radii = _lognormal_radii(rng, out, 0.00011 * (D / 0.0017), 0.45, 0.00004, 0.0003)
            n, p = b["n_imp"], b["p_imp"]
            down = S.DOWN - S.DOWN.dot(n) * n
            down /= np.linalg.norm(down)
            side = np.cross(n, down)
            drops = []
            for rr in radii:
                while True:  # thrown out mostly downhill: the drop arrived with momentum that way
                    phi = rng.uniform(-math.pi, math.pi)
                    if rng.random() < (1 + 0.8 * math.cos(phi)) / 1.8:
                        break
                el = math.radians(rng.uniform(8, 35))
                U = b["speed"] * rng.uniform(0.35, 1.0)
                dirn = math.cos(el) * (math.cos(phi) * down + math.sin(phi) * side) + math.sin(el) * n
                tau0 = rng.uniform(0.3, 1.2) * t_max
                p0 = p + (math.cos(phi) * down + math.sin(phi) * side) * b["r"] * beta * 0.8 + n * rr
                drops.append((tau0, p0, U * dirn, rr))
            self.splash.append(dict(b=b, beta=beta, t_max=t_max, drops=drops))

    def surf(self, u, v, R):
        """Point, normal (camera side), downhill and across on the leaf as it hangs now."""
        _, n0, _, _ = S.frame_at(u, v)
        P = S.H + R @ S.local(np.array(u), np.array(v))
        n = R @ (S.R0.T @ n0)
        if n[2] < 0:
            n = -n
        down = S.DOWN - S.DOWN.dot(n) * n
        down = down / (np.linalg.norm(down) + 1e-12)
        return P, n, down, np.cross(n, down)

    def hang(self, t):
        return S.H + self.leaf.R(t) @ S.local(np.array(S.TIP_U), np.array(0.0))

    def profile(self, t):
        m = self.mech
        t = t % S.LOOP_P
        if m["t_c"] <= t < m["t_b"]:
            x = (t - m["t_c"]) / (m["t_b"] - m["t_c"]) * 3
            stages = [self.crit] + self.necks
            i = min(int(x), 2)
            f = x - i
            a, b = stages[i], stages[i + 1]
            return a[0] * (1 - f) + b[0] * f, a[1] * (1 - f) + b[1] * f
        return self._interp(m["pendant_v"](t), self.vols, self.profiles)

    @staticmethod
    def _interp(vol, vols, profiles):
        if vol <= vols[0]:  # smaller than the smallest hanging shape: that shape, scaled down
            k = (vol / vols[0]) ** (1 / 3)
            return profiles[0][0] * k, profiles[0][1] * k
        x = float(np.clip(np.interp(vol, vols, np.arange(len(vols))), 0, len(vols) - 1))
        i = min(int(x), len(vols) - 2)
        f = x - i
        a, b = profiles[i], profiles[i + 1]
        return a[0] * (1 - f) + b[0] * f, a[1] * (1 - f) + b[1] * f

    def draw(self, t, cv, E, leaf_img, leaf_a):
        cam, m = self.cam, self.mech
        R = self.leaf.R(t)
        tl = t % S.LOOP_P
        sh = S.SHUTTER / S.FPSP
        shutter = [t + sh * k / 3 for k in range(4)]

        def cap(u, v, axes, lift=0.0, shift=0.0):
            P, n, down, side = self.surf(u, v, R)
            c = P + n * lift + down * shift
            ellipsoid(cv, cam, E, c, axes, np.stack([down, side, n], 1), leaf_img=leaf_img, leaf_plane=(P, n))

        def bead(u, v, vol, stretch=1.0):
            Rc = W.cap_radius(vol, S.THETA)
            cap(u, v, (Rc * stretch, Rc / math.sqrt(stretch), Rc), lift=-Rc * math.cos(S.THETA))

        for u, v, vol in self.resting:
            bead(u, v, vol)
        # the rivulet down the lower edge, bulges running down it
        for u, sk in self.riv:
            ph = (sk / BULGE_L - BULGE_C * tl / BULGE_L) % 1.0
            bulge = math.exp(-((ph - 0.5) / 0.16) ** 2)
            w = RIVULET_W * (1 + 0.9 * bulge)
            h = RIVULET_H * (1 + 1.6 * bulge)
            cap(u, RIVULET_V, (0.00022, w / 2, h))
        # impacts: the drop arriving, its sheet spreading and pulling back, its droplets
        for sp in self.splash:
            b = sp["b"]
            dt = b["t_imp"] - tl
            if 0 < dt < 3 / S.FPSP:
                cs = [b["p_imp"] - S.DOWN * b["speed"] * (b["t_imp"] - ts_) + b["n_imp"] * b["r"] for ts_ in shutter if ts_ < b["t_imp"]]
                if cs:
                    ellipsoid(cv, cam, E, cs[0], (b["r"],) * 3, np.eye(3), blur=cs)
            tau = (tl + sh / 2 - b["t_imp"]) % S.LOOP_P
            t_rec = 0.008
            if tau < t_rec:
                u0, v0 = b["path"][0]
                rb = W.cap_radius(b["v"], S.THETA)
                if tau < sp["t_max"]:
                    Rs = b["r"] * sp["beta"] * math.sqrt(tau / sp["t_max"])
                else:
                    Rs = rb + (b["r"] * sp["beta"] - rb) * (1 - (tau - sp["t_max"]) / (t_rec - sp["t_max"])) ** 2
                Rs = max(Rs, 0.3 * b["r"])
                h = max(1.6 * b["v"] / (math.pi * Rs * Rs), 0.00005)
                cap(u0, v0, (Rs * 1.25, Rs, min(h, Rs)), shift=0.25 * Rs)
            for tau0, p0, vel, rr in sp["drops"]:
                cs = []
                for ts_ in shutter:
                    tt = (ts_ - b["t_imp"]) % S.LOOP_P - tau0
                    if 0 <= tt < 24 / S.FPSP:
                        q = p0 + vel * tt + 0.5 * tt * tt * W.G * S.DOWN
                        if (q - b["p_imp"]) @ b["n_imp"] > 0 and np.linalg.norm(q - b["p_imp"]) < 0.05:
                            cs.append(q)
                if cs:
                    ellipsoid(cv, cam, E, cs[0], (rr,) * 3, np.eye(3), blur=cs if len(cs) > 1 else None)
        # beads on their wet tracks; drops forming on the edge, then running down it
        for b in m["strikes"]:
            if b["margin"]:
                since_g = (tl - (b["t_imp"] - b["grow"])) % S.LOOP_P
                if since_g < b["grow"]:
                    vol = b["v"] * (since_g / b["grow"]) ** 1.1
                    P, n, down, side = self.surf(*b["path"][0], R)
                    prof = self._interp(vol, self.m_vols, self.m_profiles)
                    pendant(cv, cam, E, P, prof, leaf_img)
            s_ = m["bead_s"](b, tl)
            if s_ is not None and not (not b["margin"] and (tl - b["t_imp"]) % S.LOOP_P < 0.008):
                k = min(int(np.searchsorted(b["s_at"], s_)), len(b["path"]) - 1)
                u, v = b["path"][k]
                spd = float(np.interp(tl - b["t_imp"] + 0.02, b["ts"], b["ss"]) - np.interp(tl - b["t_imp"], b["ts"], b["ss"])) / 0.02
                bead(u, v, b["v"], 1 + min(spd / 0.05, 1) * 0.25)
        # the hanging drop: wobbling as each bead joins it, ringing back after it lets go
        contact = self.hang(t)
        sx, sy = 1.0, 1.0
        vol_now = m["pendant_v"](tl)
        for b in m["strikes"]:
            sm = (tl - b["t_merge"]) % S.LOOP_P
            if sm < 0.1:
                a = 0.6 * b["v"] / vol_now * math.exp(-sm / 0.03) * math.cos(2 * math.pi * 45 * sm)
                sx, sy = sx * (1 - a / 2), sy * (1 + a)
        since = (tl - m["t_b"]) % S.LOOP_P
        rings = [(1.12, 0.74), (0.93, 1.12), (1.04, 0.95), (0.99, 1.02), (1, 1)]
        if since < 5 / S.FPSP:
            k = since * S.FPSP
            i = int(k)
            a_, b_ = ((1, 1) if i == 0 else rings[i - 1]), rings[min(i, 4)]
            f = k - i
            sx, sy = sx * (a_[0] * (1 - f) + b_[0] * f), sy * (a_[1] * (1 - f) + b_[1] * f)
        pendant(cv, cam, E, contact, self.profile(t), leaf_img, (sx, sy), inner=(leaf_img, leaf_a), neck=(0.0016, 0.00025))
        # the drop that fell, and its satellite
        if since < 16 / S.FPSP:
            xc, zc = self.crit
            end = S.neck_profile(xc, zc, 1.0)
            r_fall = (3 * m["v_fall"] / (4 * math.pi)) ** (1 / 3)
            tb = m["t_b"]
            hb = self.hang(tb)
            apex_y = end[1][0] - zc[-1]
            p0 = hb + np.array([0, apex_y + r_fall * 1.15, 0])
            v_tip = (self.hang(tb + 0.005) - self.hang(tb - 0.005)) / 0.01
            v0 = v_tip + S.DOWN * S.NECK_A * m["neck"]
            cs = [p0 + v0 * tt + 0.5 * tt * tt * W.G * S.DOWN for tt in ((ts_ - tb) % S.LOOP_P for ts_ in shutter) if tt < 16 / S.FPSP]
            e = 0.28 * math.exp(-since * 40) * math.cos(2 * math.pi * 62 * since)
            if cs:
                ellipsoid(cv, cam, E, cs[0], (r_fall / math.sqrt(1 + e), r_fall * (1 + e), r_fall / math.sqrt(1 + e)), np.eye(3), blur=cs)
            neck_y = float(np.interp(0.55, (end[1] - end[1][0]) / (end[1][-1] - end[1][0]), end[1])) - zc[-1]
            s0 = hb + np.array([0, neck_y, 0])
            vs = v_tip + S.DOWN * 0.6 * S.NECK_A * m["neck"]
            cs = [s0 + vs * tt + 0.5 * tt * tt * W.G * S.DOWN for tt in ((ts_ - tb) % S.LOOP_P for ts_ in shutter) if tt < 16 / S.FPSP]
            if cs:
                ellipsoid(cv, cam, E, cs[0], (0.0003,) * 3, np.eye(3), blur=cs)


# ---------------------------------------------------------------- rain


def rain_layer(cam, mech, t):
    """Raindrops 2.5-6 m back, at the rate the leaf's catch sets, as streaks over the shutter, glowing
    by the moon behind them; then the lens's disc. It loops: drops fall through a column that
    repeats, so each is where it began one loop later."""
    rate = mech["rain_rate"]
    r_drop = (mech["rain_drop"] * 3 / (4 * math.pi)) ** (1 / 3)
    lo = 4  # drawn at a quarter of the frame: the lens blur is ~100 px
    w, h = cam.w // lo, cam.h // lo
    img = np.zeros((h, w), np.float32)
    o = cam.o
    near, far = S.CAM_Z + S.RAIN_NEAR, S.CAM_Z + S.RAIN_FAR
    k = 8
    Ly = S.RAIN_V * S.LOOP_P / k  # the column repeats every Ly: one loop is k falls through it
    rng = np.random.default_rng(1009)
    zs_edges = np.linspace(near, far, 12)
    for z0, z1 in zip(zs_edges[:-1], zs_edges[1:]):
        hw = z1 * S.HFOV_T * 1.1
        vol = 2 * hw * Ly * (z1 - z0)
        n = rng.poisson(rate / S.RAIN_V * vol)
        X = rng.uniform(-hw, hw, n)
        Z = rng.uniform(z0, z1, n)
        Y0 = rng.uniform(0, Ly, n)
        size = r_drop * (1 - 0.2 * rng.random(n))
        y = o[1] + Ly / 2 - ((Y0 + S.RAIN_V * t) % Ly)
        y_end = y - S.RAIN_V * S.SHUTTER / S.FPSP
        P0 = np.stack([o[0] + X, y, o[2] - Z], 1)
        P1 = np.stack([o[0] + X, y_end, o[2] - Z], 1)
        x0, y0p, d0 = cam.project(P0)
        x1, y1p, _ = cam.project(P1)
        dirv = (P0 + P1) / 2 - o
        dirv /= np.linalg.norm(dirv, axis=1, keepdims=True)
        lobe = S.RAIN_BASE + (1 - S.RAIN_BASE) * np.exp((dirv @ MD - 1) / (0.5 * 0.14**2))
        ppm = 1920 / (2 * S.HFOV_T * d0) * cam.s
        area = (2 * size * ppm) * (np.hypot(x1 - x0, y1p - y0p) + 2 * size * ppm)  # px^2 at this resolution
        energy = lobe * area / (lo * lo)
        steps = 8
        for s in range(steps):
            f = (s + 0.5) / steps
            xs = (x0 + (x1 - x0) * f) / lo
            ys = (y0p + (y1p - y0p) * f) / lo
            ok = (xs >= 0) & (xs < w - 1) & (ys >= 0) & (ys < h - 1)
            xi, yi = np.floor(xs[ok]).astype(int), np.floor(ys[ok]).astype(int)
            fx, fy = xs[ok] - xi, ys[ok] - yi
            e = energy[ok] / steps
            np.add.at(img, (yi, xi), e * (1 - fx) * (1 - fy))
            np.add.at(img, (yi, xi + 1), e * fx * (1 - fy))
            np.add.at(img, (yi + 1, xi), e * (1 - fx) * fy)
            np.add.at(img, (yi + 1, xi + 1), e * fx * fy)
    img = cv2.resize(img, (cam.w, cam.h), interpolation=cv2.INTER_LINEAR)
    dia = float(cam.coc((near + far) / 2))
    blurred = disc_blur(img, dia)
    return blurred[..., None] * np.array([0.82, 0.88, 1.0], np.float32)


# ---------------------------------------------------------------- the frame


def depth_of_field(rgb, a, depth, cam):
    """The leaf's own depth of field: a stack of disc blurs, picked per pixel by its blur."""
    coc = np.where(a > 0.01, cam.coc(np.maximum(depth, 1e-3)), 0).astype(np.float32)
    coc = cv2.dilate(coc, np.ones((5, 5), np.uint8))
    levels = [0, 1.5, 3, 5, 8, 12]
    pm = np.concatenate([rgb, a[..., None]], -1)
    stack = [disc_blur(pm, L) if L else pm for L in levels]
    idx = np.clip(np.interp(coc, levels, np.arange(len(levels))), 0, len(levels) - 1)
    i0 = np.floor(idx).astype(int)
    f = (idx - i0)[..., None]
    i1 = np.minimum(i0 + 1, len(levels) - 1)
    st = np.stack(stack, 0)
    yy, xx = np.mgrid[0 : a.shape[0], 0 : a.shape[1]]
    out = st[i0, yy, xx] * (1 - f) + st[i1, yy, xx] * f
    return out[..., :3], out[..., 3]


class Shot:
    def __init__(self, scale=1.0):
        t0 = time.time()
        self.mech = S.mechanics()
        self.cam = Cam(scale, self.mech)
        cam = self.cam
        far_key = cache_key(far_plate, sky, perlin3, noise_fac, cam.o, MD, CLOUD_OFFSET, CLOUD_BAND, KEEP_CLEAR, S.MOON_DEG, S.MOON_STRENGTH)
        tag = f"{cam.w}x{cam.h}_{far_key}"
        back_tag = f"{tag}_{cache_key(tree_parts, tree_layers, leaf_radiance, disc_blur, BRANCHES, cam.K, cam.focus)}"
        CACHE.mkdir(parents=True, exist_ok=True)
        f = CACHE / f"far_{tag}.npy"
        if not f.exists():
            np.save(f, far_plate(self.cam))
        self.plate = np.load(f)
        f2 = CACHE / f"back_{back_tag}.npz"
        if not f2.exists():
            far_blur = disc_blur(self.plate, float(self.cam.K * self.cam.s))
            layers = tree_layers(self.cam)
            np.savez_compressed(f2, far=far_blur, **{f"l{i}": L for i, (_, L) in enumerate(layers)})
        z = np.load(f2)
        self.far_blur = z["far"]
        self.tree = [z[k] for k in sorted((k for k in z.files if k.startswith("l")), key=lambda s: int(s[1:]))]
        self.env = Env(self.cam)
        self.leaf = Leaf(self.cam, self.mech)
        self.water = Water(self.cam, self.mech, self.leaf)
        print(f"set up in {time.time() - t0:.1f}s", flush=True)

    def frame(self, fi):
        t = fi / S.FPSP
        cam = self.cam
        img = self.far_blur.copy()
        # the trunk is the first tree layer (farthest); rain falls in front of it, behind the limbs
        layers = self.tree
        img = img * (1 - layers[0][..., 3:]) + layers[0][..., :3]
        img = img + RAIN_GAIN * rain_layer(cam, self.mech, t)
        for L in layers[1:]:
            img = img * (1 - L[..., 3:]) + L[..., :3]
        # the leaf and its water, in focus
        lrgb, la, ld = self.leaf.shade(t)
        leaf_img = lrgb / np.maximum(la, 1e-6)[..., None]
        cv = Canvas(cam)
        self.water.draw(t, cv, self.env, np.where(la[..., None] > 0.5, leaf_img, img).astype(np.float32), la.astype(np.float32))
        wrgb, wa = cv.down()
        rgb = lrgb * (1 - wa[..., None]) + wrgb
        a = la * (1 - wa) + wa
        dep = np.where(wa > 0.01, np.where(la > 0.01, ld, cam.focus), ld)
        rgb, a = depth_of_field(rgb, a, dep, cam)
        img = img * (1 - a[..., None]) + rgb
        return img.astype(np.float32)


def write_exr(path, img):
    import OpenEXR

    path.parent.mkdir(parents=True, exist_ok=True)
    hdr = {"compression": OpenEXR.ZIP_COMPRESSION, "type": OpenEXR.scanlineimage}
    OpenEXR.File(hdr, {"RGB": img.astype(np.float32)}).write(str(path))


def main(argv):
    ap = argparse.ArgumentParser()
    ap.add_argument("--still", help="a frame, or several: 11,12,130")
    ap.add_argument("--frames")
    ap.add_argument("--scale", type=float, default=1.0)
    ap.add_argument("--out-dir")
    a = ap.parse_args(argv)
    shot = Shot(a.scale)
    if a.still is not None:
        from . import photocraft as P

        for fi in map(int, a.still.split(",")):
            t0 = time.time()
            img = shot.frame(fi)
            raw = SHOT / "raw" / f"f{fi:04d}.exr"
            write_exr(raw, img)
            dst = SHOT / f"still_{fi:04d}.png"
            P.develop(fi, force=True, raw=raw.parent, dst=dst, width=shot.cam.w)
            print(f"frame {fi} in {time.time() - t0:.1f}s -> {dst}", flush=True)
    if a.frames:
        a0, a1 = map(int, a.frames.split(":"))
        out = Path(a.out_dir) if a.out_dir else RAW
        for fi in range(a0, a1):
            t0 = time.time()
            write_exr(out / f"f{fi:04d}.exr", shot.frame(fi))
            print(f"frame {fi} in {time.time() - t0:.1f}s", flush=True)


if __name__ == "__main__":
    main(sys.argv[1:])
