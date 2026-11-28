"""The leaf in the rain, built and run in Blender.

    python -m nuh.blend_shot --save                     # build output/nuh/blend/nuh_leaf.blend
    python -m nuh.blend_shot --raw --frames 0:192       # the loop as linear EXR, for PhotoCraft
    python -m nuh.blend_shot --still 60                 # one frame with Blender's own preview grade
    python -m nuh.blend_shot --mechanics                # print the physics numbers

Blender does the scene, the motion (keyframes on a hinge, the drops and a
shape-keyed hanging drop, every value from the physics in nuh.drops), the
rain and the splash (Blender particle simulations under real gravity) and
the optics (Cycles' thin-lens camera). With --raw it writes each frame as
linear 32-bit EXR and stops there: PhotoCraft develops it (nuh.photocraft).
Without --raw, a preview grade in Blender's compositor is applied. The saved
.blend opens and plays in Blender as it is.

World axes are Blender's: z up, gravity -z, metres. The geometry is written
in a frame where y is up and the camera looks down -z, then hung under one
root empty turned 90 degrees, so both read the same.

The loop's story (8 s on screen, 4x slow motion: 2 s of real time, seamless):
  ~1.0 s  a raindrop strikes the leaf: the stalk takes its momentum and the
          leaf swings and rings down; spray flies off; a bead is left
  then    the bead slides down the steep leaf to its lower edge and along it
          to the tip, jerking where veins pin it
  merge   the hanging drop, already near the largest shape surface tension
          can hold, takes the bead, necks and lets go; 62 % falls, the rest
          stays; the leaf, lighter at its tip, springs up
  rest    water running down the leaf from above (a film too thin to see)
          swells the hanging drop back to where the loop began
"""

from __future__ import annotations

import argparse
import json
import math
import sys
import time
from pathlib import Path

import bpy
import cv2
import numpy as np
from mathutils import Matrix, Quaternion, Vector

from . import cycles_leaf as C
from . import drops as W
from .paint import smooth

ROOT_DIR = Path(__file__).resolve().parent.parent
OUT = ROOT_DIR / "output" / "nuh"
BLEND_DIR = OUT / "blend"
BLEND = BLEND_DIR / "nuh_leaf.blend"
FRAMES = OUT / "frames"
RAW = OUT / "raw"  # linear EXR straight from Cycles
RAW_RAIN = OUT / "raw_rain"  # the rain layer, the same way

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
SHUTTER = 0.5  # of a frame: 180 degrees at 96 fps, 1/192 s: rain draws streaks

# ---------------------------------------------------------------- water
THETA = math.radians(95)  # contact angle on the waxy leaf
TIP_RC = 0.0006  # contact radius of the hanging drop, around the drip tip
TIP_U = 0.985  # it hangs from 1.3 mm up the tip: the tip's end is inside the drop
NECK_S = 0.03  # past critical, the drop stretches and necks for this long (s) before it snaps
NECK_A = 0.5 * 9.81  # how fast the bulb pulls away while it necks (m/s^2)
RAIN_V = 6.8  # a raindrop's terminal speed, m/s
# How hard it rains is not set by hand: it is what puts RAIN_HITS raindrops a loop on the
# leaf's catchment (its area seen from above), mechanics()["rain_rate"].
# The rain is its own render layer, far behind the leaf only: a drop within a metre of the lens
# crosses the frame in two or three frames and flashes. Each drop glows evenly (no refraction
# glints, which change shape every frame), cool white, and the develop sets how strong it reads.
RAIN_NEAR, RAIN_FAR = 2.5, 6.0  # metres behind the leaf
RAIN_BASE = 0.3  # a drop's glow away from the moon, against its glow in line with it
SPLASH_KEEP = 0.6  # share of it left on the leaf as a bead
LEAF_AREAL = 0.19  # leaf mass per area, kg/m^2 (0.25 mm thick)
LEAF_FREQ = 1.8  # Hz, the leaf swinging on its stalk
LEAF_ZETA = 0.06
# what strikes the leaf in one loop: loop frame (it lands a quarter frame in), where on the leaf
# (u along, v across), radius, and speed. Raindrops arrive at their terminal speed; under a tree
# most of the water reaching a low leaf drips off the leaves above it, so a canopy drip falls
# ~0.4 m and lands at sqrt(2 g h), slower and bigger. Each leaves a bead that runs to the tip;
# the one marked snap takes the hanging drop past what surface tension can hold.
CANOPY_V = math.sqrt(2 * 9.81 * 0.4)
STRIKES = [
    dict(frame=10, uv=(0.84, 0.22), r=0.00085, v=RAIN_V),
    dict(frame=40, uv=(0.82, 0.30), r=0.00125, v=CANOPY_V, canopy=True),
    dict(frame=120, uv=(0.90, 0.30), r=0.0010, v=RAIN_V, snap=True),
    dict(frame=165, uv=(0.93, 0.10), r=0.0010, v=CANOPY_V, canopy=True),
]
RAIN_HITS = sum(1 for sk in STRIKES if not sk.get("canopy"))


def rot(axis, ang):
    a = np.asarray(axis, float)
    a = a / np.linalg.norm(a)
    K = np.array([[0, -a[2], a[1]], [a[2], 0, -a[0]], [-a[1], a[0], 0]])
    return np.eye(3) + math.sin(ang) * K + (1 - math.cos(ang)) * K @ K


_b, _ax, _perp = C.leaf_frame()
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
    en40 = C._EN[i] * (1 - f) + C._EN[i + 1] * f
    x2 = u * 200
    i2 = x2.astype(int) % 511
    nk = C._NK[i2] * np.sin(np.pi * (x2 - np.floor(x2)))
    av = np.abs(V)
    hw = C.half_width(u) * (1 + 0.012 * en40 * av**6 - 0.02 * nk * av**10)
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
    en9 = C._EN[i9] * (1 - f9) + C._EN[i9 + 1] * f9
    rib = 0.00035 * np.exp(-((V * hw) / 0.0007) ** 2) * (1 - 0.7 * u)
    wave = 0.0004 * av**4 * en9
    X = b[0] + ax[0] * u * C.LEAF_LEN + perp[0] * V * hw
    Y = b[1] + ax[1] * u * C.LEAF_LEN + perp[1] * V * hw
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
    d = C.CAM_Z - tip[2]
    sx = (TIP_PX[0] - 960) / 960 * C.HFOV_T * d
    sy = (540 - TIP_PX[1]) / 540 * C.VFOV_T * d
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


def strike_slide(uv, v_bead, seed):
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
        base = np.interp(s, s_at, 5.2 - 1.9 * on_edge)
        return min(base * (1 + 0.32 * nz), 0.8 * along_g(s))

    reach = L - 0.0025  # it merges when it touches the hanging drop
    ts, ss = W.slide(reach, along_g, start_speed=0.06, hyst=hyst, drag=160.0)
    return dict(path=path, P=P, s_at=s_at, L=L, ts=ts, ss=ss, v=v_bead)


def mechanics(verbose=False):
    """Every number the loop moves by. Times are physical seconds into the loop."""
    strikes = []
    for i, sk in enumerate(STRIKES):
        v_rain = 4 / 3 * math.pi * sk["r"] ** 3
        t_imp = (sk["frame"] + 0.25) / FPSP
        b = strike_slide(sk["uv"], SPLASH_KEEP * v_rain, 8101 + i)
        p, n, _, _ = frame_at(*sk["uv"])
        b.update(t_imp=t_imp, t_merge=t_imp + float(b["ts"][-1]), v_rain=v_rain, r=sk["r"], p_imp=p, n_imp=n, frame=sk["frame"],
                 speed=sk["v"], canopy=sk.get("canopy", False), snap=sk.get("snap", False))
        assert b["t_merge"] < LOOP_P, f"strike {i}: its bead must merge inside the loop"
        strikes.append(b)
    last = next(b for b in strikes if b["snap"])
    t_c = last["t_merge"]  # the hanging drop passes critical
    # it snaps about NECK_S later; the instant is put where the shutter is closed (the next 0.6 of a
    # frame), so no exposure straddles it
    t_b = (math.floor((t_c + NECK_S) * FPSP) + 0.6) / FPSP
    fam = W.pendant_family(TIP_RC)
    v_crit = fam[-1][0]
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
    rain_drop = 4 / 3 * math.pi * float(np.mean([sk["r"] ** 3 for sk in STRIKES if not sk.get("canopy")]))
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
            print(f"{'canopy drip' if b['canopy'] else 'raindrop'} {i}: {b['v_rain'] * 1e9:.1f} mm3 at {b['speed']:.1f} m/s at {b['t_imp']:.2f} s (screen {b['t_imp'] * SLOW:.1f} s), {inc:.0f} deg off the normal; "
                  f"bead {b['v'] * 1e9:.2f} mm3 runs {b['L'] * 1e3:.1f} mm, merges at {b['t_merge']:.2f} s (screen {b['t_merge'] * SLOW:.1f} s)")
        print(f"hanging drop: critical {v_crit * 1e9:.2f} mm3, taken to {v_total * 1e9:.2f}; necks {(t_b - t_c) * 1e3:.0f} ms and snaps at {t_b:.2f} s (screen {t_b * SLOW:.1f} s); "
              f"falls {v_fall * 1e9:.2f}, stays {v_rest * 1e9:.2f}; runoff {q * 1e9:.2f} mm3/s")
        print(f"rain: {RAIN_HITS} raindrops a loop on the leaf's {catch * 1e4:.1f} cm2 seen from above: {rain_rate:.0f} drops/m2/s, "
              f"{rain_rate * rain_drop * 3.6e6:.1f} mm/h; the leaf sheds {v_fall * 1e9:.1f} mm3 every {LOOP_S} s on screen")
        print(f"leaf: inertia {inertia:.3g} kg m2, stiffness {k:.3g} N m/rad, mass {dm.sum() * 1e3:.2f} g")
        print(f"swing: max {math.degrees(np.abs(th).max()):.2f} deg, tip moves up to {tipdisp.max() * 1e3:.2f} mm; loop end {math.degrees(th[-1]):.3f} vs start {math.degrees(th[0]):.3f}")
        for lab, t0 in [(f"strike {i}", b["t_imp"]) for i, b in enumerate(strikes)] + [("snap", t_b)]:
            w = (fine >= t0) & (fine < t0 + 0.6)
            print(f"  after {lab}: tip swings {np.ptp(th[w]) * np.linalg.norm(tip - H) * 1e3:.2f} mm peak to peak")
    return mech


