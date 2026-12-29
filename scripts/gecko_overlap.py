"""Which episodes of a Gecko compilation are already on the channel?

Gecko's Garage compilations are built from one shared pool of ~2-minute episodes,
so a "new" compilation is mostly repeats. A title says nothing about that, so this
looks at the pictures:

    python scripts/gecko_overlap.py --published output/a.mp4 output/b.mp4 \
        --candidate cache/video_X.mp4 cache/video_Y.mp4

Published renders that were deleted live on as state/fingerprints/*.npz: always add those.

Each candidate is split into episodes on its black-frame separators. An episode is
a repeat when keyframes of a published file match its frames at ONE constant time
offset, whatever surrounds them. The published side is never split: our own cuts
(render_cut_cartoon.py) join episodes with no black frame left between them, and an
earlier version that split both sides saw each cut upload as one 20-minute episode
and called everything inside it "new" (docs/lessons-learned.md, 2026-12-24).

Prints, per candidate, each episode's start, length and whether (and where) it was
already published. Episode numbers match scripts/screen_video.py (E1 is the 6 s
intro clip, E2 the first real episode), so the holiday hits that script reports
line up with these rows.
"""

from __future__ import annotations

import argparse
import hashlib
import importlib.util
import json
import re
import subprocess
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import List, Optional, Sequence, Tuple

import numpy as np

HERE = Path(__file__).resolve().parent
FP_DIR = Path("cache/_fp")
SAMPLE_FPS = 2  # candidates; a published keyframe then lies within 0.25 s of a sample
SAME_FRAME_BITS = 30  # Hamming distance of a 16x16 difference hash, of 256
OFFSET_SLACK = 1.5  # seconds; renders drift up to ~0.4 s from their source
MIN_HITS = 3  # published keyframes at one offset (they are ~10 s apart in our renders)
MIN_SHARE = 0.25  # ...and at least this share of those the episode should contain
MIN_EPISODE_SECONDS = 20.0  # shorter is the 6 s intro clip or a trailing black sliver


