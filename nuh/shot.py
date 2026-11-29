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

RAIN_GAIN = 2.0  # how strongly the rain reads: as in the stills already approved for calm (with the
# energy counted right; the old count grew with streak length, and this gain absorbs exactly that)
N_WATER = 1.333
SKY_A = np.array([0.0025, 0.0045, 0.012], np.float32)  # night sky away from the moon
SKY_B = np.array([0.03, 0.045, 0.08], np.float32)  # toward it
MOON_COL = np.array([0.78, 0.86, 1.0], np.float32)  # moonlight's colour
DECK = np.array([0.035, 0.04, 0.052], np.float32)  # the overcast deck's radiance away from the moon (moonlit cloud, night)
GLINT_SIGMA = math.radians(0.6)  # a little wider than the moon (0.5 deg), so supersampled pixels catch it
# the moon's glint in a drop: toned down from the true moon (which clips every drop to a white
# sprite) to stay the brightest thing in a drop while keeping its fall-off
MOON_GLINT = 0.3 * S.MOONLIGHT / (2 * math.pi * GLINT_SIGMA**2)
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
# the key: 1/3840 s at f/22 cannot be exposed by the moon alone, so (as night rain macro is shot) a
# small softbox camera-left and above, dim and cool to match the moon, lights the water: it is what
# the beads and sheets catch; the leaf, waxy and dark, takes little of it
KEY_DIR = np.array([-0.55, 0.55, 0.63]) / np.linalg.norm([-0.55, 0.55, 0.63])
KEY_SIGMA = math.radians(6.0)  # the softbox, ~14 degrees across from the leaf
KEY_E = 0.3  # its irradiance at the leaf (the moon's units): a quarter of the moon's
KEY_RAD = KEY_E / (2 * math.pi * KEY_SIGMA**2)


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


def far_plate(cam, k=1.0, moon=True):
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
    m = (disc > 0) & moon  # (a drop sees the true moon, a half-degree glint, not the enlarged face)
    th = b[m] - np.sqrt(disc[m])
    P = d[m] * th[:, None] - C  # moon-centred, metres
    ca, sa = math.cos(0.4), math.sin(0.4)
    P = P @ np.array([[ca, 0, -sa], [0, 1, 0], [sa, 0, ca]], np.float32).T
    big = noise_fac(P, 1.1 / rm, 3, 0.5, seed=13)  # (of 18 seeds) one large irregular sea to the upper left, highlands below, as the near side: no pair to read as eyes, no bright shape to read as a heart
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
    # the clouds part over the moon: its whole limb clear against the night, so it reads as the
    # moon (veiled, its outline was lost in the cloud it lights), a thin wisp still across its lower part
    th_m = np.arccos(np.clip(d @ MD, -1, 1))
    r_moon = math.radians(S.MOON_DEG / 2)
    over = smoothstep(r_moon * 1.12, r_moon * 0.95, th_m)
    dens = dens * (1 - 0.85 * over)
    # overhead it is overcast (it is raining): the deck closes above the frame's top, where only the
    # drops see it, holding it inverted in their lower halves
    dens = np.maximum(dens, 0.85 * smoothstep(0.08, 0.3, d[..., 1]) * (0.75 + 0.25 * nz))
    mxy = hit0[:2] / np.array([w_, h_])
    # moonlight lights the whole cloud deck: brightest near the moon (forward scattering) and falling
    # off over tens of degrees, not a few. (A drop sees far more sky than the lens; dark clouds
    # beyond a small halo made every drop a black pearl.)
    rr_ = np.hypot(ox - mxy[0], oy - mxy[1]) * w_
    glow = 0.45 / (1 + (rr_ / 50.0) ** 2) + 0.55 / (1 + (rr_ / 8.0) ** 2)
    lit = np.clip((dens * (1 - dens) * 5 + 0.3) * glow, 0, 1)
    lo_c, hi_c = np.array([0.006, 0.008, 0.013], np.float32), np.array([0.085, 0.095, 0.125], np.float32)  # moonlit cloud, night-dim: well under the moon, so the disc reads as the brightest thing
    col = lo_c + (hi_c - lo_c) * lit[..., None]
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

    K = 8.0

    def __init__(self, cam, plate=None, blurred=None):
        self.cam = cam
        self.plate, self.blurred = plate, blurred  # the frame's own field, sharp and as the lens blurs it
        # the world as the frame shows it, moon and all: a drop in front of the moon refracts that
        # moon, inverted, into its lower part (with a moonless sky the drops read darker than what
        # hung behind them). The true moon's point glint is then left out of the refracted rays.
        f = CACHE / f"env_moon_{cam.w}x{cam.h}_{cache_key(far_plate, sky, perlin3, noise_fac, cam.o, MD, CLOUD_OFFSET, CLOUD_BAND, KEEP_CLEAR, S.MOON_DEG, S.MOON_STRENGTH, self.K)}.npy"
        if not f.exists():
            np.save(f, far_plate(cam, self.K, moon=True))
        self.img = np.load(f)

    def look(self, d, sharp=1.0, glint=True):
        """sharp: 1 where the water bends the ray enough to form its own image of the world (a ball
        lens: the world sharp, inverted); 0 where it barely bends it (a thin film: what is behind
        is still at its own distance, blurred by the lens like the rest of the background)."""
        out = sky(d).astype(np.float32)
        # it is raining: the sky is an overcast deck, moonlit from above, luminous in every direction
        # above the horizon, behind the camera as much as in front (only the frame's own field holds
        # the brighter clouds near the moon, sampled below). A drop on the leaf reflects it: a soft
        # bright band on its upper side, the dark ground in its lower rim.
        deck = DECK * (0.55 + 0.45 * smoothstep(0.0, 0.6, d[..., 1]))[..., None]
        out = np.maximum(out, deck * smoothstep(0.0, 0.08, d[..., 1])[..., None])
        below = smoothstep(0.0, -0.05, d[..., 1])[..., None]
        out = out * (1 - below) + np.array([0.004, 0.005, 0.008], np.float32) * below
        cam, k = self.cam, self.K
        z = np.where(d[..., 2] < -1e-6, -d[..., 2], 1e-6)
        px = (960 + d[..., 0] / z / (S.HFOV_T * k) * 960) * cam.s
        py = (540 - d[..., 1] / z / (S.VFOV_T * k) * 540) * cam.s
        inside = (d[..., 2] < -0.05) & (px >= 0) & (px < cam.w - 1) & (py >= 0) & (py < cam.h - 1)
        if inside.any():
            out[inside] = remap_pts(self.img, px[inside], py[inside])
        if self.plate is not None:  # inside the frame's own field, its own resolution
            fx = (960 + d[..., 0] / z / S.HFOV_T * 960) * cam.s
            fy = (540 - d[..., 1] / z / S.VFOV_T * 540) * cam.s
            infr = (d[..., 2] < -0.05) & (fx >= 0) & (fx < cam.w - 1) & (fy >= 0) & (fy < cam.h - 1)
            if infr.any():
                sp = remap_pts(self.plate, fx[infr], fy[infr])
                bl = remap_pts(self.blurred, fx[infr], fy[infr])
                w_ = np.broadcast_to(np.asarray(sharp, np.float32), d.shape[:-1])[infr][..., None]
                out[infr] = sp * w_ + bl * (1 - w_)
        # the moon as it really is: half a degree across and thousands of times brighter than the
        # clouds it lights (the moon drawn in the sky is wider and dimmed so its face doesn't clip).
        # A drop images it as a sharp glint. Its irradiance spread over a lobe a little wider than
        # the moon, so the supersampled pixels catch it.
        thk = np.arccos(np.clip(d @ KEY_DIR, -1, 1))
        out += (KEY_RAD * np.exp(-0.5 * (thk / KEY_SIGMA) ** 2))[..., None].astype(np.float32) * MOON_COL
        if not glint:
            return out
        th = np.arccos(np.clip(d @ MD, -1, 1))
        out += (MOON_GLINT * np.exp(-0.5 * (th / GLINT_SIGMA) ** 2))[..., None] * MOON_COL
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
    bark = np.array([0.03, 0.028, 0.018]) * (SKY_A * 3 + S.MOONLIGHT * 0.6 * MOON_COL / math.pi) + DECK * 0.05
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
        cv2.polylines(wet, [to_px([(u, -0.95) for u in np.linspace(0.5, 1, 80)])], False, 1.0, 16, cv2.LINE_AA)
        self.tex["wet"] = cv2.GaussianBlur(wet, (0, 0), 3)  # the edge the rivulet runs down: always wet
        self.to_px = to_px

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

    def wet_at(self, t):
        """The leaf's wetness at t: the rivulet's edge, and each bead's track, wet where it has
        passed and drying over about a second (real time). Periodic: what passed late last loop is
        still drying at the start of this one."""
        nv_, nu_ = self.tex["height"].shape
        wet = np.zeros((nv_, nu_), np.float32)
        tl = t % S.LOOP_P
        for b in self.mech["strikes"]:
            pth = np.array(b["path"])
            s_pts = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(b["P"], axis=0), axis=1))])
            t_pass = b["t_imp"] + np.interp(s_pts, b["ss"], b["ts"], right=np.inf)
            age = (tl - t_pass) % S.LOOP_P
            w = np.where(np.isfinite(t_pass), np.exp(-age / 1.0), 0.0)
            px = self.to_px(pth)
            for k in range(0, len(px) - 1, 2):
                if w[k] > 0.03:
                    cv2.line(wet, tuple(px[k]), tuple(px[min(k + 2, len(px) - 1)]), float(w[k]), 9, cv2.LINE_AA)
        return np.maximum(self.tex["wet"], cv2.GaussianBlur(wet, (0, 0), 3))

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
        wet = smp(self.wet_at(t))[:, 0]
        front = front * (1 - 0.45 * wet)[:, None]  # wet: darker, the film filling the surface's scatter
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
        face = face + front / math.pi * (KEY_E * MOON_COL) * np.clip(n @ KEY_DIR.astype(np.float32), 0, None)[:, None]  # the key, on the dark face
        # the sky in the cuticle: where the leaf turns edge-on (its curled margin) the fine relief's
        # normals swing through grazing every frame and drew a glitter of specks; there the sheen
        # follows the leaf's shape, as a waxy surface seen that glancingly does
        cosg0 = np.clip(np.sum(n_geo * view, 1), 0, 1)
        gw = smoothstep(0.45, 0.15, cosg0)[:, None]
        nr = _unit(n * (1 - gw) + n_geo * gw)
        cosr = np.clip(np.sum(nr * view, 1), 0, 1)
        F = 0.04 + 0.96 * (1 - cosr) ** 5
        r = 2 * cosr[:, None] * nr - view
        spec = F[:, None] * sky(r)
        cosv = np.clip(np.sum(n * view, 1), 0, 1)
        # the moon in the wet cuticle (coat, roughness 0.13, GGX): only where the leaf turns toward
        # it, along the curled margin, which is where it glints
        hv_ = view + MD.astype(np.float32)
        hv_ /= np.linalg.norm(hv_, axis=1, keepdims=True)
        wsm = np.ones_like(wet)[:, None]  # the moon glints off the leaf's shape; its fine relief made speckle that churned frame to frame  # the glint sees the leaf's shape more than its fine relief; water fills the relief entirely
        ns = n * (1 - wsm) + n_geo * wsm
        ns /= np.linalg.norm(ns, axis=1, keepdims=True)
        nh = np.clip(np.sum(ns * hv_, 1), 0, 1)
        al = 0.2**2
        Dg = al * al / (math.pi * (nh * nh * (al * al - 1) + 1) ** 2)
        # (its geometry from the leaf's shape too: the relief's cosines, near zero at the margin,
        # divided the lobe by noise and drew specks that churned frame to frame)
        cosg = np.clip(np.sum(n_geo * view, 1), 0, 1)
        nlp = np.clip(n_geo @ MD.astype(np.float32), 0, None)
        Fh = 0.04 + 0.96 * (1 - np.clip(np.sum(view * hv_, 1), 0, 1)) ** 5
        spec = spec + (Fh * Dg * nlp / (4 * np.maximum(cosg, 0.05)))[:, None] * E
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


