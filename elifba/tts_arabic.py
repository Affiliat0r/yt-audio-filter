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
CONSONANT_STRETCH = 1.15
MAX_VOICED_STRETCH = 3.2


def slowed(src: Path, dst: Path, speed: float = WORD_SPEED, fs: int = 44100, vowel_from: float | None = None,
           max_voiced: float = MAX_VOICED_STRETCH) -> None:
    """``src`` said ``1/speed`` times as long, at the same pitch and the same formants.

    Played slower, a recording drops in pitch (half speed is an octave down); resampled
    to keep the pitch, the formants shift instead. The WORLD vocoder keeps both: the
    clip is taken apart into pitch, spectral envelope and aperiodicity per 5 ms frame,
    the frames are spread out in time (the vowels most), and put back together. The
    pitch contour keeps its shape and register, only slower, so the child shift after
    it (dub.py) lands where it always did.

    ``vowel_from`` (seconds into the clip) marks where a syllable's vowel starts: the
    consonant before it is kept near its own length (CONSONANT_STRETCH). Voicing alone
    is not enough there: ر, ل, م are voiced, and a ر tap stretched 2.3x was heard as د."""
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
    if rv > max_voiced:                            # little voicing: the rest takes more
        rv = max_voiced
        ru = (total - v * rv) / max(u, 1)
    if vowel_from is not None:
        vow = t >= vowel_from
        c = int((~vow).sum()); vv = int((vow & voiced).sum()); vu = int((vow & ~voiced).sum())
        rv = min(4.0, (total - c * CONSONANT_STRETCH - vu * ru) / max(vv, 1))
        rate = np.where(~vow, CONSONANT_STRETCH, np.where(voiced, rv, ru))
    else:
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


#: owner, 2026-12-19: slowed down, the letters of a word "do not come out clearly"; say
#: them one by one (اَ مَ رَ), "with a very small pause, so it seems one whole"
#: owner, the same day, on 90 ms of silence: "too broken, not a smooth transition". A
#: syllable cut at the next consonant still had its vowel sounding, so it stopped dead
#: and the word fell apart. Now each vowel dies away over SYLLABLE_FADE, the way a voice
#: lets go of a sound, and the next syllable follows after only SYLLABLE_GAP
SYLLABLE_GAP = 0.025
SYLLABLE_FADE = 0.07
#: each syllable about this long, so the word has an even beat (a . ma . ra): cut out of
#: a word, the middle syllable was 0.2 s and the last 0.7 s
SYLLABLE_SECONDS = 0.42
#: the voice falls away at a word's end (the last syllable was 5-13 dB under the first,
#: حَذَرَ's ر the most), so every syllable is brought to the loudest one's level, up to
#: this much gain
MAX_SYLLABLE_GAIN_DB = 14.0
HARAKAT = set("\u064b\u064c\u064d\u064e\u064f\u0650\u0651\u0652")


