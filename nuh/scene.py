"""The shot, as numbers: lens, leaf, water, and every value the loop moves by.

Plain numpy, no renderer: nuh.shot draws from it (nuh.blend_shot, the older
Blender build, keys its scene from it too). Units are metres and seconds; the
frame is y up with the camera on +z looking down -z.
"""

from __future__ import annotations

import math

import numpy as np

from . import drops as W
from .paint import fbm_tex, smooth

# ---------------------------------------------------------------- lens
FOCAL_MM = 100.0
SENSOR_MM = 36.0
FOCUS = 0.433  # m to the leaf: magnification 0.3, a 120 mm wide field at the leaf (16 px/mm)
CAM_Z = FOCUS
IMAGE_D = 1 / (1 / (FOCAL_MM / 1000) - 1 / FOCUS)  # the lens racked out to focus that close (thin lens)
HFOV_T = (SENSOR_MM / 2000) / IMAGE_D  # tan(half horizontal fov) at that focus
VFOV_T = HFOV_T * 1080 / 1920

# ---------------------------------------------------------------- leaf
LEAF_LEN = 0.086
LEAF_HALF_W = 0.0185
BASE_XY = (-0.0405, 0.0205)
TIP_XY = (0.0425, -0.0165)


def leaf_textures(nu=4096, nv=2048):
    """u along the leaf 0..1 (columns), v across -1..1 (rows). Returns
    (vein mask, height, translucency colour, front colour)."""
    u = np.linspace(0, 1, nu, dtype=np.float32)[None, :]
    v = np.linspace(-1, 1, nv, dtype=np.float32)[:, None]
    av = np.abs(v)
    hw = half_width(u)
    # distances in metres, for widths
    d = v * hw
    mid = np.exp(-(d / (0.00045 - 0.0003 * u)) ** 2)
    r = np.random.default_rng(5105)
    sec = np.zeros((nv, nu), np.float32)
    for sgn in (-1, 1):
        uk = 0.05 + (0.04 if sgn < 0 else 0.0)
        while uk < 0.9:
            curve = 0.17 + r.uniform(-0.02, 0.03)
            path = uk + curve * av**1.15 + 0.10 * smooth(0.62, 0.92, av)
            dist = (u - path) * LEAF_LEN
            width = (0.00016 - 0.00011 * av) * (1 - 0.45 * uk)
            m = (np.sign(v) == sgn) & (av > 0.01)
            sec += np.exp(-(dist / np.maximum(width, 0.00004)) ** 2) * smooth(0.95, 0.8, av) * m
            p2 = path + 0.042
            sec += 0.45 * np.exp(-(((u - p2) * LEAF_LEN) / np.maximum(width * 0.6, 0.00003)) ** 2) * smooth(0.75, 0.45, av) * smooth(0.05, 0.25, av) * m
            uk += r.uniform(0.072, 0.095)
    sec = np.clip(sec, 0, 1)
    # areoles: a Voronoi network
    import cv2

    seeds = np.full((nv, nu), 255, np.uint8)
    n = 9000
    seeds[(r.random(n) * nv).astype(int), (r.random(n) * nu).astype(int)] = 0
    dist_c, lab = cv2.distanceTransformWithLabels(seeds, cv2.DIST_L2, 5, labelType=cv2.DIST_LABEL_CCOMP)
    e = np.zeros(lab.shape, np.float32)
    e[:, 1:] += lab[:, 1:] != lab[:, :-1]
    e[1:, :] += lab[1:, :] != lab[:-1, :]
    tert = cv2.GaussianBlur((e > 0).astype(np.float32), (0, 0), 0.8)
    micro = cv2.resize(fbm_tex(1024, 512, 5103, base=120, octaves=3), (nu, nv))
    blot = cv2.resize(fbm_tex(512, 256, 5106, base=5, octaves=5), (nu, nv))
    veins = np.clip(mid + 0.9 * sec + 0.55 * tert, 0, 1)
    cells = cv2.resize(fbm_tex(2048, 1024, 5108, base=220, octaves=2), (nu, nv))
    patch = smooth(0.35, 0.75, cv2.resize(fbm_tex(512, 256, 5109, base=4, octaves=4), (nu, nv)))
    height = (0.6 * mid - 0.35 * sec - 0.25 * tert + 0.12 * micro + 0.045 * cells * patch).astype(np.float32)
    lam = np.array([0.10, 0.26, 0.03], np.float32)
    vein_c = np.array([0.24, 0.36, 0.09], np.float32)
    # light through the leaf is uneven: thicker and thinner tissue, and the shade of leaves above
    glow = (0.45 + 0.55 * u) * (0.75 + 0.35 * smooth(0.0, -1.0, v)) * (0.9 + 0.15 * blot)
    trans = lam * (0.82 + 0.3 * micro)[..., None] * (0.8 + 0.3 * blot)[..., None] * glow[..., None]
    trans = trans * (1 - veins[..., None] * 0.9) + vein_c * veins[..., None] * 0.9
    trans *= (1 + 0.5 * smooth(0.6, 1.0, av))[..., None]  # thinner margin
    front = np.array([0.025, 0.06, 0.012], np.float32) * (0.8 + 0.4 * micro)[..., None]
    front = front * (1 - veins[..., None] * 0.4) + np.array([0.06, 0.09, 0.03], np.float32) * veins[..., None] * 0.4
    return veins, height, trans, front