def _out_of_water(t1, Q, n2, E, cam, leaf_img, leaf_plane, D=None, glint=True):
    """A ray inside the water reaching its surface at Q (outward normal n2): it leaves, refracted,
    and sees the world, or the leaf if it heads into it; or it is reflected back inside (total
    internal reflection), and is taken as mostly lost."""
    t2, ok = _refract(t1, -n2, N_WATER)
    t2 = _unit(t2)
    # how much the water bent the ray: past a few degrees it forms its own sharp image of the world
    sharp = 1.0 if D is None else smoothstep(math.radians(1.5), math.radians(8.0), np.arccos(np.clip(np.sum(t2 * D, -1), -1, 1)))
    col = E.look(t2, sharp, glint=glint)
    if leaf_plane is not None:
        p0, nL = leaf_plane
        into = np.sum(t2 * nL, -1) < -1e-3
        if into.any():
            s_ = np.sum((p0 - Q[into]) * nL, -1) / np.sum(t2[into] * nL, -1)
            col[into] = _leaf_at(Q[into] + t2[into] * np.clip(s_, 0, 0.01)[..., None], cam, leaf_img)
    tir = E.look(_unit(t1 - 2 * np.sum(t1 * n2, -1, keepdims=True) * n2), glint=glint) * 0.45
    return np.where(ok[..., None], col, tir)


def surface_colour(D, n, exit_fn, E, cam, leaf_img=None, leaf_plane=None, glint=True, glint_tr=True):
    """Radiance seen along D where it enters water with outward normal n: Fresnel reflection of the
    world, plus what the refracted ray finds: the leaf under the water, or the world through the
    far surface. exit_fn(t1) -> (Q, n2, on_leaf, Q_leaf)."""
    cosi = np.clip(-np.sum(D * n, -1), 0, 1)
    F = _fresnel(cosi)[..., None]
    refl = E.look(_unit(D + 2 * cosi[..., None] * n), glint=glint)
    t1, _ = _refract(D, n, 1 / N_WATER)
    t1 = _unit(t1)
    Q, n2, on_leaf, QL = exit_fn(t1)
    tr = _out_of_water(t1, Q, n2, E, cam, leaf_img, leaf_plane, D, glint=glint_tr)
    if on_leaf is not None and on_leaf.any():
        # the leaf under the cap: the cap is a lens over a backlit, translucent leaf and gathers its
        # light (as bright as the Cycles stills show it); toward the rim the ray meets the leaf at a
        # glancing angle far from where it entered, and sees it darker
        if leaf_plane is not None:
            # water over the leaf: the leaf magnified, not brightened; toward the rim a ray meets the
            # leaf ever more glancingly and far from where it entered, and sees it darker (the cap's
            # dark ring), relative to the bead's own view angle
            glance = np.clip(-np.sum(t1[on_leaf] * leaf_plane[1], -1), 0, 1)
            cosv = np.clip(np.abs(np.sum(D[on_leaf] * leaf_plane[1], -1)), 0.15, 1)
            fac = 0.45 + 0.85 * np.clip(glance / cosv, 0, 1) ** 2  # centre: the leaf magnified, a little brighter; rim: dark ring
        else:
            fac = np.full(int(on_leaf.sum()), 0.85)
        tr[on_leaf] = _leaf_at(QL[on_leaf], cam, leaf_img) * fac[..., None]
    return F * refl + (1 - F) * tr


