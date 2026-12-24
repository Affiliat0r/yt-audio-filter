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
path, so a lesson re-renders without new API calls. The besmele is dubbed too
(owner, 2026-12-12: one voice for the whole lesson).

    python -m elifba.dub karisik_hareke      # dub every voice clip one lesson uses
"""

from __future__ import annotations

import os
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


#: From most childlike to mildest. Each clip takes the first that Whisper hears the way it
#: hears Diyanet's original (review round 1: the strongest shift alone lost consonants,
#: Whisper 5-6/28 against 19-20/28 for the originals).
VARIANTS = [(290.0, 1.12), (270.0, 1.09), (250.0, 1.06), (230.0, 1.03)]
MANIFEST = DUB_DIR / "manifest.json"
_whisper = None


def hear(path: Path, language: str = "ar") -> str:
    global _whisper
    if _whisper is None:
        from faster_whisper import WhisperModel
        _whisper = WhisperModel("medium", device="cpu", compute_type="int8")
    segs, _ = _whisper.transcribe(str(path), language=language, beam_size=5)
    return " ".join(s.text.strip() for s in segs)


def norm(text: str) -> str:
    """Letters only: no harakat, tatweel or spaces; alif and ya forms unified; drawn-out letters once."""
    import re
    marks = "\u064B-\u065F\u0670\u06D6-\u06ED\u0640"
    text = re.sub("[" + marks + r"\s.,!?\u060C\u061F]", "", text)
    for a, b in (("\u0623", "\u0627"), ("\u0625", "\u0627"), ("\u0622", "\u0627"), ("\u0649", "\u064A"), ("\u0629", "\u0647")):
        text = text.replace(a, b)
    return re.sub(r"(.)\1+", r"\1", text)


def syllable(text: str) -> tuple:
    """(consonant, vowel) of what Whisper heard: a syllable is right when both are.
    Exact text is too strict for single syllables ("ت" and "ته" are both "te")."""
    n = norm(text)
    if not n:
        return ("", "")
    rest = n[1:3]
    vowel = "u" if "\u0648" in rest else "i" if "\u064A" in rest else "a"
    return (n[0], vowel)


def trim(src: Path, dst: Path) -> None:
    """Cut the silence and room noise around a clip (Whisper hallucinated "شكرا" on it)."""
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(src), "-af",
                    "silenceremove=start_periods=1:start_threshold=-42dB:start_silence=0.03,areverse,"
                    "silenceremove=start_periods=1:start_threshold=-42dB:start_silence=0.06,areverse,"
                    "afade=t=in:d=0.01", "-ac", "1", "-ar", "44100", str(dst)], check=True)


BATCH_DIR = DUB_DIR / "_batch"


def batch_sts(paths: list) -> None:
    """Send every clip through the Voice Changer in one recording, 0.8 s apart, and cut
    it back into clips. Alone, a 0.4-1 s syllable lost its consonant (بُ came back "نه");
    with the others around it the converter keeps more of them."""
    import json
    import soundfile as sf

    BATCH_DIR.mkdir(parents=True, exist_ok=True)
    index = BATCH_DIR / "index.json"
    known = json.loads(index.read_text(encoding="utf-8")) if index.exists() else {}
    todo = [p for p in paths if str(p) not in known]
    if not todo:
        return
    fs = 44100
    gap = np.zeros(int(0.8 * fs))
    parts, offs, t = [gap], [], len(gap)
    for p in todo:
        tmp = BATCH_DIR / "_in.wav"
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(ROOT / p), "-ac", "1", "-ar", str(fs), str(tmp)], check=True)
        x, _ = sf.read(tmp)
        x = x / max(1e-6, float(np.abs(x).max())) * 0.8
        offs.append((p, t, t + len(x)))
        parts += [x, gap]
        t += len(x) + len(gap)
    n = len(known)
    src, out = BATCH_DIR / f"batch{n}_in.wav", BATCH_DIR / f"batch{n}_sts.mp3"
    sf.write(src, np.concatenate(parts).astype(np.float32), fs)
    speech_to_speech(src, out)
    wav = out.with_suffix(".wav")
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(out), "-ac", "1", "-ar", str(fs), str(wav)], check=True)
    y, _ = sf.read(wav)
    for p, a0, b0 in offs:
        seg = BATCH_DIR / (str(p).replace("/", "_").replace("\\", "_") + ".wav")
        sf.write(seg, y[max(0, a0 - int(0.08 * fs)): b0 + int(0.12 * fs)].astype(np.float32), fs)
        known[str(p)] = str(seg.relative_to(ROOT))
    index.write_text(json.dumps(known, ensure_ascii=False, indent=1), encoding="utf-8")


def _batch_of(rel) -> Path | None:
    import json
    index = BATCH_DIR / "index.json"
    if not index.exists():
        return None
    known = json.loads(index.read_text(encoding="utf-8"))
    key = str(rel).replace("\\", "/")
    return ROOT / known[key] if key in known else None


def _manifest() -> dict:
    import json
    return json.loads(MANIFEST.read_text(encoding="utf-8")) if MANIFEST.exists() else {}


def word(text: str) -> str:
    """A spoken word in a Latin-script language, for comparing what Whisper heard
    (numbers: "Twaalf." and "twaalf" are the same word; "12" is too)."""
    import re
    return re.sub(r"[^0-9a-zà-ÿçğıöşü]", "", text.lower())


def same(heard: str, heard_orig: str, language: str) -> bool:
    if language == "ar":
        return syllable(heard) == syllable(heard_orig)
    return word(heard) == word(heard_orig)


def _expected_word(rel) -> tuple | None:
    """(n, word) for a numbers recording (audio/numbers/<lang>/<n>.<ext>), else None."""
    parts = Path(rel).parts
    if len(parts) < 4 or not parts[-3].startswith("numbers"):
        return None
    from elifba.fetch_numbers import WORDS
    n = int(Path(parts[-1]).stem)
    return n, WORDS[parts[-2]][n - 1]


def dubbed(path: Path, language: str = "ar") -> Path:
    """The voice-B version of a recording under ``elifba/``, made once and cached.
    ``language`` is what Whisper listens for when it checks the new voice against the
    original: Arabic for Diyanet, nl / tr / en for the numbers."""
    import json
    rel = Path(os.path.abspath(path)).relative_to(ROOT)          # not resolve(): audio/ may be a link
    out = (DUB_DIR / rel).with_suffix(".wav")
    man = _manifest()
    if out.exists() and str(rel) in man:
        return out
    out.parent.mkdir(parents=True, exist_ok=True)
    if rel.parts[1:3] == ("arabic_tts", "syllables"):
        # lone syllables from text (tts_syllables.py): Whisper cannot judge one on its own (it
        # heard a human رَ as "إلى اللقاء"), and choosing by it gave neighbours different
        # voices. One child shift for all of them; checked in rows instead
        childify(path, out, *VARIANTS[0])
        man[str(rel)] = {"source": "tts", "f0": VARIANTS[0][0], "formant": VARIANTS[0][1], "match": None}
        MANIFEST.write_text(json.dumps(man, ensure_ascii=False, indent=1), encoding="utf-8")
        return out
    sts = out.with_suffix(".sts.mp3")
    # the batch version first; a clip converted on its own costs credits again (the free
    # plan's 10,000 a month), so that is made only when the batch version fails
    sources = []
    if rel.parts[1] in ("numbers_tts", "arabic_tts"):
        # already Jessica's voice, made from the text (tts_eleven.py): only the child shift
        sources.append(("tts", path))
    else:
        batch = _batch_of(rel)
        if batch is not None and batch.exists():
            sources.append(("batch", batch))
        sources.append(("single", sts))
    heard_orig = hear(path, language)
    # every version (source x childlike shift) is scored by how close Whisper hears it to
    # the original: a syllable must match exactly; a word or number scores by similarity
    # (2026-12-19: taking the first version of every word let 5 of 11 drift, ترك -> "شكرا لك")
    # a syllable or a letter's name, not a word: Diyanet's words sit in the "uygulama" pages
    short = language == "ar" and "uygulama" not in str(rel) and len(norm(heard_orig)) <= 3
    expected = _expected_word(rel)
    def score(heard: str) -> float:
        import difflib
        if short:
            return 1.0 if syllable(heard) == syllable(heard_orig) else 0.0
        if language == "ar":
            a, b = norm(heard), norm(heard_orig)
            return difflib.SequenceMatcher(None, a, b).ratio() if a and b else 0.0
        # a number: Whisper writes "13" for "dertien" and hears "twee" as "TV" even in the
        # original, so the known word counts too, and so does its numeral
        h = word(heard)
        if expected and h == str(expected[0]):
            return 1.0
        refs = [word(heard_orig)] + ([word(expected[1])] if expected else [])
        return max((difflib.SequenceMatcher(None, h, r).ratio() for r in refs if r and h), default=0.0)
    best = None
    for name, src in sources:
        if name == "single":
            if best and best["score"] >= 0.75:          # close enough: spare the credits
                break
            if not sts.exists():
                speech_to_speech(path, sts)
        clean = out.with_suffix(f".{name}.clean.wav")
        trim(src, clean)
        for f0, fm in VARIANTS:
            childify(clean, out, target_f0=f0, formant=fm)
            heard = hear(out, language)
            sc = score(heard)
            if best is None or sc > best["score"]:
                best = {"source": name, "f0": f0, "formant": fm, "heard": heard, "score": round(sc, 3)}
            if sc >= 1.0:
                break
        if best["score"] >= 1.0:
            break
    clean = out.with_suffix(f".{best['source']}.clean.wav")       # write the winner back
    childify(clean, out, target_f0=best["f0"], formant=best["formant"])
    chosen = {**best, "match": best["score"] >= (1.0 if short else 0.75)}
    chosen["original_heard"] = heard_orig
    man[str(rel)] = chosen
    MANIFEST.write_text(json.dumps(man, ensure_ascii=False, indent=1), encoding="utf-8")
    return out


def dub_timeline(timeline: dict) -> dict:
    """Point every clip of a timeline, the besmele included, at its voice-B version."""
    language = timeline.get("language", "ar")
    batch_sts(sorted({a["path"] for a in timeline["audio"] if a["kind"] == "voice" and "_tts" not in a["path"]}))
    for item in timeline["audio"]:
        if item["kind"] != "voice" and timeline.get("quran_human"):
            continue                   # the besmele stays the reciter's own recording
        lang = language if item["kind"] == "voice" else "ar"
        item["path"] = str(dubbed(ROOT / item["path"], lang).relative_to(ROOT)).replace("\\", "/")
    return timeline


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    tl = episode(sys.argv[1] if len(sys.argv) > 1 else "karisik_hareke")
    paths = sorted({a["path"] for a in tl["audio"]})
    batch_sts([p for p in paths if "quran" not in p])
    for i, p in enumerate(paths):
        print(f"{i + 1}/{len(paths)}", p, "->", dubbed(ROOT / p).relative_to(ROOT), flush=True)