def half_width(u):
    u = np.clip(u, 0, 1)
    body = np.clip(np.sin(np.pi * u**0.8), 0, None) ** 0.85
    acum = 1 - smooth(0.84, 1.0, u) * 0.6
    base = 1 - 0.25 * smooth(0.1, 0.0, u)
    return LEAF_HALF_W * body * acum * base


def leaf_frame():
    b = np.array(BASE_XY, np.float64)
    t = np.array(TIP_XY, np.float64)
    ax = (t - b) / np.linalg.norm(t - b)
    perp = np.array([-ax[1], ax[0]])
    return b, ax, perp


_RNG = np.random.default_rng(5201)
_EN = _RNG.uniform(-1, 1, 512)
_NK = (_RNG.random(512) > 0.93).astype(float)


FPS = 24
LOOP_S = 8.0
LOOP_FRAMES = int(LOOP_S * FPS)
SLOW = 4  # shot at 96 fps, played at 24: one loop is 2 s of real time
FPSP = FPS * SLOW  # frames per second of real (physical) time
LOOP_P = LOOP_S / SLOW  # the loop in physical seconds
F0 = 1  # scene frame of loop frame 0

# ---------------------------------------------------------------- where the leaf hangs
H = np.array([-0.0585, 0.03, -0.0095])  # where the stalk leaves the branch
STEEPEN = math.radians(34.0)  # the leaf hangs a little steeper than the old frame
TILT = math.radians(50.0)  # its face turned up to the sky, so rain can land on it
TIP_PX = (1185, 650)  # where the tip sits in the frame
MOON_PX = (1560, 395)  # the moon, up and to the right of the tip
MOON_DEG = 7.0  # its apparent size
MOONLIGHT = 1.2  # the moon's light on the leaf (sun lamp, W/m2): low, as at night
MOON_STRENGTH = 0.42  # its brightness: below clipping, so its face keeps its detail
CLOUD_BAND = (0.2, -0.6, -12.0)  # a band of cloud across the moon: strength, offset (moon radii), angle (deg)
CLOUD_OFFSET = (3.1, 1.7, 0.0)  # moves the cloud pattern; chosen so a cloud edge crosses the moon
FSTOP = 22.0  # stopped well down, as macro often is: the moon and clouds keep their shapes
SHUTTER = 0.025  # of a frame: 1/3840 s. A splash is over within milliseconds and its droplets fly at
# metres a second: at 1/192 s each smeared into an invisible streak, at 1/960 s their glints into
# white sparks. Short, as splashes are filmed: droplets read as droplets.

# ---------------------------------------------------------------- water
THETA = math.radians(95)  # contact angle on the waxy leaf
TIP_U = 0.975  # the drop wets the drip tip's last 2.2 mm: its contact line is the loop where the
# blade (2.7 mm wide there) enters the water, and the tip's end hangs inside it (nuh.tipdrop)
BLADE_HALF = 0.0002  # m: half the blade's thickness with its meniscus, the loop's half-height
MERGE_U = TIP_U - 0.012  # a bead joins the drop when it reaches the wetted sheath, 1 mm above it
NECK_S = 0.03  # past critical, the drop stretches and necks for this long (s) before it snaps
NECK_A = 0.5 * 9.81  # how fast the bulb pulls away while it necks (m/s^2)
def terminal_velocity(d):
    """A raindrop's terminal speed (m/s) for its diameter d (m): Gunn & Kinzer's measurements, as
    fitted by Atlas et al. (1973)."""
    return 9.65 - 10.3 * math.exp(-600.0 * d)