def film_strip(cv, cam, E, pts, nrms, widths, heights, leaf_img, leaf_a):
    """A rivulet: one continuous strip of water lying on the leaf along the centreline `pts` (leaf
    normals `nrms`), its cross-section a parabola of width w and height h at each point. Its surface
    is smooth along its length, so its glint and its sky band run as unbroken lines (a chain of
    overlapping caps drew a row of glinting dots). Thin: under it the ray finds the leaf a film's
    depth below, displaced by the refraction; past the leaf's edge, where the water wraps over it,
    it looks through the lip at the sky behind, bent."""
    pix = 1920 / (2 * S.HFOV_T) * cam.s
    for i in range(len(pts) - 1):
        P0, P1, n = pts[i], pts[i + 1], nrms[i]
        tang = P1 - P0
        tang = tang - (tang @ n) * n
        L = float(np.linalg.norm(tang))
        if L < 1e-9:
            continue
        tang /= L
        across = np.cross(n, tang)
        w, h = widths[i], heights[i]
        mid = (P0 + P1) / 2
        x, y, d = cam.project(mid)
        bx = cv.box(float(x), float(y), float((L / 2 + w) / d * pix) + 2)
        if bx is None:
            continue
        sl, X, Y = bx
        D = cam.rays(X, Y)
        den = D @ n
        s_ = ((P0 - cam.o) @ n) / np.where(np.abs(den) > 1e-9, den, 1e-9)
        Hp = cam.o + D * s_[..., None]
        rel = Hp - P0
        al, ac = rel @ tang, rel @ across
        last = i == len(pts) - 2
        m = (al >= 0) & ((al < L) | last & (al < L + w / 2)) & (np.abs(ac) < w / 2)
        if not m.any():
            continue
        a_, Dm, Hm = ac[m], D[m], Hp[m]
        if last:  # the strip's end rounds off
            over = np.clip(al[m] - L, 0, None)
            a_ = np.sqrt(a_ * a_ + over * over)
        hh = h * np.clip(1 - (2 * a_ / w) ** 2, 0, 1)
        slope = -8 * h * ac[m] / (w * w)  # dh/d(across)
        nn = _unit(n[None, :] - slope[:, None] * across[None, :])
        cosi = np.clip(-np.sum(Dm * nn, -1), 0, 1)
        F = _fresnel(cosi)[:, None]
        # no moon lobe here: a strip curving along its length (a rim round a sheet, a rivulet
        # following the margin) mirrors the moon at a point or two, under a pixel, and sampling the
        # narrow lobe drew rows of dots along it, a wide one a white ring. It shows by the sky it
        # reflects and the world it bends.
        refl = E.look(_unit(Dm + 2 * cosi[:, None] * nn), glint=False)
        t1, _ = _refract(Dm, nn, 1 / N_WATER)
        t1 = _unit(t1)
        Qs = Hm + n * hh[:, None]
        down_ = np.clip(-(t1 @ n), 0.2, 1)
        QL = Qs + t1 * (hh / down_)[:, None]
        qx, qy, _ = cam.project(QL)
        on = remap_pts(leaf_a[..., None].repeat(3, -1), qx, qy)[:, 0] > 0.5
        tr = remap_pts(leaf_img, qx, qy) * 0.8  # the wet cuticle under it: darker, its scatter filled
        if (~on).any():  # past the edge: out through the water's underside, wrapped over the edge
            n2 = _unit(nn[~on] - 2 * np.sum(nn[~on] * n, -1, keepdims=True) * n)
            tr[~on] = _out_of_water(t1[~on], QL[~on], n2, E, cam, leaf_img, None, Dm[~on])
        col = F * refl + (1 - F) * tr
        px_m = d / pix  # a pixel at the strip, in metres
        aa = np.clip((w / 2 - np.abs(a_)) / (0.5 * px_m), 0, 1)
        rgb = np.zeros(X.shape + (3,), np.float32)
        alpha = np.zeros(X.shape, np.float32)
        rgb[m] = col
        alpha[m] = aa
        cv.put(sl, rgb, alpha)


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


def ellipsoid(cv, cam, E, centre, axes, frame_R, leaf_img=None, leaf_plane=None, blur=None, clip_a=None):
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
    sl, X0, Y0 = bx
    # small drops: 2x2 more samples a pixel, so their glint is caught every frame and none is a square
    jit = [(0.0, 0.0)] if pr * cv.SS > 24 else [(-0.25, -0.25), (0.25, -0.25), (-0.25, 0.25), (0.25, 0.25)]
    out_rgb, out_a = 0.0, 0.0
    for jx, jy in jit:
        rgb_j, a_j = _trace_ellipsoid(cam, E, X0 + jx / cv.SS, Y0 + jy / cv.SS, centres, axes, frame_R, leaf_img, leaf_plane)
        out_rgb = out_rgb + rgb_j * a_j[..., None]
        out_a = out_a + a_j
    cov = out_a / len(jit)
    if clip_a is not None:  # water lying on the leaf ends where the leaf does
        cov = cov * remap_pts(np.repeat(clip_a[..., None], 3, -1), X0.ravel() - 0.5, Y0.ravel() - 0.5)[:, 0].reshape(X0.shape)
    cv.put(sl, out_rgb / np.maximum(out_a, 1e-6)[..., None], cov)
    for c in centres:
        moon_glint(cv, cam, c, axes, frame_R, leaf_plane, 1.0 / len(centres))


GLINT_PSF = 0.9  # px (frame): the glint as the f/22 lens and the sensor spread a point


def moon_glint(cv, cam, c, axes, frame_R, leaf_plane, weight=1.0):
    """The moon's reflection in a convex water surface, found where it is rather than sampled: the
    one point whose normal bisects the camera and the moon. A point source, as bright as the
    surface's curvature there allows (a mirror sphere of radius R returns F E R^2/4 per steradian),
    spread by the lens. Sampling the lobe instead caught a sub-pixel glint on some frames and missed
    it on others: the glints blinked."""
    Rm = np.asarray(frame_R, float)
    ax = np.array(axes, float)
    to_cam = _unit(cam.o - c)
    h = _unit(to_cam + MD)
    hl = Rm.T @ h  # in the ellipsoid's own axes
    x = ax**2 * hl
    x = x / math.sqrt(float(np.sum(x * x / ax**2)))  # on the surface, its normal along h
    X = c + Rm @ x
    if leaf_plane is not None and float((X - leaf_plane[0]) @ leaf_plane[1]) <= 0:
        return
    cosi = float(np.clip(_unit(cam.o - X) @ h, 0, 1))
    if cosi <= 0:
        return
    K = float(np.sum((ax * hl) ** 2)) ** 2 / float(np.prod(ax) ** 2)  # Gaussian curvature there
    F = float(_fresnel(np.array(cosi)))
    I = F * 0.3 * S.MOONLIGHT / (4 * K)  # W/sr-like: the moon's irradiance times R1 R2 / 4
    px, py, d = cam.project(X)
    omega = (2 * S.HFOV_T / cam.w) ** 2  # a frame pixel's solid angle
    total = I / (float(d) ** 2 * omega) * cv.SS**2 * weight  # summed over the canvas's pixels
    sg = GLINT_PSF * cv.SS * cam.s
    bx = cv.box(float(px), float(py), 3 * GLINT_PSF + 1)
    if bx is None:
        return
    (x0, x1, y0, y1), Xs, Ys = bx
    g = np.exp(-0.5 * (((Xs - float(px)) * cv.SS) ** 2 + ((Ys - float(py)) * cv.SS) ** 2) / sg**2)
    g *= total / (2 * math.pi * sg * sg)
    cv.rgb[y0:y1, x0:x1] += g[..., None] * MOON_COL / np.maximum(cv.a[y0:y1, x0:x1], 0.05)[..., None]


def _trace_ellipsoid(cam, E, X, Y, centres, axes, frame_R, leaf_img, leaf_plane):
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
        # (a bead on the leaf: its glint is drawn where it is; the moon sampled through a thin bead
        # seen edge-on threw a ribbon of specks)
        col[hit] = surface_colour(Dh, nrm(Ph), exit_fn, E, cam, leaf_img, leaf_plane, glint=False, glint_tr=False)
        rgb_sum += col * hit[..., None]
        a_sum += hit
    k = len(centres)
    return rgb_sum / np.maximum(a_sum, 1e-6)[..., None], a_sum / k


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

    col[inside] = surface_colour(Di, normal(Pin), exit_fn, E, _CamShift(), leaf_img, glint=False, glint_tr=False)  # (its sampled moon point popped in as a hard block on a small drop; the key gives it a soft one)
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
RIVULET_W = 0.0006  # its width (m) where it is thin; bulges run down it
RIVULET_H = 0.00009
BULGE_L = 0.0025  # bulge spacing (m): a whole number of them pass in one loop, so it loops
BULGE_C = 0.03  # m/s down the edge


# ---------------------------------------------------------------- bodies of water as implicit surfaces


