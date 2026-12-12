"""Voice B: Diyanet's recordings re-voiced as a little girl (owner's choice, 2026-12-12).

Not text-to-speech: the human performance is kept (its pronunciation, timing and
breath) and only the voice changes, in two steps:

1. ElevenLabs Voice Changer (speech-to-speech, ``eleven_multilingual_sts_v2``)
   re-voices the recording with a young woman's voice ("Jessica", a premade
   voice: the free plan allows no library or designed voices through the API).
2. The WORLD vocoder lifts it to a child's register: F0 to ~290 Hz, the
   spectral envelope (formants) up 12%, as a smaller vocal tract would.

Whisper read Diyanet's originals 6/6 and the first text-to-speech attempts 2/6;
listen to every lesson's syllables before publishing a dubbed render.

The key is read from ``~/.yt-audio-filter/elevenlabs_key.txt``. Results are cached
under ``elifba/audio/dub_b/`` (gitignored, like all audio), mirroring the source
path, so a lesson re-renders without new API calls. The besmele is never dubbed:
Quran recitation stays the reciter's own.

    python -m elifba.dub karisik_hareke      # dub every voice clip one lesson uses
"""

from __future__ import annotations

import subprocess
import sys
import time
from pathlib import Path

import numpy as np

from elifba.storyboard import ROOT, episode

DUB_DIR = ROOT / "audio" / "dub_b"
VOICE_ID = "cgSgspJ2msm6clMCkdW9"          # Jessica (premade)
STS_MODEL = "eleven_multilingual_sts_v2"
TARGET_F0 = 290.0
FORMANT = 1.12
LIVELY = 1.15
KEY_FILE = Path.home() / ".yt-audio-filter" / "elevenlabs_key.txt"


def childify(src: Path, dst: Path, target_f0: float = TARGET_F0, formant: float = FORMANT,
             lively: float = LIVELY, fs: int = 44100) -> None:
    """Raise F0 to a child's range and stretch the spectral envelope up the frequency axis."""
    import pyworld as pw
    import soundfile as sf

    tmp = dst.with_suffix(".in.wav")
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(src), "-ac", "1", "-ar", str(fs), str(tmp)], check=True)
    x, fs = sf.read(tmp)
    x = x.astype(np.float64)
    f0, t = pw.harvest(x, fs, f0_floor=60, f0_ceil=700, frame_period=5.0)
    sp = pw.cheaptrick(x, f0, t, fs)
    ap = pw.d4c(x, f0, t, fs)
    voiced = f0 > 0
    med = np.median(f0[voiced]) if voiced.any() else target_f0
    lf0 = np.log(target_f0) + (np.log(np.where(voiced, f0, med)) - np.log(med)) * lively
    f0n = np.where(voiced, np.exp(lf0), 0.0)
    bins = sp.shape[1]
    src_idx = np.arange(bins) / formant
    spn = np.exp(np.stack([np.interp(src_idx, np.arange(bins), np.log(frame)) for frame in sp]))
    apn = np.stack([np.interp(src_idx, np.arange(bins), frame) for frame in ap])
    y = pw.synthesize(f0n, spn, apn, fs, frame_period=5.0)
    y = y / max(1e-9, float(np.abs(y).max())) * 0.9
    sf.write(dst, y.astype(np.float32), fs)
    tmp.unlink()


def speech_to_speech(src: Path, dst: Path) -> None:
    import requests

    key = KEY_FILE.read_text().strip()
    last = None
    for attempt in range(8):                       # the line drops now and then: retry
        try:
            with open(src, "rb") as f:
                r = requests.post(f"https://api.elevenlabs.io/v1/speech-to-speech/{VOICE_ID}",
                                  headers={"xi-api-key": key}, timeout=120,
                                  data={"model_id": STS_MODEL, "remove_background_noise": "false",
                                        "voice_settings": '{"stability": 0.5, "similarity_boost": 0.9, "style": 0.3}'},
                                  files={"audio": (src.name, f, "audio/mpeg")})
            if r.ok:
                dst.write_bytes(r.content)
                return
            last = f"{r.status_code} {r.text[:200]}"
            if r.status_code in (401, 402, 403):
                break
        except requests.RequestException as e:
            last = repr(e)
        time.sleep(3)
    raise RuntimeError(f"speech-to-speech failed for {src.name}: {last}")


def dubbed(path: Path) -> Path:
    """The voice-B version of a recording under ``elifba/``, made once and cached."""
    rel = path.resolve().relative_to(ROOT)
    out = (DUB_DIR / rel).with_suffix(".wav")
    if out.exists():
        return out
    out.parent.mkdir(parents=True, exist_ok=True)
    sts = out.with_suffix(".sts.mp3")
    if not sts.exists():
        speech_to_speech(path, sts)
    childify(sts, out)
    return out


def dub_timeline(timeline: dict) -> dict:
    """Point every voice clip of a timeline at its voice-B version (not the besmele)."""
    for item in timeline["audio"]:
        if item["kind"] != "voice":
            continue
        item["path"] = str(dubbed(ROOT / item["path"]).relative_to(ROOT)).replace("\\", "/")
    return timeline


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    tl = episode(sys.argv[1] if len(sys.argv) > 1 else "karisik_hareke")
    paths = sorted({a["path"] for a in tl["audio"] if a["kind"] == "voice"})
    for i, p in enumerate(paths):
        print(f"{i + 1}/{len(paths)}", p, "->", dubbed(ROOT / p).relative_to(ROOT), flush=True)
