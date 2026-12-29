"""The Arabic numbers 1-20, spoken by a free Microsoft neural voice with voice B's child shift.

Voice B itself (ElevenLabs) has no credits until 2027-01-12: about 85 are needed for the
twenty words and 20 were left on 2026-12-25. This voice stands in; make the words with
``elifba.tts_arabic``'s method once there are credits, if the owner prefers voice B.

The whole count is said as one utterance and cut per word at the quietest moment between
two words (a lone word is said flatter and faster). Fully vowelled, so nothing is guessed.

    python -m counting.voice_ar                         # -> elifba/audio/numbers_edge/ar/<n>.wav
    python -m counting.voice_ar ar-EG-SalmaNeural       # another voice, next to it
"""

from __future__ import annotations

import asyncio
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "elifba" / "audio" / "numbers_edge"
VOICE = "ar-SA-ZariyahNeural"
WORDS = ["واحِد", "اِثْنان", "ثَلاثة", "أَرْبَعة", "خَمْسة", "سِتّة", "سَبْعة", "ثَمانِية", "تِسْعة", "عَشَرة",
         "أَحَدَ عَشَر", "اِثْنا عَشَر", "ثَلاثةَ عَشَر", "أَرْبَعةَ عَشَر", "خَمْسةَ عَشَر", "سِتّةَ عَشَر", "سَبْعةَ عَشَر", "ثَمانِيةَ عَشَر",
         "تِسْعةَ عَشَر", "عِشْرُونْ"]  # without the last sukun the voice says the oblique "ishrin"
RATE = "-20%"


async def _say(voice: str, words: list, mp3: Path, comma: str) -> list:
    import edge_tts
    for attempt in range(8):                                     # the line drops now and then: retry
        try:
            audio, marks = b"", []
            async for c in edge_tts.Communicate(comma.join(words) + ".", voice, rate=RATE, boundary="WordBoundary").stream():
                if c["type"] == "audio":
                    audio += c["data"]
                elif c["type"] == "WordBoundary":
                    marks.append((c["offset"] / 1e7, (c["offset"] + c["duration"]) / 1e7, c["text"]))
            mp3.write_bytes(audio)
            return marks
        except Exception as e:                                   # noqa: BLE001 - any network failure
            print(f"  {voice}: {type(e).__name__}, again ({attempt + 1})", flush=True)
            await asyncio.sleep(2)
    raise SystemExit(f"no answer for {voice}")


def take(voice: str, words: list = WORDS, base: Path | None = None, comma: str = "، ") -> tuple:
    """The words in one go and when each starts and ends, cached at ``base``."""
    base = base or OUT / "takes" / voice
    base.parent.mkdir(parents=True, exist_ok=True)
    meta = base.with_suffix(".json")
    if not meta.exists():
        marks = asyncio.run(_say(voice, words, base.with_suffix(".mp3"), comma))
        meta.write_text(json.dumps(marks, ensure_ascii=False), encoding="utf-8")
    marks = [m for m in json.loads(meta.read_text(encoding="utf-8")) if any(ch.isalpha() for ch in m[2])]
    spans, i = [], 0
    for w in words:
        k = len(w.split())
        spans.append((marks[i][0], marks[i + k - 1][1]))
        i += k
    assert i == len(marks), f"{voice}: {len(marks)} words timed, {i} expected"
    return base.with_suffix(".mp3"), spans


def build(voice: str, folder: Path, words: list = WORDS, names: list | None = None, base: Path | None = None, comma: str = "، ", child: bool = True) -> None:
    """One file per word, ``names`` (1, 2, 3 ... when left out), with voice B's child shift unless ``child`` is off."""
    import numpy as np
    import soundfile as sf
    from elifba.dub import VARIANTS, childify
    names = names or [str(n) for n in range(1, len(words) + 1)]
    mp3, spans = take(voice, words, base, comma)
    fs = 44100
    x = np.frombuffer(subprocess.run(["ffmpeg", "-v", "error", "-i", str(mp3), "-ac", "1", "-ar", str(fs), "-f", "f32le", "-"],
                                     capture_output=True, check=True).stdout, np.float32)
    hop = fs // 100
    env = np.sqrt(np.convolve(x ** 2, np.ones(hop) / hop, "same"))[::hop]
    cuts = [0.0]
    for (_, b), (a, _) in zip(spans, spans[1:]):
        i0, i1 = int((b - 0.05) * 100), int((a + 0.05) * 100) + 1
        cuts.append((i0 + int(np.argmin(env[i0:i1]))) / 100)
    cuts.append(len(x) / fs)
    folder.mkdir(parents=True, exist_ok=True)
    for n, name in enumerate(names, 1):
        seg = x[int(cuts[n - 1] * fs):int(cuts[n] * fs)]
        loud = np.nonzero(np.abs(seg) > np.abs(seg).max() * 10 ** (-42 / 20))[0]
        seg = seg[max(0, loud[0] - int(0.02 * fs)):loud[-1] + int(0.06 * fs)]
        if not child:
            sf.write(folder / f"{name}.wav", seg, fs)
            continue
        clean = folder / f"{name}.clean.wav"
        sf.write(clean, seg, fs)
        childify(clean, folder / f"{name}.wav", *VARIANTS[0])
        clean.unlink()


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    plain = "--plain" in sys.argv
    for v in [a for a in sys.argv[1:] if a != "--plain"] or [VOICE]:
        dst = OUT / (("ar" if v == VOICE else f"ar_{v}") + ("_plain" if plain else ""))
        build(v, dst, child=not plain)
        import soundfile as sf
        print(v, "->", dst, [round(sf.info(str(dst / f"{n}.wav")).duration, 2) for n in range(1, 21)])
