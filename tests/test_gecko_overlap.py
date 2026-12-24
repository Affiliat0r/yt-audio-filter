"""scripts/gecko_overlap.py must find an episode inside one of our own cuts.

Cut uploads join episodes with no black frame left between them. Splitting the
published side on black frames saw one 20-minute episode there, so repeats were
reported as new and published again (docs/lessons-learned.md, 2026-12-24).
"""

import importlib.util
from pathlib import Path

import numpy as np

SCRIPT = Path(__file__).resolve().parent.parent / "scripts" / "gecko_overlap.py"
spec = importlib.util.spec_from_file_location("gecko_overlap", SCRIPT)
go = importlib.util.module_from_spec(spec)
spec.loader.exec_module(go)

FPS = go.SAMPLE_FPS


def episode(seed: int, seconds: int) -> np.ndarray:
    """A made-up episode: every second its own random picture."""
    rng = np.random.default_rng(seed)
    return np.repeat(rng.random((seconds, 256)) > 0.5, FPS, axis=0)


def dense(bits: np.ndarray) -> "go.Frames":
    return go.Frames(np.arange(len(bits)) / FPS, bits, np.zeros(len(bits)))


def keyframes(bits: np.ndarray, every: int = 10) -> "go.Frames":
    i = np.arange(0, len(bits), every * FPS)
    return go.Frames(i / FPS, bits[i], np.zeros(len(i)))


A, B, C, NEW = (episode(s, 120) for s in (1, 2, 3, 4))
CUT_UPLOAD = keyframes(np.concatenate([A, B, C]))  # no separators inside


def test_an_episode_inside_a_cut_upload_is_found():
    cand = dense(np.concatenate([NEW, B]))
    match = go.best_match(cand, 120, 240, [("upload", CUT_UPLOAD)])
    assert match is not None and match[0] == "upload"
    assert abs(match[3] - 120) <= go.OFFSET_SLACK


def test_a_different_episode_length_does_not_hide_a_repeat():
    """The old version compared lengths and missed a repeat trimmed by a few seconds."""
    cand = dense(np.concatenate([NEW, B[: 110 * FPS]]))
    assert go.best_match(cand, 120, 230, [("upload", CUT_UPLOAD)]) is not None


def test_a_new_episode_stays_new():
    cand = dense(np.concatenate([NEW, B]))
    assert go.best_match(cand, 0, 120, [("upload", CUT_UPLOAD)]) is None


def test_a_shared_shot_is_not_a_repeat():
    """Every episode reuses the garage: a few matching seconds prove nothing."""
    mixed = NEW.copy()
    mixed[40 * FPS : 50 * FPS] = B[40 * FPS : 50 * FPS]
    assert go.best_match(dense(mixed), 0, 120, [("upload", CUT_UPLOAD)]) is None


def test_blank_frames_do_not_match_each_other():
    black = np.zeros((120 * FPS, 256), dtype=bool)
    cand = go.Frames(np.arange(len(black)) / FPS, black, np.ones(len(black)))
    pub = go.Frames(np.arange(0, 120, 10.0), black[:12], np.ones(12))
    assert go.best_match(cand, 0, 120, [("upload", pub)]) is None
