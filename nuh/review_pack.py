"""Everything a reviewer needs to judge the 16 s clip, without watching it.

    python -m nuh.review_pack --iter 3        # -> output/nuh/review/iter03/

A reviewer can read images, not video, so this renders the clip (for people)
and, from the same code, full-resolution stills of every moment that matters,
cropped where the detail is and labelled with frame, time and event:

  clip.mp4            the 8 s loop twice over the recitation's opening (960x540); not with --no-clip
  time_sheet.jpg      every rendered still, small, in time order
  full_*.jpg          whole frames at 1920x1080
  drop_formation.jpg  the hanging drop at 2x, growing, necking, pinching off, recoiling
  impact_N.jpg        a raindrop's and a canopy drip's impact at 1:1, landing and splashing
  rivulet.jpg         the lower edge, where the rivulet runs, at two moments
  edge_drop_N.jpg     a drop forming on the edge, growing and breaking away
  seam.jpg            the last two frames and the first two (the loop's join)
  merges.jpg          each bead joining the hanging drop, and the frame after
  physics.txt         the mechanics' numbers and the event timeline, in frames
"""

from __future__ import annotations

import argparse
import math
import contextlib
import io
import shutil
import subprocess
import sys
import time
from pathlib import Path

import cv2
import numpy as np

from . import photocraft as P
from . import scene as S
from . import shot as T

ROOT = Path(__file__).resolve().parent.parent
REVIEW = ROOT / "output" / "nuh" / "review"


def label(img, text):
    img = img.copy()
    cv2.rectangle(img, (0, 0), (img.shape[1], 22), (0, 0, 0), -1)
    cv2.putText(img, text, (6, 16), cv2.FONT_HERSHEY_SIMPLEX, 0.48, (235, 235, 235), 1, cv2.LINE_AA)
    return img


def grid(tiles, cols):
    h, w = tiles[0].shape[:2]
    rows = [tiles[i : i + cols] for i in range(0, len(tiles), cols)]
    rows[-1] = rows[-1] + [np.zeros_like(tiles[0])] * (cols - len(rows[-1]))
    return np.vstack([np.hstack(r) for r in rows])


