"""The numbers 1-20 spoken by ElevenLabs text-to-speech in voice B's own voice
(owner, 2026-12-19: the Commons recordings re-voiced by speech-to-speech sounded
"truly abysmal"; "try harder with eleven labs").

Why text-to-speech here: the Commons files are amateur recordings by several
speakers; speech-to-speech carried their noise and accents into the new voice and
then the child shift (WORLD) vocoded the artefacts once more. Generated straight
from the word, the voice says exactly "twaalf", cleanly, and the same child shift
as every other voice-B clip makes it voice B (``dub.py`` skips speech-to-speech for
these files).

    python -m elifba.tts_eleven            # -> elifba/audio/numbers_tts/<lang>/<n>.(wav|mp3)
    python -m elifba.render getallen --style paper --voice b

Each word is said on its own, with ``previous_text`` in the same language so the
model reads "On." as Turkish ten and not English "on", and in a counting tone.
Every take is checked by Whisper against its word; a take that fails is retried
once with a different seed. Credits: ~1 per character of the word (free plan).
"""

from __future__ import annotations

import json
import sys
import time
from pathlib import Path

from elifba.dub import KEY_FILE, VOICE_ID, hear, word
from elifba.fetch_numbers import WORDS
from elifba.storyboard import AUDIO

OUT = AUDIO / "numbers_tts"
MODEL = "eleven_multilingual_v2"
CONTEXT = {"nl": "Kom, we gaan samen tellen!", "tr": "Hadi, birlikte sayalım!", "en": "Come on, let's count together!"}
SETTINGS = {"stability": 0.55, "similarity_boost": 0.8, "style": 0.25, "use_speaker_boost": True, "speed": 0.9}


def spoken(lang: str, n: int) -> str:
    w = WORDS[lang][n - 1]
    return w[0].upper() + w[1:] + "."


def credits() -> tuple:
    import requests
    r = requests.get("https://api.elevenlabs.io/v1/user/subscription",
                     headers={"xi-api-key": KEY_FILE.read_text().strip()}, timeout=30).json()
    return r.get("character_count"), r.get("character_limit")


def tts(text: str, lang: str, dst: Path, seed: int) -> Path:
    import requests
    body = {"text": text, "model_id": MODEL, "voice_settings": SETTINGS, "previous_text": CONTEXT[lang],
            "seed": seed}
    last = None
    for _ in range(6):
        try:
            r = requests.post(f"https://api.elevenlabs.io/v1/text-to-speech/{VOICE_ID}?output_format=mp3_44100_128",
                              headers={"xi-api-key": KEY_FILE.read_text().strip()}, json=body, timeout=120)
            if r.ok:
                dst.parent.mkdir(parents=True, exist_ok=True)
                dst.write_bytes(r.content)
                return dst
            last = f"{r.status_code} {r.text[:300]}"
            if r.status_code in (400, 401, 402, 403, 422):
                break
        except requests.RequestException as e:
            last = repr(e)
        time.sleep(3)
    raise SystemExit(f"text-to-speech failed for {text!r}: {last}")


def ok(path: Path, lang: str, n: int) -> tuple:
    heard = word(hear(path, lang))
    return heard in (word(WORDS[lang][n - 1]), str(n)), heard


def build(langs, only=None) -> dict:
    report = {}
    for lang in langs:
        for n in (only or range(1, 21)):
            dst = OUT / lang / f"{n}.mp3"
            if dst.exists() and only is None:
                continue
            good, heard = False, ""
            for seed in (11, 23):
                tts(spoken(lang, n), lang, dst, seed)
                good, heard = ok(dst, lang, n)
                if good:
                    break
            report[f"{lang}/{n}"] = {"text": spoken(lang, n), "heard": heard, "ok": good}
            print(lang, n, spoken(lang, n), "heard:", heard, "OK" if good else "CHECK", flush=True)
    log = OUT / "report.json"
    old = json.loads(log.read_text(encoding="utf-8")) if log.exists() else {}
    log.write_text(json.dumps({**old, **report}, ensure_ascii=False, indent=1), encoding="utf-8")
    return report


