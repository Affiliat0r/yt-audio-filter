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


def word_file(word: str) -> Path | None:
    index = OUT / "index.json"
    if not index.exists():
        return None
    words = json.loads(index.read_text(encoding="utf-8"))["words"]
    return OUT / "words" / f"{words.index(word) + 1}.wav" if word in words else None


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    print("credits before:", credits())
    for k, v in build().items():
        said, heard = v["said"], v["heard"]
        print(k, v.get("letter") or v.get("word"), said, "| heard:", heard,
              "" if norm(heard).replace(" ", "") == norm(said).replace(" ", "") else "  <- CHECK")
    print("credits after:", credits())