def implicit(cv, cam, E, f, centre, rb, leaf_img, opening=None, inner=None, solid=None, skin=None, trim=None):
    """Ray-trace a body of water given as a signed distance-like function f(Q) (m; < 0 inside):
    in at the near surface, refracted, out at the far one. opening(Q): where the water meets the
    leaf from inside (the loop round the tip), rays leaving there see the leaf."""
    px, py, dc = cam.project(np.asarray(centre))
    ppm = 1920 / (2 * S.HFOV_T * dc) * cam.s
    bx = cv.box(float(px), float(py), float(rb * ppm + 3))
    if bx is None:
        return
    sl, X, Y = bx
    D = cam.rays(X, Y)
    O = cam.o
    oc = O - centre
    b = np.sum(D * oc, -1)
    disc = b * b - (oc @ oc - rb * rb)
    cand = disc > 0
    if not cand.any():
        return
    Dc = D[cand]
    t0 = -b[cand] - np.sqrt(disc[cand])
    t1 = -b[cand] + np.sqrt(disc[cand])
    n = 96
    hit = np.zeros(len(Dc), bool)
    lo, hi = t0.copy(), t1.copy()
    prev = t0.copy()
    for k in range(1, n + 1):
        tk = t0 + (t1 - t0) * k / n
        ins = (f(O + Dc * tk[:, None]) < 0) & ~hit
        hi = np.where(ins, tk, hi)
        lo = np.where(ins, prev, lo)
        hit |= ins
        prev = np.where(hit, prev, tk)
    if not hit.any():
        return
    Dh, lo, hi = Dc[hit], lo[hit], hi[hit]
    for _ in range(10):
        mid = (lo + hi) / 2
        ins = f(O + Dh * mid[:, None]) < 0
        hi, lo = np.where(ins, mid, hi), np.where(ins, lo, mid)
    P = O + Dh * hi[:, None]
    if skin is not None or trim is not None:  # entry points on the patch that only closes the loop are not water's surface
        keep_ = np.ones(len(P), bool)
        if skin is not None:
            keep_ &= ~skin(P)
        if trim is not None:
            keep_ &= trim(P, X[cand][hit], Y[cand][hit])
        if not keep_.any():
            return
        P, Dh, lo, hi = P[keep_], Dh[keep_], lo[keep_], hi[keep_]
        hit_idx = np.flatnonzero(hit)[keep_]
        hit = np.zeros_like(hit)
        hit[hit_idx] = True
    eps = 2e-5

    def normal(Q):
        g = np.stack([f(Q + e) - f(Q - e) for e in np.eye(3) * eps], -1)
        return _unit(g)

    n_in = normal(P)
    n_in = np.where((np.sum(n_in * Dh, -1) > 0)[:, None], -n_in, n_in)

    if solid is not None and inner is not None:
        # the blade inside the water is the leaf: only where the leaf actually is (the slab is a
        # triangle, wider than the acuminate tip; past the leaf's outline the ray goes on through water)
        a_leaf = inner[1]
        solid_in = solid

        def solid(Q):
            qx, qy, _ = cam.project(Q.reshape(-1, 3))
            al_ = remap_pts(np.repeat(a_leaf[..., None], 3, -1).astype(np.float32), qx - 0.5, qy - 0.5)[:, 0].reshape(Q.shape[:-1])
            return solid_in(Q) & (al_ > 0.5)

    def exit_fn(t1d):
        span = 2.2 * rb
        Q0 = P + t1d * 2e-6
        lo_, hi_ = np.zeros(len(t1d)), np.full(len(t1d), span)
        found = np.zeros(len(t1d), bool)
        prev_ = np.zeros(len(t1d))
        hit_leaf = np.zeros(len(t1d), bool)
        for k in range(1, 73):
            sk = span * k / 72
            Qk = Q0 + t1d * sk
            out = (f(Qk) >= 0) & ~found
            if solid is not None:  # the blade inside the water: the ray stops on the leaf
                sl_ = solid(Qk) & ~found & ~out
                hit_leaf |= sl_
                out |= sl_
            hi_ = np.where(out, sk, hi_)
            lo_ = np.where(out, prev_, lo_)
            found |= out
            prev_ = np.where(found, prev_, sk)
        for _ in range(9):
            mid = (lo_ + hi_) / 2
            Qm = Q0 + t1d * mid[:, None]
            ins = f(Qm) < 0
            if solid is not None:
                ins &= ~solid(Qm)
            lo_, hi_ = np.where(ins, mid, lo_), np.where(ins, hi_, mid)
        Q = Q0 + t1d * hi_[:, None]
        n2 = normal(Q)
        n2 = np.where((np.sum(n2 * t1d, -1) < 0)[:, None], -n2, n2)
        on = hit_leaf if solid is not None else (opening(Q) if opening is not None else None)
        if solid is not None and opening is not None:
            on = on | opening(Q)
        return Q, n2, on, Q

    col = surface_colour(Dh, n_in, exit_fn, E, cam, leaf_img if inner is None else inner[0], glint_tr=False)
    vis = np.ones(len(Dh), np.float32)
    if inner is not None:
        # the blade and the water occlude each other by depth: where the blade lies in front of the
        # water, the blade is seen and the water is not; where the water is in front, it is seen,
        # and through it the blade, refracted and magnified (the rays meet the blade as a solid)
        l_c, a_l, d_l = inner
        xi, yi = X[cand][hit], Y[cand][hit]
        al = remap_pts(np.repeat(a_l[..., None], 3, -1).astype(np.float32), xi, yi)[:, 0]
        dl = remap_pts(np.repeat(d_l[..., None], 3, -1).astype(np.float32), xi, yi)[:, 0]
        depth = cam.o[2] - P[:, 2]
        behind = (depth > dl + 0.0004) & (al > 1e-3)  # (the sheath lies within ~0.1 mm of the blade: a tighter margin flipped it behind on a small change of shape)
        if behind.any():
            # the blade over the water, composited here (leaf over water): drawn as water over a leaf
            # already weighted by its edge's coverage, the edge was counted twice and left a dark
            # hairline of the margin across the drop
            lc = remap_pts(l_c, xi[behind], yi[behind])
            ab = np.clip(al[behind], 0, 1)[:, None]
            col[behind] = lc * ab + col[behind] * (1 - ab)
    rgb = np.zeros(X.shape + (3,), np.float32)
    a = np.zeros(X.shape, np.float32)
    idx = np.flatnonzero(cand)[hit]
    rgb.reshape(-1, 3)[idx] = col
    a.reshape(-1)[idx] = vis
    cv.put(sl, rgb, a)