def syllables(k: int) -> tuple:
    """Word ``k`` of the words take as its syllables, each slowed, each vowel dying away
    over SYLLABLE_FADE, the next following after SYLLABLE_GAP.

    The take is cut at the onset of every consonant after the first, from the
    character timestamps, each cut settled on the quietest 5 ms within 35 ms before
    to 20 ms after the onset. A syllable cut out of a word keeps the word's flow (its
    vowel already leans toward the next consonant), so the joined syllables still
    sound like one word; said one by one they would not. Returns (wav, onsets)."""
    import numpy as np
    import soundfile as sf

    out = OUT / f"syllables_x{WORD_SPEED:g}" / f"{k}.wav"
    meta = out.with_suffix(".json")
    if out.exists() and meta.exists():
        return out, json.loads(meta.read_text(encoding="utf-8"))["onsets"]
    base = OUT / "takes" / "words"
    data = json.loads(base.with_suffix(".json").read_text(encoding="utf-8"))
    text, items, al = data["text"], data["items"], data["alignment"]
    st, en = al["character_start_times_seconds"], al["character_end_times_seconds"]
    pos = 0
    for it in items[:k - 1]:
        pos = text.index(it, pos) + len(it)
    i = text.index(items[k - 1], pos)
    word = items[k - 1]
    cons = [i + j for j, ch in enumerate(word) if ch not in HARAKAT]
    nxt = st[text.index(items[k], i + len(word))] if k < len(items) else en[i + len(word) - 1] + 0.6
    fs = 44100
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", str(base.with_suffix(".mp3")), "-ac", "1", "-ar", str(fs),
                          "-f", "f32le", "-"], capture_output=True, check=True).stdout
    x = np.frombuffer(raw, np.float32).astype(np.float64)
    hop = fs // 200                                                    # 5 ms
    env = np.sqrt(np.convolve(x ** 2, np.ones(hop) / hop, "same"))[::hop]
    def settle(t: float) -> float:
        # the start of the quiet: a weak fricative (ث, ف) is quietest inside itself, and
        # cutting at its quietest point clipped its beginning (بَعَثَ was heard بعد)
        a, b = int((t - 0.05) * 200), int((t + 0.02) * 200) + 1
        w = env[a:b]
        return (a + int(np.nonzero(w <= 1.5 * w.min())[0][0])) / 200
    vowels = [st[c + 1] if c + 1 < len(st) and text[c + 1] in HARAKAT else en[c] for c in cons]
    cuts = [max(0.0, st[cons[0]] - 0.06)] + [settle(st[c]) for c in cons[1:]] + [min(nxt - 0.05, en[i + len(word) - 1] + 0.25)]
    out.parent.mkdir(parents=True, exist_ok=True)
    parts, onsets, syl, t = [], [], [], 0.0
    for a, b, v in zip(cuts, cuts[1:], vowels):
        seg = x[int(a * fs):int(b * fs)].copy()
        fi, fo = int(0.004 * fs), int(0.012 * fs)
        seg[:fi] *= np.linspace(0, 1, fi); seg[-fo:] *= np.linspace(1, 0, fo)
        # the consonant stays the recording itself (a vocoder softens a stop's burst: a
        # stretched ت was heard as د); only the vowel after it is drawn out
        loud = np.nonzero(np.abs(seg) > np.abs(seg).max() * 10 ** (-40 / 20))[0]
        seg = seg[loud[0]:loud[-1] + 1]
        # the vowel starts no earlier than 30 ms after the consonant sounds: the timestamps
        # put ختم's vowel inside the ت burst, and a stretched burst was heard as د
        e = np.sqrt(np.convolve(seg ** 2, np.ones(hop) / hop, "same"))
        onset = int(np.argmax(e > e.max() * 10 ** (-30 / 20)))
        vf = int(np.clip(max(v - a - loud[0] / fs, onset / fs + 0.03), 0.0, len(seg) / fs - 0.03) * fs)
        cons, vowel = seg[:vf], seg[vf:]
        target = max(0.12, SYLLABLE_SECONDS - len(cons) / fs)
        tmp = out.with_suffix(".seg.wav"); slow = out.with_suffix(".slow.wav")
        sf.write(tmp, vowel.astype(np.float32), fs)
        slowed(tmp, slow, speed=float(np.clip(len(vowel) / fs / target, 0.15, 1.0)), max_voiced=6.0)
        y, _ = sf.read(slow)
        y *= np.abs(vowel).max() / max(1e-9, float(np.abs(y).max()))
        tmp.unlink(); slow.unlink()
        loud = np.nonzero(np.abs(y) > np.abs(y).max() * 10 ** (-40 / 20))[0]
        y = y[:loud[-1] + 1]
        xf = min(int(0.008 * fs), len(cons), len(y))
        if xf:
            ramp = np.linspace(0, 1, xf)
            y[:xf] = cons[len(cons) - xf:] * (1 - ramp) + y[:xf] * ramp
            y = np.concatenate([cons[:len(cons) - xf], y])
        else:
            y = np.concatenate([cons, y])
        if a != cuts[-2]:                          # the last syllable dies away by itself
            f = min(int(SYLLABLE_FADE * fs), len(y) // 3)
            y[-f:] *= 0.5 + 0.5 * np.cos(np.linspace(0, np.pi, f))
        syl.append(y)
    def level(y):                                   # loudness of the sounding part
        return 20 * np.log10(np.sqrt(np.mean(y[np.abs(y) > np.abs(y).max() * 0.05] ** 2)) + 1e-12)
    top = max(level(y) for y in syl)
    for y in syl:
        if parts:
            parts.append(np.zeros(int(SYLLABLE_GAP * fs))); t += SYLLABLE_GAP
        g = 10 ** (min(MAX_SYLLABLE_GAIN_DB, top - level(y)) / 20)
        onsets.append(round(t, 3)); parts.append(y * g); t += len(y) / fs
    whole = np.concatenate(parts)
    whole *= 0.9 / max(1e-9, float(np.abs(whole).max()))
    sf.write(out, whole.astype(np.float32), fs)
    meta.write_text(json.dumps({"word": word, "cuts": cuts, "onsets": onsets, "length": round(t, 3)},
                               ensure_ascii=False), encoding="utf-8")
    return out, onsets


def _word_index(word: str) -> int | None:
    index = OUT / "index.json"
    if not index.exists():
        return None
    words = json.loads(index.read_text(encoding="utf-8"))["words"]
    return words.index(word) + 1 if word in words else None


def whole_word(k: int, words: list, name: str) -> tuple:
    """Word ``k`` (from 1) of ``words``, spoken as one word, and when each syllable starts in it.

    Owner, 2026-12-26: the full words were "absolutely wrong". They had been glued together
    from lone syllables, and اَمِنَ was heard as "ami nani". A word is only right when it is
    spoken as a word."""
    base = take(name, words)
    folder = OUT / name
    if not (folder / f"{len(words)}.wav").exists():
        split(base, folder)
    data = json.loads(base.with_suffix(".json").read_text(encoding="utf-8"))
    st = data["alignment"]["character_start_times_seconds"]
    pos = 0
    for w in words[:k - 1]:
        pos = data["text"].index(w, pos) + len(w)
    i = data["text"].index(words[k - 1], pos)
    at = [st[i + j] for j, ch in enumerate(words[k - 1]) if ch not in HARAKAT]
    return folder / f"{k}.wav", [round(t - at[0], 3) for t in at]


def _items() -> list:
    return json.loads((OUT / "takes" / "words.json").read_text(encoding="utf-8"))["items"]


def word_file(word: str) -> Path | None:
    """The word as the lesson says it: spoken whole (see whole_word)."""
    k = _word_index(word)
    return None if k is None else whole_word(k, _items(), "words")[0]


def word_onsets(word: str) -> list:
    """When each syllable starts in ``word_file(word)``, in seconds: the brush points there."""
    k = _word_index(word)
    return [] if k is None else whole_word(k, _items(), "words")[1]


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    print("credits before:", credits())
    for k, v in build().items():
        said, heard = v["said"], v["heard"]
        print(k, v.get("letter") or v.get("word"), said, "| heard:", heard,
              "" if norm(heard).replace(" ", "") == norm(said).replace(" ", "") else "  <- CHECK")
    print("credits after:", credits())
