"""Arabic text-to-speech for the paper series' ders 1, 2 and 3 (owner, 2026-12-19:
"don't want the Diyanet s2s anymore, just do Arabic text to speech").

The letter names (ders 1 and 2) and ders 3's words are spoken by ElevenLabs in voice
B's base voice (Jessica, as ``tts_eleven.py`` does for the numbers), then given only
the child shift by ``dub.py``. The besmele is Quran: it stays Osman Şahin's human
recording, untouched.

Each set is said as ONE utterance ("ألف. باء. تاء. ...") with ``language_code: ar``,
and cut per item at the gaps with the character timestamps: a lone word drifts to the
voice's English accent, a whole Arabic sentence stays Arabic (see the numbers). Turbo
v2.5 is used because it takes ``language_code`` and costs half a credit a character.

    python -m elifba.tts_arabic        # -> elifba/audio/arabic_tts/{names,words}/...
    python -m elifba.render harfler_1 --style paper --voice b
"""

from __future__ import annotations

import base64
import json
import re
import subprocess
import sys
from pathlib import Path

from elifba.dub import KEY_FILE, VOICE_ID, hear, norm
from elifba.storyboard import AUDIO, JE
from elifba.tts_eleven import SETTINGS, credits

OUT = AUDIO / "arabic_tts"
MODEL = "eleven_turbo_v2_5"
#: the letters' Arabic names, in JE's order (no harakat: these are common words)
NAMES = ["ألف", "باء", "تاء", "ثاء", "جيم", "حاء", "خاء", "دال", "ذال", "راء", "زاي", "سين", "شين", "صاد",
         "ضاد", "طاء", "ظاء", "عين", "غين", "فاء", "قاف", "كاف", "لام", "ميم", "نون", "هاء", "واو", "ياء"]
assert len(NAMES) == len(JE)
#: how many of ders 3's words to voice: the lesson keeps as many as fit in five minutes (12)
WORDS_VOICED = 15


def readable(word: str) -> str:
    """Diyanet writes a hamza-alif as a bare alif with its haraka (سَاَلَ); the voice needs أ."""
    return re.sub("ا(?=[َُ])", "أ", re.sub("ا(?=ِ)", "إ", word))


def take(name: str, items: list) -> Path:
    import requests
    out = OUT / "takes" / name
    if out.with_suffix(".json").exists():
        return out
    text = ". ".join(items) + "."
    body = {"text": text, "model_id": MODEL, "voice_settings": SETTINGS, "language_code": "ar"}
    r = requests.post(f"https://api.elevenlabs.io/v1/text-to-speech/{VOICE_ID}/with-timestamps"
                      "?output_format=mp3_44100_128", headers={"xi-api-key": KEY_FILE.read_text().strip()},
                      json=body, timeout=180)
    if not r.ok:
        raise SystemExit(f"text-to-speech {r.status_code}: {r.text[:300]}")
    j = r.json()
    out.parent.mkdir(parents=True, exist_ok=True)
    out.with_suffix(".mp3").write_bytes(base64.b64decode(j["audio_base64"]))
    out.with_suffix(".json").write_text(json.dumps({"text": text, "items": items, "alignment": j["alignment"]},
                                                   ensure_ascii=False), encoding="utf-8")
    return out


def split(base: Path, folder: Path) -> list:
    """Cut a take into its items at the middle of each gap; trim; return the files."""
    data = json.loads(base.with_suffix(".json").read_text(encoding="utf-8"))
    text, items, al = data["text"], data["items"], data["alignment"]
    assert "".join(al["characters"]) == text, "alignment does not match the text"
    st, en = al["character_start_times_seconds"], al["character_end_times_seconds"]
    spans, pos = [], 0
    for it in items:
        i = text.index(it, pos)
        spans.append((st[i], en[i + len(it) - 1]))
        pos = i + len(it)
    folder.mkdir(parents=True, exist_ok=True)
    # cut at the quietest 10 ms of each gap, not its middle: near the end of a take the
    # words run together (gaps of 0.15 s) and the middle was only 30 dB down
    import numpy as np
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", str(base.with_suffix(".mp3")), "-ac", "1", "-ar", "16000",
                          "-f", "f32le", "-"], capture_output=True, check=True).stdout
    x = np.frombuffer(raw, np.float32)
    env = np.sqrt(np.convolve(x ** 2, np.ones(160) / 160, "same"))[::160]          # 10 ms frames
    def quietest(a: float, b: float) -> float:
        i0, i1 = int(a * 100), max(int(a * 100) + 1, int(b * 100) + 1)
        return (i0 + int(np.argmin(env[i0:i1]))) / 100
    cuts = [quietest(spans[k][1] - 0.04, spans[k + 1][0] + 0.04) for k in range(len(spans) - 1)]
    files = []
    for k, (a, b) in enumerate(spans):
        lo = 0.0 if k == 0 else cuts[k - 1]
        hi = b + 0.6 if k == len(spans) - 1 else cuts[k]
        dst = folder / f"{k + 1}.wav"
        af = ("silenceremove=start_periods=1:start_threshold=-45dB:start_silence=0.02,areverse,"
              "silenceremove=start_periods=1:start_threshold=-45dB:start_silence=0.06,areverse,afade=t=in:d=0.01")
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", f"{lo:.3f}", "-to", f"{hi:.3f}", "-i",
                        str(base.with_suffix(".mp3")), "-af", af, "-ac", "1", "-ar", "44100", str(dst)], check=True)
        files.append(dst)
    return files