class TipDrop:
    """The drop on the tip, from nuh.tipdrop's relaxed 3D shapes (cached), as implicit bodies."""

    def __init__(self, mech):
        from . import tipdrop

        v_lo = 0.9 * mech["v_rest"]
        v_hi = mech["v_crit"] - 0.25e-9  # the last step before the fold is already running away
        key = cache_key(tipdrop._key(), round(v_lo * 1e12), round(v_hi * 1e12), tipdrop.grids)
        f = CACHE / f"tipdrop_{key}.npz"
        if not f.exists():
            g = tipdrop.grids(v_lo, v_hi)
            np.savez_compressed(f, **g)
        z = np.load(f)
        self.vols, self.c, self.axis, self.r, self.op = z["vols"], z["c"] * 1e-3, z["axis"], z["r"] * 1e-3, z["opening"]
        # where the surface only closes the loop, continue the drop's own curvature across it
        # (diffusion from the surface around), instead of a flat plane whose edge the smooth
        # interpolation smears into a visible wedge
        r = self.r.copy()
        for k in range(len(r)):
            op_ = self.op[k]
            if not op_.any():
                continue
            rk = r[k]
            for _ in range(300):
                nb = (np.roll(rk, 1, 1) + np.roll(rk, -1, 1) + np.vstack([rk[:1], rk[:-1]]) + np.vstack([rk[1:], rk[-1:]])) / 4
                rk = np.where(op_, nb, rk)
            r[k] = rk
        self.r = r
        self.rest_hang = S.world(np.array(S.TIP_U), np.array(0.0))
        _, P0, self.a_dir, self.e_w, self.e_n = tipdrop.ring()
        self.half_w = float(np.linalg.norm(S.world(np.array(S.TIP_U), np.array(1.0)) - S.world(np.array(S.TIP_U), np.array(-1.0)))) / 2
        self.tip_len = float((S.world(np.array(1.0), np.array(0.0)) - self.rest_hang) @ self.a_dir)
        nth, nph = self.r.shape[1:]
        self.nth, self.nph = nth, nph

    def pick(self, vol):
        return int(np.argmin(np.abs(self.vols - vol * 1e9)))

    def body(self, k, offset, scale=(1.0, 1.0), about=None):
        """(f, centre, bound radius, opening) for shape k moved by offset (m), scaled about its centre."""
        from scipy.ndimage import binary_dilation, map_coordinates, spline_filter

        c = self.c[k] + offset
        A = self.axis[k]
        P_ = 4  # periodic padding in phi, wide enough for cubic splines
        rg = np.concatenate([self.r[k][:, -P_:], self.r[k], self.r[k][:, :P_]], 1)
        rg = spline_filter(rg, order=3, mode="nearest")  # smooth surface, smooth normals: no facets in the refraction
        # where the surface only closes the loop: no water surface there (widened, the patch's
        # edge cells are part of it)
        op = binary_dilation(self.op[k], iterations=4)
        og = np.concatenate([op[:, -P_:], op, op[:, :P_]], 1).astype(np.float32)
        sx, sy = scale
        inv = np.array([1 / sx, 1 / sy, 1 / sx])
        nth, nph = self.nth, self.nph

        ab = c if about is None else np.asarray(about)

        def coords(Q):
            d = (Q - ab) * inv + (ab - c)
            l = d @ A.T
            dist = np.linalg.norm(l, axis=-1) + 1e-12
            th = np.arccos(np.clip(l[..., 2] / dist, -1, 1))
            ph = np.arctan2(l[..., 1], l[..., 0]) % (2 * math.pi)
            ci = th / math.pi * nth - 0.5
            cj = ph / (2 * math.pi) * nph + P_
            return dist, np.stack([ci.ravel(), cj.ravel()])

        def f(Q):
            dist, cc = coords(Q)
            r = map_coordinates(rg, cc, order=3, mode="nearest", prefilter=False).reshape(dist.shape)
            return dist - r

        P0 = self.rest_hang + offset
        a_dir, e_w, e_n, hw, tl_ = self.a_dir, self.e_w, self.e_n, self.half_w, self.tip_len

        def opening(Q):
            """Leaving through the contact loop: back into the leaf above it."""
            q = Q - P0
            return (q @ a_dir < 0.00005) & (np.abs(q @ e_w) < hw * 1.05) & (np.abs(q @ e_n) < S.BLADE_HALF * 1.5)

        def solid(Q):
            """The blade inside the water: a thin slab tapering from the loop to the tip's point."""
            q = Q - P0
            sa = q @ a_dir
            w_ = hw * np.clip(1 - sa / tl_, 0, 1)
            return (sa > -0.0001) & (sa < tl_) & (np.abs(q @ e_w) < w_) & (np.abs(q @ e_n) < 0.00013)

        self.last_solid = solid

        def skin(Q):
            _, cc = coords(Q)
            return map_coordinates(og, cc, order=0, mode="nearest").reshape(Q.shape[:-1]) > 0.5

        self.last_skin = skin

        rb = float(self.r[k].max()) * max(sx, sy) * 1.05
        return f, c, rb, opening

    def lowest(self, k, offset):
        """The lowest point of shape k (m)."""
        A = self.axis[k]
        th = (np.arange(self.nth) + 0.5) / self.nth * math.pi
        ph = np.arange(self.nph) / self.nph * 2 * math.pi
        TH, PH = np.meshgrid(th, ph, indexing="ij")
        dirs = np.cos(TH)[..., None] * A[2] + np.sin(TH)[..., None] * (np.cos(PH)[..., None] * A[0] + np.sin(PH)[..., None] * A[1])
        P = self.c[k] + offset + dirs * self.r[k][..., None]
        P = np.where(self.op[k][..., None], np.nan, P).reshape(-1, 3)
        return P[np.nanargmin(P[:, 1])]


def _lognormal_radii(rng, total, mean, sigma, lo, hi):
    out, vol = [], 0.0
    while vol < total and len(out) < 220:
        r = float(np.clip(mean * math.exp(rng.normal(0, sigma)), lo, hi))
        out.append(r)
        vol += 4 / 3 * math.pi * r**3
    return out


def smin(a, b, k):
    """Smooth minimum: the union of two bodies with a fillet of size k (m)."""
    if k <= 0:
        return np.minimum(a, b)
    h = np.clip(k - np.abs(a - b), 0, None) / k
    return np.minimum(a, b) - h * h * k / 4


def neck_radius(tau_b, h_max):
    """Minimum radius of the thread tau_b seconds before it breaks: inviscid pinch-off, set by
    surface tension against inertia alone (Day, Hinch & Lister 1998): 0.7 (gamma tau^2 / rho)^(1/3)."""
    return min(0.7 * (W.GAMMA * tau_b * tau_b / W.RHO) ** (1 / 3), h_max)