def _load_cutter():
    spec = importlib.util.spec_from_file_location("render_cut_cartoon", HERE / "render_cut_cartoon.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


cutter = _load_cutter()


class Frames:
    """Hashes of sampled frames, their times, and which are blank (they match anything)."""

    def __init__(self, times: np.ndarray, bits: np.ndarray, blank: np.ndarray):
        n = min(len(times), len(bits))
        self.times, self.bits, self.blank = times[:n], bits[:n].astype(bool), blank[:n].astype(bool)


def _cache_file(path: Path, kind: str) -> Path:
    FP_DIR.mkdir(parents=True, exist_ok=True)
    key = hashlib.md5(f"{path.name}|{path.stat().st_size}|{kind}".encode()).hexdigest()[:12]
    return FP_DIR / f"{path.stem}_{kind}_{key}.npz"


def hash_frames(raw: bytes) -> Tuple[np.ndarray, np.ndarray]:
    x = np.frombuffer(raw, np.uint8).reshape(-1, 16, 17).astype(np.int16)
    return (x[:, :, 1:] > x[:, :, :-1]).reshape(len(x), -1), x.std(axis=(1, 2)) < 12


def sample(path: Path, keyframes: bool) -> Frames:
    """Keyframes of a published file (fast), or SAMPLE_FPS frames of a candidate."""
    cache = _cache_file(path, "key" if keyframes else "dense")
    if cache.exists():
        d = np.load(cache)
        return Frames(d["times"], d["bits"], d["blank"])
    pre = ["-skip_frame", "nokey"] if keyframes else []
    vf = ("" if keyframes else f"fps={SAMPLE_FPS},") + "scale=17:16:flags=area,format=gray"
    raw = subprocess.run(
        ["ffmpeg", "-v", "error", "-threads", "2", *pre, "-i", str(path), "-an", "-fps_mode", "passthrough",
         "-vf", vf, "-f", "rawvideo", "-"], capture_output=True).stdout
    bits, blank = hash_frames(raw)
    if keyframes:
        out = subprocess.run(
            ["ffprobe", "-v", "error", "-select_streams", "v:0", "-skip_frame", "nokey", "-show_entries",
             "frame=pts_time", "-of", "csv=p=0", str(path)], capture_output=True, text=True).stdout
        times = np.array([float(t) for t in re.findall(r"\d+\.\d+", out)])
    else:
        times = np.arange(len(bits)) / SAMPLE_FPS
    np.savez_compressed(cache, times=times, bits=bits, blank=blank)
    return Frames(times, bits, blank)


#: fingerprints of renders that were published and then deleted to free the disk (2026-12-29);
#: pass these .npz files to --published like videos
LIBRARY = Path("state/fingerprints")


def published_frames(path: Path) -> Frames:
    if path.suffix == ".npz":
        d = np.load(path)
        return Frames(d["times"], d["bits"], d["blank"])
    return sample(path, True)


def save_fingerprint(path: Path) -> Path:
    f = sample(path, True)
    if not len(f.times):
        raise ValueError(f"no keyframes read from {path}")
    LIBRARY.mkdir(parents=True, exist_ok=True)
    out = LIBRARY / f"{path.stem}.npz"
    np.savez_compressed(out, times=f.times, bits=f.bits, blank=f.blank)
    return out


def episodes(path: Path) -> List[Tuple[int, float, float]]:
    """(number, start, end) of every episode, split on black separators; cached."""
    cache = FP_DIR / f"{path.stem}_{path.stat().st_size}_eps.json"
    if cache.exists():
        return [tuple(e) for e in json.loads(cache.read_text())]
    total = cutter.duration_of(path)
    seps = cutter.find_boundaries(path)
    starts = [0.0] + [b for _, b in seps]
    ends = [a for a, _ in seps] + [total]
    eps = [(n, round(s, 2), round(e, 2)) for n, (s, e) in enumerate(zip(starts, ends), start=1)]
    FP_DIR.mkdir(parents=True, exist_ok=True)
    cache.write_text(json.dumps(eps))
    return eps


def aligned_hits(cand: Frames, start: float, end: float, pub: Frames) -> Tuple[int, int, float]:
    """(hits, expected, offset): the published keyframes that match the candidate's
    frames in [start, end) at one constant offset, out of those that should."""
    inside = (cand.times >= start) & (cand.times < end) & ~cand.blank
    usable = ~pub.blank
    if not inside.any() or not usable.any():
        return 0, 0, 0.0
    a = cand.bits[inside].astype(np.float32) * 2 - 1
    b = pub.bits[usable].astype(np.float32) * 2 - 1
    ci, pi = np.nonzero((a.shape[1] - a @ b.T) / 2 <= SAME_FRAME_BITS)
    if not len(ci):
        return 0, 0, 0.0
    offsets = pub.times[usable][pi] - cand.times[inside][ci]
    best = (0, 0, 0.0)
    for centre in np.unique(np.round(offsets)):
        hits = len(set(pi[np.abs(offsets - centre) <= OFFSET_SLACK].tolist()))
        if hits > best[0]:
            t = pub.times[usable]
            expected = int(((t >= start + centre) & (t < end + centre)).sum())
            best = (hits, max(expected, hits), float(centre))
    return best


def is_repeat(hits: int, expected: int) -> bool:
    return hits >= MIN_HITS and hits >= MIN_SHARE * expected


def best_match(cand: Frames, start: float, end: float,
               published: Sequence[Tuple[str, Frames]]) -> Optional[Tuple[str, int, int, float]]:
    """(name, hits, expected, time in that file) of the clearest repeat, or None."""
    best: Optional[Tuple[str, int, int, float]] = None
    for name, frames in published:
        hits, expected, offset = aligned_hits(cand, start, end, frames)
        if is_repeat(hits, expected) and (best is None or hits > best[1]):
            best = (name, hits, expected, start + offset)
    return best


def _clock(t: float) -> str:
    return f"{int(max(t, 0) // 60)}:{int(max(t, 0) % 60):02d}"


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--published", nargs="+", required=True, type=Path)
    parser.add_argument("--candidate", nargs="+", required=True, type=Path)
    args = parser.parse_args()

    with ThreadPoolExecutor(max_workers=4) as pool:
        pub_jobs = [pool.submit(published_frames, p) for p in args.published]
        cand_jobs = [pool.submit(sample, p, False) for p in args.candidate]
        eps_jobs = [pool.submit(episodes, p) for p in args.candidate]
        published = [(p.stem, job.result()) for p, job in zip(args.published, pub_jobs)]
        candidates = [(p, c.result(), e.result()) for p, c, e in zip(args.candidate, cand_jobs, eps_jobs)]

    for path, frames, eps in candidates:
        print(f"\n=== {path.stem}")
        new_s = 0.0
        for number, start, end in eps:
            if end - start < MIN_EPISODE_SECONDS:
                continue
            match = best_match(frames, start, end, published)
            tag = f"DUP of {match[0]} at {_clock(match[3])} ({match[1]}/{match[2]})" if match else "new"
            if not match:
                new_s += end - start
            print(f"  E{number:<2} {int(start // 60):>2}:{int(start % 60):02d} {end - start:>6.1f}s  {tag}")
        print(f"  -> {new_s / 60:.1f} min not yet published")


if __name__ == "__main__":
    main()