def crop(img, cx, cy, size, zoom=1):
    h, w = img.shape[:2]
    x0 = int(np.clip(cx - size // 2, 0, w - size))
    y0 = int(np.clip(cy - size // 2, 0, h - size))
    c = img[y0 : y0 + size, x0 : x0 + size]
    return cv2.resize(c, (size * zoom, size * zoom), interpolation=cv2.INTER_NEAREST) if zoom > 1 else c


def main(argv):
    ap = argparse.ArgumentParser()
    ap.add_argument("--iter", type=int, required=True)
    ap.add_argument("--no-clip", action="store_true", help="stills only (faster)")
    a = ap.parse_args(argv)
    out = REVIEW / f"iter{a.iter:02d}"
    frames_dir = out / "frames"
    frames_dir.mkdir(parents=True, exist_ok=True)

    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        mech = S.mechanics(verbose=True)
    t_start = time.time()
    L = S.LOOP_FRAMES
    f = lambda t: int(math.ceil(t * S.FPSP - 1e-9)) % L  # the first frame that shows it
    all_impacts = [(i, b) for i, b in enumerate(mech["strikes"]) if not b["margin"]]
    all_edges = [(i, b) for i, b in enumerate(mech["strikes"]) if b["margin"]]
    # the stills show one of each kind (a raindrop, a canopy drip, an edge drop): ~25 frames, ~4 min
    impacts = all_impacts
    edges = all_edges
    fb = int(np.floor(mech["t_b"] * S.FPSP))
    fc = int(math.ceil(mech["t_c"] * S.FPSP - 1e-9))  # the first frame past critical
    events = [(f(b["t_imp"]), f"{'canopy drip' if b['canopy'] else 'raindrop'} {i} lands") for i, b in all_impacts]
    events += [(f(b["t_merge"]), f"bead {i} joins the hanging drop") for i, b in enumerate(mech["strikes"])]
    events += [(f(b["t_imp"] - b["grow"]), f"edge drop {i} starts forming") for i, b in all_edges]
    events += [(f(b["t_imp"]), f"edge drop {i} starts sliding along the margin (it stays on the leaf)") for i, b in all_edges]
    events += [(fc, "hanging drop passes critical, necks"), (fb, "pinch-off (between this frame and the next)")]
    events.sort()
    (out / "physics.txt").write_text(
        buf.getvalue()
        + "\nevents (loop frame, 24 fps on screen, 96 fps real: 4x slow motion; shutter "
        + f"{S.SHUTTER} of a frame = 1/{int(round(S.FPSP / S.SHUTTER))} s)\n"
        + "\n".join(f"  frame {fi:3d}  ({fi / 24:4.2f} s)  {e}" for fi, e in events)
        + f"\n\nlens: {S.FOCAL_MM:.0f} mm, f/{S.FSTOP:g}, focused {S.FOCUS * 100:.0f} cm away; 1920x1080; loop {L} frames\n"
        + f"light: the moon behind the leaf ({S.MOONLIGHT} on the leaf, relative units) and a small softbox key camera-left and above ({T.KEY_E}, "
        + f"~{math.degrees(T.KEY_SIGMA) * 2.35:.0f} deg across) that the water catches. Levels are scene-referred and graded as night: a metered "
        + "1/3840 s at f/22 would need ~1e5 lux, so this is a rendered night, not a photograph's exposure. The moon is drawn larger than this lens would (the owner's choice)\n"
    )

    # full-resolution frames for every still
    DROP = [-60, -40, -20, -8, -6, -4, "c0", "c1", 0, 1, 2, 4, 6]  # around the pinch-off fb ("cN": fc + N)
    drop_seq = [((fc + int(k[1:])) if isinstance(k, str) else (fb + k)) % L for k in DROP]
    IMP = (0, 1, 2, 3, 5)  # the frame it lands in, then the splash, the retraction and the bead
    merges = sorted({f(b["t_merge"]) for b in mech["strikes"]})
    MERGE_K = (0, 1, 2, 3, 5)  # the frame a bead joins and the wobble after it
    need = set([0, 1, L - 2, L - 1, 24, (fb + 2) % L]) | set(drop_seq) | {(x + k) % L for x in merges for k in MERGE_K}
    for _, b in impacts:
        fi = int(np.floor(b["t_imp"] * S.FPSP))
        need |= {(fi + k) % L for k in IMP}
    edge_fr = {}
    for i, b in edges:
        f0, f1 = f(b["t_imp"] - b["grow"]), f(b["t_imp"])
        edge_fr[i] = [(f0 + int(b["grow"] * S.FPSP) // 3) % L, (f0 + 2 * int(b["grow"] * S.FPSP) // 3) % L, (f1 - 1) % L, (f1 + 4) % L]
        need |= set(edge_fr[i])
    shot = T.Shot(1.0)
    for fi in sorted(need):
        dst = frames_dir / f"f{fi:04d}.png"
        raw = out / "raw" / f"f{fi:04d}.exr"
        T.write_exr(raw, shot.frame(fi))
        P.develop(fi, force=True, raw=raw.parent, dst=dst, width=1920)
    shutil.rmtree(out / "raw", ignore_errors=True)
    rd = lambda fi: cv2.imread(str(frames_dir / f"f{fi % L:04d}.png"))
    cam = shot.cam

    def at(p):
        x, y, _ = cam.project(p)
        return float(x), float(y)

    hx, hy = at(shot.water.hang(0.0))
    # drop formation, 2x
    tiles = []
    for fi in drop_seq:
        x, y = at(shot.water.hang(fi / S.FPSP))
        tiles.append(label(crop(rd(fi), x, y + 30, 200, 2), f"f{fi} {fi / 24:.2f}s v={mech['pendant_v'](fi / S.FPSP % S.LOOP_P) * 1e9:.1f}mm3"))
    cv2.imwrite(str(out / "drop_formation.jpg"), grid(tiles, 6), [cv2.IMWRITE_JPEG_QUALITY, 92])
    # impacts, 1:1
    for i, b in impacts:
        x, y = at(b["p_imp"])
        fi0 = int(np.floor(b["t_imp"] * S.FPSP))  # its exposure is just before the landing
        tiles = [label(crop(rd(fi0 + k), x, y, 360), "f%d (%s)" % ((fi0 + k) % L, "just before landing" if k == 0 else f"{k - 0.8 + 1e-9:.1f} frame after landing")) for k in IMP]
        cv2.imwrite(str(out / f"impact_{i}.jpg"), grid(tiles, 5), [cv2.IMWRITE_JPEG_QUALITY, 92])
    # rivulet: the lower edge
    us = np.linspace(*T.RIVULET_U, 9)
    pts = [at(S.world(np.array(u), np.array(T.RIVULET_V))) for u in us]
    xs, ys = [p[0] for p in pts], [p[1] for p in pts]
    tiles = []
    for fi in (24, (fb + 2) % L):
        img = rd(fi)
        x0, x1 = int(max(min(xs) - 60, 0)), int(min(max(xs) + 60, 1920))
        y0, y1 = int(max(min(ys) - 60, 0)), int(min(max(ys) + 60, 1080))
        tiles.append(label(cv2.resize(img[y0:y1, x0:x1], (640, int(640 * (y1 - y0) / max(x1 - x0, 1)))), f"f{fi} lower edge"))
    cv2.imwrite(str(out / "rivulet.jpg"), np.vstack(tiles), [cv2.IMWRITE_JPEG_QUALITY, 92])
    # drops forming on the edge
    for i, b in edges:
        x, y = at(S.world(*map(np.array, b["path"][0])))
        tiles = [label(crop(rd(fi), x, y + 20, 220, 2), f"f{fi}") for fi in edge_fr[i]]
        cv2.imwrite(str(out / f"edge_drop_{i}.jpg"), grid(tiles, 4), [cv2.IMWRITE_JPEG_QUALITY, 92])
    # seam
    tiles = [label(crop(rd(fi), hx, hy, 360), f"f{fi % L}") for fi in (L - 2, L - 1, L, L + 1)]
    cv2.imwrite(str(out / "seam.jpg"), grid(tiles, 4), [cv2.IMWRITE_JPEG_QUALITY, 92])
    # each bead joining the drop: the frame it joins and the next (the drop should step up and wobble)
    tiles = []
    for fi in merges:
        for k in MERGE_K:
            x, y = at(shot.water.hang((fi + k) / S.FPSP))
            tiles.append(label(crop(rd(fi + k), x, y + 30, 200, 2), f"f{(fi + k) % L} bead joins" if k == 0 else f"f{(fi + k) % L}"))
    cv2.imwrite(str(out / "merges.jpg"), grid(tiles, len(MERGE_K)), [cv2.IMWRITE_JPEG_QUALITY, 92])
    # whole frames, and every rendered frame small, in time order
    tiles = [label(cv2.resize(rd(fi), (480, 270)), f"f{fi} {fi / 24:.2f}s") for fi in sorted(need)]
    cv2.imwrite(str(out / "time_sheet.jpg"), grid(tiles, 5), [cv2.IMWRITE_JPEG_QUALITY, 88])
    for fi in (24, (fb + 2) % L):
        cv2.imwrite(str(out / f"full_{fi:04d}.jpg"), label(rd(fi), f"f{fi} {fi / 24:.2f}s"), [cv2.IMWRITE_JPEG_QUALITY, 92])

    if not a.no_clip:
        prev = ROOT / "output" / "nuh" / "preview"
        shutil.rmtree(prev, ignore_errors=True)
        subprocess.run([sys.executable, "-m", "nuh.shot", "--frames", f"0:{L}", "--scale", "0.5", "--out-dir", str(prev / "raw")], check=True, stdout=subprocess.DEVNULL)
        P.preview()
        clip = next(prev.glob("nuh_preview_rain*.mp4"))
        shutil.copy(clip, out / "clip.mp4")
    print(f"review pack: {out} ({len(need)} stills, {time.time() - t_start:.0f}s)")


if __name__ == "__main__":
    main(sys.argv[1:])