# ---------------------------------------------------------------- textures, written once as files Blender loads


def textures():
    tex = BLEND_DIR / "tex"
    meta = tex / "meta.json"
    if not meta.exists():
        tex.mkdir(parents=True, exist_ok=True)
        veins, height, trans, front = C.leaf_textures()
        lo, hi = float(height.min()), float(height.max())
        for name, a in (("leaf_trans", trans), ("leaf_front", front), ("leaf_height", (height - lo) / (hi - lo))):
            a = np.clip(a, 0, 1)
            if a.ndim == 2:
                a = np.repeat(a[..., None], 3, 2)
            cv2.imwrite(str(tex / f"{name}.png"), cv2.cvtColor((a * 65535 + 0.5).astype(np.uint16), cv2.COLOR_RGB2BGR))
        meta.write_text(json.dumps({"height_range": hi - lo}))
    return tex, json.loads(meta.read_text())


def load_image(path):
    img = bpy.data.images.load(str(path))
    img.colorspace_settings.name = "Non-Color"
    return img


def leaf_material():
    tex, meta = textures()
    m = bpy.data.materials.new("leaf")
    m.use_nodes = True
    nt = m.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    ts = {}
    for name in ("leaf_trans", "leaf_front", "leaf_height"):
        t = nt.nodes.new("ShaderNodeTexImage")
        t.image = load_image(tex / f"{name}.png")
        t.interpolation = "Cubic"
        ts[name] = t
    bump = nt.nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = 1.0
    bump.inputs["Distance"].default_value = 0.00015 * meta["height_range"]
    nt.links.new(ts["leaf_height"].outputs["Color"], bump.inputs["Height"])
    pr = nt.nodes.new("ShaderNodeBsdfPrincipled")
    nt.links.new(ts["leaf_front"].outputs["Color"], pr.inputs["Base Color"])
    pr.inputs["Roughness"].default_value = 0.28
    pr.inputs["Coat Weight"].default_value = 1.0
    pr.inputs["Coat Roughness"].default_value = 0.13
    nt.links.new(bump.outputs["Normal"], pr.inputs["Normal"])
    nt.links.new(bump.outputs["Normal"], pr.inputs["Coat Normal"])
    tr = nt.nodes.new("ShaderNodeBsdfTranslucent")
    nt.links.new(ts["leaf_trans"].outputs["Color"], tr.inputs["Color"])
    nt.links.new(bump.outputs["Normal"], tr.inputs["Normal"])
    mix = nt.nodes.new("ShaderNodeMixShader")
    mix.inputs["Fac"].default_value = 0.38
    nt.links.new(pr.outputs["BSDF"], mix.inputs[1])
    nt.links.new(tr.outputs["BSDF"], mix.inputs[2])
    nt.links.new(mix.outputs["Shader"], out.inputs["Surface"])
    return m


# ---------------------------------------------------------------- building


def collection(name):
    """A collection under the scene: "set" holds everything but the rain, "rain" the rain."""
    sc = bpy.context.scene
    c = bpy.data.collections.get(name) or bpy.data.collections.new(name)
    if c.name not in sc.collection.children:
        sc.collection.children.link(c)
    return c


def link(o, parent=None, coll="set"):
    collection(coll).objects.link(o)
    if parent is not None:
        o.parent = parent
    return o


def mesh_object(name, verts, faces, mat, parent=None, smooth_=True):
    me = bpy.data.meshes.new(name)
    me.from_pydata([tuple(map(float, v)) for v in verts], [], faces)
    if smooth_:
        for p in me.polygons:
            p.use_smooth = True
    me.materials.append(mat)
    o = bpy.data.objects.new(name, me)
    o.visible_shadow = False  # water on the front of the leaf must not shade the light coming through it
    return link(o, parent)


def sphere_mesh(name, r, segs=32, rings=16):
    verts = [(0, 0, r)]
    for i in range(1, rings):
        a = math.pi * i / rings
        for j in range(segs):
            f = 2 * math.pi * j / segs
            verts.append((r * math.sin(a) * math.cos(f), r * math.sin(a) * math.sin(f), r * math.cos(a)))
    verts.append((0, 0, -r))
    faces = [(0, 1 + j, 1 + (j + 1) % segs) for j in range(segs)]
    for i in range(rings - 2):
        r0, r1 = 1 + i * segs, 1 + (i + 1) * segs
        faces += [(r0 + j, r1 + j, r1 + (j + 1) % segs, r0 + (j + 1) % segs) for j in range(segs)]
    last, c = 1 + (rings - 2) * segs, len(verts) - 1
    faces += [(last + j, c, last + (j + 1) % segs) for j in range(segs)]
    return verts, faces


def surface_rotation(n, downhill):
    """Rotation taking local z to n and local x to the downhill direction."""
    z = Vector(n).normalized()
    x = Vector(downhill) - z * Vector(downhill).dot(z)
    if x.length < 1e-9:
        x = z.orthogonal()
    x.normalize()
    y = z.cross(x)
    return Matrix((x, y, z)).transposed().to_quaternion()


def local_frame(u, v):
    """Hinge-local point, normal and downhill direction (for the rest pose)."""
    p, n, _, _ = frame_at(u, v)
    down_l = R0.T @ DOWN
    n_l = R0.T @ n
    return p, local(np.array(u), np.array(v)), n_l, down_l - down_l.dot(n_l) * n_l, n


