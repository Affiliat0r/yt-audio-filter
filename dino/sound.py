"""The sound of the story, computed: a river, a little wind, birds, every footstep, and the animals' calls."""
from __future__ import annotations

from pathlib import Path

import numpy as np

RATE = 48000


def _band(n: int, lo: float, hi: float, seed: int, tilt: float = 0.0) -> np.ndarray:
    """Noise between two frequencies with soft edges."""
    f = np.fft.rfftfreq(n, 1 / RATE)
    spec = np.fft.rfft(np.random.default_rng(seed).standard_normal(n))
    x = np.fft.irfft(spec / (1 + (lo / np.maximum(f, 1)) ** 4) / (1 + (f / hi) ** 4) * np.maximum(f, 20) ** tilt, n)
    return x / np.sqrt(np.mean(x ** 2))


def _slow(n: int, every: float, seed: int) -> np.ndarray:
    k = int(n / RATE / every) + 3
    return np.interp(np.arange(n) / RATE / every, np.arange(k), np.random.default_rng(seed).random(k))


def _call(length: float, low: float, high: float, seed: int, breath: float = 0.02) -> np.ndarray:
    """A soft hum that rises and sinks: harmonics of one pitch through two slow resonances."""
    n = int(length * RATE)
    u = np.linspace(0, 1, n)
    pitch = low + (high - low) * np.sin(np.pi * u ** 0.8) ** 1.3
    pitch *= 1 + 0.012 * np.sin(2 * np.pi * 5.1 * u * length) * u
    ph = 2 * np.pi * np.cumsum(pitch) / RATE
    x = np.zeros(n)
    for h in range(1, 14):
        f = pitch * h
        x += np.sin(h * ph) * (1 / (1 + ((f - low * 2.6) / (low * 1.5)) ** 2) + 0.5 / (1 + ((f - low * 6) / (low * 2)) ** 2)) / h ** 0.35
    x += breath * _band(n, 300, 1500, seed)
    return x / np.abs(x).max() * np.sin(np.pi * np.clip(u * 1.02, 0, 1)) ** 0.7


def build(film: dict, out: Path) -> None:
    import soundfile as sf
    dur, rng = film["duration"], np.random.default_rng(5)
    n = int((dur + 1) * RATE)
    t = np.arange(n) / RATE
    bus = np.zeros((n, 2))

    def add(at: float, x: np.ndarray, gain: float, pan: float = 0.0) -> None:
        i = int(at * RATE)
        x = x[: max(0, n - i)]
        a = (np.clip(pan, -1, 1) * 0.7 + 1) * np.pi / 4
        bus[i:i + len(x), 0] += x * gain * np.cos(a)
        bus[i:i + len(x), 1] += x * gain * np.sin(a)

    meadow, water = film["shots"][0], film["shots"][1]
    near = np.interp(t, [meadow, water - 0.15, water + 0.15, dur], [0.10, 0.16, 1.0, 0.8])
    for c in (0, 1):
        bus[:, c] += 0.010 * _band(n, 120, 700, 10 + c) * (0.4 + _slow(n, 2.5, 20 + c))                       # wind
        bus[:, c] += near * (0.020 * _band(n, 350, 2600, 30 + c, -0.5) * (0.75 + 0.5 * _slow(n, 0.35, 40 + c)))  # river
    for k in range(int(dur * 9)):                                                                              # bubbles
        at, f = rng.random() * dur, 380 + 900 * rng.random() ** 2
        m = int(0.05 * RATE)
        u = np.arange(m) / RATE
        add(at, np.sin(2 * np.pi * (f * u + 2200 * u ** 2)) * np.exp(-u * 75) * np.minimum(u * 900, 1), 0.016 * float(np.interp(at, t[::480], near[::480])), rng.uniform(-0.8, 0.8))
    for at in (0.9, 2.7, 6.0, 7.4, 12.4, 19.5, 27.0, 31.0):                                                     # a bird far off
        f, pan = rng.uniform(2500, 3600), rng.uniform(-0.9, 0.9)
        for j in range(rng.integers(2, 5)):
            m = int(rng.uniform(0.07, 0.13) * RATE)
            u = np.linspace(0, 1, m)
            fr = f * (1 + 0.22 * np.sin(np.pi * u * rng.uniform(0.7, 1.6)))
            add(at + j * 0.17, np.sin(2 * np.pi * np.cumsum(fr) / RATE) * np.sin(np.pi * u) ** 2, 0.011, pan)
    for s in film["steps"]:                                                                                    # the feet
        big = s["who"] == 0
        m = int((0.30 if big else 0.10) * RATE)
        u = np.arange(m) / RATE
        f0 = (62 if big else 190 + 25 * s["who"]) * rng.uniform(0.94, 1.06)
        x = np.sin(2 * np.pi * (f0 * u + f0 * 0.05 * (1 - np.exp(-u * 30)))) * np.exp(-u * (15 if big else 60)) * np.minimum(u * 400, 1)
        x += (0.16 if big else 0.22) * _band(m, 500, 2500, int(rng.integers(1e6))) * np.exp(-u * (40 if big else 80)) * np.minimum(u * 300, 1)
        add(s["t"], x, 0.17 if big else 0.030, s["x"])
    for at, who, gain, pan in film["calls"]:
        add(at, _call(1.5, 88, 132, 3, 0.05) if who == 0 else _call(0.34, 470 + 90 * who, 690 + 110 * who, who), gain, pan)
    fade = np.minimum(np.minimum(t / 0.6, 1), np.clip((dur - t) / 0.9, 0, 1))
    bus *= fade[:, None]
    bus *= 0.5 / np.abs(bus).max()
    sf.write(str(out), bus, RATE, subtype="PCM_16")