def splash_keep(d, v, cos_inc=1.0):
    """The share of an impacting drop left on the leaf. Splashing goes by the normal part of the
    impact: past Mundo's threshold K = We^1/2 Re^1/4 > 57.7 (normal speed) it splashes, losing
    more the further past (up to 40 %); below it, it deposits."""
    vn = v * cos_inc
    we = 1000.0 * vn * vn * d / 0.072
    re = 1000.0 * vn * d / 1.0e-3
    k = math.sqrt(we) * re**0.25
    return 1.0 if k < 57.7 else 1.0 - 0.4 * min(1.0, (k - 57.7) / 100.0)


RAIN_D = 0.0018  # the rain's typical drop diameter (m) at 20 mm/h
RAIN_V = terminal_velocity(RAIN_D)  # the background rain's speed
# How hard it rains is not set by hand: it is what puts RAIN_HITS raindrops a loop on the
# leaf's catchment (its area seen from above), mechanics()["rain_rate"].
# The rain is its own render layer, far behind the leaf only: a drop within a metre of the lens
# crosses the frame in two or three frames and flashes. Each drop glows evenly (no refraction
# glints, which change shape every frame), cool white, and the develop sets how strong it reads.
RAIN_NEAR, RAIN_FAR = 4.0, 20.0  # metres behind the leaf: a range of depths, so of sizes and speeds
RAIN_BASE = 0.3  # a drop's glow away from the moon, against its glow in line with it
SPLASH_KEEP = 0.6  # share left on the leaf by a raindrop that splashes hard (splash_keep sets each)
LEAF_AREAL = 0.19  # leaf mass per area, kg/m^2 (0.25 mm thick)
LEAF_FREQ = 1.8  # Hz, the leaf swinging on its stalk
LEAF_ZETA = 0.06
# what strikes the leaf in one loop: loop frame (it lands 0.8 of a frame in, so the next exposure
# catches the splash as it spreads), where on the leaf
# (u along, v across), radius, and speed. Raindrops arrive at their terminal speed; under a tree
# most of the water reaching a low leaf drips off the leaves above it, so a canopy drip falls
# ~0.4 m and lands at sqrt(2 g h), slower and bigger. Each leaves a bead that runs to the tip;
# the one marked snap takes the hanging drop past what surface tension can hold.
CANOPY_V = math.sqrt(2 * 9.81 * 0.4)
STRIKES = [
    dict(frame=14, uv=(0.84, 0.22), r=0.00085, v=terminal_velocity(0.0017)),  # frames 14 and 112: each lands in step with the swing it finds, so its kick shows
    # a drip off a smaller leaf above (its drip tip sheds less than this one's 14 mm3)
    dict(frame=60, uv=(0.82, 0.30), r=0.0012, v=CANOPY_V, canopy=True),
    dict(frame=112, uv=(0.90, 0.30), r=0.0010, v=terminal_velocity(0.0020), snap=True),
    # a drop forming on the lower edge, fed by the rivulet that runs down it: it hangs off the
    # margin and swells for `grow` frames, until its weight along the edge beats what pins it and
    # it slides (frame) down the edge to the tip. Too small to fall off on its own (Bond 0.07).
    dict(frame=100, uv=(0.86, -0.95), r=0.00065, v=0.0, margin=True, grow=120),
]
RAIN_HITS = sum(1 for sk in STRIKES if not sk.get("canopy") and not sk.get("margin"))


def rot(axis, ang):
    a = np.asarray(axis, float)
    a = a / np.linalg.norm(a)
    K = np.array([[0, -a[2], a[1]], [a[2], 0, -a[0]], [-a[1], a[0], 0]])
    return np.eye(3) + math.sin(ang) * K + (1 - math.cos(ang)) * K @ K


_b, _ax, _perp = leaf_frame()
_RZ = rot((0, 0, 1), -STEEPEN)
R0 = rot(_RZ @ np.array([_ax[0], _ax[1], 0.0]), -TILT) @ _RZ


# ---------------------------------------------------------------- the leaf surface