def build(samples=96, scale=100):
    C.clear()
    sc = bpy.context.scene
    sc.render.engine = "CYCLES"
    sc.cycles.device = "CPU"
    sc.cycles.samples = samples
    sc.cycles.use_denoising = True
    sc.cycles.denoiser = "OPENIMAGEDENOISE"
    sc.cycles.denoising_prefilter = "ACCURATE"
    sc.cycles.denoising_input_passes = "RGB_ALBEDO_NORMAL"
    sc.cycles.max_bounces = 16
    sc.cycles.transmission_bounces = 16
    sc.cycles.glossy_bounces = 6
    sc.cycles.caustics_refractive = True
    sc.cycles.caustics_reflective = True
    sc.cycles.blur_glossy = 0.3
    sc.render.resolution_x, sc.render.resolution_y = 1920, 1080
    sc.render.resolution_percentage = scale
    sc.render.fps = FPS
    sc.render.use_motion_blur = True
    sc.render.motion_blur_shutter = SHUTTER
    sc.render.motion_blur_position = "START"
    sc.frame_start, sc.frame_end = F0, F0 + LOOP_FRAMES - 1
    sc.gravity = (0, 0, -W.G)
    sc.view_settings.view_transform = "AgX"
    sc.view_settings.look = "AgX - Medium High Contrast"
    sc.view_settings.exposure = 0.9
    sc.render.image_settings.file_format = "PNG"
    sc.render.image_settings.color_depth = "16"
    sc.render.image_settings.color_mode = "RGB"

    root = bpy.data.objects.new("root", None)  # y-up build frame -> Blender's z-up
    root.rotation_euler = (math.pi / 2, 0, 0)
    link(root)

    cx, cy = camera_xy()
    cam_o = Vector((cx, cy, C.CAM_Z))
    md = C.ndc_dir(*MOON_PX)  # the moon's direction from the camera, build frame
    md_world = Vector((md.x, -md.z, md.y))

    # world: a dim night sky, brighter toward the moon
    w = bpy.data.worlds.new("night")
    sc.world = w
    w.use_nodes = True
    wnt = w.node_tree
    bg = wnt.nodes["Background"]
    tc = wnt.nodes.new("ShaderNodeTexCoord")
    dot = wnt.nodes.new("ShaderNodeVectorMath")
    dot.operation = "DOT_PRODUCT"
    dot.inputs[1].default_value = tuple(md_world)
    wnt.links.new(tc.outputs["Generated"], dot.inputs[0])
    mx_ = wnt.nodes.new("ShaderNodeMath")
    mx_.operation = "MAXIMUM"
    mx_.inputs[1].default_value = 0.0
    pw = wnt.nodes.new("ShaderNodeMath")
    pw.operation = "POWER"
    pw.inputs[1].default_value = 60.0
    wnt.links.new(dot.outputs["Value"], mx_.inputs[0])
    wnt.links.new(mx_.outputs[0], pw.inputs[0])
    mixc = wnt.nodes.new("ShaderNodeMix")
    mixc.data_type = "RGBA"
    mixc.inputs["A"].default_value = (0.0025, 0.0045, 0.012, 1)
    mixc.inputs["B"].default_value = (0.03, 0.045, 0.08, 1)
    wnt.links.new(pw.outputs[0], mixc.inputs["Factor"])
    wnt.links.new(mixc.outputs["Result"], bg.inputs["Color"])

    # camera: 100 mm macro, focused on the bead's path
    mech = mechanics()
    path0 = mech["strikes"][0]["path"]
    mid_u, mid_v = path0[len(path0) // 2]
    focus_pt = world(np.array(mid_u), np.array(mid_v))
    cam_d = bpy.data.cameras.new("macro")
    cam_d.lens = C.FOCAL_MM
    cam_d.sensor_width = C.SENSOR_MM
    cam_d.sensor_fit = "HORIZONTAL"
    cam_d.clip_start = 0.01
    cam_d.clip_end = 500
    cam_d.dof.use_dof = True
    cam_d.dof.focus_distance = float(C.CAM_Z - focus_pt[2])
    cam_d.dof.aperture_fstop = FSTOP
    cam_d.dof.aperture_blades = 0
    cam = link(bpy.data.objects.new("cam", cam_d), root)
    cam.location = cam_o
    sc.camera = cam

    # the moon, drawn large as through a long lens (true size, half a degree, the macro lens would
    # blur into a plain disc): its seas and highlands survive the blur, softened
    moon_r = 120.0 * math.tan(math.radians(MOON_DEG / 2))
    mv, mf = sphere_mesh("moon", moon_r, 192, 96)
    moon = mesh_object("moon", mv, mf, moon_material(moon_r), root)
    moon.location = cam_o + md * 120.0
    moon.rotation_euler = (0.3, -0.5, 0.2)
    moon.visible_diffuse = False  # its light reaches the leaf as the moonlight lamp
    clouds(root, cam_o, md)
    sun_d = bpy.data.lights.new("moonlight", "SUN")
    sun_d.energy = MOONLIGHT
    sun_d.color = (0.78, 0.86, 1.0)
    sun_d.angle = math.radians(0.52)
    sun = link(bpy.data.objects.new("moonlight", sun_d), root)
    sun.rotation_mode = "QUATERNION"
    sun.rotation_quaternion = Vector((0, 0, 1)).rotation_difference(md)
    # the tree behind: wet leaves at real distances
    r = np.random.default_rng(6201)
    back_mat = bpy.data.materials.new("backleaf")
    back_mat.use_nodes = True
    nt = back_mat.node_tree
    nt.nodes.clear()
    o_ = nt.nodes.new("ShaderNodeOutputMaterial")
    pr = nt.nodes.new("ShaderNodeBsdfPrincipled")
    pr.inputs["Base Color"].default_value = (0.01, 0.02, 0.006, 1)
    pr.inputs["Roughness"].default_value = 0.6
    pr.inputs["Coat Weight"].default_value = 0.12  # wet, but a sheen: a mirror coat threw the bright clouds back as hot spots
    pr.inputs["Coat Roughness"].default_value = 0.3
    tl = nt.nodes.new("ShaderNodeBsdfTranslucent")
    tl.inputs["Color"].default_value = (0.05, 0.12, 0.02, 1)
    mxs = nt.nodes.new("ShaderNodeMixShader")
    mxs.inputs["Fac"].default_value = 0.5
    nt.links.new(pr.outputs[0], mxs.inputs[1])
    nt.links.new(tl.outputs[0], mxs.inputs[2])
    # a leaf's outline, not a rectangle: pointed at both ends, widest a little below the middle
    tco = nt.nodes.new("ShaderNodeTexCoord")
    sxy = nt.nodes.new("ShaderNodeSeparateXYZ")
    nt.links.new(tco.outputs["Object"], sxy.inputs[0])
    x2 = nt.nodes.new("ShaderNodeMath")
    x2.operation = "MULTIPLY"
    x2.inputs[1].default_value = 2.0
    nt.links.new(sxy.outputs[0], x2.inputs[0])
    sq_ = nt.nodes.new("ShaderNodeMath")
    sq_.operation = "POWER"
    sq_.inputs[1].default_value = 2.0
    nt.links.new(x2.outputs[0], sq_.inputs[0])
    om = nt.nodes.new("ShaderNodeMath")
    om.operation = "SUBTRACT"
    om.inputs[0].default_value = 1.0
    nt.links.new(sq_.outputs[0], om.inputs[1])
    cl = nt.nodes.new("ShaderNodeMath")
    cl.operation = "MAXIMUM"
    cl.inputs[1].default_value = 0.0
    nt.links.new(om.outputs[0], cl.inputs[0])
    hw_ = nt.nodes.new("ShaderNodeMath")
    hw_.operation = "POWER"
    hw_.inputs[1].default_value = 1.1
    nt.links.new(cl.outputs[0], hw_.inputs[0])
    hw2 = nt.nodes.new("ShaderNodeMath")
    hw2.operation = "MULTIPLY"
    hw2.inputs[1].default_value = 0.5
    nt.links.new(hw_.outputs[0], hw2.inputs[0])
    ay = nt.nodes.new("ShaderNodeMath")
    ay.operation = "ABSOLUTE"
    nt.links.new(sxy.outputs[1], ay.inputs[0])
    inside = nt.nodes.new("ShaderNodeMath")
    inside.operation = "LESS_THAN"
    nt.links.new(ay.outputs[0], inside.inputs[0])
    nt.links.new(hw2.outputs[0], inside.inputs[1])
    clear_ = nt.nodes.new("ShaderNodeBsdfTransparent")
    cut = nt.nodes.new("ShaderNodeMixShader")
    nt.links.new(inside.outputs[0], cut.inputs["Fac"])
    nt.links.new(clear_.outputs[0], cut.inputs[1])
    nt.links.new(mxs.outputs[0], cut.inputs[2])
    nt.links.new(cut.outputs[0], o_.inputs["Surface"])
    water = C.water_material()
    # the branch, fixed
    bark = C.simple_material("bark", (0.03, 0.028, 0.018), rough=0.6, coat=0.6)
    bnt = bark.node_tree
    nz = bnt.nodes.new("ShaderNodeTexNoise")
    nz.inputs["Scale"].default_value = 900.0
    nz.inputs["Detail"].default_value = 8.0
    bb = bnt.nodes.new("ShaderNodeBump")
    bb.inputs["Strength"].default_value = 0.8
    bb.inputs["Distance"].default_value = 0.0004
    bnt.links.new(nz.outputs["Fac"], bb.inputs["Height"])
    bnt.links.new(bb.outputs["Normal"], [n for n in bnt.nodes if n.bl_idname == "ShaderNodeBsdfPrincipled"][0].inputs["Normal"])
    curve = bpy.data.curves.new("branch", "CURVE")
    curve.dimensions = "3D"
    curve.bevel_depth = 0.0028
    sp = curve.splines.new("BEZIER")
    sp.bezier_points.add(2)
    for bp, p in zip(sp.bezier_points, [(-0.075, 0.005, -0.012), (-0.058, 0.03, -0.01), (-0.045, 0.06, -0.008)]):
        bp.co = p
        bp.handle_left_type = bp.handle_right_type = "AUTO"
    br = link(bpy.data.objects.new("branch", curve), root)
    br.data.materials.append(bark)
    tree(root, cam_o, back_mat, bark, water)
    skyline(root, cam_o)

    # the hinge: the stalk's flex. Leaf, stalk and the water on the leaf ride it.
    hinge = link(bpy.data.objects.new("hinge", None), root)
    hinge.location = tuple(H)
    hinge.rotation_mode = "QUATERNION"
    hinge.rotation_quaternion = Matrix(R0.tolist()).to_quaternion()
    pet = bpy.data.curves.new("petiole", "CURVE")
    pet.dimensions = "3D"
    pet.bevel_depth = 0.0007
    sp = pet.splines.new("BEZIER")
    sp.bezier_points.add(2)
    base = leaf_old(np.array(0.0), np.array(0.0))
    inside = leaf_old(np.array(0.04), np.array(0.0))
    mid_pt = np.array([(-0.0585 + base[0]) / 2 + 0.002, (0.03 + base[1]) / 2 + 0.003, (-0.0095 + base[2]) / 2])
    for bp, p, rad in zip(sp.bezier_points, [H, mid_pt, inside], (1.25, 0.95, 0.35)):
        bp.co = tuple(np.asarray(p) - H)
        bp.radius = rad
        bp.handle_left_type = bp.handle_right_type = "AUTO"
    po = link(bpy.data.objects.new("petiole", pet), hinge)
    pmat = C.simple_material("petiole", (0.03, 0.05, 0.014), rough=0.45, coat=0.4)
    po.data.materials.append(pmat)

    nu, nv = 420, 140
    Ug, Vg = np.meshgrid(np.linspace(0, 1, nu + 1), np.linspace(-1, 1, nv + 1))
    verts = local(Ug, Vg).reshape(-1, 3)
    faces = []
    for j in range(nv):
        for i in range(nu):
            a = j * (nu + 1) + i
            faces.append((a, a + 1, a + nu + 2, a + nu + 1))
    me = bpy.data.meshes.new("leaf")
    me.vertices.add(len(verts))
    me.vertices.foreach_set("co", verts.astype(np.float32).ravel())
    me.loops.add(len(faces) * 4)
    me.loops.foreach_set("vertex_index", np.array(faces, np.int32).ravel())
    me.polygons.add(len(faces))
    me.polygons.foreach_set("loop_start", np.arange(0, len(faces) * 4, 4, dtype=np.int32))
    me.update()
    uv = me.uv_layers.new(name="UVMap")
    vi = np.array(faces, np.int32).ravel()
    J_, I_ = np.divmod(vi, nu + 1)
    uv.data.foreach_set("uv", np.stack([I_ / nu, J_ / nv], 1).astype(np.float32).ravel())
    me.polygons.foreach_set("use_smooth", np.ones(len(faces), bool))
    me.materials.append(leaf_material())
    leaf = link(bpy.data.objects.new("leaf", me), hinge)
    col = leaf.modifiers.new("collision", "COLLISION")
    leaf.collision.use_particle_kill = True

    # drops resting on the leaf: small enough that hysteresis pins them, none on the track the bead clears
    path_p = np.array([local(np.array(u), np.array(v)) for b in mech["strikes"] for u, v in b["path"]])
    r = np.random.default_rng(6401)
    made = 0
    for k in range(400):
        if made >= 44:
            break
        u = float(r.uniform(0.2, 0.95))
        v = float(r.uniform(-0.85, 0.85))
        vol = (float(r.random()) ** 2.2) * 2.3e-9 + 0.03e-9
        R = W.cap_radius(vol, THETA)
        _, pl, nl, downl, _ = local_frame(u, v)
        if np.min(np.linalg.norm(path_p - pl, axis=1)) < R + 0.0015:
            continue
        if np.linalg.norm(pl - local(np.array(TIP_U), np.array(0.0))) < 0.0045:  # beside the hanging drop it would have merged into it
            continue
        slope = float(np.linalg.norm(downl))
        dv_, df_ = W.sessile_mesh(vol, THETA, slope)
        o = mesh_object(f"drop{made}", dv_, df_, water, hinge)
        o.location = tuple(pl)
        o.rotation_mode = "QUATERNION"
        o.rotation_quaternion = surface_rotation(nl, downl)
        made += 1

    # the moving water
    beads, raindrops = [], []
    for i, st_ in enumerate(mech["strikes"]):
        bv, bf = W.sessile_mesh(st_["v"], THETA, 0.9)
        bo = mesh_object(f"bead{i}", bv, bf, water, hinge)
        bo.rotation_mode = "QUATERNION"
        beads.append(bo)
        rv, rf = sphere_mesh(f"raindrop{i}", st_["r"])
        raindrops.append(mesh_object(f"raindrop{i}", rv, rf, water, root))
    fam = mech["fam"]
    vols = [f[0] for f in fam]
    lo_i = max(0, int(np.searchsorted(vols, mech["v_rest"] * 0.9)) - 1)
    pick = np.unique(np.linspace(lo_i, len(fam) - 1, 14).astype(int))
    profiles = [W.resample_profile(fam[i][1], fam[i][2], 72) for i in pick]
    xc, zc = profiles[-1]
    necks = [neck_profile(xc, zc, k / 3) for k in (1, 2, 3)]
    pf, shapes = W.pendant_mesh(profiles + necks)
    pend = mesh_object("pendant", shapes[0], pf, water, root)
    pend.shape_key_add(name="Basis")
    for i, sv in zip(list(pick) + ["neck1", "neck2", "neck3"], shapes):
        name = i if isinstance(i, str) else f"v{fam[i][0] * 1e9:.2f}"
        sk = pend.shape_key_add(name=name)
        sk.data.foreach_set("co", np.array(sv, np.float32).ravel())
    pend["volumes_mm3"] = [float(fam[i][0] * 1e9) for i in pick]
    r_fall = (3 * mech["v_fall"] / (4 * math.pi)) ** (1 / 3)
    fv, ff = sphere_mesh("falling", r_fall, 48, 24)
    falling = mesh_object("falling", fv, ff, water, root)
    sv_, sf_ = sphere_mesh("satellite", 0.0003, 16, 8)
    satellite = mesh_object("satellite", sv_, sf_, water, root)

    animate(sc, mech, hinge, beads, pend, falling, satellite, raindrops, (xc, zc))
    particles(sc, root, mech, cx, cy, water)
    layers(sc)
    compositor(sc)
    sc.frame_set(F0)
    return sc


def moon_material(radius):
    """Seas (dark basalt) and highlands from large-scale noise on the sphere, with finer mottling.
    Noise scales are per moon radius."""
    m = bpy.data.materials.new("moon")
    m.use_nodes = True
    nt = m.node_tree
    nt.nodes.clear()
    N, L = nt.nodes, nt.links
    tc = N.new("ShaderNodeTexCoord")
    big = N.new("ShaderNodeTexNoise")
    big.inputs["Scale"].default_value = 1.1 / radius
    big.inputs["Detail"].default_value = 3.0
    big.inputs["Roughness"].default_value = 0.5
    L.new(tc.outputs["Object"], big.inputs["Vector"])
    seas = N.new("ShaderNodeMapRange")
    seas.interpolation_type = "SMOOTHSTEP"
    seas.inputs["From Min"].default_value = 0.47
    seas.inputs["From Max"].default_value = 0.56
    seas.inputs["To Min"].default_value = 1.0
    seas.inputs["To Max"].default_value = 0.36
    L.new(big.outputs["Fac"], seas.inputs["Value"])
    fine = N.new("ShaderNodeTexNoise")
    fine.inputs["Scale"].default_value = 6.0 / radius
    fine.inputs["Detail"].default_value = 8.0
    L.new(tc.outputs["Object"], fine.inputs["Vector"])
    mott = N.new("ShaderNodeMapRange")
    mott.inputs["To Min"].default_value = 0.85
    mott.inputs["To Max"].default_value = 1.12
    L.new(fine.outputs["Fac"], mott.inputs["Value"])
    alb = N.new("ShaderNodeMath")
    alb.operation = "MULTIPLY"
    L.new(seas.outputs["Result"], alb.inputs[0])
    L.new(mott.outputs["Result"], alb.inputs[1])
    col = N.new("ShaderNodeMix")
    col.data_type = "RGBA"
    col.inputs["A"].default_value = (0, 0, 0, 1)
    col.inputs["B"].default_value = (0.82, 0.88, 1.0, 1)
    L.new(alb.outputs[0], col.inputs["Factor"])
    em = N.new("ShaderNodeEmission")
    em.inputs["Strength"].default_value = MOON_STRENGTH
    L.new(col.outputs["Result"], em.inputs["Color"])
    out = N.new("ShaderNodeOutputMaterial")
    L.new(em.outputs[0], out.inputs["Surface"])
    return m


# ---------------------------------------------------------------- the tree and the land behind

KEEP_CLEAR = [((1185, 650), 230), ((1560, 395), 270)]  # pixels: the hanging drop, the moon


def to_px(p, cam_o):
    d = Vector(p) - cam_o
    return 960 + d.x / -d.z / C.HFOV_T * 960, 540 - d.y / -d.z / C.VFOV_T * 540


def at_px(px, py, depth, cam_o):
    """The point at image pixel (px, py), depth metres behind the leaf."""
    d = C.ndc_dir(px, py)
    return cam_o + d * ((C.CAM_Z + depth) / -d.z)


def px_size(length, p, cam_o):
    """How many pixels a length at p spans."""
    return length / ((cam_o.z - p.z) * 2 * C.HFOV_T) * 1920


def clear_of_subject(p, cam_o, pad=0.0):
    x, y = to_px(p, cam_o)
    return all(math.hypot(x - cx_, y - cy_) > r_ + pad for (cx_, cy_), r_ in KEEP_CLEAR)


def bezier(name, pts, radius, mat, root, radii=None):
    cu = bpy.data.curves.new(name, "CURVE")
    cu.dimensions = "3D"
    cu.bevel_depth = radius
    cu.bevel_resolution = 3
    sp = cu.splines.new("BEZIER")
    sp.bezier_points.add(len(pts) - 1)
    for k, (bp, p) in enumerate(zip(sp.bezier_points, pts)):
        bp.co = tuple(p)
        bp.handle_left_type = bp.handle_right_type = "AUTO"
        bp.radius = radii[k] if radii else 1.0
    o = link(bpy.data.objects.new(name, cu), root)
    o.data.materials.append(mat)
    return o


# branches of the leaf's own tree: (start px, end px, depth behind the leaf in m, radius m).
# They come in from the frame's edges, as a tree's limbs would, and carry twigs and leaves of
# the same kind as the one in focus.
BRANCHES = [
    ((-120, 60), (640, 220), 1.4, 0.008),
    ((-120, 480), (600, 600), 1.8, 0.010),
    ((-120, 940), (880, 860), 2.4, 0.013),
    ((420, -120), (260, 480), 2.0, 0.009),
    ((2060, 1010), (1440, 920), 2.8, 0.012),
    ((2060, -100), (1900, 80), 2.2, 0.008),
]


def tree(root, cam_o, leaf_mat, bark, water):
    """Limbs, twigs and leaves behind the leaf in focus, and a trunk to the left."""
    rng = np.random.default_rng(7310)
    card_v, card_f = [(-0.5, -0.5, 0), (0.5, -0.5, 0), (0.5, 0.5, 0), (-0.5, 0.5, 0)], [(0, 1, 2, 3)]
    bead_v, bead_f = sphere_mesh("bb", 1.0, 12, 6)
    down = Vector(DOWN)
    n_leaf = 0

    def leaf(base, axis, length):
        nonlocal n_leaf
        axis = axis.normalized()
        centre = base + axis * (length * 0.55)
        if not clear_of_subject(centre, cam_o, pad=40 + 0.6 * px_size(length, centre, cam_o)):
            return
        n_leaf += 1
        o = mesh_object(f"tleaf{n_leaf}", card_v, card_f, leaf_mat, root)
        # face: turned up toward the sky, rolled at random about the leaf's axis
        side = axis.cross(Vector((0, 1, 0)))
        if side.length < 1e-3:
            side = Vector((1, 0, 0))
        side.normalize()
        up = side.cross(axis).normalized()
        roll = float(rng.uniform(-0.9, 0.9))
        nrm = (up * math.cos(roll) + side * math.sin(roll)).normalized()
        y = nrm.cross(axis).normalized()
        o.matrix_basis = Matrix.Translation(centre) @ Matrix((
            (axis.x * length, y.x * length * 0.38, nrm.x, 0),
            (axis.y * length, y.y * length * 0.38, nrm.y, 0),
            (axis.z * length, y.z * length * 0.38, nrm.z, 0),
            (0, 0, 0, 1)))
        o.modifiers.new("sub", "SUBSURF")
        if rng.random() < 0.5:  # wet: a few beads on its face
            for j in range(int(rng.integers(1, 4))):
                bo = mesh_object(f"tleaf{n_leaf}_b{j}", bead_v, bead_f, water, root)
                bo.location = centre + axis * float(rng.uniform(-0.3, 0.3)) * length + nrm * 0.002
                bo.scale = (float(rng.uniform(0.0012, 0.0025)),) * 3

    for bi, ((x0, y0), (x1, y1), depth, rad) in enumerate(BRANCHES):
        a, b = at_px(x0, y0, depth, cam_o), at_px(x1, y1, depth * 0.92, cam_o)
        span = (b - a).length
        sag = down * span * 0.06
        pts = [a + (b - a) * t + sag * math.sin(math.pi * t) + Vector((0, 0, float(rng.uniform(-0.1, 0.1)) * span * t)) for t in (0, 0.35, 0.7, 1.0)]
        bezier(f"limb{bi}", pts, rad, bark, root, radii=[1.0, 0.8, 0.6, 0.35])
        along = (b - a).normalized()
        t = float(rng.uniform(0.15, 0.25))
        side_ = 1
        while t < 1.0:
            p0 = a + (b - a) * t + sag * math.sin(math.pi * t)
            side_ = -side_
            perp = along.cross(Vector((0, 0, 1))).normalized() * side_
            tw_dir = (along * 0.7 + perp * 0.6 + down * 0.25 + Vector((0, 0, float(rng.uniform(-0.4, 0.4))))).normalized()
            tw_len = float(rng.uniform(0.12, 0.24))
            p1 = p0 + tw_dir * tw_len
            if not clear_of_subject(p1, cam_o, pad=40):
                t += float(rng.uniform(0.11, 0.17))
                continue
            bezier(f"twig{bi}_{t:.2f}", [p0, p0 + tw_dir * tw_len * 0.5 + down * 0.01, p1], rad * 0.3, bark, root, radii=[1.0, 0.7, 0.4])
            k = 0
            for u in np.arange(0.25, 1.0, 0.2):
                base = p0 + tw_dir * tw_len * float(u)
                k += 1
                sgn = 1 if k % 2 else -1
                lperp = tw_dir.cross(Vector((0, 0, 1))).normalized() * sgn
                ax = tw_dir * 0.5 + lperp * 0.6 + down * float(rng.uniform(0.3, 0.8))
                leaf(base, ax, float(rng.uniform(0.075, 0.11)))
            leaf(p1, tw_dir + down * 0.6, float(rng.uniform(0.08, 0.11)))  # the twig's end leaf
            t += float(rng.uniform(0.11, 0.17))

    # a trunk off to the left, a few metres back: what the limbs belong to
    tb = at_px(260, 1300, 7.0, cam_o)
    tt = at_px(150, -250, 7.4, cam_o)
    fork = tb + (tt - tb) * 0.62
    bezier("trunk", [tb, tb + (tt - tb) * 0.4 + Vector((0.08, 0, 0)), fork, tt], 0.24, bark, root, radii=[1.0, 0.92, 0.8, 0.7])
    bezier("trunk_fork", [fork, fork + Vector((0.35, 0.6, 0.1)), at_px(560, -250, 7.6, cam_o)], 0.13, bark, root, radii=[1.0, 0.8, 0.6])
    print(f"tree: {n_leaf} leaves on {len(BRANCHES)} limbs", flush=True)


def skyline(root, cam_o):
    """Wooded land on the horizon: a ridge and, nearer, the edge of a wood, as silhouettes of
    tree crowns. We look out from a slope, so their tops sit a little below eye level. Haze
    lifts the farther one toward the sky."""
    rng = np.random.default_rng(4407)
    for name, dist, top, crown, height, haze in (
        ("ridge", 100.0, 800, (220, 380), (90, 170), (0.022, 0.028, 0.045)),
        ("wood", 75.0, 900, (300, 520), (140, 260), (0.006, 0.008, 0.012)),
    ):
        xs = np.linspace(-300, 2220, 600)
        prof = np.full_like(xs, float(top))
        x = -300.0
        while x < 2220:
            w = float(rng.uniform(*crown))
            h = float(rng.uniform(*height))
            t = np.clip(1 - ((xs - x) / (w / 2)) ** 2, 0, None)
            prof = np.minimum(prof, top - h * np.sqrt(t) * (1 + 0.08 * np.sin(xs / 9.0 + x)))
            x += w * float(rng.uniform(0.45, 0.8))
        near_tip = np.clip(1 - np.abs(xs - KEEP_CLEAR[0][0][0]) / 320, 0, 1)  # nothing tall behind the drop
        prof = np.maximum(prof, 780 * near_tip + prof * (1 - near_tip))
        verts, faces = [], []
        for k_, (px, py) in enumerate(zip(xs, prof)):
            verts += [tuple(at_px(px, py, dist, cam_o)), tuple(at_px(px, 1500, dist, cam_o))]
            if k_:
                faces.append((2 * k_ - 2, 2 * k_ - 1, 2 * k_ + 1, 2 * k_))
        m = C.simple_material(name, None, emission=haze, strength=1.0)
        mesh_object(name, verts, faces, m, root, smooth_=False)


def clouds(root, cam_o, md, dist=110.0):
    """Night clouds between us and the moon: a sheet 110 m out, transparent where the sky is
    clear, moonlit where it is not, brightest on thin edges near the moon (the silver lining).
    The lens, focused at 33 cm, blurs it by ~2 degrees, as it would."""
    w_, h_ = 2 * dist * C.HFOV_T * 1.6, 2 * dist * C.VFOV_T * 1.6
    centre = cam_o + Vector((0, 0, -dist))
    me = bpy.data.meshes.new("clouds")
    me.from_pydata([(-0.5, -0.5, 0), (0.5, -0.5, 0), (0.5, 0.5, 0), (-0.5, 0.5, 0)], [], [(0, 1, 2, 3)])
    m = bpy.data.materials.new("clouds")
    m.use_nodes = True
    nt = m.node_tree
    nt.nodes.clear()
    N, L = nt.nodes, nt.links
    out = N.new("ShaderNodeOutputMaterial")
    tc = N.new("ShaderNodeTexCoord")
    sep = N.new("ShaderNodeSeparateXYZ")
    L.new(tc.outputs["Object"], sep.inputs[0])
    vec = N.new("ShaderNodeCombineXYZ")  # metres on the sheet, stretched sideways: layered night cloud
    for i, k in ((0, w_ * 0.45), (1, h_ * 1.0)):
        mul = N.new("ShaderNodeMath")
        mul.operation = "MULTIPLY"
        mul.inputs[1].default_value = k / 10.0
        L.new(sep.outputs[i], mul.inputs[0])
        L.new(mul.outputs[0], vec.inputs[i])
    vec.inputs[2].default_value = 0.0
    off = N.new("ShaderNodeVectorMath")
    off.operation = "ADD"
    off.inputs[1].default_value = CLOUD_OFFSET
    L.new(vec.outputs[0], off.inputs[0])
    nz = N.new("ShaderNodeTexNoise")
    nz.inputs["Scale"].default_value = 1.1
    nz.inputs["Detail"].default_value = 9.0
    nz.inputs["Roughness"].default_value = 0.62
    nz.inputs["Distortion"].default_value = 0.35
    L.new(off.outputs[0], nz.inputs["Vector"])
    dens = N.new("ShaderNodeMapRange")
    dens.interpolation_type = "SMOOTHSTEP"
    dens.inputs["From Min"].default_value = 0.47
    dens.inputs["From Max"].default_value = 0.66
    # a band of cloud drawn across the moon: added to the noise, so it keeps the clouds' texture
    hit0 = cam_o + md * (dist / abs(md.z))
    r_m = dist * math.tan(math.radians(MOON_DEG / 2))
    amp, offs, ang = CLOUD_BAND
    a_ = math.radians(ang)
    nrm = (-math.sin(a_), math.cos(a_), 0.0)
    p0 = (hit0.x - centre.x + nrm[0] * offs * r_m, hit0.y - centre.y + nrm[1] * offs * r_m, 0.0)
    mxy_m = N.new("ShaderNodeCombineXYZ")
    for i, k in ((0, w_), (1, h_)):
        mm = N.new("ShaderNodeMath")
        mm.operation = "MULTIPLY"
        mm.inputs[1].default_value = k
        L.new(sep.outputs[i], mm.inputs[0])
        L.new(mm.outputs[0], mxy_m.inputs[i])
    rel = N.new("ShaderNodeVectorMath")
    rel.operation = "SUBTRACT"
    rel.inputs[1].default_value = p0
    L.new(mxy_m.outputs[0], rel.inputs[0])
    dd = N.new("ShaderNodeVectorMath")
    dd.operation = "DOT_PRODUCT"
    dd.inputs[1].default_value = nrm
    L.new(rel.outputs[0], dd.inputs[0])
    dsc = N.new("ShaderNodeMath")
    dsc.operation = "DIVIDE"
    dsc.inputs[1].default_value = 0.9 * r_m
    L.new(dd.outputs["Value"], dsc.inputs[0])
    d2 = N.new("ShaderNodeMath")
    d2.operation = "POWER"
    d2.inputs[1].default_value = 2.0
    L.new(dsc.outputs[0], d2.inputs[0])
    ng_ = N.new("ShaderNodeMath")
    ng_.operation = "MULTIPLY"
    ng_.inputs[1].default_value = -1.0
    L.new(d2.outputs[0], ng_.inputs[0])
    ex = N.new("ShaderNodeMath")
    ex.operation = "EXPONENT"
    L.new(ng_.outputs[0], ex.inputs[0])
    band = N.new("ShaderNodeMath")
    band.operation = "MULTIPLY_ADD"
    band.inputs[1].default_value = amp
    L.new(ex.outputs[0], band.inputs[0])
    L.new(nz.outputs["Fac"], band.inputs[2])
    L.new(band.outputs[0], dens.inputs["Value"])
    # distance from the moon on the sheet
    hit = cam_o + md * (dist / abs(md.z))
    mxy = ((hit.x - centre.x) / w_, (hit.y - centre.y) / h_, 0.0)
    dv = N.new("ShaderNodeVectorMath")
    dv.operation = "DISTANCE"
    dv.inputs[1].default_value = mxy
    L.new(tc.outputs["Object"], dv.inputs[0])
    rr = N.new("ShaderNodeMath")
    rr.operation = "MULTIPLY"
    rr.inputs[1].default_value = w_ / 6.0  # glow falls off over ~6 m of sheet
    L.new(dv.outputs["Value"], rr.inputs[0])
    sq = N.new("ShaderNodeMath")
    sq.operation = "POWER"
    sq.inputs[1].default_value = 2.0
    L.new(rr.outputs[0], sq.inputs[0])
    one = N.new("ShaderNodeMath")
    one.operation = "ADD"
    one.inputs[1].default_value = 1.0
    L.new(sq.outputs[0], one.inputs[0])
    glow = N.new("ShaderNodeMath")
    glow.operation = "DIVIDE"
    glow.inputs[0].default_value = 1.0
    L.new(one.outputs[0], glow.inputs[1])
    # silver lining: thin cloud (density near 0.5) lit most
    inv = N.new("ShaderNodeMath")
    inv.operation = "SUBTRACT"
    inv.inputs[0].default_value = 1.0
    L.new(dens.outputs["Result"], inv.inputs[1])
    thin = N.new("ShaderNodeMath")
    thin.operation = "MULTIPLY"
    L.new(dens.outputs["Result"], thin.inputs[0])
    L.new(inv.outputs[0], thin.inputs[1])
    lin = N.new("ShaderNodeMath")
    lin.operation = "MULTIPLY_ADD"
    lin.inputs[1].default_value = 5.0
    lin.inputs[2].default_value = 0.3
    L.new(thin.outputs[0], lin.inputs[0])
    lit = N.new("ShaderNodeMath")
    lit.operation = "MULTIPLY"
    L.new(lin.outputs[0], lit.inputs[0])
    L.new(glow.outputs[0], lit.inputs[1])
    col = N.new("ShaderNodeMix")
    col.data_type = "RGBA"
    col.inputs["A"].default_value = (0.006, 0.008, 0.013, 1)
    col.inputs["B"].default_value = (0.30, 0.33, 0.40, 1)
    L.new(lit.outputs[0], col.inputs["Factor"])
    em = N.new("ShaderNodeEmission")
    L.new(col.outputs["Result"], em.inputs["Color"])
    tr = N.new("ShaderNodeBsdfTransparent")
    cov = N.new("ShaderNodeMath")
    cov.operation = "MULTIPLY"
    cov.inputs[1].default_value = 0.93
    L.new(dens.outputs["Result"], cov.inputs[0])
    mix = N.new("ShaderNodeMixShader")
    L.new(cov.outputs[0], mix.inputs["Fac"])
    L.new(tr.outputs[0], mix.inputs[1])
    L.new(em.outputs[0], mix.inputs[2])
    L.new(mix.outputs[0], out.inputs["Surface"])
    o = link(bpy.data.objects.new("clouds", me), root)
    o.data.materials.append(m)
    o.location = centre
    o.scale = (w_, h_, 1)
    o.visible_shadow = False
    o.visible_diffuse = False
    return o


# ---------------------------------------------------------------- keyframes from the mechanics


def _key(o, path, frame, value):
    setattr(o, path, value)
    o.keyframe_insert(path, frame=frame)


def hinge_rotation(theta):
    return Matrix(rot(MECH_A, theta).tolist()).to_quaternion() @ Matrix(R0.tolist()).to_quaternion()


MECH_A = None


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


def animate(sc, mech, hinge, beads, pend, falling, satellite, raindrops, crit):
    global MECH_A
    MECH_A = mech["A"]
    fine, th = mech["fine"], mech["theta"]
    # the hinge, keyed every quarter frame so the shutter sees the swing as it is
    for t, a in zip(fine, th):
        _key(hinge, "rotation_quaternion", F0 + t * FPSP, hinge_rotation(a))
    vols = np.array(pend["volumes_mm3"]) * 1e-9
    kb = pend.data.shape_keys.key_blocks
    vol_keys = [k for k in kb[1:] if not k.name.startswith("neck")]
    neck_keys = [kb["neck1"], kb["neck2"], kb["neck3"]]
    hang_l = local(np.array(TIP_U), np.array(0.0))
    R_at = lambda t: rot(MECH_A, float(np.interp(t % LOOP_P, fine, th))) @ R0
    hang_at = lambda t: H + R_at(t) @ hang_l
    t_c, t_b = mech["t_c"], mech["t_b"]

    def weights(t):
        t = t % LOOP_P
        w = {k.name: 0.0 for k in kb[1:]}
        if t_c <= t < t_b:  # necking: from the critical shape through the three neck stages
            x = (t - t_c) / (t_b - t_c) * 3
            stages = [vol_keys[-1]] + neck_keys
            for i, k in enumerate(stages):
                w[k.name] = max(0.0, 1 - abs(x - i))
            return w
        x = float(np.clip(np.interp(mech["pendant_v"](t), vols, np.arange(len(vols))), 0, len(vols) - 1))
        for i, k in enumerate(vol_keys):
            w[k.name] = max(0.0, 1 - abs(x - i))
        return w

    # the hanging drop: keyed every frame, and at each instant something changes between frames
    events = [t_c] + [t_c + (t_b - t_c) * k / 3 for k in (1, 2)] + [t_b - 1e-5, t_b + 1e-5]
    for b in mech["strikes"]:
        events += [b["t_merge"] - 1e-5, b["t_merge"] + 1e-5]
    samples = sorted(set([fi / FPSP for fi in range(LOOP_FRAMES + 1)] + [e % LOOP_P for e in events]))
    for t in samples:
        f = F0 + t * FPSP
        _key(pend, "location", f, Vector(hang_at(t)))
        for name, val in weights(t).items():
            kb[name].value = val
            kb[name].keyframe_insert("value", frame=f)
    # the water left on the tip snaps back and rings (~65 Hz: a frame or two at 96 fps)
    fb = F0 + t_b * FPSP
    _key(pend, "scale", fb - 0.01, (1, 1, 1))
    for i, sq in enumerate([(1.12, 0.74, 1.12), (0.93, 1.12, 0.93), (1.04, 0.95, 1.04), (0.99, 1.02, 0.99), (1, 1, 1)]):
        _key(pend, "scale", fb + 0.01 + i, sq)
    # the drop that falls: it leaves from the bottom of the necked shape with the bulb's speed,
    # stretched, then falls freely and rings between prolate and oblate
    xc, zc = crit
    end = neck_profile(xc, zc, 1.0)
    r_fall = (3 * mech["v_fall"] / (4 * math.pi)) ** (1 / 3)
    apex_y = end[1][0] - zc[-1]  # apex below the contact, after necking
    p0 = hang_at(t_b) + np.array([0, apex_y + r_fall * 1.15, 0])
    v_tip = (hang_at(t_b + 0.005) - hang_at(t_b - 0.005)) / 0.01
    v0 = v_tip + DOWN * NECK_A * mech["neck"]
    rng = np.random.default_rng(9101)
    _key(falling, "scale", fb - 0.01, (0, 0, 0))
    _key(falling, "location", fb - 0.01, Vector(p0))
    for a in range(0, 16):
        tt = a / FPSP
        pos = p0 + v0 * tt + 0.5 * tt * tt * W.G * DOWN
        e = 0.28 * math.exp(-tt * 40) * math.cos(2 * math.pi * 62 * tt) + 0.04 * float(rng.uniform(-1, 1)) * math.exp(-tt * 10)
        _key(falling, "location", fb + 0.01 + a, Vector(pos))
        _key(falling, "scale", fb + 0.01 + a, (1 / math.sqrt(1 + e), 1 + e, 1 / math.sqrt(1 + e)))
    _key(falling, "scale", fb + 16, (0, 0, 0))
    # the thread breaks into a satellite droplet, which trails the drop
    neck_y = float(np.interp(0.55, (end[1] - end[1][0]) / (end[1][-1] - end[1][0]), end[1])) - zc[-1]
    s0 = hang_at(t_b) + np.array([0, neck_y, 0])
    _key(satellite, "scale", fb - 0.01, (0, 0, 0))
    _key(satellite, "location", fb - 0.01, Vector(s0))
    for a in range(0, 16):
        tt = a / FPSP
        _key(satellite, "location", fb + 0.01 + a, Vector(s0 + (v_tip + DOWN * 0.6 * NECK_A * mech["neck"]) * tt + 0.5 * tt * tt * W.G * DOWN))
        _key(satellite, "scale", fb + 0.01 + a, (1, 1, 1))
    _key(satellite, "scale", fb + 16, (0, 0, 0))
    # each strike: the raindrop arrives, and leaves a bead that runs down to the hanging drop
    for b, bead, rd in zip(mech["strikes"], beads, raindrops):
        fi_imp = F0 + b["t_imp"] * FPSP
        for fi in range(LOOP_FRAMES + 1):
            f = F0 + fi
            t = fi / FPSP
            s_ = mech["bead_s"](b, t)
            if s_ is None:
                _key(bead, "scale", f, (0.0, 0.0, 0.0))
                continue
            k = min(int(np.searchsorted(b["s_at"], s_)), len(b["path"]) - 1)
            u, v = b["path"][k]
            _, pl, nl, downl, _ = local_frame(u, v)
            _key(bead, "location", f, Vector(pl))
            _key(bead, "rotation_quaternion", f, surface_rotation(nl, downl))
            speed = float(np.interp(t - b["t_imp"] + 0.02, b["ts"], b["ss"]) - np.interp(t - b["t_imp"], b["ts"], b["ss"])) / 0.02
            st = 1 + min(speed / 0.05, 1) * 0.18
            _key(bead, "scale", f, (st, 1 / math.sqrt(st), 1 / math.sqrt(st)))
        _key(bead, "scale", fi_imp - 0.01, (0, 0, 0))
        _key(bead, "scale", fi_imp + 0.1, (1, 1, 1))
        fm = F0 + b["t_merge"] * FPSP
        _key(bead, "scale", fm - 0.01, (1, 1, 1))
        _key(bead, "scale", fm + 0.01, (0, 0, 0))
        p = b["p_imp"]
        for df in (-3.0, 0.0):
            _key(rd, "location", fi_imp + df, Vector(p - DOWN * b["speed"] * (-df) / FPSP + b["n_imp"] * b["r"]))
            _key(rd, "scale", fi_imp + df, (1, 1, 1))
        _key(rd, "scale", fi_imp + 0.05, (0, 0, 0))
        _key(rd, "scale", fi_imp - 3.05, (0, 0, 0))
    for o in [pend, falling, satellite] + beads + raindrops:
        if o.animation_data and o.animation_data.action:
            for fc in fcurves(o):
                if fc.data_path == "scale":
                    for kp in fc.keyframe_points:
                        kp.interpolation = "LINEAR"
    for fc in fcurves(pend.data.shape_keys):
        for kp in fc.keyframe_points:
            kp.interpolation = "LINEAR"


def fcurves(idblock):
    """F-curves of an ID's action (Blender 5 keeps them in layered channelbags)."""
    act = idblock.animation_data.action
    if hasattr(act, "fcurves"):
        return list(act.fcurves)
    out = []
    for layer in act.layers:
        for strip in layer.strips:
            for bag in strip.channelbags:
                out.extend(bag.fcurves)
    return out


# ---------------------------------------------------------------- rain and splash: Blender particles


def rain_material(moon_w):
    """A falling drop seen at night: what lights it is the moon behind it, and a water drop
    throws light mostly forward, so drops near the moon's direction glow and the rest are dim.
    Even emission, no refraction: a glint changes shape every frame and reads as a spark."""
    m = bpy.data.materials.new("rain")
    m.use_nodes = True
    nt = m.node_tree
    nt.nodes.clear()
    N, L = nt.nodes, nt.links
    out = N.new("ShaderNodeOutputMaterial")
    geo = N.new("ShaderNodeNewGeometry")
    dot = N.new("ShaderNodeVectorMath")
    dot.operation = "DOT_PRODUCT"
    dot.inputs[1].default_value = tuple(-c for c in moon_w)  # Incoming points back to the camera
    L.new(geo.outputs["Incoming"], dot.inputs[0])
    w = N.new("ShaderNodeMath")  # (cos - 1) / (theta0^2 / 2): a forward lobe ~8 degrees wide
    w.operation = "MULTIPLY_ADD"
    w.inputs[1].default_value = 1 / (0.5 * 0.14**2)
    w.inputs[2].default_value = -1 / (0.5 * 0.14**2)
    L.new(dot.outputs["Value"], w.inputs[0])
    ex = N.new("ShaderNodeMath")
    ex.operation = "EXPONENT"
    L.new(w.outputs[0], ex.inputs[0])
    lobe = N.new("ShaderNodeMath")
    lobe.operation = "MULTIPLY_ADD"
    lobe.inputs[1].default_value = 1 - RAIN_BASE
    lobe.inputs[2].default_value = RAIN_BASE
    L.new(ex.outputs[0], lobe.inputs[0])
    e = N.new("ShaderNodeEmission")
    e.inputs["Color"].default_value = (0.82, 0.88, 1.0, 1)
    L.new(lobe.outputs[0], e.inputs["Strength"])
    L.new(e.outputs[0], out.inputs["Surface"])
    return m


def particles(sc, root, mech, cx, cy, water):
    unit_v, unit_f = sphere_mesh("unit", 1.0, 16, 10)
    glow = rain_material(Matrix.Rotation(math.pi / 2, 3, "X") @ C.ndc_dir(*MOON_PX))
    drop_src = mesh_object("rain_source", unit_v, unit_f, glow, root)
    bpy.context.scene.collection.children["set"].objects.unlink(drop_src)
    link(drop_src, None, "rain")
    drop_src.location = (0, 50, 0)  # the instanced shape; out of sight itself
    spray_src = mesh_object("spray_source", unit_v, unit_f, water, root)  # the same, for spray under the canopy
    spray_src.location = (0, 52, 0)
    rate = mech["rain_rate"]  # drops per m^2 per s

    # the leaf is sheltered by its own tree: no rain falls straight onto it (the strikes come through gaps)
    Pl = world(*np.meshgrid(np.linspace(0, 1, 60), np.linspace(-1, 1, 30)))
    hole = (Pl[..., 0].min() - 0.004, Pl[..., 0].max() + 0.004, Pl[..., 2].min() - 0.004, Pl[..., 2].max() + 0.004)

    def rects(x0, x1, z0, z1):
        hx0, hx1, hz0, hz1 = hole
        if hx1 <= x0 or hx0 >= x1 or hz1 <= z0 or hz0 >= z1:
            return [(x0, x1, z0, z1)]
        out = []
        if hz0 > z0:
            out.append((x0, x1, z0, hz0))
        if hz1 < z1:
            out.append((x0, x1, hz1, z1))
        zz0, zz1 = max(z0, hz0), min(z1, hz1)
        if hx0 > x0:
            out.append((x0, hx0, zz0, zz1))
        if hx1 < x1:
            out.append((hx1, x1, zz0, zz1))
        return out

    def emitter(name, x0, x1, z0, z1, y, frames, life, seed):
        verts, faces, area = [], [], 0.0
        for rx0, rx1, rz0, rz1 in rects(x0, x1, z0, z1):
            k = len(verts)
            verts += [(rx0, y, rz0), (rx1, y, rz0), (rx1, y, rz1), (rx0, y, rz1)]
            faces.append((k, k + 3, k + 2, k + 1))
            area += (rx1 - rx0) * (rz1 - rz0)
        me = bpy.data.meshes.new(name)
        me.from_pydata(verts, [], faces)
        o = link(bpy.data.objects.new(name, me), root, "rain")
        o.show_instancer_for_render = False
        o.show_instancer_for_viewport = False
        ps = o.modifiers.new(name, "PARTICLE_SYSTEM").particle_system
        st = ps.settings
        st.count = int(rate * area * (frames[1] - frames[0]) / FPSP)
        st.frame_start, st.frame_end = frames
        st.lifetime = life
        st.emit_from = "FACE"
        st.use_emit_random = True
        st.use_even_distribution = True
        st.physics_type = "NEWTON"
        st.timestep = 1 / FPSP  # slow motion: each frame advances 1/96 s of real time
        st.normal_factor = 0.0
        st.object_align_factor = (0.0, -RAIN_V, 0.0)
        st.factor_random = 0.15
        st.effector_weights.gravity = 0.0  # at terminal speed drag balances gravity
        st.render_type = "OBJECT"
        st.instance_object = drop_src
        st.particle_size = (mech["rain_drop"] * 3 / (4 * math.pi)) ** (1 / 3)  # the raindrops that hit the leaf
        st.size_random = 0.2
        st.use_rotations = False
        ps.seed = seed
        ps.point_cache.frame_start = frames[0]
        ps.point_cache.frame_end = F0 + LOOP_FRAMES + 2
        return o

    wf = (C.CAM_Z + RAIN_FAR) * C.HFOV_T * 1.15
    top = (C.CAM_Z + RAIN_FAR) * C.VFOV_T * 1.2  # above the frame at the far end
    frames = (F0 - 90, F0 + LOOP_FRAMES + 2)
    emitter("rain_back", cx - wf, cx + wf, -RAIN_FAR, -RAIN_NEAR, cy + top, frames, 24 * SLOW, 11)

    # the splash: spray off each strike, thrown forward and up, falling under gravity
    for i, b in enumerate(mech["strikes"]):
        p, n = b["p_imp"], b["n_imp"]
        downl = DOWN - DOWN.dot(n) * n
        me = bpy.data.meshes.new(f"splash{i}")
        s = 0.0006
        me.from_pydata([(-s, -s, 0), (s, -s, 0), (s, s, 0), (-s, s, 0)], [], [(0, 1, 2, 3)])
        sp = link(bpy.data.objects.new(f"splash{i}", me), root)
        sp.location = tuple(p + n * 0.0002)
        sp.rotation_mode = "QUATERNION"
        sp.rotation_quaternion = surface_rotation(n, downl)
        sp.show_instancer_for_render = False
        ps = sp.modifiers.new(f"splash{i}", "PARTICLE_SYSTEM").particle_system
        st = ps.settings
        f_hit = F0 + b["t_imp"] * FPSP
        st.count = int(26 * (b["r"] / 0.0011) ** 3)
        st.frame_start = st.frame_end = f_hit
        st.lifetime = 40
        st.emit_from = "FACE"
        st.physics_type = "NEWTON"
        st.timestep = 1 / FPSP
        st.normal_factor = 0.55
        st.object_align_factor = (1.1, 0.0, 0.0)
        st.factor_random = 0.9
        st.drag_factor = 0.15
        st.render_type = "OBJECT"
        st.instance_object = spray_src
        st.particle_size = 0.00026
        st.size_random = 0.65
        ps.seed = 17 + i
        ps.point_cache.frame_start = F0
        ps.point_cache.frame_end = F0 + LOOP_FRAMES + 2
    sc.frame_start = F0 - 60
    override = {"scene": sc}
    with bpy.context.temp_override(**override):
        bpy.ops.ptcache.bake_all(bake=True)
    sc.frame_start = F0


def bokeh_px(sc, d=None):
    """Diameter of the lens's blur disc, in pixels at 1920 wide, for a point d metres from
    the camera (thin lens): f^2 / (N (s - f)) * (d - s) / d on the sensor."""
    cam = sc.camera.data
    f, N, s = cam.lens / 1000, cam.dof.aperture_fstop, cam.dof.focus_distance
    d = d if d is not None else C.CAM_Z + (RAIN_NEAR + RAIN_FAR) / 2
    return f * f / (N * (s - f)) * (d - s) / d / (cam.sensor_width / 1000) * 1920


def layers(sc):
    """Two render layers: "scene" without the rain, and "rain" alone, everything else held out
    (it hides the rain behind it but adds nothing). The develop adds the two in linear light."""
    scene = sc.view_layers[0]
    scene.name = "scene"
    scene.layer_collection.children["rain"].exclude = True
    rain = sc.view_layers.new("rain")
    rain.layer_collection.children["set"].holdout = True
    rain.use_sky = False
    rain.samples = 64
    rain.cycles.use_denoising = False  # the denoiser turns small soft drops into blotches


# ---------------------------------------------------------------- the grade, in the compositor


def compositor(sc):
    ng = bpy.data.node_groups.new("grade", "CompositorNodeTree")
    ng.interface.new_socket("Image", in_out="OUTPUT", socket_type="NodeSocketColor")
    sc.compositing_node_group = ng
    sc.render.compositor_device = "CPU"
    sc.render.compositor_precision = "FULL"
    N, L = ng.nodes, ng.links
    rl = N.new("CompositorNodeRLayers")
    glare = N.new("CompositorNodeGlare")
    glare.inputs["Type"].default_value = "Fog Glow"
    glare.inputs["Threshold"].default_value = 0.6
    glare.inputs["Strength"].default_value = 0.35
    glare.inputs["Size"].default_value = 0.6
    lens = N.new("CompositorNodeLensdist")
    lens.inputs["Distortion"].default_value = -0.004
    lens.inputs["Dispersion"].default_value = 0.012
    hs = N.new("CompositorNodeHueSat")
    hs.inputs["Saturation"].default_value = 0.82
    cb = N.new("CompositorNodeColorBalance")
    [i for i in cb.inputs if i.name == "Gain" and i.bl_idname == "NodeSocketColor"][0].default_value = (0.94, 0.98, 1.06, 1)
    noise = N.new("ShaderNodeTexWhiteNoise")
    noise.noise_dimensions = "4D"
    tm = N.new("CompositorNodeSceneTime")
    coords = N.new("CompositorNodeImageCoordinates")
    L.new(rl.outputs["Image"], coords.inputs["Image"])
    L.new(coords.outputs["Uniform"], noise.inputs["Vector"])
    L.new(tm.outputs["Frame"], noise.inputs["W"])
    grain = N.new("ShaderNodeMix")
    grain.data_type = "RGBA"
    grain.blend_type = "OVERLAY"
    grain.inputs["Factor"].default_value = 0.035
    vig = N.new("CompositorNodeEllipseMask")
    vig.inputs["Size"].default_value = (1.0, 1.0)
    vblur = N.new("CompositorNodeBlur")
    vblur.inputs["Size"].default_value = (500, 500)
    vmix = N.new("ShaderNodeMix")
    vmix.data_type = "RGBA"
    vmix.blend_type = "MULTIPLY"
    out = N.new("NodeGroupOutput")
    L.new(rl.outputs["Image"], glare.inputs["Image"])
    L.new(glare.outputs["Image"], lens.inputs["Image"])
    L.new(lens.outputs["Image"], hs.inputs["Image"])
    L.new(hs.outputs["Image"], cb.inputs["Image"])
    L.new(cb.outputs["Image"], grain.inputs["A"])
    L.new(noise.outputs["Color"], grain.inputs["B"])
    L.new(vig.outputs["Mask"], vblur.inputs["Image"])
    vmap = N.new("ShaderNodeMapRange")
    vmap.inputs["To Min"].default_value = 0.62
    L.new(vblur.outputs["Image"], vmap.inputs["Value"])
    L.new(grain.outputs["Result"], vmix.inputs["A"])
    L.new(vmap.outputs["Result"], vmix.inputs["B"])
    vmix.inputs["Factor"].default_value = 1.0
    L.new(vmix.outputs["Result"], out.inputs["Image"])


# ---------------------------------------------------------------- entry


def main(argv):
    ap = argparse.ArgumentParser()
    ap.add_argument("--mechanics", action="store_true")
    ap.add_argument("--save", action="store_true")
    ap.add_argument("--still", type=int)
    ap.add_argument("--frames")
    ap.add_argument("--samples", type=int, default=96)
    ap.add_argument("--scale", type=int, default=100)
    ap.add_argument("--out")
    ap.add_argument("--raw", action="store_true", help="linear EXR, no grade: PhotoCraft develops it (nuh.photocraft)")
    ap.add_argument("--out-dir", help="where frames go (default output/nuh/raw or output/nuh/frames)")
    ap.add_argument("--layer", choices=["scene", "rain"], default="scene", help="which render layer (raw: rain goes to output/nuh/raw_rain)")
    a = ap.parse_args(argv)
    if a.mechanics:
        mechanics(verbose=True)
        return
    t0 = time.time()
    sc = build(a.samples, a.scale)
    print(f"built in {time.time() - t0:.0f}s", flush=True)
    if a.save:
        BLEND_DIR.mkdir(parents=True, exist_ok=True)
        bpy.ops.wm.save_as_mainfile(filepath=str(BLEND), relative_remap=True)
        print("saved", BLEND)
    todo = []
    if a.still is not None:
        todo = [a.still]
    elif a.frames:
        a0, a1 = map(int, a.frames.split(":"))
        todo = list(range(a0, a1))
    out_dir, ext = FRAMES, "png"
    if a.raw:
        sc.render.use_compositing = False
        sc.render.image_settings.file_format = "OPEN_EXR"
        sc.render.image_settings.color_depth = "32"
        sc.render.image_settings.exr_codec = "ZIP"
        sc.render.image_settings.color_mode = "RGB"
        out_dir, ext = (RAW if a.layer == "scene" else RAW_RAIN), "exr"
    for vl in sc.view_layers:
        vl.use = vl.name == a.layer
    if a.layer == "rain":
        # all the rain is 2.5-10 m back, where the lens blurs it within 5 % of its blur at
        # infinity (bokeh_px()). Rendered sharp and given that disc blur in the develop, the
        # same optics come out clean; traced, a 2 mm drop spread over 100 px is all noise.
        sc.camera.data.dof.use_dof = False
        print(f"rain bokeh: {bokeh_px(sc):.1f} px at 1920 wide", flush=True)
    if a.out_dir:
        out_dir = Path(a.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    for fi in todo:
        dst = Path(a.out) if a.out else out_dir / f"f{fi:04d}.{ext}"
        if a.frames and dst.exists():
            continue
        t1 = time.time()
        sc.frame_set(F0 + fi)
        sc.render.filepath = str(dst)
        bpy.ops.render.render(write_still=True)
        print(f"frame {fi} in {time.time() - t1:.0f}s -> {dst}", flush=True)


if __name__ == "__main__":
    main(sys.argv[1:])