#: Dutch and Turkish are said as one count ("Eén. Twee. ... Twintig.") and cut per word:
#: on its own a word drifts to the voice's English accent (Whisper language-ID on a lone
#: "tien": English 0.99), in a whole Dutch sentence it stays Dutch (0.92). Turkish is
#: forced with language_code on turbo v2.5 (0.98). English stays word by word (20/20).
COUNT_MODEL = {"nl": "eleven_multilingual_v2", "tr": "eleven_turbo_v2_5"}


def count_take(lang: str) -> Path:
    """The whole count in one take, with character timestamps, cached."""
    import base64
    import requests
    out = OUT / "count" / f"{lang}_{COUNT_MODEL[lang]}"
    if out.with_suffix(".json").exists():
        return out
    text = " ".join(spoken(lang, n) for n in range(1, 21))
    body = {"text": text, "model_id": COUNT_MODEL[lang], "voice_settings": SETTINGS}
    if COUNT_MODEL[lang] != "eleven_multilingual_v2":
        body["language_code"] = lang
    r = requests.post(f"https://api.elevenlabs.io/v1/text-to-speech/{VOICE_ID}/with-timestamps"
                      "?output_format=mp3_44100_128", headers={"xi-api-key": KEY_FILE.read_text().strip()},
                      json=body, timeout=180)
    r.raise_for_status()
    j = r.json()
    out.parent.mkdir(parents=True, exist_ok=True)
    out.with_suffix(".mp3").write_bytes(base64.b64decode(j["audio_base64"]))
    out.with_suffix(".json").write_text(json.dumps({"text": text, "alignment": j["alignment"]}, ensure_ascii=False),
                                        encoding="utf-8")
    return out


def split_count(lang: str) -> dict:
    """Cut the count into 1..20 at the middle of each gap, trim, check each with Whisper."""
    import subprocess
    base = count_take(lang)
    data = json.loads(base.with_suffix(".json").read_text(encoding="utf-8"))
    text, al = data["text"], data["alignment"]
    chars = "".join(al["characters"])
    assert chars == text, "alignment does not match the text"
    starts, ends = al["character_start_times_seconds"], al["character_end_times_seconds"]
    spans, pos = [], 0
    for n in range(1, 21):
        w = spoken(lang, n).rstrip(".")
        i = text.index(w, pos)
        spans.append((starts[i], ends[i + len(w) - 1]))
        pos = i + len(w)
    report = {}
    for k, (a, b) in enumerate(spans):
        lo = 0.0 if k == 0 else (spans[k - 1][1] + a) / 2
        hi = b + 0.6 if k == len(spans) - 1 else (b + spans[k + 1][0]) / 2
        n = k + 1
        for old in (OUT / lang).glob(f"{n}.*"):
            old.unlink()
        dst = OUT / lang / f"{n}.wav"
        dst.parent.mkdir(parents=True, exist_ok=True)
        af = ("silenceremove=start_periods=1:start_threshold=-45dB:start_silence=0.02,areverse,"
              "silenceremove=start_periods=1:start_threshold=-45dB:start_silence=0.06,areverse,"
              "afade=t=in:d=0.01")
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", f"{lo:.3f}", "-to", f"{hi:.3f}",
                        "-i", str(base.with_suffix(".mp3")), "-af", af, "-ac", "1", "-ar", "44100", str(dst)], check=True)
        good, heard = ok(dst, lang, n)
        report[f"{lang}/{n}"] = {"text": spoken(lang, n), "heard": heard, "ok": good, "from": "count"}
        print(lang, n, spoken(lang, n), f"{lo:.2f}-{hi:.2f}", "heard:", heard, "OK" if good else "CHECK", flush=True)
    log = OUT / "report.json"
    old = json.loads(log.read_text(encoding="utf-8")) if log.exists() else {}
    log.write_text(json.dumps({**old, **report}, ensure_ascii=False, indent=1), encoding="utf-8")
    return report


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    args = sys.argv[1:] or ["nl", "tr", "en"]
    print("credits used/limit before:", credits())
    for lang in args:
        if lang in COUNT_MODEL:
            split_count(lang)
        else:
            build([lang])
    print("credits used/limit after:", credits())