def leaf_old(U, V):
    """The leaf at rest in its build frame (y up, camera on +z), as in nuh.cycles_leaf."""
    b, ax, perp = _b, _ax, _perp
    u = np.clip(U, 0, 1)
    x = u * 40
    i = np.floor(x).astype(int) % 511
    f = x - np.floor(x)
    f = f * f * (3 - 2 * f)
    en40 = _EN[i] * (1 - f) + _EN[i + 1] * f
    x2 = u * 200
    i2 = x2.astype(int) % 511
    nk = _NK[i2] * np.sin(np.pi * (x2 - np.floor(x2)))
    av = np.abs(V)
    hw = half_width(u) * (1 + 0.012 * en40 * av**6 - 0.02 * nk * av**10)
    s = np.sin(np.pi * u)
    lift = -0.0012 * s
    cup = -0.0045 * V * V * (0.3 + 0.7 * s)
    curl = 0.0035 * smooth(0.78, 1.0, av) ** 2 * s
    turn = -0.008 * np.maximum(-V, 0) * s**0.5
    tilt = -0.006 * u
    x9 = u * 9 + 3
    i9 = np.floor(x9).astype(int) % 511
    f9 = x9 - np.floor(x9)
    f9 = f9 * f9 * (3 - 2 * f9)
    en9 = _EN[i9] * (1 - f9) + _EN[i9 + 1] * f9
    rib = 0.00035 * np.exp(-((V * hw) / 0.0007) ** 2) * (1 - 0.7 * u)
    wave = 0.0004 * av**4 * en9
    X = b[0] + ax[0] * u * LEAF_LEN + perp[0] * V * hw
    Y = b[1] + ax[1] * u * LEAF_LEN + perp[1] * V * hw
    Z = lift + cup + curl + turn + tilt + rib + wave
    return np.stack([X, Y, Z], -1)


def local(U, V):
    """Hinge-local position: what the leaf's vertices are under the hinge."""
    return leaf_old(U, V) - H


def world(U, V, R=R0):
    """Position in the y-up frame for a hinge rotation R."""
    return H + local(U, V) @ R.T


def frame_at(u, v, R=R0):
    """Point, unit normal (toward the camera side) and tangents at (u, v)."""
    e = 1e-4
    p = world(np.array(u), np.array(v), R)
    pu = (world(np.array(min(u + e, 1.0)), np.array(v), R) - world(np.array(max(u - e, 0.0)), np.array(v), R)) / (min(u + e, 1.0) - max(u - e, 0.0))
    pv = (world(np.array(u), np.array(min(v + e, 1.0)), R) - world(np.array(u), np.array(max(v - e, -1.0)), R)) / (min(v + e, 1.0) - max(v - e, -1.0))
    n = np.cross(pu, pv)
    n /= np.linalg.norm(n)
    if n[2] < 0:
        n = -n
    return p, n, pu, pv


DOWN = np.array([0.0, -1.0, 0.0])


# ---------------------------------------------------------------- the camera


def camera_xy():
    tip = world(np.array(1.0), np.array(0.0))
    d = CAM_Z - tip[2]
    sx = (TIP_PX[0] - 960) / 960 * HFOV_T * d
    sy = (540 - TIP_PX[1]) / 540 * VFOV_T * d
    return float(tip[0] - sx), float(tip[1] - sy)


# ---------------------------------------------------------------- mechanics