def word_items() -> list:
    from elifba.storyboard import yazilis_items
    return [w["text"] for w in yazilis_items()[:WORDS_VOICED]]


def build() -> dict:
    report = {}
    names = take("names", NAMES)
    for k, f in enumerate(split(names, OUT / "names")):
        report[f"names/{k + 1}"] = {"letter": JE[k], "said": NAMES[k], "heard": hear(f, "ar")}
    words = word_items()
    wtake = take("words", [readable(w) for w in words])
    for k, f in enumerate(split(wtake, OUT / "words")):
        report[f"words/{k + 1}"] = {"word": words[k], "said": readable(words[k]), "heard": hear(f, "ar")}
    (OUT / "index.json").write_text(json.dumps({"names": NAMES, "words": words}, ensure_ascii=False, indent=1),
                                    encoding="utf-8")
    (OUT / "report.json").write_text(json.dumps(report, ensure_ascii=False, indent=1), encoding="utf-8")
    return report


def name_file(letter: str) -> Path:
    return OUT / "names" / f"{JE.index(letter) + 1}.wav"


#: owner, 2026-12-19: "pronunciation of the words can be slowed down by 50%, compensate
#: for the voice frequency": the words are said at half speed, the voice's pitch kept
WORD_SPEED = 0.5
#: a slow speaker lengthens the vowels, not the consonants: voiced frames (vowels,
#: م ن ل ر) take most of the stretch, the rest (ت's burst, س ث ح خ, the silences) little,
#: so a stop stays a stop and a hiss does not drag
UNVOICED_STRETCH = 1.3
MAX_VOICED_STRETCH = 3.2


def slowed(src: Path, dst: Path, speed: float = WORD_SPEED, fs: int = 44100) -> None:
    """``src`` said ``1/speed`` times as long, at the same pitch and the same formants.

    Played slower, a recording drops in pitch (half speed is an octave down); resampled
    to keep the pitch, the formants shift instead. The WORLD vocoder keeps both: the
    clip is taken apart into pitch, spectral envelope and aperiodicity per 5 ms frame,
    the frames are spread out in time (the vowels most), and put back together. The
    pitch contour keeps its shape and register, only slower, so the child shift after
    it (dub.py) lands where it always did."""
    import numpy as np
    import pyworld as pw
    import soundfile as sf

    tmp = dst.with_suffix(".in.wav")
    dst.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(src), "-ac", "1", "-ar", str(fs), str(tmp)], check=True)
    x, fs = sf.read(tmp)
    tmp.unlink()
    x = x.astype(np.float64)
    f0, t = pw.harvest(x, fs, f0_floor=60, f0_ceil=700, frame_period=5.0)
    sp = pw.cheaptrick(x, f0, t, fs)
    ap = pw.d4c(x, f0, t, fs)
    n = len(f0)
    voiced = f0 > 0
    v, u = int(voiced.sum()), int((~voiced).sum())
    total = n / speed
    ru = UNVOICED_STRETCH
    rv = (total - u * ru) / max(v, 1)
    if rv > MAX_VOICED_STRETCH:                    # little voicing: the rest takes more
        rv = MAX_VOICED_STRETCH
        ru = (total - v * rv) / max(u, 1)
    rate = np.where(voiced, rv, ru)
    edges = np.concatenate([[0.0], np.cumsum(rate)])   # where each input frame starts, in output frames
    m = int(round(edges[-1]))
    src_pos = np.interp(np.arange(m) + 0.5, edges, np.arange(n + 1)) - 0.5
    src_pos = np.clip(src_pos, 0, n - 1)
    i0 = np.floor(src_pos).astype(int)
    i1 = np.minimum(i0 + 1, n - 1)
    w = (src_pos - i0)[:, None]
    # voicing from the nearer frame; pitch in log between two voiced frames
    near = np.where(w[:, 0] < 0.5, i0, i1)
    vo = voiced[near]
    lf = np.log(np.where(voiced, f0, 1.0))
    both = voiced[i0] & voiced[i1]
    lf_o = np.where(both, lf[i0] * (1 - w[:, 0]) + lf[i1] * w[:, 0], lf[near])
    f0o = np.where(vo, np.exp(lf_o), 0.0)
    spo = np.exp(np.log(sp[i0]) * (1 - w) + np.log(sp[i1]) * w)
    apo = ap[i0] * (1 - w) + ap[i1] * w
    y = pw.synthesize(np.ascontiguousarray(f0o), np.ascontiguousarray(spo), np.ascontiguousarray(apo), fs, frame_period=5.0)
    y = y / max(1e-9, float(np.abs(y).max())) * float(np.abs(x).max())
    sf.write(dst, y.astype(np.float32), fs)


def word_file(word: str) -> Path | None:
    """The word as the lesson says it: at WORD_SPEED, made once from the cut take."""
    index = OUT / "index.json"
    if not index.exists():
        return None
    words = json.loads(index.read_text(encoding="utf-8"))["words"]
    if word not in words:
        return None
    k = words.index(word) + 1
    src, slow = OUT / "words" / f"{k}.wav", OUT / f"words_x{WORD_SPEED:g}" / f"{k}.wav"
    if not slow.exists() or slow.stat().st_mtime < src.stat().st_mtime:
        slowed(src, slow)
    return slow


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    print("credits before:", credits())
    for k, v in build().items():
        said, heard = v["said"], v["heard"]
        print(k, v.get("letter") or v.get("word"), said, "| heard:", heard,
              "" if norm(heard).replace(" ", "") == norm(said).replace(" ", "") else "  <- CHECK")
    print("credits after:", credits())