class Water:
    """Everything that moves as water, from the mechanics: the drop on the tip (its 3D shape at
    every volume, wobbling as beads join it, the bulb pulling away on a thinning thread, the break,
    the satellite, the recoil), the drops forming on the edge, the beads on their wet tracks, the
    rivulet, and each impact's crown and splash."""

    def __init__(self, cam, mech, leaf):
        self.cam, self.mech, self.leaf = cam, mech, leaf
        self.tip = TipDrop(mech)
        mf = W.pendant_family(0.00045)  # drops hanging off the margin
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
            if v < -0.8:
                continue
            self.resting.append((u, v, vol))
        us = np.linspace(*RIVULET_U, 600)
        P = S.local(us, np.full_like(us, RIVULET_V))
        sarc = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(P, axis=0), axis=1))])
        self.riv = [(float(np.interp(sk, sarc, us)), float(sk)) for sk in np.arange(0, sarc[-1], 0.00028)]
        # the pinch-off, computed once: where the bulb is and how fast it goes as it pulls away
        m = mech
        self.r_bulb = (3 * m["v_fall"] / (4 * math.pi)) ** (1 / 3)
        tn = m["t_b"] - m["t_c"]
        self.bulb_v = S.NECK_A * tn  # its speed down when the thread breaks
        # what will stay, and the bulb that will fall, hanging straight below it and overlapping it at
        # first (together they are the critical drop); the bulb then pulls away on a thread that thins
        # and pinches at the bulb's end first, then at the top: its water gathers into the satellite
        kr = self.tip.pick(m["v_rest"])
        self.stay_low = self.tip.lowest(kr, np.zeros(3))
        self.bulb0 = self.stay_low + np.array([0, -0.8 * self.r_bulb, 0])
        y_bulb = self.bulb0[1] - 0.5 * S.NECK_A * tn * tn
        L_th = max(self.stay_low[1] + 0.0003 - (y_bulb + self.r_bulb), 0.0)
        xi = np.linspace(0, 1, 200)
        h = self._thread(xi, 1e-5)
        thin = h < 0.00025  # the thin part of the thread is what breaks free; the thick top drains back up
        self.v_sat = float(np.trapezoid(math.pi * h * h * thin, xi * L_th)) if L_th > 0 else 0.0
        self.r_sat = max((3 * self.v_sat / (4 * math.pi)) ** (1 / 3), 0.00008)
        self.sat0 = np.array([self.bulb0[0], self.stay_low[1] - 0.45 * L_th, self.bulb0[2]])
        # each impact's crown and splash
        self.splash = []
        for i, b in enumerate(mech["strikes"]):
            if b["margin"]:
                continue
            rng = np.random.default_rng(17 + i)
            Dd = 2 * b["r"]
            We = W.RHO * b["speed"] ** 2 * Dd / W.GAMMA
            inc = math.acos(min(abs(float(b["n_imp"] @ S.DOWN)), 1.0))
            v_n, v_t = b["speed"] * math.cos(inc), b["speed"] * math.sin(inc)
            We_n = W.RHO * v_n**2 * Dd / W.GAMMA
            # the sheet's reach across the slope from the normal impact alone (Clanet: beta ~ 0.9
            # We_n^1/4; sized by the total speed, the gentle canopy drip spread wider than a raindrop)
            beta = min(0.9 * We_n**0.25, 5.5)
            t_max = 0.8 * Dd / v_n  # spreading takes about the drop's crossing time at its normal speed
            # the crown's rim breaks into fingers (Rayleigh-Plateau on the rim): ~0.4 sqrt(We) of them,
            # each throwing one droplet; together they carry what does not stay
            nf = max(int(round(0.4 * math.sqrt(We))), 5)
            out_v = (1 - b["keep"]) * b["v_rain"]
            # and along it the sheet is carried downslope by the tangential speed while it spreads
            elong = float(np.clip(1 + v_t * t_max / (2 * b["r"] * beta), 1.0, 2.2))
            n, p = b["n_imp"], b["p_imp"]
            down = S.DOWN - S.DOWN.dot(n) * n
            down /= np.linalg.norm(down)
            side = np.cross(n, down)
            drops = []
            # an oblique hit (65 degrees off the normal) throws its sheet forward and breaks it at the
            # front: the fingers, and the droplets they throw, fan downslope (Bird et al. 2009)
            phis = (np.arange(nf) + rng.uniform(0, 1)) / nf * 2.6 - 1.3
            w = 1 + 0.8 * np.cos(phis)
            vols = out_v * w / w.sum()
            vols = vols * np.exp(rng.normal(0, 0.5, nf))  # fingers break unevenly
            vols = vols * (out_v / vols.sum()) if out_v > 0 else vols * 0
            for phi, vv in zip(phis, vols):
                if vv <= 0:
                    continue
                rr = (3 * vv / (4 * math.pi)) ** (1 / 3)
                el = math.radians(rng.uniform(15, 45))
                U = b["speed"] * rng.uniform(0.15, 0.65) * (1 + 0.3 * math.cos(phi))  # 1-4 m/s
                radial = math.cos(phi) * down + math.sin(phi) * side
                dirn = math.cos(el) * radial + math.sin(el) * n
                tau0 = rng.uniform(1.0, 2.0) * t_max
                p0 = p + radial * b["r"] * beta * 1.05 + n * b["r"] * 0.8
                # and they keep part of the drop's along-leaf speed
                drops.append((tau0, p0, U * dirn + down * v_t * 0.35, rr))
            self.splash.append(dict(b=b, beta=beta, t_max=t_max, drops=drops, nf=nf, phis=phis, down=down, side=side, We=We, elong=elong,
                                    crown=(1 - b["keep"]) / 0.4))

    def _thread(self, xi, tau_b):
        """Thread radius along it, xi 0 at the top (what stays) to 1 at the bulb."""
        hmin = neck_radius(tau_b, 0.0006)  # (capped at 0.9 mm it was a cylinder two frames out: a waist between two balls)
        h_top = 0.0011  # where it leaves what stays: a cone narrowing toward the bulb, which pinches first
        return hmin + (h_top - hmin) * (1 - xi) ** 1.5

    def surf(self, u, v, R):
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

    @staticmethod
    def _interp(vol, vols, profiles):
        if vol <= vols[0]:
            k = (vol / vols[0]) ** (1 / 3)
            return profiles[0][0] * k, profiles[0][1] * k
        x = float(np.clip(np.interp(vol, vols, np.arange(len(vols))), 0, len(vols) - 1))
        i = min(int(x), len(vols) - 2)
        f = x - i
        a, b = profiles[i], profiles[i + 1]
        return a[0] * (1 - f) + b[0] * f, a[1] * (1 - f) + b[1] * f

    def draw(self, t, cv, E, leaf_img, leaf_a, leaf_d=None, leaf_true=None):
        cam, m = self.cam, self.mech
        R = self.leaf.R(t)
        tl = t % S.LOOP_P
        sh = S.SHUTTER / S.FPSP
        shutter = [t + sh * k / 3 for k in range(4)]

        def on_leaf_px(q):
            x, y, _ = cam.project(q)
            xi, yi = int(np.clip(x, 0, cam.w - 1)), int(np.clip(y, 0, cam.h - 1))
            return leaf_a[yi, xi] > 0.5

        def cap(u, v, axes, lift=0.0, shift=0.0):
            P, n, down, side = self.surf(u, v, R)
            ellipsoid(cv, cam, E, P + n * lift + down * shift, axes, np.stack([down, side, n], 1), leaf_img=leaf_img, leaf_plane=(P, n), clip_a=leaf_a)

        def bead(u, v, vol, stretch=1.0):
            Rc = W.cap_radius(vol, S.THETA)
            cap(u, v, (Rc * stretch, Rc / math.sqrt(stretch), Rc), lift=-Rc * math.cos(S.THETA))

        for u, v, vol in self.resting:
            bead(u, v, vol)
        # the rivulet: one continuous strip of water (a chain of caps glinted as a row of dots)
        pts, nrms, ws, hs = [], [], [], []
        for u, sk in self.riv:
            ph = (sk / BULGE_L - BULGE_C * tl / BULGE_L) % 1.0
            bulge = math.exp(-((ph - 0.5) / 0.16) ** 2)
            P, n, _, _ = self.surf(u, RIVULET_V, R)
            pts.append(P)
            nrms.append(n)
            ws.append(RIVULET_W * (1 + 0.9 * bulge))
            hs.append(RIVULET_H * (1 + 1.6 * bulge))
        film_strip(cv, cam, E, pts, nrms, ws, hs, leaf_img, leaf_a)
        # impacts
        for sp in self.splash:
            b = sp["b"]
            dt = b["t_imp"] - tl
            if 0 < dt < 3 / S.FPSP:
                cs = [b["p_imp"] - S.DOWN * b["speed"] * (b["t_imp"] - ts_) + b["n_imp"] * b["r"] for ts_ in shutter if ts_ < b["t_imp"]]
                if cs:
                    ellipsoid(cv, cam, E, cs[0], (b["r"],) * 3, np.eye(3), blur=cs)
            tau = (tl + sh / 2 - b["t_imp"]) % S.LOOP_P
            n, p, down, side = b["n_imp"], b["p_imp"], sp["down"], sp["side"]
            u0, v0 = b["path"][0]
            rb = W.cap_radius(b["v"], S.THETA)
            # spreading takes ~t_max; drawing back into the bead takes the capillary time sqrt(rho R^3 /
            # gamma) and then some, against the pinning of the wetted footprint: ~20 ms, two frames
            t_rec = 0.02
            if tau < t_rec:
                # the sheet spreading over the leaf, thrown downslope by the drop's slant (it hardly
                # spreads upslope), one thick bright rim around it; fingers on the downstream side for
                # a splashing drop, none for a drip that deposits; then the puddle draws back into the bead
                Rs = b["r"] * sp["beta"] * math.sqrt(min(tau, sp["t_max"]) / sp["t_max"])
                if tau > sp["t_max"]:
                    Rs = rb + (b["r"] * sp["beta"] - rb) * (1 - (tau - sp["t_max"]) / (t_rec - sp["t_max"])) ** 2
                Rs = max(Rs, 0.3 * b["r"])
                el = min(sp["elong"], 1.8)
                el = 1 + (el - 1) * min(1.0, Rs / (b["r"] * sp["beta"]))  # the puddle rounds up as it recedes
                cen = p + down * Rs * (el - 1) * 0.9
                h_sheet = min(max(0.6 * b["v"] / (math.pi * Rs * Rs * el), 0.00004), Rs)
                ellipsoid(cv, cam, E, cen + n * 0.00001, (Rs * el, Rs, h_sheet), np.stack([down, side, n], 1), leaf_img=leaf_img, leaf_plane=(p, n), clip_a=leaf_a)
                # the rim gathers the sheet's edge: its thickness ~ the drop's radius over sqrt(We)
                # (Taylor-Culick): one continuous rolled edge, drawn as a single strip of water
                rim_r = float(np.clip(b["r"] / math.sqrt(sp["We"]) * 3, 0.00006, 0.00016))
                if tau > sp["t_max"]:
                    rim_r = max(rim_r, min(h_sheet * 0.8, 0.00025))
                runs, cur = [], []
                for k in range(97):
                    a_ = 2 * math.pi * k / 96
                    q = cen + down * math.cos(a_) * Rs * el + side * math.sin(a_) * Rs
                    if on_leaf_px(q):  # the sheet ends where the leaf does
                        cur.append(q)
                    elif cur:
                        runs.append(cur)
                        cur = []
                if cur:
                    runs.append(cur)
                for run in runs:
                    if len(run) > 1:
                        film_strip(cv, cam, E, run, [n] * len(run), [rim_r * 3.2] * len(run), [rim_r * 1.4] * len(run), leaf_img, leaf_a)
                if not b["canopy"] and tau < 2 * sp["t_max"]:
                    for phi in sp["phis"]:
                        if math.cos(phi) > 0.2:  # fingers, downstream
                            radial = math.cos(phi) * down + math.sin(phi) * side
                            q = cen + down * math.cos(phi) * Rs * el + side * math.sin(phi) * Rs + radial * rim_r * 2
                            if not on_leaf_px(q):
                                continue
                            ellipsoid(cv, cam, E, q + n * rim_r * 0.5, (rim_r * 3, rim_r * 1.1, rim_r * 0.9), np.stack([radial, np.cross(n, radial), n], 1), leaf_img=leaf_img, leaf_plane=(p, n))
            t_crown = 8 * sp["t_max"]
            if False:  # (the crown: every review read it as a ring or blobs; a 65-degree hit throws its sheet forward instead)
                # the crown: the sheet's rim lifts off the leaf as a thin wall leaning out, rising then
                # breaking up from its top, which beads into the fingers that throw the droplets
                g = (tau - 0.3 * sp["t_max"]) / (t_crown - 0.3 * sp["t_max"])
                Rc = b["r"] * sp["beta"] * (0.85 + 0.25 * g)
                Hc = sp["crown"] * b["r"] * 1.6 * math.sin(math.pi * min(g / 0.6, 1) * 0.5) * (1 - max(g - 0.6, 0) / 0.4 * 0.7)
                lean = math.radians(35)
                M = 72
                for k in range(M):
                    a_ = 2 * math.pi * k / M
                    radial = math.cos(a_) * down + math.sin(a_) * side
                    tang = -math.sin(a_) * down + math.cos(a_) * side
                    up = math.cos(lean) * n + math.sin(lean) * radial
                    thick_dir = np.cross(tang, up)
                    centre = p + radial * Rc + up * Hc * 0.5
                    ellipsoid(cv, cam, E, centre, (2 * math.pi * Rc / M * 0.9, 0.00003, Hc * 0.5), np.stack([tang, thick_dir, up], 1),
                              leaf_img=leaf_img, leaf_plane=(p, n))
                if g < 0.8:
                    for phi in sp["phis"]:
                        radial = math.cos(phi) * down + math.sin(phi) * side
                        up = math.cos(lean) * n + math.sin(lean) * radial
                        ellipsoid(cv, cam, E, p + radial * Rc + up * Hc, (b["r"] * 0.09,) * 3, np.eye(3))
            for tau0, p0, vel, rr in sp["drops"]:
                cs = []
                for ts_ in shutter:
                    tt = (ts_ - b["t_imp"]) % S.LOOP_P - tau0
                    if 0 <= tt < 30 / S.FPSP:
                        q = p0 + vel * tt + 0.5 * tt * tt * W.G * S.DOWN
                        if (q - p) @ n > -0.0002:
                            cs.append(q)
                if cs:
                    ellipsoid(cv, cam, E, cs[0], (rr,) * 3, np.eye(3), blur=cs if len(cs) > 1 else None)
        # beads on their wet tracks; drops forming on the edge
        for b in m["strikes"]:
            if b["margin"]:
                since_g = (tl - (b["t_imp"] - b["grow"])) % S.LOOP_P
                if since_g < b["grow"]:
                    vol = b["v"] * (since_g / b["grow"]) ** 1.1
                    P, n, down, side = self.surf(*b["path"][0], R)
                    pendant(cv, cam, E, P, self._interp(vol, self.m_vols, self.m_profiles), leaf_img)
            s_ = m["bead_s"](b, tl)
            if s_ is not None and b["margin"]:  # still hanging off the edge as it slides down it
                k = min(int(np.searchsorted(b["s_at"], s_)), len(b["path"]) - 1)
                P, n, down, side = self.surf(*b["path"][k], R)
                pendant(cv, cam, E, P, self._interp(b["v"], self.m_vols, self.m_profiles), leaf_img)
                continue
            if s_ is not None and not ((tl - b["t_imp"]) % S.LOOP_P < 0.02):
                k = min(int(np.searchsorted(b["s_at"], s_)), len(b["path"]) - 1)
                u, v = b["path"][k]
                spd = float(np.interp(tl - b["t_imp"] + 0.02, b["ts"], b["ss"]) - np.interp(tl - b["t_imp"], b["ts"], b["ss"])) / 0.02
                bead(u, v, b["v"], 1 + min(spd / 0.05, 1) * 0.25)
        # the drop on the tip
        off = self.hang(t) - self.tip.rest_hang
        # above the tip's end the water is a film on the blade: it shows within the leaf's outline and
        # a meniscus (~0.2 mm) round it, no further. (The 3D solve wraps a straight-sided blade, wider
        # than this acuminate tip, so its sheath stood out past the leaf as a lobe.)
        y_cut = float((S.H + self.leaf.R(t) @ S.local(np.array(1.0), np.array(0.0)))[1])
        # distance (px) from the leaf's outline, outside it; the water may stand off the outline by a
        # meniscus, and by more the further below the tip's end it hangs: its outline runs into the
        # leaf's edge as a fillet, not a corner
        d_out = cv2.distanceTransform((leaf_a <= 0.5).astype(np.uint8), cv2.DIST_L2, 5)
        ppm_ = 1920 / (2 * S.HFOV_T * float(cam.o[2] - self.hang(t)[2])) * cam.s

        def trim(P, X_, Y_):
            xi = np.clip(X_.astype(int), 0, cam.w - 1)
            yi = np.clip(Y_.astype(int), 0, cam.h - 1)
            below = np.clip(y_cut - P[:, 1], 0, None) * ppm_  # px below the tip's end
            return d_out[yi, xi] <= 1.5 + 1.2 * below

        inner = (leaf_img if leaf_true is None else leaf_true, leaf_a, leaf_d)
        tc, tb = m["t_c"], m["t_b"]
        if tc <= tl < tb:
            # past what the tip can hold: the bulb pulls away under its weight; the water between thins
            # to a thread at the rate surface tension and inertia allow, and breaks
            tau, tau_b = tl - tc, tb - tl
            T_n = max(tb - tc, 1e-6)
            # what wraps the tip while the bulb hangs off it: a thin sheath at first (a ball of the
            # residual's size there drew a second sphere over the bulb), filling as the thread drains back
            v_top = m["v_rest"] * (0.3 + 0.3 * float(smoothstep(0.5 * T_n, T_n, tau)))
            kr = self.tip.pick(v_top)
            f_top, c_top, rb_top, opening = self.tip.body(kr, off)
            yb = self.bulb0[1] - 0.5 * S.NECK_A * tau * tau
            cb = np.array([self.bulb0[0], yb, self.bulb0[2]]) + off
            y_top = self.stay_low[1] + off[1] + 0.0003
            y_bot = cb[1] + self.r_bulb  # the bulb's top: the thread's narrowest end
            L_th = max(y_top - y_bot, 1e-6)
            rbulb = self.r_bulb
            if tau < 0.7 * T_n:
                # first the drop is one body: the bulb sinking under what stays, its shoulder running
                # up to the sheath, and in that shoulder, just above the bulb, a neck thinning as a
                # pinching thread does (Day-Hinch-Lister, r ~ 0.7 (gamma tau^2 / rho)^(1/3)): one
                # surface of revolution, not a sphere, a cylinder and the sheath blended (which drew
                # a seam across the drop and square shoulders above the neck)
                y_att = float(c_top[1])
                r_att = 0.0011
                y_c0 = cb[1] + 0.45 * rbulb  # where the shoulder's cone leaves the bulb
                r_c0 = math.sqrt(rbulb**2 - (0.45 * rbulb) ** 2)
                y_n = cb[1] + 0.85 * rbulb  # the neck: just above the bulb, where it pinches first
                r_here = max(math.sqrt(max(rbulb**2 - (0.85 * rbulb) ** 2, 0)), r_c0 + (r_att - r_c0) * (y_n - y_c0) / max(y_att - y_c0, 1e-6))
                pinch = 1 - min(1.0, neck_radius(tau_b, 1.0) / r_here)
                waist = 0.4 * float(smoothstep(0.0, 0.7 * T_n, tau))  # the bulb first sinks, then draws in a waist

                def f(Q):
                    y = Q[..., 1]
                    rad = np.hypot(Q[..., 0] - cb[0], Q[..., 2] - cb[2])
                    sph = np.sqrt(np.clip(rbulb**2 - (y - cb[1]) ** 2, 0, None))
                    # the shoulder from the bulb up to the sheath, drawn in at its middle: a pendant past
                    # critical has a waist under the attachment, over the bulb (straight, it drew a cylinder)
                    tt = np.clip((y - y_c0) / max(y_att - y_c0, 1e-6), 0, 1)
                    cone = r_c0 + (r_att - r_c0) * tt - waist * r_c0 * np.sin(math.pi * tt) ** 1.5
                    cone = np.where(y >= y_c0, cone, 0.0)
                    r = np.maximum(sph, cone) * (1 - pinch * np.exp(-(((y - y_n) / 0.0005) ** 2)))
                    fr = rad - r
                    fr = np.where(y > y_att, np.maximum(fr, (y - y_att) * 3), fr)  # closes into the sheath
                    fr = np.where(y < cb[1] - rbulb, np.linalg.norm(Q - cb, axis=-1) - rbulb, fr)
                    return smin(f_top(Q), fr, 0.0005)

                centre = (c_top + cb) / 2
                rbound = np.linalg.norm(c_top - cb) / 2 + max(rb_top, rbulb) + 0.0008
            else:

                def f(Q):
                    fb = np.linalg.norm(Q - cb, axis=-1) - rbulb
                    xi = np.clip((y_top - Q[..., 1]) / L_th, 0, 1)
                    h = self._thread(xi, tau_b)
                    ft = np.hypot(Q[..., 0] - cb[0], Q[..., 2] - cb[2]) - h
                    # capped at both ends as one continuous field
                    ft = np.maximum(ft, np.maximum(Q[..., 1] - (y_top + 0.0009), (y_bot - 0.3 * rbulb) - Q[..., 1]))
                    # water joins water with a fillet (surface tension rounds every corner): smooth union
                    return smin(smin(f_top(Q), ft, 0.0007), fb, 0.0005 * min(1.0, tau_b / 0.01))

                centre = (c_top + cb) / 2
                rbound = np.linalg.norm(c_top - cb) / 2 + max(rb_top, rbulb) + 0.0005
            implicit(cv, cam, E, f, centre, rbound, leaf_img, opening, inner, self.tip.last_solid, self.tip.last_skin, trim)
        else:
            since = (tl - tb) % S.LOOP_P
            vol = m["pendant_v"](tl)
            sx, sy = 1.0, 1.0
            for bb in m["strikes"]:  # each bead that joins sets it ringing (its lowest mode, ~45 Hz)
                sm = (tl - bb["t_merge"]) % S.LOOP_P
                if sm < 0.8 and sm < since:  # (a drop that has since snapped is a new drop)
                    # a pendant this close to its limit is soft in its stretch mode: the joining
                    # bead's momentum sets the whole drop bobbing at ~15 Hz (six frames a cycle here),
                    # its share of the volume setting the stretch; water's viscosity damps it over
                    # ~R^2/(5 nu) = 0.5 s, the pinned contact line sooner: ~0.25 s
                    a = min(0.3 * bb["v"] / vol, 0.1) * math.exp(-sm / 0.25) * math.sin(2 * math.pi * 15 * sm)  # (at 0.2 the length stepped ~20 % between frames)
                    sx, sy = sx * (1 - a / 2), sy * (1 + a)
            if since < 0.15:
                # what stays is released from the bulb's weight: it springs up (the thread's water
                # running back into it) and rings in its lowest mode at its own capillary frequency,
                # damped by the contact line over a few cycles
                # (the drop held on the tip rings lower than a free one: its lowest attached mode,
                # ~30 Hz for this volume, three frames a cycle here; a free drop's 83 Hz would alias)
                f2 = 30.0
                # it starts stretched (the bulb was pulling it), springs up and rings; pressed against
                # the blade it can squat only a little (a deep squash about the tip lifted it behind the
                # blade, where it vanished for a frame)
                a = -0.2 * math.exp(-since / 0.06) * math.cos(2 * math.pi * f2 * since)
                a = min(a, 0.0)  # (even a 6 % squat lost its inverted world and highlight for a frame)
                sx, sy = sx * (1 + a / 2), sy * (1 - a)
                # (no lift of the whole drop: it stays pinned on the tip, the recoil is its shape;
                # lifted, it rode up into the blade and vanished behind it for a frame)
            k = self.tip.pick(vol)
            low = self.tip.lowest(k, off)
            r_eq = (3 * vol / (4 * math.pi)) ** (1 / 3)
            # scaled about where it hangs from the tip: the bulb stretches and squats below it, the
            # sheath round the tip stays put (scaled about its middle, the top rode up over the leaf)
            f_, c_, rb_, opening = self.tip.body(k, off, (sx, sy), about=self.tip.rest_hang + off)
            implicit(cv, cam, E, f_, c_, rb_, leaf_img, opening, inner, self.tip.last_solid, self.tip.last_skin, trim)
        # the drop that fell, and the satellite from its thread
        since = (tl - tb) % S.LOOP_P
        if since < 16 / S.FPSP:
            hb = self.hang(tb) - self.tip.rest_hang
            p0 = np.array([self.bulb0[0], self.bulb0[1] - 0.5 * S.NECK_A * (tb - tc) ** 2, self.bulb0[2]]) + hb
            v_tip = (self.hang(tb + 0.005) - self.hang(tb - 0.005)) / 0.01
            v0 = v_tip + S.DOWN * self.bulb_v
            cs = [p0 + v0 * tt + 0.5 * tt * tt * W.G * S.DOWN for tt in ((ts_ - tb) % S.LOOP_P for ts_ in shutter) if tt < 16 / S.FPSP]
            rf = self.r_bulb
            # it leaves stretched (prolate, the thread's pull) and rings between prolate and oblate at its
            # lowest mode's frequency; air and viscosity barely damp it over these frames
            e = 0.2 * math.exp(-since * 5 * 1.0e-6 / rf**2) * math.cos(2 * math.pi * math.sqrt(8 * W.GAMMA / (W.RHO * rf**3)) / (2 * math.pi) * since)
            if cs:
                ellipsoid(cv, cam, E, cs[0], (rf / math.sqrt(1 + e), rf * (1 + e), rf / math.sqrt(1 + e)), np.eye(3), blur=cs)
            s0 = self.sat0 + hb
            vs = v_tip + S.DOWN * 0.5 * self.bulb_v
            cs = [s0 + vs * tt + 0.5 * tt * tt * W.G * S.DOWN for tt in ((ts_ - tb) % S.LOOP_P for ts_ in shutter) if 0.001 < tt < 16 / S.FPSP]
            if cs:
                ellipsoid(cv, cam, E, cs[0], (self.r_sat,) * 3, np.eye(3), blur=cs)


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
    Ly = S.RAIN_V * S.LOOP_P  # the column repeats once a loop, so the rain loops and nothing repeats inside it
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
        # a moving drop's light over the exposure is its radiance times its own disc, whatever the
        # shutter: the streak only spreads it
        energy = lobe * math.pi * (size * ppm) ** 2 / (lo * lo)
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
        self.env = Env(self.cam, self.plate, self.far_blur)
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
        # the leaf's colour carried a little past its outline: the blade inside the hanging drop is
        # the leaf, wherever its slab lands (it reached past the rendered tip as the leaf swung, and
        # those rays took the background: a see-through ghost of a drop on some frames)
        k_ = int(31 * cam.s) | 1
        fill = cv2.blur(lrgb, (k_, k_)) / np.maximum(cv2.blur(la, (k_, k_)), 1e-4)[..., None]
        leaf_fill = np.where(la[..., None] > 0.5, leaf_img, fill).astype(np.float32)
        self.water.draw(t, cv, self.env, np.where(la[..., None] > 0.5, leaf_img, img).astype(np.float32), la.astype(np.float32), ld.astype(np.float32), leaf_fill)
        wrgb, wa = cv.down()
        rgb = lrgb * (1 - wa[..., None]) + wrgb
        a = la * (1 - wa) + wa
        dep = np.where(wa > 0.01, np.where(la > 0.01, ld, cam.focus), ld)
        rgb, a = depth_of_field(rgb, a, dep, cam)
        img = img * (1 - a[..., None]) + rgb
        # diffraction at f/22: the Airy core is ~1.6 px across on this sensor, so no highlight is a
        # single crisp pixel
        img = cv2.GaussianBlur(img, (0, 0), 0.55 * cam.s)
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