def bead_path(u0, v0, ds=5e-5):
    """Steepest descent over the leaf from (u0, v0); then along the lower
    edge, downhill, to the tip. Returns a list of (u, v)."""
    u, v = u0, v0
    pts = [(u, v)]
    for _ in range(4000):
        p, n, pu, pv = frame_at(u, v)
        gt = DOWN - DOWN.dot(n) * n
        J = np.stack([pu, pv], 1)
        d, *_ = np.linalg.lstsq(J, gt, rcond=None)
        step = ds / max(np.linalg.norm(J @ d), 1e-12)
        u, v = u + d[0] * step, v + d[1] * step
        pts.append((u, v))
        if abs(v) >= 0.94 or u >= 0.995:
            break
    if u < 0.995:  # along the edge to the tip, the edge's lowest point (asserted)
        sgn = math.copysign(1.0, v)
        uu = np.linspace(u, 0.996, max(int((0.996 - u) / 0.0008), 2))
        vv = np.full_like(uu, sgn * 0.94)
        y = world(uu, vv)[:, 1]
        drop_ = y[0] - y
        assert drop_[-1] > 0 and np.all(drop_[len(drop_) // 3 :] > -2e-4), "the tip is not downhill along the edge"
        pts += list(zip(uu.tolist(), vv.tolist())) + [(1.0, 0.0)]
    return pts


WET_HYST = 0.3  # in the rivulet's wet track a drop is held back far less: pinning on a wetted
# surface (receding against advancing angle) is a fraction of what it is on dry wax


def tip_rc():
    """When the drop lets go depends on the length of its contact line (Tate's law: surface
    tension along it holds the weight), so the release volume is that of a ring of the same
    perimeter as the slit-shaped loop around the blade."""
    m1, m2 = world(np.array(TIP_U), np.array(1.0)), world(np.array(TIP_U), np.array(-1.0))
    a, b = np.linalg.norm(m1 - m2) / 2, BLADE_HALF
    perim = math.pi * (3 * (a + b) - math.sqrt((3 * a + b) * (a + 3 * b)))  # Ramanujan
    return perim / (2 * math.pi)


def strike_slide(uv, v_bead, seed, wet=False):
    """A bead's path from the strike to the hanging drop, and its slide along it."""
    path = bead_path(*uv)
    P = np.array([world(np.array(u), np.array(v)) for u, v in path])
    seg = np.linalg.norm(np.diff(P, axis=0), axis=1)
    s_at = np.concatenate([[0], np.cumsum(seg)])
    L = float(s_at[-1])
    gal = np.concatenate([[-W.G * (P[1, 1] - P[0, 1]) / max(seg[0], 1e-9)], -W.G * np.diff(P[:, 1]) / np.maximum(seg, 1e-9)])
    on_edge = np.array([abs(v) > 0.9 or u > 0.97 for u, v in path], float)
    veins = np.random.default_rng(seed).uniform(-1, 1, 400)

    def along_g(s):
        return float(np.interp(s, s_at, gal))

    def hyst(s):
        k = s / 0.0014
        i = int(k) % 399
        f = k - int(k)
        nz = veins[i] * (1 - f) + veins[i + 1] * f
        # pinning is a force along the contact line (~V^1/3), weight goes as V: per unit mass it falls
        # as V^-2/3, so a big bead slides more freely than a small one
        base = np.interp(s, s_at, 5.2 - 1.9 * on_edge) * (WET_HYST if wet else 1.0) * (v_bead / 3e-9) ** (-2 / 3)
        return min(base * (1 + 0.32 * nz), 0.8 * along_g(s))

    us = np.array([u for u, _ in path])
    reach = float(s_at[np.argmax(us >= MERGE_U)]) if (us >= MERGE_U).any() else L - 0.004  # it joins the drop at its sheath
    ts, ss = W.slide(reach, along_g, start_speed=0.06, hyst=hyst, drag=160.0)
    return dict(path=path, P=P, s_at=s_at, L=L, ts=ts, ss=ss, v=v_bead)


def mechanics(verbose=False):
    """Every number the loop moves by. Times are physical seconds into the loop."""
    strikes = []
    for i, sk in enumerate(STRIKES):
        v_rain = 4 / 3 * math.pi * sk["r"] ** 3
        margin = sk.get("margin", False)
        t_imp = (sk["frame"] + (0.0 if margin else 0.8)) / FPSP
        p_, n_, _, _ = frame_at(*sk["uv"])
        keep = 1.0 if margin else splash_keep(2 * sk["r"], sk["v"], abs(float(n_ @ DOWN)))
        b = strike_slide(sk["uv"], keep * v_rain, 8101 + i, wet=margin)
        p, n, _, _ = frame_at(*sk["uv"])
        b.update(t_imp=t_imp, t_merge=t_imp + float(b["ts"][-1]), v_rain=v_rain, r=sk["r"], p_imp=p, n_imp=n, frame=sk["frame"],
                 speed=sk["v"], canopy=sk.get("canopy", False), snap=sk.get("snap", False), margin=margin, keep=keep,
                 grow=sk.get("grow", 0) / FPSP)
        assert b["t_merge"] < LOOP_P, f"strike {i}: its bead must merge inside the loop"
        strikes.append(b)
    last = next(b for b in strikes if b["snap"])
    t_c = last["t_merge"]  # the hanging drop passes critical
    # it snaps about NECK_S later; the instant is put where the shutter is closed (the next 0.6 of a
    # frame), so no exposure straddles it
    # the instant is put 0.1 of a frame after an exposure (the shutter is open 0.025 of it): the last
    # frame before it catches the thread a millisecond from breaking, as thin as it gets
    t_b = (math.floor((t_c + NECK_S) * FPSP) + 0.1) / FPSP
    fam = W.pendant_family(tip_rc())
    from . import tipdrop

    v_crit = tipdrop.critical()  # the 3D shape on the slanted tip: the largest volume it holds
    v_total = v_crit + 0.6 * last["v"]
    v_fall = W.FALL_FRACTION * v_total
    v_rest = v_total - v_fall
    others = sum(b["v"] for b in strikes if b is not last)
    q = (v_crit - 0.4 * last["v"] - others - v_rest) / (LOOP_P - (t_b - t_c))  # runoff from higher up the leaf
    assert q >= 0, "the beads alone overfill the hanging drop"

    def pendant_v(t):
        """Volume hanging at the tip; during the neck, the whole drop."""
        t = t % LOOP_P
        if t_c <= t < t_b:
            return v_total
        since = (t - t_b) % LOOP_P
        v = v_rest + q * since
        for b in strikes:
            if b is not last and (b["t_merge"] - t_b) % LOOP_P <= since:
                v += b["v"]
        return v

    def bead_s(b, t):
        t = t % LOOP_P
        if t < b["t_imp"] or t >= b["t_merge"]:
            return None
        return float(np.interp(t - b["t_imp"], b["ts"], b["ss"]))

    for b in strikes:
        if b is not last:
            assert pendant_v(b["t_merge"] + 1e-4) < v_crit, "an earlier bead would already take it past critical"
    # the leaf on its stalk
    U, V = np.meshgrid(np.linspace(0, 1, 161), np.linspace(-1, 1, 81))
    Pg = world(U, V)
    du, dv = 1 / 160, 2 / 80
    Pu = np.gradient(Pg, du, axis=1)
    Pv = np.gradient(Pg, dv, axis=0)
    dA = np.linalg.norm(np.cross(Pu, Pv), axis=-1) * du * dv
    dm = dA * LEAF_AREAL
    centroid = (Pg * dm[..., None]).sum((0, 1)) / dm.sum()
    _, n_c, _, _ = frame_at(0.55, 0.0)
    A = np.cross(centroid - H, n_c)
    A /= np.linalg.norm(A)
    r = Pg - H
    rperp = r - (r @ A)[..., None] * A
    inertia = float((dm * (rperp**2).sum(-1)).sum())
    tip = world(np.array(TIP_U), np.array(0.0))
    nrm = np.cross(Pu, Pv)
    nl = np.linalg.norm(nrm, axis=-1)
    catch = float((dA * np.abs(nrm @ DOWN) / np.where(nl > 0, nl, 1)).sum())  # the leaf seen from above, m^2
    rain_drop = 4 / 3 * math.pi * float(np.mean([sk["r"] ** 3 for sk in STRIKES if not sk.get("canopy") and not sk.get("margin")]))
    rain_rate = RAIN_HITS / (catch * LOOP_P)  # drops per m^2 per s

    def torque_of(m, p):
        return float(A @ np.cross(p - H, m * W.G * DOWN))

    def torque(t):
        tq = torque_of(W.RHO * pendant_v(t), tip)
        for b in strikes:
            s = bead_s(b, t)
            if s is not None:
                tq += torque_of(W.RHO * b["v"], b["P"][min(np.searchsorted(b["s_at"], s), len(b["P"]) - 1)])
        return tq

    tq_mean = float(np.mean([torque(t) for t in np.linspace(0, LOOP_P, 1601)[:-1]]))
    kicks = []
    for b in strikes:
        vel = b["speed"] * DOWN
        vn = vel.dot(b["n_imp"]) * b["n_imp"]
        J = W.RHO * b["v_rain"] * (vn + 0.3 * (vel - vn))  # momentum the leaf takes: all the normal part, some of the rest
        b["kick"] = float(A @ np.cross(b["p_imp"] - H, J))
        kicks.append((b["t_imp"], b["kick"]))
    times = np.arange(LOOP_FRAMES + 1) / FPSP
    fine = np.arange(LOOP_FRAMES * 4 + 1) / (FPSP * 4)  # quarter frames, for the motion-blur keys
    th, k = W.swing(fine, inertia, LEAF_FREQ, LEAF_ZETA, lambda t: torque(t) - tq_mean, kicks)
    mech = dict(
        strikes=strikes, t_c=t_c, t_b=t_b, neck=t_b - t_c, v_crit=v_crit, v_total=v_total, v_fall=v_fall, v_rest=v_rest, q=q, fam=fam,
        A=A, inertia=inertia, k=k, theta=th, fine=fine, times=times, pendant_v=pendant_v, bead_s=bead_s,
        catch=catch, rain_rate=rain_rate, rain_drop=rain_drop,
    )
    if verbose:
        tipdisp = np.abs(th) * np.linalg.norm(tip - H)
        for i, b in enumerate(strikes):
            inc = math.degrees(math.acos(abs(b["n_imp"] @ DOWN)))
            what = (f"edge drop {i}: {b['v_rain'] * 1e9:.1f} mm3, formed on the margin over {b['grow']:.2f} s (screen {b['grow'] * SLOW:.1f} s), slides at {b['t_imp']:.2f} s (screen {b['t_imp'] * SLOW:.1f} s); " if b["margin"] else
                    f"{'canopy drip' if b['canopy'] else 'raindrop'} {i}: {b['v_rain'] * 1e9:.1f} mm3 at {b['speed']:.1f} m/s at {b['t_imp']:.2f} s (screen {b['t_imp'] * SLOW:.1f} s), {inc:.0f} deg off the normal, keeps {b['keep'] * 100:.0f} %; ")
            print(what + f"bead {b['v'] * 1e9:.2f} mm3 runs {b['L'] * 1e3:.1f} mm, merges at {b['t_merge']:.2f} s (screen {b['t_merge'] * SLOW:.1f} s)")
        print(f"hanging drop: critical {v_crit * 1e9:.2f} mm3, taken to {v_total * 1e9:.2f}; necks {(t_b - t_c) * 1e3:.0f} ms and snaps at {t_b:.2f} s (screen {t_b * SLOW:.1f} s); "
              f"falls {v_fall * 1e9:.2f}, stays {v_rest * 1e9:.2f}; runoff {q * 1e9:.2f} mm3/s")
        print("water in: the beads above, plus runoff and the edge drop, both fed by drips landing on the leaf's upper half (out of frame)")
        print(f"rain: {RAIN_HITS} raindrops a loop on the leaf's {catch * 1e4:.1f} cm2 seen from above: {rain_rate:.0f} drops/m2/s, "
              f"{rain_rate * rain_drop * 3.6e6:.1f} mm/h; the leaf sheds {v_fall * 1e9:.1f} mm3 every {LOOP_S} s on screen")
        print(f"leaf: inertia {inertia:.3g} kg m2, stiffness {k:.3g} N m/rad, mass {dm.sum() * 1e3:.2f} g; "
              f"natural frequency {LEAF_FREQ:g} Hz, damping ratio {LEAF_ZETA:g}; weight torques are r x m g about the stalk axis, "
              f"so the leaf's tilt is in them")
        print(f"swing: max {math.degrees(np.abs(th).max()):.2f} deg, tip moves up to {tipdisp.max() * 1e3:.2f} mm; loop end {math.degrees(th[-1]):.3f} vs start {math.degrees(th[0]):.3f}")
        evs = sorted([(b["t_imp"], f"{'edge drop slides' if b['margin'] else 'strike'} {i}") for i, b in enumerate(strikes)] + [(t_b, "snap")])
        for j, (t0, lab) in enumerate(evs):
            t1 = evs[j + 1][0] if j + 1 < len(evs) else LOOP_P
            w = (fine >= t0) & (fine < min(t1, t0 + 0.6))  # up to the next event, so each is its own
            print(f"  after {lab}: tip swings {np.ptp(th[w]) * np.linalg.norm(tip - H) * 1e3:.2f} mm peak to peak")
    return mech


def neck_profile(x, z, stage):
    """The critical hanging drop, stage (0..1) of the way through necking: the bulb
    pulls down, the water above it thins to a thread. Contact stays put."""
    tau = stage * NECK_S
    d = 0.5 * NECK_A * tau * tau
    thin = 0.93 * stage**1.3
    ie = int(np.argmax(x))
    x2, z2 = x.copy(), z.copy()
    z2[: ie + 1] -= d
    w = (z[ie + 1 :] - z[ie]) / (z[-1] - z[ie])
    z2[ie + 1 :] = z[ie + 1 :] - d * (1 - w)
    x2[ie + 1 :] = np.maximum(x[ie + 1 :] * (1 - thin * np.sin(np.pi * np.clip(w, 0, 1)) ** 0.6), 4e-5)
    x2[-1] = x[-1]
    return x2, z2
